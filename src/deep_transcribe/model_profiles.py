from dataclasses import asdict, dataclass
from enum import StrEnum
from pathlib import Path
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

    from frontmatter_format import read_yaml_file

    raw_params = read_yaml_file(params_path)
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
    from frontmatter_format import to_yaml_string
    from strif import atomic_write_text

    workspace_path = model_workspace_path(workspace_root)
    params_path = workspace_path / ".kash/settings/params.yml"
    current_params = _read_model_params(params_path)
    if only_if_unset and MODEL_SETTING_KEYS.intersection(current_params):
        return workspace_path
    updated = {**current_params, **MODEL_PROFILES[provider].as_params()}
    if updated != current_params:
        atomic_write_text(params_path, to_yaml_string(updated), make_parents=True)

    return workspace_path
