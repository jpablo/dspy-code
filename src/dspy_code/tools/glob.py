import os
from pathlib import Path
from typing import Optional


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
        matches: list[str] = []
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
