# Implementation Plan

This document provides a step-by-step guide for building dspy-code, a simplified AI coding agent using DSPy and Textual.

## Overview

| Phase | Focus | Deliverable |
|-------|-------|-------------|
| 1 | Project Setup | Working dev environment |
| 2 | Core Tools | All 6 tools working |
| 3 | Agent Core | Streaming ReAct agent |
| 4 | Basic TUI | Minimal terminal interface |
| 5 | Full TUI | Complete interface with all features |
| 6 | Polish | Error handling, permissions, testing |

---

## Phase 1: Project Setup

### Step 1.1: Initialize Repository

```bash
cd /Users/jpablo/GitHub/dspy-code
git init
```

### Step 1.2: Create pyproject.toml

```toml
# pyproject.toml
[project]
name = "dspy-code"
version = "0.1.0"
description = "AI coding agent built with DSPy and Textual"
readme = "README.md"
requires-python = ">=3.11"
license = { text = "MIT" }
authors = [{ name = "Your Name" }]

dependencies = [
    "dspy>=2.6.0",
    "textual>=0.89.0",
    "aiofiles>=24.1.0",
    "rich>=13.9.0",
]

[project.optional-dependencies]
dev = [
    "pytest>=8.0",
    "pytest-asyncio>=0.24",
    "ruff>=0.8.0",
    "mypy>=1.13",
]

[project.scripts]
dspy-code = "dspy_code.__main__:main"

[build-system]
requires = ["hatchling"]
build-backend = "hatchling.build"

[tool.hatch.build.targets.wheel]
packages = ["src/dspy_code"]

[tool.pytest.ini_options]
asyncio_mode = "auto"
testpaths = ["tests"]

[tool.ruff]
line-length = 120
target-version = "py311"

[tool.ruff.format]
quote-style = "double"

[tool.mypy]
python_version = "3.11"
strict = true
```

### Step 1.3: Create Directory Structure

```bash
mkdir -p src/dspy_code/{agent,tools,tui,utils}
mkdir -p tests
touch src/dspy_code/__init__.py
touch src/dspy_code/agent/__init__.py
touch src/dspy_code/tools/__init__.py
touch src/dspy_code/tui/__init__.py
touch src/dspy_code/utils/__init__.py
```

### Step 1.4: Install Dependencies

```bash
# Create virtual environment
python -m venv .venv
source .venv/bin/activate

# Install in development mode
pip install -e ".[dev]"

# Verify DSPy
python -c "import dspy; print(dspy.__version__)"
```

### Step 1.5: Environment Setup

```bash
# .env (add to .gitignore)
ANTHROPIC_API_KEY=your-key-here
OPENAI_API_KEY=optional-key-here

# .gitignore
.venv/
.env
__pycache__/
*.pyc
.pytest_cache/
.mypy_cache/
.ruff_cache/
dist/
*.egg-info/
```

**Checkpoint**: Project structure created, dependencies installed.

---

## Phase 2: Core Tools

### Step 2.1: Bash Tool

Create `src/dspy_code/tools/bash.py`:

```python
import asyncio
from typing import Optional

async def bash(
    command: str,
    timeout: int = 120,
    cwd: Optional[str] = None,
) -> str:
    """Execute a shell command and return the output.

    Use this for running system commands like git, npm, python, etc.
    For file operations, prefer read_file, write_file, or edit_file.

    Args:
        command: The shell command to execute
        timeout: Maximum seconds to wait (default 120)
        cwd: Working directory (optional)

    Returns:
        Combined stdout and stderr output
    """
    try:
        proc = await asyncio.create_subprocess_shell(
            command,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
            cwd=cwd,
        )

        try:
            stdout, stderr = await asyncio.wait_for(
                proc.communicate(), timeout=timeout
            )
        except asyncio.TimeoutError:
            proc.kill()
            await proc.wait()
            return f"Error: Command timed out after {timeout}s"

        output = stdout.decode(errors="replace")
        errors = stderr.decode(errors="replace")
        result = output + errors

        if proc.returncode != 0:
            result += f"\n[Exit code: {proc.returncode}]"

        # Truncate long output
        if len(result) > 30000:
            result = result[:30000] + "\n... (truncated)"

        return result.strip() or "(no output)"

    except Exception as e:
        return f"Error: {e}"
```

**Test**:
```python
# tests/test_bash.py
import pytest
from dspy_code.tools.bash import bash

@pytest.mark.asyncio
async def test_bash_echo():
    result = await bash("echo hello")
    assert "hello" in result

@pytest.mark.asyncio
async def test_bash_timeout():
    result = await bash("sleep 10", timeout=1)
    assert "timed out" in result.lower()
```

### Step 2.2: Read File Tool

Create `src/dspy_code/tools/read.py`:

```python
import aiofiles
from pathlib import Path
from typing import Optional

async def read_file(
    file_path: str,
    offset: Optional[int] = None,
    limit: Optional[int] = None,
) -> str:
    """Read the contents of a file with line numbers.

    Args:
        file_path: Absolute path to the file
        offset: Starting line number (1-indexed)
        limit: Maximum lines to read

    Returns:
        File contents with line numbers
    """
    path = Path(file_path)

    if not path.exists():
        return f"Error: File not found: {file_path}"
    if not path.is_file():
        return f"Error: Not a file: {file_path}"

    try:
        async with aiofiles.open(path, encoding="utf-8", errors="replace") as f:
            lines = await f.readlines()

        start = (offset - 1) if offset and offset > 0 else 0
        end = (start + limit) if limit else len(lines)
        selected = lines[start:end]

        result = []
        for i, line in enumerate(selected, start=start + 1):
            if len(line) > 2000:
                line = line[:2000] + "..."
            result.append(f"{i:6}\t{line.rstrip()}")

        return "\n".join(result) or "(empty file)"

    except Exception as e:
        return f"Error: {e}"
```

### Step 2.3: Write File Tool

Create `src/dspy_code/tools/write.py`:

```python
import aiofiles
from pathlib import Path

async def write_file(file_path: str, content: str) -> str:
    """Write content to a file, creating directories if needed.

    Args:
        file_path: Absolute path to write to
        content: Content to write

    Returns:
        Confirmation message
    """
    path = Path(file_path)

    try:
        path.parent.mkdir(parents=True, exist_ok=True)

        async with aiofiles.open(path, "w", encoding="utf-8") as f:
            await f.write(content)

        return f"Wrote {len(content)} bytes to {file_path}"

    except Exception as e:
        return f"Error: {e}"
```

### Step 2.4: Edit File Tool

Create `src/dspy_code/tools/edit.py`:

```python
import aiofiles
from pathlib import Path

async def edit_file(
    file_path: str,
    old_string: str,
    new_string: str,
    replace_all: bool = False,
) -> str:
    """Edit a file by replacing text.

    Args:
        file_path: Absolute path to edit
        old_string: Text to find
        new_string: Replacement text
        replace_all: Replace all occurrences

    Returns:
        Confirmation or error message
    """
    path = Path(file_path)

    if not path.exists():
        return f"Error: File not found: {file_path}"

    try:
        async with aiofiles.open(path, encoding="utf-8") as f:
            content = await f.read()

        count = content.count(old_string)
        if count == 0:
            return f"Error: Text not found in {file_path}"
        if count > 1 and not replace_all:
            return f"Error: Found {count} matches. Use replace_all=True or be more specific."

        if replace_all:
            new_content = content.replace(old_string, new_string)
        else:
            new_content = content.replace(old_string, new_string, 1)

        async with aiofiles.open(path, "w", encoding="utf-8") as f:
            await f.write(new_content)

        replaced = count if replace_all else 1
        return f"Replaced {replaced} occurrence(s) in {file_path}"

    except Exception as e:
        return f"Error: {e}"
```

### Step 2.5: Glob Tool

Create `src/dspy_code/tools/glob.py`:

```python
from pathlib import Path
from typing import Optional
import os

async def glob_files(
    pattern: str,
    path: Optional[str] = None,
    limit: int = 100,
) -> str:
    """Find files matching a glob pattern.

    Args:
        pattern: Glob pattern (e.g., "**/*.py")
        path: Directory to search (default: cwd)
        limit: Max results

    Returns:
        Newline-separated file paths
    """
    search_path = Path(path) if path else Path.cwd()

    if not search_path.exists():
        return f"Error: Directory not found: {search_path}"

    try:
        matches = []
        for match in search_path.glob(pattern):
            if match.is_file():
                try:
                    matches.append(str(match.relative_to(search_path)))
                except ValueError:
                    matches.append(str(match))
            if len(matches) >= limit:
                break

        if not matches:
            return f"No files match '{pattern}'"

        # Sort by modification time
        matches.sort(
            key=lambda p: os.path.getmtime(search_path / p),
            reverse=True,
        )

        result = "\n".join(matches)
        if len(matches) >= limit:
            result += f"\n... (limited to {limit})"
        return result

    except Exception as e:
        return f"Error: {e}"
```

### Step 2.6: Grep Tool

Create `src/dspy_code/tools/grep.py`:

```python
import asyncio
from typing import Optional

async def grep(
    pattern: str,
    path: Optional[str] = None,
    glob: Optional[str] = None,
    context: int = 0,
    max_results: int = 50,
) -> str:
    """Search for a pattern in files using ripgrep.

    Args:
        pattern: Regex pattern to search
        path: File or directory to search
        glob: Filter files by pattern (e.g., "*.py")
        context: Lines of context around matches
        max_results: Maximum matches

    Returns:
        Matching lines with file:line format
    """
    cmd_parts = ["rg", "--no-heading", "-n"]

    if context > 0:
        cmd_parts.extend(["-C", str(context)])
    if glob:
        cmd_parts.extend(["--glob", glob])

    cmd_parts.extend(["-m", str(max_results), pattern, path or "."])
    cmd = " ".join(cmd_parts)

    try:
        proc = await asyncio.create_subprocess_shell(
            cmd,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
        )

        stdout, stderr = await asyncio.wait_for(proc.communicate(), timeout=30)
        output = stdout.decode(errors="replace")

        if proc.returncode == 1:
            return f"No matches for '{pattern}'"
        if proc.returncode != 0:
            return f"Error: {stderr.decode()}"

        if len(output) > 20000:
            output = output[:20000] + "\n... (truncated)"

        return output.strip() or f"No matches for '{pattern}'"

    except asyncio.TimeoutError:
        return "Error: Search timed out"
    except Exception as e:
        return f"Error: {e}"
```

### Step 2.7: Tool Registry

Create `src/dspy_code/tools/__init__.py`:

```python
from .bash import bash
from .read import read_file
from .write import write_file
from .edit import edit_file
from .glob import glob_files
from .grep import grep

ALL_TOOLS = [bash, read_file, write_file, edit_file, glob_files, grep]

__all__ = ["bash", "read_file", "write_file", "edit_file", "glob_files", "grep", "ALL_TOOLS"]
```

**Checkpoint**: Run `pytest tests/` - all tool tests should pass.

---

## Phase 3: Agent Core

### Step 3.1: Create Signatures

Create `src/dspy_code/agent/signatures.py`:

```python
import dspy

class CodingAgentSignature(dspy.Signature):
    """You are an expert AI coding assistant. Complete the user's task by
    reading files, making edits, and running commands as needed.

    Think step by step. Use tools to gather information before making changes.
    When editing files, always read them first to understand the context.
    """

    task: str = dspy.InputField(desc="The coding task to complete")
    cwd: str = dspy.InputField(desc="Current working directory")
    result: str = dspy.OutputField(desc="Summary of what was accomplished")
```

### Step 3.2: Create Agent Core

Create `src/dspy_code/agent/core.py`:

```python
import dspy
from dspy.streaming import StreamListener
from typing import AsyncGenerator, Any
from pathlib import Path

from .signatures import CodingAgentSignature
from ..tools import ALL_TOOLS

def create_agent(
    model: str = "anthropic/claude-sonnet-4-20250514",
    max_iters: int = 30,
    tools: list = None,
) -> dspy.ReAct:
    """Create a ReAct coding agent.

    Args:
        model: LiteLLM model identifier
        max_iters: Maximum reasoning steps
        tools: List of tool functions (default: ALL_TOOLS)

    Returns:
        Configured ReAct agent
    """
    # Configure DSPy
    dspy.configure(lm=dspy.LM(model))

    # Create agent
    agent = dspy.ReAct(
        CodingAgentSignature,
        tools=tools or ALL_TOOLS,
        max_iters=max_iters,
    )

    return agent


def create_streaming_agent(
    model: str = "anthropic/claude-sonnet-4-20250514",
    max_iters: int = 30,
    tools: list = None,
):
    """Create a streaming ReAct agent.

    Args:
        model: LiteLLM model identifier
        max_iters: Maximum reasoning steps
        tools: List of tool functions

    Returns:
        Async generator function that streams agent output
    """
    # Configure DSPy
    dspy.configure(lm=dspy.LM(model))

    # Create agent
    agent = dspy.ReAct(
        CodingAgentSignature,
        tools=tools or ALL_TOOLS,
        max_iters=max_iters,
    )

    # Create stream listeners
    stream_listeners = [
        # ReAct thoughts
        StreamListener(
            signature_field_name="next_thought",
            predict=agent.react,
            predict_name="react",
        ),
        # Final reasoning (from ChainOfThought)
        StreamListener(
            signature_field_name="reasoning",
            predict=agent.extract.predict,
            predict_name="extract",
        ),
        # Final result
        StreamListener(
            signature_field_name="result",
            predict=agent.extract.predict,
            predict_name="extract",
        ),
    ]

    # Wrap with streamify
    return dspy.streamify(
        agent,
        is_async_program=True,
        stream_listeners=stream_listeners,
    )
```

### Step 3.3: Test Agent (CLI)

Create `src/dspy_code/agent/cli.py`:

```python
"""Simple CLI for testing the agent."""
import asyncio
import dspy
from dspy.streaming import StreamResponse, StatusMessage
from pathlib import Path

from .core import create_streaming_agent

async def run_cli():
    print("dspy-code agent (Ctrl+C to exit)")
    print("-" * 40)

    agent = create_streaming_agent()

    while True:
        try:
            task = input("\n> ").strip()
            if not task:
                continue

            step = 0
            print()

            async for chunk in agent(task=task, cwd=str(Path.cwd())):
                if isinstance(chunk, StatusMessage):
                    if "Calling tool" in chunk.message:
                        print(f"\n🔧 {chunk.message}")
                    elif "finished" in chunk.message:
                        print("✓")

                elif isinstance(chunk, StreamResponse):
                    if chunk.predict_name == "react":
                        if not step:
                            step += 1
                            print(f"\n💭 Step {step}:")
                        print(chunk.chunk, end="", flush=True)
                    elif chunk.signature_field_name == "result":
                        print(chunk.chunk, end="", flush=True)

                elif isinstance(chunk, dspy.Prediction):
                    print(f"\n\n✅ Done ({len(chunk.trajectory) // 4} steps)")

        except KeyboardInterrupt:
            print("\nBye!")
            break

def main():
    asyncio.run(run_cli())

if __name__ == "__main__":
    main()
```

**Checkpoint**: Run `python -m dspy_code.agent.cli` and test with simple tasks.

---

## Phase 4: Basic TUI

### Step 4.1: Minimal App

Create `src/dspy_code/tui/app.py`:

```python
from textual.app import App, ComposeResult
from textual.containers import Container, VerticalScroll
from textual.widgets import Header, Footer, TextArea, Static, Markdown
from textual.binding import Binding
from pathlib import Path
import dspy
from dspy.streaming import StreamResponse, StatusMessage

from ..agent.core import create_streaming_agent

class DspyCodeApp(App):
    """Main dspy-code TUI application."""

    TITLE = "dspy-code"
    CSS_PATH = "styles.tcss"

    BINDINGS = [
        Binding("ctrl+c", "cancel", "Cancel"),
        Binding("ctrl+d", "quit", "Exit"),
    ]

    def __init__(self, model: str = "anthropic/claude-sonnet-4-20250514"):
        super().__init__()
        self.model = model
        self.agent = None

    def compose(self) -> ComposeResult:
        yield Header()
        yield Container(
            VerticalScroll(id="output"),
            id="main",
        )
        yield Container(
            TextArea(id="input", placeholder="Enter task..."),
            id="input-container",
        )
        yield Footer()

    async def on_mount(self) -> None:
        self.agent = create_streaming_agent(model=self.model)
        self.query_one("#input").focus()

    async def on_text_area_submitted(self, event: TextArea.Submitted) -> None:
        task = event.value.strip()
        if not task:
            return

        event.text_area.clear()
        output = self.query_one("#output")

        # Show user message
        output.mount(Static(f"[bold]> {task}[/bold]"))

        # Run agent
        step = 0
        current_thought = None

        async for chunk in self.agent(task=task, cwd=str(Path.cwd())):
            if isinstance(chunk, StatusMessage):
                if "Calling tool" in chunk.message:
                    output.mount(Static(f"🔧 {chunk.message}"))

            elif isinstance(chunk, StreamResponse):
                if chunk.predict_name == "react":
                    if current_thought is None:
                        step += 1
                        current_thought = Static(f"💭 Step {step}: ")
                        output.mount(current_thought)
                    # Update thought text
                    current_thought.update(
                        current_thought.renderable + chunk.chunk
                    )

                elif chunk.signature_field_name == "result":
                    output.mount(Static(f"[green]{chunk.chunk}[/green]"))

            elif isinstance(chunk, dspy.Prediction):
                current_thought = None
                output.mount(Static("─" * 40))

        output.scroll_end()
```

### Step 4.2: Minimal Styles

Create `src/dspy_code/tui/styles.tcss`:

```css
#main {
    height: 1fr;
    border: solid $primary;
}

#output {
    height: 100%;
    padding: 1;
}

#input-container {
    height: auto;
    padding: 1;
}

#input {
    height: 3;
    border: solid $accent;
}
```

### Step 4.3: Entry Point

Create `src/dspy_code/__main__.py`:

```python
import argparse

def main():
    parser = argparse.ArgumentParser(description="AI coding agent")
    parser.add_argument("--model", default="anthropic/claude-sonnet-4-20250514")
    parser.add_argument("--cli", action="store_true", help="Use CLI instead of TUI")
    args = parser.parse_args()

    if args.cli:
        from dspy_code.agent.cli import main as cli_main
        cli_main()
    else:
        from dspy_code.tui.app import DspyCodeApp
        app = DspyCodeApp(model=args.model)
        app.run()

if __name__ == "__main__":
    main()
```

**Checkpoint**: Run `python -m dspy_code` and verify TUI launches.

---

## Phase 5: Full TUI

### Step 5.1: Custom Widgets

Create `src/dspy_code/tui/widgets.py` with:
- `ThoughtWidget` (collapsible)
- `ToolCallWidget` (status indicator)
- `ResponseWidget` (markdown)
- `UserMessage`

(See [TUI Design](04-tui-design.md) for full implementations)

### Step 5.2: Enhanced Styles

Update `styles.tcss` with full styling.

### Step 5.3: Permission Dialog

Add `PermissionDialog` modal screen.

### Step 5.4: Session History

Add message history display and scrollback.

---

## Phase 6: Polish

### Step 6.1: Error Handling

```python
# Wrap agent execution
try:
    async for chunk in self.agent(...):
        ...
except Exception as e:
    self.notify(f"Agent error: {e}", severity="error")
    self.log.error("Agent failed", exc_info=True)
```

### Step 6.2: Permission System

Implement `utils/permissions.py` with:
- `PermissionManager` class
- `@with_permission` decorator
- TUI integration via callback

### Step 6.3: Configuration

Create `src/dspy_code/config.py`:

```python
from pathlib import Path
import json

CONFIG_DIR = Path.home() / ".config" / "dspy-code"
CONFIG_FILE = CONFIG_DIR / "config.json"

DEFAULT_CONFIG = {
    "model": "anthropic/claude-sonnet-4-20250514",
    "max_iters": 30,
    "auto_approve": False,
}

def load_config() -> dict:
    if CONFIG_FILE.exists():
        return {**DEFAULT_CONFIG, **json.loads(CONFIG_FILE.read_text())}
    return DEFAULT_CONFIG

def save_config(config: dict) -> None:
    CONFIG_DIR.mkdir(parents=True, exist_ok=True)
    CONFIG_FILE.write_text(json.dumps(config, indent=2))
```

### Step 6.4: Testing

```bash
# Run all tests
pytest tests/ -v

# With coverage
pytest tests/ --cov=dspy_code --cov-report=html

# Type checking
mypy src/dspy_code

# Linting
ruff check src/
ruff format src/
```

### Step 6.5: Documentation

- Update README with usage examples
- Add `--help` output
- Document configuration options

---

## Development Workflow

```bash
# Daily development
source .venv/bin/activate
export ANTHROPIC_API_KEY=...

# Run TUI in dev mode
python -m dspy_code

# Run CLI for quick testing
python -m dspy_code --cli

# Run specific tests
pytest tests/test_tools.py -v

# Type check
mypy src/dspy_code

# Format code
ruff format src/ tests/
```

---

## Milestones

| Milestone | Criteria | Est. Effort |
|-----------|----------|-------------|
| **M1: Setup** | Project runs, deps installed | 1-2 hours |
| **M2: Tools** | All 6 tools tested | 2-3 hours |
| **M3: Agent** | CLI agent works | 2-3 hours |
| **M4: Basic TUI** | Minimal TUI runs | 2-3 hours |
| **M5: Full TUI** | All widgets working | 4-6 hours |
| **M6: Polish** | Tests, docs, error handling | 3-4 hours |

**Total estimated effort**: 14-21 hours

---

## Future Enhancements

After the core implementation is complete, consider:

1. **Session Persistence**: Save/load conversation history
2. **Multiple Agents**: Add specialized agents (explore, plan, debug)
3. **MCP Integration**: Support Model Context Protocol servers
4. **Prompt Optimization**: Use DSPy's MIPRO to optimize prompts
5. **Plugin System**: Allow custom tools via config
6. **Git Integration**: Auto-commit, branch management
7. **LSP Integration**: Language server for better code understanding
