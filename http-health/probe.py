#!/usr/bin/env python3
"""http-health probe — see README.md for the contract."""
from __future__ import annotations

import argparse
import json
import os
import sys
import time
import urllib.error
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

# Allow `from probe_record import record_probe_run` whether the template
# lives next to the helper (in this repo) or has been copied into a target
# project (helper sits one level up under probes/).
HERE = Path(__file__).resolve().parent
for candidate in (HERE.parent, HERE.parent.parent):
    if (candidate / "probe_record.py").exists():
        sys.path.insert(0, str(candidate))
        break
from probe_record import record_probe_run  # noqa: E402


def _load_config(path: str) -> dict:
    try:
        import yaml
    except ImportError:
        print("PyYAML required: pip install pyyaml", file=sys.stderr)
        sys.exit(2)
    with open(path) as f:
        return yaml.safe_load(f)


def _check_endpoint(ep: dict) -> dict:
    name = ep["name"]
    url = ep["url"]
    expected = ep.get("expected_status", 200)
    expect_json = ep.get("expect_json", False)
    must_contain = ep.get("must_contain", [])
    max_ms = ep.get("max_latency_ms", 2000)

    started = time.monotonic()
    body = b""
    status = 0
    error = None
    try:
        with urllib.request.urlopen(url, timeout=max(5, max_ms / 1000.0)) as resp:
            status = resp.status
            body = resp.read()
    except urllib.error.HTTPError as e:
        status = e.code
        body = e.read() if hasattr(e, "read") else b""
    except Exception as e:  # noqa: BLE001
        error = str(e)
    elapsed_ms = int((time.monotonic() - started) * 1000)

    failures = []
    if error:
        failures.append(f"connect: {error}")
    if status != expected:
        failures.append(f"status {status} != {expected}")
    if elapsed_ms > max_ms:
        failures.append(f"latency {elapsed_ms}ms > {max_ms}ms")
    if expect_json and not error:
        try:
            data = json.loads(body)
        except Exception:
            failures.append("body is not valid JSON")
            data = None
        if data and must_contain:
            for key in must_contain:
                if key not in data:
                    failures.append(f"missing key '{key}'")
    return {
        "name": name, "url": url, "status": status,
        "latency_ms": elapsed_ms, "failures": failures,
        "ok": not failures,
    }


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--config", default=str(HERE / "config.yaml"))
    args = parser.parse_args()

    if not Path(args.config).exists():
        print(f"config not found: {args.config}", file=sys.stderr)
        return 2

    cfg = _load_config(args.config)
    started_at = datetime.now(timezone.utc).isoformat()

    results = [_check_endpoint(ep) for ep in cfg.get("endpoints", [])]
    all_ok = all(r["ok"] for r in results)
    summary = {
        "checks": results,
        "passed": sum(1 for r in results if r["ok"]),
        "failed": sum(1 for r in results if not r["ok"]),
    }

    record_probe_run(
        agent_id=cfg.get("agent_id", "http-health-probe"),
        project_id=cfg.get("project_id", "unknown"),
        started_at=started_at,
        status="completed" if all_ok else "failed",
        summary=summary,
    )

    # Pretty stdout for cron mail / logs.
    for r in results:
        marker = "ok " if r["ok"] else "FAIL"
        print(f"[{marker}] {r['name']:<24} {r['status']} {r['latency_ms']}ms"
              + (" " + "; ".join(r["failures"]) if r["failures"] else ""))

    return 0 if all_ok else 1


if __name__ == "__main__":
    sys.exit(main())
