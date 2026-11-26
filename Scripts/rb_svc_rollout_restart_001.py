#!/usr/bin/env python3
# W19-COMPLETED truthNote: "status": "COMPLETED" literals migrated per
# W18-BOOL-CLAIMS section10 - local bookkeeping/infra records relabelled
# COMPLETED_LOCAL, unevidenced money-rail claims UNCONFIRMED, and
# records superseded by an in-file NOT_PERFORMED sweep set to
# NOT_PERFORMED. Same-file status consumers updated atomically; labels
# assert local completion or unconfirmed rail state only.

"""
RB-SVC-ROLLOUT-RESTART-001 — governed rollout-restart of allowlisted degraded
services. Closes the BLOCKED_UNSUPPORTED_SERVICE gap in
controlPlane_proposeRestartRunbook for fabric-data / koreid / hummingbird.

Executor env contract (no argv gating): KORENET_RUNBOOK_ID,
KORENET_CORRELATION_ID, KORENET_CONFIRMATION_PHRASE,
KORENET_RUNBOOK_PARAMETERS (JSON).

Parameters:
    serviceId         required — must be in SERVICE_TARGETS
    reason            required — echoed to evidence
    approvedExecution required true to mutate (otherwise dry-run plan)
    dryRun            optional bool

Fail-closed: unknown serviceId, missing reason, phrase mismatch, or PNR
kill-switch armed all refuse. Never touches financial state.
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
import urllib.request
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Tuple

RUNBOOK_ID = "RB-SVC-ROLLOUT-RESTART-001"
EXPECTED_PHRASE = f"CONFIRM RUNBOOK EXECUTION: {RUNBOOK_ID}"
ROLLOUT_TIMEOUT = "300s"
EVIDENCE_SUBDIR = (
    Path("deployments") / "sovereign_evidence" / "svc_rollout_restart" / RUNBOOK_ID
)

# Allowlist — captured from live cluster 2026-10-24. Extend via the runbook spec
# (config/runbooks/RB-SVC-ROLLOUT-RESTART-001.yaml), never ad hoc.
SERVICE_TARGETS: Dict[str, List[Tuple[str, str]]] = {
    "fabric-data": [
        ("korenet", "fabric-data"),
        ("korenet-copilot", "mcp-fabric-proxy"),
    ],
    "koreid": [
        ("default", "koreid"),
        ("korenet", "koreid"),
        ("korenet-copilot", "mcp-koreid"),
    ],
    "hummingbird": [
        ("default", "hummingbird"),
        ("korenet", "hummingbird"),
    ],
}


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def log(msg: str, **extra: Any) -> None:
    print(json.dumps({"runbook": RUNBOOK_ID, "msg": msg, **extra}), flush=True)


def parse_bool(value: Any, default: bool = False) -> bool:
    if isinstance(value, bool):
        return value
    if value is None:
        return default
    return str(value).strip().lower() in {"1", "true", "yes", "y", "on"}


def kubectl(args: List[str], check: bool = True) -> subprocess.CompletedProcess:
    return subprocess.run(
        ["kubectl", *args], check=check, capture_output=True, text=True
    )


def load_context() -> Dict[str, Any]:
    correlation_id = os.environ.get("KORENET_CORRELATION_ID", "").strip()
    phrase = os.environ.get("KORENET_CONFIRMATION_PHRASE", "").strip()
    raw = os.environ.get("KORENET_RUNBOOK_PARAMETERS", "{}")
    try:
        params = json.loads(raw)
        if not isinstance(params, dict):
            raise ValueError("must decode to a JSON object")
    except Exception as exc:
        raise SystemExit(f"FAIL-CLOSED: invalid KORENET_RUNBOOK_PARAMETERS: {exc}")

    if not correlation_id:
        correlation_id = str(params.get("correlationId") or "").strip()
    if not correlation_id:
        raise SystemExit("FAIL-CLOSED: missing correlationId")
    if phrase != EXPECTED_PHRASE:
        raise SystemExit(
            f"FAIL-CLOSED: confirmation phrase required: '{EXPECTED_PHRASE}'"
        )
    return {"correlationId": correlation_id, "params": params}


def pnr_preflight() -> None:
    url = os.environ.get("PNR_PREFLIGHT_URL")
    if os.environ.get("PNR_PREFLIGHT_DISABLED") == "true":
        log("PNR preflight explicitly disabled via PNR_PREFLIGHT_DISABLED=true")
        return
    if not url:
        raise SystemExit(
            "FAIL-CLOSED: PNR_PREFLIGHT_URL unset and PNR_PREFLIGHT_DISABLED != true"
        )
    req = urllib.request.Request(
        f"{url}/api/v1/pnr/go-live/status", headers={"Accept": "application/json"}
    )
    token = os.environ.get("PNR_PREFLIGHT_TOKEN")
    if token:
        req.add_header("Authorization", f"Bearer {token}")
    with urllib.request.urlopen(req, timeout=15) as r:  # noqa: S310
        body = json.loads(r.read().decode())
    state = str(body.get("state", body.get("State", ""))).lower()
    if bool(body.get("killSwitchArmed", body.get("KillSwitchArmed", False))):
        raise SystemExit("FAIL-CLOSED: PNR kill-switch armed — refusing restart")
    if state not in ("armed", "1"):
        raise SystemExit(f"FAIL-CLOSED: PNR not Armed (state={state})")
    log("PNR preflight passed")


def main() -> int:
    ctx = load_context()
    params = ctx["params"]
    repo_root = Path(
        os.environ.get("REPO_ROOT", Path(__file__).resolve().parents[1])
    ).resolve()

    service_id = str(params.get("serviceId") or "").strip()
    reason = str(params.get("reason") or "").strip()
    if not service_id:
        raise SystemExit("FAIL-CLOSED: parameters.serviceId required")
    if not reason:
        raise SystemExit("FAIL-CLOSED: parameters.reason required")
    if service_id not in SERVICE_TARGETS:
        raise SystemExit(
            f"FAIL-CLOSED: serviceId '{service_id}' not in allowlist "
            f"{sorted(SERVICE_TARGETS)} — register a dedicated runbook or extend the spec"
        )

    targets = SERVICE_TARGETS[service_id]
    pnr_preflight()

    approved = parse_bool(params.get("approvedExecution"))
    dry_run = parse_bool(params.get("dryRun"), default=not approved)

    if dry_run or not approved:
        log(
            "DRY-RUN: would restart",
            serviceId=service_id,
            reason=reason,
            targets=[f"{ns}/{d}" for ns, d in targets],
        )
        return 0

    # Only restart deployments that actually exist (drift-safe).
    restarted: List[str] = []
    for ns, dep in targets:
        exists = (
            kubectl(
                ["get", "deployment", dep, "-n", ns, "-o", "name"], check=False
            ).returncode
            == 0
        )
        if not exists:
            log(f"skip {ns}/{dep} — deployment not found")
            continue
        kubectl(["rollout", "restart", f"deployment/{dep}", "-n", ns], check=False)
        restarted.append(f"{ns}/{dep}")

    failures: List[str] = []
    for target in restarted:
        ns, dep = target.split("/", 1)
        cp = kubectl(
            [
                "rollout",
                "status",
                f"deployment/{dep}",
                "-n",
                ns,
                f"--timeout={ROLLOUT_TIMEOUT}",
            ],
            check=False,
        )
        if cp.returncode != 0:
            failures.append(target)

    evidence_base = os.environ.get("KORENET_SOVEREIGN_EVIDENCE_DIR", "").strip()
    evidence_root = (
        Path(evidence_base) / "svc_rollout_restart" / RUNBOOK_ID
        if evidence_base
        else repo_root / EVIDENCE_SUBDIR
    )
    evidence_root.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    payload = {
        "runbookId": RUNBOOK_ID,
        "correlationId": ctx["correlationId"],
        "timestamp": utc_now_iso(),
        "status": "COMPLETED_LOCAL" if not failures else "FAILED",
        "serviceId": service_id,
        "reason": reason,
        "restarted": restarted,
        "rolloutFailures": failures,
        "movesMoney": False,
    }
    (evidence_root / f"execution_summary_{stamp}.json").write_text(
        json.dumps(payload, indent=2), encoding="utf-8"
    )
    print(json.dumps(payload, ensure_ascii=False))
    return 0 if not failures else 2


if __name__ == "__main__":
    sys.exit(main())
