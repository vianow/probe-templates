#!/usr/bin/env python3
"""e2e-browser probe — drives gsd-browser through a scripted flow."""
from __future__ import annotations

import argparse
import json
import os
import shlex
import subprocess
import sys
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


def _run_step(bin_path: str, step: dict, run_dir: Path, prev_url: str | None) -> dict:
    """Translate a step dict into a gsd-browser invocation.

    The gsd-browser CLI accepts subcommands like `nav`, `click`, `assert`
    plus a shared `--screenshot` flag. We invoke it once per step and let
    it manage the persistent session via `--profile probe`.
    """
    name = step["name"]
    args: list[str] = [bin_path, "--profile", "probe"]
    screenshot_path = run_dir / f"{name}.png"

    if "url" in step:
        args += ["nav", step["url"]]
    elif "click" in step:
        args += ["click", step["click"]]
    elif "scroll_to" in step:
        args += ["scroll-to", step["scroll_to"]]
    elif "type" in step:
        args += ["type", step["type"]["selector"], step["type"]["value"]]
    else:
        return {"name": name, "ok": False, "error": "no action in step"}

    if "wait_for" in step:
        args += ["--wait-for", step["wait_for"]]
    args += ["--screenshot", str(screenshot_path)]

    proc = subprocess.run(args, capture_output=True, text=True, timeout=60)
    ok = proc.returncode == 0

    # Optional content assertion: gsd-browser prints the matched element's
    # innerText when --wait-for resolves; grep for assert_text in stdout.
    if ok and step.get("assert_text"):
        if step["assert_text"] not in proc.stdout:
            ok = False

    return {
        "name": name,
        "ok": ok,
        "exit": proc.returncode,
        "stderr_tail": proc.stderr.strip().splitlines()[-3:] if proc.stderr else [],
        "screenshot": str(screenshot_path) if screenshot_path.exists() else None,
    }


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--config", default=str(HERE / "config.yaml"))
    args = parser.parse_args()

    if not Path(args.config).exists():
        print(f"config not found: {args.config}", file=sys.stderr)
        return 2

    cfg = _load_config(args.config)
    bin_path = cfg.get("gsd_browser_bin", "/usr/local/bin/gsd-browser")
    if not Path(bin_path).exists():
        print(f"gsd-browser not found at {bin_path}", file=sys.stderr)
        return 2

    started_at = datetime.now(timezone.utc)
    run_dir = HERE / "runs" / started_at.strftime("%Y%m%dT%H%M%S")
    run_dir.mkdir(parents=True, exist_ok=True)

    results = []
    prev_url = None
    for step in cfg.get("steps", []):
        r = _run_step(bin_path, step, run_dir, prev_url)
        results.append(r)
        if not r["ok"]:
            break  # stop on first failure
        if "url" in step:
            prev_url = step["url"]

    all_ok = bool(results) and all(r["ok"] for r in results)

    record_probe_run(
        agent_id=cfg.get("agent_id", "e2e-browser-probe"),
        project_id=cfg.get("project_id", "unknown"),
        started_at=started_at.isoformat(),
        status="completed" if all_ok else "failed",
        summary={"steps": results, "run_dir": str(run_dir)},
    )

    for r in results:
        marker = "ok " if r["ok"] else "FAIL"
        print(f"[{marker}] {r['name']:<24} exit={r['exit']}")

    return 0 if all_ok else 1


if __name__ == "__main__":
    sys.exit(main())
