# Spec: azure-report-kit

> Azure Cloud Usage Report Generator — CLI tool yang menghasilkan PowerPoint laporan penggunaan cloud untuk presentasi ke enterprise customer.

**Version:** 0.1  
**Status:** Draft  
**Last Updated:** 2026-03-13

---

## Table of Contents

1. [Project Overview](#1-project-overview)
2. [Goals & Non-Goals](#2-goals--non-goals)
3. [User Story](#3-user-story)
4. [Architecture Overview](#4-architecture-overview)
5. [Workflow](#5-workflow)
6. [CLI Interface](#6-cli-interface)
7. [Prerequisites](#7-prerequisites)
8. [Phase: COLLECT](#8-phase-collect)
9. [Phase: PARSE](#9-phase-parse)
10. [Phase: ANALYZE](#10-phase-analyze)
11. [Phase: RENDER](#11-phase-render)
12. [Slide Structure & Template](#12-slide-structure--template)
13. [Project Structure](#13-project-structure)
14. [Cross-Platform Considerations](#14-cross-platform-considerations)
15. [Future Extension Points](#15-future-extension-points)
16. [Open Items](#16-open-items)

---

## 1. Project Overview

`azure-report-kit` adalah CLI tool yang membungkus **Azure Resource Inventory (ARI)**, memproses output-nya, menerapkan analisis berbasis aturan (rule-based smart analysis), dan merender laporan **PowerPoint** berisi chart, insight, dan rekomendasi — siap dipresentasikan ke enterprise customer.

Tool ini dirancang untuk dijalankan oleh cloud advisor dari terminal VS Code sebelum meeting customer, dengan output berupa file `.pptx` yang bisa langsung dibuka dan dipresentasikan.

---

## 2. Goals & Non-Goals

### Goals

- Generate laporan PPT profesional dari data Azure multi-subscription dengan satu command
- Surface rekomendasi actionable menggunakan rule-based smart analysis (bukan LLM)
- Tampilkan chart dan visual summary — bukan hanya tabel atau plain text
- Jalan di **Windows dan macOS** dari CLI (VS Code terminal friendly)
- Arsitektur tidak menghalangi upgrade ke scheduled/automated execution di masa depan

### Non-Goals (untuk sekarang)

- LLM-generated narrative
- Web UI atau dashboard
- Real-time monitoring
- Self-service eksekusi oleh customer
- Multi-language report output

---

## 3. User Story

> Sebagai cloud advisor, saya ingin menjalankan satu CLI command yang terkoneksi ke environment Azure customer, mengumpulkan data resource dari semua subscription, menganalisis usage dan rekomendasi, lalu menghasilkan PowerPoint report — sehingga saya bisa mempresentasikan cloud health customer secara terstruktur tanpa harus merakit data secara manual.

### Acceptance Criteria

- [ ] `report check` memverifikasi semua prerequisite dan memberikan instruksi jelas jika ada yang missing
- [ ] `report init` menyimpan konfigurasi customer (tenant, subscriptions, nama customer)
- [ ] `report run` menghasilkan file `.pptx` yang bisa langsung dibuka
- [ ] Laporan mencakup semua subscription yang dikonfigurasi dalam satu dokumen terpadu
- [ ] Setiap section slide mengandung minimal satu chart (bukan plain text atau tabel saja)
- [ ] Findings dan rekomendasi diprioritaskan berdasarkan severity (Critical → Warning → Info)
- [ ] Tool berjalan di Windows (PowerShell 7+) dan macOS tanpa modifikasi kode
- [ ] Jika satu subscription gagal diambil datanya, proses tetap berjalan untuk subscription lainnya dengan log error

---

## 4. Architecture Overview

```
┌─────────────────────────────────────────────────────────────┐
│                        CLI (Click)                          │
│              report init / run / check                      │
└──────────────────────────┬──────────────────────────────────┘
                           │
           ┌───────────────▼───────────────┐
           │         collector.py          │
           │   Invoke ARI via subprocess   │
           │   (pwsh → PowerShell module)  │
           └───────────────┬───────────────┘
                           │ ARI Excel output (.xlsx)
           ┌───────────────▼───────────────┐
           │          parser.py            │
           │   Excel → structured JSON     │
           │   per domain, per subscription│
           └───────────────┬───────────────┘
                           │ processed JSON
           ┌───────────────▼───────────────┐
           │         analyzer.py           │
           │   Rule-based engine           │
           │   → findings.json             │
           └───────────────┬───────────────┘
                           │ findings + data
           ┌───────────────▼───────────────┐
           │         renderer.py           │
           │   python-pptx                 │
           │   → azure-report.pptx         │
           └───────────────────────────────┘
```

**Data flow per subscription:**  
Setiap subscription diproses secara sequential oleh ARI. Hasil per subscription di-merge di layer parser menjadi satu dataset terpadu sebelum masuk ke analyzer dan renderer.

---

## 5. Workflow

```
report run
    │
    ├── 1. COLLECT
    │       Untuk setiap subscription:
    │       └── Invoke-ARI → output Excel ke .report/data/raw/<sub-id>/
    │
    ├── 2. PARSE
    │       Baca setiap Excel → extract sheets yang relevan
    │       → merge semua subscription → .report/data/processed/*.json
    │
    ├── 3. ANALYZE
    │       Jalankan rule engine atas processed data
    │       → .report/findings.json (findings per resource, per subscription)
    │
    ├── 4. RENDER
    │       Load template PPT
    │       Populate slides dengan data + findings
    │       Generate charts inline via python-pptx
    │       → output/<customer>_<date>.pptx
    │
    └── 5. DONE
            Log path output file
            Opsional: buka file otomatis (--open flag)
```

---

## 6. CLI Interface

### Commands

```bash
# Cek semua prerequisite
report check

# Initialize konfigurasi untuk satu customer
report init \
  --tenant <TENANT_ID> \
  --subscription <SUB_ID_1> \
  --subscription <SUB_ID_2> \
  --customer "Bank XYZ"

# Jalankan full report dengan default config
report run

# Dengan opsi tambahan
report run \
  --output ./reports/bank-xyz-march-2026.pptx \
  --include-costs \         # include cost data (butuh Az.CostManagement)
  --include-security \      # include Security Center data
  --skip-diagram \          # skip ARI network diagram
  --open                    # buka PPT setelah selesai
```

### Config File (`.report/config.json`)

```json
{
  "customer_name": "Bank XYZ",
  "tenant_id": "xxxxxxxx-xxxx-xxxx-xxxx-xxxxxxxxxxxx",
  "subscriptions": [
    {
      "id": "xxxxxxxx-xxxx-xxxx-xxxx-xxxxxxxxxxxx",
      "name": "Production"
    },
    {
      "id": "xxxxxxxx-xxxx-xxxx-xxxx-xxxxxxxxxxxx",
      "name": "Non-Production"
    }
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

Config di-override oleh flag CLI jika disertakan saat `report run`.

---

## 7. Prerequisites

### `report check` akan memverifikasi:

| Prerequisite | Check Method | Instruksi jika Missing |
|---|---|---|
| PowerShell 7+ (`pwsh`) | `pwsh --version` | Link download: https://aka.ms/powershell |
| Az PowerShell module | `pwsh -c "Get-Module Az -ListAvailable"` | `Install-Module Az -Scope CurrentUser` |
| AzureResourceInventory module | `pwsh -c "Get-Module AzureResourceInventory -ListAvailable"` | `Install-Module AzureResourceInventory` |
| Python 3.11+ | `python --version` | Link download: https://python.org |
| pip dependencies | `pip show python-pptx pandas click openpyxl` | `pip install -r requirements.txt` |
| Azure login status | `pwsh -c "Get-AzContext"` | `pwsh -c "Connect-AzAccount"` |

Jika ada item yang missing, `report check` menampilkan ringkasan dan berhenti — tidak otomatis menginstall tanpa konfirmasi user.

### Auth Model (Fase ini)

**Interactive login only.** User harus sudah login via `Connect-AzAccount` sebelum menjalankan `report run`. Tool akan verifikasi login status di awal setiap run dan exit dengan pesan jelas jika belum login.

Service Principal auth direncanakan untuk fase berikutnya (Opsi C readiness).

---

## 8. Phase: COLLECT

### Mekanisme

Python memanggil ARI via subprocess untuk setiap subscription secara sequential:

```python
import subprocess
import platform

def run_ari(tenant_id: str, subscription_id: str, output_dir: str, options: dict):
    cmd = [
        "pwsh", "-NonInteractive", "-Command",
        f"Import-Module AzureResourceInventory; Invoke-ARI",
        f"-TenantID {tenant_id}",
        f"-SubscriptionID {subscription_id}",
        f"-ReportDir '{output_dir}'",
        f"-ReportName 'ari-{subscription_id[:8]}'",
    ]

    if options.get("include_security"):
        cmd.append("-SecurityCenter")
    if options.get("include_costs"):
        cmd.append("-IncludeCosts")
    if options.get("skip_diagram"):
        cmd.append("-SkipDiagram")

    result = subprocess.run(cmd, capture_output=True, text=True)
    return result
```

### Output

Setiap subscription menghasilkan file di:

```
.report/data/raw/
├── ari-<sub-id-prefix>_<date>.xlsx   ← subscription 1
├── ari-<sub-id-prefix>_<date>.xlsx   ← subscription 2
└── ...
```

### Error Handling

- Jika satu subscription gagal (misal: insufficient permissions), log error dan lanjut ke subscription berikutnya
- Jika **semua** subscription gagal, exit dengan pesan error dan kode non-zero
- Timeout per subscription: 10 menit (configurable)

---

## 9. Phase: PARSE

### ARI Sheets yang Diekstrak

| ARI Sheet Name | Domain | Digunakan untuk Slide |
|---|---|---|
| `Overview` | Summary | Executive Summary |
| `VirtualMachines` | Compute | Compute Overview |
| `Disks` | Compute | Compute Overview |
| `StorageAccounts` | Storage | Storage & Database |
| `SQLDatabases` | Database | Storage & Database |
| `CosmosDB` | Database | Storage & Database |
| `PostgreSQL` | Database | Storage & Database |
| `VirtualNetworks` | Networking | Networking |
| `Subnets` | Networking | Networking |
| `NetworkSecurityGroups` | Networking | Networking |
| `Advisor` | Recommendations | Recommendations |
| `SecurityCenter` | Security | Security *(conditional)* |
| `Costs` | Cost | Cost Analysis *(conditional)* |

### Merge Strategy (Multi-Subscription)

Setiap sheet dari semua subscription di-concat menjadi satu DataFrame dengan tambahan kolom `subscription_id` dan `subscription_name`. Ini memungkinkan filtering dan grouping per subscription di layer analyzer dan renderer.

### Output

```
.report/data/processed/
├── compute.json
├── storage.json
├── database.json
├── networking.json
├── advisor.json
├── security.json       ← hanya jika --include-security
└── costs.json          ← hanya jika --include-costs
```

---

## 10. Phase: ANALYZE

### Prinsip Rule Engine

- Setiap rule menghasilkan satu atau lebih `Finding`
- Finding memiliki struktur standar:

```json
{
  "id": "VM-001",
  "severity": "warning",
  "subscription_id": "xxxx",
  "subscription_name": "Production",
  "resource_id": "/subscriptions/.../virtualMachines/my-vm",
  "resource_name": "my-vm",
  "resource_type": "VirtualMachine",
  "title": "Idle VM Detected",
  "message": "VM 'my-vm' has been deallocated for more than 7 days.",
  "recommendation": "Review if this VM is still needed. If not, delete to avoid disk costs.",
  "category": "compute"
}
```

- Severity: `critical` | `warning` | `info`

### Rules

#### Compute

| Rule ID | Kondisi | Severity | Rekomendasi |
|---|---|---|---|
| VM-001 | VM status `Deallocated` | `warning` | Review apakah VM masih dibutuhkan |
| VM-002 | VM di-flag `underutilized` oleh Azure Advisor | `warning` | Right-size ke SKU yang lebih kecil |
| VM-003 | VM tanpa tag `owner` atau `environment` | `info` | Tambahkan tagging policy |
| VM-004 | VM menggunakan unmanaged disk | `warning` | Migrasi ke managed disk |

#### Storage

| Rule ID | Kondisi | Severity | Rekomendasi |
|---|---|---|---|
| ST-001 | Storage account dengan `allowBlobPublicAccess: true` | `critical` | Disable public blob access |
| ST-002 | Storage account tanpa encryption at rest | `critical` | Enable Storage Service Encryption |
| ST-003 | Storage account tanpa lifecycle management policy | `info` | Tambahkan lifecycle policy untuk cost saving |
| ST-004 | Storage account menggunakan `LRS` di production subscription | `warning` | Pertimbangkan `ZRS` atau `GRS` untuk resiliency |

#### Networking

| Rule ID | Kondisi | Severity | Rekomendasi |
|---|---|---|---|
| NET-001 | NSG dengan inbound rule allow `*` dari `0.0.0.0/0` di port sensitif (22, 3389, 1433) | `critical` | Restrict source IP atau gunakan Bastion/JIT |
| NET-002 | VNet tanpa subnet segmentation (hanya 1 subnet) | `warning` | Segmentasi subnet per tier (app, data, mgmt) |
| NET-003 | Subnet tanpa NSG attached | `warning` | Attach NSG ke semua subnet |

#### Cost (jika data tersedia)

| Rule ID | Kondisi | Severity | Rekomendasi |
|---|---|---|---|
| COST-001 | Subscription tanpa budget alert | `warning` | Set budget alert di Azure Cost Management |
| COST-002 | Resource cost MoM increase > 20% | `warning` | Investigasi penyebab cost spike |
| COST-003 | Top 3 cost drivers | `info` | Selalu ditampilkan sebagai awareness |

#### Security (jika data tersedia)

| Rule ID | Kondisi | Severity | Rekomendasi |
|---|---|---|---|
| SEC-001 | Secure Score < 70% | `critical` | Prioritaskan rekomendasi Security Center |
| SEC-002 | Unresolved findings dengan severity `High` di Security Center | `critical` | Resolve segera |
| SEC-003 | MFA tidak enabled untuk admin accounts | `critical` | Enable MFA via Conditional Access |

### Output

```
.report/findings.json   ← array of Finding objects, sorted by severity
```

---

## 11. Phase: RENDER

### Library

`python-pptx` untuk semua operasi PPT. Chart dirender menggunakan `python-pptx`'s built-in `add_chart()` method yang menghasilkan chart native PowerPoint (bukan gambar) — sehingga masih bisa diedit oleh presenter jika diperlukan.

### Template Assumptions

Template `.pptx` memiliki slide layouts bernama (bukan hanya index):

| Layout Name | Digunakan untuk |
|---|---|
| `Cover` | Slide 1 |
| `Section Header` | Slide pemisah antar section |
| `Content with Chart` | Slide dengan chart + teks |
| `Content Two Column` | Slide dengan dua kolom konten |
| `Findings List` | Slide daftar rekomendasi |
| `Closing` | Slide penutup |

Setiap layout memiliki placeholder dengan nama yang konsisten sehingga renderer bisa memanggil `slide.placeholders['title']` dst.

### Chart Types yang Digunakan

| Chart Type | python-pptx Constant | Digunakan di |
|---|---|---|
| Donut | `XL_CHART_TYPE.DOUGHNUT` | Resource distribution, VM status |
| Clustered Bar | `XL_CHART_TYPE.BAR_CLUSTERED` | VM per region, findings per severity |
| Clustered Column | `XL_CHART_TYPE.COLUMN_CLUSTERED` | Storage types, cost per subscription |
| Line | `XL_CHART_TYPE.LINE` | Cost trend |
| Pie | `XL_CHART_TYPE.PIE` | Resource type distribution per subscription |

---

## 12. Slide Structure & Template

### Proposed Slide Layout (9 Slides + Section Dividers)

---

#### Slide 1 — Cover

**Layout:** `Cover`

| Placeholder | Konten |
|---|---|
| Title | `Azure Cloud Usage Report` |
| Subtitle | Nama customer |
| Date | Tanggal generate |
| Footer | `Prepared by [Advisor Name]` |

**Visual:** Background biru Azure gradient dengan logo Azure (dari template).

---

#### Slide 2 — Executive Summary

**Layout:** `Content Two Column`

**Kolom Kiri — Key Metrics:**
- Total subscriptions
- Total resource groups
- Total resources
- Regions aktif

**Kolom Kanan — Chart:**
- **Donut Chart:** Resource distribution by type
  - VM, Storage, Database, Networking, Other
  - Label persentase di setiap segment

**Health Banner (di bawah):**
- Bar horizontal tiga bagian: `Critical (n)` | `Warning (n)` | `Info (n)`
- Warna: Merah / Kuning / Abu-abu
- Derived dari `findings.json` count per severity

---

#### Slide 3 — Subscription Overview

**Layout:** `Content with Chart`

**Chart:**
- **Clustered Column Chart:** Resource count per subscription
  - X-axis: nama subscription
  - Y-axis: jumlah resource
  - Setiap bar di-breakdown by resource type (stacked)

**Teks di bawah chart:**
- Tabel ringkas: Subscription Name | Resource Count | Region | Status

*Catatan: Slide ini muncul hanya jika ada lebih dari 1 subscription.*

---

#### Slide 4 — Compute Overview

**Layout:** `Content Two Column`

**Kolom Kiri:**
- **Donut Chart:** VM status distribution
  - Running / Deallocated / Stopped / Other
- Total VM count, total vCPU, total memory (GB) — sebagai callout numbers

**Kolom Kanan:**
- **Horizontal Bar Chart:** VM count per region (semua subscription combined)
- Top 5 VM SKU/family yang paling banyak digunakan

**Findings highlight:**
- Jumlah idle VM (VM-001)
- Jumlah right-size candidates (VM-002)

---

#### Slide 5 — Storage & Database

**Layout:** `Content Two Column`

**Kolom Kiri — Storage:**
- **Donut Chart:** Storage account by redundancy type (LRS / ZRS / GRS / RA-GRS)
- Total storage accounts
- Findings: public access enabled count, unencrypted count

**Kolom Kanan — Database:**
- **Clustered Bar Chart:** Database instance count by type (SQL / CosmosDB / PostgreSQL / MySQL)
- Total database instances

---

#### Slide 6 — Networking

**Layout:** `Content with Chart`

**Chart:**
- **Clustered Column Chart:** VNet and Subnet count per subscription
  - Dua bar per subscription: VNets (biru) dan Subnets (biru muda)

**Metrics:**
- Total VNets, total subnets, total NSGs
- NSG with open rules count (NET-001 findings)

**Findings highlight:**
- Jumlah subnet tanpa NSG (NET-003)
- Jumlah flat VNets (NET-002)

---

#### Slide 7 — Security & Compliance *(Conditional)*

**Layout:** `Content Two Column`

*Slide ini hanya dirender jika `--include-security` aktif.*

**Kolom Kiri:**
- **Score Gauge (Bar Chart sebagai proxy):**
  - Single horizontal bar menampilkan Secure Score %
  - Warna: Merah (<50%), Kuning (50-70%), Hijau (>70%)
- Secure Score value besar di atas chart

**Kolom Kanan:**
- Top unresolved findings dari Security Center
- Format: `[HIGH] Finding title — resource name`
- Maksimal 5 items, sisanya "and N more..."

---

#### Slide 8 — Cost Analysis *(Conditional)*

**Layout:** `Content Two Column`

*Slide ini hanya dirender jika `--include-costs` aktif.*

**Kolom Kiri:**
- **Horizontal Bar Chart:** Top 10 resources by cost
  - Sorted descending
  - Label: resource name + cost value

**Kolom Kanan:**
- **Line Chart:** Monthly cost trend per subscription (jika data historis tersedia)
- Total cost semua subscription (bulan berjalan)
- Budget alert status per subscription (ikon ✓/✗)

---

#### Slide 9 — Recommendations

**Layout:** `Content with Chart`

**Chart (atas):**
- **Clustered Bar Chart:** Findings count by category dan severity
  - X-axis: category (Compute, Storage, Networking, Security, Cost)
  - Bars: Critical (merah), Warning (kuning), Info (abu-abu)

**Daftar prioritas (bawah):**
- Sorted: Critical dulu → Warning → Info
- Format per item:
  ```
  🔴 [VM-001] Idle VM Detected — my-vm (Production)
     → Review if VM is still needed. Delete to avoid disk costs.
  ```
- Maksimal 8 items di slide; sisanya di appendix (slide tersembunyi)

---

#### Slide 10 — Next Steps & Closing

**Layout:** `Closing`

**Konten (semi-static, diisi manual oleh presenter):**
- Section "Agreed Actions" — placeholder tabel 3 kolom: Action | Owner | Target Date
- Section "Next Review" — placeholder teks tanggal
- Contact info advisor

**Visual:** Matching dengan cover slide.

---

#### Appendix Slides *(Hidden by default)*

- Full findings list (semua severity, semua subscription)
- Raw resource count table per subscription
- ARI run metadata (timestamp, subscriptions processed, version)

---

## 13. Project Structure

```
azure-report-kit/
├── .report/                        ← runtime directory (gitignored)
│   ├── config.json                 ← konfigurasi customer
│   ├── data/
│   │   ├── raw/                    ← ARI Excel output per subscription
│   │   │   ├── ari-<sub1>_<date>.xlsx
│   │   │   └── ari-<sub2>_<date>.xlsx
│   │   └── processed/              ← JSON per domain (merged semua sub)
│   │       ├── compute.json
│   │       ├── storage.json
│   │       ├── database.json
│   │       ├── networking.json
│   │       ├── advisor.json
│   │       ├── security.json
│   │       └── costs.json
│   └── findings.json               ← output rule engine
│
├── report/                         ← source code
│   ├── __init__.py
│   ├── cli.py                      ← Click CLI (init, run, check)
│   ├── collector.py                ← ARI subprocess wrapper
│   ├── parser.py                   ← Excel → structured JSON
│   ├── analyzer.py                 ← rule engine → findings
│   ├── renderer.py                 ← python-pptx slide builder
│   ├── checks.py                   ← prerequisite checker
│   └── utils/
│       ├── paths.py                ← cross-platform path handling (pathlib)
│       └── logger.py               ← structured CLI logging
│
├── templates/
│   └── azure-report.pptx           ← master PPT template
│
├── tests/
│   ├── test_parser.py
│   ├── test_analyzer.py
│   ├── test_renderer.py
│   └── fixtures/
│       ├── sample-ari-output.xlsx  ← sample ARI Excel untuk unit test
│       └── sample-findings.json
│
├── reports/                        ← output directory (gitignored)
│
├── pyproject.toml                  ← dependencies & build config
├── requirements.txt                ← pip installable deps
└── README.md
```

---

## 14. Cross-Platform Considerations

| Concern | Handling |
|---|---|
| PowerShell invocation | Gunakan `pwsh` (bukan `powershell`) — tersedia di Windows & macOS |
| Path separator | Semua file operations menggunakan `pathlib.Path` — tidak ada hardcoded `/` atau `\` |
| ARI default output path | Deteksi OS: Windows → `C:\AzureResourceInventory\`, macOS/Linux → `$HOME/AzureResourceInventory/` |
| PPT template path | Relative path dari project root via `pathlib` |
| Subprocess encoding | Eksplisit `encoding='utf-8'` di semua subprocess calls |
| File open setelah render | Windows: `os.startfile()`, macOS: `subprocess.run(['open', path])` |

---

## 15. Future Extension Points (Opsi C Readiness)

Arsitektur dirancang agar upgrade ke scheduled/automated execution tidak memerlukan rewrite:

- `collector.py`, `parser.py`, `analyzer.py`, `renderer.py` semuanya **stateless functions** — bisa dipanggil dari Azure Function atau Automation Account tanpa modifikasi
- `config.json` mendukung **environment variable override**:
  - `REPORT_TENANT_ID`
  - `REPORT_SUBSCRIPTION_IDS` (comma-separated)
  - `REPORT_CUSTOMER_NAME`
  - `REPORT_OUTPUT_DIR`
- Renderer mendukung output ke **path arbitrari** — tinggal arahkan ke Azure Blob Storage mount
- Flag `--upload-to-storage <container-url>` direncanakan untuk fase berikutnya
- Auth model Service Principal (`AppId` + `Secret` / `CertificatePath`) direncanakan untuk fase berikutnya

---

## 16. Open Items

| # | Item | Status | Impact |
|---|---|---|---|
| 1 | Template PPT asli dari customer/brand perlu di-inspect untuk mapping placeholder index | Pending | Renderer implementation |
| 2 | Konfirmasi apakah Appendix slides perlu auto-populated atau cukup placeholder kosong | Pending | Renderer scope |
| 3 | Konfirmasi timeout per subscription ARI run (default: 10 menit) | Pending | Collector config |
| 4 | Naming convention file report output — per customer, per date, atau keduanya | Pending | CLI UX |

---

## Dependencies

```toml
# pyproject.toml
[project]
name = "azure-report-kit"
version = "0.1.0"
requires-python = ">=3.11"

dependencies = [
    "click>=8.1",
    "python-pptx>=0.6.23",
    "pandas>=2.0",
    "openpyxl>=3.1",
    "rich>=13.0",          # terminal output formatting
]

[project.scripts]
report = "report.cli:main"
```

---

*Spec ini siap untuk masuk ke fase implementasi setelah Open Items #1 dan #2 dikonfirmasi.*
