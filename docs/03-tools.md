# Tool Implementation Guide

This document covers how to implement tools for the dspy-code agent, based on OpenCode's tool design patterns adapted for DSPy.

## DSPy Tool Basics

**Location**: `/dspy/adapters/types/tool.py`

DSPy wraps callable functions as `Tool` objects:

```python
from dspy import Tool

# Automatic wrapping from function
def my_function(arg: str) -> str:
    """Description from docstring."""
    return f"Result: {arg}"

tool = Tool(my_function)
# or just pass to ReAct - it wraps automatically
agent = dspy.ReAct(sig, tools=[my_function])
```

### Tool Metadata Extraction

DSPy automatically extracts:
- **name**: From function name (e.g., `my_function`)
- **description**: From docstring
- **args**: From type annotations and docstring

```python
async def read_file(path: str) -> str:
    """Read the contents of a file.

    Args:
        path: Absolute path to the file to read
    """
    ...

# DSPy infers:
# name: "read_file"
# desc: "Read the contents of a file."
# args: {"path": {"type": "string", "description": "Absolute path to the file to read"}}
```

---

## Core Tools for dspy-code

Based on OpenCode's tool set, we need these core tools:

| Tool | Purpose | OpenCode Equivalent |
|------|---------|---------------------|
| `bash` | Execute shell commands | `BashTool` |
| `read_file` | Read file contents | `ReadTool` |
| `write_file` | Create/overwrite files | `WriteTool` |
| `edit_file` | Edit files (find/replace) | `EditTool` |
| `glob_files` | Find files by pattern | `GlobTool` |
| `grep` | Search file contents | `GrepTool` |

---

## Tool Implementations

### 1. Bash Tool

```python
# src/dspy_code/tools/bash.py
import asyncio
import shlex
from typing import Optional

async def bash(
    command: str,
    timeout: Optional[int] = 120,
    cwd: Optional[str] = None,
) -> str:
    """Execute a shell command and return the output.

    Use this for running system commands, git operations, package managers,
    build tools, etc. Prefer specialized tools (read_file, edit_file) for
    file operations.

    Args:
        command: The shell command to execute
        timeout: Maximum execution time in seconds (default 120)
        cwd: Working directory for the command (optional)

    Returns:
        Combined stdout and stderr output from the command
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
                proc.communicate(),
                timeout=timeout,
            )
        except asyncio.TimeoutError:
            proc.kill()
            await proc.wait()
            return f"Error: Command timed out after {timeout} seconds"

        output = stdout.decode("utf-8", errors="replace")
        errors = stderr.decode("utf-8", errors="replace")

        result = ""
        if output:
            result += output
        if errors:
            result += errors

        if proc.returncode != 0:
            result += f"\n[Exit code: {proc.returncode}]"

        # Truncate very long output
        max_length = 30000
        if len(result) > max_length:
            result = result[:max_length] + f"\n... (truncated, {len(result)} total chars)"

        return result.strip() or "(no output)"

    except Exception as e:
        return f"Error executing command: {e}"
```

### 2. Read File Tool

```python
# src/dspy_code/tools/read.py
import aiofiles
from pathlib import Path
from typing import Optional

async def read_file(
    file_path: str,
    offset: Optional[int] = None,
    limit: Optional[int] = None,
) -> str:
    """Read the contents of a file.

    Args:
        file_path: Absolute path to the file to read
        offset: Line number to start reading from (1-indexed, optional)
        limit: Maximum number of lines to read (optional)

    Returns:
        File contents with line numbers prefixed
    """
    path = Path(file_path)

    if not path.exists():
        return f"Error: File not found: {file_path}"

    if not path.is_file():
        return f"Error: Not a file: {file_path}"

    try:
        async with aiofiles.open(path, "r", encoding="utf-8", errors="replace") as f:
            lines = await f.readlines()

        # Apply offset and limit
        start = (offset - 1) if offset and offset > 0 else 0
        end = (start + limit) if limit else len(lines)
        selected_lines = lines[start:end]

        # Format with line numbers
        result = []
        for i, line in enumerate(selected_lines, start=start + 1):
            # Truncate very long lines
            if len(line) > 2000:
                line = line[:2000] + "... (truncated)"
            result.append(f"{i:6}\t{line.rstrip()}")

        return "\n".join(result) or "(empty file)"

    except Exception as e:
        return f"Error reading file: {e}"
```

### 3. Write File Tool

```python
# src/dspy_code/tools/write.py
import aiofiles
from pathlib import Path

async def write_file(file_path: str, content: str) -> str:
    """Write content to a file, creating directories if needed.

    This will overwrite the file if it exists. Use edit_file for
    partial modifications.

    Args:
        file_path: Absolute path to the file to write
        content: The content to write to the file

    Returns:
        Confirmation message with bytes written
    """
    path = Path(file_path)

    try:
        # Create parent directories if needed
        path.parent.mkdir(parents=True, exist_ok=True)

        async with aiofiles.open(path, "w", encoding="utf-8") as f:
            await f.write(content)

        return f"Successfully wrote {len(content)} bytes to {file_path}"

    except Exception as e:
        return f"Error writing file: {e}"
```

### 4. Edit File Tool

```python
# src/dspy_code/tools/edit.py
import aiofiles
from pathlib import Path

async def edit_file(
    file_path: str,
    old_string: str,
    new_string: str,
    replace_all: bool = False,
) -> str:
    """Edit a file by replacing text.

    The old_string must be unique in the file unless replace_all is True.
    Use read_file first to see the current contents.

    Args:
        file_path: Absolute path to the file to edit
        old_string: The exact text to find and replace
        new_string: The text to replace it with
        replace_all: If True, replace all occurrences (default False)

    Returns:
        Confirmation message or error
    """
    path = Path(file_path)

    if not path.exists():
        return f"Error: File not found: {file_path}"

    try:
        async with aiofiles.open(path, "r", encoding="utf-8") as f:
            content = await f.read()

        # Check for old_string
        count = content.count(old_string)

        if count == 0:
            return f"Error: '{old_string[:50]}...' not found in {file_path}"

        if count > 1 and not replace_all:
            return (
                f"Error: '{old_string[:50]}...' found {count} times in {file_path}. "
                f"Use replace_all=True to replace all, or provide more context to make it unique."
            )

        # Perform replacement
        if replace_all:
            new_content = content.replace(old_string, new_string)
            replaced_count = count
        else:
            new_content = content.replace(old_string, new_string, 1)
            replaced_count = 1

        # Write back
        async with aiofiles.open(path, "w", encoding="utf-8") as f:
            await f.write(new_content)

        return f"Successfully replaced {replaced_count} occurrence(s) in {file_path}"

    except Exception as e:
        return f"Error editing file: {e}"
```

### 5. Glob Tool

```python
# src/dspy_code/tools/glob.py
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
        pattern: Glob pattern (e.g., "**/*.py", "src/**/*.ts")
        path: Directory to search in (default: current directory)
        limit: Maximum number of results (default 100)

    Returns:
        Newline-separated list of matching file paths
    """
    search_path = Path(path) if path else Path.cwd()

    if not search_path.exists():
        return f"Error: Directory not found: {search_path}"

    try:
        matches = []
        for match in search_path.glob(pattern):
            if match.is_file():
                # Return relative path if within search_path
                try:
                    rel_path = match.relative_to(search_path)
                    matches.append(str(rel_path))
                except ValueError:
                    matches.append(str(match))

            if len(matches) >= limit:
                break

        # Sort by modification time (most recent first)
        matches.sort(key=lambda p: os.path.getmtime(search_path / p), reverse=True)

        if not matches:
            return f"No files found matching '{pattern}' in {search_path}"

        result = "\n".join(matches)
        if len(matches) >= limit:
            result += f"\n... (limited to {limit} results)"

        return result

    except Exception as e:
        return f"Error searching files: {e}"
```

### 6. Grep Tool

```python
# src/dspy_code/tools/grep.py
import asyncio
from pathlib import Path
from typing import Optional

async def grep(
    pattern: str,
    path: Optional[str] = None,
    glob: Optional[str] = None,
    context_lines: int = 0,
    max_results: int = 50,
) -> str:
    """Search for a pattern in files using ripgrep.

    Args:
        pattern: Regex pattern to search for
        path: File or directory to search (default: current directory)
        glob: Glob pattern to filter files (e.g., "*.py")
        context_lines: Number of context lines before/after match
        max_results: Maximum number of matches to return

    Returns:
        Matching lines with file paths and line numbers
    """
    search_path = path or "."

    # Build ripgrep command
    cmd_parts = ["rg", "--no-heading", "-n"]

    if context_lines > 0:
        cmd_parts.extend(["-C", str(context_lines)])

    if glob:
        cmd_parts.extend(["--glob", glob])

    cmd_parts.extend(["-m", str(max_results)])
    cmd_parts.append(pattern)
    cmd_parts.append(search_path)

    cmd = " ".join(f'"{p}"' if " " in p else p for p in cmd_parts)

    try:
        proc = await asyncio.create_subprocess_shell(
            cmd,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
        )

        stdout, stderr = await asyncio.wait_for(proc.communicate(), timeout=30)
        output = stdout.decode("utf-8", errors="replace")
        errors = stderr.decode("utf-8", errors="replace")

        if proc.returncode == 1:
            return f"No matches found for '{pattern}'"
        elif proc.returncode != 0 and errors:
            return f"Error: {errors}"

        # Truncate if too long
        if len(output) > 20000:
            output = output[:20000] + "\n... (truncated)"

        return output.strip() or f"No matches found for '{pattern}'"

    except asyncio.TimeoutError:
        return "Error: Search timed out"
    except Exception as e:
        return f"Error searching: {e}"
```

---

## Tool Registry

```python
# src/dspy_code/tools/__init__.py
from .bash import bash
from .read import read_file
from .write import write_file
from .edit import edit_file
from .glob import glob_files
from .grep import grep

# All tools for the agent
ALL_TOOLS = [
    bash,
    read_file,
    write_file,
    edit_file,
    glob_files,
    grep,
]

__all__ = [
    "bash",
    "read_file",
    "write_file",
    "edit_file",
    "glob_files",
    "grep",
    "ALL_TOOLS",
]
```

---

## Permission Wrapper (Optional)

For security, wrap tools with permission checks:

```python
# src/dspy_code/utils/permissions.py
from typing import Callable, Any
from functools import wraps

class PermissionDenied(Exception):
    pass

class PermissionManager:
    """Simple permission manager for tool execution."""

    def __init__(self, auto_approve: bool = False):
        self.auto_approve = auto_approve
        self.approved_patterns: set[str] = set()
        self.ask_callback: Callable[[str, str, dict], bool] | None = None

    def set_ask_callback(self, callback: Callable[[str, str, dict], bool]):
        """Set callback for asking user permission."""
        self.ask_callback = callback

    def check(self, tool_name: str, args: dict) -> bool:
        """Check if tool execution is allowed."""
        if self.auto_approve:
            return True

        # Check pre-approved patterns
        key = f"{tool_name}:{self._args_key(args)}"
        if key in self.approved_patterns:
            return True

        # Ask user
        if self.ask_callback:
            approved = self.ask_callback(tool_name, key, args)
            if approved:
                self.approved_patterns.add(key)
            return approved

        return False

    def _args_key(self, args: dict) -> str:
        """Generate key from args for pattern matching."""
        if "command" in args:
            return args["command"][:50]
        if "file_path" in args:
            return args["file_path"]
        return str(args)[:50]

# Global permission manager
permissions = PermissionManager()

def with_permission(tool_func: Callable) -> Callable:
    """Decorator to add permission checking to a tool."""

    @wraps(tool_func)
    async def wrapper(*args, **kwargs):
        tool_name = tool_func.__name__

        if not permissions.check(tool_name, kwargs):
            raise PermissionDenied(
                f"Permission denied for {tool_name} with args: {kwargs}"
            )

        return await tool_func(*args, **kwargs)

    return wrapper
```

Usage:

```python
from dspy_code.utils.permissions import with_permission

@with_permission
async def bash(command: str, ...) -> str:
    ...
```

---

## Tool Design Principles

### 1. Clear Docstrings

DSPy extracts tool descriptions from docstrings. Write clear, actionable descriptions:

```python
# Good
async def bash(command: str) -> str:
    """Execute a shell command and return the output.

    Use this for running system commands, git operations, package managers,
    build tools, etc. Prefer specialized tools (read_file, edit_file) for
    file operations.

    Args:
        command: The shell command to execute

    Returns:
        Combined stdout and stderr output
    """

# Bad
async def bash(command: str) -> str:
    """Run command."""  # Too vague
```

### 2. Type Annotations

DSPy uses type hints for argument validation:

```python
# Good - clear types
async def edit_file(
    file_path: str,
    old_string: str,
    new_string: str,
    replace_all: bool = False,
) -> str:

# Avoid complex types that may confuse the LLM
async def edit_file(
    file_path: Path,  # str is better for LLM understanding
    changes: list[tuple[str, str]],  # Too complex
) -> EditResult:  # str is simpler
```

### 3. Error Handling

Return error messages as strings instead of raising exceptions:

```python
# Good - LLM can learn from error
async def read_file(path: str) -> str:
    if not Path(path).exists():
        return f"Error: File not found: {path}"
    ...

# Avoid - breaks the agent loop
async def read_file(path: str) -> str:
    if not Path(path).exists():
        raise FileNotFoundError(path)  # Agent gets generic error
```

### 4. Output Truncation

Prevent context overflow with reasonable limits:

```python
async def bash(command: str) -> str:
    ...
    # Truncate long output
    max_length = 30000
    if len(result) > max_length:
        result = result[:max_length] + f"\n... (truncated)"
    return result
```

### 5. Async by Default

All tools should be async for non-blocking execution:

```python
# Good
async def read_file(path: str) -> str:
    async with aiofiles.open(path) as f:
        return await f.read()

# Avoid
def read_file(path: str) -> str:  # Blocks event loop
    with open(path) as f:
        return f.read()
```

---

## Testing Tools

```python
# tests/test_tools.py
import pytest
from dspy_code.tools import bash, read_file, write_file, edit_file

@pytest.mark.asyncio
async def test_bash_echo():
    result = await bash("echo 'hello world'")
    assert "hello world" in result

@pytest.mark.asyncio
async def test_bash_timeout():
    result = await bash("sleep 10", timeout=1)
    assert "timed out" in result.lower()

@pytest.mark.asyncio
async def test_read_file(tmp_path):
    test_file = tmp_path / "test.txt"
    test_file.write_text("line 1\nline 2\nline 3\n")

    result = await read_file(str(test_file))
    assert "line 1" in result
    assert "line 2" in result

@pytest.mark.asyncio
async def test_edit_file(tmp_path):
    test_file = tmp_path / "test.txt"
    test_file.write_text("hello world")

    result = await edit_file(str(test_file), "world", "dspy")
    assert "Successfully" in result

    content = test_file.read_text()
    assert content == "hello dspy"
```

---

## Next Steps

- [TUI Design](04-tui-design.md): Building the terminal interface
- [Implementation Plan](05-implementation-plan.md): Step-by-step build guide
