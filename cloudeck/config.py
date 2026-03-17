"""Configuration dataclasses and persistence for Cloudeck."""
from __future__ import annotations

import json
import os
from dataclasses import dataclass, field, asdict
from pathlib import Path


@dataclass
class SubscriptionConfig:
    id: str
    name: str


@dataclass
class ConfigOptions:
    skip_cost: bool = False
    skip_security: bool = False
    no_cache: bool = False


@dataclass
class Config:
    customer_name: str
    tenant_id: str
    subscriptions: list[SubscriptionConfig]
    report_dir: Path
    template_path: Path | None
    advisor_name: str
    advisor_company: str
    advisor_email: str
    options: ConfigOptions = field(default_factory=ConfigOptions)


def load_config(path: Path) -> Config:
    """Load Config from a JSON file."""
    with path.open("r", encoding="utf-8") as f:
        data = json.load(f)

    subscriptions = [
        SubscriptionConfig(id=s["id"], name=s["name"])
        for s in data.get("subscriptions", [])
    ]
    opts_data = data.get("options", {})
    options = ConfigOptions(
        skip_cost=opts_data.get("skip_cost", False),
        skip_security=opts_data.get("skip_security", False),
        no_cache=opts_data.get("no_cache", False),
    )
    template_path_raw = data.get("template_path")
    return Config(
        customer_name=data.get("customer_name", ""),
        tenant_id=data.get("tenant_id", ""),
        subscriptions=subscriptions,
        report_dir=Path(data.get("report_dir", "./reports")),
        template_path=Path(template_path_raw) if template_path_raw else None,
        advisor_name=data.get("advisor_name", ""),
        advisor_company=data.get("advisor_company", ""),
        advisor_email=data.get("advisor_email", ""),
        options=options,
    )


def save_config(config: Config, path: Path) -> None:
    """Persist Config to a JSON file, creating parent directories as needed."""
    path.parent.mkdir(parents=True, exist_ok=True)
    data = {
        "customer_name": config.customer_name,
        "tenant_id": config.tenant_id,
        "subscriptions": [{"id": s.id, "name": s.name} for s in config.subscriptions],
        "report_dir": str(config.report_dir),
        "template_path": str(config.template_path) if config.template_path else None,
        "advisor_name": config.advisor_name,
        "advisor_company": config.advisor_company,
        "advisor_email": config.advisor_email,
        "options": {
            "skip_cost": config.options.skip_cost,
            "skip_security": config.options.skip_security,
            "no_cache": config.options.no_cache,
        },
    }
    with path.open("w", encoding="utf-8") as f:
        json.dump(data, f, indent=2)


def apply_env_overrides(config: Config) -> Config:
    """Apply CLOUDECK_* environment variable overrides to the config."""
    tenant = os.environ.get("CLOUDECK_TENANT_ID")
    if tenant:
        config.tenant_id = tenant

    sub_ids = os.environ.get("CLOUDECK_SUBSCRIPTION_IDS")
    if sub_ids:
        ids = [s.strip() for s in sub_ids.split(",") if s.strip()]
        # Preserve names when id matches, otherwise use id as name
        existing_by_id = {s.id: s for s in config.subscriptions}
        config.subscriptions = [
            existing_by_id.get(i, SubscriptionConfig(id=i, name=i)) for i in ids
        ]

    customer = os.environ.get("CLOUDECK_CUSTOMER_NAME")
    if customer:
        config.customer_name = customer

    output_dir = os.environ.get("CLOUDECK_OUTPUT_DIR")
    if output_dir:
        config.report_dir = Path(output_dir)

    skip_cost = os.environ.get("CLOUDECK_SKIP_COST")
    if skip_cost is not None:
        config.options.skip_cost = skip_cost.lower() in ("1", "true", "yes")

    skip_security = os.environ.get("CLOUDECK_SKIP_SECURITY")
    if skip_security is not None:
        config.options.skip_security = skip_security.lower() in ("1", "true", "yes")

    return config
