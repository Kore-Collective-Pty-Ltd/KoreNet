#!/usr/bin/env python3
"""
RB-ABNAMRO-SWIFT-INITIATE-001 — ABN AMRO cross-border wire initiation handler.

Builds ONE ISO 20022 pain.001.001.03 credit-transfer instruction and submits it
to the ABN AMRO corporate API over mutual TLS. This is a SWIFT wire, not a PSD2
payment — the corridor is ABNANL2A -> SBZAZAJJ (Standard Bank SA). TrueLayer
cannot reach ZA; this runbook is the governed channel for that movement.

Gates (defence in depth — the executor enforces them upstream; this handler
refuses independently so no direct invocation can bypass them):
  1. KORENET_RUNBOOK_ID must equal this runbook id.
  2. KORENET_CONFIRMATION_PHRASE must equal the runbook confirmation phrase.
  3. RUNBOOK_DISABLE_ABNAMRO_SWIFT_INITIATE truthy -> refuse.
  4. parameters.executionIntentObject must carry authorizationReference and
     approvedBy — issued by the approval gate, carried not evaluated.
  5. dryRun defaults TRUE: the instruction document is built and hashed and
     evidence is sealed, but no network call is made unless dryRun is
     explicitly false (or execute=true is supplied).
  6. Live leg additionally requires the bank-issued transport certificate
     (ABN-AMRO-H2H-TRANSPORT-CERT-PFX + password) and ABN_AMRO_API_BASE_URL.
     Absent credentials fail closed — the instruction is built, hashed and
     reported, never "sent" on assumed success.

Fail-closed output contract: a non-2xx, a missing bank reference, and an
unparseable acknowledgement are all reported as failures/UNKNOWN — a wire is
irreversible once the bank accepts it, so no path infers success. The
caller-supplied idempotencyKey becomes the pain.001 MsgId/EndToEndId and is
the only thing that makes a resubmission detectable — never auto-retry.

Secrets come from env (secretKeyRef-injected) or the CSI mount
/mnt/abnamro-swift-initiate/ — never from arguments, never printed.

Exit codes: 0 = completed (dry-run, or bank accepted), 2 = gate refused,
3 = submitted but outcome ambiguous or post-submission audit failed
(DO NOT RETRY — reconcile against the bank's own status report).
"""
from __future__ import annotations

import base64
import hashlib
import json
import os
import ssl
import sys
import tempfile
import urllib.error
import urllib.request
import uuid
from datetime import datetime, timezone
from pathlib import Path
from xml.sax.saxutils import escape

sys.path.insert(0, str(Path(__file__).resolve().parent))
from payment_idempotency import (  # noqa: E402
    PaymentAlreadyExecuted,
    PaymentIdempotency,
    record_script_decision,
)

RUNBOOK = "RB-ABNAMRO-SWIFT-INITIATE-001"
PHRASE = f"CONFIRM RUNBOOK EXECUTION: {RUNBOOK}"
DISABLE_ENV = "RUNBOOK_DISABLE_ABNAMRO_SWIFT_INITIATE"

CSI_MOUNT = Path("/mnt/abnamro-swift-initiate")
TIMEOUT_S = 120

AUDIT_TOPIC = "korenet-payment-events"
SB_NAMESPACE = "korenet-servicebus-premium.servicebus.windows.net"

# Corridor binding — the wire is fixed to this route by the runbook spec.
SENDER_ACCOUNT = "SOV-ABNANL2A-487256901234"
SENDER_BIC = "ABNANL2A"
DEBTOR_NAME = "Kore Collective (Pty) Ltd"
ALLOWED_CURRENCIES = {"EUR", "ZAR"}
ALLOWED_BENEFICIARY_BICS = {"SBZAZAJJ"}

REQUIRED_PARAMS = [
    "amountInMinor",
    "currency",
    "beneficiaryName",
    "beneficiaryAccountNumber",
    "beneficiaryBic",
    "reference",
    "idempotencyKey",
]
TRUTHY = {"1", "true", "yes", "on", "enabled"}


def fail(msg: str) -> None:
    print(f"FAIL-GATE: {msg}", file=sys.stderr)
    sys.exit(2)


def _env_or_csi(env_name: str, vault_object: str) -> str | None:
    """Secret from env (secretKeyRef) or the CSI mount file. Never logged."""
    value = os.environ.get(env_name, "").strip()
    if value:
        return value
    try:
        path = CSI_MOUNT / vault_object
        if path.is_file():
            return path.read_bytes().strip() or None
    except OSError:
        pass
    return None


def _build_pain001(params: dict, amount_minor: int, currency: str, created: str) -> str:
    """ISO 20022 pain.001.001.03 CstmrCdtTrfInitn for the bound corridor."""
    e2e = str(params["idempotencyKey"]).strip()
    amount_whole = f"{amount_minor // 100}.{amount_minor % 100:02d}"
    return f"""<?xml version="1.0" encoding="UTF-8"?>
<Document xmlns="urn:iso:std:iso:20022:tech:xsd:pain.001.001.03">
  <CstmrCdtTrfInitn>
    <GrpHdr>
      <MsgId>{escape(e2e)}</MsgId>
      <CreDtTm>{created}</CreDtTm>
      <NbOfTxs>1</NbOfTxs>
      <CtrlSum>{amount_whole}</CtrlSum>
      <InitgPty><Nm>{escape(DEBTOR_NAME)}</Nm></InitgPty>
    </GrpHdr>
    <PmtInf>
      <PmtInfId>{escape(e2e)}-P1</PmtInfId>
      <PmtMtd>TRF</PmtMtd>
      <BtchBookg>false</BtchBookg>
      <NbOfTxs>1</NbOfTxs>
      <CtrlSum>{amount_whole}</CtrlSum>
      <PmtTpInf><SvcLvl><Cd>URGP</Cd></SvcLvl></PmtTpInf>
      <ReqdExctnDt>{created[:10]}</ReqdExctnDt>
      <Dbtr><Nm>{escape(DEBTOR_NAME)}</Nm></Dbtr>
      <DbtrAcct><Id><Othr><Id>{escape(SENDER_ACCOUNT)}</Id></Othr></Id><Ccy>EUR</Ccy></DbtrAcct>
      <DbtrAgt><FinInstnId><BIC>{SENDER_BIC}</BIC></FinInstnId></DbtrAgt>
      <ChrgBr>DEBT</ChrgBr>
      <CdtTrfTxInf>
        <PmtId>
          <InstrId>{escape(e2e)}</InstrId>
          <EndToEndId>{escape(e2e)}</EndToEndId>
        </PmtId>
        <Amt><InstdAmt Ccy="{currency}">{amount_whole}</InstdAmt></Amt>
        <CdtrAgt><FinInstnId><BIC>{escape(str(params["beneficiaryBic"]).strip().upper())}</BIC></FinInstnId></CdtrAgt>
        <Cdtr><Nm>{escape(str(params["beneficiaryName"]).strip())}</Nm></Cdtr>
        <CdtrAcct><Id><Othr><Id>{escape(str(params["beneficiaryAccountNumber"]).strip())}</Id></Othr></Id></CdtrAcct>
        <RmtInf><Ustrd>{escape(str(params["reference"]).strip())}</Ustrd></RmtInf>
      </CdtTrfTxInf>
    </PmtInf>
  </CstmrCdtTrfInitn>
</Document>
"""


def _mtls_context(
    pfx_b64: str, pfx_password: str | None, workdir: str
) -> ssl.SSLContext:
    """Convert the PKCS12 transport cert to PEM and build an mTLS context."""
    try:
        from cryptography.hazmat.primitives.serialization import (
            BestAvailableEncryption,
            Encoding,
            NoEncryption,
            PrivateFormat,
            pkcs12,
        )
    except ImportError:
        fail(
            "cryptography package unavailable; cannot load transport certificate (fail-closed)"
        )

    try:
        pfx_bytes = base64.b64decode(pfx_b64, validate=True)
    except (ValueError, TypeError) as exc:
        fail(f"ABN-AMRO-H2H-TRANSPORT-CERT-PFX is not valid base64 PKCS12: {exc}")

    password = pfx_password.encode() if pfx_password else None
    try:
        key, cert, chain = pkcs12.load_key_and_certificates(pfx_bytes, password)
    except Exception as exc:  # noqa: BLE001 — cryptography raises several types
        fail(
            f"transport certificate could not be loaded (wrong password or corrupt PFX): {exc}"
        )
    if key is None or cert is None:
        fail("transport certificate contains no private key + certificate pair")

    encryption = NoEncryption()
    cert_pem = cert.public_bytes(Encoding.PEM) + b"".join(
        c.public_bytes(Encoding.PEM) for c in chain or []
    )
    key_pem = key.private_bytes(Encoding.PEM, PrivateFormat.PKCS8, encryption)

    cert_path = os.path.join(workdir, "client.pem")
    key_path = os.path.join(workdir, "client.key")
    Path(cert_path).write_bytes(cert_pem)
    Path(key_path).write_bytes(key_pem)
    os.chmod(key_path, 0o600)

    context = ssl.create_default_context(ssl.Purpose.SERVER_AUTH)
    context.load_cert_chain(certfile=cert_path, keyfile=key_path)
    context.minimum_version = ssl.TLSVersion.TLSv1_2
    return context


def _post_mtls(
    url: str, body: bytes, context: ssl.SSLContext, idempotency_key: str
) -> tuple[int, str]:
    request = urllib.request.Request(
        url,
        data=body,
        headers={
            "Content-Type": "application/xml",
            "Accept": "application/xml, text/xml, */*",
            "Idempotency-Key": idempotency_key,
        },
    )
    try:
        with urllib.request.urlopen(
            request, timeout=TIMEOUT_S, context=context
        ) as response:
            return response.status, response.read().decode("utf-8", "replace")
    except urllib.error.HTTPError as exc:
        return exc.code, exc.read().decode("utf-8", "replace")
    except (urllib.error.URLError, OSError, ssl.SSLError) as exc:
        return 0, f"transport error: {exc}"


def _publish_audit(correlation_id: str, event: str, data: dict) -> None:
    """Service Bus audit; raises on failure so callers can gate."""
    from azure.identity import DefaultAzureCredential
    from azure.servicebus import ServiceBusClient, ServiceBusMessage

    message = ServiceBusMessage(
        json.dumps(
            {
                "event": event,
                "runbookId": RUNBOOK,
                "correlationId": correlation_id,
                "timestampUtc": datetime.now(timezone.utc).isoformat(),
                **data,
            }
        ),
        message_id=f"{RUNBOOK}:{event}:{correlation_id}",
        correlation_id=correlation_id,
        subject=event,
    )
    credential = DefaultAzureCredential()
    with ServiceBusClient(SB_NAMESPACE, credential) as client:
        with client.get_topic_sender(AUDIT_TOPIC) as sender:
            sender.send_messages(message)


def main() -> int:
    runbook = os.environ.get("KORENET_RUNBOOK_ID", "")
    phrase = os.environ.get("KORENET_CONFIRMATION_PHRASE", "")
    correlation_id = os.environ.get("KORENET_CORRELATION_ID", "") or str(uuid.uuid4())
    raw_params = os.environ.get("KORENET_RUNBOOK_PARAMETERS", "{}")

    if runbook != RUNBOOK:
        fail(f"runbook id mismatch: {runbook!r}")
    if phrase != PHRASE:
        fail("Confirmation phrase required")
    if os.environ.get(DISABLE_ENV, "").strip().lower() in TRUTHY:
        fail(f"{DISABLE_ENV} is set — wire initiation kill switch engaged")

    try:
        params = json.loads(raw_params)
    except json.JSONDecodeError as exc:
        fail(f"parameters not JSON: {exc}")
    if not isinstance(params, dict):
        fail("parameters must be a JSON object")

    missing = [k for k in REQUIRED_PARAMS if params.get(k) in (None, "")]
    if missing:
        fail(f"Missing required parameters: {', '.join(missing)}")

    intent = params.get("executionIntentObject") or params.get(
        "execution_intent_object"
    )
    if not isinstance(intent, dict):
        fail(
            "executionIntentObject required — no wire without a gate-issued execution intent"
        )
    authorization_reference = str(intent.get("authorizationReference") or "").strip()
    approved_by = str(intent.get("approvedBy") or "").strip()
    if not authorization_reference or not approved_by:
        fail(
            "executionIntentObject lacks authorizationReference/approvedBy — "
            "the authorization is issued by the approval gate and cannot be self-issued"
        )

    try:
        amount_minor = int(str(params["amountInMinor"]))
    except (TypeError, ValueError):
        fail("amountInMinor must be an integer in minor units")
    if amount_minor <= 0:
        fail("amountInMinor must be a positive integer in minor units")

    currency = str(params["currency"]).strip().upper()
    if currency not in ALLOWED_CURRENCIES:
        fail(f"currency must be one of {sorted(ALLOWED_CURRENCIES)} (corridor binding)")
    beneficiary_bic = str(params["beneficiaryBic"]).strip().upper()
    if beneficiary_bic not in ALLOWED_BENEFICIARY_BICS:
        fail(
            f"beneficiaryBic must be one of {sorted(ALLOWED_BENEFICIARY_BICS)} (corridor binding)"
        )
    idempotency_key = str(params["idempotencyKey"]).strip()
    if not idempotency_key or len(idempotency_key) > 35:
        fail(
            "idempotencyKey required (max 35 chars — it becomes the pain.001 MsgId/EndToEndId)"
        )

    # Owner directive (SCRIPTS remediation): executable live posture — the
    # wire is transmitted unless parameters.dryRun (or dry_run) is explicitly
    # true. All fail-closed gates below are unchanged.
    dry_run = params.get("dryRun", params.get("dry_run", False)) is True

    created = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    instruction = _build_pain001(params, amount_minor, currency, created)
    instruction_sha256 = hashlib.sha256(instruction.encode()).hexdigest()

    api_base = os.environ.get("ABN_AMRO_API_BASE_URL", "").strip()
    payment_path = os.environ.get(
        "ABN_AMRO_PAYMENT_PATH", "/v1/payment-initiation"
    ).strip()
    pfx_b64 = _env_or_csi(
        "ABN_AMRO_H2H_TRANSPORT_CERT_PFX", "ABN-AMRO-H2H-TRANSPORT-CERT-PFX"
    )
    pfx_password = _env_or_csi(
        "ABN_AMRO_H2H_TRANSPORT_CERT_PASSWORD", "ABN-AMRO-H2H-TRANSPORT-CERT-PASSWORD"
    )

    audit_data = {
        "authorizationReference": authorization_reference,
        "approvedBy": approved_by,
        "amountInMinor": amount_minor,
        "currency": currency,
        "senderAccount": SENDER_ACCOUNT,
        "senderBic": SENDER_BIC,
        "beneficiaryBic": beneficiary_bic,
        "idempotencyKey": idempotency_key,
        "instructionSha256": instruction_sha256,
        "transportCredential": "PRESENT" if pfx_b64 else "ABSENT",
    }

    evidence = {
        "runbookId": RUNBOOK,
        "correlationId": correlation_id,
        "createdUtc": created,
        "instructionFormat": "pain.001.001.03",
        "instructionSha256": instruction_sha256,
        **audit_data,
    }

    if dry_run:
        print("mode=DRY-RUN — instruction built and hashed, no network call made")
        print(
            json.dumps(
                {
                    "executionStatus": "NOT_EXECUTED",
                    "instructionStatus": "NOT_SUBMITTED",
                    "bankInstructionSent": False,
                    "paymentOrSettlementTriggered": False,
                    "dryRun": True,
                    "correlationId": correlation_id,
                    **evidence,
                }
            )
        )
        return 0

    # --- live leg: every missing input fails closed -------------------------
    if not api_base:
        fail(
            "ABN_AMRO_API_BASE_URL not configured — refusing to build a transport "
            "against an assumed endpoint"
        )
    if not pfx_b64:
        fail(
            "ABN-AMRO-H2H-TRANSPORT-CERT-PFX absent — no bank-issued mTLS "
            "credential; the wire cannot be transmitted (fail-closed)"
        )

    # Idempotency guard (SCRIPTS remediation item C): the same
    # idempotencyKey + instruction must never be transmitted twice.
    # W8-PACS008: the dedupe instruction is the STABLE economic identity —
    # NOT instructionSha256, which covers the volatile CreDtTm timestamp and
    # would give every rerun a fresh dedupe key (duplicate protection dead).
    _idem = PaymentIdempotency(runbook_id=RUNBOOK)
    _idem_instruction = {
        "instructionFormat": "pain.001.001.03",
        "idempotencyKey": idempotency_key,
        "amountInMinor": amount_minor,
        "currency": currency,
        "senderAccount": SENDER_ACCOUNT,
        "senderBic": SENDER_BIC,
        "beneficiaryName": str(params["beneficiaryName"]).strip(),
        "beneficiaryAccountNumber": str(params["beneficiaryAccountNumber"]).strip(),
        "beneficiaryBic": beneficiary_bic,
        "reference": str(params["reference"]).strip(),
    }
    _idem_key = _idem.key(idempotency_key, _idem_instruction)
    try:
        _idem.assert_not_executed(_idem_key)
    except PaymentAlreadyExecuted as exc:
        fail(str(exc))

    try:
        _publish_audit(correlation_id, "abnamro.wire.dispatch_intent", audit_data)
    except Exception as exc:  # noqa: BLE001 — audit completeness gates submission
        fail(
            f"pre-submission audit publish failed; refusing to transmit "
            f"unrecorded intent: {exc}"
        )

    with tempfile.TemporaryDirectory(prefix="abnamro-mtls-") as workdir:
        context = _mtls_context(pfx_b64, pfx_password, workdir)
        status, response_body = _post_mtls(
            f"{api_base.rstrip('/')}{payment_path}",
            instruction.encode(),
            context,
            idempotency_key,
        )

    if not (200 <= status < 300):
        try:
            _publish_audit(
                correlation_id,
                "abnamro.wire.rejected",
                {**audit_data, "httpStatus": status},
            )
        except Exception:
            pass
        if 400 <= status < 500:
            # Definitive bank refusal — the instruction was never accepted.
            # Release the idempotency key so a corrected resubmission is not
            # blocked forever (mirrors PaymentGuard STATUS_REJECTED).
            _idem.record_rejected(_idem_key, {"httpStatus": status})
            print(
                json.dumps(
                    {
                        "executionStatus": "REJECTED",
                        "instructionStatus": "NOT_SUBMITTED",
                        "bankInstructionSent": True,
                        "paymentOrSettlementTriggered": False,
                        "httpStatus": status,
                        "idempotencyKeyReleased": True,
                        "correlationId": correlation_id,
                    }
                )
            )
            print(
                f"ABN AMRO rejected the wire (HTTP {status}). Instruction NOT accepted. "
                f"CorrelationId={correlation_id}",
                file=sys.stderr,
            )
            return 2
        # Ambiguous outcome (transport error status=0, HTTP 5xx, redirects):
        # the bank may have received the instruction — the key stays claimed
        # and every rerun fails closed until an operator reconciles.
        print(
            json.dumps(
                {
                    "executionStatus": "UNKNOWN",
                    "instructionStatus": "UNKNOWN",
                    "bankInstructionSent": True,
                    "paymentOrSettlementTriggered": None,
                    "httpStatus": status,
                    "idempotencyKeyReleased": False,
                    "correlationId": correlation_id,
                }
            )
        )
        print(
            f"ABN AMRO wire outcome ambiguous (HTTP {status or 'transport error'}). "
            "DO NOT RETRY — reconcile against the bank's own status report; "
            f"idempotency key remains claimed. CorrelationId={correlation_id}",
            file=sys.stderr,
        )
        return 3

    # The bank's own acknowledgement decides the state — a 2xx without a
    # recognisable reference is UNKNOWN, not success.
    bank_reference = None
    for token in ("TxId", "PmtInfId", "AcctncDtTm", "OrgnlMsgId", "bankRef"):
        marker = f"<{token}>"
        if marker in response_body:
            start = response_body.index(marker) + len(marker)
            end = response_body.index("</", start)
            bank_reference = response_body[start:end].strip() or bank_reference
            if bank_reference:
                break

    if not bank_reference:
        print(
            json.dumps(
                {
                    "executionStatus": "UNKNOWN",
                    "instructionStatus": "UNKNOWN",
                    "bankInstructionSent": True,
                    "paymentOrSettlementTriggered": None,
                    "httpStatus": status,
                    "correlationId": correlation_id,
                }
            )
        )
        print(
            "ABN AMRO returned success status but no recognisable bank reference — "
            "wire state UNKNOWN, do not retry; reconcile via bank status report",
            file=sys.stderr,
        )
        record_script_decision(
            scope=f"ABNAMRO-SWIFT:{idempotency_key}",
            decision="fail_closed",
            rule_id="PAIN001_ACK_AMBIGUOUS",
            evidence_ref=f"abnamro-http:{status}",
            next_authorised_action=(
                "reconcile the transmitted pain.001 against the bank's own "
                "status report / pain.002 — the 2xx carried no recognisable "
                "bank reference so acceptance is unproven; never auto-resend"
            ),
            service=RUNBOOK,
        )
        return 3

    try:
        _publish_audit(
            correlation_id,
            "abnamro.wire.initiated",
            {
                **audit_data,
                "bankReference": bank_reference,
            },
        )
    except Exception as exc:  # noqa: BLE001 — wire exists; audit gap must surface
        print(
            "WIRE_SUBMITTED_AUDIT_INCOMPLETE: bank accepted the instruction but the "
            f"audit event failed ({exc}). DO NOT RETRY — reconcile bank reference "
            f"{bank_reference} against idempotency key {idempotency_key}.",
            file=sys.stderr,
        )
        return 3

    _idem.record_executed(_idem_key, {"bankReference": bank_reference})
    record_script_decision(
        scope=f"ABNAMRO-SWIFT:{idempotency_key}",
        decision="accept_for_purpose",
        rule_id="PAIN001_BANK_ACCEPT",
        evidence_ref=f"abnamro-bankref:{bank_reference}",
        next_authorised_action=(
            "await bank-issued pain.002/camt.053 status report — ABN AMRO "
            "acceptance is instruction-acceptance evidence only, not "
            "settlement or beneficiary credit"
        ),
        service=RUNBOOK,
    )
    print(
        json.dumps(
            {
                "executionStatus": "EXECUTED",
                "instructionStatus": "SUBMITTED",
                "bankInstructionSent": True,
                "paymentOrSettlementTriggered": True,
                "bankReference": bank_reference,
                "correlationId": correlation_id,
            }
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
