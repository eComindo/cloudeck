# Data Model: Cloudeck — Azure Cloud Usage Report Generator

**Date**: 2026-03-17  
**Branch**: `001-cloudeck-azure-report-cli`

---

## Overview

All models are Python `dataclass` or `TypedDict` objects defined in their respective modules. They flow strictly one-directionally through the pipeline: **Raw JSON → Domain Model → Finding → Report**.

```
Az CLI output (raw JSON)
    ↓ parser/
Domain Models (typed dataclasses)
    ↓ analyzer/
Finding instances + HealthScore
    ↓ renderer/
PowerPoint slides (.pptx)
```

---

## Configuration

**Module**: `cloudeck/config.py`

```python
@dataclass
class SubscriptionConfig:
    id: str           # Azure subscription GUID
    name: str         # Human-friendly label, e.g. "Production"

@dataclass
class Config:
    customer_name: str
    tenant_id: str
    subscriptions: list[SubscriptionConfig]
    report_dir: Path                            # default: ./reports
    template_path: Path | None                  # None → use built-in default
    advisor_name: str
    advisor_company: str
    advisor_email: str                          # optional, empty string if absent
    options: ConfigOptions

@dataclass
class ConfigOptions:
    skip_cost: bool = False
    skip_security: bool = False
```

**Persistence**: JSON at `.cloudeck/config.json`.  
**Env-var overrides** (all optional):

| Env Var | Field |
|---|---|
| `CLOUDECK_TENANT_ID` | `tenant_id` |
| `CLOUDECK_SUBSCRIPTION_IDS` | `subscriptions[].id` (comma-separated GUIDs) |
| `CLOUDECK_CUSTOMER_NAME` | `customer_name` |
| `CLOUDECK_OUTPUT_DIR` | `report_dir` |
| `CLOUDECK_SKIP_COST` | `options.skip_cost` |
| `CLOUDECK_SKIP_SECURITY` | `options.skip_security` |

---

## Domain Models (output of parser phase)

### Compute

**Module**: `cloudeck/parser/compute.py`  
**Processed file**: `.cloudeck/data/processed/compute.json`

```python
@dataclass
class VirtualMachine:
    id: str
    name: str
    subscription_id: str
    subscription_name: str
    resource_group: str
    location: str
    status: str           # "running" | "deallocated" | "stopped" | "unknown"
    vm_size: str          # e.g. "Standard_D4s_v3"
    os_type: str          # "Linux" | "Windows"
    os_disk_type: str     # "Premium_LRS" | "Standard_LRS" | etc.
    has_managed_disk: bool
    tags: dict[str, str]

@dataclass
class Disk:
    id: str
    name: str
    subscription_id: str
    subscription_name: str
    resource_group: str
    location: str
    disk_state: str       # "Attached" | "Unattached" | "Reserved"
    disk_size_gb: int
    sku_name: str         # "Premium_LRS" | "Standard_LRS" | etc.
    tags: dict[str, str]
```

---

### Storage

**Module**: `cloudeck/parser/storage.py`  
**Processed file**: `.cloudeck/data/processed/storage.json`

```python
@dataclass
class StorageAccount:
    id: str
    name: str
    subscription_id: str
    subscription_name: str
    resource_group: str
    location: str
    kind: str                       # "StorageV2" | "BlobStorage" | etc.
    sku_name: str                   # "Standard_LRS" | "Standard_GRS" | etc.
    sku_tier: str                   # "Standard" | "Premium"
    allow_blob_public_access: bool
    https_only: bool
    encryption_enabled: bool
    has_lifecycle_policy: bool
    public_network_access: str      # "Enabled" | "Disabled"
    tags: dict[str, str]
```

---

### Database

**Module**: `cloudeck/parser/database.py`  
**Processed file**: `.cloudeck/data/processed/database.json`

```python
@dataclass
class DatabaseInstance:
    id: str
    name: str
    db_type: str              # "sql_database" | "postgresql_flexible" |
                              # "postgresql" | "cosmosdb" | "mysql_flexible" | "mysql"
    subscription_id: str
    subscription_name: str
    resource_group: str
    location: str
    version: str | None       # server version where applicable
    sku_model: str | None     # "DTU" | "vCore" | None
    public_endpoint_enabled: bool
    backup_policy_configured: bool
    tags: dict[str, str]
```

---

### Networking

**Module**: `cloudeck/parser/networking.py`  
**Processed file**: `.cloudeck/data/processed/networking.json`

```python
@dataclass
class NsgRule:
    name: str
    direction: str           # "Inbound" | "Outbound"
    access: str              # "Allow" | "Deny"
    protocol: str            # "Tcp" | "Udp" | "*"
    source_address: str      # e.g. "0.0.0.0/0" | "Internet" | "*"
    destination_port: str    # "22" | "3389" | "1433" | "*"
    priority: int

@dataclass
class NetworkSecurityGroup:
    id: str
    name: str
    subscription_id: str
    subscription_name: str
    resource_group: str
    location: str
    rules: list[NsgRule]

@dataclass
class VirtualNetwork:
    id: str
    name: str
    subscription_id: str
    subscription_name: str
    resource_group: str
    location: str
    subnet_count: int
    has_nsg_on_all_subnets: bool

@dataclass
class PublicIpAddress:
    id: str
    name: str
    subscription_id: str
    subscription_name: str
    resource_group: str
    location: str
    is_attached: bool         # False = orphaned
    tags: dict[str, str]
```

---

### Security

**Module**: `cloudeck/parser/security.py`  
**Processed file**: `.cloudeck/data/processed/security.json`

```python
@dataclass
class SecureScore:
    subscription_id: str
    subscription_name: str
    score: float          # 0.0 – 100.0
    max_score: float
    percentage: float     # score / max_score * 100

@dataclass
class SecurityAssessment:
    id: str
    subscription_id: str
    subscription_name: str
    display_name: str
    status: str           # "Healthy" | "Unhealthy" | "NotApplicable"
    category: str         # "Identity" | "Compute" | "Data" | "Network" | "AppServices" | "Other"

@dataclass
class SecurityAlert:
    id: str
    subscription_id: str
    subscription_name: str
    alert_name: str
    severity: str         # "High" | "Medium" | "Low" | "Informational"
    status: str           # "Active" | "Dismissed" | "Resolved"
    resource_id: str
```

---

### Advisor

**Module**: `cloudeck/parser/advisor.py`  
**Processed file**: `.cloudeck/data/processed/advisor.json`

```python
@dataclass
class AdvisorRecommendation:
    id: str
    subscription_id: str
    subscription_name: str
    category: str         # "Cost" | "Security" | "Reliability" | "Performance" | "OperationalExcellence"
    impact: str           # "High" | "Medium" | "Low"
    short_description: str
    resource_id: str
    estimated_annual_savings_usd: float   # 0.0 if not a cost recommendation
```

---

### Cost

**Module**: `cloudeck/parser/cost.py`  
**Processed file**: `.cloudeck/data/processed/cost.json`

```python
@dataclass
class CostEntry:
    subscription_id: str
    subscription_name: str
    resource_id: str
    resource_name: str
    service_name: str
    cost_usd: float
    period: str           # "current" | "previous"

@dataclass
class CostSummary:
    subscription_id: str
    subscription_name: str
    current_month_usd: float
    previous_month_usd: float
    mom_change_pct: float              # positive = increase, negative = decrease
    has_budget_alert: bool
    data_available: bool               # False if CSP/permission issue (null response)
```

---

## Analysis Models

**Module**: `cloudeck/analyzer/models.py`

```python
@dataclass
class Finding:
    instance_id: str          # Unique per report run, e.g. "VM-001-0001"
    rule_id: str              # Rule template ID, e.g. "VM-001"
    severity: str             # "critical" | "warning" | "info"
    category: str             # "compute" | "storage" | "database" | "networking" |
                              # "security" | "cost"
    subscription_id: str
    subscription_name: str
    resource_id: str
    resource_name: str
    resource_type: str
    title: str                # Short human-readable title
    message: str              # Full description of the issue
    recommendation: str       # Actionable remediation step
    effort: str               # "low" | "medium" | "high"
    estimated_savings_usd: float   # Annual USD; 0.0 if not applicable

@dataclass
class HealthScore:
    score: float              # 0.0 – 100.0, clamped
    label: str                # "Good" | "Fair" | "At Risk"
    critical_count: int
    warning_count: int
    info_count: int
    subscription_id: str | None   # None = overall environment score
```

**Finding instance_id** format: `{RULE_ID}-{SEQUENCE:04d}`  
Sequence is global and monotonically increasing within a single report run (not per-rule).

---

## State Transitions

### VM Status
```
Az CLI powerState field → normalized status
"PowerState/running"      → "running"
"PowerState/deallocated"  → "deallocated"
"PowerState/stopped"      → "stopped"
anything else             → "unknown"
```

### Cost Data Availability
```
az consumption response → data_available
null / empty list       → False (CSP or permission issue)
non-empty list          → True
```

### Cache State
```
Raw file exists AND mtime < 24h AND --no-cache not set → valid (skip collection)
otherwise                                               → stale (re-collect)
```

---

## Validation Rules

| Entity | Field | Rule |
|---|---|---|
| Config | `subscriptions` | At least 1 item required |
| Config | `tenant_id` | Non-empty string |
| Finding | `severity` | Must be one of `critical`, `warning`, `info` |
| Finding | `effort` | Must be one of `low`, `medium`, `high` |
| HealthScore | `score` | Clamped to [0.0, 100.0] |
| CostSummary | `mom_change_pct` | Set to 0.0 when `data_available = False` |
