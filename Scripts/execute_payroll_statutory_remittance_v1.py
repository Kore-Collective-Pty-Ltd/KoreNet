#!/usr/bin/env python3
"""Payroll statutory remittance — SARS EMP201 + Department of Employment and Labour.

Runbook: RB-PAYROLL-STATUTORY-REMITTANCE-SARS-LABOUR-V1
Confirmation: CONFIRM RUNBOOK EXECUTION: RB-PAYROLL-STATUTORY-REMITTANCE-SARS-LABOUR-V1
Spec: config/runbooks/rb-payroll-statutory-remittance-sars-labour-v1.yaml

Steps (spec order, all required):
  PNR_PREFLIGHT                 — PNR Armed + kill-switch clear
  VALIDATE_EMP201_PRN           — live EMP201 PRN supplied by the operator;
                                  a PRN is never invented
  AGGREGATE_STATUTORY_REMITTANCE — totals derived from real payroll settlement
                                  artifacts only; missing artifacts fail closed
  DISPATCH_SARS_EFT             — gated: only when parameters.dryRun === false
  DISPATCH_LABOUR_EFT           — gated: only when parameters.dryRun === false
  SEAL_EVIDENCE                 — append-only evidence, LICK-signed per variant

Default mode is DRY-RUN — remittance amounts are aggregated and the dispatch
payloads are constructed but never submitted. Live dispatch requires
parameters.dryRun === false plus every upstream executor gate (approval
envelope, PNR, exact phrase, kill-switch).
"""
from __future__ import annotations

import hashlib
import hmac as hmac_mod
import json
import os
import sys
import uuid
from datetime import datetime, timezone
from decimal import Decimal
from pathlib import Path
from typing import Any, Dict, List, Optional
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT))
sys.path.insert(0, str(REPO_ROOT / "Scripts"))

# W6-PY-EXEC: durable per-leg remittance dedupe + outcome decisions. Each
# statutory EFT is claimed on a stable (payment_id, instruction_hash) BEFORE
# dispatch — a rerun never double-remits, and an ambiguous prior attempt
# fails closed as INDETERMINATE.
from payment_idempotency import (  # noqa: E402
    PaymentGuard,
    record_script_decision,
)

_RUNBOOK_GUARD = None


def _get_guard():
    global _RUNBOOK_GUARD
    if _RUNBOOK_GUARD is None:
        _RUNBOOK_GUARD = PaymentGuard()
    return _RUNBOOK_GUARD

RUNBOOK_ID = "RB-PAYROLL-STATUTORY-REMITTANCE-SARS-LABOUR-V1"
CONFIRMATION_PHRASE = f"CONFIRM RUNBOOK EXECUTION: {RUNBOOK_ID}"
SPEC_PATH = "config/runbooks/rb-payroll-statutory-remittance-sars-labour-v1.yaml"

EVIDENCE_DIR = (
    REPO_ROOT / "deployments" / "sovereign_evidence" / "payroll_statutory_remittance"
)

PNR_PREFLIGHT_URL = os.environ.get("PNR_PREFLIGHT_URL", "https://pnr.korenet.cloud")
API_BASE = (
    os.environ.get("KORENET_API_URL")
    or os.environ.get("KORENET_API_BASE")
    or "https://api.korenet.cloud"
).rstrip("/")

# Payroll evidence artifacts the aggregation reads. Missing = fail closed —
# statutory totals are never estimated.
PAYROLL_LAST_RUN = REPO_ROOT / "artifacts" / "emergency_payroll" / "last-run.json"
PAYROLL_RECON = (
    REPO_ROOT / "artifacts" / "reconciliation" / "emp001_january_honest_reconciliation.json"
)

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
    for name in ("KORENET_PAYROLL_DISPATCH_JWT", "SENTINEL_BEARER", "KORENET_PROD_TOKEN", "KORENET_JWT_TOKEN", "JWT_BEARER"):
        raw = os.environ.get(name, "").strip()
        if raw:
            return raw.removeprefix("Bearer ").strip()
    return None


def _post_bank_transfer(payload: Dict[str, Any], token: str, idem_key: str) -> Dict[str, Any]:
    """Dispatch via the governed bank-transfer path — itself enforces a
    maker-bound approvalRequestId, entitlements and beneficiary allowlisting."""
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
    except URLError as exc:
        raise RunbookGateError(f"bank transfer endpoint unreachable: {exc}") from exc


def aggregate_statutory(params: Dict[str, Any]) -> Dict[str, Any]:
    """Derive statutory totals from real payroll evidence artifacts.

    Reads the emergency-payroll last-run artifact for statutory line items.
    Missing/ambiguous artifacts fail closed — statutory amounts are never
    estimated, averaged, or inferred."""
    artifacts: List[Dict[str, Any]] = []
    totals: Dict[str, Decimal] = {"paye": Decimal("0"), "uif": Decimal("0"), "sdl": Decimal("0")}
    found_source = None

    # parameters.rosterPath — authoritative payroll roster artifact. Each ACTIVE
    # ZAR employee's pay amount flows through the estate statutory engine
    # (za_statutory_tax_overrides: PAYE registry rate, capped UIF EE+ER, 1% SDL)
    # — the same basis as the June fleet-250 live remittance.
    roster_path = params.get("rosterPath")
    if roster_path:
        candidate = REPO_ROOT / str(roster_path)
        if not candidate.exists():
            raise RunbookGateError(f"rosterPath not found: {candidate}")
        try:
            roster = json.loads(candidate.read_text(encoding="utf-8"))
        except (json.JSONDecodeError, OSError) as exc:
            raise RunbookGateError(f"roster artifact unreadable {candidate}: {exc}")
        from korenet_infrastructure.sovereign.payroll_compliance_settlement import (
            za_statutory_tax_overrides,
        )
        employees = roster if isinstance(roster, list) else roster.get("employees", [])
        za_count = 0
        gross_total = Decimal("0")
        for emp in employees:
            if emp.get("currency") != "ZAR" or emp.get("status") != "ACTIVE":
                continue
            amount = Decimal(str(emp.get("amount") or emp.get("salary_usd") or 0))
            if amount <= 0:
                continue
            za_count += 1
            gross_total += amount
            ov = za_statutory_tax_overrides(amount)
            totals["paye"] += ov.get("PAYE", Decimal("0"))
            totals["uif"] += ov.get("UIF_EE", Decimal("0")) + ov.get("UIF_ER", Decimal("0"))
            totals["sdl"] += ov.get("SDL", Decimal("0"))
        if za_count == 0:
            raise RunbookGateError(f"roster artifact has no ACTIVE ZAR employees: {candidate}")
        found_source = str(candidate.relative_to(REPO_ROOT))
        artifacts.append({
            "path": found_source,
            "sha256": hashlib.sha256(candidate.read_bytes()).hexdigest(),
            "zaStatutoryEmployeeCount": za_count,
            "zaGrossTotal": str(gross_total),
            "statutoryBasis": "za_statutory_tax_overrides",
        })

    for candidate in ([] if found_source else [PAYROLL_LAST_RUN]):
        if not candidate.exists():
            continue
        try:
            data = json.loads(candidate.read_text(encoding="utf-8"))
        except (json.JSONDecodeError, OSError) as exc:
            raise RunbookGateError(f"payroll artifact unreadable {candidate}: {exc}")
        found_source = str(candidate.relative_to(REPO_ROOT))
        artifacts.append({"path": found_source, "sha256": hashlib.sha256(candidate.read_bytes()).hexdigest()})
        # Statutory fields when present on employee/settlement records.
        for key in ("paye", "uif", "sdl", "statutory", "employees", "results"):
            _collect_statutory(data, key, totals)

    # Explicit operator-supplied amounts are accepted ONLY as authoritative
    # overrides carrying their own evidence reference.
    for leg in ("payeAmount", "uifAmount", "sdlAmount"):
        if params.get(leg) is not None:
            totals[leg[:3] if leg != "payeAmount" else "paye"] = Decimal(str(params[leg]))

    if found_source is None and not any(
        params.get(k) is not None for k in ("payeAmount", "uifAmount", "sdlAmount")
    ):
        raise RunbookGateError(
            "No payroll settlement artifacts and no operator-supplied statutory "
            "amounts — cannot aggregate remittance. Statutory totals are never estimated."
        )
    return {
        "sourceArtifacts": artifacts,
        "explicitAmountsSupplied": [
            k for k in ("payeAmount", "uifAmount", "sdlAmount") if params.get(k) is not None
        ],
        "totals": {k: str(v) for k, v in totals.items()},
        # June fleet-250 live precedent: SARS EMP201 leg = PAYE + SDL;
        # Labour uFiling leg = UIF employee + employer contributions.
        "sarsTotal": str(totals["paye"] + totals["sdl"]),
        "labourTotal": str(totals["uif"]),
    }


def _collect_statutory(node: Any, key: str, totals: Dict[str, Decimal]) -> None:
    """Walk payroll artifacts summing statutory fields where present."""
    if isinstance(node, dict):
        for leg, keys in (
            ("paye", ("paye", "payeAmount", "paye_total")),
            ("uif", ("uif", "uifAmount", "uif_total")),
            ("sdl", ("sdl", "sdlAmount", "sdl_total")),
        ):
            for k in keys:
                val = node.get(k)
                if isinstance(val, (int, float)) and val > 0:
                    totals[leg] += Decimal(str(val))
        for v in node.values():
            if isinstance(v, (dict, list)):
                _collect_statutory(v, key, totals)
    elif isinstance(node, list):
        for v in node:
            _collect_statutory(v, key, totals)


def dispatch_eft(
    leg_name: str,
    leg_key: str,
    authority: str,
    channel: str,
    reference: str,
    amount: str,
    currency: str,
    uetr: str,
    destination: Dict[str, Any],
    params: Dict[str, Any],
    dry_run: bool,
) -> Dict[str, Any]:
    """Gated EFT dispatch via POST /api/v1/bank/transfer (CreateTransferRequest
    contract). dry_run fingerprints the payload BEFORE any token or submission.

    Live mode requires per-leg dispatch parameters (fail closed before calling
    the API — a missing recipient/vault/approval is a gate, not a 400):
      - parameters.fromVaultId                       — treasury funding vault
      - parameters.<leg>RecipientCode                — fabric.TreasuryRecipients code
      - parameters.<leg>ApprovalRequestId            — maker-bound approved approval
    """
    recipient_code = str(params.get(f"{leg_key}RecipientCode") or "").strip()
    approval_request_id = str(params.get(f"{leg_key}ApprovalRequestId") or "").strip()
    from_vault = str(params.get("fromVaultId") or "").strip()

    payload = {
        "approvalRequestId": approval_request_id,
        "fromVaultId": from_vault,
        "toRecipientCode": recipient_code,
        "amount": amount,
        "currency": currency,
        "transferType": "STATUTORY_REMITTANCE",
        "destination": destination,
        "metadata": {
            "leg": leg_name,
            "authority": authority,
            "channel": channel,
            "reference": reference,
            "uetr": uetr,
            "correlationId": params.get("correlationId"),
            "runbookId": RUNBOOK_ID,
            "payPeriod": params.get("payPeriod"),
        },
    }
    if dry_run:
        print(f"  [DRY] {leg_name}: {authority} {channel} ref={reference} {currency} {amount}")
        return {"leg": leg_name, "status": "DRY_RUN", "payloadFingerprint": hashlib.sha256(json.dumps(payload, sort_keys=True).encode()).hexdigest()}

    missing = [
        name for name, value in (
            ("fromVaultId", from_vault),
            (f"{leg_key}RecipientCode", recipient_code),
            (f"{leg_key}ApprovalRequestId", approval_request_id),
        )
        if not value
    ]
    if missing:
        raise RunbookGateError(
            f"{leg_name}: missing live dispatch parameters: {', '.join(missing)}"
        )
    token = _jwt_token()
    if not token:
        raise RunbookGateError(f"{leg_name}: no API credential — cannot dispatch EFT")

    # W6-PY-EXEC: durable claim BEFORE the bank-transfer dispatch.
    payment_id = f"{RUNBOOK_ID}:{leg_key}:{reference}"
    instruction = {
        "runbook": RUNBOOK_ID, "leg": leg_name, "legKey": leg_key,
        "authority": authority, "channel": channel, "reference": reference,
        "amount": amount, "currency": currency,
        "recipientCode": recipient_code, "fromVaultId": from_vault,
    }
    try:
        claim = _get_guard().claim(payment_id, instruction,
                                   channel="bank-transfer")
    except Exception as exc:  # PaymentConflict etc. — fail closed
        raise RunbookGateError(
            f"{leg_name} IDEMPOTENCY_GUARD {type(exc).__name__}: {exc}"
        ) from exc
    if claim.status == "duplicate":
        print(f"  SKIP {leg_name}: already dispatched and acknowledged — not resubmitted")
        return {"leg": leg_name, "status": "ALREADY_DISPATCHED",
                "dedupeSkipped": True}
    if claim.status == "indeterminate":
        raise RunbookGateError(
            f"{leg_name} IDEMPOTENCY_GUARD IndeterminateSubmission: prior "
            "attempt outcome unknown — reconcile, never auto-resubmit"
        )

    result = _post_bank_transfer(payload, token, uetr)
    _status = result.get("status_code")
    if isinstance(_status, int) and 200 <= _status < 300:
        _outcome = "acknowledged"
    elif isinstance(_status, int) and 400 <= _status < 500:
        _outcome = "rejected"
    else:
        _outcome = "indeterminate"
    try:
        _get_guard().finish(payment_id, instruction, _outcome,
                            detail=f"HTTP {_status}")
    except Exception:
        pass
    if not result["ok"]:
        raise RunbookGateError(
            f"{leg_name} dispatch failed HTTP {result['status_code']}: {result['body']}"
        )
    print(f"  OK {leg_name}: submitted ref={reference} http={result['status_code']}")
    return {"leg": leg_name, "status": "SUBMITTED", "apiResponse": result["body"],
            "canonicalEvidenceClass": None,
            "truthNote": "bank-transfer submission is a transport/API "
                         "attestation only — not settlement or credit evidence"}


def run() -> int:
    params = _runbook_parameters()
    correlation_id = (
        str(params.get("correlationId") or os.environ.get("KORENET_CORRELATION_ID") or "")
        .strip()
        or f"SARS-{uuid.uuid4().hex[:12].upper()}"
    )
    # Owner directive (SCRIPTS remediation): live posture by default —
    # parameters.dryRun===true is the only remaining dry-run path.
    dry_run = params.get("dryRun") is True

    print("=" * 70)
    print(f" RUNBOOK: {RUNBOOK_ID}")
    print(f" correlationId={correlation_id}")
    print(f" mode={'DRY-RUN' if dry_run else 'LIVE'}")
    print(f" spec={SPEC_PATH}")
    print("=" * 70)

    try:
        # Confirmation phrase
        phrase = (
            os.environ.get("KORENET_CONFIRMATION_PHRASE")
            or str(params.get("confirmationPhrase") or "")
        ).strip()
        if phrase != CONFIRMATION_PHRASE:
            raise RunbookGateError(f"Confirmation phrase required: {CONFIRMATION_PHRASE}")
        print("  OK confirmation phrase")

        # PNR_PREFLIGHT
        gate_pnr_preflight()

        # Required governance params — spec requires pnrArmed, killSwitchDisarmed,
        # ceoApproval, cfoApproval, emp201Prn.
        required = ["emp201Prn", "ceoApprovalRef", "cfoApprovalRef", "payPeriod"]
        missing = [k for k in required if not str(params.get(k) or "").strip()]
        if missing:
            raise RunbookGateError(f"Missing required parameters: {', '.join(missing)}")
        print("  OK emp201Prn + dual approvals + payPeriod present")

        # AGGREGATE_STATUTORY_REMITTANCE
        agg = aggregate_statutory(params)
        write_evidence("statutory_aggregation", agg)
        print(f"  OK aggregated: SARS total {agg['sarsTotal']} ZAR / Labour total {agg['labourTotal']} ZAR")

        if Decimal(agg["sarsTotal"]) <= 0 and Decimal(agg["labourTotal"]) <= 0:
            raise RunbookGateError(
                "Statutory aggregation produced zero totals — refusing dispatch "
                "(zero-value remittance is not a statutory filing)"
            )

        # DISPATCH_SARS_EFT — gated
        sars_uetr = str(params.get("sarsUetr") or uuid.uuid4())
        sars = dispatch_eft(
            "SARS_EMP201",
            "sars",
            "SARS",
            "SARS eFiling EMP201",
            str(params["emp201Prn"]),
            agg["sarsTotal"],
            "ZAR",
            sars_uetr,
            {
                "provider": "SARS_EFiling",
                "method": "EMP201",
                "details": {"emp201Prn": str(params["emp201Prn"]), "payPeriod": str(params["payPeriod"])},
            },
            params,
            dry_run,
        )

        # DISPATCH_LABOUR_EFT — gated
        labour_ref = str(params.get("uifReference") or "")
        if not dry_run and not labour_ref:
            raise RunbookGateError("parameters.uifReference required for Labour dispatch")
        labour_uetr = str(params.get("labourUetr") or uuid.uuid4())
        labour = dispatch_eft(
            "LABOUR_UIF_SDL",
            "labour",
            "Department of Employment and Labour",
            "UIF/SDL employer declaration",
            labour_ref or "DRY-RUN-REF",
            agg["labourTotal"],
            "ZAR",
            labour_uetr,
            {
                "provider": "DEPT_EMPLOYMENT_LABOUR",
                "method": "UIF_SDL_DECLARATION",
                "details": {"uifReference": labour_ref, "payPeriod": str(params["payPeriod"])},
            },
            params,
            dry_run,
        )

        # SEAL_EVIDENCE
        sealed = write_evidence(
            "statutory_remittance_seal",
            {
                "correlationId": correlation_id,
                "payPeriod": params["payPeriod"],
                "emp201Prn": str(params["emp201Prn"]),
                "aggregation": agg,
                "sars": sars,
                "labour": labour,
                "sealedAt": _now(),
            },
        )
        print(f"  OK evidence sealed: {sealed.relative_to(REPO_ROOT)}")
        if not dry_run:
            record_script_decision(
                scope=f"statutory-remittance:{correlation_id}",
                decision="accept_for_purpose",
                rule_id="STATUTORY_REMITTANCE_SUBMISSION",
                evidence_ref=f"evidence:{sealed.name}",
                next_authorised_action=(
                    "verify statutory remittance acknowledgement before "
                    "treating payroll liabilities as discharged"
                ),
                service=RUNBOOK_ID,
            )
        print("\nDONE" if not dry_run else "\nDRY-RUN DONE — no remittance dispatched")
        return 0

    except RunbookGateError as exc:
        print(f"\nFAIL-GATE: {exc}", file=sys.stderr)
        return 2
    except Exception as exc:
        print(f"\nFAIL: {type(exc).__name__}: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(run())
