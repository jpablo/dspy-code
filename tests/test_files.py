import pytest

from dspy_code.tools.edit import edit_file
from dspy_code.tools.read import read_file
from dspy_code.tools.write import write_file


@pytest.mark.asyncio
async def test_write_and_read_file(tmp_path) -> None:
    path = tmp_path / "sample.txt"
    content = "one\ntwo\nthree\n"

    result = await write_file(str(path), content)
    assert "Wrote" in result

    read_all = await read_file(str(path))
    assert "1\tone" in read_all
    assert "2\ttwo" in read_all

    read_part = await read_file(str(path), offset=2, limit=1)
    assert read_part.strip() == "2\ttwo"


@pytest.mark.asyncio
async def test_edit_file_replace() -> None:
    # Create a temp file via write_file
    import tempfile
    from pathlib import Path

    with tempfile.TemporaryDirectory() as temp_dir:
        path = Path(temp_dir) / "edit.txt"
        await write_file(str(path), "a b a")

        result = await edit_file(str(path), "a", "z")
        assert "Found 2 matches" in result

        result = await edit_file(str(path), "a", "z", replace_all=True)
        assert "Replaced 2 occurrence" in result

        updated = await read_file(str(path))
        assert "z b z" in updated
