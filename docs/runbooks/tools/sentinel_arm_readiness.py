#!/usr/bin/env python3
"""RB-SENTINEL-ARM-001 — shadow arm-readiness rehearsal (READ-ONLY, fail-closed).

MACHINE LAW compliant. This tool operates in SHADOW MODE ONLY:

  * It NEVER calls ``PUT /sentinel/arm`` (or any arm endpoint).
  * It mints NO approval envelope and creates NO signatures.
  * It performs NO execution and flips NO ``executeMode`` toggle.
  * It only READS existing governance artifacts + (optionally) the PNR
    go-live status, verifies every gate in the runbook's
    ``armingGateSequence``, and emits an audited PASS / FAIL arm-readiness
    verdict plus a shadow simulation of what an arm WOULD dispatch.

Fail-closed: any gate that cannot be positively verified counts as NOT-READY.

Gates (mirrors docs/runbooks/RB-SENTINEL-ARM-001.yaml → armingGateSequence):
  1. shadow-rehearsal-attestation  — ATTESTATION_SIGN_REQUEST quorum obtained
  2. policy-parse                  — runbook armed contract ships fail-closed / unarmed
  3. pnr-preflight                 — PNR state == Armed AND killSwitchArmed == false (live GET)
  4. quorum                        — distinct Ed25519 signers >= quorumSize
  5. witness-roles                 — required witness roles all signed the decision log
  6. kill-switch                   — local/PNR kill-switch not armed
  7. confirmation-phrase           — exact phrase is known (informational; never typed here)
  8. executor-dispatch             — SHADOW ONLY (simulated; never performed)

Exit code: 0 if READY (all gates PASS), 2 if NOT-READY. The tool arms nothing
regardless of the verdict.
"""

from __future__ import annotations

import argparse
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

RUNBOOK_ID = "RB-SENTINEL-ARM-001"
CONFIRMATION_PHRASE = f"CONFIRM RUNBOOK EXECUTION: {RUNBOOK_ID}"
REQUIRED_WITNESS_ROLES = {"gbcc-chair", "sentinel-witness", "scribe"}

REPO_ROOT = Path(__file__).resolve().parents[3]
REG_DIR = REPO_ROOT / "docs" / "runbooks" / "registration"
VERIFY_TOOL = REPO_ROOT / "docs" / "runbooks" / "tools" / "verify_quorum.py"
RUNBOOK_YAML = REPO_ROOT / "docs" / "runbooks" / "RB-SENTINEL-ARM-001.yaml"

QUORUM_FILE = REG_DIR / "QUORUM_REQUEST_RB-SENTINEL-ARM-001.json"
WITNESS_FILE = REG_DIR / "WITNESS_DECISION_LOG_RB-SENTINEL-ARM-001.json"
ATTESTATION_FILE = REG_DIR / "ATTESTATION_SIGN_REQUEST_RB-SENTINEL-ARM-001.json"


def _utcnow() -> str:
    return datetime.now(timezone.utc).isoformat()


def _load_json(path: Path) -> Optional[Dict[str, Any]]:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return None


def _run_verify(
    path: Path, sigs_dir: Optional[Path]
) -> Tuple[bool, Optional[int], Optional[int], str]:
    """Invoke the read-only verify_quorum.py. Returns (obtained, distinct, required, detail)."""
    if not path.exists():
        return (False, None, None, f"missing artifact: {path.name}")
    if not VERIFY_TOOL.exists():
        return (False, None, None, f"verify tool missing: {VERIFY_TOOL}")
    cmd = [sys.executable, str(VERIFY_TOOL), str(path)]
    if sigs_dir is not None:
        cmd.append(str(sigs_dir))
    try:
        proc = subprocess.run(cmd, capture_output=True, text=True, timeout=90)
    except Exception as exc:  # noqa: BLE001 - fail-closed on any verifier error
        return (False, None, None, f"verifier error: {exc}")
    out = f"{proc.stdout}\n{proc.stderr}"
    distinct = required = None
    for line in out.splitlines():
        s = line.strip()
        if s.startswith("distinct VERIFIED signers"):
            try:
                n, m = s.split("=", 1)[1].split("/")
                distinct, required = int(n.strip()), int(m.strip())
            except Exception:
                pass
    # verify_quorum.py exits 0 only when quorum is cryptographically obtained.
    return (proc.returncode == 0, distinct, required, f"exit={proc.returncode}")


def _check_witness_roles() -> Tuple[bool, str]:
    doc = _load_json(WITNESS_FILE)
    if not doc:
        return (False, f"missing/unparseable: {WITNESS_FILE.name}")
    role_by_id = {
        s.get("signerId"): s.get("role") for s in doc.get("authorizedSigners", [])
    }
    signed_ids = {s.get("signerId") for s in doc.get("signatures", [])}
    signed_roles = {role_by_id.get(i) for i in signed_ids if role_by_id.get(i)}
    missing = REQUIRED_WITNESS_ROLES - signed_roles
    ok = not missing
    detail = f"signedRoles={sorted(r for r in signed_roles if r)}"
    if missing:
        detail += f" MISSING={sorted(missing)}"
    return (ok, detail)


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


def _check_policy() -> Tuple[Optional[bool], str]:
    """The runbook armed contract must ship fail-closed and unarmed."""
    if not RUNBOOK_YAML.exists():
        return (None, f"runbook yaml missing: {RUNBOOK_YAML.name}")
    try:
        import yaml  # type: ignore
    except Exception:
        return (
            None,
            "PyYAML not available — cannot parse armed contract (fail-closed)",
        )
    try:
        spec = yaml.safe_load(RUNBOOK_YAML.read_text(encoding="utf-8"))
    except Exception as exc:  # noqa: BLE001
        return (None, f"yaml parse error: {exc}")
    contract = (spec or {}).get("armedContract", {}) or {}
    ships_unarmed = contract.get("armed") is False
    fail_closed = contract.get("failClosed") is True
    execute_gated = str(contract.get("executeMode")).lower() == "gated"
    ok = ships_unarmed and fail_closed and execute_gated
    detail = (
        f"armed={contract.get('armed')} failClosed={contract.get('failClosed')} "
        f"executeMode={contract.get('executeMode')} proposeOnly={spec.get('proposeOnly')}"
    )
    return (ok, detail)


def _status_word(value: Optional[bool]) -> str:
    if value is True:
        return "PASS"
    if value is False:
        return "FAIL"
    return "UNVERIFIED"


def run_rehearsal(pnr_url: Optional[str], pnr_token: Optional[str]) -> Dict[str, Any]:
    correlation_id = str(uuid.uuid4())
    gates: List[Dict[str, Any]] = []

    att_ok, att_d, att_r, att_detail = _run_verify(
        ATTESTATION_FILE, ATTESTATION_FILE.parent
    )
    gates.append(
        {
            "id": "shadow-rehearsal-attestation",
            "status": _status_word(att_ok),
            "detail": f"attestation quorum obtained={att_ok} ({att_d}/{att_r}) {att_detail}",
        }
    )

    pol_ok, pol_detail = _check_policy()
    gates.append(
        {"id": "policy-parse", "status": _status_word(pol_ok), "detail": pol_detail}
    )

    pnr_ok, pnr_detail, pnr_raw = _check_pnr(pnr_url, pnr_token)
    gates.append(
        {"id": "pnr-preflight", "status": _status_word(pnr_ok), "detail": pnr_detail}
    )

    q_ok, q_d, q_r, q_detail = _run_verify(QUORUM_FILE, QUORUM_FILE.parent)
    gates.append(
        {
            "id": "quorum",
            "status": _status_word(q_ok),
            "detail": f"distinctVerified={q_d} required={q_r} {q_detail}",
        }
    )

    w_ok, w_detail = _check_witness_roles()
    gates.append(
        {"id": "witness-roles", "status": _status_word(w_ok), "detail": w_detail}
    )

    # kill-switch gate is derived from the PNR read (killSwitchArmed must be false).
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
            "detail": "SIMULATED ONLY -- no PUT /sentinel/arm issued; no envelope minted; no signature created.",
        }
    )

    blocking = [g for g in gates if g["status"] not in ("PASS", "INFO", "SHADOW")]
    ready = len(blocking) == 0
    verdict = "READY" if ready else "NOT_READY"

    return {
        "eventType": "sentinel.arm.readiness.rehearsal",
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
            "wouldDispatch": "PUT /sentinel/arm (arming-control-plane, korenetprod)",
            "requiredHeadersAtExecute": [
                "authorization (sovereign Bearer)",
                "x-lick-signature",
            ],
            "requiresHumanExecuteModeFlip": True,
            "requiresFreshRs256ApprovalEnvelope": True,
            "note": "This rehearsal issued nothing. Real arming is a human, out-of-band, gated action.",
        },
    }


def main() -> int:
    parser = argparse.ArgumentParser(
        description="RB-SENTINEL-ARM-001 shadow arm-readiness rehearsal (read-only)."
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
        "--emit-evidence",
        metavar="PATH",
        help="Optional path to write the shadow-run evidence JSON.",
    )
    parser.add_argument(
        "--json", action="store_true", help="Print only the evidence JSON."
    )
    args = parser.parse_args()

    pnr_token = os.environ.get(args.pnr_token_env)
    evidence = run_rehearsal(args.pnr_url, pnr_token)

    if args.json:
        print(json.dumps(evidence, indent=2))
    else:
        print(
            f"RB-SENTINEL-ARM-001 SHADOW ARM-READINESS REHEARSAL (read-only, fail-closed)"
        )
        print(f"  correlationId = {evidence['correlationId']}")
        print(f"  timestampUtc  = {evidence['timestampUtc']}")
        print("")
        for g in evidence["gates"]:
            print(f"  [{g['status']:>10}] {g['id']:<28} {g['detail']}")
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
