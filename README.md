# azure-report-kit

> Azure Cloud Usage Report Generator — a CLI tool that produces PowerPoint reports on Azure cloud usage for enterprise customer presentations.

## Overview

`azure-report-kit` wraps **Azure Resource Inventory (ARI)**, processes its output, applies rule-based smart analysis, and renders a **PowerPoint** report containing charts, insights, and actionable recommendations — ready to be presented to enterprise customers.

## Installation

It is recommended to use a virtual environment:

```bash
# Create and activate a virtual environment
python3 -m venv .venv
source .venv/bin/activate        # macOS / Linux
# .venv\Scripts\activate         # Windows PowerShell

# Install the package (makes the `report` command available)
pip install -e .
# or
pip install -r requirements.txt
```

> **Note:** The `report` command is only available after installation. Running `report check` before installing will result in "command not found".

## Prerequisites

- Python 3.11+
- PowerShell 7+ (`pwsh`)
- Az PowerShell module
- AzureResourceInventory PowerShell module
- Azure login via `Connect-AzAccount`

After installing, verify all prerequisites with:

```bash
report check
```

## Quick Start

```bash
# 1. Install the package (required before running any command)
pip install -e .

# 2. Verify prerequisites
report check

# 3. Initialize customer configuration
report init \
  --tenant <TENANT_ID> \
  --subscription <SUB_ID_1> \
  --subscription <SUB_ID_2> \
  --customer "Bank XYZ"

# 4. Run report generation
report run

# With additional options
report run \
  --output ./reports/bank-xyz-march-2026.pptx \
  --include-costs \
  --include-security \
  --skip-diagram \
  --open
```

## Project Structure

```
azure-report-kit/
├── report/                     # source code
│   ├── cli.py                  # Click CLI (init, run, check)
│   ├── collector.py            # ARI subprocess wrapper
│   ├── parser.py               # Excel → structured JSON
│   ├── analyzer.py             # rule engine → findings
│   ├── renderer.py             # python-pptx slide builder
│   ├── checks.py               # prerequisite checker
│   └── utils/
│       ├── paths.py            # cross-platform path handling
│       └── logger.py           # structured CLI logging
├── templates/
│   └── azure-report.pptx       # master PPT template
├── tests/
│   ├── test_parser.py
│   ├── test_analyzer.py
│   ├── test_renderer.py
│   └── fixtures/
│       └── sample-findings.json
├── pyproject.toml
├── requirements.txt
└── README.md
```

## Workflow

`report run` executes 4 phases sequentially:

1. **COLLECT** — Invoke ARI via subprocess for each subscription; Excel output saved to `.report/data/raw/`
2. **PARSE** — Read Excel files, merge all subscriptions per domain into `.report/data/processed/*.json`
3. **ANALYZE** — Run the rule engine; output written to `.report/findings.json`
4. **RENDER** — Build PowerPoint from template + data + findings → `output/<customer>_<date>.pptx`

## Configuration

Configuration is saved to `.report/config.json` after running `report init`:

```json
{
  "customer_name": "Bank XYZ",
  "tenant_id": "xxxxxxxx-xxxx-xxxx-xxxx-xxxxxxxxxxxx",
  "subscriptions": [
    { "id": "xxxxxxxx-xxxx-xxxx-xxxx-xxxxxxxxxxxx", "name": "Production" },
    { "id": "xxxxxxxx-xxxx-xxxx-xxxx-xxxxxxxxxxxx", "name": "Non-Production" }
  ],
  "options": {
    "include_costs": false,
    "include_security": false,
    "skip_diagram": true
  },
  "report_dir": "./reports",
  "template_path": "./templates/azure-report.pptx"
}
```

CLI flags passed to `report run` override the values in the config file.

## Environment Variable Overrides

| Variable | Config Key |
|---|---|
| `REPORT_TENANT_ID` | `tenant_id` |
| `REPORT_SUBSCRIPTION_IDS` | `subscriptions` (comma-separated) |
| `REPORT_CUSTOMER_NAME` | `customer_name` |
| `REPORT_OUTPUT_DIR` | `report_dir` |

## Generated Slides

| Slide | Content |
|---|---|
| 1 | Cover |
| 2 | Executive Summary |
| 3 | Subscription Overview *(only with >1 subscription)* |
| 4 | Compute Overview |
| 5 | Storage & Database |
| 6 | Networking |
| 7 | Security & Compliance *(requires `--include-security`)* |
| 8 | Cost Analysis *(requires `--include-costs`)* |
| 9 | Recommendations |
| 10 | Next Steps & Closing |
| A | Appendix (hidden): full findings, raw resource tables, run metadata |

## License

MIT
