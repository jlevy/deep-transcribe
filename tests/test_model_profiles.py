import os
import stat
import tempfile
from concurrent.futures import ThreadPoolExecutor, wait
from pathlib import Path
from threading import Event
from typing import Any, cast

import pytest
from frontmatter_format import read_yaml_file

from deep_transcribe import model_profiles
from deep_transcribe.model_profiles import ModelProvider, get_model_profile, set_model_profile


def test_default_profile_preserves_unrelated_yaml(tmp_path: Path) -> None:
    params_path = tmp_path / "workspace/.kash/settings/params.yml"
    params_path.parent.mkdir(parents=True)
    existing = (
        "# Keep the intentionally empty overrides.\n"
        "structured_override: {}\n"
        "prompt_overrides: &overrides\n"
        "  disabled: null\n"
        "  intentionally_empty: {}\n"
        '  literal: ""\n'
        "shared_overrides: *overrides\n"
        "custom_parameter: kept # User choice\n"
    )
    params_path.write_text(existing)

    set_model_profile(tmp_path, ModelProvider.anthropic, only_if_unset=True)

    saved = params_path.read_text()
    assert "# Keep the intentionally empty overrides." in saved
    assert "# User choice" in saved
    assert "&overrides" in saved and "*overrides" in saved
    params = read_yaml_file(params_path)
    assert params["structured_override"] == {}
    assert params["prompt_overrides"] == {
        "disabled": None,
        "intentionally_empty": {},
        "literal": "",
    }
    assert params["shared_overrides"] is params["prompt_overrides"]
    assert get_model_profile(tmp_path)[0] is ModelProvider.anthropic
    set_model_profile(tmp_path, ModelProvider.anthropic, only_if_unset=True)
    assert params_path.read_text() == saved


@pytest.mark.parametrize("existing_mode", [None, 0o600, 0o640])
def test_profile_write_preserves_private_file_modes(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, existing_mode: int | None
) -> None:
    params_path = tmp_path / "workspace/.kash/settings/params.yml"
    params_path.parent.mkdir(parents=True)
    if existing_mode is not None:
        params_path.write_text("custom_parameter: synthetic-private-setting\n")
        params_path.chmod(existing_mode)
    staging_modes: list[int] = []
    original_tempfile = tempfile.NamedTemporaryFile

    def private_staging(*args: Any, **kwargs: Any) -> Any:
        output = cast(Any, original_tempfile(*args, **kwargs))
        staging_modes.append(stat.S_IMODE(Path(output.name).stat().st_mode))
        return output

    monkeypatch.setattr(model_profiles, "NamedTemporaryFile", private_staging)
    old_umask = os.umask(0o022)
    try:
        set_model_profile(tmp_path, ModelProvider.anthropic, only_if_unset=True)
    finally:
        os.umask(old_umask)

    assert stat.S_IMODE(params_path.stat().st_mode) == (existing_mode or 0o600)
    assert staging_modes == [0o600]


@pytest.mark.parametrize(
    "profile",
    [
        *model_profiles.MODEL_PROFILES.values(),
        *model_profiles._PREVIOUS_PROFILES,  # pyright: ignore[reportPrivateUsage]
    ],
)
def test_initialization_preserves_current_and_previous_saved_profiles(
    tmp_path: Path, profile: model_profiles.ModelProfile
) -> None:
    params_path = tmp_path / "workspace/.kash/settings/params.yml"
    params_path.parent.mkdir(parents=True)
    existing = "# Saved provider choice\n" + "".join(
        f"{key}: {value}\n" for key, value in profile.as_params().items()
    )
    params_path.write_text(existing)

    set_model_profile(tmp_path, ModelProvider.anthropic, only_if_unset=True)

    assert params_path.read_text() == existing
    assert get_model_profile(tmp_path, include_previous=True)[0] is profile.provider
    expected = profile.provider if profile in model_profiles.MODEL_PROFILES.values() else None
    assert get_model_profile(tmp_path)[0] is expected


def test_default_and_explicit_profile_writers_serialize(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    default_read = Event()
    resume_default = Event()
    explicit_started = Event()
    original_read = model_profiles._read_model_params  # pyright: ignore[reportPrivateUsage]

    def paused_read(path: Path) -> dict[object, object]:
        params = original_read(path)
        if not default_read.is_set():
            default_read.set()
            assert resume_default.wait(10)
        return params

    def explicit_selection() -> Path:
        explicit_started.set()
        return set_model_profile(tmp_path, ModelProvider.openai)

    monkeypatch.setattr(model_profiles, "_read_model_params", paused_read)
    with ThreadPoolExecutor(max_workers=2) as pool:
        default = pool.submit(
            set_model_profile, tmp_path, ModelProvider.anthropic, only_if_unset=True
        )
        try:
            assert default_read.wait(10)
            explicit = pool.submit(explicit_selection)
            assert explicit_started.wait(10)
            # A writer paused after reading must still hold the workspace lock.
            assert not wait([explicit], timeout=0.2).done
        finally:
            resume_default.set()
        default.result(timeout=10)
        explicit.result(timeout=10)

    assert get_model_profile(tmp_path)[0] is ModelProvider.openai
