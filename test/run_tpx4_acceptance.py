#!/usr/bin/env python3
"""Save the TPX4 offline software baseline; never control a running IOC.

The protocol tests use isolated loopback peers. No acquisition, PV write,
service restart or detector configuration request is performed. Live and
fine-timing acceptance remain separate gates even when this baseline passes.
"""

import argparse
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import signal
import subprocess
import sys
import time


ROOT = Path(__file__).resolve().parents[1]


def run_check(name, command, output_dir, timeout, required_marker=None):
    started = time.monotonic()
    returncode = None
    reason = ""
    try:
        with subprocess.Popen(
            command, cwd=ROOT, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
            text=True, errors="replace", start_new_session=os.name == "posix",
        ) as process:
            try:
                output, _ = process.communicate(timeout=timeout)
                passed = process.returncode == 0
                if not passed:
                    reason = f"command returned {process.returncode}"
                elif required_marker and (
                        required_marker not in output or "Result: FAIL" in output):
                    passed = False
                    reason = "TAP output did not establish a passing protocol run"
            except subprocess.TimeoutExpired:
                if os.name == "posix":
                    os.killpg(process.pid, signal.SIGKILL)
                else:
                    process.kill()
                output, _ = process.communicate()
                reason = f"command timed out after {timeout:g} seconds"
                passed = False
            returncode = process.returncode
    except OSError as error:
        output, reason, passed = "", str(error), False
    log_name = name + ".log"
    (output_dir / log_name).write_text(output + ("\n" + reason if reason else ""),
                                       encoding="utf-8")
    return {
        "name": name, "command": command, "status": "pass" if passed else "fail",
        "returncode": returncode, "reason": reason, "log": log_name,
        "elapsed_seconds": round(time.monotonic() - started, 3),
    }


def source_state():
    revision = subprocess.check_output(
        ["git", "rev-parse", "HEAD"], cwd=ROOT, text=True,
    ).strip()
    status = subprocess.check_output(
        ["git", "status", "--short"], cwd=ROOT, text=True,
    ).splitlines()
    paths = set((ROOT / "test").glob("*.py"))
    paths.update((ROOT / "tpx3App/src").glob("*.cpp"))
    paths.update((ROOT / "tpx3App/src").glob("*.h"))
    paths.update(ROOT / item for item in (
        "test/Makefile", ".github/workflows/ci-scripts.yml",
        "documentation/timepix4/acceptance.md",
    ))
    return {
        "commit": revision, "worktree_status": status,
        "source_sha256": {
            str(path.relative_to(ROOT)): hashlib.sha256(path.read_bytes()).hexdigest()
            for path in sorted(paths)
        },
    }


def write_report(output_dir, checks, source):
    passed = bool(checks) and all(check["status"] == "pass" for check in checks)
    report = {
        "schema": "tpx4-offline-acceptance-v1",
        "scope": "offline_software_baseline",
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "baseline_status": "pass" if passed else "fail",
        "live_acceptance": "not_run", "fine_timing": "not_qualified",
        "python": sys.version, "source": source, "checks": checks,
    }
    (output_dir / "report.json").write_text(
        json.dumps(report, indent=2, sort_keys=True) + "\n", encoding="utf-8",
    )
    lines = [
        "# TPX4 offline software baseline", "",
        f"Result: **{report['baseline_status'].upper()}**", "",
        f"Source commit: `{source['commit']}`. Working-tree changes and source",
        "hashes are recorded in `report.json`.", "",
        "Live IOC acceptance was not run. Fine timing remains unqualified.", "",
        "| Check | Result | Log |", "|---|---|---|",
    ]
    for check in checks:
        lines.append(f"| {check['name']} | {check['status']} | [{check['log']}]({check['log']}) |")
    for check in checks:
        if check["reason"]:
            lines.append(f"\n{check['name']}: {check['reason']}\n")
    (output_dir / "report.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    return passed


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-dir", required=True, type=Path,
                        help="new directory for logs, JSON report and Markdown summary")
    parser.add_argument("--timeout", type=float, default=120,
                        help="timeout per check in seconds (default: 120)")
    args = parser.parse_args()
    if not 0 < args.timeout < float("inf"):
        parser.error("--timeout must be positive and finite")
    try:
        source = source_state()
        args.output_dir.mkdir(parents=True, exist_ok=False)
    except (OSError, subprocess.CalledProcessError) as error:
        parser.error(str(error))
    specifications = [
        ("protocol", ["make", "-C", "test", "runtests"], "Result: PASS"),
        ("raw-comparison", [sys.executable, "test/test_compare_tpx4_raw.py"], None),
        ("acceptance-runner", [sys.executable, "test/test_run_tpx4_acceptance.py"], None),
        ("image-intensity", [sys.executable, "test/test_image_intensity.py"], None),
        ("image-geometry", [sys.executable, "test/test_image_geometry.py"], None),
        ("bob-xml", [sys.executable, "test/validate_bob_xml.py"], None),
        ("bob-macros", [sys.executable, "test/validate_bob_prefix_macros.py"], None),
        ("licenses", ["reuse", "lint"], None),
        ("diff", ["git", "diff", "--check"], None),
    ]
    checks = []
    for name, command, marker in specifications:
        check = run_check(name, command, args.output_dir, args.timeout, marker)
        checks.append(check)
        print(f"{name}: {check['status']}", flush=True)
    passed = write_report(args.output_dir, checks, source)
    print(f"Report: {args.output_dir / 'report.md'}")
    return 0 if passed else 1


if __name__ == "__main__":
    sys.exit(main())
