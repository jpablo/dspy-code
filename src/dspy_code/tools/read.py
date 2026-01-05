from pathlib import Path
from typing import Optional

import aiofiles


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

        start = (offset - 1) if offset and offset > 0 else 0
        end = (start + limit) if limit else len(lines)
        selected_lines = lines[start:end]

        result = []
        for i, line in enumerate(selected_lines, start=start + 1):
            if len(line) > 2000:
                line = line[:2000] + "... (truncated)"
            result.append(f"{i:6}\t{line.rstrip()}")

        return "\n".join(result) or "(empty file)"

    except Exception as e:
        return f"Error reading file: {e}"
