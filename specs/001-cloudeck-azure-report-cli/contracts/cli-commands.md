# CLI Command Contracts: Cloudeck

**Date**: 2026-03-17  
**Branch**: `001-cloudeck-azure-report-cli`

This document defines the public CLI interface for Cloudeck. These contracts govern argument names, flags, exit codes, and output behavior. Any change to these signatures is a breaking change.

---

## Global Behavior

- All commands print progress and status to **stdout** (via Rich).
- All error messages are printed to **stderr**.
- All commands support `--help` (provided by Click automatically).
- Exit codes follow POSIX convention: `0` = success, `1` = expected error (missing prereq, config not found), `2` = unexpected error.

---

## `cloudeck check`

Verifies all prerequisites and reports pass/fail status for each item.

### Signature
```
cloudeck check
```

No arguments. No flags.

### Verified Items (in order)

| Item | Pass Condition |
|---|---|
| Az CLI on PATH | `az` is resolvable via `shutil.which("az")` |
| Az CLI version ≥ 2.40.0 | `az version` returns version ≥ 2.40.0 |
| `resource-graph` extension | `az extension show --name resource-graph` exits 0 |
| Azure authentication | `az account show` exits 0 (not expired) |
| Python version ≥ 3.11 | `sys.version_info >= (3, 11)` |
| `python-pptx` installed | `importlib.util.find_spec("pptx")` not None |
| `pandas` installed | `importlib.util.find_spec("pandas")` not None |
| `rich` installed | `importlib.util.find_spec("rich")` not None |
| Subscription access | `az account list` returns ≥ 1 accessible subscription |

### Output Format

```
Cloudeck Pre-flight Check
─────────────────────────
✓  Az CLI          2.67.0
✓  Az CLI version  ≥ 2.40.0
✓  resource-graph  extension installed
✓  Authentication  logged in as user@example.com
✓  Python          3.11.9
✓  python-pptx     0.6.23
✓  pandas          2.2.0
✓  rich            13.7.0
✗  Subscriptions   no accessible subscriptions found

1 check(s) failed. Fix the issues above then re-run `cloudeck check`.
```

### Exit Codes

| Code | Condition |
|---|---|
| `0` | All checks passed |
| `1` | One or more checks failed |

---

## `cloudeck init`

Initializes or updates the customer configuration file.

### Signature
```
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

### Arguments

| Flag | Required | Type | Description |
|---|---|---|---|
| `--tenant` | Yes | string | Azure Tenant ID (GUID) |
| `--subscription` | Yes (1+) | string | Subscription ID (GUID). Repeatable. |
| `--customer` | Yes | string | Customer display name (used in report) |
| `--advisor-name` | No | string | Advisor full name (default: empty) |
| `--advisor-company` | No | string | Advisor company (default: empty) |
| `--advisor-email` | No | string | Advisor email (default: empty) |
| `--report-dir` | No | path | Output directory for reports (default: `./reports`) |
| `--template-path` | No | path | Custom PPT template path (default: built-in) |

### Behavior
- Creates `.cloudeck/config.json` if it does not exist.
- Overwrites `.cloudeck/config.json` with new values if it already exists.
- Validates that `--tenant` and all `--subscription` values are non-empty strings (does not validate GUID format).
- Does NOT validate Azure connectivity — use `cloudeck check` for that.

### Output Format

```
Configuration saved to .cloudeck/config.json
  Customer      : Bank XYZ
  Tenant        : xxxxxxxx-xxxx-xxxx-xxxx-xxxxxxxxxxxx
  Subscriptions : Production (xxxx...), Non-Production (xxxx...)
  Report dir    : ./reports

Run `cloudeck check` to verify prerequisites, then `cloudeck run` to generate a report.
```

### Exit Codes

| Code | Condition |
|---|---|
| `0` | Configuration saved successfully |
| `1` | Required flags missing or validation error |

---

## `cloudeck run`

Executes the full pipeline: collect → parse → analyze → render.

### Signature
```
cloudeck run \
  [--output <PATH>] \
  [--open] \
  [--skip-cost] \
  [--skip-security] \
  [--no-cache]
```

### Arguments

| Flag | Default | Type | Description |
|---|---|---|---|
| `--output` | `./reports/{customer}_{YYYY-MM-DD}.pptx` | path | Output file path |
| `--open` | False | boolean flag | Open the report in the default viewer after completion |
| `--skip-cost` | False | boolean flag | Skip cost data collection and omit cost slide |
| `--skip-security` | False | boolean flag | Skip security data collection and omit security slide |
| `--no-cache` | False | boolean flag | Force fresh data collection, ignoring any cached raw data |

### Pre-flight Checks (always performed before collection)
1. Configuration file exists at `.cloudeck/config.json`
2. `az account show` returns a valid session (not expired)
3. `resource-graph` extension is installed

If any pre-flight check fails, the command exits with code `1` and a clear message — it does not attempt partial collection.

### Progress Output (to stdout via Rich)

```
Cloudeck Report Generator
Customer: Bank XYZ  |  Subscriptions: 2  |  Date: 2026-03-17

[1/4] Collecting data...
  ✓  Compute        (Production)      1.2s
  ✓  Compute        (Non-Production)  0.9s
  ✓  Storage        (Production)      1.1s
  ...
  ✗  Cost           (Production)      skipped (CSP subscription)

[2/4] Parsing data...
  ✓  Compute: 42 VMs, 18 disks
  ✓  Storage: 15 accounts
  ...

[3/4] Analyzing findings...
  Critical: 3  Warning: 12  Info: 8
  Health Score: 74/100 (Fair)

[4/4] Rendering report...
  ✓  12 slides generated

Report saved to: ./reports/bank-xyz_2026-03-17.pptx
```

### Exit Codes

| Code | Condition |
|---|---|
| `0` | Report generated successfully (even if some domains were skipped) |
| `1` | Pre-flight check failed OR all subscriptions failed to collect |
| `2` | Unexpected error (unhandled exception) |

### Important Behaviors
- If >10 subscriptions are configured, a warning is printed before collection begins but execution continues.
- If one subscription fails (after retries), collection continues for remaining subscriptions; the failure is recorded in Appendix A3.
- If all subscriptions fail, exit code `1` with a summary of all failures.
- If cost data returns null (CSP), cost collection is silently skipped and logged; no exit-code 1.
- Reports are always named using `slugified(customer_name)_{YYYY-MM-DD}.pptx` unless `--output` overrides.

---

## `cloudeck version`

Prints the installed tool version.

### Signature
```
cloudeck version
```

### Output
```
cloudeck 0.1.0
```

### Exit Codes

| Code | Condition |
|---|---|
| `0` | Always |

---

## Environment Variable Overrides

All config values can be overridden at runtime (useful for future automation):

| Env Var | Overrides | Type |
|---|---|---|
| `CLOUDECK_TENANT_ID` | `tenant_id` | string |
| `CLOUDECK_SUBSCRIPTION_IDS` | `subscriptions[].id` | comma-separated GUIDs |
| `CLOUDECK_CUSTOMER_NAME` | `customer_name` | string |
| `CLOUDECK_OUTPUT_DIR` | `report_dir` | path |
| `CLOUDECK_SKIP_COST` | `options.skip_cost` | `"true"` / `"1"` |
| `CLOUDECK_SKIP_SECURITY` | `options.skip_security` | `"true"` / `"1"` |

Env vars take precedence over values in `config.json`.
