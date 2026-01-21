"""CLI entry point for AI Review Hook."""

import os
import re
import sys
from typing import List, Optional

import click
from rich.console import Console
from rich.panel import Panel
from rich.table import Table
from rich.text import Text

from .git_utils import is_git_repository
from .reviewer import CodeReviewer


def expand_env_vars(value: str) -> str:
    """Expand environment variables in the format ${VAR_NAME}."""
    if not value:
        return value

    # Pattern to match ${VAR_NAME}
    pattern = r'\$\{([^}]+)\}'

    def replace_var(match):
        var_name = match.group(1)
        return os.environ.get(var_name, match.group(0))  # Keep original if not found

    return re.sub(pattern, replace_var, value)


def validate_api_key(ctx, param, value):
    """Validate and expand API key."""
    if not value:
        raise click.BadParameter("API key is required")

    expanded = expand_env_vars(value)
    if not expanded or expanded.startswith('${'):
        raise click.BadParameter("API key environment variable not set or invalid")

    return expanded


@click.command()
@click.option(
    "--model",
    default="gpt-4o",
    help="OpenAI model to use for review",
    show_default=True,
)
@click.option(
    "--base-url",
    default="https://api.openai.com/v1",
    help="OpenAI API base URL",
    show_default=True,
)
@click.option(
    "--api-key",
    required=True,
    callback=validate_api_key,
    help="OpenAI API key (supports ${ENV_VAR} syntax)",
)
@click.option(
    "--max-iterations",
    default=5,
    type=int,
    help="Maximum function calling iterations",
    show_default=True,
)
@click.option(
    "--severity",
    default="warning",
    type=click.Choice(["error", "warning", "info"]),
    help="Minimum severity level to block commits",
    show_default=True,
)
@click.option(
    "--ignore",
    multiple=True,
    help="File patterns to ignore (can be used multiple times)",
)
@click.option(
    "--verbose",
    "-v",
    is_flag=True,
    help="Enable verbose output",
)
def main(
    model: str,
    base_url: str,
    api_key: str,
    max_iterations: int,
    severity: str,
    ignore: List[str],
    verbose: bool,
):
    """AI-powered pre-commit code review using OpenAI API with function calling.

    This tool reviews staged git changes and blocks commits if issues are found
    above the specified severity threshold.
    """
    console = Console()

    # Check if we're in a git repository
    if not is_git_repository():
        console.print("[red]Error: Not in a git repository[/red]")
        sys.exit(1)

    # Show configuration if verbose
    if verbose:
        console.print(Panel.fit(
            f"[bold]AI Review Configuration[/bold]\n"
            f"Model: {model}\n"
            f"Base URL: {base_url}\n"
            f"Max Iterations: {max_iterations}\n"
            f"Severity Threshold: {severity}\n"
            f"Ignore Patterns: {', '.join(ignore) if ignore else 'None'}",
            title="Configuration"
        ))

    try:
        # Initialize reviewer
        reviewer = CodeReviewer(
            api_key=api_key,
            model=model,
            base_url=base_url,
            max_iterations=max_iterations,
            severity_threshold=severity,
        )

        # Perform review
        console.print("[yellow]🔍 Performing AI code review...[/yellow]")

        result = reviewer.review_code(ignore_patterns=list(ignore) if ignore else None)

        # Display results
        display_review_results(console, result, verbose)

        # Exit with appropriate code
        if result["passed"]:
            console.print("[green]✅ Review passed - commit allowed[/green]")
            sys.exit(0)
        else:
            console.print("[red]❌ Review failed - commit blocked[/red]")
            sys.exit(1)

    except Exception as e:
        console.print(f"[red]Error: {str(e)}[/red]")
        if verbose:
            import traceback
            console.print(traceback.format_exc())
        sys.exit(1)


def display_review_results(console: Console, result: dict, verbose: bool = False):
    """Display review results in a formatted way."""
    issues = result.get("issues", [])
    message = result.get("message", "")

    if issues:
        # Create issues table
        table = Table(title="Review Issues")
        table.add_column("Severity", style="bold", no_wrap=True)
        table.add_column("File", style="cyan")
        table.add_column("Line", style="magenta", justify="right")
        table.add_column("Category", style="yellow")
        table.add_column("Message", style="white")

        severity_styles = {
            "error": "red",
            "warning": "yellow",
            "info": "blue",
        }

        for issue in issues:
            severity = issue.get("severity", "info")
            style = severity_styles.get(severity, "white")

            table.add_row(
                Text(severity.upper(), style=style),
                issue.get("file") or "N/A",
                str(issue.get("line")) if issue.get("line") else "N/A",
                issue.get("category", "general"),
                issue.get("message", ""),
            )

        console.print(table)
    else:
        console.print("[green]No issues found[/green]")

    if message:
        console.print(f"\n[bold]Summary:[/bold] {message}")

    if verbose and result.get("review_details"):
        # Show detailed review information
        details = result["review_details"]
        console.print(f"\n[dim]Review details: {len(issues)} issues found[/dim]")


if __name__ == "__main__":
    main()