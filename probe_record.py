"""Shared helper: record a probe run to BumbleFlux.

Each template imports `record_probe_run(...)` and calls it once at the end.

Two sinks, picked in this order:
  1. `BF_PROBE_RECORD_URL` env var → POST JSON there (project's own collector).
  2. `BF_PROBE_API_BASE` (default http://127.0.0.1:9200) →
     POST to `/api/orchestration/cross_project_runs` with Bearer auth from
     `BF_CHAT_API_KEY`.

The helper never raises — a failed record is logged to stderr but the
probe's exit status is preserved. This matters for cron: a missing
network shouldn't block the actual probe verdict.
"""
from __future__ import annotations

import json
import os
import sys
import urllib.request
from datetime import datetime, timezone
from typing import Any


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def record_probe_run(
    *,
    agent_id: str,           # e.g. "asksepp-health-probe"
    project_id: str,         # vianow project slug
    started_at: str,         # ISO 8601
    finished_at: str | None = None,
    status: str = "completed",   # completed | failed | timeout
    summary: dict[str, Any] | None = None,
) -> bool:
    """Record one probe run. Returns True if the sink accepted the row."""
    payload = {
        "agent_id": agent_id,
        "project_id": project_id,
        "started_at": started_at,
        "finished_at": finished_at or _now_iso(),
        "status": status,
        "summary": json.dumps(summary or {}),
    }

    sink = os.environ.get("BF_PROBE_RECORD_URL")
    if not sink:
        base = os.environ.get("BF_PROBE_API_BASE", "http://127.0.0.1:9200")
        sink = f"{base}/api/orchestration/cross_project_runs"

    headers = {"Content-Type": "application/json"}
    api_key = os.environ.get("BF_CHAT_API_KEY")
    if api_key:
        headers["Authorization"] = f"Bearer {api_key}"

    req = urllib.request.Request(
        sink, data=json.dumps(payload).encode(), method="POST", headers=headers
    )
    try:
        with urllib.request.urlopen(req, timeout=10) as resp:
            return 200 <= resp.status < 300
    except Exception as e:  # noqa: BLE001
        print(f"[probe_record] sink {sink} failed: {e}", file=sys.stderr)
        return False
