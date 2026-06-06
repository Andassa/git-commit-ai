"""Interactive terminal prompt for commit message review."""

from __future__ import annotations

import sys

from rich.console import Console
from rich.panel import Panel
from rich.prompt import Prompt

from git_commit_ai.diff import DiffSummary

console = Console()


def prompt_user(message: str, diff_summary: DiffSummary) -> str | None:
    """Display generated message and prompt user for action.

    In non-TTY environments (CI/CD), silently accepts the message.

    Args:
        message: LLM-generated commit message.
        diff_summary: Diff statistics for display.

    Returns:
        Final commit message if accepted/edited, ``None`` if skipped.
    """
    if not sys.stdout.isatty():
        return message

    file_count = len(diff_summary.files_changed)
    subtitle = (
        f"{file_count} file(s) · "
        f"+{diff_summary.insertions} -{diff_summary.deletions} lines"
    )

    console.print(
        Panel(
            message,
            title="[bold green]Generated commit message[/bold green]",
            subtitle=subtitle,
            border_style="green",
        )
    )

    choice = Prompt.ask(
        "[A]ccepter  [E]diter  [R]egénérer  [S]kip",
        choices=["a", "e", "r", "s", "A", "E", "R", "S"],
        default="a",
        show_choices=False,
    ).lower()

    if choice == "a":
        return message
    if choice == "e":
        edited = Prompt.ask("Message de commit", default=message)
        return edited.strip() or message
    if choice == "r":
        return "__REGENERATE__"
    return None
