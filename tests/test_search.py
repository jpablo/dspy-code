import pytest

from dspy_code.tools.glob import glob_files
from dspy_code.tools.grep import grep
from dspy_code.tools.write import write_file


@pytest.mark.asyncio
async def test_glob_files(tmp_path) -> None:
    (tmp_path / "a").mkdir()
    file_a = tmp_path / "a" / "one.py"
    file_b = tmp_path / "two.txt"

    await write_file(str(file_a), "print('one')")
    await write_file(str(file_b), "two")

    result = await glob_files("**/*", path=str(tmp_path))
    lines = {line.strip() for line in result.splitlines()}
    assert "a/one.py" in lines
    assert "two.txt" in lines


@pytest.mark.asyncio
async def test_grep(tmp_path) -> None:
    file_path = tmp_path / "notes.txt"
    await write_file(str(file_path), "alpha\nbeta\ngamma\n")

    result = await grep("beta", path=str(tmp_path))
    assert "notes.txt" in result
    assert "beta" in result
