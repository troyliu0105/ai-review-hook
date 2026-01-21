"""Tests for git_utils module."""

import subprocess
from pathlib import Path

import pytest

from ai_review_hook.git_utils import (
    get_staged_files,
    get_staged_diff,
    get_file_content,
    get_git_root,
    is_git_repository,
    run_git_command,
)


class TestGitUtils:
    """Test git utility functions."""

    def test_run_git_command_success(self):
        """Test successful git command execution."""
        # This should work in any directory
        result = run_git_command(["--version"])
        assert "git version" in result

    def test_run_git_command_failure(self):
        """Test git command failure handling."""
        with pytest.raises(subprocess.CalledProcessError):
            run_git_command(["invalid-command"])

    def test_is_git_repository_in_repo(self, temp_git_repo: Path):
        """Test is_git_repository returns True in a git repo."""
        # Change to the temp repo directory
        import os
        original_cwd = os.getcwd()
        try:
            os.chdir(temp_git_repo)
            assert is_git_repository() is True
        finally:
            os.chdir(original_cwd)

    def test_is_git_repository_outside_repo(self, tmp_path: Path):
        """Test is_git_repository returns False outside git repo."""
        import os
        original_cwd = os.getcwd()
        try:
            os.chdir(tmp_path)
            assert is_git_repository() is False
        finally:
            os.chdir(original_cwd)

    def test_get_git_root_in_repo(self, temp_git_repo: Path):
        """Test get_git_root returns correct path in git repo."""
        import os
        original_cwd = os.getcwd()
        try:
            os.chdir(temp_git_repo)
            root = get_git_root()
            assert root == str(temp_git_repo)
        finally:
            os.chdir(original_cwd)

    def test_get_git_root_outside_repo(self, tmp_path: Path):
        """Test get_git_root returns None outside git repo."""
        import os
        original_cwd = os.getcwd()
        try:
            os.chdir(tmp_path)
            root = get_git_root()
            assert root is None
        finally:
            os.chdir(original_cwd)

    def test_get_staged_files_with_files(self, temp_git_repo: Path, sample_files):
        """Test get_staged_files returns staged files."""
        import os
        original_cwd = os.getcwd()
        try:
            os.chdir(temp_git_repo)
            files = get_staged_files()
            assert "example.py" in files
            assert "README.txt" in files
        finally:
            os.chdir(original_cwd)

    def test_get_staged_files_no_staged(self, temp_git_repo: Path):
        """Test get_staged_files returns empty list when nothing is staged."""
        import os
        original_cwd = os.getcwd()
        try:
            os.chdir(temp_git_repo)
            # Unstage everything
            subprocess.run(
                ["git", "reset"],
                cwd=temp_git_repo,
                check=True,
                capture_output=True,
            )
            files = get_staged_files()
            assert files == []
        finally:
            os.chdir(original_cwd)

    def test_get_staged_diff_with_changes(self, temp_git_repo: Path, sample_files):
        """Test get_staged_diff returns diff content."""
        import os
        original_cwd = os.getcwd()
        try:
            os.chdir(temp_git_repo)
            diff = get_staged_diff()
            assert "example.py" in diff
            assert "README.txt" in diff
            assert len(diff) > 0
        finally:
            os.chdir(original_cwd)

    def test_get_file_content_working_directory(self, temp_git_repo: Path, sample_files):
        """Test get_file_content from working directory."""
        import os
        original_cwd = os.getcwd()
        try:
            os.chdir(temp_git_repo)
            # First commit the files so we can test staged vs working
            subprocess.run(
                ["git", "commit", "-m", "Initial commit"],
                cwd=temp_git_repo,
                check=True,
                capture_output=True,
            )

            # Modify a file
            example_file = temp_git_repo / "example.py"
            original_content = example_file.read_text()
            example_file.write_text(original_content + "\n# Added line")

            # Get working directory content
            content = get_file_content("example.py", staged=False)
            assert content is not None
            assert "# Added line" in content

            # Get staged content (should be original)
            staged_content = get_file_content("example.py", staged=True)
            assert staged_content is not None
            assert "# Added line" not in staged_content
        finally:
            os.chdir(original_cwd)

    def test_get_file_content_nonexistent(self, temp_git_repo: Path):
        """Test get_file_content for nonexistent file."""
        import os
        original_cwd = os.getcwd()
        try:
            os.chdir(temp_git_repo)
            content = get_file_content("nonexistent.py", staged=False)
            assert content is None
        finally:
            os.chdir(original_cwd)