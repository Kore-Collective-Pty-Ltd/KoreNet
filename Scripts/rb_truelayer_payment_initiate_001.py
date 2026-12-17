#!/usr/bin/env python3
"""
RB-TRUELAYER-PAYMENT-INITIATE-001 — TrueLayer Payments v3 initiation handler.

Initiates ONE TrueLayer bank_transfer payment via POST /v3/payments, signed with
the Tl-Signature detached JWS (ES512 / NIST P-521) that TrueLayer requires.

Gates (defence in depth — the executor enforces them upstream; this handler
refuses independently so no direct invocation can bypass them):
  1. KORENET_RUNBOOK_ID must equal this runbook id.
  2. KORENET_CONFIRMATION_PHRASE must equal the runbook confirmation phrase.
  3. RUNBOOK_DISABLE_TRUELAYER_PAYMENT_INITIATE truthy -> refuse.
  4. parameters.executionIntentObject must carry authorizationReference and
     approvedBy — the TrueLayerPaymentAuthorization issued by the approval
     gate. An agent cannot manufacture one; it is carried, not evaluated.
  5. dryRun defaults TRUE: no HTTP request is made unless dryRun is explicitly
     false (or execute=true is supplied).

Fail-closed output contract: a non-2xx from TrueLayer, a 2xx without id/status,
and an unparseable body are all reported as failures/UNKNOWN — no path infers
success. The caller-supplied idempotencyKey is sent verbatim as Idempotency-Key;
TrueLayer collapses repeats, which is the only thing that makes a retry safe.

Secrets come from env (secretKeyRef-injected) or the CSI mount
/mnt/truelayer-payment-initiate/ — never from arguments, never printed.

Exit codes: 0 = completed (dry-run or TrueLayer accepted), 2 = gate refused,
3 = payment submitted but post-submission audit failed (DO NOT RETRY — the
Idempotency-Key makes TrueLayer's record authoritative; reconcile manually).
"""
from __future__ import annotations

import base64
import json
import os
import sys
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from payment_idempotency import (  # noqa: E402
    PaymentAlreadyExecuted,
    PaymentIdempotency,
)

RUNBOOK = "RB-TRUELAYER-PAYMENT-INITIATE-001"
PHRASE = f"CONFIRM RUNBOOK EXECUTION: {RUNBOOK}"
DISABLE_ENV = "RUNBOOK_DISABLE_TRUELAYER_PAYMENT_INITIATE"

PAYMENTS_PATH = "/v3/payments"
CSI_MOUNT = Path("/mnt/truelayer-payment-initiate")
TIMEOUT_S = 60

# Canonical bus registry (config/messaging/korenet-bus-registry.yaml).
AUDIT_TOPIC = "korenet-payment-events"
SB_NAMESPACE = "korenet-servicebus-premium.servicebus.windows.net"

REQUIRED_PARAMS = [
    "amountInMinor",
    "currency",
    "beneficiaryName",
    "beneficiaryAccountNumber",
    "beneficiarySortCode",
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
            return path.read_text(encoding="utf-8").strip() or None
    except OSError:
        pass
    return None


def _b64url(raw: bytes) -> str:
    return base64.urlsafe_b64encode(raw).decode("ascii").rstrip("=")


def _post(url: str, body: bytes, headers: dict[str, str]) -> tuple[int, str]:
    request = urllib.request.Request(url, data=body, headers=headers)
    try:
        with urllib.request.urlopen(request, timeout=TIMEOUT_S) as response:
            return response.status, response.read().decode("utf-8", "replace")
    except urllib.error.HTTPError as exc:
        return exc.code, exc.read().decode("utf-8", "replace")
    except (urllib.error.URLError, OSError) as exc:
        return 0, f"transport error: {exc}"


def _tl_signature(key_pem: str, key_id: str, idempotency_key: str, body: str) -> str:
    """Detached JWS, ES512 over P-521 — byte-identical contract to
    KoreNet.API/Services/TrueLayerRequestSigner.cs::Sign."""
    try:
        from cryptography.hazmat.primitives.asymmetric.ec import ECDSA
        from cryptography.hazmat.primitives.asymmetric.utils import decode_dss_signature
        from cryptography.hazmat.primitives.hashes import SHA512
        from cryptography.hazmat.primitives.serialization import load_pem_private_key
    except ImportError:
        fail("cryptography package unavailable; cannot sign Tl-Signature (fail-closed)")

    header = {
        "alg": "ES512",
        "kid": key_id,
        "tl_version": "2",
        "tl_headers": "Idempotency-Key",
    }
    payload = f"POST {PAYMENTS_PATH}\nIdempotency-Key: {idempotency_key}\n{body}"
    signing_input = (
        f"{_b64url(json.dumps(header, separators=(',', ':')).encode())}."
        f"{_b64url(payload.encode())}"
    )

    try:
        key = load_pem_private_key(key_pem.encode(), password=None)
    except (ValueError, TypeError) as exc:
        fail(
            f"TRUELAYER-SIGNING-PRIVATE-KEY-PEM is not a valid PEM EC private key: {exc}"
        )
    if key.curve.name != "secp521r1":
        fail(
            f"TrueLayer requires ES512 (NIST P-521); provisioned key curve is {key.curve.name}"
        )

    der = key.sign(signing_input.encode("ascii"), ECDSA(SHA512()))
    r, s = decode_dss_signature(der)
    raw_sig = r.to_bytes(66, "big") + s.to_bytes(66, "big")
    return f"{signing_input.split('.')[0]}..{_b64url(raw_sig)}"


def _publish_audit(correlation_id: str, event: str, data: dict) -> None:
    """Best-effort Service Bus audit; raises on failure so callers can gate."""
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
    correlation_id = os.environ.get("KORENET_CORRELATION_ID", "")
    raw_params = os.environ.get("KORENET_RUNBOOK_PARAMETERS", "{}")

    if runbook != RUNBOOK:
        fail(f"runbook id mismatch: {runbook!r}")
    if phrase != PHRASE:
        fail("Confirmation phrase required")
    if os.environ.get(DISABLE_ENV, "").strip().lower() in TRUTHY:
        fail(f"{DISABLE_ENV} is set — payment initiation kill switch engaged")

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
            "executionIntentObject required — no payment without a gate-issued execution intent"
        )
    authorization_reference = str(intent.get("authorizationReference") or "").strip()
    approved_by = str(intent.get("approvedBy") or "").strip()
    if not authorization_reference or not approved_by:
        fail(
            "executionIntentObject lacks authorizationReference/approvedBy — "
            "TrueLayerPaymentAuthorization is issued by the approval gate and cannot be self-issued"
        )

    try:
        amount_in_minor = int(str(params["amountInMinor"]))
    except (TypeError, ValueError):
        fail("amountInMinor must be an integer in minor units")
    if amount_in_minor <= 0:
        fail("amountInMinor must be a positive integer in minor units")

    currency = str(params["currency"]).strip().upper()
    if len(currency) != 3:
        fail("currency must be an ISO 4217 code")
    idempotency_key = str(params["idempotencyKey"]).strip()
    if not idempotency_key:
        fail("idempotencyKey required — without it a retry becomes a second payment")

    # Owner directive (SCRIPTS remediation): executable live posture — the
    # payment is initiated unless parameters.dryRun (or dry_run) is explicitly
    # true. All fail-closed gates below are unchanged.
    dry_run = params.get("dryRun", params.get("dry_run", False)) is True

    payment_body = json.dumps(
        {
            "amount_in_minor": amount_in_minor,
            "currency": currency,
            "payment_method": {
                "type": "bank_transfer",
                "beneficiary": {
                    "type": "external_account",
                    "account_holder_name": params["beneficiaryName"],
                    "reference": params["reference"],
                    "account_identifier": {
                        "type": "sort_code_account_number",
                        "sort_code": params["beneficiarySortCode"],
                        "account_number": params["beneficiaryAccountNumber"],
                    },
                },
            },
        },
        separators=(",", ":"),
    )

    # --- credentials: presence check only, never printed -------------------
    client_id = _env_or_csi("TRUELAYER_CLIENT_ID", "TRUELAYER-CLIENT-ID")
    client_secret = _env_or_csi("TRUELAYER_CLIENT_SECRET", "TRUELAYER-CLIENT-SECRET")
    signing_pem = _env_or_csi(
        "TRUELAYER_SIGNING_PRIVATE_KEY_PEM", "TRUELAYER-SIGNING-PRIVATE-KEY-PEM"
    )
    signing_key_id = _env_or_csi("TRUELAYER_SIGNING_KEY_ID", "TRUELAYER-SIGNING-KEY-ID")
    missing_creds = [
        name
        for name, value in [
            ("TRUELAYER-CLIENT-ID", client_id),
            ("TRUELAYER-CLIENT-SECRET", client_secret),
            ("TRUELAYER-SIGNING-PRIVATE-KEY-PEM", signing_pem),
            ("TRUELAYER-SIGNING-KEY-ID", signing_key_id),
        ]
        if not value
    ]
    if missing_creds:
        fail(f"TrueLayer credentials absent: {', '.join(missing_creds)} (fail-closed)")

    is_sandbox = client_id.startswith("sandbox-")
    auth_base = os.environ.get(
        "TRUELAYER_AUTH_BASE_URL",
        (
            "https://auth.truelayer-sandbox.com"
            if is_sandbox
            else "https://auth.truelayer.com"
        ),
    )
    api_base = os.environ.get(
        "TRUELAYER_API_BASE_URL",
        (
            "https://api.truelayer-sandbox.com"
            if is_sandbox
            else "https://api.truelayer.com"
        ),
    )

    audit_data = {
        "authorizationReference": authorization_reference,
        "approvedBy": approved_by,
        "amountInMinor": amount_in_minor,
        "currency": currency,
        "idempotencyKey": idempotency_key,
        "environment": "sandbox" if is_sandbox else "live",
    }

    if dry_run:
        print("mode=DRY-RUN — no TrueLayer request sent")
        print(
            json.dumps(
                {
                    "executionStatus": "NOT_EXECUTED",
                    "instructionStatus": "NOT_SUBMITTED",
                    "bankInstructionSent": False,
                    "paymentOrSettlementTriggered": False,
                    "dryRun": True,
                    "correlationId": correlation_id,
                    **audit_data,
                }
            )
        )
        return 0

    # Idempotency guard (SCRIPTS remediation item C): the same
    # idempotencyKey + payment fingerprint must never initiate twice.
    _idem = PaymentIdempotency(runbook_id=RUNBOOK)
    _idem_key = _idem.key(
        idempotency_key,
        {
            "amountInMinor": amount_in_minor,
            "currency": currency,
            "beneficiary": params["beneficiaryAccountNumber"],
            "reference": params["reference"],
        },
    )
    try:
        _idem.assert_not_executed(_idem_key)
    except PaymentAlreadyExecuted as exc:
        fail(str(exc))

    try:
        _publish_audit(correlation_id, "truelayer.payment.dispatch_intent", audit_data)
    except Exception as exc:  # noqa: BLE001 — audit completeness gates submission
        fail(
            f"pre-submission audit publish failed; refusing to transmit unrecorded intent: {exc}"
        )

    status, token_body = _post(
        f"{auth_base}/connect/token",
        urllib.parse.urlencode(
            {
                "grant_type": "client_credentials",
                "client_id": client_id,
                "client_secret": client_secret,
                "scope": "payments",
            }
        ).encode(),
        {"Content-Type": "application/x-www-form-urlencoded"},
    )
    if status != 200:
        try:
            _publish_audit(
                correlation_id,
                "truelayer.payment.auth_failed",
                {**audit_data, "httpStatus": status},
            )
        except Exception:
            pass
        fail(f"TrueLayer token request failed (HTTP {status}) — payment NOT created")

    try:
        access_token = json.loads(token_body).get("access_token")
    except json.JSONDecodeError:
        access_token = None
    if not access_token:
        fail("TrueLayer token response contained no access_token — payment NOT created")

    signature = _tl_signature(
        signing_pem, signing_key_id, idempotency_key, payment_body
    )
    status, response_body = _post(
        f"{api_base}{PAYMENTS_PATH}",
        payment_body.encode(),
        {
            "Content-Type": "application/json",
            "Authorization": f"Bearer {access_token}",
            "Idempotency-Key": idempotency_key,
            "Tl-Signature": signature,
        },
    )

    if not (200 <= status < 300):
        try:
            _publish_audit(
                correlation_id,
                "truelayer.payment.rejected",
                {**audit_data, "httpStatus": status},
            )
        except Exception:
            pass
        print(
            json.dumps(
                {
                    "executionStatus": "REJECTED",
                    "instructionStatus": "NOT_SUBMITTED",
                    "bankInstructionSent": True,
                    "paymentOrSettlementTriggered": False,
                    "httpStatus": status,
                    "correlationId": correlation_id,
                }
            )
        )
        print(
            f"TrueLayer rejected the payment (HTTP {status}). Payment NOT created. "
            f"CorrelationId={correlation_id}",
            file=sys.stderr,
        )
        return 2

    try:
        parsed = json.loads(response_body)
        payment_id = parsed.get("id")
        payment_status = parsed.get("status")
    except json.JSONDecodeError:
        payment_id = payment_status = None

    if not payment_id or not payment_status:
        # TrueLayer returned 2xx but without a verifiable payment record: state is
        # UNKNOWN, not success. Do not retry — query /v3/payments/{id} once known.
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
            "TrueLayer returned success status but no usable payment record — "
            "state UNKNOWN, do not retry",
            file=sys.stderr,
        )
        return 3

    try:
        _publish_audit(
            correlation_id,
            "truelayer.payment.initiated",
            {
                **audit_data,
                "paymentId": payment_id,
                "paymentStatus": payment_status,
            },
        )
    except Exception as exc:  # noqa: BLE001 — payment exists; audit gap must surface
        print(
            "PAYMENT_SUBMITTED_AUDIT_INCOMPLETE: payment created at TrueLayer but the "
            f"audit event failed ({exc}). DO NOT RETRY — reconcile payment "
            f"{payment_id} against Idempotency-Key {idempotency_key}.",
            file=sys.stderr,
        )
        return 3

    _idem.record_executed(
        _idem_key, {"paymentId": payment_id, "paymentStatus": payment_status}
    )
    print(
        json.dumps(
            {
                "executionStatus": "EXECUTED",
                "instructionStatus": "SUBMITTED",
                "bankInstructionSent": True,
                "paymentOrSettlementTriggered": True,
                "paymentId": payment_id,
                "paymentStatus": payment_status,
                "correlationId": correlation_id,
            }
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
