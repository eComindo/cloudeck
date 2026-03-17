# Quickstart: Cloudeck Development Guide

**Date**: 2026-03-17  
**Branch**: `001-cloudeck-azure-report-cli`

---

## Prerequisites

- Python 3.11 or higher
- Az CLI ≥ 2.40.0 with `resource-graph` extension
- An Azure account with Reader access to at least one subscription

---

## 1. Install (Development Mode)

```bash
# Clone the repository
git clone <repo-url>
cd cloudeck

# Create and activate a virtual environment
python -m venv .venv
source .venv/bin/activate        # macOS / Linux
.venv\Scripts\activate           # Windows

# Install in editable mode with all dependencies
pip install -e .

# Install dev dependencies (pytest)
pip install pytest
```

---

## 2. Install Az CLI Prerequisites

```bash
# Add the resource-graph extension (one-time)
az extension add --name resource-graph

# Verify
cloudeck check
```

---

## 3. Configure a Customer

```bash
cloudeck init \
  --tenant xxxxxxxx-xxxx-xxxx-xxxx-xxxxxxxxxxxx \
  --subscription xxxxxxxx-xxxx-xxxx-xxxx-xxxxxxxxxxxx \
  --customer "My Customer" \
  --advisor-name "Your Name" \
  --advisor-company "Your Company"
```

This creates `.cloudeck/config.json` in the current directory.

---

## 4. Generate a Report

```bash
# Full report
cloudeck run

# Skip cost data (e.g., CSP subscription)
cloudeck run --skip-cost

# Force fresh data collection
cloudeck run --no-cache

# Custom output path + auto-open
cloudeck run --output ./my-report.pptx --open
```

---

## 5. Run Tests

```bash
# All tests (no live Azure calls required — uses fixtures)
pytest tests/

# Specific phase
pytest tests/test_parser/
pytest tests/test_analyzer/
pytest tests/test_renderer/
```

### Running Against Live Azure (optional)

```bash
# Set env var to enable live integration tests
CLOUDECK_LIVE_TEST=1 pytest tests/ -m live
```

Live tests require a valid `az login` session and a configured `.cloudeck/config.json`.

---

## 6. Project Layout Quick Reference

| Path | Purpose |
|---|---|
| `cloudeck/cli.py` | Click entry point — all commands |
| `cloudeck/config.py` | Config dataclass + load/save + env overrides |
| `cloudeck/checks.py` | `cloudeck check` prerequisite matrix |
| `cloudeck/collector/` | Az CLI workers (async, one per domain) |
| `cloudeck/parser/` | Normalize raw JSON → domain dataclasses |
| `cloudeck/analyzer/` | Rule engine → Finding instances + HealthScore |
| `cloudeck/renderer/` | python-pptx slide generation |
| `cloudeck/utils/az.py` | Az CLI subprocess wrapper + retry logic |
| `cloudeck/utils/logger.py` | Rich-based progress logging |
| `cloudeck/utils/paths.py` | Cross-platform pathlib helpers |
| `templates/` | Built-in PPT template (`cloudeck-template.pptx`) |
| `tests/fixtures/` | Sample JSON data for unit tests |
| `.cloudeck/` | Runtime data directory (gitignored) |
| `reports/` | Generated report output (gitignored) |

---

## 7. Adding a New Analysis Rule

1. Open the relevant rules module, e.g., `cloudeck/analyzer/rules_compute.py`.
2. Add a new function following this signature:

```python
def check_vm_something(vms: list[VirtualMachine], counter: FindingCounter) -> list[Finding]:
    findings = []
    for vm in vms:
        if <condition>:
            findings.append(Finding(
                instance_id=counter.next("VM-XXX"),
                rule_id="VM-XXX",
                severity="warning",
                category="compute",
                subscription_id=vm.subscription_id,
                subscription_name=vm.subscription_name,
                resource_id=vm.id,
                resource_name=vm.name,
                resource_type="virtualMachine",
                title="<Short title>",
                message="<Full description>",
                recommendation="<Actionable step>",
                effort="low",
                estimated_savings_usd=0.0,
            ))
    return findings
```

3. Register the function in `cloudeck/analyzer/engine.py` `COMPUTE_RULES` list.
4. Add a test in `tests/test_analyzer/test_rules_compute.py` using fixture data.

---

## 8. Adding a New Slide

1. Create `cloudeck/renderer/slides/<domain>.py`.
2. Implement a function with this signature:

```python
def render_<domain>(slide, data: ProcessedData, findings: list[Finding]) -> None:
    """Populate the slide with data, charts, and findings."""
    ...
```

3. Register it in `cloudeck/renderer/base.py` `ReportRenderer.render()`.

---

## 9. Key Design Decisions

| Decision | Rationale |
|---|---|
| `asyncio.create_subprocess_exec` for Az CLI | Security (no shell injection); predictable arg passing |
| `PathLib.Path` everywhere | Cross-platform — no hardcoded `/` or `\` |
| `CategoryChartData` for all charts | Covers all 6 chart types; no Excel dependency |
| `shutil.which("az")` | Handles Windows `az.cmd` resolution |
| Cache by mtime (24h TTL) | Simple; enables fast re-render iteration |
| Finding instance ID (`VM-001-0001`) | Unique per run; rule ID kept as separate field |
| Soft cap at 10 subscriptions | Keeps performance guarantee honest; doesn't block edge cases |

---

## 10. Environment Variables Reference

| Var | Purpose |
|---|---|
| `CLOUDECK_TENANT_ID` | Override tenant ID from config |
| `CLOUDECK_SUBSCRIPTION_IDS` | Comma-separated subscription GUIDs |
| `CLOUDECK_CUSTOMER_NAME` | Override customer name |
| `CLOUDECK_OUTPUT_DIR` | Override report output directory |
| `CLOUDECK_SKIP_COST` | Set `"true"` to skip cost collection |
| `CLOUDECK_SKIP_SECURITY` | Set `"true"` to skip security collection |
| `CLOUDECK_LIVE_TEST` | Set `"1"` to enable live Azure integration tests |
