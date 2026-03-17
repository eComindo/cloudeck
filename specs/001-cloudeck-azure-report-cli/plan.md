# Implementation Plan: Cloudeck — Azure Cloud Usage Report Generator

**Branch**: `001-cloudeck-azure-report-cli` | **Date**: 2026-03-17 | **Spec**: [spec.md](spec.md)  
**Input**: Feature specification from `/specs/001-cloudeck-azure-report-cli/spec.md`

## Summary

Cloudeck is a Python CLI tool that collects Azure resource data across multiple subscriptions using Az CLI and Azure Resource Graph, applies a rule-based analysis engine to produce prioritized findings, and renders a presentation-ready PowerPoint report with native editable charts. The implementation comprises four sequential phases (Collect → Parse → Analyze → Render) orchestrated by a Click CLI. Data collection is parallelised across subscription workers using `asyncio`. Reports are generated with `python-pptx`. The tool runs on Windows, macOS, and Linux without external dependencies beyond Az CLI and Python.

## Technical Context

**Language/Version**: Python 3.11+  
**Primary Dependencies**: `click` 8.1+, `python-pptx` 0.6.23+, `pandas` 2.0+, `rich` 13.0+  
**Storage**: Local JSON files under `.cloudeck/data/` (raw cache + processed domain models)  
**Testing**: `pytest` with fixture-based unit tests per phase; no live Azure calls required in tests  
**Target Platform**: Windows 10+, macOS 12+, Linux (any distro with Python 3.11+)  
**Project Type**: CLI  
**Performance Goals**: Full report (1–3 subscriptions) ≤ 10 minutes wall-clock; re-render from cache < 60 seconds  
**Constraints**: No external runtime beyond Az CLI (`az` on PATH, version ≥ 2.40.0) + Python + declared pip packages; all paths via `pathlib`; no hardcoded separators  
**Scale/Scope**: Up to 10 subscriptions (soft cap with warning); thousands of resources per subscription; 12 main slides + 3 appendix slides per report

## Constitution Check

*No project-specific constitution is defined. Applying general quality gates:*

| Gate | Status | Notes |
|------|--------|-------|
| Single responsibility per module | PASS | Four phases are cleanly separated (collector, parser, analyzer, renderer) |
| No circular imports | PASS | Phases are strictly one-directional: collect → parse → analyze → render |
| Tests cover all acceptance scenarios | PASS | Fixture-based unit tests planned per phase; each acceptance scenario maps to a test case |
| Cross-platform path handling | PASS | `pathlib.Path` used exclusively; platform-open helper isolates platform differences |
| No unnecessary dependencies | PASS | 4 pip packages only; all serve a primary purpose |
| Stateless phase functions | PASS | Each phase function takes data in, returns data out; no global mutable state |

No violations. Proceed.

## Project Structure

### Documentation (this feature)

```text
specs/001-cloudeck-azure-report-cli/
├── plan.md              # This file
├── research.md          # Phase 0 output
├── data-model.md        # Phase 1 output
├── quickstart.md        # Phase 1 output
├── contracts/           # Phase 1 output — CLI command schema
│   └── cli-commands.md
└── tasks.md             # Phase 2 output (created by /speckit.tasks)
```

### Source Code (repository root)

```text
cloudeck/                       # Python package (source root)
├── __init__.py
├── cli.py                      # Click entry point — commands: check, init, run, version
├── config.py                   # Config dataclass + load/save + env-var override
├── checks.py                   # cloudeck check — prerequisite verification matrix
├── collector/
│   ├── __init__.py
│   ├── base.py                 # BaseWorker abstract class + retry/backoff logic
│   ├── resource_graph.py       # ResourceGraphWorker — KQL queries, pagination
│   ├── security.py             # SecurityWorker — secure score, assessments, alerts
│   ├── advisor.py              # AdvisorWorker — recommendations all categories
│   └── cost.py                 # CostWorker — consumption current + previous month
├── parser/
│   ├── __init__.py
│   ├── compute.py
│   ├── storage.py
│   ├── database.py
│   ├── networking.py
│   ├── security.py
│   ├── advisor.py
│   └── cost.py
├── analyzer/
│   ├── __init__.py
│   ├── engine.py               # Rule runner — iterates rules, collects Finding instances
│   ├── models.py               # Finding dataclass + HealthScore dataclass
│   ├── rules_compute.py
│   ├── rules_storage.py
│   ├── rules_database.py
│   ├── rules_networking.py
│   ├── rules_security.py
│   └── rules_cost.py
├── renderer/
│   ├── __init__.py
│   ├── base.py                 # ReportRenderer — orchestrates slide rendering
│   ├── charts.py               # Chart factory — all six chart types
│   ├── theme.py                # Color constants + font helpers (Azure palette)
│   └── slides/
│       ├── cover.py
│       ├── executive_summary.py
│       ├── subscription_overview.py
│       ├── compute.py
│       ├── storage.py
│       ├── database.py
│       ├── networking.py
│       ├── security.py
│       ├── cost.py
│       ├── advisor.py
│       ├── recommendations.py
│       ├── next_steps.py
│       └── appendix.py
└── utils/
    ├── paths.py                # Cross-platform pathlib helpers
    ├── logger.py               # Rich-based CLI progress + logging
    └── az.py                   # Az CLI subprocess wrapper + retry logic

templates/
└── cloudeck-template.pptx     # Built-in default PPT template (shipped with package)

tests/
├── test_collector/
├── test_parser/
├── test_analyzer/
├── test_renderer/
└── fixtures/
    ├── sample_compute.json
    ├── sample_storage.json
    ├── sample_database.json
    ├── sample_networking.json
    ├── sample_security.json
    ├── sample_advisor.json
    └── sample_cost.json

reports/                        # Output directory (gitignored)
pyproject.toml
requirements.txt
README.md
```

**Structure Decision**: Single Python package (`cloudeck/`) following the four-phase pipeline. Each phase is a sub-package with one module per domain. This mirrors the data flow precisely and keeps domain logic isolated. The `renderer/slides/` hierarchy allows each slide to be developed and tested in isolation.

## Complexity Tracking

*No constitution violations. Section not required.*

---

## Key Design Decisions

| Area | Decision | Rationale |
|---|---|---|
| Subprocess | `asyncio.create_subprocess_exec` + `shutil.which("az")` | Security (no shell injection); handles Windows `az.cmd` |
| Concurrency | `asyncio.gather(*tasks, return_exceptions=True)` | Fan-out across subscription workers; isolated failure handling |
| Retry | Exponential backoff, up to 3 attempts, on 429/503 | Handles transient throttling; fails cleanly after 3 misses |
| Chart creation | `CategoryChartData` + `slide.shapes.add_chart` | Covers all 6 chart types; no Excel dependency; charts remain editable |
| Template | Built-in default shipped as package data; user path takes precedence | Zero-friction first run; advisors can still brand their own template |
| File paths | `pathlib.Path` only; `os.startfile` / `open` / `xdg-open` for opening | Cross-platform without platform branches everywhere |
| Cache | mtime-based, 24h TTL, per-domain raw JSON | Simple; enables fast re-render iteration without re-querying Azure |
| Finding ID | `{RULE_ID}-{SEQUENCE:04d}` instance ID + `rule_id` field | Unique per run; enables dedup; rule catalog stays decoupled from findings |
| Subscription cap | Soft cap at 10; warn and continue | Keeps performance expectations honest without blocking legitimate use |
| Report language | English only | Professional reporting standard for enterprise Azure engagements |
| Cost on CSP | Detect null response → `data_available=False` → skip slide | CSP subscriptions return null from `az consumption`; no error raised |

---

## Phase Dependency Map

```
cloudeck init
    └─→ .cloudeck/config.json

cloudeck run
    ├── PRE-FLIGHT
    │       az account show
    │       az extension show resource-graph
    │       config.json exists
    │
    ├── COLLECT (parallel asyncio workers)
    │       ResourceGraphWorker  → raw/resources_*.json
    │       SecurityWorker       → raw/security_*.json      [conditional]
    │       AdvisorWorker        → raw/advisor_*.json
    │       CostWorker           → raw/cost_*.json          [conditional]
    │
    ├── PARSE (sequential, per domain)
    │       compute.py   → processed/compute.json
    │       storage.py   → processed/storage.json
    │       database.py  → processed/database.json
    │       networking.py → processed/networking.json
    │       security.py  → processed/security.json
    │       advisor.py   → processed/advisor.json
    │       cost.py      → processed/cost.json
    │
    ├── ANALYZE (rule engine, per domain)
    │       rules_compute.py    → findings[]
    │       rules_storage.py    → findings[]
    │       rules_database.py   → findings[]
    │       rules_networking.py → findings[]
    │       rules_security.py   → findings[]
    │       rules_cost.py       → findings[]
    │       health_score.py     → HealthScore per subscription + overall
    │       → .cloudeck/findings.json
    │       → .cloudeck/metrics.json
    │
    └── RENDER (python-pptx)
            Slide 1:  Cover
            Slide 2:  Executive Summary
            Slide 3:  Subscription Overview  [if >1 subscription]
            Slide 4:  Compute
            Slide 5:  Storage
            Slide 6:  Database
            Slide 7:  Networking
            Slide 8:  Security            [conditional]
            Slide 9:  Cost                [conditional]
            Slide 10: Advisor
            Slide 11: Recommendations Summary
            Slide 12: Next Steps
            Slides A1-A3: Appendix (hidden)
            → reports/{customer}_{date}.pptx
```

---

## Post-Design Constitution Re-check

| Gate | Status | Notes |
|---|---|---|
| Single responsibility per module | PASS | Unchanged from initial check |
| No circular imports | PASS | Data flows strictly: collect → parse → analyze → render |
| Tests cover acceptance scenarios | PASS | Each of the 5 user stories and all edge cases map to testable units using fixture data |
| Cross-platform path handling | PASS | Confirmed via `pathlib` + platform-open helper in `utils/paths.py` |
| No unnecessary dependencies | PASS | 4 pip packages; all justified |
| Stateless phase functions | PASS | Confirmed by design; CLI orchestrates, phases do not share state |

All gates pass. No amendments required.
