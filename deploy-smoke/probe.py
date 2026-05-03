#!/usr/bin/env python3
"""deploy-smoke probe — see README.md."""
from __future__ import annotations

import argparse
import json
import os
import sys
import urllib.error
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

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


def _check_http(check: dict) -> dict:
    name = check["name"]
    url = check["url"]
    expected = check.get("expected_status", 200)
    must_contain = check.get("must_contain", [])

    failures: list[str] = []
    body = b""
    status = 0
    try:
        with urllib.request.urlopen(url, timeout=15) as resp:
            status = resp.status
            body = resp.read()
    except urllib.error.HTTPError as e:
        status = e.code
        body = e.read() if hasattr(e, "read") else b""
    except Exception as e:  # noqa: BLE001
        failures.append(f"connect: {e}")

    if status != expected:
        failures.append(f"status {status} != {expected}")

    if must_contain and not failures:
        text = body.decode("utf-8", errors="replace")
        for needle in must_contain:
            if needle not in text:
                failures.append(f"missing '{needle}'")

    return {"name": name, "kind": "http", "status": status,
            "ok": not failures, "failures": failures}


def _check_db(check: dict, dsn: str) -> dict:
    name = check["name"]
    sql = check["sql"]
    expect = check.get("expect")

    failures: list[str] = []
    value = None
    try:
        import psycopg2
    except ImportError:
        return {"name": name, "kind": "db", "ok": False,
                "failures": ["psycopg2 not installed"]}

    try:
        with psycopg2.connect(dsn) as conn, conn.cursor() as cur:
            cur.execute(sql)
            row = cur.fetchone()
            value = row[0] if row else None
    except Exception as e:  # noqa: BLE001
        failures.append(f"query failed: {e}")

    if not failures and expect is not None and value != expect:
        failures.append(f"got {value!r}, expected {expect!r}")

    return {"name": name, "kind": "db", "value": value,
            "ok": not failures, "failures": failures}


def _check_commit(cfg: dict, expected: str) -> dict:
    url = cfg.get("expected_commit_endpoint")
    jsonpath = cfg.get("expected_commit_jsonpath", "build_id")
    if not url:
        return {"name": "expected-commit", "kind": "commit", "ok": False,
                "failures": ["expected_commit_endpoint not configured"]}

    failures: list[str] = []
    try:
        with urllib.request.urlopen(url, timeout=10) as resp:
            data = json.loads(resp.read())
        actual = data.get(jsonpath)
        if not actual or not str(actual).startswith(expected[:7]):
            failures.append(f"deployed {actual!r} != expected {expected!r}")
    except Exception as e:  # noqa: BLE001
        failures.append(f"version endpoint failed: {e}")

    return {"name": "expected-commit", "kind": "commit",
            "ok": not failures, "failures": failures}


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--config", default=str(HERE / "config.yaml"))
    parser.add_argument("--expected-commit", default=None,
                        help="git SHA the deployed code should report")
    args = parser.parse_args()

    if not Path(args.config).exists():
        print(f"config not found: {args.config}", file=sys.stderr)
        return 2

    cfg = _load_config(args.config)
    started_at = datetime.now(timezone.utc).isoformat()
    dsn = os.environ.get("BF_DATABASE_URL") or os.environ.get("DATABASE_URL", "")

    results: list[dict] = []
    for c in cfg.get("http_checks", []):
        results.append(_check_http(c))
    if cfg.get("db_checks") and dsn:
        for c in cfg["db_checks"]:
            results.append(_check_db(c, dsn))
    elif cfg.get("db_checks"):
        results.append({"name": "db-checks", "kind": "db", "ok": False,
                        "failures": ["no DATABASE_URL set, skipping db_checks"]})
    if args.expected_commit:
        results.append(_check_commit(cfg, args.expected_commit))

    all_ok = bool(results) and all(r["ok"] for r in results)

    record_probe_run(
        agent_id=cfg.get("agent_id", "deploy-smoke-probe"),
        project_id=cfg.get("project_id", "unknown"),
        started_at=started_at,
        status="completed" if all_ok else "failed",
        summary={"checks": results},
    )

    for r in results:
        marker = "ok " if r["ok"] else "FAIL"
        extra = "; ".join(r["failures"]) if r["failures"] else ""
        print(f"[{marker}] {r['kind']:<6} {r['name']:<28} {extra}")

    return 0 if all_ok else 1


if __name__ == "__main__":
    sys.exit(main())
