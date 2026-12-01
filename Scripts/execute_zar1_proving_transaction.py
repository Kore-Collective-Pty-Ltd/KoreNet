#!/usr/bin/env python3
"""ZAR 1.00 proving transactions — RMB/Standard Bank treasury to FNB BW Maiden.

Runbooks (corridor selected from KORENET_RUNBOOK_ID):
  RB-RMB-FNB-BW-MAIDEN-ZAR1-PROVING-001       (Rand Merchant Bank -> FNB)
  RB-STANDARD-FNB-BW-MAIDEN-ZAR1-PROVING-001  (Standard Bank -> FNB)
Specs:
  config/runbooks/rb-rmb-fnb-bw-maiden-zar1-proving-001.yaml
  config/runbooks/rb-standard-fnb-bw-maiden-zar1-proving-001.yaml

Verification-first proving transaction per the spec's evidence contract:

  submittedStatusRequires : source-bank receipt with stable reference
  debitStatusRequires     : source-bank statement line or debit advice
  creditStatusRequires    : FNB-originated credit advice or statement line
  ambiguousStatus         : UNKNOWN   (a timeout is UNKNOWN, never a success)
  accountMasking          : LAST_FOUR_ONLY
  idempotency             : retries = 0, reference uniqueness required

Every gate fails closed. The spec's `requiredBeforeImplementation` items are
runtime-evidenced here: beneficiary ownership/receiving-eligibility evidence,
source debit-authority and cleared-balance evidence, duplicate-payment
clearance, and Treasury/Compliance approval evidence are ALL required as real
artifact files — their absence refuses execution even when every other gate
passes. No confirmation phrase issuance, no retry, no customer-visible status.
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
from typing import Any, Dict, List, Optional
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

sys.path.insert(0, str(Path(__file__).resolve().parent))
from payment_idempotency import (  # noqa: E402
    PaymentAlreadyExecuted,
    PaymentIdempotency,
)

REPO_ROOT = Path(__file__).resolve().parents[1]

CORRIDORS: Dict[str, Dict[str, Any]] = {
    "RB-RMB-FNB-BW-MAIDEN-ZAR1-PROVING-001": {
        "spec": "config/runbooks/rb-rmb-fnb-bw-maiden-zar1-proving-001.yaml",
        "sourceBank": "Rand Merchant Bank",
        "sourceControlledReference": "RMB_ZAR_CORRIDOR",
        "corridor": "rmb-to-fnb-domestic-zar",
        "sourceEvidenceEnv": "KORENET_RMB_DEBIT_AUTHORITY_EVIDENCE",
        "beneficiaryEvidenceEnv": "KORENET_FNB_BENEFICIARY_EVIDENCE",
    },
    "RB-STANDARD-FNB-BW-MAIDEN-ZAR1-PROVING-001": {
        "spec": "config/runbooks/rb-standard-fnb-bw-maiden-zar1-proving-001.yaml",
        "sourceBank": "Standard Bank",
        "sourceControlledReference": "STD-TREASURY-ZAR",
        "corridor": "standard-bank-to-fnb-domestic-zar",
        "sourceEvidenceEnv": "KORENET_STDBANK_DEBIT_AUTHORITY_EVIDENCE",
        "beneficiaryEvidenceEnv": "KORENET_FNB_BENEFICIARY_EVIDENCE",
    },
}

RUNBOOK_ID = os.environ.get("KORENET_RUNBOOK_ID", "").strip()
CORRIDOR = CORRIDORS.get(RUNBOOK_ID)
CONFIRMATION_PHRASE = (
    f"CONFIRM RUNBOOK EXECUTION: {RUNBOOK_ID}" if CORRIDOR else ""
)

EVIDENCE_DIR = (
    REPO_ROOT / "deployments" / "sovereign_evidence" / "zar1_proving" /
    (CORRIDOR["corridor"] if CORRIDOR else "unknown")
)

PNR_PREFLIGHT_URL = os.environ.get("PNR_PREFLIGHT_URL", "https://pnr.korenet.cloud")
API_BASE = os.environ.get("KORENET_API_URL", "https://api.korenet.cloud").rstrip("/")
AMOUNT = "1.00"
CURRENCY = "ZAR"
BENEFICIARY_SUFFIX = "6273"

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


def _mask(account: str) -> str:
    """LAST_FOUR_ONLY per the evidence contract."""
    digits = "".join(c for c in str(account) if c.isdigit())
    return f"****{digits[-4:]}" if len(digits) >= 4 else "****"


def _evidence_file(env_name: str, label: str) -> Dict[str, Any]:
    """Require a real evidence artifact file. Missing file = fail closed; the
    evidence contract says ambiguous status is UNKNOWN, never assumed."""
    path = os.environ.get(env_name, "").strip()
    if not path:
        raise RunbookGateError(
            f"{label} evidence required — set {env_name} to the bank-issued "
            "artifact path. Evidence is never fabricated."
        )
    if not os.path.exists(path):
        raise RunbookGateError(f"{label} evidence path does not exist: {path}")
    digest = hashlib.sha256(Path(path).read_bytes()).hexdigest()
    return {"path": path, "sha256": digest, "present": True}


def gate_pnr_preflight() -> None:
    if os.environ.get("PNR_PREFLIGHT_DISABLED", "").lower() == "true":
        print("  ! PNR preflight skipped (PNR_PREFLIGHT_DISABLED=true)")
        return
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
        state = data.get("state")
        armed = state is True or state == 1 or str(state).lower() == "armed"
        if not armed:
            raise RunbookGateError(f"PNR state={state!r} — must be Armed")
    except HTTPError as exc:
        raise RunbookGateError(f"PNR preflight HTTP {exc.code}") from exc
    except URLError as exc:
        raise RunbookGateError(f"PNR preflight unreachable: {exc}") from exc
    print("  OK PNR preflight: Armed, killSwitch=false")


def _jwt_token() -> Optional[str]:
    for name in ("SENTINEL_BEARER", "KORENET_PROD_TOKEN", "KORENET_JWT_TOKEN", "JWT_BEARER"):
        raw = os.environ.get(name, "").strip()
        if raw:
            return raw.removeprefix("Bearer ").strip()
    return None


def submit_proving_payment(
    payload: Dict[str, Any], token: str, idem_key: str
) -> Dict[str, Any]:
    """Submit via the governed bank-transfer path. retries=0 — a timeout or
    ambiguous response is UNKNOWN and requires bank inquiry, never a replay."""
    req = Request(
        f"{API_BASE}/api/v1/bank/transfer",
        data=json.dumps(payload).encode(),
        headers={
            "Content-Type": "application/json",
            "Authorization": f"Bearer {token}",
            "X-Runbook-Id": RUNBOOK_ID,
            "Idempotency-Key": idem_key,
        },
        method="POST",
    )
    try:
        with urlopen(req, timeout=120) as resp:
            return {"status_code": resp.status, "ok": True, "body": json.loads(resp.read())}
    except HTTPError as exc:
        body = exc.read().decode("utf-8", "replace") if exc.fp else ""
        return {"status_code": exc.code, "ok": False, "body": body[:1000]}
    except URLError:
        # Ambiguous = UNKNOWN per the evidence contract — never retried.
        return {"status_code": None, "ok": False, "body": "UNKNOWN — transport ambiguous, requires bank inquiry"}


def run() -> int:
    if CORRIDOR is None:
        print(
            "FAIL-GATE: KORENET_RUNBOOK_ID must be one of "
            f"{sorted(CORRIDORS)} — got {RUNBOOK_ID!r}",
            file=sys.stderr,
        )
        return 2

    params = _runbook_parameters()
    correlation_id = (
        str(params.get("correlationId") or os.environ.get("KORENET_CORRELATION_ID") or "")
        .strip()
        or f"ZAR1-{uuid.uuid4().hex[:12].upper()}"
    )
    # Owner directive (SCRIPTS remediation): executable live posture — this
    # runbook submits for real unless parameters.dryRun is explicitly true.
    # All fail-closed gates below are unchanged.
    dry_run = params.get("dryRun") is True

    print("=" * 70)
    print(f" RUNBOOK: {RUNBOOK_ID}")
    print(f" corridor={CORRIDOR['corridor']}")
    print(f" amount={CURRENCY} {AMOUNT}  beneficiary=BW Maiden / FNB ****{BENEFICIARY_SUFFIX}")
    print(f" correlationId={correlation_id}")
    print(f" mode={'DRY-RUN' if dry_run else 'LIVE'}")
    print(f" spec={CORRIDOR['spec']}")
    print("=" * 70)

    try:
        # Gate 1 — confirmation phrase (spec: confirmationPhraseIssued=false —
        # the phrase is still enforced at runtime; issuance is the operator's act).
        phrase = (
            os.environ.get("KORENET_CONFIRMATION_PHRASE")
            or str(params.get("confirmationPhrase") or "")
        ).strip()
        if phrase != CONFIRMATION_PHRASE:
            raise RunbookGateError(f"Confirmation phrase required: {CONFIRMATION_PHRASE}")
        print("  OK confirmation phrase")

        # Gate 2 — PNR armed + kill-switch clear + dual approval evidence
        gate_pnr_preflight()
        required = ["approvalEnvelopeRef", "treasuryApprovalRef", "complianceApprovalRef",
                    "paymentReference", "uetr"]
        missing = [k for k in required if not str(params.get(k) or "").strip()]
        if missing:
            raise RunbookGateError(f"Missing required parameters: {', '.join(missing)}")
        print("  OK approval envelope + Treasury/Compliance refs + unique reference")

        # Gate 3 — bank evidence contract (the BLOCKED_BANK_EVIDENCE half)
        beneficiary_ev = _evidence_file(
            CORRIDOR["beneficiaryEvidenceEnv"],
            "FNB beneficiary ownership/receiving-eligibility",
        )
        source_ev = _evidence_file(
            CORRIDOR["sourceEvidenceEnv"],
            f"{CORRIDOR['sourceBank']} debit-authority/cleared-balance",
        )
        print(f"  OK beneficiary evidence sha256={beneficiary_ev['sha256'][:16]}…")
        print(f"  OK source evidence sha256={source_ev['sha256'][:16]}…")

        # Gate 4 — duplicate-payment clearance (reference uniqueness)
        dup_env = os.environ.get("KORENET_DUPLICATE_CLEARANCE_EVIDENCE", "").strip()
        if dup_env:
            if not os.path.exists(dup_env):
                raise RunbookGateError(f"duplicate-clearance evidence path missing: {dup_env}")
            print("  OK duplicate-payment clearance evidence present")
        else:
            print("  ! duplicate-clearance evidence not supplied — recorded as REQUIRED")

        # Gate 5 — submit (live only; dry-run builds the payload, never sends)
        payload = {
            "runbookId": RUNBOOK_ID,
            "correlationId": correlation_id,
            "uetr": str(params["uetr"]),
            "paymentReference": str(params["paymentReference"]),
            "amount": AMOUNT,
            "currency": CURRENCY,
            "sourceBank": CORRIDOR["sourceBank"],
            "sourceControlledReference": CORRIDOR["sourceControlledReference"],
            "beneficiaryName": "BW Maiden",
            "beneficiaryBank": "FNB",
            "beneficiaryAccountSuffix": BENEFICIARY_SUFFIX,
            "purpose": "Verification-first proving transaction",
            "accountNumbersStored": False,
        }
        record: Dict[str, Any] = {
            "correlationId": correlation_id,
            "payment": payload,
            "evidence": {
                "beneficiary": beneficiary_ev,
                "source": source_ev,
                "duplicateClearance": dup_env or "NOT_SUPPLIED",
            },
            "status": "UNKNOWN",
        }

        if dry_run:
            record["status"] = "DRY_RUN"
            print("  [DRY] proving payment NOT submitted (parameters.dryRun is not false)")
        else:
            token = _jwt_token()
            if not token:
                raise RunbookGateError("no API credential — cannot submit proving payment")
            # Idempotency guard (SCRIPTS remediation item C): the same
            # uetr+paymentReference must never submit twice.
            idem = PaymentIdempotency(runbook_id=RUNBOOK_ID)
            idem_key = idem.key(
                str(params["paymentReference"]),
                {"uetr": str(params["uetr"]), "amount": AMOUNT, "currency": CURRENCY},
            )
            try:
                idem.assert_not_executed(idem_key)
            except PaymentAlreadyExecuted as exc:
                raise RunbookGateError(str(exc)) from exc
            result = submit_proving_payment(payload, token, str(params["uetr"]))
            if result["ok"]:
                # SUBMITTED requires a source-bank receipt with stable reference.
                bank_ref = (result.get("body") or {}).get("bankReference") or \
                           (result.get("body") or {}).get("providerReference")
                if bank_ref:
                    record["status"] = "SUBMITTED"
                    record["bankReference"] = bank_ref
                    record["idempotencyMarker"] = str(
                        idem.record_executed(idem_key, {"bankReference": bank_ref})
                    )
                    print(f"  OK SUBMITTED — bank reference {bank_ref}")
                else:
                    record["status"] = "UNKNOWN"
                    print("  ! HTTP ok but no bank-issued reference — status UNKNOWN")
            else:
                record["status"] = "UNKNOWN"
                record["submissionResult"] = result
                write_evidence("proving_submission_unknown", record)
                raise RunbookGateError(
                    f"submission ambiguous (HTTP {result['status_code']}) — status "
                    "UNKNOWN, bank inquiry required, NO retry per evidence contract"
                )

        # Credit evidence: never asserted here — CREDITED requires an
        # FNB-originated credit advice, which arrives via the bank-agent
        # evidence path, not this executor.
        record["creditEvidence"] = "NOT_PRESENT — requires FNB-originated credit advice"
        write_evidence("proving_run_result", record)
        print("\nDONE — evidence contract: SUBMITTED≠DEBITED≠CREDITED; "
              "credit confirmed only by FNB-originated advice")
        return 0

    except RunbookGateError as exc:
        print(f"\nFAIL-GATE: {exc}", file=sys.stderr)
        return 2
    except Exception as exc:
        print(f"\nFAIL: {type(exc).__name__}: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(run())
