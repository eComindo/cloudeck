"""ResourceGraphWorker — KQL-based resource collection via Azure Resource Graph."""
from __future__ import annotations

import json
from typing import Any

from cloudeck.collector.base import BaseWorker
from cloudeck.config import Config
from cloudeck.utils.az import run_az_with_retry
from cloudeck.utils.logger import info, success, warning

# KQL queries per domain
_KQL_COMPUTE = """
resources
| where type in~ (
    'microsoft.compute/virtualmachines',
    'microsoft.compute/disks'
  )
| extend powerState = properties.extended.instanceView.powerState.code
| project id, name, subscriptionId, resourceGroup, location, type,
          properties, tags, powerState
"""

_KQL_STORAGE = """
resources
| where type =~ 'microsoft.storage/storageaccounts'
| project id, name, subscriptionId, resourceGroup, location, type,
          kind, sku, properties, tags
"""

_KQL_DATABASE = """
resources
| where type in~ (
    'microsoft.sql/servers/databases',
    'microsoft.dbforpostgresql/flexibleservers',
    'microsoft.dbforpostgresql/servers',
    'microsoft.documentdb/databaseaccounts',
    'microsoft.dbformysql/flexibleservers',
    'microsoft.dbformysql/servers'
  )
| project id, name, subscriptionId, resourceGroup, location, type,
          properties, tags
"""

_KQL_NETWORKING = """
resources
| where type in~ (
    'microsoft.network/virtualnetworks',
    'microsoft.network/networksecuritygroups',
    'microsoft.network/publicipaddresses'
  )
| project id, name, subscriptionId, resourceGroup, location, type,
          properties, tags
"""

_KQL_KUBERNETES = """
resources
| where type =~ 'microsoft.containerservice/managedclusters'
| project id, name, subscriptionId, resourceGroup, location, type,
          properties, tags
"""

_KQL_MIDDLEWARE = """
resources
| where type in~ (
    'microsoft.servicebus/namespaces',
    'microsoft.cache/redis'
  )
| project id, name, subscriptionId, resourceGroup, location, type,
          kind, sku, properties, tags
"""

_KQL_SUMMARY = """
resources
| summarize count() by type
| project type, count_
"""


async def _query_graph_paginated(
    query: str,
    subscription_ids: list[str],
) -> list[dict[str, Any]]:
    """Execute a Resource Graph KQL query with automatic pagination."""
    all_rows: list[dict[str, Any]] = []
    skip_token: str | None = None

    sub_args = []
    for sid in subscription_ids:
        sub_args += ["--subscriptions", sid]

    while True:
        args = ["graph", "query", "--graph-query", query] + sub_args
        if skip_token:
            args += ["--skip-token", skip_token]

        raw = await run_az_with_retry(args)
        result = json.loads(raw)
        all_rows.extend(result.get("data", []))
        skip_token = result.get("skipToken")
        if not skip_token:
            break

    return all_rows


class ResourceGraphWorker(BaseWorker):
    async def run(self) -> dict[str, Any]:
        sub_ids = [s.id for s in self.config.subscriptions]
        output: dict[str, Any] = {}

        domains = [
            ("resources_compute", _KQL_COMPUTE),
            ("resources_storage", _KQL_STORAGE),
            ("resources_database", _KQL_DATABASE),
            ("resources_networking", _KQL_NETWORKING),
            ("resources_kubernetes", _KQL_KUBERNETES),
            ("resources_middleware", _KQL_MIDDLEWARE),
            ("resources_summary", _KQL_SUMMARY),
        ]

        for domain, kql in domains:
            if self._should_use_cache(domain):
                cached = self._read_raw(domain)
                info(f"  Resource Graph ({domain})  cached")
                output[domain] = cached
                continue

            try:
                rows = await _query_graph_paginated(kql.strip(), sub_ids)
                self._write_raw(domain, rows)
                output[domain] = rows
                success(f"  Resource Graph ({domain})  {len(rows)} rows")
            except Exception as exc:
                warning(f"  Resource Graph ({domain})  failed: {exc}")
                output[domain] = []

        return output
