# AI Review Hook

AI-powered pre-commit hook for intelligent code review using OpenAI API with function calling capabilities.

## Features

- 🤖 Uses OpenAI API with function calling to enable LLM to request additional context
- 🔍 Comprehensive code review covering security, bugs, and best practices
- ⚡ Fast pre-commit integration
- 🎯 Configurable severity levels and review focus
- 🛠️ Supports custom API endpoints and models

## Installation

### As a pre-commit hook

**Requirements:** pre-commit >= 2.9.0

Add to your `.pre-commit-config.yaml`:

```yaml
repos:
  - repo: https://github.com/troyliu0105/ai-review-hook
    rev: v0.1.0
    hooks:
      - id: ai-review
        args:
          - --model=gpt-4o
          - --base-url=https://api.openai.com/v1
          - --api-key=${OPENAI_API_KEY}
          - --max-iterations=5
          - --severity=warning
```

Then install the hook:

```bash
pre-commit install
```

### Manual installation

```bash
pip install ai-review-hook
```

## Configuration

All configuration is passed via command line arguments in `.pre-commit-config.yaml`:

| Parameter | Description | Default |
|-----------|-------------|---------|
| `--model` | OpenAI model name | `gpt-4o` |
| `--base-url` | API base URL | `https://api.openai.com/v1` |
| `--api-key` | API Key (supports `${ENV_VAR}` syntax) | Required |
| `--max-iterations` | Maximum function calling iterations | `5` |
| `--severity` | Minimum severity level to block commits | `warning` |
| `--ignore` | File patterns to ignore (can be used multiple times) | None |

## Environment Variables

Set your OpenAI API key:

```bash
export OPENAI_API_KEY="your-api-key-here"
```

## How it works

1. Extracts diff from staged git files
2. Sends to OpenAI API with function calling tools
3. LLM can request to read complete files for better context
4. Generates comprehensive review report
5. Blocks commit if issues found above severity threshold

## Development

```bash
git clone https://github.com/troyliu0105/ai-review-hook
cd ai-review-hook
pip install -e ".[dev]"
```

## Testing

Run the test suite:

```bash
pytest
```

Run with coverage:

```bash
pytest --cov=ai_review_hook --cov-report=html
```

## License

MIT License