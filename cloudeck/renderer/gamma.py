"""GammaRenderer — calls the Gamma Generate API to create a presentation."""
from __future__ import annotations

import json
import time
import urllib.request
import urllib.error
from pathlib import Path
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from cloudeck.analyzer import AnalysisResult
    from cloudeck.config import Config
    from cloudeck.parser import ProcessedData
    from cloudeck.renderer.base import ReportMetadata

_GENERATE_URL = "https://public-api.gamma.app/v1.0/generations"
_POLL_INTERVAL = 5   # seconds between status polls
_MAX_POLLS     = 72  # 6-minute timeout (72 × 5s)


# ─────────────────────────────────────────────────────────────────────────────
# Input text — delegate to MarkdownReportRenderer
# ─────────────────────────────────────────────────────────────────────────────

def build_input_text(
    data: "ProcessedData",
    result: "AnalysisResult",
    config: "Config",
    metadata: "ReportMetadata",
) -> str:
    """Render the full Markdown report and return it as the Gamma inputText."""
    from cloudeck.renderer.markdown import MarkdownReportRenderer
    import io, tempfile
    renderer = MarkdownReportRenderer(data, result, config, metadata)
    tmp = Path(tempfile.mktemp(suffix=".md"))
    try:
        renderer.render(tmp)
        return tmp.read_text(encoding="utf-8")
    finally:
        tmp.unlink(missing_ok=True)


# ─────────────────────────────────────────────────────────────────────────────
# API helpers
# ─────────────────────────────────────────────────────────────────────────────

def _api_request(
    method: str,
    url: str,
    api_key: str,
    body: dict | None = None,
) -> dict:
    data = json.dumps(body).encode() if body else None
    req = urllib.request.Request(
        url,
        data=data,
        method=method,
        headers={
            "Content-Type": "application/json",
            "Accept": "application/json",
            "X-API-KEY": api_key,
            "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/123.0.0.0 Safari/537.36",
        },
    )
    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            return json.loads(resp.read().decode())
    except urllib.error.HTTPError as exc:
        body_text = exc.read().decode(errors="replace")
        raise RuntimeError(f"Gamma API {method} {url} → HTTP {exc.code}: {body_text}") from exc


def _poll_until_done(generation_id: str, api_key: str, log_fn) -> dict:
    """Poll GET /generations/{id} until status is 'completed' or 'failed'."""
    url = f"{_GENERATE_URL}/{generation_id}"
    for attempt in range(_MAX_POLLS):
        time.sleep(_POLL_INTERVAL)
        result = _api_request("GET", url, api_key)
        status = result.get("status", "")
        log_fn(f"  Gamma generation status: {status} ({attempt * _POLL_INTERVAL}s elapsed)")
        if status == "completed":
            return result
        if status == "failed":
            raise RuntimeError(f"Gamma generation failed: {result.get('error', 'unknown error')}")
    raise TimeoutError(f"Gamma generation timed out after {_MAX_POLLS * _POLL_INTERVAL}s")


# ─────────────────────────────────────────────────────────────────────────────
# Main renderer
# ─────────────────────────────────────────────────────────────────────────────

class GammaRenderer:
    def __init__(
        self,
        data: "ProcessedData",
        result: "AnalysisResult",
        config: "Config",
        metadata: "ReportMetadata",
        api_key: str,
        theme_id: str | None = None,
        folder_ids: list[str] | None = None,
        language: str = "en",
        export_pptx: bool = False,
    ) -> None:
        self.data = data
        self.result = result
        self.config = config
        self.metadata = metadata
        self.api_key = api_key
        self.theme_id = theme_id
        self.folder_ids = folder_ids or []
        self.language = language
        self.export_pptx = export_pptx

    def render(self, log_fn=print) -> dict:
        """
        Submit a Gamma generation job and poll until complete.
        Returns the completed generation response dict (includes .url, .exportUrl, etc.)
        """
        input_text = build_input_text(self.data, self.result, self.config, self.metadata)

        payload: dict = {
            "inputText": input_text,
            "textMode": "condense",
            "format": "presentation",
            "textOptions": {
                "language": self.language,
            },
            "imageOptions": {
                "source": "webFreeToUse",
            },
            "cardOptions": {
                "dimensions": "16x9",
            },
        }

        if self.theme_id:
            payload["themeId"] = self.theme_id
        if self.folder_ids:
            payload["folderIds"] = self.folder_ids
        if self.export_pptx:
            payload["exportAs"] = "pptx"

        log_fn("  Submitting generation request to Gamma API…")
        response = _api_request("POST", _GENERATE_URL, self.api_key, payload)
        generation_id = response.get("generationId") or response.get("id")
        if not generation_id:
            raise RuntimeError(f"Gamma API did not return a generation ID: {response}")

        log_fn(f"  Generation ID: {generation_id}")
        completed = _poll_until_done(generation_id, self.api_key, log_fn)
        return completed
