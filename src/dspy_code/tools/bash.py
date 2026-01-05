import asyncio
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

        max_length = 30000
        if len(result) > max_length:
            result = result[:max_length] + f"\n... (truncated, {len(result)} total chars)"

        return result.strip() or "(no output)"

    except Exception as e:
        return f"Error executing command: {e}"
