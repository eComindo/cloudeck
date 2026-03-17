"""AdvisorWorker — collects Azure Advisor recommendations."""
from __future__ import annotations

import json
from typing import Any

from cloudeck.collector.base import BaseWorker
from cloudeck.utils.az import run_az_with_retry
from cloudeck.utils.logger import info, success, warning


class AdvisorWorker(BaseWorker):
    async def run(self) -> dict[str, Any]:
        all_recs: list[dict[str, Any]] = []

        for sub in self.config.subscriptions:
            domain = f"advisor_recommendations_{sub.id}"
            if self._should_use_cache(domain):
                cached = self._read_raw(domain)
                info(f"  Advisor ({sub.name})  cached")
                all_recs.extend(cached or [])
                continue

            try:
                raw = await run_az_with_retry([
                    "advisor", "recommendation", "list",
                    "--subscription", sub.id,
                    "-o", "json",
                ])
                recs = json.loads(raw)
                if isinstance(recs, dict):
                    recs = recs.get("value", [])
                for rec in recs:
                    rec.setdefault("subscriptionId", sub.id)
                self._write_raw(domain, recs)
                all_recs.extend(recs)
                success(f"  Advisor ({sub.name})  {len(recs)} recommendations")
            except Exception as exc:
                warning(f"  Advisor ({sub.name})  failed: {exc}")

        self._write_raw("advisor_recommendations", all_recs)
        return {"advisor_recommendations": all_recs}
