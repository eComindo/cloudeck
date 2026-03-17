"""BaseWorker abstract class for all data collectors."""
from __future__ import annotations

import json
import time
from abc import ABC, abstractmethod
from pathlib import Path
from typing import Any

from cloudeck.config import Config
from cloudeck.utils.paths import get_raw_data_dir, is_cache_valid


class BaseWorker(ABC):
    def __init__(self, config: Config) -> None:
        self.config = config

    @abstractmethod
    async def run(self) -> dict[str, Any]:
        """Collect data and return it as a dict keyed by domain filename (without .json)."""
        ...

    def _write_raw(self, domain: str, data: Any) -> None:
        """Persist raw data to .cloudeck/data/raw/{domain}.json with a timestamp."""
        raw_dir = get_raw_data_dir()
        raw_dir.mkdir(parents=True, exist_ok=True)
        payload = {
            "_collected_at": time.time(),
            "data": data,
        }
        (raw_dir / f"{domain}.json").write_text(
            json.dumps(payload, indent=2, default=str), encoding="utf-8"
        )

    def _read_raw(self, domain: str) -> Any | None:
        """Read previously cached raw data for *domain*. Returns the 'data' value."""
        raw_file = get_raw_data_dir() / f"{domain}.json"
        if not raw_file.exists():
            return None
        try:
            payload = json.loads(raw_file.read_text(encoding="utf-8"))
            return payload.get("data")
        except (json.JSONDecodeError, KeyError):
            return None

    def _should_use_cache(self, domain: str) -> bool:
        """Return True when cached data is fresh and --no-cache is not set."""
        if self.config.options.no_cache:
            return False
        return is_cache_valid(domain)
