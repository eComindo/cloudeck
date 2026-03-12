"""Cross-platform path utilities."""

from __future__ import annotations

from pathlib import Path


def get_report_dir() -> Path:
    """Return the .report/ runtime directory (relative to cwd)."""
    return Path(".report")


def get_config_path() -> Path:
    """Return the config.json path inside .report/."""
    return get_report_dir() / "config.json"


def get_ari_default_output_dir() -> Path:
    """Return the platform-specific default ARI output directory."""
    import platform
    if platform.system() == "Windows":
        return Path("C:/AzureResourceInventory")
    return Path.home() / "AzureResourceInventory"
