# Tasks: Cloudeck — Azure Cloud Usage Report Generator

**Input**: Design documents from `/specs/001-cloudeck-azure-report-cli/`
**Prerequisites**: plan.md ✓, spec.md ✓, research.md ✓, data-model.md ✓, contracts/cli-commands.md ✓, quickstart.md ✓

**Tech stack**: Python 3.11+, click 8.1+, python-pptx 0.6.23+, pandas 2.0+, rich 13.0+  
**Project type**: CLI — single package `cloudeck/` at repository root

## Format: `[ID] [P?] [Story] Description with file path`

- **[P]**: Parallelizable — touches a different file from other [P] tasks in same phase
- **[Story]**: User story label (US1–US5)
- No [Story] label on Setup, Foundational, or Polish phase tasks

---

## Phase 1: Setup

**Purpose**: Project scaffolding, packaging config, and test fixtures

- [x] T001 Create `pyproject.toml` with project metadata, dependencies (click, python-pptx, pandas, rich), entry point `cloudeck = "cloudeck.cli:main"`, and package-data include for `cloudeck/templates/*.pptx`
- [x] T002 Create `requirements.txt` with pinned dev dependencies (pytest)
- [x] T003 [P] Create empty Python package files: `cloudeck/__init__.py` (with `__version__ = "0.1.0"`), `cloudeck/collector/__init__.py`, `cloudeck/parser/__init__.py`, `cloudeck/analyzer/__init__.py`, `cloudeck/renderer/__init__.py`, `cloudeck/renderer/slides/__init__.py`, `cloudeck/utils/__init__.py`
- [x] T004 [P] Create `tests/fixtures/` directory with sample JSON files: `sample_compute.json` (2 VMs, 1 unattached disk), `sample_storage.json` (2 accounts — 1 with public access), `sample_database.json` (1 SQL DB, 1 PostgreSQL), `sample_networking.json` (1 VNet, 1 NSG with open SSH rule), `sample_security.json` (score 65%, 2 unhealthy assessments, 1 high alert), `sample_advisor.json` (3 recommendations), `sample_cost.json` (current + previous month entries)
- [x] T005 [P] Add `.gitignore` entries for `.cloudeck/`, `reports/`, `*.pptx` (under reports only), `.venv/`, `__pycache__/`, `*.egg-info/`, `dist/`

---

## Phase 2: Foundational (Blocking Prerequisites)

**Purpose**: Shared utilities, config, and model dataclasses required by every user story

**⚠️ CRITICAL**: All US implementations depend on this phase

- [x] T006 Implement `cloudeck/utils/paths.py` — `get_raw_data_dir() -> Path`, `get_processed_data_dir() -> Path`, `get_config_path() -> Path`, `get_default_report_dir() -> Path`, `open_file(path: Path) -> None` (platform-detecting: `os.startfile` / `open` / `xdg-open`), `slugify(name: str) -> str` (for output filename)
- [x] T007 Implement `cloudeck/utils/logger.py` — Rich `Console`-based helpers: `info()`, `success()`, `warning()`, `error()`, `progress_section(label)` context manager that prints `[N/4] label...` headers
- [x] T008 Implement `cloudeck/utils/az.py` — `get_az_path() -> str` (shutil.which + fallback), `async run_az(args: list[str], timeout: int = 120) -> str` (asyncio.create_subprocess_exec, captures stdout/stderr, raises RuntimeError on non-zero exit), `async run_az_with_retry(args, max_attempts=3) -> str` (exponential backoff on 429/503, raises after 3 failures), Windows ProactorEventLoop policy guard
- [x] T009 Implement `cloudeck/config.py` — `SubscriptionConfig`, `ConfigOptions`, `Config` dataclasses per data-model.md; `load_config(path: Path) -> Config`; `save_config(config: Config, path: Path) -> None`; `apply_env_overrides(config: Config) -> Config` reading all `CLOUDECK_*` env vars
- [x] T010 Implement `cloudeck/analyzer/models.py` — `Finding` dataclass (all fields per data-model.md: `instance_id`, `rule_id`, `severity`, `category`, `subscription_id`, `subscription_name`, `resource_id`, `resource_name`, `resource_type`, `title`, `message`, `recommendation`, `effort`, `estimated_savings_usd`); `HealthScore` dataclass; `FindingCounter` class with `next(rule_id: str) -> str` method producing `{rule_id}-{seq:04d}`
- [x] T011 Implement `cloudeck/renderer/theme.py` — Azure color palette as `RGBColor` constants (Primary `#0078D4`, Critical `#D13438`, Warning `#FFB900`, Good `#107C10`, Neutral `#8A8886`, Dark `#0F1E36`); font size constants; `apply_title_style(tf)`, `apply_body_style(tf)` helpers using Segoe UI

**Checkpoint**: Foundation complete — all US phases can now begin

---

## Phase 3: User Story 1 — Generate Azure Report in One Command (Priority: P1) 🎯 MVP

**Goal**: Running `cloudeck run` with a valid config produces a complete `.pptx` report covering all 7 domains with native charts and prioritized findings.

**Independent Test**: Run `cloudeck run` against fixture data (mock `run_az_with_retry` to return fixture JSON). Verify a `.pptx` is created, can be opened by python-pptx without error, and contains slides for Cover, Executive Summary, Compute, Storage, Database, Networking, Advisor, Recommendations, and Next Steps.

### Collector — US1

- [x] T012 [P] [US1] Implement `cloudeck/collector/base.py` — `BaseWorker` abstract class with `__init__(config: Config)`, abstract `async run() -> dict`, `_write_raw(domain: str, data: dict) -> None` (writes to `.cloudeck/data/raw/{domain}.json` with timestamp), `_read_raw(domain: str) -> dict | None`
- [x] T013 [P] [US1] Implement `cloudeck/collector/resource_graph.py` — `ResourceGraphWorker` collecting compute (VMs + disks), storage, database, networking, and summary KQL queries; uses `query_graph_paginated()` with `--skip-token` loop per research.md; writes `resources_compute.json`, `resources_storage.json`, `resources_database.json`, `resources_networking.json`, `resources_summary.json`
- [x] T014 [P] [US1] Implement `cloudeck/collector/security.py` — `SecurityWorker` collecting `az security secure-score list`, `az security assessment list` (unhealthy only), `az security alert list` per subscription; writes `security_score.json`, `security_assessments.json`, `security_alerts.json`
- [x] T015 [P] [US1] Implement `cloudeck/collector/advisor.py` — `AdvisorWorker` collecting `az advisor recommendation list` (all categories) per subscription; writes `advisor_recommendations.json`
- [x] T016 [P] [US1] Implement `cloudeck/collector/cost.py` — `CostWorker` collecting `az consumption usage list` for current month and previous month per subscription; detects CSP null response (`data_available=False`); writes `cost_current.json`, `cost_previous.json`
- [x] T017 [US1] Implement `cloudeck/collector/__init__.py` — `async collect_all(config: Config) -> dict[str, Any]` using `asyncio.gather(*workers, return_exceptions=True)`; logs per-worker status; sets up Windows event loop policy via `az.py`

### Parser — US1

- [x] T018 [P] [US1] Implement `cloudeck/parser/compute.py` — parse `resources_compute.json` → `list[VirtualMachine]` + `list[Disk]`; normalize `powerState` → `status` field; enrich with `subscription_name` from config; write `processed/compute.json`
- [x] T019 [P] [US1] Implement `cloudeck/parser/storage.py` — parse `resources_storage.json` → `list[StorageAccount]`; normalize `allowBlobPublicAccess`, `supportsHttpsTrafficOnly`, encryption, lifecycle policy fields; write `processed/storage.json`
- [x] T020 [P] [US1] Implement `cloudeck/parser/database.py` — parse `resources_database.json` → `list[DatabaseInstance]`; detect `db_type` from resource type string; detect `sku_model` (DTU vs vCore) for SQL; write `processed/database.json`
- [x] T021 [P] [US1] Implement `cloudeck/parser/networking.py` — parse `resources_networking.json` → `list[VirtualNetwork]` + `list[NetworkSecurityGroup]` (with `list[NsgRule]`) + `list[PublicIpAddress]`; detect orphaned public IPs; write `processed/networking.json`
- [x] T022 [P] [US1] Implement `cloudeck/parser/security.py` — parse `security_score.json` + `security_assessments.json` + `security_alerts.json` → `list[SecureScore]` + `list[SecurityAssessment]` + `list[SecurityAlert]`; compute `percentage = score / max_score * 100`; write `processed/security.json`
- [x] T023 [P] [US1] Implement `cloudeck/parser/advisor.py` — parse `advisor_recommendations.json` → `list[AdvisorRecommendation]`; normalise category and impact fields; extract `estimated_annual_savings_usd` from extended properties; write `processed/advisor.json`
- [x] T024 [P] [US1] Implement `cloudeck/parser/cost.py` — parse `cost_current.json` + `cost_previous.json` → `list[CostEntry]` + `list[CostSummary]` per subscription; compute `mom_change_pct`; set `data_available=False` when source is null/empty; write `processed/cost.json`
- [x] T025 [US1] Implement `cloudeck/parser/__init__.py` — `parse_all(config: Config) -> ProcessedData` dataclass aggregating all 7 domain lists; `ProcessedData` defined here

### Analyzer — US1

- [x] T026 [P] [US1] Implement `cloudeck/analyzer/rules_compute.py` — 7 rules: VM-001 (deallocated/stopped), VM-002 (Advisor right-size candidate), VM-003 (missing owner tag), VM-004 (missing environment tag), VM-005 (unmanaged disk), VM-006 (Basic/A-series SKU), DISK-001 (unattached disk)
- [x] T027 [P] [US1] Implement `cloudeck/analyzer/rules_storage.py` — 6 rules: ST-001 (public blob access), ST-002 (HTTPS not enforced), ST-003 (encryption disabled), ST-004 (no lifecycle policy), ST-005 (LRS in non-dev), ST-006 (public network access enabled)
- [x] T028 [P] [US1] Implement `cloudeck/analyzer/rules_database.py` — 5 rules: DB-001 (DTU-based SQL), DB-002 (old engine version), DB-003 (public endpoint), DB-004 (no backup policy), DB-005 (missing owner tag)
- [x] T029 [P] [US1] Implement `cloudeck/analyzer/rules_networking.py` — 6 rules: NET-001 (open SSH/RDP to internet), NET-002 (open DB ports to internet), NET-003 (any port open to internet), NET-004 (subnet without NSG), NET-005 (orphaned public IP), NET-006 (VNet with single subnet)
- [x] T030 [P] [US1] Implement `cloudeck/analyzer/rules_security.py` — 5 rules: SEC-001 (secure score < 50%), SEC-002 (secure score 50–70%), SEC-003 (active High alerts), SEC-004 (active Medium alerts), SEC-005 (unhealthy Identity assessments > 5)
- [x] T031 [P] [US1] Implement `cloudeck/analyzer/rules_cost.py` — 5 rules: COST-001 (no budget alert), COST-002 (MoM > 20% increase), COST-003 (orphaned public IPs cost), COST-004 (unattached disks cost), COST-005 (Advisor High-impact cost recommendation)
- [x] T032 [US1] Implement `cloudeck/analyzer/engine.py` — `analyze(data: ProcessedData, config: Config) -> tuple[list[Finding], list[HealthScore]]`; runs all rule modules with shared `FindingCounter`; computes per-subscription and overall `HealthScore` using formula `100 - (critical×10) - (warning×3) - (info×0.5)` clamped to [0, 100]
- [x] T033 [US1] Implement `cloudeck/analyzer/__init__.py` — `analyze_all(data: ProcessedData, config: Config) -> AnalysisResult` dataclass with `findings: list[Finding]`, `health_scores: dict[str, HealthScore]`, `overall_health: HealthScore`; writes `.cloudeck/findings.json` and `.cloudeck/metrics.json`

### Renderer — US1

- [x] T034 [P] [US1] Implement `cloudeck/renderer/charts.py` — factory functions for all 6 chart types: `add_donut_chart(slide, x, y, cx, cy, categories, values, colors)`, `add_bar_chart(slide, ...)`, `add_column_chart(slide, ...)`, `add_stacked_column_chart(slide, ...)`, `add_line_chart(slide, ...)`, `add_pie_chart(slide, ...)`; each applies theme colors and enables data labels
- [x] T035 [P] [US1] Implement `cloudeck/renderer/slides/cover.py` — `render_cover(slide, config: Config, report_date: date) -> None`; populates Title, Subtitle (customer name), Date, Prepared By, Confidentiality placeholders
- [x] T036 [P] [US1] Implement `cloudeck/renderer/slides/executive_summary.py` — `render_executive_summary(slide, data: ProcessedData, result: AnalysisResult) -> None`; metrics callouts (total resources, regions, RGs, subscriptions), health score badge, Critical/Warning/Info counts, donut chart (resource by top-level type), top 3 immediate actions
- [x] T037 [P] [US1] Implement `cloudeck/renderer/slides/subscription_overview.py` — `render_subscription_overview(slide, data: ProcessedData, result: AnalysisResult) -> None`; stacked column chart (resource count per subscription by type), summary table
- [x] T038 [P] [US1] Implement `cloudeck/renderer/slides/compute.py` — `render_compute(slide, data: ProcessedData, findings: list[Finding]) -> None`; callout numbers (VMs, Running, Deallocated, vCPUs, RAM), donut (VM status), bar (VMs per region), findings highlight box
- [x] T039 [P] [US1] Implement `cloudeck/renderer/slides/storage.py` — `render_storage(slide, data, findings) -> None`; callout numbers, donut (redundancy type), clustered bar (kind by subscription), findings highlight box
- [x] T040 [P] [US1] Implement `cloudeck/renderer/slides/database.py` — `render_database(slide, data, findings) -> None`; metrics, clustered column (DB count by type per subscription), findings highlight box
- [x] T041 [P] [US1] Implement `cloudeck/renderer/slides/networking.py` — `render_networking(slide, data, findings) -> None`; callout numbers, clustered column (VNet/Subnet/NSG per sub), critical NSG rules table (max 5 rows), findings highlight box
- [x] T042 [P] [US1] Implement `cloudeck/renderer/slides/security.py` — `render_security(slide, data, findings) -> None`; secure score per subscription with bar visualization, clustered bar (unhealthy assessments by category), active alerts table (max 5 rows)
- [x] T043 [P] [US1] Implement `cloudeck/renderer/slides/cost.py` — `render_cost(slide, data, findings) -> None`; current/previous/MoM callouts, horizontal bar (top 10 resources by cost), line chart (monthly trend per subscription), budget alert status
- [x] T044 [P] [US1] Implement `cloudeck/renderer/slides/advisor.py` — `render_advisor(slide, data, findings) -> None`; pie chart (recommendations by category), clustered bar (count by impact per category), callout numbers, top 5 high-impact table
- [x] T045 [P] [US1] Implement `cloudeck/renderer/slides/recommendations.py` — `render_recommendations(slide, findings: list[Finding]) -> None`; clustered bar (findings by category and severity), prioritized action list (Critical → Warning → Info, max 6 items with rule ID, description, resource, effort, estimated savings)
- [x] T046 [P] [US1] Implement `cloudeck/renderer/slides/next_steps.py` — `render_next_steps(slide, config: Config) -> None`; agreed actions table (3 empty rows), next review date field, advisor contact block
- [x] T047 [P] [US1] Implement `cloudeck/renderer/slides/appendix.py` — `render_appendix(prs, data, result: AnalysisResult, metadata: ReportMetadata) -> None`; A1: full findings table (all severities, all subs); A2: resource count per type per subscription; A3: generation timestamp, subscriptions processed, tool version, Az CLI version, collection duration per worker; slides hidden by default
- [x] T048 [US1] Implement `cloudeck/renderer/base.py` — `ReportRenderer` class: `__init__(template_path: Path, data: ProcessedData, result: AnalysisResult, config: Config)`; `get_template_path(config) -> Path` (user path or `importlib.resources` built-in); `render(output_path: Path) -> None` calling all slide renderers in order; conditional slides for subscription_overview (>1 sub), security, cost; auto-create output directory
- [x] T049 [US1] Create `cloudeck/templates/cloudeck-template.pptx` — minimal PPT template with the required slide layouts: Cover, Content Two Column, Content with Chart, Findings List, Closing, Appendix; use Azure Blue `#0078D4` as primary accent; Segoe UI fonts; dark cover background `#0F1E36`
- [x] T050 [US1] Implement `cloudeck/cli.py` `run` command — Click command wiring: parse flags (`--output`, `--open`, `--skip-cost`, `--skip-security`, `--no-cache`); pre-flight checks (config exists, `az account show`, resource-graph extension); soft cap warning if >10 subscriptions; orchestrate collect_all → parse_all → analyze_all → ReportRenderer.render; print progress; open file if `--open`

**Checkpoint**: `cloudeck run` fully functional with fixture data. US1 independently testable.

---

## Phase 4: User Story 2 — Verify Prerequisites Before Running (Priority: P2)

**Goal**: `cloudeck check` reports pass/fail for all 9 prerequisite items with remediation instructions.

**Independent Test**: Mock `shutil.which("az")` to return None and verify the check reports failure with Az CLI install URL. Mock all passing to verify 0 exit code and "ready to run" message.

- [x] T051 [US2] Implement `cloudeck/checks.py` — `run_checks() -> list[CheckResult]`; `CheckResult` dataclass (`item`, `passed`, `detail`, `fix_instruction`); implement all 9 checks: Az CLI on PATH, Az CLI version ≥ 2.40.0 (parse `az version` JSON), resource-graph extension, active auth session (`az account show`), Python ≥ 3.11 (`sys.version_info`), python-pptx installed, pandas installed, rich installed, subscription accessible (`az account list`)
- [x] T052 [US2] Implement `cloudeck/cli.py` `check` command — iterate `run_checks()`, print Rich table with ✓/✗ per item and fix instructions for failures; exit 0 if all pass, exit 1 if any fail; final "Ready to run" or "N check(s) failed" summary line

**Checkpoint**: `cloudeck check` fully functional and independently testable.

---

## Phase 5: User Story 3 — Configure Customer Context (Priority: P3)

**Goal**: `cloudeck init` creates/overwrites `.cloudeck/config.json` with customer details; `cloudeck version` outputs the tool version.

**Independent Test**: Run `cloudeck init --tenant xxx --subscription yyy --customer "Test"` and verify `.cloudeck/config.json` is created with correct values. Re-run with different values and verify file is overwritten.

- [x] T053 [US3] Implement `cloudeck/cli.py` `init` command — Click command accepting `--tenant` (required), `--subscription` (required, multiple), `--customer` (required), `--advisor-name`, `--advisor-company`, `--advisor-email`, `--report-dir`, `--template-path`; validate required flags present; construct `Config` + call `save_config()`; print confirmation summary with all stored values and hint to run `cloudeck check`
- [x] T054 [US3] Implement `cloudeck/cli.py` `version` command — print `cloudeck {__version__}` from `cloudeck.__init__.__version__`

**Checkpoint**: `cloudeck init` and `cloudeck version` fully functional and independently testable.

---

## Phase 6: User Story 4 — Partial Report with Skip Options (Priority: P4)

**Goal**: `--skip-cost`, `--skip-security` flags omit collection and slides; single-subscription failure is logged and recorded in Appendix A3 without aborting the run.

**Independent Test**: Run `cloudeck run --skip-cost --skip-security` with fixture data and verify: (1) no cost/security workers are invoked, (2) output `.pptx` has no Cost or Security slides, (3) all other slides render correctly.

- [x] T055 [US4] Update `cloudeck/collector/__init__.py` — respect `config.options.skip_cost` and `config.options.skip_security` to exclude `CostWorker` / `SecurityWorker` from the asyncio gather; log "skipped (flag)" for omitted workers in progress output
- [x] T056 [US4] Update `cloudeck/renderer/base.py` — check `data.cost.data_available` and `config.options.skip_cost`/`skip_security` before calling cost/security slide renderers; if data is null/empty for any domain slide, call `render_domain_unavailable(slide, domain_name)` notice instead of raising an error
- [x] T057 [US4] Implement per-subscription failure handling in `cloudeck/collector/__init__.py` — catch exceptions per subscription in `asyncio.gather` results; accumulate `CollectionError` list; pass errors into `AnalysisResult.collection_errors`; surface in Appendix A3 `render_appendix` (already implemented, just wire the error list in)

**Checkpoint**: Partial report generation and graceful failure handling independently testable.

---

## Phase 7: User Story 5 — Re-render Without Re-querying Azure (Priority: P5)

**Goal**: On second `cloudeck run` within 24 hours, no Az CLI calls are made; report regenerates from cached raw JSON in < 60 seconds.

**Independent Test**: Pre-populate `.cloudeck/data/raw/` with fixture JSON files with recent mtime. Run `cloudeck run` (mock `run_az_with_retry` to assert it is never called). Verify `.pptx` is produced. Then run with `--no-cache` and verify `run_az_with_retry` IS called.

- [x] T058 [US5] Implement `is_cache_valid(domain: str, config: Config) -> bool` in `cloudeck/utils/paths.py` — check raw file exists and mtime < 24 hours; also return False if file missing or `--no-cache` flag set
- [x] T059 [US5] Update `cloudeck/collector/base.py` `BaseWorker` — before running `az` queries, call `is_cache_valid()`; if valid, read and return cached data via `_read_raw()` without executing any subprocess; log "cached (Xh Ym old)" in progress output
- [x] T060 [US5] Update `cloudeck/cli.py` `run` command — pass `no_cache: bool` flag through to collector via `Config.options` or as a runtime parameter; when `--no-cache` is set, delete all raw files under `.cloudeck/data/raw/` before collection begins

**Checkpoint**: Cache hit/miss behavior independently verifiable.

---

## Phase 8: Polish & Cross-Cutting Concerns

**Purpose**: README, packaging finalization, Windows event loop, and edge-case hardening

- [x] T061 Write `README.md` — install instructions (pip), quickstart (check → init → run), full command reference (all flags), prerequisites section (Az CLI, Python, resource-graph extension), output file location, and link to `specs/001-cloudeck-azure-report-cli/quickstart.md` for developer guide
- [x] T062 Add `reports/` and `.cloudeck/` to `.gitignore` and verify `pyproject.toml` package-data entry `cloudeck = ["templates/*.pptx"]` is correct so the built-in template is included in pip installs
- [x] T063 Verify Windows event loop policy — confirm `if sys.platform == "win32": asyncio.set_event_loop_policy(asyncio.WindowsProactorEventLoopPolicy())` is called in `cloudeck/cli.py` `main()` before any async invocation
- [x] T064 Add `tests/test_collector/test_az_wrapper.py` — unit tests for `run_az_with_retry`: (1) succeeds on first attempt, (2) retries on 429 stderr and succeeds on attempt 2, (3) raises after 3 consecutive 429 failures; all using mocked `asyncio.create_subprocess_exec`
- [x] T065 Add `tests/test_analyzer/test_rules.py` — parametrized unit tests for at least one rule per domain (VM-001, ST-001, NET-001, SEC-001, COST-001) using fixture data; assert correct `Finding.severity`, `Finding.rule_id`, `Finding.instance_id` format
- [x] T066 Add `tests/test_renderer/test_charts.py` — verify each of the 6 chart factory functions in `charts.py` produces a `GraphicFrame` with a `.chart` property on a blank test slide without raising
- [x] T067 Add `tests/test_parser/test_parsers.py` — unit tests for each parser module using fixture JSON from `tests/fixtures/`; verify normalized field names, `data_available` detection in cost parser, and enrichment with `subscription_name`

---

## Dependencies Between User Stories

```
Phase 1 (Setup)
    └─→ Phase 2 (Foundational)
            └─→ US1 (core pipeline) — independent, MVP complete
            └─→ US2 (cloudeck check) — independent of US1
            └─→ US3 (cloudeck init) — independent of US1
            └─→ US4 (skip flags) — depends on US1 collector + renderer complete
            └─→ US5 (caching) — depends on US1 collector base class complete
```

## Parallel Execution Opportunities per Phase

| Phase | Tasks that can run in parallel |
|---|---|
| Phase 1 | T003, T004, T005 |
| Phase 2 | T006–T011 can all run in parallel (different files) |
| Phase 3 — Collector | T012–T016 (one file each) |
| Phase 3 — Parser | T018–T024 (one file each) |
| Phase 3 — Analyzer rules | T026–T031 (one file each) |
| Phase 3 — Slides | T034–T047 (one file each) |
| Phase 4 | T051, T052 sequential (T052 depends on T051) |
| Phase 5 | T053, T054 independent |
| Phase 6 | T055, T056, T057 independent (different files) |
| Phase 7 | T058 → T059 → T060 sequential |
| Phase 8 | T061–T067 fully parallel |

## Implementation Strategy

**MVP scope (deliver first)**: Phases 1–3 (US1 complete) — produces a working `cloudeck run` against fixture data.  
**Second increment**: Phases 4–5 (US2 + US3) — `cloudeck check` and `cloudeck init` make the tool fully self-contained.  
**Third increment**: Phases 6–7 (US4 + US5) — production hardening for partial data and cache.  
**Final**: Phase 8 — packaging, README, and test coverage.

---

## Task Summary

| Phase | Tasks | Parallel opportunities |
|---|---|---|
| Phase 1: Setup | 5 | 3 |
| Phase 2: Foundational | 6 | 6 |
| Phase 3: US1 (P1 — Generate Report) | 39 | 32 |
| Phase 4: US2 (P2 — cloudeck check) | 2 | 0 |
| Phase 5: US3 (P3 — cloudeck init) | 2 | 2 |
| Phase 6: US4 (P4 — Skip options) | 3 | 3 |
| Phase 7: US5 (P5 — Cache) | 3 | 0 |
| Phase 8: Polish | 7 | 7 |
| **Total** | **67** | **53** |

**Format validation**: All tasks follow `- [ ] T### [P?] [Story?] Description with file path` ✓  
**Suggested MVP**: Complete Phases 1–3 (T001–T050) for first deployable increment.
