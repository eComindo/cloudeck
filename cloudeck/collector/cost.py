"""CostWorker — collects consumption usage data for current and previous month."""
from __future__ import annotations

import json
from datetime import date, timedelta
from typing import Any

from cloudeck.collector.base import BaseWorker
from cloudeck.utils.az import run_az_with_retry
from cloudeck.utils.logger import info, success, warning


def _month_range(offset_months: int = 0) -> tuple[str, str]:
    """Return (start_date, end_date) strings for a month offset from today."""
    today = date.today()
    # Move to the first of the current month then subtract months
    first_this = today.replace(day=1)
    for _ in range(offset_months):
        first_this = (first_this - timedelta(days=1)).replace(day=1)
    # End is last day of target month
    next_month_first = (first_this.replace(day=28) + timedelta(days=4)).replace(day=1)
    last_day = next_month_first - timedelta(days=1)
    return first_this.isoformat(), last_day.isoformat()


class CostWorker(BaseWorker):
    async def run(self) -> dict[str, Any]:
        output: dict[str, Any] = {
            "cost_current": [],
            "cost_previous": [],
        }

        for sub in self.config.subscriptions:
            for period_key, offset in [("cost_current", 0), ("cost_previous", 1)]:
                domain = f"{period_key}_{sub.id}"
                if self._should_use_cache(domain):
                    cached = self._read_raw(domain)
                    info(f"  Cost ({period_key}/{sub.name})  cached")
                    output[period_key].extend(cached or [])
                    continue

                start, end = _month_range(offset)
                try:
                    raw = await run_az_with_retry([
                        "consumption", "usage", "list",
                        "--subscription", sub.id,
                        "--start-date", start,
                        "--end-date", end,
                        "-o", "json",
                    ])
                    items = json.loads(raw)
                    if items is None:
                        # CSP subscription — data not available
                        info(f"  Cost ({period_key}/{sub.name})  skipped (CSP subscription)")
                        self._write_raw(domain, None)
                        continue
                    if isinstance(items, dict):
                        items = items.get("value", [])
                    for item in items:
                        item.setdefault("subscriptionId", sub.id)
                        item.setdefault("subscriptionName", sub.name)
                    self._write_raw(domain, items)
                    output[period_key].extend(items)
                    success(f"  Cost ({period_key}/{sub.name})  {len(items)} records")
                except Exception as exc:
                    warning(f"  Cost ({period_key}/{sub.name})  failed: {exc}")

        return output
