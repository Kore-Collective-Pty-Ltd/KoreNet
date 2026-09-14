"""Run all four KoreNet drift detectors and emit one evidence bundle.

Read-only. Intended to be the scheduled entry point::

    python Scripts/drift/run_all.py --json drift-evidence.json

Exit 0 when every scan is complete and matches its baseline, 2 on any new finding,
a stale baseline entry, a missing baseline, an incomplete scan, or a detector that crashed. A
detector that fails to run is reported as drift, never as clean — a scanner that
returns zero because it fell over is the failure mode this whole package exists
to prevent.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
import uuid
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import architecture_drift  # noqa: E402
import data_drift  # noqa: E402
import operations_drift  # noqa: E402
import security_drift  # noqa: E402
from common import (  # noqa: E402
    EXIT_CLEAN,
    EXIT_DRIFT,
    REPO_ROOT,
    baseline_path,
    evidence,
    ratchet,
    read_baseline,
)

DETECTORS = {
    architecture_drift.DETECTOR: architecture_drift.scan,
    security_drift.DETECTOR: security_drift.scan,
    data_drift.DETECTOR: data_drift.scan,
    operations_drift.DETECTOR: operations_drift.scan,
}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="KoreNet continuous drift detection")
    parser.add_argument("--root", default=str(REPO_ROOT))
    parser.add_argument("--json", dest="json_out")
    parser.add_argument("--only", action="append", choices=sorted(DETECTORS))
    args = parser.parse_args(argv)

    root = Path(args.root).resolve()
    correlation_id = os.environ.get("DRIFT_CORRELATION_ID") or str(uuid.uuid4())
    selected = args.only or sorted(DETECTORS)

    bundle: dict[str, dict] = {}
    failed = False

    for name in selected:
        try:
            report = DETECTORS[name](root)
        except Exception as exc:  # noqa: BLE001 — a crash is drift, not silence
            failed = True
            bundle[name] = {
                "detector": name, "severity": "CRITICAL",
                "eventType": "drift.scan.failed",
                "error": f"{exc.__class__.__name__}: {exc}",
            }
            continue
        baseline = read_baseline(name)
        new, stale = ratchet(report, baseline)
        bundle[name] = evidence(report, new, stale,
                                baseline_present=baseline is not None,
                                correlation_id=correlation_id)
        if baseline is None or new or stale or not report.scan_complete:
            failed = True

    payload = {
        "source": "drift/run_all",
        "eventType": "drift.sweep.completed",
        "correlationId": correlation_id,
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "severity": "HIGH" if failed else "LOW",
        "scanComplete": all(section.get("scanComplete", False) for section in bundle.values()),
        "root": str(root),
        "detectors": bundle,
    }

    if args.json_out:
        out = Path(args.json_out)
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(json.dumps(payload, indent=2), encoding="utf-8", newline="\n")

    for name in selected:
        section = bundle[name]
        if "error" in section:
            print(f"  ERROR  {name}: {section['error']}", file=sys.stderr)
            continue
        status = "OK    " if not (section["new"] or section["stale"]) else "DRIFT "
        if not section["scanComplete"]:
            status = "INCOMPLETE"
        if not section["baselinePresent"]:
            status = "NOBASE"
            print(f"  {status} {name}: missing {baseline_path(name)}", file=sys.stderr)
            continue
        print(f"  {status} {name}: {section['findingCount']} finding(s), "
              f"{section['newCount']} new, {section['staleCount']} stale, "
              f"{section['unparseableCount']} unparseable")
        for key in section["new"]:
            print(f"           NEW   {key}", file=sys.stderr)
        for key in section["stale"]:
            print(f"           STALE {key}", file=sys.stderr)

    return EXIT_DRIFT if failed else EXIT_CLEAN


if __name__ == "__main__":
    raise SystemExit(main())
