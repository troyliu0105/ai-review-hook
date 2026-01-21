"""Core AI code review logic using OpenAI API with function calling."""

import json
import sys
from typing import Any, Dict, List, Optional

from openai import OpenAI

from .git_utils import get_staged_diff, get_staged_files
from .tools import TOOL_DEFINITIONS, execute_tool


class CodeReviewer:
    """AI-powered code reviewer using OpenAI API with function calling."""

    def __init__(
        self,
        api_key: str,
        model: str = "gpt-4o",
        base_url: str = "https://api.openai.com/v1",
        max_iterations: int = 5,
        severity_threshold: str = "warning",
    ):
        """Initialize the code reviewer.

        Args:
            api_key: OpenAI API key
            model: OpenAI model name
            base_url: API base URL
            max_iterations: Maximum function calling iterations
            severity_threshold: Minimum severity to block commits ("error", "warning", "info")
        """
        self.client = OpenAI(api_key=api_key, base_url=base_url)
        self.model = model
        self.base_url = base_url
        self.max_iterations = max_iterations
        self.severity_threshold = severity_threshold

        # Severity levels mapping
        self.severity_levels = {"error": 3, "warning": 2, "info": 1}
        self.min_severity_level = self.severity_levels.get(severity_threshold, 2)

    def review_code(self, ignore_patterns: Optional[List[str]] = None) -> Dict[str, Any]:
        """Perform AI code review on staged changes.

        Args:
            ignore_patterns: File patterns to ignore

        Returns:
            Review result dict with issues and recommendation
        """
        try:
            # Get staged files and diff
            staged_files = get_staged_files()
            if not staged_files:
                return {
                    "passed": True,
                    "message": "No staged changes to review",
                    "issues": [],
                }

            # Filter out ignored files
            if ignore_patterns:
                staged_files = self._filter_files(staged_files, ignore_patterns)

            if not staged_files:
                return {
                    "passed": True,
                    "message": "All staged files are ignored",
                    "issues": [],
                }

            # Get staged diff
            diff_content = get_staged_diff()

            # Perform AI review
            review_result = self._perform_ai_review(diff_content, staged_files)

            # Check if review passed based on severity threshold
            passed = self._check_review_passed(review_result)

            return {
                "passed": passed,
                "issues": review_result.get("issues", []),
                "message": review_result.get("summary", ""),
                "review_details": review_result,
            }

        except Exception as e:
            return {
                "passed": False,
                "message": f"Review failed: {str(e)}",
                "issues": [
                    {
                        "severity": "error",
                        "message": f"Review process failed: {str(e)}",
                        "file": None,
                        "line": None,
                    }
                ],
                "review_details": {},
            }

    def _filter_files(self, files: List[str], ignore_patterns: List[str]) -> List[str]:
        """Filter out files matching ignore patterns."""
        import fnmatch

        filtered = []
        for file_path in files:
            should_ignore = False
            for pattern in ignore_patterns:
                if fnmatch.fnmatch(file_path, pattern):
                    should_ignore = True
                    break
            if not should_ignore:
                filtered.append(file_path)
        return filtered

    def _perform_ai_review(self, diff_content: str, staged_files: List[str]) -> Dict[str, Any]:
        """Perform AI review using OpenAI API with function calling."""
        # Build initial prompt
        system_prompt = self._build_system_prompt(staged_files)

        messages = [
            {"role": "system", "content": system_prompt},
            {
                "role": "user",
                "content": f"Please review the following code changes:\n\n```diff\n{diff_content}\n```",
            },
        ]

        # Function calling loop
        for iteration in range(self.max_iterations):
            try:
                response = self.client.chat.completions.create(
                    model=self.model,
                    messages=messages,
                    tools=TOOL_DEFINITIONS,
                    tool_choice="auto",
                )

                message = response.choices[0].message

                # Add assistant's response to conversation
                messages.append(message)

                # Check if assistant wants to call tools
                if not message.tool_calls:
                    # No more tool calls, get final response
                    break

                # Execute tool calls
                for tool_call in message.tool_calls:
                    tool_name = tool_call.function.name
                    arguments = json.loads(tool_call.function.arguments)

                    # Execute the tool
                    tool_result = execute_tool(tool_name, arguments)

                    # Add tool result to conversation
                    messages.append(
                        {
                            "role": "tool",
                            "tool_call_id": tool_call.id,
                            "content": json.dumps(tool_result),
                        }
                    )

            except Exception as e:
                return {
                    "issues": [
                        {
                            "severity": "error",
                            "message": f"AI review failed: {str(e)}",
                            "file": None,
                            "line": None,
                        }
                    ],
                    "summary": "AI review process encountered an error",
                }

        # Get final review result
        try:
            # Parse the final response as JSON
            final_response = messages[-1]["content"]
            review_result = json.loads(final_response)

            # Validate review result structure
            if not isinstance(review_result, dict):
                raise ValueError("Review result must be a dictionary")

            # Ensure required fields exist
            if "issues" not in review_result:
                review_result["issues"] = []

            if "summary" not in review_result:
                review_result["summary"] = "Review completed"

            # Validate issues structure
            validated_issues = []
            for issue in review_result["issues"]:
                if isinstance(issue, dict):
                    validated_issue = {
                        "severity": issue.get("severity", "info"),
                        "message": issue.get("message", "Unknown issue"),
                        "file": issue.get("file"),
                        "line": issue.get("line"),
                        "category": issue.get("category", "general"),
                    }
                    validated_issues.append(validated_issue)
                else:
                    # If issue is not a dict, convert to dict
                    validated_issues.append({
                        "severity": "info",
                        "message": str(issue),
                        "file": None,
                        "line": None,
                        "category": "general",
                    })

            review_result["issues"] = validated_issues

            return review_result

        except (json.JSONDecodeError, ValueError, KeyError) as e:
            # If parsing fails, create a basic review result
            return {
                "issues": [
                    {
                        "severity": "warning",
                        "message": f"Failed to parse AI review response: {str(e)}",
                        "file": None,
                        "line": None,
                        "category": "review_error",
                    }
                ],
                "summary": "AI review completed but response parsing failed",
            }

    def _build_system_prompt(self, staged_files: List[str]) -> str:
        """Build the system prompt for the AI reviewer."""
        return f"""You are an expert code reviewer. Your task is to review code changes and identify issues across multiple dimensions.

REVIEW FOCUS AREAS:
1. Security vulnerabilities (SQL injection, XSS, authentication issues, etc.)
2. Potential bugs (logic errors, null pointer exceptions, race conditions, etc.)
3. Code quality and best practices (naming, structure, maintainability, etc.)
4. Performance issues (inefficient algorithms, memory leaks, etc.)

STAGED FILES BEING REVIEWED:
{chr(10).join(f"- {file}" for file in staged_files)}

INSTRUCTIONS:
- Be thorough but practical - focus on real issues that matter
- Use the available tools (read_file, list_files, get_file_context) to gather more context when needed
- Provide specific, actionable feedback
- Use appropriate severity levels: "error" (blocking), "warning" (should fix), "info" (suggestion)

RESPONSE FORMAT:
You must respond with a valid JSON object containing:
{{
  "issues": [
    {{
      "severity": "error|warning|info",
      "message": "Clear description of the issue",
      "file": "relative/path/to/file" | null,
      "line": line_number | null,
      "category": "security|bug|quality|performance|other"
    }}
  ],
  "summary": "Brief summary of the overall review"
}}

If you need more context, use the available tools. When you have enough information, provide your final JSON response."""

    def _check_review_passed(self, review_result: Dict[str, Any]) -> bool:
        """Check if the review passed based on severity threshold."""
        issues = review_result.get("issues", [])

        # Check if any issue exceeds the severity threshold
        for issue in issues:
            severity = issue.get("severity", "info")
            severity_level = self.severity_levels.get(severity, 1)

            if severity_level >= self.min_severity_level:
                return False

        return True