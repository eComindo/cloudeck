# Cloudeck — Full Product Spec

> Azure Cloud Usage Report Generator  
> CLI tool yang menghasilkan laporan PowerPoint komprehensif dari Azure environment customer, menggunakan Az CLI dan Azure Resource Graph.

**Version:** 0.2  
**Status:** Draft  
**Last Updated:** 2026-03-16

---

## Table of Contents

1. [Project Overview](#1-project-overview)
2. [Goals & Non-Goals](#2-goals--non-goals)
3. [User Story & Acceptance Criteria](#3-user-story--acceptance-criteria)
4. [Architecture Overview](#4-architecture-overview)
5. [Workflow](#5-workflow)
6. [CLI Interface](#6-cli-interface)
7. [Prerequisites](#7-prerequisites)
8. [Phase: COLLECT](#8-phase-collect)
9. [Phase: PARSE](#9-phase-parse)
10. [Phase: ANALYZE](#10-phase-analyze)
11. [Phase: RENDER](#11-phase-render)
12. [Slide Structure](#12-slide-structure)
13. [PPT Template Spec](#13-ppt-template-spec)
14. [Project Structure](#14-project-structure)
15. [Cross-Platform Considerations](#15-cross-platform-considerations)
16. [Error Handling](#16-error-handling)
17. [Future Extension Points](#17-future-extension-points)
18. [Dependencies](#18-dependencies)
19. [Open Items](#19-open-items)

---

## 1. Project Overview

**Cloudeck** adalah CLI tool yang mengumpulkan data Azure dari satu atau beberapa subscription menggunakan **Az CLI** dan **Azure Resource Graph**, menganalisisnya dengan rule-based smart engine, dan merender laporan **PowerPoint** siap presentasi — lengkap dengan chart, insight per domain, dan prioritized recommendations.

Dirancang untuk cloud advisor yang perlu menyiapkan laporan customer sebelum meeting, tanpa bergantung pada tool berat seperti ARI yang membutuhkan memori besar dan waktu eksekusi panjang.

**Tagline:** *From `cloudeck run` to boardroom in minutes.*

---

## 2. Goals & Non-Goals

### Goals

- Generate laporan PPT deep-level dari Azure multi-subscription dalam waktu ~2-5 menit
- Cover semua domain: Compute, Storage, Database, Networking, Security, Cost, Advisor
- Chart native PowerPoint di setiap section — bukan plain text atau tabel saja
- Rule-based smart analysis dengan prioritized findings dan rekomendasi actionable
- Jalan di **Windows, macOS, dan Linux** tanpa dependensi selain Az CLI dan Python
- Arsitektur stateless yang tidak menghalangi upgrade ke scheduled/automated execution

### Non-Goals (untuk sekarang)

- LLM-generated narrative
- Web UI atau dashboard
- Real-time monitoring
- Self-service eksekusi oleh customer
- Service Principal / headless auth (fase berikutnya)
- Upload output ke Azure Blob Storage (fase berikutnya)

---

## 3. User Story & Acceptance Criteria

### Primary User Story

> Sebagai cloud advisor, saya ingin menjalankan satu CLI command yang terkoneksi ke environment Azure customer, mengumpulkan data resource secara komprehensif dari semua subscription, menganalisis usage, security, cost, dan rekomendasi, lalu menghasilkan PowerPoint report — sehingga saya bisa mempresentasikan kondisi cloud customer secara terstruktur dan akurat tanpa merakit data secara manual.

### Acceptance Criteria

- [ ] `cloudeck check` memverifikasi semua prerequisite dan memberikan instruksi install yang jelas jika ada yang missing
- [ ] `cloudeck init` menyimpan konfigurasi customer dan dapat dijalankan ulang untuk update config
- [ ] `cloudeck run` menyelesaikan full report untuk 1-3 subscription dalam waktu ≤ 10 menit
- [ ] Output `.pptx` bisa langsung dibuka di PowerPoint / Keynote tanpa error
- [ ] Setiap section slide mengandung minimal satu chart native PowerPoint
- [ ] Findings diprioritaskan: Critical → Warning → Info
- [ ] Jika satu subscription gagal diquery, proses tetap berjalan untuk subscription lain dengan error log yang jelas
- [ ] Tool berjalan identik di Windows, macOS, dan Linux
- [ ] Tidak ada dependensi selain Az CLI, Python 3.11+, dan pip packages

---

## 4. Architecture Overview

```
┌──────────────────────────────────────────────────────────────────┐
│                        CLI (Click)                               │
│            cloudeck init / run / check / version                 │
└─────────────────────────────┬────────────────────────────────────┘
                              │
            ┌─────────────────▼─────────────────┐
            │           collector.py             │
            │                                    │
            │  Parallel async workers:           │
            │  ├── ResourceGraphWorker           │
            │  │   (az graph query — KQL)        │
            │  ├── SecurityWorker                │
            │  │   (az security *)               │
            │  ├── AdvisorWorker                 │
            │  │   (az advisor *)                │
            │  └── CostWorker                    │
            │      (az consumption / costmgmt)   │
            └─────────────────┬─────────────────┘
                              │ raw JSON per domain
            ┌─────────────────▼─────────────────┐
            │            parser.py               │
            │  Normalize + merge per subscription│
            │  → structured domain models        │
            └─────────────────┬─────────────────┘
                              │ normalized domain data
            ┌─────────────────▼─────────────────┐
            │           analyzer.py              │
            │  Rule engine per domain            │
            │  → findings[] + summary metrics    │
            └─────────────────┬─────────────────┘
                              │ findings + metrics
            ┌─────────────────▼─────────────────┐
            │           renderer.py              │
            │  python-pptx                       │
            │  Template population + chart gen   │
            │  → <customer>_<date>.pptx          │
            └────────────────────────────────────┘
```

---

## 5. Workflow

```
cloudeck run
    │
    ├── 0. PRE-FLIGHT
    │       Verifikasi az login status
    │       Verifikasi resource-graph extension
    │       Load config dari .cloudeck/config.json
    │
    ├── 1. COLLECT  (parallel async, per subscription)
    │       ├── Resource Graph query  → semua resource types
    │       ├── Security queries      → assessments, alerts, secure score
    │       ├── Advisor queries       → recommendations semua kategori
    │       └── Cost queries          → consumption bulan ini + bulan lalu
    │       Output: .cloudeck/data/raw/*.json
    │
    ├── 2. PARSE
    │       Normalize raw JSON per domain
    │       Merge semua subscription → satu dataset per domain
    │       Output: .cloudeck/data/processed/*.json
    │
    ├── 3. ANALYZE
    │       Jalankan rule engine per domain
    │       Hitung summary metrics dan health score
    │       Output: .cloudeck/findings.json + .cloudeck/metrics.json
    │
    ├── 4. RENDER
    │       Load template PPT
    │       Generate slides dengan data + findings + charts
    │       Output: ./reports/<customer>_<YYYY-MM-DD>.pptx
    │
    └── 5. DONE
            Print path output file
            Buka file jika --open flag aktif
```

---

## 6. CLI Interface

### Commands

```bash
# Cek semua prerequisite
cloudeck check

# Initialize konfigurasi customer baru
cloudeck init \
  --tenant <TENANT_ID> \
  --subscription <SUB_ID_1> \
  --subscription <SUB_ID_2> \
  --customer "Bank XYZ"

# Jalankan full report
cloudeck run

# Dengan opsi
cloudeck run \
  --output ./reports/bank-xyz-march-2026.pptx \
  --open                    # buka PPT setelah selesai
  --skip-cost               # skip cost queries
  --skip-security           # skip security queries
  --no-cache                # paksa re-query semua data (ignore cache)

# Lihat versi
cloudeck version
```

### Config File (`.cloudeck/config.json`)

Dibuat oleh `cloudeck init`, bisa diedit manual.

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
    "skip_cost": false,
    "skip_security": false
  },
  "report_dir": "./reports",
  "template_path": "./templates/cloudeck-template.pptx",
  "advisor_name": "Dodi Priambodo",
  "advisor_company": "Microsoft"
}
```

### Environment Variable Override

Untuk keperluan future automation (Opsi C), semua config bisa di-override via environment variable:

| Env Var | Override |
|---|---|
| `CLOUDECK_TENANT_ID` | `tenant_id` |
| `CLOUDECK_SUBSCRIPTION_IDS` | `subscriptions[].id` (comma-separated) |
| `CLOUDECK_CUSTOMER_NAME` | `customer_name` |
| `CLOUDECK_OUTPUT_DIR` | `report_dir` |
| `CLOUDECK_SKIP_COST` | `options.skip_cost` |
| `CLOUDECK_SKIP_SECURITY` | `options.skip_security` |

---

## 7. Prerequisites

### `cloudeck check` Verification Matrix

| Prerequisite | Check Command | Instruksi jika Missing |
|---|---|---|
| Az CLI | `az version` | https://aka.ms/installazurecli |
| Az CLI login | `az account show` | Jalankan `az login` |
| resource-graph extension | `az extension show --name resource-graph` | `az extension add --name resource-graph` |
| Python 3.11+ | `python --version` | https://python.org/downloads |
| python-pptx | `pip show python-pptx` | `pip install -r requirements.txt` |
| pandas | `pip show pandas` | `pip install -r requirements.txt` |
| Subscription access | `az account list --query "[].id"` | Pastikan account memiliki Reader role |

Jika ada yang missing, `cloudeck check` menampilkan ringkasan dengan status ✓/✗ per item dan berhenti — tidak auto-install tanpa konfirmasi user.

### Auth Model

**Interactive login only (fase ini).** User harus sudah login via `az login` sebelum menjalankan `cloudeck run`. Tool memverifikasi login status di pre-flight check dan exit dengan pesan jelas jika belum login atau token expired.

---

## 8. Phase: COLLECT

### Strategy: Parallel Async Workers

Keempat worker berjalan secara parallel menggunakan `asyncio` + `asyncio.subprocess` untuk memaksimalkan throughput. Total wall-clock time ~60-120 detik untuk 3 subscription.

```python
async def collect_all(config: Config) -> RawData:
    tasks = [
        ResourceGraphWorker(config).run(),
        SecurityWorker(config).run(),
        AdvisorWorker(config).run(),
        CostWorker(config).run(),
    ]
    results = await asyncio.gather(*tasks, return_exceptions=True)
    return merge_results(results)
```

---

### Worker 1: ResourceGraphWorker

Menggunakan `az graph query` dengan KQL untuk mengambil semua resource dalam satu query batch per domain. Jauh lebih efisien dari per-resource-type API calls.

**Compute Query:**
```kql
Resources
| where type in (
    'microsoft.compute/virtualmachines',
    'microsoft.compute/disks',
    'microsoft.compute/availabilitysets',
    'microsoft.compute/virtualmachinescalesets'
  )
| project id, name, type, location, subscriptionId, resourceGroup,
          properties, tags, sku
```

**Storage Query:**
```kql
Resources
| where type == 'microsoft.storage/storageaccounts'
| project id, name, location, subscriptionId, resourceGroup,
          kind, sku, properties, tags
```

**Database Query:**
```kql
Resources
| where type in (
    'microsoft.sql/servers/databases',
    'microsoft.dbforpostgresql/flexibleservers',
    'microsoft.dbforpostgresql/servers',
    'microsoft.documentdb/databaseaccounts',
    'microsoft.dbformysql/flexibleservers',
    'microsoft.dbformysql/servers'
  )
| project id, name, type, location, subscriptionId, resourceGroup,
          properties, tags, sku
```

**Networking Query:**
```kql
Resources
| where type in (
    'microsoft.network/virtualnetworks',
    'microsoft.network/networksecuritygroups',
    'microsoft.network/publicipaddresses',
    'microsoft.network/networkinterfaces',
    'microsoft.network/loadbalancers',
    'microsoft.network/applicationgateways'
  )
| project id, name, type, location, subscriptionId, resourceGroup,
          properties, tags
```

**Summary Query (untuk Executive Summary):**
```kql
Resources
| summarize count() by type, subscriptionId
| order by count_ desc
```

Az CLI invocation:
```bash
az graph query \
  --subscriptions <sub1> <sub2> <sub3> \
  --graph-query "<KQL>" \
  --first 1000 \
  --output json
```

*Pagination: gunakan `--skip-token` untuk dataset > 1000 resources.*

---

### Worker 2: SecurityWorker

```bash
# Secure Score per subscription
az security secure-score list \
  --subscription <sub_id> \
  --output json

# Unhealthy assessments
az security assessment list \
  --subscription <sub_id> \
  --query "[?properties.status.code=='Unhealthy']" \
  --output json

# Active alerts
az security alert list \
  --subscription <sub_id> \
  --output json
```

---

### Worker 3: AdvisorWorker

```bash
# Semua rekomendasi, semua kategori
az advisor recommendation list \
  --subscription <sub_id> \
  --output json

# Estimasi savings dari cost recommendations
az advisor recommendation list \
  --subscription <sub_id> \
  --category Cost \
  --output json
```

---

### Worker 4: CostWorker

```bash
# Cost bulan berjalan
az consumption usage list \
  --subscription <sub_id> \
  --start-date <first-day-of-month> \
  --end-date <today> \
  --output json

# Cost bulan lalu (untuk MoM comparison)
az consumption usage list \
  --subscription <sub_id> \
  --start-date <first-day-last-month> \
  --end-date <last-day-last-month> \
  --output json
```

*Fallback: jika `az consumption` tidak available (permission/plan issue), skip cost section dan catat sebagai warning.*

---

### Raw Output

```
.cloudeck/data/raw/
├── resources_compute.json
├── resources_storage.json
├── resources_database.json
├── resources_networking.json
├── resources_summary.json
├── security_score.json
├── security_assessments.json
├── security_alerts.json
├── advisor_recommendations.json
└── cost_current.json
    cost_previous.json
```

### Caching

Raw data di-cache dengan timestamp. `cloudeck run` akan reuse cache jika data < 24 jam, kecuali `--no-cache` flag aktif. Ini memungkinkan re-run render tanpa re-query Azure (berguna saat iterasi PPT template).

---

## 9. Phase: PARSE

### Responsibilities

- Normalize field names yang inconsistent antar resource types
- Flatten nested `properties` JSON ke flat fields yang relevan
- Enrich dengan `subscription_name` dari config (Az CLI hanya return `subscriptionId`)
- Merge data dari semua subscriptions dengan kolom `subscription_id` + `subscription_name`
- Handle missing fields gracefully (tidak semua resource types memiliki semua properties)

### Domain Models (output ke processed JSON)

**compute.json**
```json
[
  {
    "id": "/subscriptions/.../virtualMachines/my-vm",
    "name": "my-vm",
    "resource_type": "virtualMachine",
    "subscription_id": "xxxx",
    "subscription_name": "Production",
    "resource_group": "rg-prod",
    "location": "southeastasia",
    "status": "running",
    "vm_size": "Standard_D4s_v3",
    "os_type": "Linux",
    "os_disk_type": "Premium_LRS",
    "has_managed_disk": true,
    "tags": {"environment": "prod", "owner": "teamA"}
  }
]
```

**storage.json**
```json
[
  {
    "id": "...",
    "name": "storageaccountname",
    "subscription_id": "xxxx",
    "subscription_name": "Production",
    "resource_group": "rg-prod",
    "location": "southeastasia",
    "kind": "StorageV2",
    "sku_name": "Standard_LRS",
    "sku_tier": "Standard",
    "allow_blob_public_access": false,
    "encryption_enabled": true,
    "https_only": true,
    "has_lifecycle_policy": false,
    "tags": {}
  }
]
```

Format serupa untuk `database.json`, `networking.json`, `security.json`, `advisor.json`, `cost.json`.

---

## 10. Phase: ANALYZE

### Rule Engine Structure

```python
@dataclass
class Finding:
    id: str                    # e.g. "VM-001"
    severity: str              # "critical" | "warning" | "info"
    category: str              # "compute" | "storage" | "networking" | "security" | "cost"
    subscription_id: str
    subscription_name: str
    resource_id: str
    resource_name: str
    resource_type: str
    title: str
    message: str
    recommendation: str
    effort: str                # "low" | "medium" | "high"
    estimated_savings: float   # annual USD, 0 jika tidak applicable
```

### Health Score

Dihitung dari findings count dengan bobot per severity:

```
health_score = 100
  - (critical_count × 10)
  - (warning_count × 3)
  - (info_count × 0.5)

clamped ke range [0, 100]
label:
  ≥ 80 → "Good"    (hijau)
  60-79 → "Fair"   (kuning)
  < 60 → "At Risk" (merah)
```

---

### Rules: Compute

| Rule ID | Kondisi | Severity | Effort | Est. Savings |
|---|---|---|---|---|
| VM-001 | VM status `Deallocated` atau `Stopped` | `warning` | Low | Disk cost ongoing |
| VM-002 | VM di-flag underutilized oleh Azure Advisor | `warning` | Medium | Dari Advisor data |
| VM-003 | VM tanpa tag `owner` | `info` | Low | - |
| VM-004 | VM tanpa tag `environment` | `info` | Low | - |
| VM-005 | VM menggunakan unmanaged disk | `warning` | Medium | - |
| VM-006 | VM menggunakan Basic/A-series SKU di production subscription | `warning` | Medium | - |
| DISK-001 | Disk status `Unattached` | `warning` | Low | Disk cost ongoing |

### Rules: Storage

| Rule ID | Kondisi | Severity | Effort | Est. Savings |
|---|---|---|---|---|
| ST-001 | `allowBlobPublicAccess: true` | `critical` | Low | - |
| ST-002 | `httpsOnly: false` | `critical` | Low | - |
| ST-003 | Encryption tidak enabled | `critical` | Low | - |
| ST-004 | Tidak ada lifecycle management policy | `info` | Low | Potential storage cost |
| ST-005 | SKU `LRS` di production subscription | `warning` | Medium | - |
| ST-006 | Tidak ada private endpoint, public network access enabled | `warning` | Medium | - |

### Rules: Database

| Rule ID | Kondisi | Severity | Effort | Est. Savings |
|---|---|---|---|---|
| DB-001 | SQL Database menggunakan DTU-based pricing (bukan vCore) | `warning` | Medium | Potential |
| DB-002 | PostgreSQL/MySQL versi lama (< supported version) | `warning` | High | - |
| DB-003 | Database dengan public endpoint enabled | `warning` | Medium | - |
| DB-004 | CosmosDB tanpa backup policy configured | `warning` | Low | - |
| DB-005 | Database tanpa tag `owner` | `info` | Low | - |

### Rules: Networking

| Rule ID | Kondisi | Severity | Effort | Est. Savings |
|---|---|---|---|---|
| NET-001 | NSG rule: inbound allow `*` dari `0.0.0.0/0`, port 22 atau 3389 | `critical` | Low | - |
| NET-002 | NSG rule: inbound allow `*` dari `0.0.0.0/0`, port 1433/5432 | `critical` | Low | - |
| NET-003 | NSG rule: inbound allow `*` dari `0.0.0.0/0`, any port | `warning` | Low | - |
| NET-004 | Subnet tanpa NSG attached | `warning` | Low | - |
| NET-005 | Public IP address unattached (orphaned) | `warning` | Low | Public IP cost ongoing |
| NET-006 | VNet tanpa subnet segmentation (hanya 1 subnet) | `warning` | Medium | - |

### Rules: Security

| Rule ID | Kondisi | Severity | Effort | Est. Savings |
|---|---|---|---|---|
| SEC-001 | Secure Score < 50% | `critical` | High | - |
| SEC-002 | Secure Score 50-70% | `warning` | Medium | - |
| SEC-003 | Active security alerts dengan severity `High` | `critical` | Medium | - |
| SEC-004 | Active security alerts dengan severity `Medium` | `warning` | Medium | - |
| SEC-005 | Unhealthy assessments kategori Identity > 5 | `critical` | Medium | - |

### Rules: Cost

| Rule ID | Kondisi | Severity | Effort | Est. Savings |
|---|---|---|---|---|
| COST-001 | Subscription tanpa budget alert | `warning` | Low | - |
| COST-002 | MoM cost increase > 20% | `warning` | Medium | - |
| COST-003 | Orphaned public IPs | `warning` | Low | Public IP monthly cost |
| COST-004 | Unattached disks | `warning` | Low | Disk monthly cost |
| COST-005 | Azure Advisor cost recommendation dengan impact High | `warning` | Varies | Dari Advisor data |

---

## 11. Phase: RENDER

### Library

`python-pptx` untuk semua operasi PPT. Chart dirender sebagai **native PowerPoint chart** (bukan gambar) — masih bisa diedit presenter.

### Renderer Architecture

```python
class ReportRenderer:
    def __init__(self, template_path: Path, data: ProcessedData, findings: list[Finding]):
        self.prs = Presentation(template_path)
        self.data = data
        self.findings = findings

    def render(self, output_path: Path):
        self._render_cover()
        self._render_executive_summary()
        self._render_subscription_overview()
        self._render_compute()
        self._render_storage()
        self._render_database()
        self._render_networking()
        self._render_security()          # conditional
        self._render_cost()              # conditional
        self._render_advisor()
        self._render_recommendations()
        self._render_next_steps()
        self._render_appendix()          # hidden slides
        self.prs.save(output_path)
```

### Chart Types

| Chart Type | python-pptx Constant | Digunakan di |
|---|---|---|
| Donut | `XL_CHART_TYPE.DOUGHNUT` | Resource distribution, VM status, Storage redundancy |
| Clustered Bar (Horizontal) | `XL_CHART_TYPE.BAR_CLUSTERED` | VM per region, Findings per severity, Top costs |
| Clustered Column | `XL_CHART_TYPE.COLUMN_CLUSTERED` | Resource per subscription, DB by type |
| Stacked Column | `XL_CHART_TYPE.COLUMN_STACKED` | Resource type breakdown per subscription |
| Line | `XL_CHART_TYPE.LINE` | Cost MoM trend |
| Pie | `XL_CHART_TYPE.PIE` | Advisor recommendations by category |

---

## 12. Slide Structure

### Overview

| # | Slide | Conditional | Chart |
|---|---|---|---|
| 1 | Cover | - | - |
| 2 | Executive Summary | - | Donut + Health bar |
| 3 | Subscription Overview | Multi-sub only | Stacked Column |
| 4 | Compute Overview | - | Donut + Bar |
| 5 | Storage | - | Donut + Bar |
| 6 | Database | - | Clustered Column |
| 7 | Networking | - | Clustered Column |
| 8 | Security & Compliance | `--skip-security` skip | Bar + Score bar |
| 9 | Cost Analysis | `--skip-cost` skip | Bar + Line |
| 10 | Azure Advisor | - | Pie + Bar |
| 11 | Recommendations Summary | - | Bar |
| 12 | Next Steps | - | - |
| A1-A3 | Appendix | Hidden | - |

---

### Slide 1 — Cover

**Layout:** `Cover`

| Placeholder | Konten |
|---|---|
| Title | `Azure Cloud Usage Report` |
| Subtitle | `{customer_name}` |
| Date | `{report_date}` format: `March 2026` |
| Prepared by | `{advisor_name} · {advisor_company}` |
| Confidentiality | `Confidential — For {customer_name} Internal Use` |

---

### Slide 2 — Executive Summary

**Layout:** `Content Two Column`

**Kolom Kiri — Metrics:**

```
Total Subscriptions    {n}
Total Resources        {n}
Resource Groups        {n}
Active Regions         {n}
```

Health Banner (full-width di bawah metrics):

```
[ 🔴 Critical: {n} ]  [ 🟡 Warning: {n} ]  [ ⚪ Info: {n} ]
```

Health Score badge: `{score}/100 — {label}`

**Kolom Kanan — Chart:**

- **Donut Chart:** Resource distribution by top-level type
  - Virtual Machines, Storage Accounts, Databases, Networking, Other
  - Label: nama + count

**Top 3 Immediate Actions** (di bawah chart):
- Derived dari Critical findings, sorted by resource count impacted

---

### Slide 3 — Subscription Overview

*Hanya dirender jika subscription > 1*

**Layout:** `Content with Chart`

**Chart:**
- **Stacked Column Chart:** Resource count per subscription, breakdown by type
  - X-axis: subscription name
  - Y-axis: resource count
  - Stack: VM, Storage, DB, Network, Other (warna berbeda)

**Tabel ringkas (di bawah chart):**

| Subscription | Resources | RGs | Regions | Health |
|---|---|---|---|---|
| Production | 245 | 12 | 3 | 🟡 Fair |
| Non-Production | 88 | 6 | 2 | 🟢 Good |

---

### Slide 4 — Compute Overview

**Layout:** `Content Two Column`

**Kolom Kiri:**

Callout numbers:
```
Total VMs     {n}
Running       {n}
Deallocated   {n}
Total vCPUs   {n}
Total RAM     {n} GB
```

**Donut Chart:** VM status distribution
- Running / Deallocated / Stopped / Other

**Kolom Kanan:**

**Horizontal Bar Chart:** VM count per region (all subscriptions combined)

**Findings highlight box:**
```
⚠️  {n} idle VMs detected         (VM-001)
⚠️  {n} right-size candidates     (VM-002)
⚠️  {n} unattached disks          (DISK-001)
ℹ️  {n} VMs missing owner tag     (VM-003)
```

---

### Slide 5 — Storage

**Layout:** `Content Two Column`

**Kolom Kiri:**

Callout numbers:
```
Storage Accounts    {n}
Total Capacity      {n} TB (estimated)
```

**Donut Chart:** Storage by redundancy type
- LRS / ZRS / GRS / RA-GRS

**Kolom Kanan:**

**Clustered Bar Chart:** Storage account count by kind
- StorageV2, BlobStorage, FileStorage, BlockBlobStorage
- Grouped by subscription

**Findings highlight box:**
```
🔴 {n} accounts with public blob access  (ST-001)
🔴 {n} accounts without HTTPS only       (ST-002)
⚠️  {n} accounts without lifecycle policy (ST-004)
⚠️  {n} accounts using LRS in prod       (ST-005)
```

---

### Slide 6 — Database

**Layout:** `Content with Chart`

**Chart:**
- **Clustered Column Chart:** Database instance count by type per subscription
  - X-axis: subscription name
  - Clusters: SQL Database, PostgreSQL, CosmosDB, MySQL

**Metrics (di samping chart):**
```
Total DB Instances    {n}
SQL Databases         {n}
PostgreSQL            {n}
CosmosDB              {n}
MySQL                 {n}
```

**Findings highlight box:**
```
⚠️  {n} databases with public endpoint  (DB-003)
⚠️  {n} DTU-based SQL databases         (DB-001)
⚠️  {n} databases without backup policy (DB-004)
```

---

### Slide 7 — Networking

**Layout:** `Content Two Column`

**Kolom Kiri:**

Callout numbers:
```
Virtual Networks    {n}
Subnets             {n}
NSGs                {n}
Public IPs          {n}
  └ Unattached      {n}
```

**Clustered Column Chart:** VNet, Subnet, NSG count per subscription

**Kolom Kanan:**

**Critical NSG Rules table:**

| NSG Name | Rule | Port | Source | Subscription |
|---|---|---|---|---|
| nsg-prod | Allow | 22 | 0.0.0.0/0 | Production |
| nsg-dev | Allow | 3389 | 0.0.0.0/0 | Non-Prod |

(Maksimal 5 rows. Sisanya di Appendix.)

**Findings highlight box:**
```
🔴 {n} NSGs with open SSH/RDP to internet    (NET-001)
🔴 {n} NSGs with open DB ports to internet   (NET-002)
⚠️  {n} subnets without NSG                  (NET-004)
⚠️  {n} orphaned public IPs                  (NET-005)
```

---

### Slide 8 — Security & Compliance *(Conditional)*

*Skip jika `--skip-security` aktif*

**Layout:** `Content Two Column`

**Kolom Kiri:**

**Secure Score per Subscription:**

Untuk setiap subscription, tampilkan:
- Score value besar (e.g., `72%`)
- **Score bar (Horizontal Bar Chart proxy):**
  - Single bar, warna: merah (<50%), kuning (50-70%), hijau (>70%)
  - Label: subscription name

**Kolom Kanan:**

**Clustered Bar Chart:** Unhealthy assessments by category
- Identity, Compute, Data, Network, AppServices, Other

**Active Alerts table (di bawah):**

| Alert | Severity | Resource | Subscription |
|---|---|---|---|
| Suspicious login | High | - | Production |

(Maksimal 5 rows.)

---

### Slide 9 — Cost Analysis *(Conditional)*

*Skip jika `--skip-cost` aktif*

**Layout:** `Content Two Column`

**Kolom Kiri:**

Callout numbers:
```
Current Month Cost     $ {amount}
Previous Month Cost    $ {amount}
MoM Change             {+/-}% {▲/▼}
```

**Horizontal Bar Chart:** Top 10 resources by cost (current month)
- Sorted descending
- Label: resource name + `$ amount`

**Kolom Kanan:**

**Line Chart:** Monthly cost trend per subscription (last 3 months)
- Line per subscription (warna berbeda)
- X-axis: bulan
- Y-axis: USD

**Budget Alert Status:**
```
Production      ✓ Budget alert set ($5,000/mo)
Non-Production  ✗ No budget alert configured
```

**Findings highlight:**
```
⚠️  {n} subscriptions without budget alert  (COST-001)
⚠️  MoM cost increase {n}% detected         (COST-002)
⚠️  {n} unattached disks wasting cost       (COST-004)
```

---

### Slide 10 — Azure Advisor Recommendations

**Layout:** `Content Two Column`

**Kolom Kiri:**

**Pie Chart:** Advisor recommendation count by category
- Cost, Security, Reliability, Performance, Operational Excellence

**Callout:**
```
Total Recommendations    {n}
High Impact              {n}
Estimated Annual Savings $ {amount}
```

**Kolom Kanan:**

**Horizontal Bar Chart:** Recommendation count by impact per category
- X-axis: count
- Y-axis: category
- Bars: High (merah), Medium (kuning), Low (abu-abu)

**Top 5 High-Impact Recommendations table:**

| Category | Impact | Title | Subscription |
|---|---|---|---|
| Cost | High | Right-size VM my-vm | Production |
| Security | High | Enable MFA for admins | Production |

---

### Slide 11 — Recommendations Summary

**Layout:** `Findings List`

**Chart (atas — 40% slide height):**

**Clustered Bar Chart:** Findings count by category and severity
- X-axis: category (Compute, Storage, Network, Security, Cost)
- Bars: Critical (merah), Warning (kuning), Info (abu-abu)

**Prioritized Action List (bawah — 60% slide height):**

Sorted: Critical → Warning → Info. Format per item:

```
🔴 [NET-001] Open SSH Port to Internet — nsg-prod (Production)
    → Restrict inbound rule to specific IP range or use Azure Bastion.
    Effort: Low

🔴 [ST-001] Public Blob Access Enabled — storageaccount01 (Production)
    → Disable Allow Blob Public Access at storage account level.
    Effort: Low

🟡 [VM-001] Idle VM Detected — vm-staging-01 (Non-Production)
    → Verify if VM is still needed. Delete or deallocate to reduce disk costs.
    Effort: Low | Est. Savings: $45/month
```

Maksimal 6 items di slide. Sisanya di Appendix A1.

---

### Slide 12 — Next Steps & Closing

**Layout:** `Closing`

**Konten (semi-static, diisi manual oleh presenter):**

Agreed Actions table (3 kolom):
```
| Action | Owner | Target Date |
|--------|-------|-------------|
|        |       |             |
|        |       |             |
```

Next Review:
```
Proposed: _______________
```

Contact:
```
{advisor_name}
{advisor_company}
{advisor_email — dari config jika tersedia}
```

---

### Appendix Slides *(Hidden by default)*

**A1 — Full Findings List**
- Semua findings, semua severity, semua subscription
- Format tabel: ID | Severity | Category | Resource | Subscription | Issue | Recommendation

**A2 — Full Resource Count Table**
- Raw resource count per type per subscription

**A3 — Report Metadata**
- Timestamp generate
- Subscriptions processed
- Cloudeck version
- Az CLI version
- Data collection duration per worker

---

## 13. PPT Template Spec

### Proposed Color Palette

Mengikuti Azure brand guidelines dengan adaptasi untuk laporan profesional:

| Role | Color | Hex |
|---|---|---|
| Primary (Azure Blue) | Header, accents | `#0078D4` |
| Secondary | Subheadings, borders | `#50E6FF` |
| Critical | Findings, alerts | `#D13438` |
| Warning | Caution items | `#FFB900` |
| Good / Success | Positive indicators | `#107C10` |
| Neutral | Info findings | `#8A8886` |
| Background | Slide background | `#FFFFFF` |
| Dark Background | Cover, section dividers | `#0F1E36` |

### Slide Layouts yang Diperlukan dalam Template

| Layout Name | Deskripsi | Placeholders |
|---|---|---|
| `Cover` | Slide pertama, dark background | `title`, `subtitle`, `date`, `prepared_by`, `confidentiality` |
| `Section Header` | Divider antar section (opsional) | `section_title`, `section_subtitle` |
| `Content Two Column` | Dua kolom konten + chart | `title`, `col_left`, `col_right` |
| `Content with Chart` | Chart besar + teks pendukung | `title`, `chart_area`, `content_below` |
| `Findings List` | Chart kecil + daftar teks | `title`, `chart_area`, `findings_list` |
| `Closing` | Penutup, matching cover | `title`, `action_table`, `contact` |
| `Appendix` | Tabel data dense | `title`, `content` |

### Font

| Element | Font | Size | Weight |
|---|---|---|---|
| Slide Title | Segoe UI | 28pt | SemiBold |
| Section Header | Segoe UI | 36pt | Bold |
| Body Text | Segoe UI | 11pt | Regular |
| Callout Number | Segoe UI | 32pt | Bold |
| Callout Label | Segoe UI | 10pt | Regular |
| Table Header | Segoe UI | 10pt | SemiBold |
| Table Body | Segoe UI | 9pt | Regular |
| Chart Label | Segoe UI | 9pt | Regular |
| Finding Item | Segoe UI | 10pt | Regular (title SemiBold) |

---

## 14. Project Structure

```
cloudeck/
├── .cloudeck/                          ← runtime directory (gitignored)
│   ├── config.json
│   ├── data/
│   │   ├── raw/                        ← Az CLI raw JSON output
│   │   │   ├── resources_compute.json
│   │   │   ├── resources_storage.json
│   │   │   ├── resources_database.json
│   │   │   ├── resources_networking.json
│   │   │   ├── resources_summary.json
│   │   │   ├── security_score.json
│   │   │   ├── security_assessments.json
│   │   │   ├── security_alerts.json
│   │   │   ├── advisor_recommendations.json
│   │   │   ├── cost_current.json
│   │   │   └── cost_previous.json
│   │   └── processed/                  ← normalized domain JSON
│   │       ├── compute.json
│   │       ├── storage.json
│   │       ├── database.json
│   │       ├── networking.json
│   │       ├── security.json
│   │       ├── advisor.json
│   │       └── cost.json
│   ├── findings.json
│   └── metrics.json
│
├── cloudeck/                           ← source code (Python package)
│   ├── __init__.py
│   ├── cli.py                          ← Click entry point
│   ├── config.py                       ← Config model + loader
│   ├── collector/
│   │   ├── __init__.py
│   │   ├── base.py                     ← BaseWorker abstract class
│   │   ├── resource_graph.py           ← ResourceGraphWorker
│   │   ├── security.py                 ← SecurityWorker
│   │   ├── advisor.py                  ← AdvisorWorker
│   │   └── cost.py                     ← CostWorker
│   ├── parser/
│   │   ├── __init__.py
│   │   ├── compute.py
│   │   ├── storage.py
│   │   ├── database.py
│   │   ├── networking.py
│   │   ├── security.py
│   │   ├── advisor.py
│   │   └── cost.py
│   ├── analyzer/
│   │   ├── __init__.py
│   │   ├── engine.py                   ← Rule runner
│   │   ├── models.py                   ← Finding dataclass
│   │   ├── rules_compute.py
│   │   ├── rules_storage.py
│   │   ├── rules_database.py
│   │   ├── rules_networking.py
│   │   ├── rules_security.py
│   │   └── rules_cost.py
│   ├── renderer/
│   │   ├── __init__.py
│   │   ├── base.py                     ← ReportRenderer class
│   │   ├── charts.py                   ← Chart factory functions
│   │   ├── slides/
│   │   │   ├── cover.py
│   │   │   ├── executive_summary.py
│   │   │   ├── subscription_overview.py
│   │   │   ├── compute.py
│   │   │   ├── storage.py
│   │   │   ├── database.py
│   │   │   ├── networking.py
│   │   │   ├── security.py
│   │   │   ├── cost.py
│   │   │   ├── advisor.py
│   │   │   ├── recommendations.py
│   │   │   ├── next_steps.py
│   │   │   └── appendix.py
│   │   └── theme.py                    ← Color constants + font helpers
│   ├── checks.py                       ← Prerequisite checker
│   └── utils/
│       ├── paths.py                    ← Cross-platform pathlib helpers
│       ├── logger.py                   ← Rich-based CLI logging
│       └── az.py                       ← Az CLI subprocess wrapper
│
├── templates/
│   └── cloudeck-template.pptx          ← Master PPT template
│
├── tests/
│   ├── test_parser/
│   ├── test_analyzer/
│   ├── test_renderer/
│   └── fixtures/
│       ├── sample_compute.json
│       ├── sample_storage.json
│       ├── sample_networking.json
│       ├── sample_security.json
│       ├── sample_advisor.json
│       └── sample_cost.json
│
├── reports/                            ← Output directory (gitignored)
├── pyproject.toml
├── requirements.txt
└── README.md
```

---

## 15. Cross-Platform Considerations

| Concern | Handling |
|---|---|
| Az CLI invocation | `az` tersedia di PATH di Windows, macOS, Linux setelah install standard |
| Path separator | Semua file operations menggunakan `pathlib.Path` — tidak ada hardcoded `/` atau `\` |
| Home directory | `Path.home()` untuk resolve default output directory |
| Subprocess encoding | Eksplisit `encoding='utf-8'` + `errors='replace'` di semua subprocess calls |
| File open setelah render | Windows: `os.startfile(path)`, macOS: `subprocess.run(['open', path])`, Linux: `subprocess.run(['xdg-open', path])` |
| Date formatting | Gunakan `locale`-agnostic format (`strftime('%B %Y')` dengan explicit locale en-US) |
| Az CLI output | Selalu gunakan `--output json` — tidak bergantung pada default output format user |

---

## 16. Error Handling

| Scenario | Behavior |
|---|---|
| Az CLI tidak ditemukan | Exit dengan pesan + instruksi install |
| User belum `az login` | Exit dengan pesan + instruksi login |
| Satu subscription gagal diquery | Log error, lanjut subscription lain, catat di Appendix A3 |
| Semua subscription gagal | Exit dengan error summary |
| Resource Graph query > 1000 results | Auto-paginate dengan `--skip-token` |
| Cost data tidak tersedia (plan/permission) | Skip cost section, tampilkan notice di slide |
| Security data tidak tersedia | Skip security section, tampilkan notice di slide |
| Template PPT tidak ditemukan | Exit dengan pesan + instruksi copy template |
| Output directory tidak ada | Auto-create directory |

---

## 17. Future Extension Points (Opsi C Readiness)

- Semua workers dan renderer adalah **stateless functions** — bisa dipanggil dari Azure Function atau Automation Account tanpa modifikasi
- Config mendukung **environment variable override** penuh (lihat Section 6)
- Flag `--upload-to-storage <container-url>` direncanakan untuk fase berikutnya — tinggal tambah upload step setelah `prs.save()`
- **Service Principal auth** via `az login --service-principal` direncanakan untuk fase berikutnya — Az CLI mendukung ini natively, tidak ada perubahan collector code
- **LLM narrative layer** bisa ditambahkan sebagai optional post-processor antara phase ANALYZE dan RENDER — findings JSON sudah terstruktur untuk di-prompt ke LLM

---

## 18. Dependencies

```toml
# pyproject.toml
[project]
name = "cloudeck"
version = "0.1.0"
requires-python = ">=3.11"

dependencies = [
    "click>=8.1",           # CLI framework
    "python-pptx>=0.6.23",  # PPT generation
    "pandas>=2.0",          # Data processing
    "rich>=13.0",           # Terminal output formatting
]

[project.scripts]
cloudeck = "cloudeck.cli:main"
```

```txt
# requirements.txt
click>=8.1
python-pptx>=0.6.23
pandas>=2.0
rich>=13.0
```

*Tidak ada dependensi pada PowerShell, Az PowerShell module, atau ARI.*

---

## 19. Open Items

| # | Item | Priority | Impact |
|---|---|---|---|
| 1 | Konfirmasi apakah `az consumption usage list` tersedia di semua subscription tier customer (EA, CSP, MCA berbeda availability) | High | Cost section fallback strategy |
| 2 | Template PPT asli jika ada — perlu di-inspect untuk placeholder index mapping | Medium | Renderer implementation detail |
| 3 | Konfirmasi apakah Appendix slides perlu auto-populated atau cukup placeholder kosong | Low | Renderer scope |
| 4 | Naming convention file output: `{customer}_{date}.pptx` atau format lain | Low | CLI UX |
| 5 | Apakah perlu `--since` flag untuk memilih periode cost (default: current month) | Low | Cost worker scope |

---

*Spec ini siap untuk masuk ke fase implementasi. Open Item #1 perlu dikonfirmasi sebelum memulai CostWorker.*
