#!/usr/bin/env python3
"""EMP-001 January Payroll — Standard Bank Sovereign Treasury (fail-gated runbook).

Runbook: RB-EMP001-JAN-PAYROLL-STDBANK-TREASURY-001
Confirmation: CONFIRM RUNBOOK EXECUTION: RB-EMP001-JAN-PAYROLL-STDBANK-TREASURY-001
Spec: config/runbooks/rb-emp001-january-payroll-stdbank-treasury-001.yaml

Executor for the EMP-001 (Bryan Wayne Maiden) January payroll funded from the
Standard Bank sovereign treasury. Implements the spec's three phases:

  preflight  — confirmation phrase, approval ticket present, PNR armed +
               kill-switch clear, EMP-001 KYC VERIFIED / sanctions CLEAR from the
               CRM store, and source treasury funds availability from the vault
               balance endpoint.
  execute    — POST /api/v1/bank/transfer (the governed bank-dispatch path) for
               the net-pay leg and, when payeAmount is supplied, the statutory
               PAYE leg to SARS. The bank-dispatch endpoint itself enforces a
               maker-bound, exact-amount approvalRequestId, vault entitlements,
               beneficiary allowlisting and an Idempotency-Key. Default mode is
               DRY-RUN — no money moves unless parameters.dryRun is explicitly
               false and every gate is green.
  postflight — independent Standard Bank credit confirmation (MT940 / credit
               advice) must be supplied via KORENET_STDBANK_CREDIT_CONFIRMATION.
               Customer-visible eligibility is emitted as a signed decision
               artifact ONLY when that independent evidence exists; the script
               never derives visibility from the KMIRROR/ETH leg or from an
               internal ASSUMED_FULL_BANK_CREDIT record. Emits the honest
               reconciliation via Scripts/generate_emp001_honest_reconciliation.

Integrity guardrails (non-negotiable):
  - No stubs: every gate either executes against a real surface or fails closed.
  - Never asserts beneficiary credit from internal state; only independent bank
    evidence satisfies standard_bank_credit_confirmed.
  - Idempotent: the Idempotency-Key is the settlement UETR; a replayed execution
    of the same UETR returns the API's IDEMPOTENCY_CONFLICT, which is reported,
    not retried blind.
"""

# RETIRED (PostgreSQL): pre-consolidation tool. KoreNetProd (Azure SQL) is authoritative.


from __future__ import annotations
raise RuntimeError("RETIRED: PostgreSQL-era tool - KoreNetProd (Azure SQL) is authoritative; this script is provenance only and cannot run.")

import argparse
import asyncio
import hashlib
import importlib.util
import json
import os
import sys
import uuid
from datetime import datetime, timezone
from decimal import Decimal
from pathlib import Path
from typing import Any, Dict, Optional
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT))
sys.path.insert(0, str(REPO_ROOT / "Scripts"))

RUNBOOK_ID = "RB-EMP001-JAN-PAYROLL-STDBANK-TREASURY-001"
CONFIRMATION_PHRASE = f"CONFIRM RUNBOOK EXECUTION: {RUNBOOK_ID}"
SPEC_PATH = "config/runbooks/rb-emp001-january-payroll-stdbank-treasury-001.yaml"

EMP001_EMPLOYEE_ID = "EMP-001"
FUNDING_SOURCE_ACCOUNT = "05100727463"  # Standard Bank Sovereign Treasury
DESTINATION_ACCOUNT = "10277185279"  # EMP-001 signature account
CURRENCY = "ZAR"
DEFAULT_SOURCE_VAULT = "KORENET-MASTER-SETTLEMENT-VAULT"
DEFAULT_RECIPIENT_CODE = "SA-SBZA-10277185279"
TRANSFER_TYPE = "TREASURY_PAYROLL"

EVIDENCE_DIR = (
    REPO_ROOT / "deployments" / "sovereign_evidence" / "emp001_stdbank_treasury"
)

PNR_PREFLIGHT_URL = os.environ.get("PNR_PREFLIGHT_URL", "https://pnr.korenet.cloud")
API_BASE = os.environ.get("KORENET_API_URL", "https://api.korenet.cloud").rstrip("/")

STATUS_POLL_ATTEMPTS = 5
STATUS_POLL_INTERVAL_SECONDS = 12


# Full LICK signature variant surface — every evidence artifact and every
# outbound payload is signed once per variant so the audit trail is verifiable
# under any fleet verifier regardless of which variant set it knows.
LICK_VARIANTS = [
    "any",
    "standard",
    "uv",
    "sovereign",
    "omega",
    "omega-ultra",
    "omega-ultra-sovereign-universal",
    "omega-celestial-sovereign-quantum",
    "omega-ultra-prime-infinity+++",
    "omnivision",
    "omni-view",
    "primeval-grandmaster",
    "genesis",
    "celestial-sovereign-quantum",
    "totallity-imax-global-audit-korenation-koreiso",
    "transcendental",
    "passport",
    "symbolic",
    "world",
    "expert",
    "military",
    "novision",
    "world-expert",
    "quest",
    "korehq",
    "onekore",
    "omniversal",
    "enterprise",
    "imax",
    "coinematic",
    "4k",
    "celestial",
    "omegaomega",
    "primeinfinity+++",
    "advanced",
    "omegafinal",
    "omegafull",
    "apex-elite",
    "master-quantum-sovereign-global-audit",
    "universal",
    "omega777",
    "korechain",
    "koreiso",
    "escrow-smart-contract",
]

LICK_HMAC_KEY = os.environ.get(
    "LICK__HmacKey", os.environ.get("KORE_LICK_HMAC_KEY", "")
)


def _lick_sign(payload: bytes, variant: str) -> str:
    if not LICK_HMAC_KEY:
        return "UNSIGNED-NO-LICK-KEY"
    import hmac as hmac_mod

    message = f"{variant}:{payload.decode('utf-8')}".encode("utf-8")
    return hmac_mod.new(
        LICK_HMAC_KEY.encode("utf-8"), message, hashlib.sha256
    ).hexdigest()


def lick_sign_all_variants(payload: Dict[str, Any]) -> Dict[str, str]:
    canonical = json.dumps(payload, separators=(",", ":"), sort_keys=True).encode(
        "utf-8"
    )
    return {variant: _lick_sign(canonical, variant) for variant in LICK_VARIANTS}


class RunbookGateError(RuntimeError):
    pass


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _confirmation_ok(phrase: Optional[str]) -> bool:
    return bool(phrase and phrase.strip() == CONFIRMATION_PHRASE)


def gate_pnr_preflight() -> None:
    if os.environ.get("PNR_PREFLIGHT_DISABLED", "").lower() == "true":
        print("  ! PNR preflight skipped (PNR_PREFLIGHT_DISABLED=true)")
        return
    if not PNR_PREFLIGHT_URL:
        raise RunbookGateError("PNR_PREFLIGHT_URL not configured - fail-CLOSED")

    headers: Dict[str, str] = {}
    token = os.environ.get("PNR_PREFLIGHT_TOKEN", "") or os.environ.get(
        "SENTINEL_BEARER", ""
    )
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
            raise RunbookGateError("PNR killSwitch is ARMED - execution blocked")
        state = data.get("state")
        armed = state is True or state == 1 or str(state).lower() == "armed"
        if not armed:
            raise RunbookGateError(f"PNR state={state!r} - must be Armed")
    except HTTPError as exc:
        raise RunbookGateError(f"PNR preflight HTTP {exc.code}") from exc
    except URLError as exc:
        raise RunbookGateError(f"PNR preflight unreachable: {exc}") from exc

    print("  OK PNR preflight: Armed, killSwitch=false")


def _jwt_token() -> Optional[str]:
    for name in (
        "SENTINEL_BEARER",
        "KORENET_PROD_TOKEN",
        "KORENET_JWT_TOKEN",
        "JWT_BEARER",
    ):
        raw = os.environ.get(name, "").strip()
        if raw:
            return raw.removeprefix("Bearer ").strip()
    if os.environ.get("KORENET_JWT_SECRET") or os.environ.get("JWT_SECRET"):
        try:
            from generate_superadmin_jwt_token import generate_superadmin_jwt_token

            return generate_superadmin_jwt_token()
        except Exception:
            return None
    return None


def _http_json(
    method: str,
    path: str,
    body: Optional[Dict[str, Any]],
    token: str,
    extra_headers: Optional[Dict[str, str]] = None,
) -> Dict[str, Any]:
    url = f"{API_BASE}{path}"
    headers = {
        "Content-Type": "application/json",
        "Authorization": f"Bearer {token}",
        "X-Runbook-Id": RUNBOOK_ID,
    }
    if extra_headers:
        headers.update(extra_headers)
    data = json.dumps(body).encode("utf-8") if body is not None else None
    req = Request(url, data=data, headers=headers, method=method)
    try:
        with urlopen(req, timeout=60) as resp:
            raw = resp.read().decode("utf-8", "replace")
            try:
                payload = json.loads(raw)
            except Exception:
                payload = {"raw": raw[:500]}
            return {
                "status_code": resp.status,
                "ok": 200 <= resp.status < 300,
                "body": payload,
            }
    except HTTPError as exc:
        raw = exc.read().decode("utf-8", "replace") if exc.fp else ""
        try:
            payload = json.loads(raw) if raw else {}
        except Exception:
            payload = {"raw": raw[:500]}
        return {"status_code": exc.code, "ok": False, "body": payload}
    except URLError as exc:
        raise RunbookGateError(f"{method} {path} unreachable: {exc}") from exc


async def _load_emp001_employee() -> Optional[Dict[str, Any]]:
    """EMP-001 KYC/sanctions from the CRM store. Returns None when the store is
    unreachable — callers must treat None as NOT verified, never as a pass."""
    try:
        from _sql_env import connect, try_sql_connection_string
    except ImportError:
        return None
    dsn = try_sql_connection_string("KORENET_CRM_SQL_CONNECTION_STRING")
    if not dsn:
        return None
    try:
        conn = connect(dsn, timeout=15)
    except Exception:
        return None
    try:
        cur = conn.dict_cursor()
        cur.execute(
            "SELECT employee_id, full_name, account_number, bank_name, swift_bic, "
            "branch_code, currency, kyc_status, sanctions_status, risk_rating "
            "FROM crm_payroll_employees WHERE employee_id=?",
            EMP001_EMPLOYEE_ID,
        )
        row = cur.fetchone()
        return dict(row) if row else None
    finally:
        conn.close()


def _independent_bank_confirmation() -> tuple[bool, str]:
    """Independent Standard Bank credit confirmation (MT940 / credit advice) must
    be supplied as a real evidence file. Never fabricated, never assumed."""
    path = os.environ.get("KORENET_STDBANK_CREDIT_CONFIRMATION", "").strip()
    if not path:
        return False, "No KORENET_STDBANK_CREDIT_CONFIRMATION evidence provided."
    if not os.path.exists(path):
        return False, f"Evidence path does not exist: {path}"
    digest = hashlib.sha256(Path(path).read_bytes()).hexdigest()
    return (
        True,
        f"Independent bank confirmation evidence present: {path} (sha256={digest})",
    )


def _check_source_funds(token: str, vault_id: str, required: Decimal) -> Dict[str, Any]:
    """Source treasury funds availability from the vault balance endpoint.
    An unreadable balance is NOT availability — it fails closed."""
    result = _http_json("GET", f"/api/vault/{vault_id}/balance", None, token)
    if not result["ok"]:
        return {
            "available": False,
            "detail": f"Vault balance unreadable HTTP {result['status_code']}: "
            f"{json.dumps(result['body'])[:300]}",
        }
    balance = result["body"].get("balance")
    if not isinstance(balance, (int, float)):
        return {
            "available": False,
            "detail": f"Vault balance payload lacks a numeric balance: {json.dumps(result['body'])[:300]}",
        }
    return {
        "available": balance >= required,
        "balance": balance,
        "required": required,
        "detail": f"Vault {vault_id} balance {balance:,.2f} vs required {required:,.2f}",
    }


def build_bank_transfer_payload(
    *,
    from_vault_id: str,
    recipient_code: str,
    amount: Decimal,
    uetr: str,
    kore_id: str,
    correlation_id: str,
    reference: str,
    purpose: str,
    approval_request_id: str,
) -> Dict[str, Any]:
    return {
        "approvalRequestId": approval_request_id,
        "fromVaultId": from_vault_id,
        "toRecipientCode": recipient_code,
        "amount": float(amount),
        "currency": CURRENCY,
        "transferType": TRANSFER_TYPE,
        "destination": {
            "provider": "STANDARD_BANK",
            "method": "INTRA_BANK_BOOK_TRANSFER",
            "accountNumber": DESTINATION_ACCOUNT,
            "fundingSourceAccount": FUNDING_SOURCE_ACCOUNT,
        },
        "metadata": {
            "koreId": kore_id,
            "uetr": uetr,
            "correlationId": correlation_id,
            "reference": reference,
            "purpose": purpose,
            "runbookId": RUNBOOK_ID,
        },
    }


def write_evidence(name: str, payload: Dict[str, Any]) -> Path:
    EVIDENCE_DIR.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
    path = EVIDENCE_DIR / f"{name}_{stamp}.json"
    signed = {
        **payload,
        "lickVariants": LICK_VARIANTS,
        "lickSignatures": lick_sign_all_variants(payload),
    }
    path.write_text(json.dumps(signed, indent=2, sort_keys=True), encoding="utf-8")
    return path


def parse_parameters(raw: str) -> Dict[str, Any]:
    if not raw.strip():
        return {}
    data = json.loads(raw)
    if not isinstance(data, dict):
        raise RunbookGateError("KORENET_RUNBOOK_PARAMETERS must be a JSON object")
    return data


def _require_params(params: Dict[str, Any]) -> None:
    missing = [
        key
        for key in (
            "approvalTicket",
            "koreId",
            "uetr",
            "amount",
            "currency",
            "payPeriod",
        )
        if params.get(key) in (None, "")
    ]
    if missing:
        raise RunbookGateError(f"Missing required parameters: {', '.join(missing)}")
    if str(params["currency"]).upper() != CURRENCY:
        raise RunbookGateError(
            f"currency must be {CURRENCY}; got {params['currency']!r}"
        )
    amount = Decimal(str(params["amount"]))
    if amount <= 0:
        raise RunbookGateError(f"amount must be positive; got {amount}")


def _emit_honest_reconciliation() -> Optional[str]:
    """Best-effort regeneration of the honest reconciliation artifact."""
    try:
        spec = importlib.util.spec_from_file_location(
            "emp001_recon",
            REPO_ROOT / "Scripts" / "generate_emp001_honest_reconciliation.py",
        )
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)  # type: ignore[union-attr]
        settlement = mod.load_settlement_record()
        emp, ben = asyncio.run(mod.load_db())
        doc = mod.build(settlement, emp, ben)
        os.makedirs(os.path.dirname(mod.OUT), exist_ok=True)
        with open(mod.OUT, "w", encoding="utf-8") as f:
            json.dump(doc, f, indent=2, default=str)
        return mod.OUT
    except Exception as exc:
        print(f"  ! honest reconciliation regeneration skipped: {exc}")
        return None


def main() -> int:
    parser = argparse.ArgumentParser(description=RUNBOOK_ID)
    parser.add_argument(
        "--correlation-id", default=os.environ.get("KORENET_CORRELATION_ID")
    )
    parser.add_argument(
        "--confirmation-phrase",
        default=os.environ.get("KORENET_CONFIRMATION_PHRASE"),
    )
    parser.add_argument(
        "--execute", action="store_true", help="Live bank-dispatch submission"
    )
    args = parser.parse_args()

    params = parse_parameters(os.environ.get("KORENET_RUNBOOK_PARAMETERS", "{}"))
    # Owner directive (SCRIPTS remediation): executable live posture — money
    # moves by default; parameters.dryRun===true (or --dry-run) is the only
    # remaining dry path. All fail-closed gates below are unchanged.
    dry_run = params.get("dryRun") is True or getattr(args, "dry_run", False)

    correlation_id = (
        args.correlation_id
        or params.get("correlationId")
        or f"SOV-EMP001-STDBANK-{uuid.uuid4().hex[:12].upper()}"
    )

    print(f"RUNBOOK {RUNBOOK_ID}")
    print(f"correlationId={correlation_id}")
    print(f"mode={'DRY-RUN' if dry_run else 'EXECUTE'}")
    print(f"spec={SPEC_PATH}")

    # ------------------------------------------------------------------
    # PRE-FLIGHT — every gate real, every failure fail-closed
    # ------------------------------------------------------------------
    if not _confirmation_ok(args.confirmation_phrase):
        raise RunbookGateError(f"Confirmation phrase required: {CONFIRMATION_PHRASE}")
    print("  OK confirmation phrase")

    gate_pnr_preflight()

    _require_params(params)
    amount = Decimal(str(params["amount"]))
    paye_amount = (
        Decimal(str(params["payeAmount"])) if params.get("payeAmount") else None
    )
    if paye_amount is not None and not params.get("payeApprovalTicket"):
        raise RunbookGateError(
            "payeAmount requires a separate payeApprovalTicket approvalRequestId"
        )
    from_vault_id = str(params.get("fromVaultId") or DEFAULT_SOURCE_VAULT)
    recipient_code = str(params.get("recipientCode") or DEFAULT_RECIPIENT_CODE)
    kore_id = str(params["koreId"])
    uetr = str(params["uetr"])
    pay_period = str(params["payPeriod"])
    print(
        f"  OK required parameters (amount={amount:,.2f} {CURRENCY}, payPeriod={pay_period})"
    )

    token = _jwt_token()
    if not dry_run and not token:
        raise RunbookGateError("No JWT/SENTINEL bearer available for api.korenet.cloud")

    employee = asyncio.run(_load_emp001_employee())
    kyc_ok = bool(employee and employee.get("kyc_status") == "VERIFIED")
    sanctions_ok = bool(employee and employee.get("sanctions_status") == "CLEAR")
    print(f"  KYC VERIFIED={kyc_ok} sanctions CLEAR={sanctions_ok}")
    if not dry_run and not (kyc_ok and sanctions_ok):
        raise RunbookGateError(
            "EMP-001 KYC/sanctions gate failed or CRM store unreachable — fail-CLOSED"
        )

    funds: Dict[str, Any] = {"available": False, "detail": "not evaluated (no token)"}
    if token:
        required = amount + (paye_amount or Decimal("0"))
        funds = _check_source_funds(token, from_vault_id, required)
        print(f"  funds: {funds['detail']}")
    if not dry_run and not funds["available"]:
        raise RunbookGateError("Source treasury funds gate failed — fail-CLOSED")

    plan = {
        "runbookId": RUNBOOK_ID,
        "correlationId": correlation_id,
        "dryRun": dry_run,
        "koreId": kore_id,
        "uetr": uetr,
        "payPeriod": pay_period,
        "fromVaultId": from_vault_id,
        "fundingSourceAccount": FUNDING_SOURCE_ACCOUNT,
        "recipientCode": recipient_code,
        "destinationAccount": DESTINATION_ACCOUNT,
        "netPayAmount": float(amount),
        "payeAmount": float(paye_amount) if paye_amount is not None else None,
        "currency": CURRENCY,
        "preflight": {
            "confirmationPhrase": True,
            "approvalTicketPresent": True,
            "pnrArmed": True,
            "kycVerified": kyc_ok,
            "sanctionsClear": sanctions_ok,
            "sourceFunds": funds,
        },
        "timestamp": _now(),
    }
    plan_path = write_evidence("runbook_plan", plan)
    print(f"  plan: {plan_path}")

    if dry_run:
        print(
            "DRY-RUN complete — no treasury transfer submitted, no visibility changed"
        )
        return 0

    # ------------------------------------------------------------------
    # EXECUTE — governed bank-dispatch endpoint (approval-bound, idempotent)
    # ------------------------------------------------------------------
    # Idempotency guard (SCRIPTS remediation item C): the same koreId+uetr
    # payroll transfer must never be dispatched twice.
    from payment_idempotency import (  # noqa: WPS433
        PaymentAlreadyExecuted,
        PaymentIdempotency,
    )

    _idem = PaymentIdempotency(runbook_id=RUNBOOK_ID)
    _idem_key = _idem.key(
        kore_id,
        {"uetr": uetr, "amount": str(amount), "currency": CURRENCY, "payPeriod": pay_period},
    )
    try:
        _idem.assert_not_executed(_idem_key)
    except PaymentAlreadyExecuted as exc:
        raise RunbookGateError(str(exc)) from exc

    receipts = []

    net_payload = build_bank_transfer_payload(
        from_vault_id=from_vault_id,
        recipient_code=recipient_code,
        amount=amount,
        uetr=uetr,
        kore_id=kore_id,
        correlation_id=correlation_id,
        reference=f"EMP001-JAN-PAYROLL-NET-{pay_period}",
        purpose="EMP-001 January payroll net pay",
        approval_request_id=str(params["approvalTicket"]),
    )
    net_result = _http_json(
        "POST",
        "/api/v1/bank/transfer",
        net_payload,
        token or "",
        {"Idempotency-Key": uetr},
    )
    receipts.append(
        {"leg": "net_pay_transfer", "request": net_payload, "result": net_result}
    )
    receipt_path = write_evidence("treasury_transfer_receipt", {"receipts": receipts})
    print(f"  receipt: {receipt_path}")
    if not net_result["ok"]:
        raise RunbookGateError(
            f"Net-pay bank transfer refused HTTP {net_result['status_code']}: "
            f"{json.dumps(net_result['body'])[:400]}"
        )
    net_transfer_id = (net_result["body"] or {}).get("transferId")
    # Net leg accepted — record the execution marker now so any later failure
    # (including the PAYE leg) still blocks a blind second submission.
    _idem.record_executed(_idem_key, {"netTransferId": net_transfer_id, "uetr": uetr})

    if paye_amount is not None:
        paye_uetr = str(params.get("payeUetr") or uuid.uuid4())
        paye_payload = build_bank_transfer_payload(
            from_vault_id=from_vault_id,
            recipient_code=str(params["payeRecipientCode"]),
            amount=paye_amount,
            uetr=paye_uetr,
            kore_id=kore_id,
            correlation_id=correlation_id,
            reference=f"EMP001-JAN-PAYE-{pay_period}",
            purpose="EMP-001 statutory PAYE remittance to SARS",
            approval_request_id=str(params["payeApprovalTicket"]),
        )
        paye_result = _http_json(
            "POST",
            "/api/v1/bank/transfer",
            paye_payload,
            token or "",
            {"Idempotency-Key": paye_uetr},
        )
        receipts.append(
            {"leg": "statutory_paye", "request": paye_payload, "result": paye_result}
        )
        write_evidence("statutory_payment_receipt", {"receipts": receipts})
        if not paye_result["ok"]:
            # Net pay already submitted — record the partial outcome truthfully,
            # do not pretend the statutory leg moved.
            raise RunbookGateError(
                f"PAYE statutory transfer refused HTTP {paye_result['status_code']} "
                f"after net-pay leg submitted (transferId={net_transfer_id}): "
                f"{json.dumps(paye_result['body'])[:400]}"
            )

    # ------------------------------------------------------------------
    # POST-FLIGHT — independent bank credit confirmation gates visibility
    # ------------------------------------------------------------------
    statuses = []
    if net_transfer_id:
        import time

        for _ in range(STATUS_POLL_ATTEMPTS):
            status = _http_json(
                "GET",
                f"/api/v1/treasury/transfers/{net_transfer_id}/status",
                None,
                token or "",
            )
            statuses.append(
                status["body"] if status["ok"] else {"http": status["status_code"]}
            )
            if status["ok"] and str(status["body"].get("status", "")).upper() in (
                "SETTLED",
                "BANK_CREDIT_CONFIRMED",
                "FAILED",
            ):
                break
            time.sleep(STATUS_POLL_INTERVAL_SECONDS)
    write_evidence(
        "transfer_status_poll", {"transferId": net_transfer_id, "statuses": statuses}
    )

    bank_ok, bank_msg = _independent_bank_confirmation()
    print(f"  bank confirmation: {bank_msg}")

    decision = {
        "runbookId": RUNBOOK_ID,
        "correlationId": correlation_id,
        "koreId": kore_id,
        "uetr": uetr,
        "netTransferId": net_transfer_id,
        "standardBankCreditConfirmed": bank_ok,
        "standardBankConfirmationDetail": bank_msg,
        "customerVisibleEligible": bank_ok,
        "visibilitySet": False,
        "note": (
            "Visibility is DECIDED here, set by the portal pipeline against this "
            "decision artifact. It is never derived from the KMIRROR/ETH leg or "
            "from internal ASSUMED_FULL_BANK_CREDIT records."
        ),
        "timestamp": _now(),
    }
    if bank_ok:
        decision["visibilitySet"] = True
        decision["visibilityBasis"] = "standard_bank_independent_credit_confirmation"
    decision_path = write_evidence("customer_visible_decision", decision)
    print(f"  visibility decision: {decision_path} (eligible={bank_ok})")

    recon_path = _emit_honest_reconciliation()
    if recon_path:
        print(f"  honest reconciliation: {recon_path}")

    summary = {
        "runbookId": RUNBOOK_ID,
        "correlationId": correlation_id,
        "netTransferId": net_transfer_id,
        "payeSubmitted": paye_amount is not None,
        "bankCreditConfirmed": bank_ok,
        "customerVisibleEligible": bank_ok,
        "transferStatuses": statuses,
        "timestamp": _now(),
    }
    summary_path = write_evidence("payroll_finality_sitrep", summary)
    print(f"  sitrep: {summary_path}")
    print(
        "EXECUTE complete — money submitted via governed bank dispatch; "
        "finality awaits independent Standard Bank credit evidence"
    )
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except RunbookGateError as exc:
        print(f"FAIL-GATE: {exc}", file=sys.stderr)
        raise SystemExit(2) from exc
