"""Orchestrates all data collection workers in parallel."""
from __future__ import annotations

import asyncio
import sys
from dataclasses import dataclass, field
from typing import Any

from cloudeck.collector.advisor import AdvisorWorker
from cloudeck.collector.cost import CostWorker
from cloudeck.collector.resource_graph import ResourceGraphWorker
from cloudeck.collector.security import SecurityWorker
from cloudeck.config import Config
from cloudeck.utils.az import ensure_event_loop_policy
from cloudeck.utils.logger import warning


@dataclass
class CollectionError:
    worker: str
    subscription_id: str | None
    detail: str


async def _gather_workers(config: Config) -> tuple[dict[str, Any], list[CollectionError]]:
    workers: list[tuple[str, Any]] = [
        ("resource_graph", ResourceGraphWorker(config)),
    ]
    if not config.options.skip_security:
        workers.append(("security", SecurityWorker(config)))
    else:
        warning("  Security worker  skipped (flag)")

    workers.append(("advisor", AdvisorWorker(config)))

    if not config.options.skip_cost:
        workers.append(("cost", CostWorker(config)))
    else:
        warning("  Cost worker  skipped (flag)")

    coros = [w.run() for _, w in workers]
    results = await asyncio.gather(*coros, return_exceptions=True)

    merged: dict[str, Any] = {}
    errors: list[CollectionError] = []

    for (name, _), result in zip(workers, results):
        if isinstance(result, BaseException):
            errors.append(CollectionError(worker=name, subscription_id=None, detail=str(result)))
            warning(f"  Worker {name} failed: {result}")
        else:
            merged.update(result)

    return merged, errors


async def collect_all(config: Config) -> tuple[dict[str, Any], list[CollectionError]]:
    """Run all enabled collection workers and return merged raw data + any errors."""
    ensure_event_loop_policy()
    return await _gather_workers(config)
