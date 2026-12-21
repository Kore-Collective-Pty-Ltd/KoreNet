#!/usr/bin/env python3
"""RB-MASTER-SOVEREIGN-FULL-STACK-V1-ARMABLE — go-live arm-readiness rehearsal.

READ-ONLY, fail-closed. This is the master-sovereign go-live analogue of
``sentinel_arm_readiness.py``: it unifies EVERY gate in the ARMABLE runbook's
``armingGateSequence`` into one audited PASS / FAIL / UNVERIFIED verdict.

SHADOW MODE ONLY. This tool:
  * NEVER arms, executes, or flips ``executeMode`` (it dispatches nothing).
  * mints NO approval envelope and creates NO signature (holds no keys).
  * only READS existing governance artifacts + (optionally) live PNR status.

Fail-closed: any gate that cannot be POSITIVELY verified counts as NOT-READY.

Gates (mirror docs/runbooks/RB-MASTER-SOVEREIGN-FULL-STACK-V1-ARMABLE.yaml →
armingGateSequence):
  1. golive-readiness  — golive_readiness_check.py exits 0 (control planes + PNR)
  2. pnr-preflight     — PNR state == Armed AND killSwitchArmed == false (live GET)
  3. quorum            — distinct Ed25519 signers >= quorumSize (verify_quorum.py)
  4. witness-roles     — required roles (gbcc-chair + sentinel-witness + scribe)
                         all signed the decision log
  5. shadow-evidence   — a SHADOW_RUN_EVIDENCE artifact exists and parses
  6. policy-parse      — the runbook ships armed:false / failClosed:true /
                         executeMode:false / mode:shadowMode
  7. kill-switch       — PNR kill-switch not armed (derived from the PNR read)
  8. confirmation-phrase — exact phrase is known (informational; never typed here)
  9. executor-dispatch — SHADOW ONLY (simulated; never performed)

Exit code: 0 if READY (all blocking gates PASS), 2 if NOT-READY. The tool arms
nothing regardless of the verdict.
"""

from __future__ import annotations

import argparse
import glob
import json
import os
import subprocess
import sys
import urllib.error
import urllib.request
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

RUNBOOK_ID = "RB-MASTER-SOVEREIGN-FULL-STACK-V1-ARMABLE"
CONFIRMATION_PHRASE = f"CONFIRM RUNBOOK EXECUTION: {RUNBOOK_ID}"
REQUIRED_WITNESS_ROLES = {"gbcc-chair", "sentinel-witness", "scribe"}

REPO_ROOT = Path(__file__).resolve().parents[3]
TOOLS_DIR = REPO_ROOT / "docs" / "runbooks" / "tools"
REG_DIR = REPO_ROOT / "docs" / "runbooks" / "registration"
EVIDENCE_DIR = REPO_ROOT / "docs" / "runbooks" / "evidence"

VERIFY_TOOL = TOOLS_DIR / "verify_quorum.py"
READINESS_TOOL = TOOLS_DIR / "golive_readiness_check.py"
RUNBOOK_YAML = (
    REPO_ROOT / "docs" / "runbooks" / "RB-MASTER-SOVEREIGN-FULL-STACK-V1-ARMABLE.yaml"
)
CONTROL_PLANE_REGISTRY = (
    REPO_ROOT / "KoreNet.API" / "Fleet" / "fleet-sovereign-control-planes.json"
)

# The go-live arming quorum of record. Configurable via --quorum-file.
DEFAULT_QUORUM_FILE = REG_DIR / "QUORUM_REQUEST_RB-MASTER-SOVEREIGN-ARMED-V1.json"
# Witness decision log (may not exist yet -> UNVERIFIED, fail-closed).
DEFAULT_WITNESS_FILE = (
    REG_DIR / "WITNESS_DECISION_LOG_RB-MASTER-SOVEREIGN-ARMED-V1.json"
)
# Shadow-run evidence for the full-stack go-live sequence.
SHADOW_EVIDENCE_GLOB = "SHADOW_RUN_EVIDENCE_RB-MASTER-SOVEREIGN-FULL-STACK-V1*.json"


def _utcnow() -> str:
    return datetime.now(timezone.utc).isoformat()


def _load_json(path: Path) -> Optional[Dict[str, Any]]:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:  # noqa: BLE001 - unreadable artifact is fail-closed
        return None


def _status_word(value: Optional[bool]) -> str:
    if value is True:
        return "PASS"
    if value is False:
        return "FAIL"
    return "UNVERIFIED"


def _run_verify(
    path: Path, sigs_dir: Optional[Path]
) -> Tuple[Optional[bool], Optional[int], Optional[int], str]:
    """Invoke the read-only verify_quorum.py. Returns (obtained, distinct, required, detail)."""
    if not path.exists():
        return (None, None, None, f"missing artifact: {path.name}")
    if not VERIFY_TOOL.exists():
        return (None, None, None, f"verify tool missing: {VERIFY_TOOL}")
    cmd = [sys.executable, str(VERIFY_TOOL), str(path)]
    if sigs_dir is not None:
        cmd.append(str(sigs_dir))
    try:
        proc = subprocess.run(cmd, capture_output=True, text=True, timeout=90)
    except Exception as exc:  # noqa: BLE001 - fail-closed on any verifier error
        return (None, None, None, f"verifier error: {exc}")
    distinct = required = None
    for line in f"{proc.stdout}\n{proc.stderr}".splitlines():
        s = line.strip()
        if s.startswith("distinct VERIFIED signers"):
            try:
                n, m = s.split("=", 1)[1].split("/")
                distinct, required = int(n.strip()), int(m.strip())
            except Exception:  # noqa: BLE001
                pass
    return (proc.returncode == 0, distinct, required, f"exit={proc.returncode}")


def _run_golive_readiness() -> Tuple[Optional[bool], str]:
    """Invoke the read-only golive_readiness_check.py. Returns (exit0, detail)."""
    if not READINESS_TOOL.exists():
        return (None, f"readiness tool missing: {READINESS_TOOL.name}")
    cmd = [
        sys.executable,
        str(READINESS_TOOL),
        "--registry",
        str(CONTROL_PLANE_REGISTRY),
    ]
    try:
        proc = subprocess.run(cmd, capture_output=True, text=True, timeout=180)
    except Exception as exc:  # noqa: BLE001
        return (None, f"readiness run error: {exc}")
    summary = ""
    for line in proc.stdout.splitlines():
        if line.startswith("Control planes:") or line.startswith("PNR preflight:"):
            summary += ("; " if summary else "") + line.strip()
    return (proc.returncode == 0, f"exit={proc.returncode} {summary}".strip())


def _check_witness_roles(witness_file: Path) -> Tuple[Optional[bool], str]:
    if not witness_file.exists():
        return (None, f"witness log absent: {witness_file.name} (fail-closed)")
    doc = _load_json(witness_file)
    if not doc:
        return (None, f"missing/unparseable: {witness_file.name}")
    role_by_id = {
        s.get("signerId"): s.get("role") for s in doc.get("authorizedSigners", [])
    }
    signed_ids = {s.get("signerId") for s in doc.get("signatures", [])}
    signed_roles = {role_by_id.get(i) for i in signed_ids if role_by_id.get(i)}
    missing = REQUIRED_WITNESS_ROLES - signed_roles
    detail = f"signedRoles={sorted(r for r in signed_roles if r)}"
    if missing:
        detail += f" MISSING={sorted(missing)}"
    return (not missing, detail)


def _check_shadow_evidence() -> Tuple[Optional[bool], str]:
    matches = sorted(glob.glob(str(EVIDENCE_DIR / SHADOW_EVIDENCE_GLOB)))
    if not matches:
        return (None, "no SHADOW_RUN_EVIDENCE artifact found (fail-closed)")
    latest = Path(matches[-1])
    doc = _load_json(latest)
    if not doc:
        return (False, f"shadow evidence unparseable: {latest.name}")
    return (True, f"present: {latest.name}")


def _check_pnr(
    url: Optional[str], token: Optional[str]
) -> Tuple[Optional[bool], str, Dict[str, Any]]:
    """Live read-only PNR go-live status check. None => UNVERIFIED (fail-closed)."""
    if not url:
        return (None, "PNR_PREFLIGHT_URL not set -- cannot verify (fail-closed)", {})
    endpoint = url.rstrip("/") + "/api/v1/pnr/go-live/status"
    headers = {"Authorization": f"Bearer {token}"} if token else {}
    try:
        req = urllib.request.Request(endpoint, headers=headers)
        with urllib.request.urlopen(
            req, timeout=10
        ) as resp:  # noqa: S310 - controlled URL
            data = json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        return (None, f"PNR HTTP {exc.code} (token missing/invalid?) -- UNVERIFIED", {})
    except Exception as exc:  # noqa: BLE001
        return (None, f"PNR unreachable: {exc} -- UNVERIFIED", {})
    state = data.get("state")
    ksw = data.get("killSwitchArmed")
    armed = (state == 1) or (str(state).strip().lower() == "armed")
    ok = bool(armed) and (ksw is False)
    detail = f"state={state} armed={armed} killSwitchArmed={ksw}"
    return (ok, detail, {"state": state, "armed": armed, "killSwitchArmed": ksw})


def _deep_find(obj: Any, key: str) -> List[Any]:
    """Collect all values for a key anywhere in a nested dict/list structure."""
    found: List[Any] = []
    if isinstance(obj, dict):
        for k, v in obj.items():
            if k == key:
                found.append(v)
            found.extend(_deep_find(v, key))
    elif isinstance(obj, list):
        for item in obj:
            found.extend(_deep_find(item, key))
    return found


def _check_policy() -> Tuple[Optional[bool], str]:
    """The runbook must ship fail-closed, unarmed, execute-gated, shadow mode."""
    if not RUNBOOK_YAML.exists():
        return (None, f"runbook yaml missing: {RUNBOOK_YAML.name}")
    try:
        import yaml  # type: ignore
    except Exception:  # noqa: BLE001
        return (None, "PyYAML not available -- cannot parse contract (fail-closed)")
    try:
        spec = yaml.safe_load(RUNBOOK_YAML.read_text(encoding="utf-8"))
    except Exception as exc:  # noqa: BLE001
        return (None, f"yaml parse error: {exc}")
    # armed must be false EVERYWHERE it appears; failClosed true must appear;
    # executeMode false and mode shadowMode at the spec level.
    armed_vals = _deep_find(spec, "armed")
    ships_unarmed = bool(armed_vals) and all(v is False for v in armed_vals)
    fail_closed = any(v is True for v in _deep_find(spec, "failClosed"))
    execute_vals = _deep_find(spec, "executeMode")
    execute_ok = bool(execute_vals) and all(v is False for v in execute_vals)
    mode_ok = "shadowMode" in [str(m) for m in _deep_find(spec, "mode")]
    ok = ships_unarmed and fail_closed and execute_ok and mode_ok
    detail = (
        f"armed(all)={armed_vals} failClosed={fail_closed} "
        f"executeMode(all)={execute_vals} shadowMode={mode_ok}"
    )
    return (ok, detail)


def run_rehearsal(
    pnr_url: Optional[str],
    pnr_token: Optional[str],
    quorum_file: Path,
    witness_file: Path,
) -> Dict[str, Any]:
    correlation_id = str(uuid.uuid4())
    gates: List[Dict[str, Any]] = []

    gl_ok, gl_detail = _run_golive_readiness()
    gates.append(
        {"id": "golive-readiness", "status": _status_word(gl_ok), "detail": gl_detail}
    )

    pnr_ok, pnr_detail, pnr_raw = _check_pnr(pnr_url, pnr_token)
    gates.append(
        {"id": "pnr-preflight", "status": _status_word(pnr_ok), "detail": pnr_detail}
    )

    q_ok, q_d, q_r, q_detail = _run_verify(quorum_file, quorum_file.parent)
    gates.append(
        {
            "id": "quorum",
            "status": _status_word(q_ok),
            "detail": f"distinctVerified={q_d} required={q_r} {q_detail}",
        }
    )

    w_ok, w_detail = _check_witness_roles(witness_file)
    gates.append(
        {"id": "witness-roles", "status": _status_word(w_ok), "detail": w_detail}
    )

    se_ok, se_detail = _check_shadow_evidence()
    gates.append(
        {"id": "shadow-evidence", "status": _status_word(se_ok), "detail": se_detail}
    )

    pol_ok, pol_detail = _check_policy()
    gates.append(
        {"id": "policy-parse", "status": _status_word(pol_ok), "detail": pol_detail}
    )

    if pnr_raw:
        ks_ok: Optional[bool] = pnr_raw.get("killSwitchArmed") is False
        ks_detail = f"killSwitchArmed={pnr_raw.get('killSwitchArmed')}"
    else:
        ks_ok = None
        ks_detail = "kill-switch state unverified (PNR unread) -- fail-closed"
    gates.append(
        {"id": "kill-switch", "status": _status_word(ks_ok), "detail": ks_detail}
    )

    gates.append(
        {
            "id": "confirmation-phrase",
            "status": "INFO",
            "detail": f"exact phrase required at execute time: {CONFIRMATION_PHRASE!r} (never typed by this tool)",
        }
    )
    gates.append(
        {
            "id": "executor-dispatch",
            "status": "SHADOW",
            "detail": "SIMULATED ONLY -- no arm dispatched; no envelope minted; no signature created.",
        }
    )

    blocking = [g for g in gates if g["status"] not in ("PASS", "INFO", "SHADOW")]
    ready = len(blocking) == 0
    verdict = "READY" if ready else "NOT_READY"

    return {
        "eventType": "master.sovereign.golive.readiness.rehearsal",
        "causationId": RUNBOOK_ID,
        "correlationId": correlation_id,
        "timestampUtc": _utcnow(),
        "runbookId": RUNBOOK_ID,
        "mode": "SHADOW",
        "shadowMode": True,
        "armed": False,
        "executeMode": False,
        "armPerformed": False,
        "failClosed": True,
        "armReadiness": verdict,
        "blockingGates": [g["id"] for g in blocking],
        "gates": gates,
        "shadowSimulation": {
            "wouldTransition": "REGISTERED_READY_FOR_SHADOW -> ARMED (human, out-of-band, gated)",
            "requiresHumanExecuteModeFlip": True,
            "requiresFreshRs256ApprovalEnvelope": True,
            "requiresConfirmationPhrase": CONFIRMATION_PHRASE,
            "note": "This rehearsal issued nothing. Real arming is a human, out-of-band, gated action.",
        },
    }


def main() -> int:
    parser = argparse.ArgumentParser(
        description="RB-MASTER-SOVEREIGN-FULL-STACK-V1-ARMABLE go-live arm-readiness rehearsal (read-only)."
    )
    parser.add_argument(
        "--pnr-url",
        default=os.environ.get("PNR_PREFLIGHT_URL"),
        help="PNR go-live status base URL (default: env PNR_PREFLIGHT_URL).",
    )
    parser.add_argument(
        "--pnr-token-env",
        default="PNR_PREFLIGHT_TOKEN",
        help="Env var name holding the PNR bearer token (default: PNR_PREFLIGHT_TOKEN).",
    )
    parser.add_argument(
        "--quorum-file",
        default=str(DEFAULT_QUORUM_FILE),
        help="GO-LIVE arming quorum request JSON.",
    )
    parser.add_argument(
        "--witness-file",
        default=str(DEFAULT_WITNESS_FILE),
        help="Witness decision log JSON (absent => UNVERIFIED, fail-closed).",
    )
    parser.add_argument(
        "--emit-evidence",
        metavar="PATH",
        help="Optional path to write the shadow-run evidence JSON.",
    )
    parser.add_argument(
        "--json", action="store_true", help="Print only the evidence JSON."
    )
    args = parser.parse_args()

    pnr_token = os.environ.get(args.pnr_token_env)
    evidence = run_rehearsal(
        args.pnr_url, pnr_token, Path(args.quorum_file), Path(args.witness_file)
    )

    if args.json:
        print(json.dumps(evidence, indent=2))
    else:
        print(
            "RB-MASTER-SOVEREIGN-FULL-STACK-V1-ARMABLE GO-LIVE ARM-READINESS (read-only, fail-closed)"
        )
        print(f"  correlationId = {evidence['correlationId']}")
        print(f"  timestampUtc  = {evidence['timestampUtc']}")
        print("")
        for g in evidence["gates"]:
            print(f"  [{g['status']:>10}] {g['id']:<22} {g['detail']}")
        print("")
        print(f"  ARM READINESS = {evidence['armReadiness']}")
        if evidence["blockingGates"]:
            print(f"  BLOCKING      = {evidence['blockingGates']}")
        print("  This tool armed nothing, signed nothing, and dispatched nothing.")

    if args.emit_evidence:
        out = Path(args.emit_evidence)
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(json.dumps(evidence, indent=2), encoding="utf-8")
        print(f"\n  evidence written: {out}")

    return 0 if evidence["armReadiness"] == "READY" else 2


if __name__ == "__main__":
    raise SystemExit(main())
