"""Rich-based CLI progress and logging helpers."""
from __future__ import annotations

from contextlib import contextmanager
from typing import Generator

from rich.console import Console

_console = Console()
_err_console = Console(stderr=True)

# Section counter for progress headers [N/4]
_section_counter = 0
_section_total = 4


def reset_section_counter(total: int = 4) -> None:
    global _section_counter, _section_total
    _section_counter = 0
    _section_total = total


def info(msg: str) -> None:
    _console.print(f"  {msg}")


def success(msg: str) -> None:
    _console.print(f"  [green]✓[/green]  {msg}")


def warning(msg: str) -> None:
    _console.print(f"  [yellow]⚠[/yellow]  {msg}")


def error(msg: str) -> None:
    _err_console.print(f"  [red]✗[/red]  {msg}")


@contextmanager
def progress_section(label: str) -> Generator[None, None, None]:
    """Print a numbered section header and yield."""
    global _section_counter
    _section_counter += 1
    _console.print(f"\n[bold][{_section_counter}/{_section_total}] {label}...[/bold]")
    yield
