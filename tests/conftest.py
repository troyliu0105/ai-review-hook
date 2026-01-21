"""Pytest configuration and fixtures."""

import os
import tempfile
import subprocess
from pathlib import Path
from typing import Generator

import pytest


@pytest.fixture
def temp_git_repo() -> Generator[Path, None, None]:
    """Create a temporary git repository for testing."""
    with tempfile.TemporaryDirectory() as temp_dir:
        repo_path = Path(temp_dir) / "repo"
        repo_path.mkdir()

        # Initialize git repo
        subprocess.run(
            ["git", "init"],
            cwd=repo_path,
            check=True,
            capture_output=True,
        )

        # Configure git
        subprocess.run(
            ["git", "config", "user.name", "Test User"],
            cwd=repo_path,
            check=True,
            capture_output=True,
        )
        subprocess.run(
            ["git", "config", "user.email", "test@example.com"],
            cwd=repo_path,
            check=True,
            capture_output=True,
        )

        yield repo_path


@pytest.fixture
def sample_files(temp_git_repo: Path) -> None:
    """Create sample files in the git repository."""
    # Create a Python file with some content
    python_file = temp_git_repo / "example.py"
    python_file.write_text("""def hello_world():
    print("Hello, World!")

def insecure_function():
    import os
    os.system("rm -rf /")  # Security issue

if __name__ == "__main__":
    hello_world()
""")

    # Create a text file
    text_file = temp_git_repo / "README.txt"
    text_file.write_text("This is a sample README file.")

    # Stage the files
    subprocess.run(
        ["git", "add", "."],
        cwd=temp_git_repo,
        check=True,
        capture_output=True,
    )


@pytest.fixture
def mock_openai_api():
    """Mock OpenAI API responses."""
    import json
    from unittest.mock import patch, MagicMock

    mock_response = MagicMock()
    mock_response.choices = [
        MagicMock(
            message=MagicMock(
                content=json.dumps({
                    "issues": [
                        {
                            "severity": "info",
                            "message": "Consider adding type hints",
                            "file": "example.py",
                            "line": 1,
                            "category": "quality"
                        }
                    ],
                    "summary": "Security issue found in code"
                }),
                tool_calls=None
            )
        )
    ]

    with patch("ai_review_hook.reviewer.OpenAI") as mock_client:
        mock_instance = MagicMock()
        mock_instance.chat.completions.create.return_value = mock_response
        mock_client.return_value = mock_instance
        yield mock_instance