from pathlib import Path

import aiofiles


async def write_file(file_path: str, content: str) -> str:
    """Write content to a file, creating directories if needed.

    This will overwrite the file if it exists. Use edit_file for
    partial modifications.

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
        return f"Error writing file: {e}"
