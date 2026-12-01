#!/usr/bin/env python3
"""EFG LU SWIFT pacs.008 / MT103 submission for USD 10,000,000.00.

RB-EFG-LU-SWIFT-SUBMIT-001 — prepares and (only when every spec precondition
holds) submits a single ISO 20022 pacs.008.001.08 instruction to EFG Bank
(Luxembourg) S.A. over a bank-issued channel.

Fail-closed invariants (each terminal, none waivable):
- DEBTOR_ACCOUNT_DEFINED / FUNDS_EVIDENCED_BY_STATEMENT /
  DEBTOR_MANDATE_ON_FILE: debtor vault, account, BIC, statement evidence
  sha256 and mandate reference must all be supplied — none are defaulted.
- BENEFICIARY_INDEPENDENTLY_VERIFIED / ACCOUNT_HOLDER_RESOLVED /
  SOURCE_DOCUMENT_AUTHENTICITY: a beneficiaryVerificationRef naming the
  independent confirmation channel must be supplied; the self-asserted
  statement image corroborates nothing.
- FX_HANDLING_DEFINED: fxHandling parameter required (USD account at EFG or
  recorded conversion terms).
- CONFIRMATION_PATH_DEFINED: confirmationPath parameter required.
- TRANSMISSION_ENABLED: EFG_LU_H2H_ENABLED must equal "true".
- UETR_NOT_PREVIOUSLY_SUBMITTED: UETR uniqueness enforced via the submission
  register (KORENET_EVIDENCE_DIR/efg-lu-submission-register.json); a repeated
  UETR is refused, never re-sent.
- No transport endpoint configured (EFG_LU_SUBMISSION_ENDPOINT) -> the
  prepared message is emitted with status PREPARED_BLOCKED, never fabricated
  as submitted.
- zeroAutomaticRetries / unknownOutcomeIsTerminal: any transport error is
  terminal and reported UNKNOWN, never retried.
"""

from __future__ import annotations

import hashlib
import json
import os
import sys
import uuid
from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

RUNBOOK_ID = "RB-EFG-LU-SWIFT-SUBMIT-001"
EXPECTED_PHRASE = f"CONFIRM RUNBOOK EXECUTION: {RUNBOOK_ID}"
EVIDENCE_DIR = Path(os.environ.get("KORENET_EVIDENCE_DIR", ".tmp/evidence"))
REGISTER_PATH = EVIDENCE_DIR / "efg-lu-submission-register.json"

EXPECTED_AMOUNT = Decimal("10000000.00")
EXPECTED_CURRENCY = "USD"
EXPECTED_CREDITOR_BIC = "EFGBLULL"
EXPECTED_BENEFICIARY_NAME = "BHIVARE DIPAK JAYSING"
UETR_RE = r"^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$"

REQUIRED_PARAMS = [
    "uetr", "koreId", "amount", "currency",
    "debtorVaultId", "debtorAccount", "debtorBic",
    "creditorIban", "creditorName", "creditorBic",
    "instructionFingerprint", "statementEvidenceSha256",
    "beneficiaryVerificationRef", "fxHandling", "remittanceInformation",
    "debtorMandateRef", "confirmationPath",
]

import re


def emit(status: str, correlation_id: str, reason: str, **extra: object) -> None:
    print(
        json.dumps(
            {
                "eventType": "efg.lu.swift.submit",
                "timestampUtc": datetime.now(timezone.utc).isoformat(),
                "runbookId": RUNBOOK_ID,
                "correlationId": correlation_id,
                "causationId": correlation_id,
                "status": status,
                "reason": reason,
                **extra,
            },
            sort_keys=True,
        ),
        flush=True,
    )


def load_register() -> dict:
    if REGISTER_PATH.exists():
        try:
            return json.loads(REGISTER_PATH.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            raise RuntimeError("submission register is unreadable; refusing to risk a resend")
    return {"submittedUetrs": []}


def sha256_text(value: str) -> str:
    return hashlib.sha256(value.encode("utf-8")).hexdigest()


def build_pacs008(params: dict) -> str:
    """Deterministic pacs.008.001.08 FIToFICustomerCreditTransfer document."""
    uetr = params["uetr"]
    amount = params["amount"]
    debtor = params["debtorAccount"]
    creditor = params["creditorIban"]
    remittance = params["remittanceInformation"]
    return (
        '<?xml version="1.0" encoding="UTF-8"?>'
        '<Document xmlns="urn:iso:std:iso:20022:tech:xsd:pacs.008.001.08">'
        "<FIToFICstmrCdtTrf><GrpHdr>"
        f"<MsgId>{uetr}</MsgId>"
        f"<CreDtTm>{datetime.now(timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')}</CreDtTm>"
        "<NbOfTxs>1</NbOfTxs>"
        "</GrpHdr><CdtTrfTxInf>"
        f"<PmtId><EndToEndId>{uetr}</EndToEndId><UETR>{uetr}</UETR></PmtId>"
        f'<Amt><InstdAmt Ccy="{params["currency"]}">{amount}</InstdAmt></Amt>'
        f"<Dbtr><Nm>{params['debtorBic']}</Nm></Dbtr>"
        f"<DbtrAcct><Id><Othr><Id>{debtor}</Id></Othr></Id></DbtrAcct>"
        f"<CdtrAgt><FinInstnId><BICFI>{params['creditorBic']}</BICFI></FinInstnId></CdtrAgt>"
        f"<Cdtr><Nm>{params['creditorName']}</Nm></Cdtr>"
        f"<CdtrAcct><Id><IBAN>{creditor}</IBAN></Id></CdtrAcct>"
        f"<RmtInf><Ustrd>{remittance}</Ustrd></RmtInf>"
        "</CdtTrfTxInf></FIToFICstmrCdtTrf></Document>"
    )


def submit(document: str, correlation_id: str) -> dict:
    endpoint = os.environ.get("EFG_LU_SUBMISSION_ENDPOINT", "")
    if not endpoint:
        return {"submitted": False, "blockedReason": "EFG_LU_SUBMISSION_ENDPOINT unset"}
    if not endpoint.startswith("https://"):
        raise RuntimeError("EFG_LU_SUBMISSION_ENDPOINT must be https")
    client_cert = os.environ.get("EFG_LU_H2H_CLIENT_CERT", "")
    auth_ref = os.environ.get("EFG_LU_H2H_AUTH_REF", "")
    if not client_cert or not auth_ref:
        return {"submitted": False, "blockedReason": "H2H client cert/auth reference unset"}
    request = Request(
        endpoint,
        data=document.encode("utf-8"),
        headers={
            "Content-Type": "application/xml",
            "X-Correlation-ID": correlation_id,
            "X-Auth-Ref": auth_ref,
        },
        method="POST",
    )
    try:
        with urlopen(request, timeout=120) as response:
            body = response.read().decode("utf-8", errors="replace")
            return {
                "submitted": response.status in (200, 201, 202),
                "httpStatus": response.status,
                "transportReceiptId": response.headers.get("X-Receipt-Id"),
                "responseSha256": sha256_text(body),
            }
    except HTTPError as exc:
        # terminal, never retried
        return {"submitted": False, "httpStatus": exc.code,
                "unknownOutcome": True, "terminalReason": f"HTTP {exc.code}"}
    except (URLError, TimeoutError) as exc:
        return {"submitted": False, "unknownOutcome": True,
                "terminalReason": f"transport error: {exc}"}


def main() -> int:
    correlation_id = os.environ.get("KORENET_CORRELATION_ID", "") or str(uuid.uuid4())
    if os.environ.get("KORENET_RUNBOOK_ID") not in ("", RUNBOOK_ID):
        emit("FAILED", correlation_id, "runbookId binding mismatch")
        return 2
    phrase = os.environ.get("KORENET_CONFIRMATION_PHRASE") or os.environ.get(
        "EFG_LU_CONFIRM_PHRASE", ""
    )
    if phrase != EXPECTED_PHRASE:
        emit("REJECTED", correlation_id, "confirmation phrase mismatch")
        return 2

    try:
        params = json.loads(os.environ.get("KORENET_RUNBOOK_PARAMETERS", "{}"))
    except json.JSONDecodeError:
        emit("FAILED", correlation_id, "KORENET_RUNBOOK_PARAMETERS is not JSON")
        return 2

    missing = [p for p in REQUIRED_PARAMS if not params.get(p)]
    if missing:
        emit("BLOCKED", correlation_id, "required parameters absent", missing=missing)
        return 2

    uetr = str(params["uetr"]).lower()
    if not re.fullmatch(UETR_RE, uetr):
        emit("BLOCKED", correlation_id, "uetr must be a UUID")
        return 2
    try:
        amount = Decimal(str(params["amount"]))
    except InvalidOperation:
        emit("BLOCKED", correlation_id, "amount is not numeric")
        return 2
    if amount != EXPECTED_AMOUNT or params["currency"] != EXPECTED_CURRENCY:
        emit("BLOCKED", correlation_id, "amount/currency deviates from the sealed instruction",
             expected=f"{EXPECTED_CURRENCY} {EXPECTED_AMOUNT}")
        return 2
    if params["creditorBic"] != EXPECTED_CREDITOR_BIC:
        emit("BLOCKED", correlation_id, "creditorBic must be EFGBLULL")
        return 2
    if params["creditorName"].strip().upper() != EXPECTED_BENEFICIARY_NAME:
        emit("BLOCKED", correlation_id, "creditorName does not resolve to the verified account holder")
        return 2
    if os.environ.get("EFG_LU_H2H_ENABLED", "").lower() != "true":
        emit("BLOCKED", correlation_id, "TRANSMISSION_ENABLED precondition unmet (EFG_LU_H2H_ENABLED)")
        return 2

    register = load_register()
    if uetr in register["submittedUetrs"]:
        emit("REFUSED", correlation_id, "UETR already submitted; replay refused", uetr=uetr)
        return 2

    document = build_pacs008(params)
    message_sha256 = sha256_text(document)
    outcome = submit(document, correlation_id)

    evidence = {
        "preparedMessageSha256": message_sha256,
        "uetr": uetr,
        "instructionFingerprint": params["instructionFingerprint"],
        "statementEvidenceSha256": params["statementEvidenceSha256"],
        "beneficiaryVerificationRef": params["beneficiaryVerificationRef"],
        "debtorMandateRef": params["debtorMandateRef"],
        "fxHandling": params["fxHandling"],
        "confirmationPath": params["confirmationPath"],
        **outcome,
    }

    if outcome.get("unknownOutcome"):
        emit("UNKNOWN_TERMINAL", correlation_id,
             outcome.get("terminalReason", "transport failure"), evidence=evidence)
        return 3  # distinct exit: unknown outcome, DO NOT RESEND
    if not outcome["submitted"]:
        emit("PREPARED_BLOCKED", correlation_id,
             outcome.get("blockedReason", "submission channel unavailable"),
             evidence=evidence)
        return 2

    register["submittedUetrs"].append(uetr)
    REGISTER_PATH.parent.mkdir(parents=True, exist_ok=True)
    REGISTER_PATH.write_text(json.dumps(register, indent=2), encoding="utf-8")
    emit("SUBMITTED", correlation_id, "transport receipt recorded",
         evidence=evidence, registerPath=str(REGISTER_PATH))
    return 0


if __name__ == "__main__":
    sys.exit(main())
