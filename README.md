# Cloudeck — Azure Cloud Usage Report Generator

Generate a polished PowerPoint report covering compute, storage, database, networking, security, cost, and Advisor recommendations across one or more Azure subscriptions — in a single command.

---

## Prerequisites

| Requirement | Minimum Version |
|---|---|
| Python | 3.11+ |
| Azure CLI | 2.40.0+ |
| `resource-graph` extension | any |

**Install the Az CLI resource-graph extension (one-time):**
```bash
az extension add --name resource-graph
```

---

## Installation

**From PyPI (when published):**
```bash
pip install cloudeck
```

**Development / editable install:**
```bash
git clone <repo-url>
cd cloudeck

python -m venv .venv
source .venv/bin/activate        # macOS / Linux
.venv\Scripts\activate           # Windows

pip install -e .
```

---

## Quickstart

```bash
# 1. Verify all prerequisites
cloudeck check

# 2. Configure customer details (creates .cloudeck/config.json)
cloudeck init \
  --tenant xxxxxxxx-xxxx-xxxx-xxxx-xxxxxxxxxxxx \
  --subscription xxxxxxxx-xxxx-xxxx-xxxx-xxxxxxxxxxxx \
  --customer "Contoso Ltd" \
  --advisor-name "Jane Smith" \
  --advisor-company "Cloud Consulting Co."

# 3. Generate the report
cloudeck run
```

The report is saved to `./reports/contoso-ltd_YYYY-MM-DD.pptx`.

---

## Command Reference

### `cloudeck version`

Print the installed version of Cloudeck.

```bash
cloudeck version
```

---

### `cloudeck check`

Verify all prerequisites and report pass/fail status.

```bash
cloudeck check
```

Checks performed (in order):

| Item | Pass Condition |
|---|---|
| Az CLI on PATH | `az` resolvable via `shutil.which` |
| Az CLI version ≥ 2.40.0 | `az version` ≥ 2.40.0 |
| `resource-graph` extension | extension installed |
| Azure authentication | `az account show` succeeds |
| Python ≥ 3.11 | `sys.version_info >= (3, 11)` |
| `python-pptx` installed | importable |
| `pandas` installed | importable |
| `rich` installed | importable |
| Subscription access | `az account list` returns ≥ 1 subscription |

**Exit codes:** `0` = all pass, `1` = one or more failed.

---

### `cloudeck init`

Create or overwrite `.cloudeck/config.json` with customer details.

```bash
cloudeck init \
  --tenant <TENANT_ID> \
  --subscription <SUB_ID> [--subscription <SUB_ID> ...] \
  --customer <CUSTOMER_NAME> \
  [--advisor-name <NAME>] \
  [--advisor-company <COMPANY>] \
  [--advisor-email <EMAIL>] \
  [--report-dir <PATH>] \
  [--template-path <PATH>]
```

| Flag | Required | Description |
|---|---|---|
| `--tenant` | Yes | Azure Tenant ID (GUID) |
| `--subscription` | Yes (repeatable) | Subscription ID (GUID). Pass multiple times for multi-sub reports. |
| `--customer` | Yes | Customer display name used in the report title |
| `--advisor-name` | No | Advisor full name |
| `--advisor-company` | No | Advisor company |
| `--advisor-email` | No | Advisor email address |
| `--report-dir` | No | Output directory (default: `./reports`) |
| `--template-path` | No | Custom `.pptx` template path (default: built-in Azure theme) |

**Exit codes:** `0` = saved, `1` = validation error.

---

### `cloudeck run`

Run the full pipeline: collect → parse → analyze → render.

```bash
cloudeck run [OPTIONS]
```

| Flag | Default | Description |
|---|---|---|
| `--output PATH` | `./reports/{customer}_{YYYY-MM-DD}.pptx` | Override output file path |
| `--open` | off | Open the report in the default viewer after completion |
| `--skip-cost` | off | Skip cost data collection; omit Cost slide |
| `--skip-security` | off | Skip security data collection; omit Security slide |
| `--no-cache` | off | Force fresh data collection, ignoring cached raw data (cache TTL: 24 h) |

**Examples:**

```bash
# Standard run
cloudeck run

# Skip cost data (e.g. CSP subscription)
cloudeck run --skip-cost

# Force fresh collection + open when done
cloudeck run --no-cache --open

# Write to a specific path
cloudeck run --output /tmp/contoso-2026-03-17.pptx
```

**Exit codes:** `0` = report generated, `1` = pre-flight failed / all subscriptions failed, `2` = unexpected error.

---

## Output

Reports are saved to `./reports/` (or the directory configured in `cloudeck init --report-dir`):

```
./reports/contoso-ltd_2026-03-17.pptx
```

The report contains:

| Slide | Content |
|---|---|
| Cover | Customer name, date, advisor details |
| Executive Summary | Health score, resource counts, top findings |
| Subscription Overview | Resource breakdown by subscription (multi-sub only) |
| Compute | VMs, disks, rightsizing findings |
| Storage | Storage accounts, redundancy, security findings |
| Database | SQL/PostgreSQL/MySQL, version and endpoint findings |
| Networking | VNets, NSGs, public IP findings |
| Security | Secure score, unhealthy assessments, alert counts |
| Cost | Monthly spend, MoM trend, budget status |
| Advisor | Recommendations by category and impact |
| Recommendations | Prioritized action list (Critical → Warning → Info) |
| Next Steps | Agreed actions table, next review date |
| Appendix | Full findings table, resource inventory, run metadata |

---

## Caching

Raw data from Azure is cached in `.cloudeck/data/raw/` for 24 hours. On the second run within that window, no Az CLI calls are made and the report renders from cache.

Use `--no-cache` to force fresh collection.

---

## Environment Variables

All `cloudeck init` values can be overridden at runtime via environment variables:

| Variable | Overrides |
|---|---|
| `CLOUDECK_TENANT` | `--tenant` |
| `CLOUDECK_SUBSCRIPTION` | `--subscription` (comma-separated) |
| `CLOUDECK_CUSTOMER` | `--customer` |
| `CLOUDECK_REPORT_DIR` | `--report-dir` |
| `CLOUDECK_TEMPLATE_PATH` | `--template-path` |
| `CLOUDECK_SKIP_COST` | `--skip-cost` (set to `1` to enable) |
| `CLOUDECK_SKIP_SECURITY` | `--skip-security` (set to `1` to enable) |

---

## Project Layout

```
cloudeck/
    cli.py              # Click entry points
    checks.py           # cloudeck check logic
    config.py           # Config dataclasses + load/save
    collector/          # Async Azure data collection
    parser/             # Raw JSON → structured dataclasses
    analyzer/           # Rule engine → findings + health scores
    renderer/           # python-pptx slide renderers
        slides/         # One module per slide
    templates/          # Built-in cloudeck-template.pptx
    utils/              # paths, logger, az wrapper
```

---

## Developer Guide

See [`specs/001-cloudeck-azure-report-cli/quickstart.md`](specs/001-cloudeck-azure-report-cli/quickstart.md) for the full developer guide including architecture overview, data flow diagrams, and contribution notes.

---

## License

See [LICENSE](LICENSE).
