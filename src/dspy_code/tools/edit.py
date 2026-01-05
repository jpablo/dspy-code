from pathlib import Path

import aiofiles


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
        async with aiofiles.open(path, "r", encoding="utf-8", errors="replace") as f:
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
        return f"Error editing file: {e}"
