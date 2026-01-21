"""Git utilities for getting staged files and diffs."""

import subprocess
import sys
from pathlib import Path
from typing import List, Optional


def run_git_command(args: List[str], cwd: Optional[str] = None) -> str:
    """Run a git command and return its output."""
    try:
        result = subprocess.run(
            ["git"] + args,
            cwd=cwd,
            capture_output=True,
            text=True,
            check=True,
        )
        return result.stdout.strip()
    except subprocess.CalledProcessError as e:
        print(f"Error running git command: {' '.join(['git'] + args)}", file=sys.stderr)
        print(f"Error output: {e.stderr}", file=sys.stderr)
        raise


def get_staged_files() -> List[str]:
    """Get list of staged files."""
    try:
        output = run_git_command(["diff", "--cached", "--name-only"])
        return output.split("\n") if output else []
    except subprocess.CalledProcessError:
        return []


def get_staged_diff() -> str:
    """Get the staged diff content."""
    try:
        return run_git_command(["diff", "--cached"])
    except subprocess.CalledProcessError:
        return ""


def get_file_content(path: str, staged: bool = False) -> Optional[str]:
    """Get file content from working directory or staged version.

    Args:
        path: File path relative to git root
        staged: If True, get staged version; if False, get working directory version

    Returns:
        File content as string, or None if file doesn't exist
    """
    try:
        if staged:
            # Get content from staged version
            return run_git_command(["show", f":{path}"])
        else:
            # Get content from working directory
            file_path = Path(path)
            if file_path.exists():
                return file_path.read_text(encoding="utf-8", errors="ignore")
            else:
                return None
    except (subprocess.CalledProcessError, OSError):
        return None


def get_git_root() -> Optional[str]:
    """Get the git repository root directory."""
    try:
        return run_git_command(["rev-parse", "--show-toplevel"])
    except subprocess.CalledProcessError:
        return None


def is_git_repository() -> bool:
    """Check if current directory is a git repository."""
    try:
        run_git_command(["rev-parse", "--git-dir"])
        return True
    except subprocess.CalledProcessError:
        return False


def get_file_status(path: str) -> Optional[str]:
    """Get git status of a file (A/M/D/?)."""
    try:
        output = run_git_command(["status", "--porcelain", path])
        if output:
            return output[:2].strip()
        return None
    except subprocess.CalledProcessError:
        return None