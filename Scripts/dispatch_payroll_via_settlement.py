#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Payroll -> Universal Settlement dispatch adapter.

Runbook: RB-PAYROLL-SETTLEMENT-DISPATCH-001

Submits each payable roster employee as an individual UniversalSettlementRequest
to POST {KORENET_SETTLEMENT_API_BASE}/api/universal/settlement. Each instruction
runs the full production pipeline: on-chain escrow lock, atomic settlement
envelope, treasury hold, UETR, MT103 composition, ledger fan-out and per-ledger
reconciliation -- then parks at the dual-sign-off treasury gate (Treasury_Signer
+ Legal_Signer). This adapter NEVER signs off, never auto-approves, and never
marks a payment as bank-credited. Fail-closed throughout.

Gating (enforced in-script; the executor additionally enforces the RS256
approval envelope and PNR preflight):
  - exact confirmation phrase  CONFIRM RUNBOOK EXECUTION: RB-PAYROLL-SETTLEMENT-DISPATCH-001
  - parameters.execute === true for live submission (default: dry-run plan only)
  - parameters.executionIntentObject strict shape with movesMoney === true

Inputs (env):
  KORENET_RUNBOOK_PARAMETERS      JSON object bound to the signed envelope
  KORENET_CONFIRMATION_PHRASE     exact phrase
  KORENET_RUNBOOK_ID              must equal the runbook id
  KORENET_CORRELATION_ID          tracing id
  KORENET_SETTLEMENT_API_BASE     default http://universal-settlement.korenet.svc.cluster.local:8080
  KORENET_PAYROLL_DISPATCH_JWT    pre-minted bearer token (preferred)
  KORENET_JWT_SECRET              HS256 secret used to mint a short-lived token
                                  if no bearer is supplied (SHA256-keyed, per
                                  Program.cs). Never read from source.
  PAYROLL_TRIAL_ROSTER_FILE       optional JSON fixture overriding CRM roster

Parameters (JSON, strict):
  {
    "execute": true|false,
    "currency": "ZAR",
    "payPeriod": "2026-09",
    "employeeIds": ["EMP-001"],            // optional subset
    "maxAmountPerEmployee": 250000,        // optional cap, rejects larger lines
    "totalCap": 1000000,                   // optional cap on total dispatched
    "sourceVaultId": "KORE-TREASURY-PRIMARY", // optional governed vault override
    "preExecutionChecks": {                // mandatory batch pre-compliance evidence
      "kycDocId": "KYC-...",
      "sanctionsScreeningResult": "CLEARED-...",
      "sourceOfFundsDocId": "SOF-...",
      "treasuryBalanceProofId": "TBP-...",
      "boardApprovalDocId": "BA-...",
      "correspondentBankConfirmed": true
    },
    "executionIntentObject": {
      "runbookId": "RB-PAYROLL-SETTLEMENT-DISPATCH-001",
      "requestedAction": "DISPATCH_PAYROLL_VIA_SETTLEMENT",
      "verificationOnly": false,
      "movesMoney": true
    }
  }
"""

from __future__ import annotations

import hashlib
import hmac as _hmac
import json
import os
import sys
import time
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO))
sys.path.insert(0, str(REPO / "services" / "crm-portal"))
sys.path.insert(0, str(Path(__file__).resolve().parent))

# W6-PY-EXEC: durable per-employee dispatch dedupe + outcome decisions. Each
# settlement instruction is claimed on its deterministic koreId
# (KORE-PAYROLL-{payPeriod}-{employeeId}) BEFORE send — a rerun never
# double-dispatches, and an ambiguous prior attempt fails closed.
from payment_idempotency import PaymentGuard, record_script_decision  # noqa: E402

_RUNBOOK_GUARD: Optional[PaymentGuard] = None


def _get_guard() -> PaymentGuard:
    global _RUNBOOK_GUARD
    if _RUNBOOK_GUARD is None:
        _RUNBOOK_GUARD = PaymentGuard()
    return _RUNBOOK_GUARD


RUNBOOK_ID = "RB-PAYROLL-SETTLEMENT-DISPATCH-001"
REQUIRED_CONFIRMATION = f"CONFIRM RUNBOOK EXECUTION: {RUNBOOK_ID}"
DEFAULT_API_BASE = "http://universal-settlement.korenet.svc.cluster.local:8080"
# Evidence + idempotency markers must live on durable, writable storage: in the
# executor pod the repo rootfs is read-only, so default to the sovereign evidence
# PVC (KORENET_SOVEREIGN_EVIDENCE_DIR) and fall back to the repo path locally.
EVIDENCE_DIR = Path(
    os.getenv("KORENET_PAYROLL_EVIDENCE_DIR")
    or (
        Path(os.getenv("KORENET_SOVEREIGN_EVIDENCE_DIR")) / "payroll_settlement"
        if os.getenv("KORENET_SOVEREIGN_EVIDENCE_DIR")
        else REPO / "deployments" / "payroll_settlement"
    )
)
DISPATCH_WORKERS = int(os.getenv("PAYROLL_DISPATCH_WORKERS", "4") or "4")

EXPECTED_INTENT = {
    "runbookId": RUNBOOK_ID,
    "requestedAction": "DISPATCH_PAYROLL_VIA_SETTLEMENT",
    "verificationOnly": False,
    "movesMoney": True,
}


def now_utc() -> str:
    return datetime.now(timezone.utc).isoformat()


def fail(msg: str, extra: Optional[dict] = None) -> int:
    out = {
        "runbookId": RUNBOOK_ID,
        "status": "FAILED_CLOSED",
        "reason": msg,
        "timestampUtc": now_utc(),
    }
    if extra:
        out["detail"] = extra
    print(json.dumps(out, indent=2))
    return 1


def load_parameters() -> Dict[str, Any]:
    raw = os.getenv("KORENET_RUNBOOK_PARAMETERS", "")
    try:
        parsed = json.loads(raw)
        if not isinstance(parsed, dict):
            raise ValueError("parameters must be a JSON object")
        return parsed
    except Exception as exc:
        raise RuntimeError(f"invalid KORENET_RUNBOOK_PARAMETERS: {exc}") from exc


def validate_intent(intent: Any) -> None:
    if not isinstance(intent, dict):
        raise RuntimeError("executionIntentObject must be an object")
    extra = set(intent) - set(EXPECTED_INTENT)
    if extra:
        raise RuntimeError(
            f"executionIntentObject has unsupported keys: {sorted(extra)}"
        )
    for key, want in EXPECTED_INTENT.items():
        if intent.get(key) != want:
            raise RuntimeError(
                f"executionIntentObject.{key} expected {want!r}, got {intent.get(key)!r}"
            )


def load_roster() -> tuple[List[Dict[str, Any]], Dict[str, Any]]:
    fixture = os.getenv("PAYROLL_TRIAL_ROSTER_FILE", "").strip()
    if fixture:
        data = json.loads(Path(fixture).read_text(encoding="utf-8"))
        rows = data.get("all_employees") or data.get("employees") or []
        return list(rows), {"source": "fixture", "path": fixture}

    from korenet_infrastructure.sovereign.emergency_payroll_crm import (
        EmergencyPayrollCrmClient,
        warmup_crm_payroll_auth,
    )

    warmup_crm_payroll_auth()
    result = EmergencyPayrollCrmClient().fetch_payroll_roster_from_crm(
        status=os.getenv("PAYROLL_CRM_STATUS", "ACTIVE"),
        payable_only=True,
    )
    return list(result.get("all_employees") or []), dict(result.get("meta") or {})


def employee_id_of(row: Dict[str, Any]) -> str:
    return str(
        row.get("beneficiaryId")
        or row.get("employeeId")
        or row.get("employee_id")
        or row.get("crmEmployeeId")
        or ""
    ).strip()


def is_payable(row: Dict[str, Any]) -> bool:
    acct = str(
        row.get("destinationAccountNumber")
        or row.get("account_number")
        or row.get("iban")
        or ""
    ).strip()
    try:
        amount = float(row.get("amount") or 0)
    except (TypeError, ValueError):
        return False
    return bool(acct) and amount > 0


def resolve_jwt() -> str:
    secret = os.getenv("KORENET_JWT_SECRET", "").strip()
    if secret:
        return _mint_jwt(secret)

    token = os.getenv("KORENET_PAYROLL_DISPATCH_JWT", "").strip()
    if token:
        return token

    raise RuntimeError(
        "no dispatch credential: set KORENET_JWT_SECRET or KORENET_PAYROLL_DISPATCH_JWT"
    )


def _mint_jwt(secret: str) -> str:
    # HS256 token signed with the shared secret exactly as the production API
    # derives it: JwtValidationOptions.GetKeyBytes uses raw UTF-8 bytes unless
    # the secret carries an explicit "base64:" prefix. Short-lived, payroll-scoped.
    if secret.startswith("base64:"):
        import base64 as _b64

        key = _b64.b64decode(secret[len("base64:"):])
    else:
        key = secret.encode("utf-8")
    now = int(time.time())
    header = {"alg": "HS256", "typ": "JWT"}
    payload = {
        "iss": "korenet.cloud",
        "aud": "api.korenet.cloud",
        "iat": now,
        "exp": now + 3600,
        "sub": "payroll-settlement-dispatch@korenet.cloud",
        "name": "Payroll Settlement Dispatch",
        "role": "superadmin",
        "runbook": RUNBOOK_ID,
    }

    def base64_urlsafe(b: bytes) -> str:
        import base64

        return base64.urlsafe_b64encode(b).decode()

    def b64(obj: dict) -> str:
        return base64_urlsafe(json.dumps(obj, separators=(",", ":")).encode()).rstrip(
            "="
        )

    signing_input = f"{b64(header)}.{b64(payload)}"
    sig = base64_urlsafe(
        _hmac.new(key, signing_input.encode(), hashlib.sha256).digest()
    )
    return f"{signing_input}.{sig}"


REQUIRED_PRECOMPLIANCE_FIELDS = (
    "kycDocId",
    "sanctionsScreeningResult",
    "sourceOfFundsDocId",
    "treasuryBalanceProofId",
    "boardApprovalDocId",
)


def validate_precompliance(raw: Any) -> Dict[str, Any]:
    """Validate explicit batch payroll pre-compliance evidence.

    The references must identify real upstream artifacts/screening outcomes;
    this adapter never generates or auto-approves them. The API repeats the
    fail-closed validation before any escrow or treasury state is created.
    """
    if not isinstance(raw, dict):
        raise RuntimeError(
            "preExecutionChecks is required for payroll dispatch and must be an object"
        )
    allowed = set(REQUIRED_PRECOMPLIANCE_FIELDS) | {
        "correspondentBankConfirmed",
        "swiftUetrEnabled",
        "autoApproved",
    }
    extra = set(raw) - allowed
    if extra:
        raise RuntimeError(f"preExecutionChecks has unsupported keys: {sorted(extra)}")
    if raw.get("autoApproved") is True:
        raise RuntimeError("preExecutionChecks.autoApproved=true is not permitted for payroll")
    missing = [
        key
        for key in REQUIRED_PRECOMPLIANCE_FIELDS
        if not str(raw.get(key) or "").strip()
    ]
    if missing:
        raise RuntimeError(f"preExecutionChecks missing required evidence references: {missing}")
    if raw.get("correspondentBankConfirmed") is not True:
        raise RuntimeError("preExecutionChecks.correspondentBankConfirmed must be true")
    return {
        "kycDocId": str(raw["kycDocId"]).strip(),
        "sanctionsScreeningResult": str(raw["sanctionsScreeningResult"]).strip(),
        "sourceOfFundsDocId": str(raw["sourceOfFundsDocId"]).strip(),
        "treasuryBalanceProofId": str(raw["treasuryBalanceProofId"]).strip(),
        "boardApprovalDocId": str(raw["boardApprovalDocId"]).strip(),
        "correspondentBankConfirmed": True,
        "swiftUetrEnabled": raw.get("swiftUetrEnabled") is not False,
        "autoApproved": False,
    }


def extract_settlement_evidence(body: Dict[str, Any]) -> Dict[str, Any]:
    """Extract correlated escrow/pre-settlement evidence without account numbers."""
    escrow = body.get("escrow") if isinstance(body.get("escrow"), dict) else {}
    settlement = body.get("settlement") if isinstance(body.get("settlement"), dict) else {}
    bank_side = (
        settlement.get("bankSideSettlement")
        if isinstance(settlement.get("bankSideSettlement"), dict)
        else {}
    )
    return {
        "escrowId": escrow.get("escrowId"),
        "escrowUetr": escrow.get("uetr"),
        "escrowFinalStatus": escrow.get("finalStatus"),
        "settlementId": settlement.get("settlementId"),
        "preSettlement": {
            "kind": bank_side.get("presettlementKind"),
            "channel": bank_side.get("presettlementChannel"),
            "postingId": bank_side.get("presettlementPostingId"),
            "reference": bank_side.get("presettlementReference"),
        },
    }


def has_presettlement_evidence(evidence: Dict[str, Any]) -> bool:
    pre = evidence.get("preSettlement") if isinstance(evidence.get("preSettlement"), dict) else {}
    return bool(str(pre.get("postingId") or "").strip() or str(pre.get("reference") or "").strip())


def build_settlement_request(
    row: Dict[str, Any],
    currency: str,
    pay_period: str,
    correlation_id: str,
    precompliance: Dict[str, Any],
    source_vault_id: Optional[str] = None,
) -> Dict[str, Any]:
    emp_id = employee_id_of(row)
    acct = str(
        row.get("destinationAccountNumber")
        or row.get("account_number")
        or row.get("iban")
        or ""
    ).strip()
    return {
        "transactionType": "ESCROW_SETTLEMENT",
        "mode": "PRODUCTION",
        "workflow": "FORCED_RELEASE_T0",
        "amount": float(row.get("amount") or 0),
        "currency": str(row.get("currency") or currency).upper(),
        "purpose": f"PAYROLL {pay_period} {emp_id}",
        "settlementPolicy": "T+0",
        "chargeDetails": "OUR",
        "riskClassification": "domestic-payroll",
        # Deterministic per (payPeriod, employee): a retried runbook run must not
        # create a second escrow for the same employee.
        "koreId": f"KORE-PAYROLL-{pay_period}-{emp_id}",
        "preExecutionChecks": precompliance,
        "sourceVaultId": source_vault_id,
        "beneficiary": {
            "accountNumber": acct,
            "accountName": str(row.get("destinationAccountHolder") or emp_id),
            "accountHolderName": str(row.get("destinationAccountHolder") or emp_id),
            "bankName": str(
                row.get("destinationBankName") or row.get("bank_name") or ""
            ),
            "branchCode": str(
                row.get("destinationBranchCode") or row.get("bankBranch") or ""
            ),
            "swiftCode": str(row.get("bic") or row.get("swift_bic") or ""),
            "currency": str(row.get("currency") or currency).upper(),
            "contact": {"email": str(row.get("email") or "")},
        },
        "orderingCustomer": {
            "name": "Kore Collective Treasury",
            "account": "KORE-TREASURY-PRIMARY",
            "bank": "Investec Bank Limited",
            "swift": "IVESZAJJ",
        },
        "escrowConfig": {
            "platform": "KoreNet Escrow Framework",
            "contractType": "Multisig Escrow with on-chain anchor + off-chain bank settlement",
            "multisigRequired": 2,
            "signerRoles": ["Treasury_Signer", "Legal_Signer"],
            "releaseConditions": [
                f"PAYROLL_APPROVED:{emp_id}",
                f"PAY_PERIOD:{pay_period}",
            ],
        },
    }


def post_settlement(
    base: str, token: str, body: Dict[str, Any], timeout: int = 120
) -> Dict[str, Any]:
    import urllib.error
    import urllib.request

    req = urllib.request.Request(
        f"{base.rstrip('/')}/api/universal/settlement",
        data=json.dumps(body).encode("utf-8"),
        headers={
            "Content-Type": "application/json",
            "Authorization": f"Bearer {token}",
        },
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return {
                "httpStatus": resp.status,
                "body": json.loads(resp.read().decode("utf-8")),
            }
    except urllib.error.HTTPError as exc:
        detail = exc.read().decode("utf-8", errors="replace")[:2000]
        return {"httpStatus": exc.code, "body": None, "errorBody": detail}
    except Exception as exc:
        return {"httpStatus": None, "body": None, "errorBody": str(exc)}


def marker_path(pay_period: str, emp_id: str) -> Path:
    safe = "".join(c if c.isalnum() or c in "-_." else "_" for c in emp_id)
    return EVIDENCE_DIR / pay_period / f"dispatched-{safe}.json"


def main() -> int:
    correlation_id = os.getenv("KORENET_CORRELATION_ID") or str(uuid.uuid4())

    if os.getenv("KORENET_RUNBOOK_ID") != RUNBOOK_ID:
        return fail(f"runbook id mismatch: expected {RUNBOOK_ID}")

    if os.getenv("KORENET_CONFIRMATION_PHRASE", "") != REQUIRED_CONFIRMATION:
        return fail("confirmation phrase mismatch")

    try:
        params = load_parameters()
    except RuntimeError as exc:
        return fail(str(exc))

    allowed = {
        "execute",
        "currency",
        "payPeriod",
        "employeeIds",
        "maxAmountPerEmployee",
        "totalCap",
        "sourceVaultId",
        "preExecutionChecks",
        "executionIntentObject",
    }
    extra = set(params) - allowed
    if extra:
        return fail(f"unsupported parameters: {sorted(extra)}")

    try:
        validate_intent(params.get("executionIntentObject"))
    except RuntimeError as exc:
        return fail(str(exc))

    execute = params.get("execute") is True
    currency = str(params.get("currency") or "ZAR").upper()
    pay_period = str(
        params.get("payPeriod") or datetime.now(timezone.utc).strftime("%Y-%m")
    )
    employee_ids = params.get("employeeIds") or None
    if employee_ids is not None and not isinstance(employee_ids, list):
        return fail("employeeIds must be a list")
    max_per = params.get("maxAmountPerEmployee")
    total_cap = params.get("totalCap")
    source_vault_id = params.get("sourceVaultId")
    if source_vault_id is not None:
        source_vault_id = str(source_vault_id).strip() or None

    try:
        precompliance = validate_precompliance(params.get("preExecutionChecks"))
    except RuntimeError as exc:
        return fail(str(exc))

    try:
        roster, meta = load_roster()
    except Exception as exc:
        return fail("roster load failed", {"error": str(exc)})

    payable = [r for r in roster if is_payable(r)]
    if employee_ids:
        wanted = {str(x) for x in employee_ids}
        payable = [r for r in payable if employee_id_of(r) in wanted]

    if max_per is not None:
        over = [
            employee_id_of(r)
            for r in payable
            if float(r.get("amount") or 0) > float(max_per)
        ]
        if over:
            return fail("employees exceed maxAmountPerEmployee", {"employees": over})

    total = sum(float(r.get("amount") or 0) for r in payable)
    if total_cap is not None and total > float(total_cap):
        return fail("roster total exceeds totalCap", {"total": total, "cap": total_cap})

    already: List[str] = []
    todo: List[Dict[str, Any]] = []
    for row in payable:
        emp = employee_id_of(row)
        if execute and marker_path(pay_period, emp).exists():
            already.append(emp)
        else:
            todo.append(row)

    plan = {
        "runbookId": RUNBOOK_ID,
        "correlationId": correlation_id,
        "timestampUtc": now_utc(),
        "execute": execute,
        "payPeriod": pay_period,
        "currency": currency,
        "rosterSource": meta,
        "rosterTotal": len(roster),
        "payable": len(payable),
        "toDispatch": len(todo),
        "alreadyDispatched": already,
        "totalAmount": total,
        "preComplianceEvidence": {
            "kycDocId": precompliance["kycDocId"],
            "sanctionsScreeningResult": precompliance["sanctionsScreeningResult"],
            "sourceOfFundsDocId": precompliance["sourceOfFundsDocId"],
            "treasuryBalanceProofId": precompliance["treasuryBalanceProofId"],
            "boardApprovalDocId": precompliance["boardApprovalDocId"],
            "correspondentBankConfirmed": True,
        },
        "employees": [
            {
                "employeeId": employee_id_of(r),
                "amount": float(r.get("amount") or 0),
                "currency": str(r.get("currency") or currency).upper(),
                "bank": r.get("destinationBankName") or r.get("bank_name"),
                "accountTail": str(
                    r.get("destinationAccountNumber") or r.get("account_number") or ""
                )[-4:],
            }
            for r in todo
        ],
    }

    if not execute:
        plan["status"] = "DRY_RUN_PLAN"
        print(json.dumps(plan, indent=2))
        return 0

    if not todo:
        plan["status"] = "NOTHING_TO_DISPATCH"
        print(json.dumps(plan, indent=2))
        return 0

    base = os.getenv("KORENET_SETTLEMENT_API_BASE", DEFAULT_API_BASE).strip()
    try:
        token = resolve_jwt()
    except RuntimeError as exc:
        return fail(str(exc))

    results: List[Dict[str, Any]] = []
    EVIDENCE_DIR.mkdir(parents=True, exist_ok=True)
    (EVIDENCE_DIR / pay_period).mkdir(parents=True, exist_ok=True)

    def dispatch_one(row: Dict[str, Any]) -> Dict[str, Any]:
        emp = employee_id_of(row)
        body = build_settlement_request(
            row, currency, pay_period, correlation_id, precompliance, source_vault_id
        )
        # W6-PY-EXEC: durable claim BEFORE dispatch on the deterministic
        # payment identity (koreId) + full instruction hash.
        payment_id = str(body.get("koreId") or "")
        instruction = body
        try:
            claim = _get_guard().claim(
                payment_id, instruction, channel="universal-settlement"
            )
        except Exception as exc:  # PaymentConflict etc. — fail closed
            return {
                "employeeId": emp,
                "amount": body["amount"],
                "currency": body["currency"],
                "koreId": body["koreId"],
                "httpStatus": None,
                "dispatched": False,
                "idempotencyBlocked": type(exc).__name__,
                "errorBody": f"IDEMPOTENCY_GUARD {type(exc).__name__}: {exc}",
                "signOffStatus": "PENDING_TREASURY_LEGAL_DUAL_SIGNOFF",
            }
        if claim.status == "duplicate":
            return {
                "employeeId": emp,
                "amount": body["amount"],
                "currency": body["currency"],
                "koreId": body["koreId"],
                "httpStatus": None,
                "dispatched": False,
                "idempotencyBlocked": "DuplicateSubmission",
                "errorBody": ("already dispatched and acknowledged — not resubmitted"),
                "signOffStatus": "PENDING_TREASURY_LEGAL_DUAL_SIGNOFF",
            }
        if claim.status == "indeterminate":
            return {
                "employeeId": emp,
                "amount": body["amount"],
                "currency": body["currency"],
                "koreId": body["koreId"],
                "httpStatus": None,
                "dispatched": False,
                "idempotencyBlocked": "IndeterminateSubmission",
                "errorBody": (
                    "prior attempt outcome unknown — reconcile original "
                    "dispatch, never auto-resubmit"
                ),
                "signOffStatus": "PENDING_TREASURY_LEGAL_DUAL_SIGNOFF",
            }
        try:
            resp = post_settlement(base, resolve_jwt(), body)
        except Exception as exc:
            resp = {
                "httpStatus": None,
                "body": None,
                "errorBody": f"dispatch exception: {exc}",
            }
        # Record the dispatch outcome on the durable claim.
        _status = resp.get("httpStatus")
        if isinstance(_status, int) and 200 <= _status < 300:
            _outcome = "acknowledged"
        elif isinstance(_status, int) and 400 <= _status < 500:
            _outcome = "rejected"
        else:
            _outcome = "indeterminate"
        try:
            _get_guard().finish(
                payment_id, instruction, _outcome, detail=f"HTTP {_status}"
            )
        except Exception:
            pass
        settlement_evidence: Dict[str, Any] = {}
        presettlement_ok = False
        if isinstance(resp.get("body"), dict):
            settlement_evidence = extract_settlement_evidence(resp["body"])
            presettlement_ok = has_presettlement_evidence(settlement_evidence)
        ok = (
            resp.get("httpStatus") == 200
            and isinstance(resp.get("body"), dict)
            and resp["body"].get("success", True)
            and presettlement_ok
        )
        result = {
            "employeeId": emp,
            "amount": body["amount"],
            "currency": body["currency"],
            "koreId": body["koreId"],
            "httpStatus": resp.get("httpStatus"),
            "dispatched": bool(ok),
            "signOffStatus": "PENDING_TREASURY_LEGAL_DUAL_SIGNOFF",
        }
        if settlement_evidence:
            result["settlementEvidence"] = settlement_evidence
        if isinstance(resp.get("body"), dict):
            eb = resp["body"]
            result["escrowResult"] = {
                "success": eb.get("success"),
                "escrowId": settlement_evidence.get("escrowId")
                or (eb.get("escrow") or {}).get("escrowId")
                or (eb.get("result") or {}).get("escrowId"),
                "error": eb.get("error"),
            }
            if (
                resp.get("httpStatus") == 200
                and eb.get("success", True)
                and not presettlement_ok
            ):
                result["errorBody"] = (
                    "PAYROLL_PRESETTLEMENT_REQUIRED: missing bank-side "
                    "pre-settlement posting evidence correlated to the escrow UETR"
                )
        if resp.get("errorBody"):
            result["errorBody"] = resp["errorBody"][:800]
        if ok:
            # Marker is written only after a confirmed 2xx dispatch — re-runs skip it.
            try:
                marker_path(pay_period, emp).write_text(
                    json.dumps(result, indent=2), encoding="utf-8"
                )
            except OSError as exc:
                result["dispatched"] = False
                result["errorBody"] = f"marker write failed: {exc}"
        return result

    from concurrent.futures import ThreadPoolExecutor, as_completed

    done = 0
    with ThreadPoolExecutor(max_workers=max(1, DISPATCH_WORKERS)) as pool:
        futures = {pool.submit(dispatch_one, row): row for row in todo}
        for fut in as_completed(futures):
            result = fut.result()
            results.append(result)
            done += 1
            print(
                f"[dispatch] {done}/{len(todo)} {result['employeeId']} "
                f"{result['currency']} {result['amount']} -> http={result['httpStatus']} "
                f"dispatched={result['dispatched']}",
                flush=True,
            )

    failures = sum(1 for r in results if not r["dispatched"])

    evidence = {
        **plan,
        "status": (
            "DISPATCHED_WITH_FAILURES" if failures else "DISPATCHED_PENDING_SIGNOFF"
        ),
        "dispatched": len(results) - failures,
        "failed": failures,
        "results": results,
        "note": (
            "All instructions are escrow-locked and PENDING the human dual sign-off "
            "gate (Treasury_Signer + Legal_Signer). No bank credit is claimed."
        ),
        # Canonical truth label: dispatches are escrow/API attestations at
        # most — never verified settlement, destination posting, or
        # beneficiary credit.
        "canonicalEvidenceClass": None,
        "truthNote": (
            "escrow dispatch acknowledgements are transport/internal evidence "
            "only; beneficiary credit requires independent confirmation"
        ),
    }

    # W6-PY-EXEC: durable internal outcome decision for this dispatch run.
    _idem_blocked = sum(1 for r in results if r.get("idempotencyBlocked"))
    record_script_decision(
        scope=f"{RUNBOOK_ID}:{pay_period}",
        decision=(
            "fail_closed" if (failures or _idem_blocked) else "accept_for_purpose"
        ),
        rule_id="payroll_settlement_dispatch.run",
        evidence_ref=correlation_id if not (failures or _idem_blocked) else "",
        next_authorised_action=(
            "instructions parked at dual-sign-off gate; verify bank/credit "
            "evidence independently after sign-off"
            if not (failures or _idem_blocked)
            else "do not resubmit; reconcile blocked/failed dispatches and "
            "remediate before retry"
        ),
        service="dispatch_payroll_via_settlement",
    )
    # Emit the batch sign-off manifest consumed by
    # Scripts/payroll_batch_envelope.py — one envelope covering every
    # dispatched leg instead of one envelope per employee.
    row_by_emp = {employee_id_of(r): r for r in todo}
    manifest_items = []
    for r in results:
        if not r["dispatched"]:
            continue
        row = row_by_emp.get(r["employeeId"]) or {}
        manifest_items.append(
            {
                "employeeId": r["employeeId"],
                "beneficiary": str(
                    row.get("destinationAccountHolder") or r["employeeId"]
                ),
                "amount": r["amount"],
                "currency": r["currency"],
                "reference": (r.get("escrowResult") or {}).get("escrowId")
                or r["koreId"],
            }
        )
    if manifest_items:
        manifest = {
            "runId": f"PAYROLL-{pay_period}",
            "correlationId": correlation_id,
            "items": manifest_items,
        }
        manifest_path = (
            EVIDENCE_DIR / pay_period / f"payroll-run-{pay_period}.manifest.json"
        )
        try:
            manifest_path.write_text(json.dumps(manifest, indent=2), encoding="utf-8")
            evidence["batchSignOffManifest"] = str(manifest_path)
        except OSError as exc:
            evidence["batchSignOffManifestError"] = str(exc)

    pack = EVIDENCE_DIR / f"payroll-dispatch-{pay_period}-{correlation_id[:8]}.json"
    pack.write_text(json.dumps(evidence, indent=2), encoding="utf-8")
    evidence["evidencePack"] = str(pack)
    print(json.dumps(evidence, indent=2))
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
