# azure-report-kit

> Azure Cloud Usage Report Generator — CLI tool yang menghasilkan PowerPoint laporan penggunaan cloud untuk presentasi ke enterprise customer.

## Overview

`azure-report-kit` membungkus **Azure Resource Inventory (ARI)**, memproses output-nya, menerapkan analisis berbasis aturan (*rule-based smart analysis*), dan merender laporan **PowerPoint** berisi chart, insight, dan rekomendasi — siap dipresentasikan ke enterprise customer.

## Prerequisites

- Python 3.11+
- PowerShell 7+ (`pwsh`)
- Az PowerShell module
- AzureResourceInventory PowerShell module
- Azure login via `Connect-AzAccount`

Verifikasi semua prerequisite dengan:

```bash
report check
```

## Installation

```bash
pip install -e .
# atau
pip install -r requirements.txt
```

## Quick Start

```bash
# 1. Verifikasi prerequisite
report check

# 2. Inisialisasi konfigurasi customer
report init \
  --tenant <TENANT_ID> \
  --subscription <SUB_ID_1> \
  --subscription <SUB_ID_2> \
  --customer "Bank XYZ"

# 3. Jalankan report generation
report run

# Dengan opsi tambahan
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

`report run` menjalankan 4 phase secara sequential:

1. **COLLECT** — Invoke ARI via subprocess untuk setiap subscription, output Excel ke `.report/data/raw/`
2. **PARSE** — Baca Excel, merge semua subscription per domain ke `.report/data/processed/*.json`
3. **ANALYZE** — Jalankan rule engine, output `.report/findings.json`
4. **RENDER** — Build PowerPoint dari template + data + findings → `output/<customer>_<date>.pptx`

## Configuration

Config disimpan di `.report/config.json` setelah `report init`:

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

CLI flags di `report run` override nilai dari config file.

## Environment Variable Overrides

| Variable | Config Key |
|---|---|
| `REPORT_TENANT_ID` | `tenant_id` |
| `REPORT_SUBSCRIPTION_IDS` | `subscriptions` (comma-separated) |
| `REPORT_CUSTOMER_NAME` | `customer_name` |
| `REPORT_OUTPUT_DIR` | `report_dir` |

## Slides yang Dihasilkan

| Slide | Konten |
|---|---|
| 1 | Cover |
| 2 | Executive Summary |
| 3 | Subscription Overview *(>1 subscription)* |
| 4 | Compute Overview |
| 5 | Storage & Database |
| 6 | Networking |
| 7 | Security & Compliance *(jika `--include-security`)* |
| 8 | Cost Analysis *(jika `--include-costs`)* |
| 9 | Recommendations |
| 10 | Next Steps & Closing |
| A | Appendix (hidden): Full findings, raw tables, run metadata |

## License

MIT
