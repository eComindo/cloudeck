"""Az CLI subprocess wrapper with async execution and retry logic."""
from __future__ import annotations

import asyncio
import shutil
import sys
from typing import Sequence


def get_az_path() -> str:
    """Return the path to the az CLI executable."""
    az = shutil.which("az")
    if az:
        return az
    # Windows fallback: 'az' is actually 'az.cmd'
    az_cmd = shutil.which("az.cmd")
    if az_cmd:
        return az_cmd
    raise RuntimeError(
        "Az CLI not found on PATH. Install it from https://aka.ms/install-azure-cli"
    )


async def run_az(args: Sequence[str], timeout: int = 120) -> str:
    """Run an az CLI command and return stdout as a string.

    Raises RuntimeError on non-zero exit code.
    """
    az = get_az_path()
    proc = await asyncio.create_subprocess_exec(
        az,
        *args,
        stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.PIPE,
    )
    try:
        stdout, stderr = await asyncio.wait_for(proc.communicate(), timeout=timeout)
    except asyncio.TimeoutError:
        proc.kill()
        await proc.communicate()
        raise RuntimeError(f"az {' '.join(args)} timed out after {timeout}s")

    if proc.returncode != 0:
        raise RuntimeError(
            f"az {' '.join(args)} failed (exit {proc.returncode}): "
            f"{stderr.decode(errors='replace').strip()}"
        )
    return stdout.decode(errors="replace").strip()


async def run_az_with_retry(
    args: Sequence[str],
    max_attempts: int = 3,
    timeout: int = 120,
) -> str:
    """Run az with exponential backoff on 429/503 responses."""
    last_exc: Exception = RuntimeError("No attempts made")
    for attempt in range(1, max_attempts + 1):
        try:
            return await run_az(args, timeout=timeout)
        except RuntimeError as exc:
            err_str = str(exc)
            if "429" in err_str or "503" in err_str or "throttl" in err_str.lower():
                if attempt < max_attempts:
                    delay = 2 ** (attempt - 1)  # 1s, 2s
                    await asyncio.sleep(delay)
                    last_exc = exc
                    continue
            raise
        last_exc = RuntimeError("Unexpected loop exit")
    raise last_exc


def ensure_event_loop_policy() -> None:
    """Set Windows ProactorEventLoop policy on Windows platforms."""
    if sys.platform == "win32":
        asyncio.set_event_loop_policy(asyncio.WindowsProactorEventLoopPolicy())  # type: ignore[attr-defined]
