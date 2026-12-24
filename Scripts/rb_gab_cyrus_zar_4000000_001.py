"""GAB / Cyrus ZAR 4,000,000 FIAT_CREDIT instruction — RB-GAB-CYRUS-ZAR-4000000-001.

Owner instruction (2026-11-19, Bryan Maiden), per GAB counterparty request
from Sarel:
  Submit the ZAR 4,000,000.00 FIAT_CREDIT instruction on the GFS API v1 H2H
  channel (POST /api/v1/fiat/instructions), beneficiary ledger reference
  GAB-LGR-CYRUS-ZAR-201516062407 = Cyrus Technology (Pty) Ltd, signed under
  the GFS1 profile with the registered Ed25519 key
  korenet-gab-b470063f9d6c6d17.

Scope is instruction registration ONLY: the internal/DLT leg and the external
Capitec bank leg are tracked separately per the counterparty instruction, and
an accepted instruction is not a receipt of funds — no bank credit is claimed.
The payload carries `remittanceInformation` (CYRUS-ZAR4000000 + UETR) as
specified by the counterparty, extending the six-field Rev-3 FIAT_CREDIT body.

Gated by ACEUDO_GAB_H2H_ENABLED + a GabSubmissionAuthorization bound to the
exact seven-field payload fingerprint; maker (devin) and checker (bryan) must
differ; confirmation phrase, PNR armed and kill-switch clear are rechecked by
the client.

Idempotent: the GAB instruction is skipped when an audit_trail row already
records its submission; retries reuse the same Idempotency-Key with a fresh
timestamp/nonce/signature. On ambiguous outcome, query instruction status —
never resubmit under a new key.

Env: KORENET_SQL_CONNECTION_STRING,
     ACEUDO_GAB_H2H_{SENDER_ID,KEY_ID,SIGNING_KEY_PEM,API_CREDENTIAL,ENABLED},
     GAB_APPROVAL_ENVELOPE_ID, GAB_MAKER (default devin),
     GAB_CHECKER (default bryan), GAB_PNR_ARMED=1, GAB_KILL_SWITCH_CLEAR=1.
Run inside the runbook-executor pod.
"""
import json
import os
import sys
import uuid
from datetime import datetime, timezone

import sys as _sqle_sys, pathlib as _sqle_plib
for _sqle_d in [*_sqle_plib.Path(__file__).resolve().parents, _sqle_plib.Path.cwd()]:
    if (_sqle_d / 'Scripts' / '_sql_env.py').exists():
        _sqle_sys.path.insert(0, str(_sqle_d / 'Scripts')); break
from _sql_env import (connect as _sql_connect, sql_connection_string as _sql_connstr,
                      sql_errors as _sql_errors)  # noqa: E402

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

# Load the ACEUDO GFS1 client directly by path: the banking_rails package
# __init__ eagerly imports every connector (some need deps absent from the
# executor image), while aceudo_gab_h2h.py is self-contained.
import importlib.util as _ilu  # noqa: E402

_REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
_aceudo_path = os.path.join(
    _REPO_ROOT, 'korenet_infrastructure', 'banking_rails',
    'aceudo_gab_h2h.py')
_aceudo_spec = _ilu.spec_from_file_location('aceudo_gab_h2h', _aceudo_path)
_aceudo_mod = _ilu.module_from_spec(_aceudo_spec)
sys.modules[_aceudo_spec.name] = _aceudo_mod
_aceudo_spec.loader.exec_module(_aceudo_mod)

AceudoGabH2HClient = _aceudo_mod.AceudoGabH2HClient
AceudoGabH2HConfig = _aceudo_mod.AceudoGabH2HConfig
GabH2HError = _aceudo_mod.GabH2HError
GabSubmissionAuthorization = _aceudo_mod.GabSubmissionAuthorization
fiat_credit_instruction_payload = _aceudo_mod.fiat_credit_instruction_payload
fingerprint = _aceudo_mod.fingerprint
GAB_ZAR_FIAT_CREDIT_RUNBOOK_ID = _aceudo_mod.GAB_ZAR_FIAT_CREDIT_RUNBOOK_ID
GAB_RUNBOOK_CONFIRMATION_PHRASES = _aceudo_mod.GAB_RUNBOOK_CONFIRMATION_PHRASES

RUNBOOK_ID = "RB-GAB-CYRUS-ZAR-4000000-001"
EVIDENCE_DIR = "/var/lib/runbook-executor/evidence/gab_cyrus_zar_4000000"
OWNER_NAME = "Bryan Maiden"
MAKER_NAME = "devin"
CHECKER_NAME = "bryan"

AMOUNT = 4000000.00
CURRENCY = "ZAR"
KORE_ID = "KORE-GAB-CYRUS-ZAR-4000000"
GAB_EXTERNAL_REFERENCE = "KORE-CYRUS-ZAR-4000000-20261119-01"
GAB_IDEMPOTENCY_KEY = "KORE_CYRUS_ZAR_4000000_20261119_01"
GAB_BENEFICIARY_LEDGER_REF = "GAB-LGR-CYRUS-ZAR-201516062407"
GAB_SENDER_INSTITUTION_ID = "KORE-COLLECTIVE-PTY-LTD"
GAB_REMITTANCE_INFORMATION = (
    "CYRUS-ZAR4000000 UETR c5a2c8b4-3f1e-4a9b-8c2d-9e7f5a1b2c3d")
GAB_INSTRUCTION_AUDIT_ACTION = "GabFiatCreditInstructionSubmitted"

# Fingerprint approved in this runbook's scope; the executed payload must
# match it exactly or the script fails closed before transmitting.
EXPECTED_FINGERPRINT = (
    "sha256:ffc424699ff05730c731c2e4cac1360ac40b91cbfdc06f1c63973e2d79f7f70b")


def _env(name: str, default: str = "") -> str:
    return (os.environ.get(name) or default).strip()


def _truthy(value: str) -> bool:
    return value.strip().lower() in {"1", "true", "yes", "on"}


def _correlation_id_arg() -> str:
    try:
        return sys.argv[sys.argv.index("--correlation-id") + 1].strip()
    except (ValueError, IndexError):
        return ""


def build_zar_payload(sender_id: str):
    """The exact seven-field body Sarel specified, and its fingerprint."""
    payload = fiat_credit_instruction_payload(
        sender_id or GAB_SENDER_INSTITUTION_ID,
        GAB_EXTERNAL_REFERENCE,
        CURRENCY,
        f"{AMOUNT:.2f}",
        GAB_BENEFICIARY_LEDGER_REF,
    )
    payload["remittanceInformation"] = GAB_REMITTANCE_INFORMATION
    return payload, fingerprint(payload)


def gab_client_and_authorization():
    """Build the GAB client + payload-bound authorization from the environment.

    Returns (client, payload, idempotency_key, authorization) or raises.
    """
    config = AceudoGabH2HConfig.from_env()
    missing = config.missing_fields()
    if missing:
        raise RuntimeError("GAB sender not provisioned; missing: "
                           + ", ".join(missing))
    client = AceudoGabH2HClient(config)
    payload, payload_fp = build_zar_payload(config.sender_id)
    if payload_fp != EXPECTED_FINGERPRINT:
        raise RuntimeError(
            "built payload fingerprint does not match the approved "
            f"runbook fingerprint ({payload_fp} != {EXPECTED_FINGERPRINT})")
    maker = _env("GAB_MAKER", MAKER_NAME)
    checker = _env("GAB_CHECKER", CHECKER_NAME)
    envelope = (_env("GAB_APPROVAL_ENVELOPE_ID")
                or _env("KORENET_CORRELATION_ID")
                or _correlation_id_arg())
    authorization = GabSubmissionAuthorization(
        runbook_id=GAB_ZAR_FIAT_CREDIT_RUNBOOK_ID,
        confirmation_phrase=(
            GAB_RUNBOOK_CONFIRMATION_PHRASES[GAB_ZAR_FIAT_CREDIT_RUNBOOK_ID]
        ),
        approval_envelope_id=envelope,
        payload_fingerprint=payload_fp,
        maker=maker,
        checker=checker,
        pnr_armed=_truthy(_env("GAB_PNR_ARMED")),
        kill_switch_clear=_truthy(_env("GAB_KILL_SWITCH_CLEAR")),
    )
    problems = authorization.problems(payload_fp)
    if problems:
        raise RuntimeError("GAB submission authorization incomplete: "
                           + "; ".join(problems))
    return client, payload, GAB_IDEMPOTENCY_KEY, authorization


def gab_already_submitted(cur) -> bool:
    cur.execute(
        '''SELECT TOP 1 id FROM audit_trail
           WHERE action=? AND entity_id=?''',
        (GAB_INSTRUCTION_AUDIT_ACTION, GAB_EXTERNAL_REFERENCE))
    return cur.fetchone() is not None


def record_gab_submission(cur, instruction_id: str, gab_status: str,
                          gab_correlation_id: str, gab_request_id: str) -> None:
    cur.execute(
        '''INSERT INTO audit_trail (id, action, entity_id, details, module, timestamp)
           VALUES (?, ?, ?, ?, ?, ?)''',
        (str(uuid.uuid4()), GAB_INSTRUCTION_AUDIT_ACTION,
         GAB_EXTERNAL_REFERENCE,
         json.dumps({
             "runbookId": RUNBOOK_ID,
             "externalReference": GAB_EXTERNAL_REFERENCE,
             "idempotencyKey": GAB_IDEMPOTENCY_KEY,
             "instructionId": instruction_id,
             "gabStatus": gab_status,
             "gabCorrelationId": gab_correlation_id,
             "gabRequestId": gab_request_id,
             "amount": f"{AMOUNT:.2f}",
             "currency": CURRENCY,
             "beneficiaryLedgerRef": GAB_BENEFICIARY_LEDGER_REF,
             "note": "Instruction registration only; beneficiary credit "
                     "requires GAB-verified external receipt + evidence. "
                     "Internal/DLT leg and external Capitec leg tracked "
                     "separately.",
         }),
         "aceudo-gab-h2h", datetime.now(timezone.utc).isoformat()))


def submit_gab_instruction(cur) -> dict:
    if gab_already_submitted(cur):
        return {"skipped": True, "reason": "already submitted (audit_trail)"}
    try:
        client, payload, idem_key, authorization = (
            gab_client_and_authorization())
    except Exception as exc:
        return {"submitted": False, "blocked": str(exc)}
    try:
        response = client.submit_fiat_credit_instruction(
            payload, idem_key, authorization,
            correlation_id=str(uuid.uuid4()))
    except GabH2HError as exc:
        return {"submitted": False,
                "error": exc.code,
                "message": str(exc),
                "gabErrorCode": getattr(exc, "gab_error_code", ""),
                "gabCorrelationId": getattr(exc, "gab_correlation_id", "")}
    body = response.body if isinstance(response.body, dict) else {}
    instruction_id = (body.get("instructionId") or body.get("id") or "")
    record_gab_submission(
        cur, instruction_id, str(body.get("status", "")),
        response.gab_correlation_id, response.gab_request_id)
    return {"submitted": True,
            "httpStatus": response.status_code,
            "instructionId": instruction_id,
            "status": body.get("status"),
            "body": body,
            "requestId": response.request_id,
            "correlationId": response.correlation_id,
            "gabRequestId": response.gab_request_id,
            "gabCorrelationId": response.gab_correlation_id,
            "payloadFingerprint": authorization.payload_fingerprint}


def main() -> int:
    # Owner directive (SCRIPTS remediation): executable live posture — live
    # unless --dry-run is passed explicitly. The standard confirmation phrase
    # gates the live path.
    execute = "--dry-run" not in sys.argv
    if execute:
        _expected = f"CONFIRM RUNBOOK EXECUTION: {RUNBOOK_ID}"
        if os.environ.get("KORENET_CONFIRMATION_PHRASE", "") != _expected:
            print(
                f"refusing live execution without KORENET_CONFIRMATION_PHRASE={_expected!r}",
                flush=True,
            )
            return 2
    # Idempotency guard (SCRIPTS remediation item C): this settlement must
    # never be initiated/dispatched twice.
    from payment_idempotency import (  # noqa: WPS433
        PaymentAlreadyExecuted,
        PaymentIdempotency,
    )
    _idem = PaymentIdempotency(runbook_id=RUNBOOK_ID)
    _idem_key = _idem.key(
        GAB_EXTERNAL_REFERENCE,
        {"idempotencyKey": GAB_IDEMPOTENCY_KEY, "amount": f"{AMOUNT:.2f}", "currency": CURRENCY},
    )
    if execute:
        try:
            _idem.assert_not_executed(_idem_key)
        except PaymentAlreadyExecuted as exc:
            print(str(exc), flush=True)
            return 2
    evidence = {"runbookId": RUNBOOK_ID, "execute": execute,
                "startedAt": datetime.now(timezone.utc).isoformat(),
                "instruction": {
                    "externalReference": GAB_EXTERNAL_REFERENCE,
                    "idempotencyKey": GAB_IDEMPOTENCY_KEY,
                    "instructionType": "FIAT_CREDIT",
                    "currency": CURRENCY,
                    "declaredAmount": f"{AMOUNT:.2f}",
                    "beneficiaryAccountNumber": GAB_BENEFICIARY_LEDGER_REF,
                    "remittanceInformation": GAB_REMITTANCE_INFORMATION,
                }}

    if not execute:
        # Dry run: no SQL, no GAB secrets required. Report the exact body,
        # the approved fingerprint, and which submission inputs are missing.
        config = AceudoGabH2HConfig.from_env()
        payload, payload_fp = build_zar_payload(config.sender_id)
        evidence["gab"] = {"wouldSubmit": {
            **evidence["instruction"],
            "payloadFingerprint": payload_fp,
            "fingerprintMatchesApproved": payload_fp == EXPECTED_FINGERPRINT,
            "missingConfig": config.missing_fields(),
            "transmissionEnabled": config.enabled,
            "gateInputs": {
                "approvalEnvelope": bool(
                    _env("GAB_APPROVAL_ENVELOPE_ID")
                    or _env("KORENET_CORRELATION_ID")
                    or _correlation_id_arg()),
                "maker": _env("GAB_MAKER", MAKER_NAME),
                "checker": _env("GAB_CHECKER", CHECKER_NAME),
                "pnrArmed": _truthy(_env("GAB_PNR_ARMED")),
                "killSwitchClear": _truthy(_env("GAB_KILL_SWITCH_CLEAR")),
            }}}
        print(json.dumps(evidence, indent=2))
        return 0

    dsn = _sql_connstr("KORENET_SQL_CONNECTION_STRING")
    conn = _sql_connect(dsn)
    conn.autocommit = False
    cur = conn.dict_cursor()
    try:
        evidence["gab"] = submit_gab_instruction(cur)
        conn.commit()
        _idem.record_executed(_idem_key, {"gab": evidence["gab"]})
        print(f"[gab-h2h] {json.dumps(evidence['gab'])[:600]}", flush=True)
    finally:
        evidence["completedAt"] = datetime.now(timezone.utc).isoformat()
        os.makedirs(EVIDENCE_DIR, exist_ok=True)
        path = os.path.join(EVIDENCE_DIR, f"{RUNBOOK_ID.lower()}.json")
        with open(path, "w") as fh:
            json.dump(evidence, fh, indent=2)
        conn.close()
        print("evidence:", path)
    return 0


if __name__ == "__main__":
    sys.exit(main())
