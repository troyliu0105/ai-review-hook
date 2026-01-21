"""Tests for reviewer module."""

import json
from unittest.mock import MagicMock, patch

import pytest

from ai_review_hook.reviewer import CodeReviewer


class TestCodeReviewer:
    """Test CodeReviewer class."""

    def test_init(self):
        """Test CodeReviewer initialization."""
        reviewer = CodeReviewer(
            api_key="test-key",
            model="gpt-4o",
            base_url="https://api.example.com/v1",
            max_iterations=3,
            severity_threshold="warning"
        )

        assert reviewer.model == "gpt-4o"
        assert reviewer.base_url == "https://api.example.com/v1"
        assert reviewer.max_iterations == 3
        assert reviewer.severity_threshold == "warning"
        assert reviewer.min_severity_level == 2  # warning level

    def test_severity_levels_mapping(self):
        """Test severity level mappings."""
        reviewer = CodeReviewer("test-key")

        # Test different severity thresholds
        assert CodeReviewer("test-key", severity_threshold="error").min_severity_level == 3
        assert CodeReviewer("test-key", severity_threshold="warning").min_severity_level == 2
        assert CodeReviewer("test-key", severity_threshold="info").min_severity_level == 1

    @patch("ai_review_hook.reviewer.get_staged_files")
    @patch("ai_review_hook.reviewer.get_staged_diff")
    def test_review_code_no_staged_files(self, mock_get_diff, mock_get_files, mock_openai_api):
        """Test review_code with no staged files."""
        mock_get_files.return_value = []

        reviewer = CodeReviewer("test-key")
        result = reviewer.review_code()

        assert result["passed"] is True
        assert "No staged changes" in result["message"]
        assert result["issues"] == []

        # Should not call get_staged_diff or OpenAI API
        mock_get_diff.assert_not_called()

    @patch("ai_review_hook.reviewer.get_staged_files")
    @patch("ai_review_hook.reviewer.get_staged_diff")
    @patch("ai_review_hook.reviewer.CodeReviewer._perform_ai_review")
    def test_review_code_with_files_passed(self, mock_perform_review, mock_get_diff, mock_get_files):
        """Test successful review that passes."""
        mock_get_files.return_value = ["example.py"]
        mock_get_diff.return_value = "diff content"
        mock_perform_review.return_value = {
            "issues": [
                {
                    "severity": "info",
                    "message": "Consider adding type hints",
                    "file": "example.py",
                    "line": 1,
                    "category": "quality"
                }
            ],
            "summary": "Review completed successfully"
        }

        reviewer = CodeReviewer("test-key")
        result = reviewer.review_code()

        assert result["passed"] is True
        assert "issues" in result
        assert "review_details" in result

    @patch("ai_review_hook.reviewer.get_staged_files")
    @patch("ai_review_hook.reviewer.get_staged_diff")
    @patch("ai_review_hook.reviewer.CodeReviewer._perform_ai_review")
    def test_review_code_with_ignored_files(self, mock_perform_review, mock_get_diff, mock_get_files):
        """Test review_code with ignored files."""
        mock_get_files.return_value = ["example.py", "test.log", "*.tmp"]
        mock_get_diff.return_value = "diff content"
        mock_perform_review.return_value = {
            "issues": [],
            "summary": "No issues found"
        }

        reviewer = CodeReviewer("test-key")
        result = reviewer.review_code(ignore_patterns=["*.log", "*.tmp"])

        # Should filter out ignored files and process remaining ones
        assert result["passed"] is True

    @patch("ai_review_hook.reviewer.get_staged_files")
    @patch("ai_review_hook.reviewer.get_staged_diff")
    def test_review_code_api_error(self, mock_get_diff, mock_get_files, mock_openai_api):
        """Test review_code with API error."""
        mock_get_files.return_value = ["example.py"]
        mock_get_diff.return_value = "diff content"

        # Mock API failure
        mock_openai_api.chat.completions.create.side_effect = Exception("API Error")

        reviewer = CodeReviewer("test-key")
        result = reviewer.review_code()

        assert result["passed"] is False
        assert "AI review process encountered an error" in result["message"]
        assert len(result["issues"]) > 0
        assert result["issues"][0]["severity"] == "error"

    def test_filter_files(self):
        """Test file filtering functionality."""
        reviewer = CodeReviewer("test-key")

        files = ["script.py", "test.py", "data.json", "temp.log", "cache.tmp"]
        ignore_patterns = ["*.log", "*.tmp", "test.py"]

        filtered = reviewer._filter_files(files, ignore_patterns)

        assert "script.py" in filtered
        assert "data.json" in filtered
        assert "test.py" not in filtered
        assert "temp.log" not in filtered
        assert "cache.tmp" not in filtered

    def test_check_review_passed(self):
        """Test review passed checking."""
        reviewer = CodeReviewer("test-key", severity_threshold="warning")

        # Test with issues below threshold
        result_info = {
            "issues": [
                {"severity": "info", "message": "Minor issue"}
            ]
        }
        assert reviewer._check_review_passed(result_info) is True

        # Test with issues at threshold
        result_warning = {
            "issues": [
                {"severity": "warning", "message": "Warning issue"}
            ]
        }
        assert reviewer._check_review_passed(result_warning) is False

        # Test with issues above threshold
        result_error = {
            "issues": [
                {"severity": "error", "message": "Error issue"}
            ]
        }
        assert reviewer._check_review_passed(result_error) is False

    def test_build_system_prompt(self):
        """Test system prompt building."""
        reviewer = CodeReviewer("test-key")
        staged_files = ["src/main.py", "tests/test_utils.py"]

        prompt = reviewer._build_system_prompt(staged_files)

        assert "expert code reviewer" in prompt
        assert "Security vulnerabilities" in prompt
        assert "src/main.py" in prompt
        assert "tests/test_utils.py" in prompt
        assert "provide your final JSON response" in prompt

    @patch("ai_review_hook.reviewer.CodeReviewer._perform_ai_review")
    @patch("ai_review_hook.reviewer.get_staged_files")
    @patch("ai_review_hook.reviewer.get_staged_diff")
    def test_review_code_integration(self, mock_get_diff, mock_get_files, mock_perform_review):
        """Test full review_code integration."""
        mock_get_files.return_value = ["example.py"]
        mock_get_diff.return_value = "diff content"

        mock_perform_review.return_value = {
            "issues": [
                {
                    "severity": "warning",
                    "message": "Test issue",
                    "file": "example.py",
                    "line": 10,
                    "category": "quality"
                }
            ],
            "summary": "Review completed with issues"
        }

        reviewer = CodeReviewer("test-key", severity_threshold="error")
        result = reviewer.review_code()

        # Since severity is "error" and issue is "warning", should pass
        assert result["passed"] is True
        assert len(result["issues"]) == 1
        assert result["issues"][0]["severity"] == "warning"