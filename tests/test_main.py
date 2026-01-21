"""Tests for main module."""

import os
from unittest.mock import patch

import pytest
from click.testing import CliRunner

from ai_review_hook.main import expand_env_vars, main


class TestMain:
    """Test main CLI functions."""

    def test_expand_env_vars_no_vars(self):
        """Test expand_env_vars with no environment variables."""
        result = expand_env_vars("simple text")
        assert result == "simple text"

    def test_expand_env_vars_simple(self):
        """Test expand_env_vars with simple environment variable."""
        os.environ["TEST_VAR"] = "expanded_value"
        try:
            result = expand_env_vars("${TEST_VAR}")
            assert result == "expanded_value"
        finally:
            del os.environ["TEST_VAR"]

    def test_expand_env_vars_missing(self):
        """Test expand_env_vars with missing environment variable."""
        result = expand_env_vars("${MISSING_VAR}")
        assert result == "${MISSING_VAR}"  # Should keep original if not found

    def test_expand_env_vars_multiple(self):
        """Test expand_env_vars with multiple variables."""
        os.environ["VAR1"] = "value1"
        os.environ["VAR2"] = "value2"
        try:
            result = expand_env_vars("${VAR1} and ${VAR2}")
            assert result == "value1 and value2"
        finally:
            del os.environ["VAR1"]
            del os.environ["VAR2"]

    def test_expand_env_vars_mixed(self):
        """Test expand_env_vars with mixed content."""
        os.environ["API_KEY"] = "secret123"
        try:
            result = expand_env_vars("api-key=${API_KEY}&format=json")
            assert result == "api-key=secret123&format=json"
        finally:
            del os.environ["API_KEY"]

    @patch("ai_review_hook.main.is_git_repository")
    def test_cli_not_in_git_repo(self, mock_is_git_repo):
        """Test CLI when not in git repository."""
        mock_is_git_repo.return_value = False

        runner = CliRunner()
        result = runner.invoke(main, ["--api-key", "test-key"])

        assert result.exit_code == 1
        assert "Not in a git repository" in result.output

    @patch("ai_review_hook.main.is_git_repository")
    @patch("ai_review_hook.main.CodeReviewer")
    def test_cli_successful_review(self, mock_reviewer_class, mock_is_git_repo):
        """Test successful CLI review."""
        mock_is_git_repo.return_value = True

        # Mock reviewer instance and its method
        mock_reviewer_instance = mock_reviewer_class.return_value
        mock_reviewer_instance.review_code.return_value = {
            "passed": True,
            "issues": [],
            "message": "Review passed"
        }

        runner = CliRunner()
        result = runner.invoke(main, [
            "--api-key", "test-key",
            "--model", "gpt-4o",
            "--max-iterations", "3"
        ])

        assert result.exit_code == 0
        assert "Review passed" in result.output

        # Verify reviewer was created with correct parameters
        mock_reviewer_class.assert_called_once_with(
            api_key="test-key",
            model="gpt-4o",
            base_url="https://api.openai.com/v1",
            max_iterations=3,
            severity_threshold="warning"
        )

    @patch("ai_review_hook.main.is_git_repository")
    @patch("ai_review_hook.main.CodeReviewer")
    def test_cli_failed_review(self, mock_reviewer_class, mock_is_git_repo):
        """Test CLI review that fails."""
        mock_is_git_repo.return_value = True

        mock_reviewer_instance = mock_reviewer_class.return_value
        mock_reviewer_instance.review_code.return_value = {
            "passed": False,
            "issues": [
                {
                    "severity": "error",
                    "message": "Critical issue found",
                    "file": "bad.py",
                    "line": 42
                }
            ],
            "message": "Review failed"
        }

        runner = CliRunner()
        result = runner.invoke(main, ["--api-key", "test-key"])

        assert result.exit_code == 1
        assert "Review failed" in result.output

    @patch("ai_review_hook.main.is_git_repository")
    def test_cli_invalid_api_key(self, mock_is_git_repo):
        """Test CLI with invalid API key."""
        mock_is_git_repo.return_value = True

        runner = CliRunner()
        result = runner.invoke(main, ["--api-key", "${NONEXISTENT_VAR}"])

        assert result.exit_code == 2  # Click parameter validation error
        assert "Invalid value" in result.output

    @patch("ai_review_hook.main.is_git_repository")
    def test_cli_missing_api_key(self, mock_is_git_repo):
        """Test CLI with missing API key."""
        mock_is_git_repo.return_value = True

        runner = CliRunner()
        result = runner.invoke(main, [])

        assert result.exit_code == 2
        assert "Missing option" in result.output
        assert "--api-key" in result.output

    @patch("ai_review_hook.main.is_git_repository")
    @patch("ai_review_hook.main.CodeReviewer")
    def test_cli_with_ignore_patterns(self, mock_reviewer_class, mock_is_git_repo):
        """Test CLI with ignore patterns."""
        mock_is_git_repo.return_value = True

        mock_reviewer_instance = mock_reviewer_class.return_value
        mock_reviewer_instance.review_code.return_value = {
            "passed": True,
            "issues": [],
            "message": "Review passed"
        }

        runner = CliRunner()
        result = runner.invoke(main, [
            "--api-key", "test-key",
            "--ignore", "*.log",
            "--ignore", "*.tmp"
        ])

        assert result.exit_code == 0

        # Verify ignore patterns were passed to review_code
        mock_reviewer_instance.review_code.assert_called_once_with(
            ignore_patterns=["*.log", "*.tmp"]
        )

    @patch("ai_review_hook.main.is_git_repository")
    @patch("ai_review_hook.main.CodeReviewer")
    def test_cli_verbose_output(self, mock_reviewer_class, mock_is_git_repo):
        """Test CLI with verbose output."""
        mock_is_git_repo.return_value = True

        mock_reviewer_instance = mock_reviewer_class.return_value
        mock_reviewer_instance.review_code.return_value = {
            "passed": True,
            "issues": [],
            "message": "Review passed"
        }

        runner = CliRunner()
        result = runner.invoke(main, [
            "--api-key", "test-key",
            "--verbose"
        ])

        assert result.exit_code == 0
        assert "Configuration" in result.output
        assert "gpt-4o" in result.output

    def test_cli_help(self):
        """Test CLI help output."""
        runner = CliRunner()
        result = runner.invoke(main, ["--help"])

        assert result.exit_code == 0
        assert "AI-powered pre-commit code review" in result.output
        assert "--api-key" in result.output
        assert "--model" in result.output
        assert "--severity" in result.output

    @patch("ai_review_hook.main.is_git_repository")
    @patch("ai_review_hook.main.CodeReviewer")
    def test_cli_exception_handling(self, mock_reviewer_class, mock_is_git_repo):
        """Test CLI exception handling."""
        mock_is_git_repo.return_value = True

        mock_reviewer_instance = mock_reviewer_class.return_value
        mock_reviewer_instance.review_code.side_effect = Exception("Unexpected error")

        runner = CliRunner()
        result = runner.invoke(main, ["--api-key", "test-key"])

        assert result.exit_code == 1
        assert "Unexpected error" in result.output