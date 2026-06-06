"""CLI entrypoint for Git Commit AI."""

from __future__ import annotations

import sys
from collections.abc import Callable
from pathlib import Path

import click
from loguru import logger

from git_commit_ai.config import DEFAULT_CONFIG_PATH, GitCommitAIConfig, load_config
from git_commit_ai.diff import get_staged_diff, parse_diff, truncate_diff
from git_commit_ai.formatter import format_message, parse_message, validate
from git_commit_ai.hook import install_hook, uninstall_hook
from git_commit_ai.interactive import prompt_user
from git_commit_ai.llm.anthropic import AnthropicProvider
from git_commit_ai.llm.base import LLMProvider
from git_commit_ai.llm.ollama import (
    OllamaProvider,
    get_ollama_base_url,
    is_model_available,
    is_ollama_available,
    ollama_setup_hint,
)
from git_commit_ai.llm.openai import OpenAIProvider

EXIT_SUCCESS = 0
EXIT_FATAL = 1
EXIT_SKIP = 2


def _configure_logging(verbose: bool) -> None:
    logger.remove()
    level = "DEBUG" if verbose else "WARNING"
    logger.add(sys.stderr, level=level, format="{time} | {level} | {message}")


def _get_provider(config: GitCommitAIConfig) -> LLMProvider:
    provider = config.llm.provider
    if provider == "anthropic":
        return AnthropicProvider(config)
    if provider == "openai":
        return OpenAIProvider(config)
    if provider == "ollama":
        return OllamaProvider(config)
    raise click.ClickException(f"Unknown LLM provider: {provider!r}")


def _build_context(config: GitCommitAIConfig, summary: object) -> dict[str, object]:
    from git_commit_ai.diff import DiffSummary

    if not isinstance(summary, DiffSummary):
        return {}
    return {
        "files_changed": summary.files_changed,
        "insertions": summary.insertions,
        "deletions": summary.deletions,
        "language": config.format.language,
    }


def _generate_message(
    config: GitCommitAIConfig,
    provider_factory: Callable[[GitCommitAIConfig], LLMProvider] | None = None,
) -> str | None:
    """Orchestrate diff → LLM → formatter pipeline.

    Args:
        config: Application configuration.
        provider_factory: Optional override for testing.

    Returns:
        Validated commit message string, or ``None`` on graceful failure.
    """
    diff = get_staged_diff()
    if diff is None:
        logger.debug("No staged diff — skipping generation")
        return None

    summary = parse_diff(diff)
    truncated = truncate_diff(summary.raw)

    factory = provider_factory or _get_provider
    provider = factory(config)
    context = _build_context(config, summary)

    raw_message = provider.generate(truncated, context)
    if raw_message is None:
        return None

    parsed = parse_message(raw_message)
    if parsed is None:
        logger.warning("LLM output did not match Conventional Commits: {}", raw_message)
        return raw_message.strip()

    violations = validate(parsed, max_len=config.format.max_length)
    for violation in violations:
        logger.debug("Validation note: {}", violation)

    return format_message(parsed)


def _write_commit_msg(path: Path, message: str) -> None:
    path.write_text(message + "\n", encoding="utf-8")


def _run_hook(commit_msg_file: str, config: GitCommitAIConfig) -> int:
    """Execute the prepare-commit-msg hook logic.

    Args:
        commit_msg_file: Path to COMMIT_EDITMSG file.
        config: Application configuration.

    Returns:
        Exit code (0 success, 1 fatal, 2 skip).
    """
    msg_path = Path(commit_msg_file)

    existing = msg_path.read_text(encoding="utf-8").strip()
    if existing and not existing.startswith("#"):
        logger.debug("Commit message already set — not overwriting")
        return EXIT_SUCCESS

    diff = get_staged_diff()
    if diff is None:
        logger.debug("No staged diff — skipping generation")
        return EXIT_SUCCESS

    summary = parse_diff(diff)
    max_attempts = 3
    for _attempt in range(max_attempts):
        message = _generate_message(config)
        if message is None:
            if config.behavior.fallback_on_error:
                return EXIT_SUCCESS
            return EXIT_FATAL

        if config.behavior.auto_accept or not sys.stdout.isatty():
            _write_commit_msg(msg_path, message)
            return EXIT_SUCCESS

        result = prompt_user(message, summary)
        if result == "__REGENERATE__":
            continue
        if result is None:
            return EXIT_SKIP
        _write_commit_msg(msg_path, result)
        return EXIT_SUCCESS

    if config.behavior.fallback_on_error:
        return EXIT_SUCCESS
    return EXIT_FATAL


@click.group()
@click.option("--verbose", "-v", is_flag=True, help="Enable debug logging.")
@click.pass_context
def main(ctx: click.Context, verbose: bool) -> None:
    """Git Commit AI — generate Conventional Commits via LLM."""
    _configure_logging(verbose)
    ctx.ensure_object(dict)
    ctx.obj["config"] = load_config()


@main.command()
@click.option(
    "--global",
    "global_install",
    is_flag=True,
    help="Install hook globally for new repositories.",
)
def install(global_install: bool) -> None:
    """Install the prepare-commit-msg Git hook."""
    config = load_config()
    if install_hook(global_install=global_install):
        click.echo("Hook installed successfully.")
        _print_ollama_setup(config)
        sys.exit(EXIT_SUCCESS)
    click.echo("Hook installation failed.", err=True)
    sys.exit(EXIT_FATAL)


@main.command()
@click.option(
    "--global",
    "global_install",
    is_flag=True,
    help="Uninstall global hook template.",
)
def uninstall(global_install: bool) -> None:
    """Remove the Git Commit AI hook."""
    if uninstall_hook(global_install=global_install):
        click.echo("Hook uninstalled.")
        sys.exit(EXIT_SUCCESS)
    click.echo("Hook uninstall failed.", err=True)
    sys.exit(EXIT_FATAL)


@main.command()
@click.argument("commit_msg_file", type=click.Path(exists=True))
@click.pass_context
def run(ctx: click.Context, commit_msg_file: str) -> None:
    """Run commit message generation (called by Git hook)."""
    config: GitCommitAIConfig = ctx.obj["config"]
    code = _run_hook(commit_msg_file, config)
    sys.exit(code)


@main.command()
@click.option(
    "--set",
    "set_values",
    multiple=True,
    help="Set config value (e.g. llm.provider=ollama).",
)
@click.pass_context
def config(ctx: click.Context, set_values: tuple[str, ...]) -> None:
    """Show or update configuration."""
    cfg: GitCommitAIConfig = ctx.obj["config"]

    if set_values:
        _update_config_file(set_values)
        click.echo(f"Configuration updated at {DEFAULT_CONFIG_PATH}")
        return

    click.echo(f"Config file: {DEFAULT_CONFIG_PATH}")
    click.echo(f"  llm.provider     = {cfg.llm.provider}")
    click.echo(f"  llm.model        = {cfg.llm.model}")
    click.echo(f"  llm.timeout      = {cfg.llm.timeout}")
    if cfg.llm.provider == "ollama":
        base_url = get_ollama_base_url(cfg)
        click.echo(f"  llm.base_url     = {base_url}")
        _print_ollama_setup(cfg, prefix="  ")
    click.echo(f"  format.language  = {cfg.format.language}")
    click.echo(f"  format.max_length = {cfg.format.max_length}")
    click.echo(f"  behavior.auto_accept = {cfg.behavior.auto_accept}")
    click.echo(f"  behavior.fallback_on_error = {cfg.behavior.fallback_on_error}")


def _print_ollama_setup(config: GitCommitAIConfig, prefix: str = "") -> None:
    """Print Ollama readiness status and setup hints.

    Args:
        config: Application configuration.
        prefix: Optional line prefix for indented output.
    """
    if config.llm.provider != "ollama":
        return

    base_url = get_ollama_base_url(config)
    model = config.llm.model or "llama3.2"

    if is_ollama_available(base_url=base_url, config=config) and is_model_available(
        base_url, model
    ):
        click.echo(f"{prefix}Ollama ready at {base_url} (model: {model})")
        return

    hint = ollama_setup_hint(config)
    click.echo(f"{prefix}Ollama not ready — commits will fall back to the Git editor.")
    if hint:
        click.echo(f"{prefix}{hint}")


def _update_config_file(set_values: tuple[str, ...]) -> None:
    """Merge key=value pairs into the TOML config file."""
    import tomllib

    path = DEFAULT_CONFIG_PATH
    data: dict[str, dict[str, object]] = {}

    if path.is_file():
        with path.open("rb") as fh:
            raw = tomllib.load(fh)
        for section, values in raw.items():
            if isinstance(values, dict):
                data[section] = dict(values)

    for item in set_values:
        if "=" not in item:
            raise click.ClickException(f"Invalid --set format: {item!r}")
        key_path, _, value = item.partition("=")
        parts = key_path.split(".")
        if len(parts) != 2:
            raise click.ClickException(f"Expected section.key=value, got: {item!r}")
        section, key = parts
        if section not in data:
            data[section] = {}

        parsed: object = value
        if value.lower() in ("true", "false"):
            parsed = value.lower() == "true"
        elif value.isdigit():
            parsed = int(value)

        data[section][key] = parsed

    lines: list[str] = []
    for section, values in data.items():
        lines.append(f"[{section}]")
        for key, val in values.items():
            if isinstance(val, bool):
                lines.append(f"{key} = {'true' if val else 'false'}")
            elif isinstance(val, int):
                lines.append(f"{key} = {val}")
            else:
                lines.append(f'{key} = "{val}"')
        lines.append("")

    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(lines), encoding="utf-8")


if __name__ == "__main__":
    main()
