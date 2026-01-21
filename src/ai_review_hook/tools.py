"""Function calling tools for AI code review."""

import os
from pathlib import Path
from typing import Any, Dict, List, Optional

from .git_utils import get_file_content, get_git_root


def read_file(path: str) -> Dict[str, Any]:
    """Read the complete content of a file.

    Args:
        path: File path relative to git root

    Returns:
        Dict containing file content or error information
    """
    try:
        # Get git root to make path absolute
        git_root = get_git_root()
        if git_root:
            full_path = os.path.join(git_root, path)
        else:
            full_path = path

        # Try to read from working directory first
        content = get_file_content(full_path, staged=False)

        if content is None:
            # If not in working directory, try staged version
            content = get_file_content(path, staged=True)

        if content is None:
            return {
                "success": False,
                "error": f"File not found: {path}",
                "path": path,
            }

        return {
            "success": True,
            "path": path,
            "content": content,
            "lines": len(content.splitlines()),
        }

    except Exception as e:
        return {
            "success": False,
            "error": f"Error reading file {path}: {str(e)}",
            "path": path,
        }


def list_files(directory: str = ".") -> Dict[str, Any]:
    """List files in a directory.

    Args:
        directory: Directory path relative to git root (default: ".")

    Returns:
        Dict containing file list or error information
    """
    try:
        # Get git root
        git_root = get_git_root()
        if git_root:
            full_dir = os.path.join(git_root, directory)
        else:
            full_dir = directory

        path_obj = Path(full_dir)
        if not path_obj.exists():
            return {
                "success": False,
                "error": f"Directory not found: {directory}",
                "directory": directory,
            }

        if not path_obj.is_dir():
            return {
                "success": False,
                "error": f"Path is not a directory: {directory}",
                "directory": directory,
            }

        # List files and directories
        files = []
        directories = []

        for item in path_obj.iterdir():
            if item.is_file():
                files.append(item.name)
            elif item.is_dir():
                directories.append(item.name)

        return {
            "success": True,
            "directory": directory,
            "files": sorted(files),
            "subdirectories": sorted(directories),
        }

    except Exception as e:
        return {
            "success": False,
            "error": f"Error listing directory {directory}: {str(e)}",
            "directory": directory,
        }


def get_file_context(path: str, start_line: int, end_line: int) -> Dict[str, Any]:
    """Get specific lines from a file.

    Args:
        path: File path relative to git root
        start_line: Starting line number (1-indexed)
        end_line: Ending line number (1-indexed, inclusive)

    Returns:
        Dict containing file context or error information
    """
    try:
        # Read the complete file first
        file_result = read_file(path)
        if not file_result["success"]:
            return file_result

        content = file_result["content"]
        lines = content.splitlines()

        # Validate line numbers
        total_lines = len(lines)
        if start_line < 1 or end_line < 1 or start_line > total_lines or end_line > total_lines or start_line > end_line:
            return {
                "success": False,
                "error": f"Invalid line range: {start_line}-{end_line} (file has {total_lines} lines)",
                "path": path,
            }

        # Extract the requested lines (convert to 0-indexed)
        selected_lines = lines[start_line - 1 : end_line]

        return {
            "success": True,
            "path": path,
            "start_line": start_line,
            "end_line": end_line,
            "total_lines": total_lines,
            "content": "\n".join(selected_lines),
            "line_count": len(selected_lines),
        }

    except Exception as e:
        return {
            "success": False,
            "error": f"Error getting file context {path}:{start_line}-{end_line}: {str(e)}",
            "path": path,
        }


# Tool definitions for OpenAI function calling
TOOL_DEFINITIONS = [
    {
        "type": "function",
        "function": {
            "name": "read_file",
            "description": "Read the complete content of a file to understand its full context",
            "parameters": {
                "type": "object",
                "properties": {
                    "path": {
                        "type": "string",
                        "description": "File path relative to the git repository root",
                    }
                },
                "required": ["path"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "list_files",
            "description": "List files and subdirectories in a directory",
            "parameters": {
                "type": "object",
                "properties": {
                    "directory": {
                        "type": "string",
                        "description": "Directory path relative to the git repository root (default: current directory)",
                        "default": ".",
                    }
                },
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "get_file_context",
            "description": "Get specific lines from a file to focus on particular code sections",
            "parameters": {
                "type": "object",
                "properties": {
                    "path": {
                        "type": "string",
                        "description": "File path relative to the git repository root",
                    },
                    "start_line": {
                        "type": "integer",
                        "description": "Starting line number (1-indexed)",
                    },
                    "end_line": {
                        "type": "integer",
                        "description": "Ending line number (1-indexed, inclusive)",
                    },
                },
                "required": ["path", "start_line", "end_line"],
            },
        },
    },
]


def execute_tool(tool_name: str, arguments: Dict[str, Any]) -> Dict[str, Any]:
    """Execute a tool function by name with given arguments."""
    tools = {
        "read_file": read_file,
        "list_files": list_files,
        "get_file_context": get_file_context,
    }

    if tool_name not in tools:
        return {
            "success": False,
            "error": f"Unknown tool: {tool_name}",
        }

    try:
        return tools[tool_name](**arguments)
    except Exception as e:
        return {
            "success": False,
            "error": f"Error executing tool {tool_name}: {str(e)}",
        }