"""Configuration management for Git Commit AI."""

from __future__ import annotations

from pathlib import Path
from typing import Literal

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

DEFAULT_CONFIG_PATH = Path.home() / ".gitcommitai.toml"

ProviderName = Literal["anthropic", "openai", "ollama"]
LanguageCode = Literal["en", "fr"]


class LLMSettings(BaseSettings):
    """LLM provider configuration."""

    provider: ProviderName = "ollama"
    model: str = "llama3.2"
    api_key: str = ""
    base_url: str = ""
    timeout: int = Field(default=15, ge=1, le=120)

    model_config = SettingsConfigDict(extra="ignore")


class FormatSettings(BaseSettings):
    """Commit message formatting configuration."""

    style: Literal["conventional"] = "conventional"
    language: LanguageCode = "en"
    max_length: int = Field(default=72, ge=50, le=100)

    model_config = SettingsConfigDict(extra="ignore")


class BehaviorSettings(BaseSettings):
    """Runtime behavior configuration."""

    auto_accept: bool = False
    fallback_on_error: bool = True
    cache_diff: bool = False

    model_config = SettingsConfigDict(extra="ignore")


class GitCommitAIConfig(BaseSettings):
    """Root configuration loaded from ``~/.gitcommitai.toml``."""

    llm: LLMSettings = Field(default_factory=LLMSettings)
    format: FormatSettings = Field(default_factory=FormatSettings)
    behavior: BehaviorSettings = Field(default_factory=BehaviorSettings)

    model_config = SettingsConfigDict(
        env_prefix="GITCOMMITAI_",
        env_nested_delimiter="__",
        extra="ignore",
    )

    @field_validator("llm", mode="before")
    @classmethod
    def _ensure_llm_dict(cls, value: object) -> object:
        if value is None:
            return {}
        return value

    @field_validator("format", mode="before")
    @classmethod
    def _ensure_format_dict(cls, value: object) -> object:
        if value is None:
            return {}
        return value

    @field_validator("behavior", mode="before")
    @classmethod
    def _ensure_behavior_dict(cls, value: object) -> object:
        if value is None:
            return {}
        return value


def load_config(config_path: Path | None = None) -> GitCommitAIConfig:
    """Load configuration from TOML file with sensible defaults.

    Missing config files never crash the tool — defaults are used instead.

    Args:
        config_path: Optional path to TOML config. Defaults to
            ``~/.gitcommitai.toml``.

    Returns:
        Validated configuration instance.
    """
    path = config_path or DEFAULT_CONFIG_PATH

    if not path.is_file():
        return GitCommitAIConfig()

    try:
        import tomllib
    except ModuleNotFoundError:
        import tomli as tomllib  # type: ignore[no-redef]

    with path.open("rb") as fh:
        data = tomllib.load(fh)

    return GitCommitAIConfig(**data)


def get_api_key(config: GitCommitAIConfig, env_var: str) -> str:
    """Resolve API key from config file or environment variable.

    Args:
        config: Application configuration.
        env_var: Environment variable name to check as fallback.

    Returns:
        Resolved API key, or empty string if not found.
    """
    import os

    if config.llm.api_key:
        return config.llm.api_key
    return os.environ.get(env_var, "")
