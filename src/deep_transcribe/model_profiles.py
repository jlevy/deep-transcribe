from dataclasses import asdict, dataclass
from enum import StrEnum
from pathlib import Path
from stat import S_IMODE
from tempfile import NamedTemporaryFile
from typing import cast


class ModelProvider(StrEnum):
    """Supported LLM provider profiles."""

    anthropic = "anthropic"
    openai = "openai"


@dataclass(frozen=True)
class ModelProfile:
    """Model-role mapping for one provider."""

    provider: ModelProvider
    careful_llm: str
    structured_llm: str
    standard_llm: str
    fast_llm: str

    def as_params(self) -> dict[str, str]:
        """Return the kash workspace parameters for this profile."""
        values = asdict(self)
        del values["provider"]
        return values


MODEL_PROFILES = {
    ModelProvider.anthropic: ModelProfile(
        provider=ModelProvider.anthropic,
        # Importing kash's model enum here makes every CLI help invocation load the
        # complete LLM stack. These persisted values are intentionally lightweight.
        careful_llm="claude-opus-5-5",
        structured_llm="claude-sonnet-5-5",
        standard_llm="claude-sonnet-5-5",
        fast_llm="claude-haiku-5-5",
    ),
    ModelProvider.openai: ModelProfile(
        provider=ModelProvider.openai,
        careful_llm="gpt-6.2-sol",
        structured_llm="gpt-6.1-terra",
        standard_llm="gpt-6.1-terra",
        fast_llm="gpt-6-luna",
    ),
}

MODEL_SETTING_KEYS = frozenset(MODEL_PROFILES[ModelProvider.anthropic].as_params())

_PREVIOUS_PROFILES = (
    ModelProfile(
        ModelProvider.anthropic,
        careful_llm="claude-fable-5",
        structured_llm="claude-sonnet-5",
        standard_llm="claude-sonnet-5",
        fast_llm="claude-haiku-4-5-20251001",
    ),
    ModelProfile(
        ModelProvider.openai,
        careful_llm="gpt-5.6-sol",
        structured_llm="gpt-5.6-terra",
        standard_llm="gpt-5.6-terra",
        fast_llm="gpt-5.6-luna",
    ),
)


def model_workspace_path(workspace_root: Path) -> Path:
    """Return the Kash workspace nested inside a Deep Transcribe output root."""
    return workspace_root.expanduser().resolve() / "workspace"


def _read_model_params(params_path: Path) -> dict[object, object]:
    if not params_path.exists():
        return {}

    from frontmatter_format import new_yaml

    yaml = new_yaml(typ="rt", suppress_vals=None, allow_aliases=True)
    yaml.preserve_quotes = True
    raw_params = yaml.load(params_path.read_text(encoding="utf-8"))  # pyright: ignore[reportUnknownMemberType]
    if not isinstance(raw_params, dict):
        raise ValueError(f"Invalid workspace model settings: {params_path}")
    return cast(dict[object, object], raw_params)


def get_model_profile(
    workspace_root: Path, *, include_previous: bool = False
) -> tuple[ModelProvider | None, Path]:
    """Identify a built-in mapping, optionally including older presets for key checks."""
    workspace_path = model_workspace_path(workspace_root)
    params = _read_model_params(workspace_path / ".kash/settings/params.yml")
    if not MODEL_SETTING_KEYS.intersection(params):
        return ModelProvider.anthropic, workspace_path

    profiles = tuple(MODEL_PROFILES.values())
    if include_previous:
        profiles += _PREVIOUS_PROFILES
    for profile in profiles:
        if all(params.get(key) == value for key, value in profile.as_params().items()):
            return profile.provider, workspace_path
    return None, workspace_path


def set_model_profile(
    workspace_root: Path, provider: ModelProvider, *, only_if_unset: bool = False
) -> Path:
    """
    Persist a provider profile in the same kash workspace used by Deep Transcribe.

    With only_if_unset, preserve any existing model settings too.
    """
    from filelock import FileLock
    from frontmatter_format import new_yaml

    workspace_path = model_workspace_path(workspace_root)
    params_path = workspace_path / ".kash/settings/params.yml"
    params_path.parent.mkdir(parents=True, exist_ok=True)
    # The default initializer and explicit selector must make their decisions from
    # the same serialized state; an atomic rename alone cannot protect that decision.
    with FileLock(str(params_path) + ".lock", mode=0o600):
        current_params = _read_model_params(params_path)
        if only_if_unset and MODEL_SETTING_KEYS.intersection(current_params):
            return workspace_path
        selected = MODEL_PROFILES[provider].as_params()
        if all(current_params.get(key) == value for key, value in selected.items()):
            return workspace_path
        current_params.update(selected)
        mode = S_IMODE(params_path.stat().st_mode) if params_path.exists() else 0o600
        yaml = new_yaml(typ="rt", suppress_vals=None, allow_aliases=True)
        yaml.preserve_quotes = True
        # NamedTemporaryFile creates the staging file owner-only before writing any
        # existing settings. Restore the previous mode only once serialization ends.
        with NamedTemporaryFile(
            mode="w", encoding="utf-8", dir=params_path.parent, prefix=".params-", delete=False
        ) as output:
            staging = Path(output.name)
            try:
                yaml.dump(current_params, output)  # pyright: ignore[reportUnknownMemberType]
                output.close()
                staging.chmod(mode)
                staging.replace(params_path)
            finally:
                staging.unlink(missing_ok=True)

    return workspace_path
