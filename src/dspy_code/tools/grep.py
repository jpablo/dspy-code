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
            return f"Error: {stderr.decode(errors='replace')}"

        if len(output) > 20000:
            output = output[:20000] + "\n... (truncated)"

        return output.strip() or f"No matches for '{pattern}'"

    except asyncio.TimeoutError:
        return "Error: Search timed out"
    except Exception as e:
        return f"Error: {e}"
