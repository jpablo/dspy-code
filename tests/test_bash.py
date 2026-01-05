import pytest

from dspy_code.tools.bash import bash


@pytest.mark.asyncio
async def test_bash_echo() -> None:
    result = await bash("echo hello")
    assert "hello" in result


@pytest.mark.asyncio
async def test_bash_timeout() -> None:
    result = await bash("sleep 2", timeout=0.1)
    assert "timed out" in result.lower()
