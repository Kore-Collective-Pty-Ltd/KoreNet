#!/usr/bin/env python3
"""Deutsche Approved Pack Orchestration.

Runbook: RB-DEUTSCHE-APPROVED-PACK-001
Confirmation: CONFIRM RUNBOOK EXECUTION: RB-DEUTSCHE-APPROVED-PACK-001
Spec: config/runbooks/rb-deutsche-approved-pack-001.yaml

Phases (spec order):
  preflight  — exact confirmation phrase, approval ticket present, PNR
               kill-switch clear (spec: pnr_kill_switch_clear)
  execute    — POST /api/v1/packs/deutsche/approved/execute to generate and
               publish the approved pack. Skipped when parameters.dryRun is
               true. Default posture is DRY-RUN: the pack is only published
               when parameters.dryRun === false.
  postflight — emits pack_manifest, evidence_bundle, settlement_finality_sitrep
               evidence artifacts (LICK-signed when the key is configured).

This runbook generates/publishes an approved pack; it never moves money and
never fabricates finality — the settlement_finality_sitrep reflects the API
response verbatim and is emitted as DRY_RUN/SUBMITTED/FAILED honestly.
"""
from __future__ import annotations

import hashlib
import hmac as hmac_mod
import json
import os
import sys
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, Optional
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

REPO_ROOT = Path(__file__).resolve().parents[1]

RUNBOOK_ID = "RB-DEUTSCHE-APPROVED-PACK-001"
CONFIRMATION_PHRASE = f"CONFIRM RUNBOOK EXECUTION: {RUNBOOK_ID}"
SPEC_PATH = "config/runbooks/rb-deutsche-approved-pack-001.yaml"
EXECUTE_ENDPOINT = "/api/v1/packs/deutsche/approved/execute"

EVIDENCE_DIR = (
    REPO_ROOT / "deployments" / "sovereign_evidence" / "deutsche_approved_pack"
)

PNR_PREFLIGHT_URL = os.environ.get("PNR_PREFLIGHT_URL", "https://pnr.korenet.cloud")
API_BASE = os.environ.get("KORENET_API_URL", "https://api.korenet.cloud").rstrip("/")

LICK_HMAC_KEY = os.environ.get("LICK__HmacKey", os.environ.get("KORE_LICK_HMAC_KEY", ""))


class RunbookGateError(RuntimeError):
    pass


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _runbook_parameters() -> Dict[str, Any]:
    raw = os.environ.get("KORENET_RUNBOOK_PARAMETERS", "").strip()
    if not raw:
        return {}
    try:
        parsed = json.loads(raw)
        return parsed if isinstance(parsed, dict) else {}
    except (json.JSONDecodeError, TypeError):
        return {}


def _lick_sign(payload: Dict[str, Any]) -> str:
    if not LICK_HMAC_KEY:
        return "UNSIGNED-NO-LICK-KEY"
    canonical = json.dumps(payload, separators=(",", ":"), sort_keys=True).encode()
    return hmac_mod.new(LICK_HMAC_KEY.encode(), canonical, hashlib.sha256).hexdigest()


def write_evidence(name: str, payload: Dict[str, Any]) -> Path:
    EVIDENCE_DIR.mkdir(parents=True, exist_ok=True)
    payload = dict(payload)
    payload.setdefault("runbookId", RUNBOOK_ID)
    payload["lickSignature"] = _lick_sign(payload)
    out = EVIDENCE_DIR / f"{name}.json"
    out.write_text(json.dumps(payload, indent=2, default=str), encoding="utf-8")
    return out


def gate_pnr_kill_switch() -> None:
    """Spec preflight: pnr_kill_switch_clear. Fail-closed on unreachable PNR —
    we cannot prove the kill-switch is clear without a live status."""
    if os.environ.get("PNR_PREFLIGHT_DISABLED", "").lower() == "true":
        raise RunbookGateError(
            "PNR_PREFLIGHT_DISABLED=true cannot prove pnr_kill_switch_clear — refused"
        )
    headers: Dict[str, str] = {}
    token = os.environ.get("PNR_PREFLIGHT_TOKEN", "") or os.environ.get("SENTINEL_BEARER", "")
    if token:
        headers["Authorization"] = f"Bearer {token}"
    try:
        req = Request(
            f"{PNR_PREFLIGHT_URL.rstrip('/')}/api/v1/pnr/go-live/status",
            headers=headers,
            method="GET",
        )
        with urlopen(req, timeout=15) as resp:
            data = json.loads(resp.read())
        if data.get("killSwitchArmed"):
            raise RunbookGateError("PNR killSwitch is ARMED — execution blocked")
    except HTTPError as exc:
        raise RunbookGateError(f"PNR status HTTP {exc.code}") from exc
    except URLError as exc:
        raise RunbookGateError(f"PNR status unreachable: {exc}") from exc
    print("  OK pnr_kill_switch_clear")


def _jwt_token() -> Optional[str]:
    for name in ("SENTINEL_BEARER", "KORENET_PROD_TOKEN", "KORENET_JWT_TOKEN", "JWT_BEARER"):
        raw = os.environ.get(name, "").strip()
        if raw:
            return raw.removeprefix("Bearer ").strip()
    return None


def execute_pack(params: Dict[str, Any], correlation_id: str, dry_run: bool) -> Dict[str, Any]:
    payload = {
        "runbookId": RUNBOOK_ID,
        "approvalTicket": params["approvalTicket"],
        "packReference": params["packReference"],
        "correlationId": correlation_id,
        "requestedAtUtc": _now(),
    }
    if dry_run:
        print("  [DRY] pack execute skipped (parameters.dryRun is not false)")
        return {
            "status": "DRY_RUN",
            "endpoint": EXECUTE_ENDPOINT,
            "payloadFingerprint": hashlib.sha256(
                json.dumps(payload, sort_keys=True).encode()
            ).hexdigest(),
        }
    token = _jwt_token()
    if not token:
        raise RunbookGateError("no API credential (SENTINEL_BEARER/KORENET_PROD_TOKEN/JWT_BEARER)")
    req = Request(
        f"{API_BASE}{EXECUTE_ENDPOINT}",
        data=json.dumps(payload).encode(),
        headers={
            "Content-Type": "application/json",
            "Authorization": f"Bearer {token}",
            "X-Runbook-Id": RUNBOOK_ID,
            "x-correlation-id": correlation_id,
            "Idempotency-Key": str(params["packReference"]),
        },
        method="POST",
    )
    try:
        with urlopen(req, timeout=120) as resp:
            return {"status": "SUBMITTED", "status_code": resp.status, "body": json.loads(resp.read())}
    except HTTPError as exc:
        body = exc.read().decode("utf-8", "replace") if exc.fp else ""
        raise RunbookGateError(
            f"pack execute failed HTTP {exc.code}: {body[:1000]}"
        ) from exc
    except URLError as exc:
        raise RunbookGateError(f"pack execute endpoint unreachable: {exc}") from exc


def run() -> int:
    params = _runbook_parameters()
    correlation_id = (
        str(params.get("correlationId") or os.environ.get("KORENET_CORRELATION_ID") or "")
        .strip()
        or f"DEUTSCHE-{uuid.uuid4().hex[:12].upper()}"
    )
    # Non-financial pack generator (movesMoney=false). Dry-run remains the
    # default posture; execute=true is required to call the pack endpoint.
    dry_run = params.get("dryRun") is not False

    print("=" * 70)
    print(f" RUNBOOK: {RUNBOOK_ID}")
    print(f" correlationId={correlation_id}")
    print(f" mode={'DRY-RUN' if dry_run else 'LIVE'}")
    print(f" spec={SPEC_PATH}")
    print("=" * 70)

    try:
        # -------- preflight --------
        print("\n[preflight] Approval and gating verification")
        phrase = (
            os.environ.get("KORENET_CONFIRMATION_PHRASE")
            or str(params.get("confirmationPhrase") or "")
        ).strip()
        if phrase != CONFIRMATION_PHRASE:
            raise RunbookGateError(f"Confirmation phrase required: {CONFIRMATION_PHRASE}")
        print("  OK confirmation phrase")

        missing = [k for k in ("approvalTicket", "packReference") if not str(params.get(k) or "").strip()]
        if missing:
            raise RunbookGateError(f"Missing required parameters: {', '.join(missing)}")
        print("  OK approval_ticket_present + packReference")

        gate_pnr_kill_switch()

        # -------- execute --------
        print("\n[execute] Generate and publish Deutsche approved pack")
        result = execute_pack(params, correlation_id, dry_run)
        write_evidence("pack_execute_result", result)

        # -------- postflight --------
        print("\n[postflight] Finality evidence and audit publication")
        manifest = write_evidence(
            "pack_manifest",
            {
                "correlationId": correlation_id,
                "packReference": params["packReference"],
                "executeResult": result,
                "emittedAt": _now(),
            },
        )
        sitrep = write_evidence(
            "settlement_finality_sitrep",
            {
                "correlationId": correlation_id,
                "status": result.get("status"),
                "note": "DRY_RUN/SUBMITTED reflects the API response verbatim — "
                        "bank-side finality is asserted only from independent "
                        "bank evidence, never from this artifact.",
            },
        )
        print(f"  OK pack_manifest: {manifest.relative_to(REPO_ROOT)}")
        print(f"  OK sitrep: {sitrep.relative_to(REPO_ROOT)}")
        print("\nDONE" if not dry_run else "\nDRY-RUN DONE — no pack published")
        return 0

    except RunbookGateError as exc:
        print(f"\nFAIL-GATE: {exc}", file=sys.stderr)
        return 2
    except Exception as exc:
        print(f"\nFAIL: {type(exc).__name__}: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(run())
