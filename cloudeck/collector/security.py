"""SecurityWorker — collects secure score, assessments, and alerts."""
from __future__ import annotations

import json
from typing import Any

from cloudeck.collector.base import BaseWorker
from cloudeck.utils.az import run_az_with_retry
from cloudeck.utils.logger import info, success, warning


class SecurityWorker(BaseWorker):
    async def run(self) -> dict[str, Any]:
        output: dict[str, Any] = {
            "security_score": [],
            "security_assessments": [],
            "security_alerts": [],
        }

        for sub in self.config.subscriptions:
            for domain in list(output.keys()):
                if self._should_use_cache(f"{domain}_{sub.id}"):
                    cached = self._read_raw(f"{domain}_{sub.id}")
                    info(f"  Security ({domain}/{sub.name})  cached")
                    output[domain].extend(cached or [])
                    continue

                if domain == "security_score":
                    args = ["security", "secure-scores", "list",
                            "--subscription", sub.id, "-o", "json"]
                elif domain == "security_assessments":
                    args = ["security", "assessment", "list",
                            "--subscription", sub.id,
                            "-o", "json"]
                else:
                    args = ["security", "alert", "list",
                            "--subscription", sub.id, "-o", "json"]

                try:
                    raw = await run_az_with_retry(args)
                    items = json.loads(raw)
                    if isinstance(items, dict):
                        items = items.get("value", [items])
                    # Filter unhealthy assessments client-side
                    if domain == "security_assessments":
                        items = [
                            i for i in items
                            if (i.get("properties") or {}).get("status", {}).get("code") == "Unhealthy"
                        ]
                    # Inject subscriptionId for downstream parsers
                    for item in items:
                        item.setdefault("subscriptionId", sub.id)
                    self._write_raw(f"{domain}_{sub.id}", items)
                    output[domain].extend(items)
                    success(f"  Security ({domain}/{sub.name})  {len(items)} items")
                except Exception as exc:
                    warning(f"  Security ({domain}/{sub.name})  failed: {exc}")

        return output
