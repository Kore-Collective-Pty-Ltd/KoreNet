#!/usr/bin/env python3
from __future__ import annotations

import hashlib
import json
import re
import argparse
import sys
from pathlib import Path
from typing import Any

DIGEST = re.compile(r"^[^\s@]+@sha256:[a-f0-9]{64}$")


def validate_runtime_snapshot(snapshot: dict[str, Any]) -> dict[str, Any]:
    required = ("correlationId", "causationId", "capturedAtUtc", "pnr", "services")
    if any(key not in snapshot for key in required) or not isinstance(snapshot["services"], list):
        raise ValueError("runtime snapshot contract is incomplete")
    findings: list[str] = []
    pnr = snapshot["pnr"]
    if not isinstance(pnr, dict) or pnr.get("state") != "Armed": findings.append("PNR_NOT_ARMED")
    if isinstance(pnr, dict) and pnr.get("killSwitchArmed") is not False: findings.append("KILL_SWITCH_NOT_CLEAR")
    for service in sorted(snapshot["services"], key=lambda item: str(item.get("name", ""))):
        name = str(service.get("name", "<unnamed>"))
        if service.get("ready") is not True: findings.append(f"SERVICE_NOT_READY:{name}")
        if not DIGEST.fullmatch(str(service.get("image", ""))): findings.append(f"IMAGE_NOT_DIGEST_PINNED:{name}")
        env = service.get("environment", {})
        if isinstance(env, dict) and str(env.get("PNR_PREFLIGHT_DISABLED", "")).lower() == "true":
            findings.append(f"PNR_BYPASS_ENABLED:{name}")
        if service.get("evidenceFresh") is not True: findings.append(f"EVIDENCE_STALE:{name}")
    findings.sort()
    claim = {
        "schemaVersion": 1,
        "eventType": "runtime.controls.validated",
        "correlationId": snapshot["correlationId"],
        "causationId": snapshot["causationId"],
        "capturedAtUtc": snapshot["capturedAtUtc"],
        "passed": not findings,
        "findings": findings,
    }
    proof = hashlib.sha256(json.dumps(claim, sort_keys=True, separators=(",", ":")).encode()).hexdigest()
    return {**claim, "proofSha256": proof}


def main() -> int:
    parser = argparse.ArgumentParser(description="Validate a read-only KoreNet runtime control snapshot")
    parser.add_argument("--input", type=Path, help="Snapshot JSON file; stdin is used when omitted")
    parser.add_argument("--output", type=Path, help="Optional result JSON file")
    args = parser.parse_args()
    try:
        raw = args.input.read_text(encoding="utf-8") if args.input else sys.stdin.read()
        snapshot = json.loads(raw)
        if not isinstance(snapshot, dict):
            raise ValueError("runtime snapshot must be a JSON object")
        result = validate_runtime_snapshot(snapshot)
        serialized = json.dumps(result, sort_keys=True, separators=(",", ":")) + "\n"
        if args.output:
            args.output.write_text(serialized, encoding="utf-8")
        else:
            sys.stdout.write(serialized)
        return 0 if result["passed"] else 2
    except (OSError, UnicodeError, json.JSONDecodeError, ValueError) as error:
        print(f"RUNTIME CONTROL VALIDATION FAILED: {error}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())