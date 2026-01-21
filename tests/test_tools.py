"""Tests for tools module."""

import json
from pathlib import Path
from unittest.mock import patch

import pytest

from ai_review_hook.tools import (
    read_file,
    list_files,
    get_file_context,
    execute_tool,
    TOOL_DEFINITIONS,
)


class TestTools:
    """Test function calling tools."""

    def test_read_file_success(self, temp_git_repo: Path, sample_files):
        """Test successful file reading."""
        import os
        original_cwd = os.getcwd()
        try:
            os.chdir(temp_git_repo)
            result = read_file("example.py")
            assert result["success"] is True
            assert result["path"] == "example.py"
            assert "hello_world" in result["content"]
            assert result["lines"] > 0
        finally:
            os.chdir(original_cwd)

    def test_read_file_not_found(self, temp_git_repo: Path):
        """Test reading nonexistent file."""
        import os
        original_cwd = os.getcwd()
        try:
            os.chdir(temp_git_repo)
            result = read_file("nonexistent.py")
            assert result["success"] is False
            assert "not found" in result["error"]
        finally:
            os.chdir(original_cwd)

    def test_list_files_success(self, temp_git_repo: Path, sample_files):
        """Test successful directory listing."""
        import os
        original_cwd = os.getcwd()
        try:
            os.chdir(temp_git_repo)
            result = list_files(".")
            assert result["success"] is True
            assert "example.py" in result["files"]
            assert "README.txt" in result["files"]
        finally:
            os.chdir(original_cwd)

    def test_list_files_directory_not_found(self, temp_git_repo: Path):
        """Test listing nonexistent directory."""
        import os
        original_cwd = os.getcwd()
        try:
            os.chdir(temp_git_repo)
            result = list_files("nonexistent_dir")
            assert result["success"] is False
            assert "not found" in result["error"]
        finally:
            os.chdir(original_cwd)

    def test_get_file_context_success(self, temp_git_repo: Path, sample_files):
        """Test successful file context retrieval."""
        import os
        original_cwd = os.getcwd()
        try:
            os.chdir(temp_git_repo)
            result = get_file_context("example.py", 1, 3)
            assert result["success"] is True
            assert result["start_line"] == 1
            assert result["end_line"] == 3
            assert "def hello_world():" in result["content"]
        finally:
            os.chdir(original_cwd)

    def test_get_file_context_invalid_range(self, temp_git_repo: Path, sample_files):
        """Test invalid line range."""
        import os
        original_cwd = os.getcwd()
        try:
            os.chdir(temp_git_repo)
            result = get_file_context("example.py", 10, 5)  # start > end
            assert result["success"] is False
            assert "Invalid line range" in result["error"]
        finally:
            os.chdir(original_cwd)

    def test_get_file_context_out_of_bounds(self, temp_git_repo: Path, sample_files):
        """Test out of bounds line numbers."""
        import os
        original_cwd = os.getcwd()
        try:
            os.chdir(temp_git_repo)
            result = get_file_context("example.py", 100, 110)  # beyond file length
            assert result["success"] is False  # Should return error for out of bounds
            assert "Invalid line range" in result["error"]
        finally:
            os.chdir(original_cwd)

    def test_execute_tool_read_file(self, temp_git_repo: Path, sample_files):
        """Test execute_tool with read_file."""
        import os
        original_cwd = os.getcwd()
        try:
            os.chdir(temp_git_repo)
            result = execute_tool("read_file", {"path": "example.py"})
            assert result["success"] is True
            assert "hello_world" in result["content"]
        finally:
            os.chdir(original_cwd)

    def test_execute_tool_list_files(self, temp_git_repo: Path, sample_files):
        """Test execute_tool with list_files."""
        import os
        original_cwd = os.getcwd()
        try:
            os.chdir(temp_git_repo)
            result = execute_tool("list_files", {"directory": "."})
            assert result["success"] is True
            assert "example.py" in result["files"]
        finally:
            os.chdir(original_cwd)

    def test_execute_tool_unknown(self):
        """Test execute_tool with unknown tool."""
        result = execute_tool("unknown_tool", {})
        assert result["success"] is False
        assert "Unknown tool" in result["error"]

    def test_tool_definitions_structure(self):
        """Test TOOL_DEFINITIONS has correct structure."""
        assert isinstance(TOOL_DEFINITIONS, list)
        assert len(TOOL_DEFINITIONS) == 3  # read_file, list_files, get_file_context

        tool_names = [tool["function"]["name"] for tool in TOOL_DEFINITIONS]
        assert "read_file" in tool_names
        assert "list_files" in tool_names
        assert "get_file_context" in tool_names

        for tool in TOOL_DEFINITIONS:
            assert tool["type"] == "function"
            assert "function" in tool
            assert "name" in tool["function"]
            assert "description" in tool["function"]
            assert "parameters" in tool["function"]

    def test_tool_parameters_structure(self):
        """Test tool parameter definitions."""
        # Find read_file tool
        read_file_tool = next(
            tool for tool in TOOL_DEFINITIONS
            if tool["function"]["name"] == "read_file"
        )

        params = read_file_tool["function"]["parameters"]
        assert params["type"] == "object"
        assert "path" in params["properties"]
        assert params["properties"]["path"]["type"] == "string"
        assert "required" in params
        assert "path" in params["required"]