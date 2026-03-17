# Feature Specification: Cloudeck — Azure Cloud Usage Report Generator

**Feature Branch**: `001-cloudeck-azure-report-cli`  
**Created**: 2026-03-16  
**Status**: Draft  
**Input**: User description: "Cloudeck — Azure Cloud Usage Report Generator CLI tool that collects data from Azure subscriptions using Az CLI and Azure Resource Graph, analyzes with rule-based engine, and renders comprehensive PowerPoint reports with charts, insights, and prioritized recommendations. Supports multi-subscription, parallel async data collection across Compute, Storage, Database, Networking, Security, Cost, and Advisor domains. Runs on Windows, macOS, and Linux."

## Clarifications

### Session 2026-03-17

- Q: How should the Finding ID be structured when multiple resources trigger the same rule (e.g., 15 VMs all firing VM-001)? → A: Each finding instance gets its own unique instance ID (e.g., `VM-001-0042`); rule ID is a separate field on the finding object.
- Q: (Open Item #1) Is `az consumption` cost data available on CSP subscriptions? → A: Not available on CSP — usage returns null. The tool must detect this and skip the cost section automatically with a clear notice.
- Q: (Open Item #2) Should the PPT template be provided by the user or shipped with the tool? → A: The tool ships with a built-in default template; no user-supplied template is required.
- Q: (Open Item #3) Should Appendix slides be auto-populated with data or left as empty placeholders? → A: Auto-populated with full data.
- Q: (Open Item #4) Confirmed output file naming convention? → A: `{customer_name}_{YYYY-MM-DD}.pptx` is confirmed.
- Q: (Open Item #5) What is the default cost reporting period when `--since` is not specified? → A: Current month.
- Q: What is the maximum number of subscriptions `cloudeck run` should accept? → A: Soft cap at 10 — warn the user if more than 10 subscriptions are configured, but continue processing.
- Q: Should `cloudeck check` validate a minimum Az CLI version, and if so what version? → A: Yes — minimum version `2.40.0`.
- Q: If an Azure API query is rate-limited mid-collection, should the tool retry automatically or surface the error? → A: Automatic retry with exponential backoff, up to 3 attempts; fail the domain after 3 consecutive failures.
- Q: Should the generated PowerPoint report content be in English or Bahasa Indonesia? → A: English only.

---

## User Scenarios & Testing *(mandatory)*

### User Story 1 — Generate Azure Report in One Command (Priority: P1)

A cloud advisor is preparing for a customer meeting. They are already authenticated to the customer's Azure environment. They run a single CLI command (`cloudeck run`) and within minutes receive a presentation-ready PowerPoint file covering all Azure resource domains, with charts, findings, and prioritized recommendations — without manually querying Azure or assembling slides.

**Why this priority**: This is the core value proposition of the entire product. All other stories depend on or support this flow. Without it, the tool has no purpose.

**Independent Test**: Can be fully tested end-to-end with sample fixture data (bypassing live Azure queries) to verify a `.pptx` file is generated with the expected slides, charts, and findings populated.

**Acceptance Scenarios**:

1. **Given** the advisor has configured `cloudeck init` and is authenticated to Azure, **When** they run `cloudeck run`, **Then** a `.pptx` file is created in the reports directory within 10 minutes, covering all enabled domains.
2. **Given** the generated report file, **When** opened in PowerPoint or Keynote, **Then** the file opens without errors and all slides display data, charts, and findings correctly.
3. **Given** 1–3 subscriptions are configured, **When** `cloudeck run` completes, **Then** the report includes data from all subscriptions, labeled per subscription where applicable.
4. **Given** a domain has no data (e.g., no databases), **When** the report is generated, **Then** the corresponding slide is omitted or clearly indicates no resources found — no placeholder errors appear.

---

### User Story 2 — Verify Prerequisites Before Running (Priority: P2)

A cloud advisor wants to confirm that the tool is properly configured before a customer meeting. They run `cloudeck check` to get a clear pass/fail status for all required dependencies and Azure connectivity.

**Why this priority**: Without prerequisites in place, `cloudeck run` will fail mid-execution. A reliable pre-check prevents wasted time and provides clear remediation guidance.

**Independent Test**: Can be fully tested without an Azure connection by simulating missing dependencies (e.g., remove Az CLI from PATH) and verifying the output correctly identifies and explains each failure.

**Acceptance Scenarios**:

1. **Given** all prerequisites are met, **When** `cloudeck check` is run, **Then** all items display a success indicator and the user is told they are ready to run.
2. **Given** the user is not authenticated to Azure, **When** `cloudeck check` is run, **Then** the authentication check fails with a clear message and explicit instructions to authenticate.
3. **Given** a required dependency is missing, **When** `cloudeck check` is run, **Then** the specific missing item is flagged with installation/fix instructions.
4. **Given** the advisor has read-only access to a subscription, **When** `cloudeck check` is run, **Then** subscription accessibility is confirmed in the output.

---

### User Story 3 — Configure Customer Context (Priority: P3)

A cloud advisor begins an engagement with a new customer. They run `cloudeck init` to register the customer name, tenant ID, and one or more subscription IDs. This configuration persists so subsequent runs require no re-entry of customer details.

**Why this priority**: Configuration must be in place before any report can be generated. Simple and reliable setup prevents configuration errors in the field.

**Independent Test**: Can be fully tested without Azure connectivity by verifying that `cloudeck init` creates a valid configuration file and that `cloudeck run` correctly reads and applies the stored configuration.

**Acceptance Scenarios**:

1. **Given** no prior configuration exists, **When** `cloudeck init` is run with required flags, **Then** a configuration file is created with the provided values.
2. **Given** an existing configuration, **When** `cloudeck init` is run again with new values, **Then** the configuration is updated and old values are replaced.
3. **Given** the configuration file, **When** it is inspected, **Then** customer name, tenant ID, subscription IDs, and output directory are clearly readable.
4. **Given** required flags are missing, **When** `cloudeck init` is run, **Then** the tool displays a helpful error message indicating which flags are required.

---

### User Story 4 — Partial Report with Skip Options (Priority: P4)

A cloud advisor wants to generate a report but the customer has restricted access to cost or security data. They use `--skip-cost` and/or `--skip-security` flags to omit those sections and still produce a valid, complete report for the remaining domains.

**Why this priority**: Permission restrictions are common in enterprise environments. The tool must be resilient to partial data availability rather than failing entirely.

**Independent Test**: Can be tested independently by running the report generator with skip flags and verifying the output `.pptx` omits the corresponding slides without errors on all other slides.

**Acceptance Scenarios**:

1. **Given** `--skip-cost` is passed, **When** `cloudeck run` completes, **Then** the Cost Analysis slide is absent from the report and all other slides render correctly.
2. **Given** `--skip-security` is passed, **When** `cloudeck run` completes, **Then** the Security & Compliance slide is absent and all other slides render correctly.
3. **Given** cost data is unavailable due to permissions (without skip flag), **When** `cloudeck run` runs, **Then** the tool logs a clear warning and the cost slide displays a notice — the rest of the report completes successfully.
4. **Given** one subscription fails to query, **When** all other subscriptions succeed, **Then** the report contains data from successful subscriptions, and the failure is documented in the report appendix.

---

### User Story 5 — Re-render Report Without Re-querying Azure (Priority: P5)

A cloud advisor has already collected Azure data but wants to iterate on the report presentation (e.g., fix a template issue). They re-run `cloudeck run` and the tool reuses the previously collected data without making new Azure API calls, completing in a fraction of the original time.

**Why this priority**: Re-rendering from cached data enables fast iteration on report output without consuming Azure API quota or requiring sustained Azure connectivity.

**Independent Test**: Can be tested by verifying that no Azure CLI calls are made on a second `cloudeck run` when data is fresh (< 24 hours old), and the output `.pptx` is regenerated successfully.

**Acceptance Scenarios**:

1. **Given** data was collected less than 24 hours ago, **When** `cloudeck run` is executed again, **Then** the report is regenerated from cached data without any Azure queries.
2. **Given** data is older than 24 hours or `--no-cache` is passed, **When** `cloudeck run` is executed, **Then** fresh data is collected from Azure.
3. **Given** cached data exists, **When** the re-render completes, **Then** the output report is identical in structure to a fresh-collect run.

---

### Edge Cases

- What happens when a subscription has zero resources in a domain (e.g., no databases)? — The corresponding slide is omitted or shows a "no resources found" message; no error occurs.
- What happens when Azure Resource Graph returns more than 1,000 results? — The tool automatically paginates to retrieve all records.
- What happens when the output directory does not exist? — The tool creates the directory automatically before saving the report.
- What happens when the PPT template file is missing? — The tool exits with a clear message explaining where to place the template file.
- What happens when all subscriptions fail to query? — The tool exits with a summary of all errors rather than producing an empty or corrupt report.
- What happens on a system where the `az` CLI is installed but not on the PATH? — `cloudeck check` identifies this specifically and provides PATH configuration guidance.

---

## Requirements *(mandatory)*

### Functional Requirements

**CLI Commands**

- **FR-001**: The tool MUST provide a `cloudeck check` command that verifies all prerequisites and reports pass/fail status with remediation instructions for each item. Verified items MUST include: Az CLI presence on PATH, Az CLI version ≥ 2.40.0, `resource-graph` extension installed, active authentication session, Python version ≥ 3.11, required pip packages, and Reader access to at least one configured subscription.
- **FR-002**: The tool MUST provide a `cloudeck init` command that accepts customer name, tenant ID, and one or more subscription IDs and persists them to a local configuration file.
- **FR-003**: The tool MUST provide a `cloudeck run` command that executes the full report generation pipeline end-to-end.
- **FR-004**: The tool MUST provide a `cloudeck version` command that outputs the installed tool version.
- **FR-005**: `cloudeck run` MUST support `--skip-cost` and `--skip-security` flags to omit those domains from data collection and report output.
- **FR-006**: `cloudeck run` MUST support a `--no-cache` flag to force fresh data collection, bypassing any cached data.
- **FR-007**: `cloudeck run` MUST support an `--output <path>` flag to specify the output file path for the generated report.
- **FR-008**: `cloudeck run` MUST support an `--open` flag to automatically open the generated report file upon completion.

**Data Collection**

- **FR-009**: The tool MUST collect resource data across all configured subscriptions in parallel to minimize total execution time.
- **FR-010**: The tool MUST collect data for all of the following domains: Compute (VMs and Disks), Storage, Database, Networking, Security, Cost, and Azure Advisor Recommendations.
- **FR-011**: The tool MUST handle pagination automatically when the number of resources in any query exceeds the API's single-response limit.
- **FR-012**: The tool MUST cache collected raw data locally with a timestamp and reuse it on subsequent runs if the data is less than 24 hours old.
- **FR-013**: If a single subscription fails during data collection, the tool MUST continue collecting from remaining subscriptions and record the failure for inclusion in the report appendix.
- **FR-036**: When an Azure API call is rate-limited or returns a transient error (HTTP 429 or 503), the tool MUST automatically retry up to 3 times using exponential backoff. After 3 consecutive failures for a given domain/subscription, the tool MUST treat that domain as unavailable, log the failure, and continue with remaining work.

**Analysis**

- **FR-014**: The tool MUST evaluate collected data against a predefined rule set and produce a list of findings, each classified by severity: Critical, Warning, or Info.
- **FR-015**: Each finding instance MUST have a unique instance ID (e.g., `VM-001-0042`) composed of the rule ID prefix and a sequential suffix. The rule ID (e.g., `VM-001`) MUST be stored as a separate field. Other required fields: severity, affected domain, subscription, resource name, human-readable issue description, actionable recommendation, and estimated remediation effort.
- **FR-016**: The tool MUST compute an overall health score per subscription and for the entire environment, expressed as a numeric value with a corresponding qualitative label (Good / Fair / At Risk).
- **FR-017**: The analysis MUST cover findings for: idle/deallocated VMs and unattached disks; storage security misconfigurations (public access, HTTP, encryption); open NSG rules exposing management and database ports to the internet; low Defender for Cloud secure scores; active high-severity security alerts; orphaned public IPs; missing budget alerts; and month-over-month cost increases.

**Report Generation**

- **FR-018**: The tool MUST generate a single `.pptx` file as its primary output.
- **FR-019**: The generated report MUST include the following slides: Cover, Executive Summary, Compute Overview, Storage, Database, Networking, Azure Advisor Recommendations, Recommendations Summary, and Next Steps.
- **FR-020**: The Subscription Overview slide MUST be included only when more than one subscription is configured.
- **FR-021**: The Security & Compliance slide MUST be included unless `--skip-security` is active or security data is entirely unavailable.
- **FR-022**: The Cost Analysis slide MUST be included unless `--skip-cost` is active or cost data is unavailable. Cost data is considered unavailable when `az consumption` returns null results (as occurs on CSP subscription agreements) or when the user lacks the necessary permissions. In these cases the slide is omitted and a clear notice is logged.
- **FR-023**: Each domain slide MUST include at least one native (editable) chart — not a static image.
- **FR-024**: The Executive Summary slide MUST display total resource count, active region count, finding counts by severity (Critical / Warning / Info), overall health score, and the top 3 most urgent recommended actions.
- **FR-025**: The Recommendations Summary slide MUST list findings sorted by severity (Critical first), with issue description, affected resource, and estimated remediation effort per finding.
- **FR-026**: The report MUST include hidden Appendix slides, each auto-populated with data: (A1) full findings list including all severities and all subscriptions; (A2) complete resource count table per type per subscription; (A3) report metadata including generation timestamp, subscriptions processed, tool version, Az CLI version, and data collection duration per worker.
- **FR-027**: The report cover MUST display customer name, report date, and advisor name and company from configuration.
- **FR-028**: If a domain has no data or was skipped, the corresponding slide MUST be omitted or display a clear notice — no empty charts or placeholder text may remain.

**Configuration**

- **FR-029**: All configuration values MUST be overridable via environment variables to support future automated execution scenarios.
- **FR-030**: The configuration MUST support specifying a custom PPT template file path, a custom report output directory, and advisor contact details.
- **FR-033**: The tool MUST ship with a built-in default PPT template so no external template file is required to run the tool out of the box. A user-supplied template at a configured path takes precedence over the default.
- **FR-034**: The cost reporting period MUST default to the current calendar month when no period override is specified. Future versions may expose a `--since` flag to change this window.
- **FR-035**: If more than 10 subscriptions are configured, the tool MUST display a warning indicating that execution time will be longer than the standard estimate, and then continue processing all configured subscriptions without aborting.

- **FR-037**: All generated report content — slide titles, section headings, chart labels, finding descriptions, recommendations, and all static template text — MUST be in English.

- **FR-031**: The tool MUST run correctly on Windows, macOS, and Linux without platform-specific workarounds required from the user.
- **FR-032**: The tool MUST use only `az` CLI and Python (3.11+) plus declared package dependencies — no other external tools or runtimes may be required.

---

### Key Entities

- **Configuration**: Stores customer name, tenant ID, subscription list (ID + friendly name), report output directory, PPT template path, advisor name, and advisor company. Created by `cloudeck init`, consumed by `cloudeck run`.
- **Subscription**: An Azure subscription included in the report scope. Has an ID and a human-readable name. Multiple subscriptions are supported and data is collected from each in parallel.
- **Resource**: An Azure resource (VM, storage account, database, VNet, etc.) belonging to a subscription and resource group. Has a type, location, tags, and domain-specific properties.
- **Finding**: A rule-triggered observation about a resource or subscription state. Has a unique ID, severity (Critical / Warning / Info), affected domain, subscription, resource reference, issue description, recommendation, and estimated remediation effort.
- **Health Score**: A numeric value (0–100) and label (Good / Fair / At Risk) computed per subscription and for the whole environment based on finding counts and severities.
- **Report**: The generated `.pptx` output file. Named `{customer_name}_{YYYY-MM-DD}.pptx` by default. Contains ordered slides derived from collected and analyzed data.
- **Raw Data**: Az CLI query output cached locally per domain per collection run. Expires after 24 hours unless `--no-cache` overrides.
- **Processed Data**: Normalized, merged domain models derived from raw data. Used as input to the analysis and rendering phases.

---

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: A cloud advisor with a valid Azure authentication session can produce a complete, presentation-ready PowerPoint report for 1–3 subscriptions within 10 minutes of running a single command.
- **SC-002**: The generated `.pptx` file opens in Microsoft PowerPoint and Apple Keynote without errors and with all charts rendered and editable.
- **SC-003**: The report covers all seven domains (Compute, Storage, Database, Networking, Security, Cost, Advisor) with at least one native chart per domain slide.
- **SC-004**: All Critical and Warning findings in the report are actionable — each includes a specific recommended action and an estimated effort level.
- **SC-005**: Re-generating a report from cached data (no new Azure queries) completes in under 60 seconds.
- **SC-006**: The tool runs without modification or workarounds on all three supported platforms: Windows, macOS, and Linux.
- **SC-007**: When one subscription fails during data collection, the tool continues to completion and the report clearly documents which subscription failed and why.
- **SC-008**: A first-time user can successfully install the tool, verify prerequisites, configure a customer, and generate their first report by following only the README — without external assistance.

---

## Assumptions

- The cloud advisor is already authenticated to the customer's Azure environment via an interactive login session before running `cloudeck run`. Service Principal / headless authentication is out of scope for this version.
- Advisors have at least Reader role on all configured subscriptions. Higher permissions may be needed for cost and security data; the tool handles gracefully when these are unavailable.
- The tool ships with a built-in default PPT template. Users may override this with a custom template by setting the template path in configuration.
- Cost data is collected for the current calendar month by default. On CSP subscription agreements, `az consumption` returns null; the tool detects this automatically and skips the cost section with a logged notice — no error is raised.
- Multi-subscription reports combine data across subscriptions. Subscription Overview slide is only shown when more than one subscription is configured.
- Data retention for cached raw data is 24 hours. Advisors who need fresh data for a same-day re-run should use `--no-cache`.
- LLM-generated narrative, web UI, real-time monitoring, automated/scheduled execution, and upload to cloud storage are explicitly out of scope for this version.

---

## Dependencies & Constraints

- Requires Az CLI (installed and accessible on PATH) with the `resource-graph` extension.
- Requires Python 3.11 or higher.
- Requires a compatible PPT template file to be present at the configured path.
- Report output quality is constrained by the accuracy and completeness of Azure Resource Graph data and the permissions of the authenticated user.
- Cost data may be unavailable on certain Azure subscription types or with restricted permissions — the tool must handle this gracefully.

