"""Cross-platform path helpers for Cloudeck runtime directories."""
from __future__ import annotations

import os
import re
import subprocess
import sys
from pathlib import Path


def _cloudeck_dir() -> Path:
    return Path.cwd() / ".cloudeck"


def get_raw_data_dir() -> Path:
    return _cloudeck_dir() / "data" / "raw"


def get_processed_data_dir() -> Path:
    return _cloudeck_dir() / "data" / "processed"


def get_config_path() -> Path:
    return _cloudeck_dir() / "config.json"


def get_default_report_dir() -> Path:
    return Path.cwd() / "reports"


def open_file(path: Path) -> None:
    """Open a file using the OS default application."""
    if sys.platform == "win32":
        os.startfile(str(path))  # type: ignore[attr-defined]
    elif sys.platform == "darwin":
        subprocess.run(["open", str(path)], check=True)
    else:
        subprocess.run(["xdg-open", str(path)], check=True)


def slugify(name: str) -> str:
    """Convert a name to a filesystem-safe slug."""
    name = name.lower()
    name = re.sub(r"[^\w\s-]", "", name)
    name = re.sub(r"[\s_-]+", "-", name)
    name = name.strip("-")
    return name


def is_cache_valid(domain: str, max_age_seconds: int = 86400) -> bool:
    """Return True if the raw file for *domain* exists and is fresh (<24 h)."""
    import time

    raw_file = get_raw_data_dir() / f"{domain}.json"
    if not raw_file.exists():
        return False
    age = time.time() - raw_file.stat().st_mtime
    return age < max_age_seconds
