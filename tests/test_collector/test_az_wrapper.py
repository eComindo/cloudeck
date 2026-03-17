"""Unit tests for cloudeck/utils/az.py — run_az_with_retry."""
from __future__ import annotations

import asyncio
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from cloudeck.utils.az import run_az_with_retry


def _make_proc(returncode: int, stdout: bytes = b"", stderr: bytes = b"") -> MagicMock:
    """Return a mock asyncio subprocess with the given outcome."""
    proc = MagicMock()
    proc.returncode = returncode
    proc.communicate = AsyncMock(return_value=(stdout, stderr))
    proc.kill = MagicMock()
    return proc


@pytest.fixture(autouse=True)
def _patch_az_path(monkeypatch):
    """Avoid real shutil.which calls in every test."""
    monkeypatch.setattr("cloudeck.utils.az.get_az_path", lambda: "az")


# ---------------------------------------------------------------------------
# Test 1: Succeeds on the first attempt
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_run_az_with_retry_succeeds_first_attempt():
    proc = _make_proc(returncode=0, stdout=b'{"result": "ok"}')

    with patch("asyncio.create_subprocess_exec", new=AsyncMock(return_value=proc)):
        result = await run_az_with_retry(["account", "list"])

    assert result == '{"result": "ok"}'
    assert proc.communicate.await_count == 1


# ---------------------------------------------------------------------------
# Test 2: Retries on 429 stderr, succeeds on attempt 2
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_run_az_with_retry_retries_on_429_and_succeeds():
    proc_429 = _make_proc(returncode=1, stderr=b"ERROR: 429 Too Many Requests")
    proc_ok = _make_proc(returncode=0, stdout=b'{"result": "ok"}')

    call_count = 0

    async def fake_exec(*args, **kwargs):
        nonlocal call_count
        call_count += 1
        return proc_429 if call_count == 1 else proc_ok

    with (
        patch("asyncio.create_subprocess_exec", new=fake_exec),
        patch("asyncio.sleep", new=AsyncMock()),
    ):
        result = await run_az_with_retry(["account", "list"])

    assert result == '{"result": "ok"}'
    assert call_count == 2


# ---------------------------------------------------------------------------
# Test 3: Raises RuntimeError after 3 consecutive 429 failures
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_run_az_with_retry_raises_after_max_attempts():
    proc_429 = _make_proc(returncode=1, stderr=b"429 Too Many Requests throttled")

    with (
        patch("asyncio.create_subprocess_exec", new=AsyncMock(return_value=proc_429)),
        patch("asyncio.sleep", new=AsyncMock()),
    ):
        with pytest.raises(RuntimeError, match="429"):
            await run_az_with_retry(["account", "list"], max_attempts=3)

    # communicate() should have been called 3 times (one per attempt)
    assert proc_429.communicate.await_count == 3


# ---------------------------------------------------------------------------
# Test 4: Non-retryable error raises immediately (no retries)
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_run_az_with_retry_raises_immediately_on_non_retryable_error():
    proc_fail = _make_proc(returncode=1, stderr=b"ERROR: Resource group not found")

    with patch("asyncio.create_subprocess_exec", new=AsyncMock(return_value=proc_fail)):
        with pytest.raises(RuntimeError, match="Resource group not found"):
            await run_az_with_retry(["group", "show", "--name", "missing"], max_attempts=3)

    # Should NOT retry — communicate called only once
    assert proc_fail.communicate.await_count == 1
