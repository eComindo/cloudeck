# Research: Cloudeck — Azure Cloud Usage Report Generator

**Date**: 2026-03-17  
**Branch**: `001-cloudeck-azure-report-cli`

---

## 1. python-pptx Native Chart Creation API

### Decision
Use `slide.shapes.add_chart(chart_type, x, y, cx, cy, chart_data)` for free-form chart placement. Use `placeholder.insert_chart(chart_type, chart_data)` when the slide layout defines a chart placeholder (preserves template sizing/styling).

### API Pattern

```python
from pptx.chart.data import CategoryChartData
from pptx.enum.chart import XL_CHART_TYPE, XL_LABEL_POSITION
from pptx.dml.color import RGBColor
from pptx.util import Inches

# 1. Build data
chart_data = CategoryChartData()
chart_data.categories = ['Running', 'Deallocated', 'Stopped']
chart_data.add_series('Count', (42, 8, 2))

# 2. Add to slide
graphic_frame = slide.shapes.add_chart(
    XL_CHART_TYPE.DOUGHNUT, Inches(1), Inches(1), Inches(4), Inches(3), chart_data
)
chart = graphic_frame.chart   # NOTE: must access .chart property

# 3. Color a series
series = chart.series[0]
series.format.fill.solid()
series.format.fill.foreground_color.rgb = RGBColor(0x00, 0x78, 0xD4)  # Azure Blue

# 4. Data labels
plot = chart.plots[0]
plot.has_data_labels = True
plot.data_labels.show_value = True
```

### XL_CHART_TYPE Constants

| Usage in Cloudeck | Constant |
|---|---|
| VM status distribution, Storage redundancy | `XL_CHART_TYPE.DOUGHNUT` |
| VM per region, Findings by severity, Top costs | `XL_CHART_TYPE.BAR_CLUSTERED` |
| Resource per subscription, DB by type | `XL_CHART_TYPE.COLUMN_CLUSTERED` |
| Resource breakdown per subscription | `XL_CHART_TYPE.COLUMN_STACKED` |
| Cost month-over-month trend | `XL_CHART_TYPE.LINE` |
| Advisor recommendations by category | `XL_CHART_TYPE.PIE` |

### Critical Gotchas
- `add_chart` returns a `GraphicFrame`, not a `Chart` — always use `.chart` property.
- Pie charts only render the **first series**; do not add multiple series to a Pie.
- Multi-plot combo charts (line+bar) cannot be created from scratch; they must exist in the template already.
- Categories must all be the same type (all strings, all dates, or all numbers).

---

## 2. Asyncio Subprocess Pattern for Parallel Az CLI Calls

### Decision
Use `asyncio.create_subprocess_exec` (not shell) for security and predictability. Use `asyncio.gather(*tasks, return_exceptions=True)` for fan-out. Resolve `az` path with `shutil.which("az")` for Windows compatibility.

### Core Pattern

```python
import asyncio, json, random, shutil, sys
from pathlib import Path

def get_az_path() -> str:
    return shutil.which("az") or "az"

async def run_az(args: list[str], timeout: int = 120) -> str:
    """Run a single az CLI command and return stdout as string."""
    process = await asyncio.create_subprocess_exec(
        get_az_path(), *args,
        stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.PIPE
    )
    try:
        stdout, stderr = await asyncio.wait_for(process.communicate(), timeout=timeout)
    except asyncio.TimeoutError:
        process.kill()
        await process.wait()
        raise TimeoutError(f"az {' '.join(args[:3])} timed out after {timeout}s")
    
    if process.returncode != 0:
        raise RuntimeError(f"az exit {process.returncode}: {stderr.decode('utf-8', errors='replace')}")
    return stdout.decode('utf-8', errors='replace')


async def run_az_with_retry(args: list[str], max_attempts: int = 3) -> str:
    """Retry with exponential backoff on rate-limit (HTTP 429) or transient errors."""
    for attempt in range(max_attempts):
        try:
            return await run_az(args)
        except RuntimeError as e:
            err_str = str(e)
            is_throttle = "429" in err_str or "Too Many Requests" in err_str or "503" in err_str
            if is_throttle and attempt < max_attempts - 1:
                wait = (2 ** (attempt + 1)) + random.random()
                await asyncio.sleep(wait)
            elif attempt < max_attempts - 1:
                await asyncio.sleep(2 ** attempt)
            else:
                raise
    raise RuntimeError("Unreachable")
```

### Fan-out Pattern (used in collector)

```python
async def collect_all(tasks: list[Coroutine]) -> list:
    results = await asyncio.gather(*tasks, return_exceptions=True)
    return results  # caller checks isinstance(r, Exception)
```

### Windows Event Loop

```python
# In cli.py entry point, before asyncio.run(...)
if sys.platform == "win32":
    asyncio.set_event_loop_policy(asyncio.WindowsProactorEventLoopPolicy())
```

### Concurrency Limit (>10 subscriptions soft cap scenario)

```python
semaphore = asyncio.Semaphore(10)

async def bounded_run(args):
    async with semaphore:
        return await run_az_with_retry(args)
```

---

## 3. Az CLI Output Parsing & Pagination

### Decision
Always pass `--output json`. Parse with `json.loads()`. Handle pagination via `--skip-token` loop for Resource Graph queries that return ≥1000 results.

### Pagination Pattern

```python
async def query_graph_paginated(kql: str, subscriptions: list[str]) -> list[dict]:
    """Fetch all results from az graph query, auto-paginating."""
    all_data = []
    skip_token = None
    while True:
        args = [
            "graph", "query",
            "--subscriptions", *subscriptions,
            "--graph-query", kql,
            "--first", "1000",
            "--output", "json",
        ]
        if skip_token:
            args += ["--skip-token", skip_token]
        
        raw = await run_az_with_retry(args)
        result = json.loads(raw)
        all_data.extend(result.get("data", []))

        skip_token = result.get("skipToken")
        if not skip_token:
            break
    return all_data
```

---

## 4. Health Score Formula

### Decision
Weighted deduction from 100. Clamped to [0, 100].

```
health_score = max(0, min(100,
    100
    - (critical_count × 10)
    - (warning_count × 3)
    - (info_count × 0.5)
))

label:
  ≥ 80  → "Good"     (green  #107C10)
  60–79 → "Fair"     (yellow #FFB900)
  < 60  → "At Risk"  (red    #D13438)
```

### Finding Instance ID Format

```
{RULE_ID}-{ZERO_PADDED_SEQUENCE}
e.g.: VM-001-0001, NET-001-0042
```

The sequence is global (monotonically increasing per report run), not per-rule. The rule ID (`VM-001`) is stored as a separate `rule_id` field on the finding.

---

## 5. Cross-Platform File Open

### Decision
Platform-detected at runtime via `sys.platform`.

```python
import subprocess, sys
from pathlib import Path

def open_file(path: Path) -> None:
    if sys.platform == "win32":
        import os
        os.startfile(path)
    elif sys.platform == "darwin":
        subprocess.run(["open", str(path)], check=True)
    else:
        subprocess.run(["xdg-open", str(path)], check=True)
```

---

## 6. PPT Template Strategy

### Decision
Ship a built-in default template with the Python package. Embed it under `templates/cloudeck-template.pptx` and reference it via `importlib.resources` (Python 3.11 `importlib.resources.files()`). User-supplied template at configured path takes precedence.

```python
from importlib.resources import files

def get_default_template_path() -> Path:
    # Works after install via pip (package data)
    ref = files("cloudeck") / "templates" / "cloudeck-template.pptx"
    return Path(str(ref))
```

The template must declare the following slide layouts (by name):
- `Cover`
- `Content Two Column`
- `Content with Chart`
- `Findings List`
- `Closing`
- `Appendix`

---

## 7. Cache Invalidation Strategy

### Decision
Cache validity = file mtime < 24 hours. Stored per-domain under `.cloudeck/data/raw/`. `--no-cache` deletes all raw files before collection begins.

```python
from pathlib import Path
from datetime import datetime, timedelta

CACHE_TTL_HOURS = 24

def is_cache_valid(path: Path) -> bool:
    if not path.exists():
        return False
    age = datetime.now() - datetime.fromtimestamp(path.stat().st_mtime)
    return age < timedelta(hours=CACHE_TTL_HOURS)
```

---

## 8. pyproject.toml Packaging

### Decision
Use `pyproject.toml` with `[project.scripts]` entry point. Include `templates/` as package data.

```toml
[project]
name = "cloudeck"
version = "0.1.0"
requires-python = ">=3.11"
dependencies = [
    "click>=8.1",
    "python-pptx>=0.6.23",
    "pandas>=2.0",
    "rich>=13.0",
]

[project.scripts]
cloudeck = "cloudeck.cli:main"

[tool.setuptools.package-data]
cloudeck = ["templates/*.pptx"]
```

---

## Alternatives Considered

| Decision | Alternative Considered | Why Rejected |
|---|---|---|
| `asyncio.create_subprocess_exec` | `asyncio.create_subprocess_shell` | Shell injection risk; unnecessary shell overhead |
| `asyncio.gather` fan-out | `concurrent.futures.ThreadPoolExecutor` | asyncio is cleaner for I/O-bound subprocess calls; no threading overhead |
| `CategoryChartData` for all charts | Excel-backed chart data | Excel dependency adds brittleness; `CategoryChartData` covers all 6 chart types needed |
| `importlib.resources` for template | Hardcoded relative path | Relative paths break after pip install; `importlib.resources` is the standard |
| mtime-based cache | Hash-based cache | mtime is sufficient; hash adds complexity with no user-visible benefit |
| `shutil.which("az")` | Hardcoded `az` | Hardcoded fails on Windows where `az.cmd` is the actual executable |
