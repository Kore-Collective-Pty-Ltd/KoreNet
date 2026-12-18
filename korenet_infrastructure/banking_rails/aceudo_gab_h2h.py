"""
KoreNet host-to-host client for ACEUDO trading as Global Africa Bank (GAB).

Counterparty connection sheet (section 6/7 of the GAB H2H pack):

- Endpoint: ``https://h2h.aceudo.co.za`` on 443, HTTPS/TLS via Cloudflare
  Tunnel. Connect by hostname only; the former direct IP ``102.209.13.81`` is
  no longer a valid destination and Cloudflare gateway IPs may change.
- API: GFS API v1, integration type HOST_TO_HOST.
- Authentication: sender-specific institutional credentials plus signed
  requests. Each sender is provisioned individually from its signing public
  key and key ID.

Wire contract: GAB's deployed verifier accepts GFS1 only (RFC 9421 / RFC 9530
headers are not parsed). Every request carries
``Authorization: GFS <counterpartyId>.<issued-credential>``,
``X-GFS-Timestamp`` (Unix seconds, +/-300 s), a fresh ``X-GFS-Nonce`` and
``X-GFS-Signature`` = Base64(Ed25519 over the seven-line GFS1 signing base, see
:func:`gfs1_signing_base`). GAB selects the public key by counterparty ID.

Still provisional (see ``docs/bank-onboarding/aceudo-gab-h2h.md``): the GFS
instruction / settlement-evidence JSON schemas and the status vocabularies.

Settlement truth model: an accepted instruction is not a receipt of funds.
:meth:`AceudoGabH2HClient.assess_beneficiary_credit` only reports
``BENEFICIARY_CREDIT_VERIFIED`` when GAB reports settlement, reconciliation
matches, AND independent evidence (a bank statement line) agrees on amount,
currency and reference.

Write calls (instruction, settlement evidence) transmit only when
``ACEUDO_GAB_H2H_ENABLED`` is on and a :class:`GabSubmissionAuthorization`
bound to the exact payload fingerprint is presented. That object is produced
by the governed runbook path (``RB-ACEUDO-GAB-H2H-TEST-001``); this client
re-checks it as defence in depth and never issues one itself.
"""

from __future__ import annotations

import argparse
import base64
import hashlib
import json
import logging
import os
import re
import secrets
import sys
import time
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation
from typing import Any, Callable, Dict, List, Mapping, Optional, Tuple
from urllib.parse import quote, urlsplit

import requests
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import (
    Ed25519PrivateKey,
    Ed25519PublicKey,
)

logger = logging.getLogger("KoreNet.BankingRails.AceudoGab")

GAB_INSTITUTION = "ACEUDO trading as Global Africa Bank (GAB)"
GAB_H2H_HOST = "h2h.aceudo.co.za"
GAB_H2H_BASE_URL = f"https://{GAB_H2H_HOST}"
GAB_H2H_PORT = 443
GAB_RETIRED_DIRECT_IP = "102.209.13.81"
GAB_INTEGRATION_TYPE = "HOST_TO_HOST"
GAB_API_VERSION = "GFS API v1"

PATH_SUBMIT_INSTRUCTION = "/api/v1/fiat/instructions"
PATH_INSTRUCTION_STATUS = "/api/v1/fiat/instructions/{instructionId}"
PATH_SUBMIT_SETTLEMENT_EVIDENCE = "/api/v1/fiat/settlement-evidence"
PATH_SETTLEMENT_STATUS = "/api/v1/fiat/settlements/{instructionId}"
PATH_TRANSACTION_STATUS = "/api/v1/fiat/transactions/{instructionId}"
PATH_RECONCILIATION = "/api/v1/reconciliation/{instructionId}"

GAB_TEST_RUNBOOK_ID = "RB-ACEUDO-GAB-H2H-TEST-001"
GAB_FIAT_CREDIT_RUNBOOK_ID = "RB-ACEUDO-GAB-FIAT-CREDIT-001"
GAB_ZAR_FIAT_CREDIT_RUNBOOK_ID = "RB-GAB-CYRUS-ZAR-4000000-001"
GAB_RUNBOOK_CONFIRMATION_PHRASES = {
    GAB_TEST_RUNBOOK_ID: f"CONFIRM RUNBOOK EXECUTION: {GAB_TEST_RUNBOOK_ID}",
    GAB_FIAT_CREDIT_RUNBOOK_ID: (
        f"CONFIRM RUNBOOK EXECUTION: {GAB_FIAT_CREDIT_RUNBOOK_ID}"
    ),
    GAB_ZAR_FIAT_CREDIT_RUNBOOK_ID: (
        f"CONFIRM RUNBOOK EXECUTION: {GAB_ZAR_FIAT_CREDIT_RUNBOOK_ID}"
    ),
}

PATH_CONNECTIVITY_CHECK = "/api/v1/fiat/instructions/connectivity-check"

SIGNATURE_ALG = "ed25519"
GFS1_VERSION = "GFS1"
GFS_AUTH_SCHEME = "GFS"
TIMESTAMP_HEADER = "X-GFS-Timestamp"
NONCE_HEADER = "X-GFS-Nonce"
SIGNATURE_HEADER = "X-GFS-Signature"
REQUEST_ID_HEADER = "X-Request-Id"
CORRELATION_HEADER = "X-Correlation-ID"
IDEMPOTENCY_HEADER = "Idempotency-Key"

ERROR_TOPIC = "korenet-payment-errors"
AUDIT_TOPIC = "korenet-banking"

_INSTRUCTION_ID_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._:-]{2,63}$")
_CURRENCY_RE = re.compile(r"^[A-Z]{3}$")
_IDEMPOTENCY_KEY_RE = re.compile(r"^[A-Za-z0-9_-]{8,128}$")
_KEY_ID_RE = re.compile(r"^[A-Za-z0-9._:-]{3,128}$")
_COUNTERPARTY_ID_RE = re.compile(r"^[A-Za-z0-9_-]{1,64}$")
_CREDENTIAL_RE = re.compile(r"^[A-Za-z0-9_-]{43}$")
_NONCE_RE = re.compile(r"^[A-Za-z0-9_-]{16,128}$")
_MAX_RESPONSE_BYTES = 1_048_576
_CLOUDFLARE_TUNNEL_ERRORS = ("error code: 1033", "error code: 1016", "error code: 530")

_SETTLED_STATES = {"SETTLED", "COMPLETED", "CREDITED"}
_RECONCILED_STATES = {"MATCHED", "RECONCILED"}
_REJECTED_STATES = {"REJECTED", "FAILED", "CANCELLED", "RETURNED", "REVERSED"}


# --------------------------------------------------------------------------
# Errors
# --------------------------------------------------------------------------


class GabH2HError(RuntimeError):
    """Base error for the GAB H2H channel."""

    code = "GAB_H2H_ERROR"
    retryable = False
    status_code: Optional[int] = None
    gab_error_code = ""
    gab_correlation_id = ""


class GabConfigurationError(GabH2HError):
    code = "GAB_H2H_CONFIG_INVALID"


class GabValidationError(GabH2HError):
    code = "GAB_H2H_VALIDATION_FAILED"


class GabTransmissionBlocked(PermissionError, GabH2HError):
    code = "GAB_H2H_TRANSMISSION_BLOCKED"


class GabGatewayUnavailable(GabH2HError):
    code = "GAB_H2H_GATEWAY_UNAVAILABLE"
    retryable = True


class GabAuthenticationRejected(GabH2HError):
    code = "GAB_H2H_AUTH_REJECTED"


class GabNotFound(GabH2HError):
    code = "GAB_H2H_NOT_FOUND"


class GabIdempotencyConflict(GabH2HError):
    code = "GAB_H2H_IDEMPOTENCY_CONFLICT"


class GabRequestRejected(GabH2HError):
    code = "GAB_H2H_REQUEST_REJECTED"


class GabAmbiguousSubmission(GabH2HError):
    """The request may have reached GAB; resolve via status, never resubmit."""

    code = "GAB_H2H_SUBMISSION_OUTCOME_UNKNOWN"


# ---------------------------------------------------------------------------
# Durable payment idempotency (W12-BANKING-RAILS)
#
# ``_call`` already refuses write retries and sends a bank-side
# Idempotency-Key, but the durable ``(payment_id, instruction_hash)`` claim is
# what survives process restarts and cross-process replays. Money-moving
# submits (``submit_instruction``, ``submit_fiat_credit_instruction``) claim
# BEFORE ``_call``; ambiguous outcomes (``GabAmbiguousSubmission``, gateway /
# transport failures, HTTP 5xx) are recorded ``indeterminate`` and must be
# reconciled via the status endpoints — never auto-resubmitted.
# ---------------------------------------------------------------------------

_IDEM = None
_IDEM_LOADED = False


def _payment_idempotency():
    """Lazily load ``korenet_infrastructure.payment.idempotency`` (W10)."""
    global _IDEM, _IDEM_LOADED
    if _IDEM_LOADED:
        return _IDEM
    _IDEM_LOADED = True
    try:
        from korenet_infrastructure.payment import idempotency as _idem_mod

        _IDEM = _idem_mod
    except Exception:  # noqa: BLE001 - package-relative fallback
        try:
            from ..payment import idempotency as _idem_mod  # type: ignore

            _IDEM = _idem_mod
        except Exception as exc:  # noqa: BLE001
            logger.warning("payment idempotency helpers unavailable: %s", exc)
            _IDEM = None
    return _IDEM


def _gab_leg_outcome(exc: GabH2HError, idem: Any) -> str:
    """Map a failed GAB write to a durable leg outcome.

    Only definitive refusals (auth rejection, not-found, idempotency
    conflict, request rejected, pre-flight validation/transmission blocks)
    are ``rejected`` — safe to retry. Ambiguous submission and gateway /
    transport failures are ``indeterminate`` — reconcile, never resubmit.
    """
    if isinstance(exc, (GabAmbiguousSubmission, GabGatewayUnavailable)):
        return idem.STATUS_INDETERMINATE
    if isinstance(
        exc,
        (
            GabAuthenticationRejected,
            GabNotFound,
            GabIdempotencyConflict,
            GabRequestRejected,
            GabValidationError,
            GabTransmissionBlocked,
            GabConfigurationError,
        ),
    ):
        return idem.STATUS_REJECTED
    return idem.STATUS_INDETERMINATE


def _gab_guarded_call(
    self: "AceudoGabH2HClient",
    *,
    payment_id: str,
    instruction: Mapping[str, Any],
    operation: str,
    correlation_id: Optional[str],
    path: str,
    payload: Dict[str, Any],
    idempotency_key: str,
) -> GabResponse:
    """Claim -> ``_call`` -> finish for a money-moving GAB write."""
    idem = _payment_idempotency()
    if idem is None:
        raise GabTransmissionBlocked(
            f"{operation} blocked: durable payment idempotency guard "
            "unavailable — refusing unguarded money submission"
        )
    guard = idem.new_payment_guard()
    claim, claim_err = idem.claim_or_none(
        guard, payment_id, instruction, channel="aceudo_gab_h2h"
    )
    if claim is None or getattr(claim, "status", None) != "proceed":
        cstatus = (
            getattr(claim, "status", "error") if claim is not None else "error"
        )
        detail = (
            (getattr(claim, "detail", "") or claim_err or "")
            if claim is not None
            else (claim_err or "")
        )
        raise GabIdempotencyConflict(
            f"{operation} refused by durable idempotency guard "
            f"(payment_id={payment_id}, status={cstatus}): {detail}"
        )
    try:
        response = self._call(
            "POST",
            path,
            operation,
            correlation_id,
            payload=payload,
            idempotency_key=idempotency_key,
        )
    except GabH2HError as exc:
        idem.finish_leg(
            guard,
            payment_id,
            instruction,
            _gab_leg_outcome(exc, idem),
            detail=f"{type(exc).__name__}: {exc}",
        )
        raise
    except Exception as exc:  # noqa: BLE001 - post-claim failure is indeterminate
        idem.finish_leg(
            guard,
            payment_id,
            instruction,
            idem.STATUS_INDETERMINATE,
            detail=f"{operation} raised {type(exc).__name__}: {exc}",
        )
        raise
    idem.finish_leg(
        guard,
        payment_id,
        instruction,
        idem.STATUS_ACKNOWLEDGED,
        detail=f"HTTP {getattr(response, 'status_code', 0)}",
    )
    return response


# --------------------------------------------------------------------------
# Events
# --------------------------------------------------------------------------


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def _publish(topic: str, payload: Dict[str, Any]) -> None:
    try:
        from korenet_infrastructure.middleware.event_bus_singleton import (
            _publish as bus_publish,
        )

        bus_publish(topic, payload)
    except Exception as routing_error:  # never mask the original event
        logger.error(
            json.dumps(
                {
                    **payload,
                    "eventType": "ErrorRoutingFailed",
                    "originalEventType": payload.get("eventType"),
                    "exceptionType": type(routing_error).__name__,
                }
            )
        )


def _event(
    event_type: str,
    correlation_id: str,
    causation_id: str,
    detail: Dict[str, Any],
    severity: str = "INFO",
) -> Dict[str, Any]:
    timestamp = _now_iso()
    return {
        "eventType": event_type,
        "eventId": str(uuid.uuid4()),
        "source": "banking-rails-aceudo-gab-h2h",
        "institution": GAB_INSTITUTION,
        "integrationType": GAB_INTEGRATION_TYPE,
        "severity": severity,
        "correlationId": correlation_id,
        "causationId": causation_id,
        "timestamp": timestamp,
        "timestampUtc": timestamp,
        **detail,
    }


def _emit_audit(event: Dict[str, Any]) -> None:
    logger.info(json.dumps(event))
    _publish(AUDIT_TOPIC, event)


def _emit_error(event: Dict[str, Any]) -> None:
    logger.error(json.dumps(event))
    _publish(ERROR_TOPIC, event)


# --------------------------------------------------------------------------
# Configuration
# --------------------------------------------------------------------------


def _env(name: str) -> str:
    return os.environ.get(name, "").strip()


def _truthy(value: str) -> bool:
    return value.strip().lower() in {"1", "true", "yes", "on"}


def derive_key_id(public_key: Ed25519PublicKey, prefix: str = "korenet-gab") -> str:
    """Deterministic key ID: prefix + first 16 hex of SHA-256(raw public key)."""
    raw = public_key.public_bytes(
        serialization.Encoding.Raw, serialization.PublicFormat.Raw
    )
    return f"{prefix}-{hashlib.sha256(raw).hexdigest()[:16]}"


def load_private_key(pem: str) -> Ed25519PrivateKey:
    try:
        key = serialization.load_pem_private_key(pem.encode("utf-8"), password=None)
    except (ValueError, TypeError) as exc:
        raise GabConfigurationError(
            "ACEUDO_GAB_H2H_SIGNING_KEY_PEM is not a readable unencrypted PEM key"
        ) from exc
    if not isinstance(key, Ed25519PrivateKey):
        raise GabConfigurationError("GAB signing key must be an Ed25519 key")
    return key


@dataclass(frozen=True)
class AceudoGabH2HConfig:
    """Channel settings. Credentials come from Key Vault via the environment."""

    base_url: str
    sender_id: str
    key_id: str
    signing_key_pem: str = field(repr=False)
    api_credential: str = field(repr=False)
    enabled: bool = False
    connect_timeout_s: float = 10.0
    read_timeout_s: float = 30.0
    max_read_attempts: int = 3

    @classmethod
    def from_env(cls) -> "AceudoGabH2HConfig":
        def _float(name: str, default: str) -> float:
            raw = _env(name) or default
            try:
                return float(raw)
            except ValueError as exc:
                raise GabConfigurationError(f"{name} must be a number") from exc

        attempts_raw = _env("ACEUDO_GAB_H2H_MAX_READ_ATTEMPTS") or "3"
        if not attempts_raw.isdigit():
            raise GabConfigurationError(
                "ACEUDO_GAB_H2H_MAX_READ_ATTEMPTS must be an integer"
            )
        return cls(
            base_url=_env("ACEUDO_GAB_H2H_BASE_URL") or GAB_H2H_BASE_URL,
            sender_id=_env("ACEUDO_GAB_H2H_SENDER_ID"),
            key_id=_env("ACEUDO_GAB_H2H_KEY_ID"),
            signing_key_pem=os.environ.get("ACEUDO_GAB_H2H_SIGNING_KEY_PEM", ""),
            api_credential=_env("ACEUDO_GAB_H2H_API_CREDENTIAL"),
            enabled=_truthy(_env("ACEUDO_GAB_H2H_ENABLED")),
            connect_timeout_s=_float("ACEUDO_GAB_H2H_CONNECT_TIMEOUT_S", "10"),
            read_timeout_s=_float("ACEUDO_GAB_H2H_READ_TIMEOUT_S", "30"),
            max_read_attempts=max(1, int(attempts_raw)),
        )

    def validate_endpoint(self) -> None:
        parts = urlsplit(self.base_url)
        if parts.scheme != "https":
            raise GabConfigurationError("GAB H2H requires HTTPS")
        if parts.hostname == GAB_RETIRED_DIRECT_IP:
            raise GabConfigurationError(
                f"{GAB_RETIRED_DIRECT_IP} is retired; connect to {GAB_H2H_HOST}"
            )
        if re.fullmatch(r"[0-9.]+|\[?[0-9a-fA-F:]+\]?", parts.hostname or ""):
            raise GabConfigurationError(
                "GAB gateway IPs are Cloudflare-managed; use the hostname"
            )
        if (parts.port or GAB_H2H_PORT) != GAB_H2H_PORT:
            raise GabConfigurationError("GAB H2H is served on port 443 only")
        if parts.path not in ("", "/") or parts.query or parts.fragment:
            raise GabConfigurationError("ACEUDO_GAB_H2H_BASE_URL must be an origin")

    def missing_fields(self) -> List[str]:
        missing = []
        if not self.sender_id:
            missing.append("ACEUDO_GAB_H2H_SENDER_ID")
        if not self.key_id:
            missing.append("ACEUDO_GAB_H2H_KEY_ID")
        if not self.signing_key_pem.strip():
            missing.append("ACEUDO_GAB_H2H_SIGNING_KEY_PEM")
        if not self.api_credential:
            missing.append("ACEUDO_GAB_H2H_API_CREDENTIAL")
        return missing

    def validate(self) -> None:
        self.validate_endpoint()
        missing = self.missing_fields()
        if missing:
            raise GabConfigurationError(
                "GAB H2H sender not provisioned; missing: " + ", ".join(missing)
            )
        if not _COUNTERPARTY_ID_RE.match(self.sender_id):
            raise GabConfigurationError(
                "ACEUDO_GAB_H2H_SENDER_ID must be 1-64 of A-Z a-z 0-9 _ -"
            )
        if not _CREDENTIAL_RE.match(self.api_credential):
            raise GabConfigurationError(
                "ACEUDO_GAB_H2H_API_CREDENTIAL is not a GAB-issued GFS credential"
            )
        if not _KEY_ID_RE.match(self.key_id):
            raise GabConfigurationError("ACEUDO_GAB_H2H_KEY_ID has invalid characters")
        key = load_private_key(self.signing_key_pem)
        expected_suffix = derive_key_id(key.public_key()).rsplit("-", 1)[1]
        if not self.key_id.endswith("-" + expected_suffix):
            raise GabConfigurationError(
                "signing key does not match the key ID registered with GAB"
            )

    def redacted(self) -> Dict[str, Any]:
        return {
            "baseUrl": self.base_url,
            "senderId": self.sender_id,
            "keyId": self.key_id,
            "signingKeyPresent": bool(self.signing_key_pem.strip()),
            "apiCredentialPresent": bool(self.api_credential),
            "authScheme": GFS_AUTH_SCHEME,
            "signingProtocol": GFS1_VERSION,
            "transmissionEnabled": self.enabled,
            "missing": self.missing_fields(),
        }


# --------------------------------------------------------------------------
# Request signing (GFS1)
# --------------------------------------------------------------------------


def gfs1_signing_base(
    method: str,
    path: str,
    timestamp: str,
    nonce: str,
    idempotency_key: str,
    body: bytes,
) -> bytes:
    """Seven LF-joined lines, no trailing LF; line 6 is the Idempotency-Key."""
    if not re.fullmatch(r"\d{10}", timestamp):
        raise GabValidationError("GFS1 timestamp must be 10-digit Unix seconds")
    if not _NONCE_RE.match(nonce):
        raise GabValidationError("GFS1 nonce must be 16-128 of A-Z a-z 0-9 _ -")
    if not path.startswith("/") or "?" in path or "#" in path:
        raise GabValidationError("GFS1 signs the exact request path only")
    lines = [
        GFS1_VERSION,
        method.upper(),
        path,
        timestamp,
        nonce,
        idempotency_key or "",
        hashlib.sha256(body).hexdigest(),
    ]
    return "\n".join(lines).encode("utf-8")


def sign_gfs1(
    method: str,
    path: str,
    body: Optional[bytes],
    private_key: Ed25519PrivateKey,
    counterparty_id: str,
    credential: str,
    idempotency_key: Optional[str] = None,
    timestamp: Optional[int] = None,
    nonce: Optional[str] = None,
) -> Dict[str, str]:
    """GFS1 auth headers for one request. A fresh nonce is drawn per call."""
    ts = str(int(time.time()) if timestamp is None else timestamp)
    nonce = nonce or secrets.token_urlsafe(24)
    base = gfs1_signing_base(
        method, path, ts, nonce, idempotency_key or "", body or b""
    )
    headers = {
        "Authorization": f"{GFS_AUTH_SCHEME} {counterparty_id}.{credential}",
        TIMESTAMP_HEADER: ts,
        NONCE_HEADER: nonce,
        SIGNATURE_HEADER: base64.b64encode(private_key.sign(base)).decode(),
    }
    if idempotency_key:
        headers[IDEMPOTENCY_HEADER] = idempotency_key
    return headers


def verify_gfs1(
    method: str,
    path: str,
    headers: Mapping[str, str],
    body: Optional[bytes],
    public_key: Ed25519PublicKey,
) -> bool:
    """Verify a request produced by :func:`sign_gfs1`. Used for self-test."""
    try:
        base = gfs1_signing_base(
            method,
            path,
            headers[TIMESTAMP_HEADER],
            headers[NONCE_HEADER],
            headers.get(IDEMPOTENCY_HEADER, ""),
            body or b"",
        )
        public_key.verify(base64.b64decode(headers[SIGNATURE_HEADER]), base)
    except Exception:
        return False
    return True


def _gab_error_code(body: Any) -> str:
    if isinstance(body, Mapping):
        error = body.get("error")
        if isinstance(error, Mapping) and isinstance(error.get("code"), str):
            return error["code"]
    return ""


def _gab_body_correlation_id(body: Any) -> str:
    if isinstance(body, Mapping):
        error = body.get("error")
        if isinstance(error, Mapping) and isinstance(error.get("correlationId"), str):
            return error["correlationId"]
    return ""


# --------------------------------------------------------------------------
# Payload models
# --------------------------------------------------------------------------


def _canonical(payload: Mapping[str, Any]) -> bytes:
    return json.dumps(payload, separators=(",", ":"), sort_keys=True).encode("utf-8")


def fingerprint(payload: Mapping[str, Any]) -> str:
    return "sha256:" + hashlib.sha256(_canonical(payload)).hexdigest()


def fiat_credit_instruction_payload(
    sender_institution_id: str,
    external_reference: str,
    currency: str,
    declared_amount: Any,
    beneficiary_account_number: str,
) -> Dict[str, Any]:
    """GFS v1 FIAT_CREDIT body per the GAB beneficiary-activation pack (Rev 3).

    The deployed GAB contract uses ``externalReference`` / ``instructionType`` /
    ``declaredAmount`` / ``beneficiary.accountNumber`` / ``sender.institutionId``
    — not the provisional ``GfsInstruction`` field names.
    """
    currency = (currency or "").strip().upper()
    if not _CURRENCY_RE.match(currency):
        raise GabValidationError("currency must be an ISO 4217 alpha code")
    if not (external_reference or "").strip():
        raise GabValidationError("externalReference is required")
    if not (beneficiary_account_number or "").strip():
        raise GabValidationError("beneficiary.accountNumber is required")
    institution = (sender_institution_id or "").strip()
    if not institution:
        raise GabValidationError("sender.institutionId is required")
    return {
        "externalReference": external_reference.strip(),
        "instructionType": "FIAT_CREDIT",
        "currency": currency,
        "declaredAmount": str(_amount(declared_amount)),
        "beneficiary": {"accountNumber": beneficiary_account_number.strip()},
        "sender": {"institutionId": institution},
    }


def _validate_instruction_id(instruction_id: str) -> str:
    value = (instruction_id or "").strip()
    if not _INSTRUCTION_ID_RE.match(value):
        raise GabValidationError(
            "instructionId must be 3-64 chars of [A-Za-z0-9._:-], starting alphanumeric"
        )
    return value


def _amount(value: Any) -> Decimal:
    try:
        amount = Decimal(str(value)).quantize(Decimal("0.01"))
    except (InvalidOperation, ValueError) as exc:
        raise GabValidationError(f"amount {value!r} is not a decimal") from exc
    if amount <= 0:
        raise GabValidationError("amount must be positive")
    return amount


def _mask(account: str) -> str:
    digits = (account or "").replace(" ", "")
    return ("*" * max(0, len(digits) - 4)) + digits[-4:]


@dataclass(frozen=True)
class GfsInstruction:
    """A single GFS fiat instruction (field mapping pending GAB schema)."""

    instruction_id: str
    currency: str
    amount: Any
    beneficiary_name: str
    beneficiary_account: str
    beneficiary_bank: str
    reference: str
    beneficiary_bank_code: str = ""
    ordering_party: str = ""
    purpose: str = ""

    def to_payload(self, sender_id: str) -> Dict[str, Any]:
        instruction_id = _validate_instruction_id(self.instruction_id)
        currency = (self.currency or "").strip().upper()
        if not _CURRENCY_RE.match(currency):
            raise GabValidationError("currency must be an ISO 4217 alpha code")
        errors = [
            name
            for name, value in (
                ("beneficiaryName", self.beneficiary_name),
                ("beneficiaryAccount", self.beneficiary_account),
                ("beneficiaryBank", self.beneficiary_bank),
                ("reference", self.reference),
            )
            if not (value or "").strip()
        ]
        if errors:
            raise GabValidationError("missing instruction fields: " + ", ".join(errors))
        payload: Dict[str, Any] = {
            "instructionId": instruction_id,
            "senderId": sender_id,
            "currency": currency,
            "amount": str(_amount(self.amount)),
            "beneficiary": {
                "name": self.beneficiary_name.strip(),
                "account": self.beneficiary_account.replace(" ", ""),
                "bank": self.beneficiary_bank.strip(),
            },
            "reference": self.reference.strip(),
        }
        if self.beneficiary_bank_code.strip():
            payload["beneficiary"]["bankCode"] = self.beneficiary_bank_code.strip()
        if self.ordering_party.strip():
            payload["orderingParty"] = self.ordering_party.strip()
        if self.purpose.strip():
            payload["purpose"] = self.purpose.strip()
        return payload

    def masked(self) -> Dict[str, Any]:
        return {
            "instructionId": self.instruction_id,
            "currency": self.currency,
            "amount": str(self.amount),
            "beneficiaryAccount": _mask(self.beneficiary_account),
            "reference": self.reference,
        }


@dataclass(frozen=True)
class SettlementEvidence:
    """Settlement evidence for a submitted instruction."""

    instruction_id: str
    evidence_type: str
    evidence_reference: str
    amount: Any
    currency: str
    document_sha256: str = ""
    value_date: str = ""

    def to_payload(self, sender_id: str) -> Dict[str, Any]:
        currency = (self.currency or "").strip().upper()
        if not _CURRENCY_RE.match(currency):
            raise GabValidationError("currency must be an ISO 4217 alpha code")
        if not self.evidence_type.strip() or not self.evidence_reference.strip():
            raise GabValidationError("evidenceType and evidenceReference are required")
        if self.document_sha256 and not re.fullmatch(
            r"[0-9a-f]{64}", self.document_sha256
        ):
            raise GabValidationError("documentSha256 must be 64 lowercase hex chars")
        payload: Dict[str, Any] = {
            "instructionId": _validate_instruction_id(self.instruction_id),
            "senderId": sender_id,
            "evidenceType": self.evidence_type.strip(),
            "evidenceReference": self.evidence_reference.strip(),
            "amount": str(_amount(self.amount)),
            "currency": currency,
        }
        if self.document_sha256:
            payload["documentSha256"] = self.document_sha256
        if self.value_date:
            payload["valueDate"] = self.value_date
        return payload


@dataclass(frozen=True)
class GabSubmissionAuthorization:
    """Approval produced by the governed runbook path for one exact payload."""

    runbook_id: str
    confirmation_phrase: str
    approval_envelope_id: str
    payload_fingerprint: str
    maker: str
    checker: str
    pnr_armed: bool
    kill_switch_clear: bool

    def problems(self, expected_fingerprint: str) -> List[str]:
        problems = []
        expected_phrase = GAB_RUNBOOK_CONFIRMATION_PHRASES.get(self.runbook_id)
        if expected_phrase is None:
            problems.append(f"runbook {self.runbook_id!r} is not a GAB submit runbook")
        elif self.confirmation_phrase != expected_phrase:
            problems.append("confirmation phrase does not match the runbook")
        if not self.approval_envelope_id.strip():
            problems.append("approval envelope id is missing")
        if self.payload_fingerprint != expected_fingerprint:
            problems.append("approval is bound to a different payload")
        maker, checker = self.maker.strip(), self.checker.strip()
        if not maker or not checker:
            problems.append("maker and checker are both required")
        elif maker.lower() == checker.lower():
            problems.append("maker and checker must be different people")
        if not self.pnr_armed:
            problems.append("PNR preflight is not armed")
        if not self.kill_switch_clear:
            problems.append("kill-switch is engaged")
        return problems


@dataclass
class GabResponse:
    status_code: int
    body: Any
    request_id: str
    correlation_id: str
    gab_request_id: str = ""
    gab_correlation_id: str = ""

    def to_dict(self) -> Dict[str, Any]:
        return {
            "statusCode": self.status_code,
            "body": self.body,
            "requestId": self.request_id,
            "correlationId": self.correlation_id,
            "gabRequestId": self.gab_request_id,
            "gabCorrelationId": self.gab_correlation_id,
        }


# --------------------------------------------------------------------------
# Client
# --------------------------------------------------------------------------


def _status_word(body: Any) -> str:
    if isinstance(body, Mapping):
        for key in ("status", "state", "settlementStatus", "reconciliationStatus"):
            value = body.get(key)
            if isinstance(value, str) and value.strip():
                return value.strip().upper()
    return ""


class AceudoGabH2HClient:
    """Signed HTTPS client for the GAB GFS API v1."""

    def __init__(
        self,
        config: Optional[AceudoGabH2HConfig] = None,
        session: Optional[requests.Session] = None,
        sleep: Callable[[float], None] = time.sleep,
    ) -> None:
        self._config = config if config is not None else AceudoGabH2HConfig.from_env()
        self._config.validate_endpoint()
        self._session = session or requests.Session()
        self._session.trust_env = False
        self._sleep = sleep
        self._submitted: Dict[str, str] = {}

    @property
    def config(self) -> AceudoGabH2HConfig:
        return self._config

    # -- transport --------------------------------------------------------

    def _url(self, path: str) -> str:
        return self._config.base_url.rstrip("/") + path

    def _headers(
        self, method: str, path: str, body: Optional[bytes], idempotency_key: str
    ) -> Dict[str, str]:
        headers = {"Accept": "application/json", "User-Agent": "KoreNet-GAB-H2H/1.0"}
        if body is not None:
            headers["Content-Type"] = "application/json"
        headers.update(
            sign_gfs1(
                method,
                path,
                body,
                load_private_key(self._config.signing_key_pem),
                self._config.sender_id,
                self._config.api_credential,
                idempotency_key=idempotency_key,
            )
        )
        return headers

    @staticmethod
    def _decode(response: requests.Response) -> Any:
        raw = response.content[:_MAX_RESPONSE_BYTES]
        if not raw:
            return None
        try:
            return json.loads(raw)
        except ValueError:
            return {"raw": raw.decode("utf-8", errors="replace")[:2000]}

    def _classify(
        self, response: requests.Response, body: Any
    ) -> Optional[GabH2HError]:
        status = response.status_code
        text = body.get("raw", "") if isinstance(body, dict) else ""
        if status == 530 or any(marker in text for marker in _CLOUDFLARE_TUNNEL_ERRORS):
            return GabGatewayUnavailable(
                f"Cloudflare tunnel to {GAB_H2H_HOST} is down (HTTP {status})"
            )
        gab_code = _gab_error_code(body)
        suffix = f" [{gab_code}]" if gab_code else ""
        if status in (401, 403):
            return GabAuthenticationRejected(
                f"GAB rejected sender credentials or signature (HTTP {status}){suffix}"
            )
        if status == 404:
            return GabNotFound(f"GAB has no record for this identifier{suffix}")
        if status == 409:
            return GabIdempotencyConflict(
                f"GAB reports an idempotency or nonce replay conflict{suffix}"
            )
        if status in (408, 429) or status >= 500:
            error = GabGatewayUnavailable(f"GAB gateway returned HTTP {status}")
            return error
        if status >= 400:
            return GabRequestRejected(f"GAB rejected the request (HTTP {status})")
        return None

    def _call(
        self,
        method: str,
        path: str,
        operation: str,
        correlation_id: Optional[str],
        payload: Optional[Dict[str, Any]] = None,
        idempotency_key: Optional[str] = None,
    ) -> GabResponse:
        self._config.validate()
        correlation_id = correlation_id or str(uuid.uuid4())
        is_write = method == "POST"
        attempts = 1 if is_write else self._config.max_read_attempts
        url = self._url(path)
        body = _canonical(payload) if payload is not None else None
        audit_detail = {"operation": operation, "method": method, "path": path}

        last_error: Optional[GabH2HError] = None
        for attempt in range(1, attempts + 1):
            request_id = str(uuid.uuid4())
            headers = self._headers(method, path, body, idempotency_key or "")
            _emit_audit(
                _event(
                    "GabH2HRequestSent",
                    correlation_id,
                    request_id,
                    {**audit_detail, "attempt": attempt},
                )
            )
            try:
                response = self._session.request(
                    method,
                    url,
                    headers=headers,
                    data=body,
                    timeout=(
                        self._config.connect_timeout_s,
                        self._config.read_timeout_s,
                    ),
                    allow_redirects=False,
                    verify=True,
                )
            except requests.exceptions.SSLError as exc:
                last_error = GabGatewayUnavailable(f"TLS validation failed: {exc}")
                last_error.retryable = False
            except requests.exceptions.ConnectTimeout as exc:
                last_error = GabGatewayUnavailable(f"connect timeout: {exc}")
            except (
                requests.exceptions.Timeout,
                requests.exceptions.ConnectionError,
            ) as exc:
                if is_write:
                    last_error = GabAmbiguousSubmission(
                        f"{operation} outcome unknown ({type(exc).__name__}); query "
                        "status before any retry and reuse the same Idempotency-Key"
                    )
                else:
                    last_error = GabGatewayUnavailable(f"{type(exc).__name__}: {exc}")
            else:
                decoded = self._decode(response)
                error = self._classify(response, decoded)
                gab_request_id = response.headers.get(
                    REQUEST_ID_HEADER, ""
                ) or response.headers.get("CF-Ray", "")
                gab_correlation_id = response.headers.get(CORRELATION_HEADER, "")
                if error is None:
                    _emit_audit(
                        _event(
                            "GabH2HResponseReceived",
                            correlation_id,
                            request_id,
                            {
                                **audit_detail,
                                "statusCode": response.status_code,
                                "gabStatus": _status_word(decoded),
                                "gabRequestId": gab_request_id,
                                "gabCorrelationId": gab_correlation_id,
                            },
                        )
                    )
                    return GabResponse(
                        response.status_code,
                        decoded,
                        request_id,
                        correlation_id,
                        gab_request_id,
                        gab_correlation_id,
                    )
                if (
                    is_write
                    and isinstance(error, GabGatewayUnavailable)
                    and response.status_code >= 500
                ):
                    error = GabAmbiguousSubmission(
                        f"{operation} returned HTTP {response.status_code}; outcome "
                        "unknown, query status before any retry"
                    )
                error.status_code = response.status_code
                error.gab_error_code = _gab_error_code(decoded)
                error.gab_correlation_id = gab_correlation_id
                last_error = error
            if not last_error.retryable or attempt == attempts:
                break
            self._sleep(min(2 ** (attempt - 1), 8))

        assert last_error is not None
        _emit_error(
            _event(
                "GabH2HCallFailed",
                correlation_id,
                correlation_id,
                {
                    **audit_detail,
                    "error": {"code": last_error.code, "message": str(last_error)},
                    "gabErrorCode": getattr(last_error, "gab_error_code", ""),
                    "gabCorrelationId": getattr(last_error, "gab_correlation_id", ""),
                },
                severity="HIGH",
            )
        )
        raise last_error

    # -- read endpoints ---------------------------------------------------

    def _read(
        self,
        template: str,
        operation: str,
        instruction_id: str,
        correlation_id: Optional[str],
    ) -> GabResponse:
        instruction_id = _validate_instruction_id(instruction_id)
        path = template.format(instructionId=quote(instruction_id, safe=""))
        return self._call("GET", path, operation, correlation_id)

    def get_instruction_status(
        self, instruction_id: str, correlation_id: Optional[str] = None
    ) -> GabResponse:
        return self._read(
            PATH_INSTRUCTION_STATUS,
            "instruction-status",
            instruction_id,
            correlation_id,
        )

    def get_settlement_status(
        self, instruction_id: str, correlation_id: Optional[str] = None
    ) -> GabResponse:
        return self._read(
            PATH_SETTLEMENT_STATUS, "settlement-status", instruction_id, correlation_id
        )

    def get_transaction_status(
        self, instruction_id: str, correlation_id: Optional[str] = None
    ) -> GabResponse:
        return self._read(
            PATH_TRANSACTION_STATUS,
            "transaction-status",
            instruction_id,
            correlation_id,
        )

    def get_reconciliation(
        self, instruction_id: str, correlation_id: Optional[str] = None
    ) -> GabResponse:
        return self._read(
            PATH_RECONCILIATION, "reconciliation", instruction_id, correlation_id
        )

    # -- write endpoints --------------------------------------------------

    def _authorize(
        self,
        operation: str,
        payload: Dict[str, Any],
        authorization: Optional[GabSubmissionAuthorization],
        correlation_id: str,
    ) -> str:
        payload_fp = fingerprint(payload)
        problems: List[str] = []
        if not self._config.enabled:
            problems.append("ACEUDO_GAB_H2H_ENABLED is off")
        if authorization is None:
            problems.append("no runbook authorization presented")
        else:
            problems.extend(authorization.problems(payload_fp))
        if problems:
            _emit_error(
                _event(
                    "GabH2HTransmissionBlocked",
                    correlation_id,
                    correlation_id,
                    {
                        "operation": operation,
                        "instructionId": payload.get("instructionId"),
                        "payloadFingerprint": payload_fp,
                        "error": {
                            "code": GabTransmissionBlocked.code,
                            "message": "; ".join(problems),
                        },
                    },
                    severity="HIGH",
                )
            )
            raise GabTransmissionBlocked(f"{operation} blocked: " + "; ".join(problems))
        return payload_fp

    def _check_replay(self, key: str, payload_fp: str) -> None:
        prior = self._submitted.get(key)
        if prior is not None and prior != payload_fp:
            raise GabIdempotencyConflict(
                f"{key} was already submitted with different material"
            )

    def build_instruction_payload(
        self, instruction: GfsInstruction
    ) -> Tuple[Dict[str, Any], str]:
        """Return the exact payload and the fingerprint an approval must bind to."""
        payload = instruction.to_payload(self._config.sender_id)
        return payload, fingerprint(payload)

    def build_settlement_evidence_payload(
        self, evidence: SettlementEvidence
    ) -> Tuple[Dict[str, Any], str]:
        payload = evidence.to_payload(self._config.sender_id)
        return payload, fingerprint(payload)

    def submit_instruction(
        self,
        instruction: GfsInstruction,
        authorization: Optional[GabSubmissionAuthorization],
        correlation_id: Optional[str] = None,
    ) -> GabResponse:
        """POST a GFS instruction. Acceptance is not receipt of funds."""
        correlation_id = correlation_id or str(uuid.uuid4())
        payload, _ = self.build_instruction_payload(instruction)
        payload_fp = self._authorize(
            "submit-instruction", payload, authorization, correlation_id
        )
        key = f"instr-{payload['instructionId']}"
        self._check_replay(key, payload_fp)
        # Durable claim keyed on the stable instruction id + payload
        # fingerprint — survives restarts and cross-process replays (W12).
        leg_instruction = {
            "operation": "submit-instruction",
            "idempotency_key": key,
            "payload_fingerprint": payload_fp,
            "instruction_id": payload.get("instructionId"),
            "instruction_type": payload.get("instructionType"),
            "currency": payload.get("currency"),
            "declared_amount": str(payload.get("declaredAmount", "")),
        }
        response = _gab_guarded_call(
            self,
            payment_id=f"GAB:{key}",
            instruction=leg_instruction,
            operation="submit-instruction",
            correlation_id=correlation_id,
            path=PATH_SUBMIT_INSTRUCTION,
            payload=payload,
            idempotency_key=key,
        )
        self._submitted[key] = payload_fp
        _emit_audit(
            _event(
                "GabInstructionAccepted",
                correlation_id,
                response.request_id,
                {
                    "instruction": instruction.masked(),
                    "payloadFingerprint": payload_fp,
                    "approvalEnvelopeId": (
                        authorization.approval_envelope_id if authorization else ""
                    ),
                    "gabStatus": _status_word(response.body),
                    "fundsReceiptConfirmed": False,
                },
            )
        )
        return response

    def build_fiat_credit_payload(
        self,
        external_reference: str,
        currency: str,
        declared_amount: Any,
        beneficiary_account_number: str,
        sender_institution_id: Optional[str] = None,
    ) -> Tuple[Dict[str, Any], str]:
        """Exact Rev-3 FIAT_CREDIT body and the fingerprint to approve."""
        payload = fiat_credit_instruction_payload(
            sender_institution_id or self._config.sender_id,
            external_reference,
            currency,
            declared_amount,
            beneficiary_account_number,
        )
        return payload, fingerprint(payload)

    def submit_fiat_credit_instruction(
        self,
        payload: Dict[str, Any],
        idempotency_key: str,
        authorization: Optional[GabSubmissionAuthorization],
        correlation_id: Optional[str] = None,
    ) -> GabResponse:
        """POST a Rev-3 FIAT_CREDIT instruction. Acceptance is not receipt."""
        correlation_id = correlation_id or str(uuid.uuid4())
        if not _IDEMPOTENCY_KEY_RE.match(idempotency_key or ""):
            raise GabValidationError(
                "Idempotency-Key must be 8-128 of A-Z a-z 0-9 _ -"
            )
        payload_fp = self._authorize(
            "submit-instruction", payload, authorization, correlation_id
        )
        self._check_replay(idempotency_key, payload_fp)
        # Durable claim keyed on the caller-supplied Idempotency-Key + payload
        # fingerprint — survives restarts and cross-process replays (W12).
        leg_instruction = {
            "operation": "submit-instruction",
            "idempotency_key": idempotency_key,
            "payload_fingerprint": payload_fp,
            "external_reference": payload.get("externalReference"),
            "instruction_type": payload.get("instructionType"),
            "currency": payload.get("currency"),
            "declared_amount": str(payload.get("declaredAmount", "")),
        }
        response = _gab_guarded_call(
            self,
            payment_id=f"GAB:{idempotency_key}",
            instruction=leg_instruction,
            operation="submit-instruction",
            correlation_id=correlation_id,
            path=PATH_SUBMIT_INSTRUCTION,
            payload=payload,
            idempotency_key=idempotency_key,
        )
        self._submitted[idempotency_key] = payload_fp
        _emit_audit(
            _event(
                "GabInstructionAccepted",
                correlation_id,
                response.request_id,
                {
                    "instruction": {
                        "externalReference": payload.get("externalReference"),
                        "instructionType": payload.get("instructionType"),
                        "currency": payload.get("currency"),
                        "declaredAmount": payload.get("declaredAmount"),
                        "beneficiaryAccount": _mask(
                            str(
                                (payload.get("beneficiary") or {}).get(
                                    "accountNumber", ""
                                )
                            )
                        ),
                    },
                    "payloadFingerprint": payload_fp,
                    "approvalEnvelopeId": (
                        authorization.approval_envelope_id if authorization else ""
                    ),
                    "gabStatus": _status_word(response.body),
                    "fundsReceiptConfirmed": False,
                },
            )
        )
        return response

    def submit_settlement_evidence(
        self,
        evidence: SettlementEvidence,
        authorization: Optional[GabSubmissionAuthorization],
        correlation_id: Optional[str] = None,
    ) -> GabResponse:
        correlation_id = correlation_id or str(uuid.uuid4())
        payload, _ = self.build_settlement_evidence_payload(evidence)
        payload_fp = self._authorize(
            "submit-settlement-evidence", payload, authorization, correlation_id
        )
        key = (
            "evid-"
            + hashlib.sha256(
                f"{payload['instructionId']}|{payload['evidenceReference']}".encode()
            ).hexdigest()[:32]
        )
        self._check_replay(key, payload_fp)
        response = self._call(
            "POST",
            PATH_SUBMIT_SETTLEMENT_EVIDENCE,
            "submit-settlement-evidence",
            correlation_id,
            payload=payload,
            idempotency_key=key,
        )
        self._submitted[key] = payload_fp
        return response

    # -- settlement truth -------------------------------------------------

    def assess_beneficiary_credit(
        self,
        instruction: GfsInstruction,
        independent_evidence: Optional[Mapping[str, Any]] = None,
        correlation_id: Optional[str] = None,
    ) -> Dict[str, Any]:
        """
        Combine GAB settlement + reconciliation with independent evidence.

        ``independent_evidence`` is a bank statement line from a channel other
        than this API: ``{"amount", "currency", "reference", "source"}``.
        """
        correlation_id = correlation_id or str(uuid.uuid4())
        payload = instruction.to_payload(self._config.sender_id)
        instruction_id = payload["instructionId"]
        result: Dict[str, Any] = {
            "instructionId": instruction_id,
            "correlationId": correlation_id,
            "settlementStatus": "",
            "reconciliationStatus": "",
            "independentEvidence": "ABSENT",
            "beneficiaryCreditVerified": False,
        }
        try:
            settlement = self.get_settlement_status(instruction_id, correlation_id)
            result["settlementStatus"] = _status_word(settlement.body)
        except GabNotFound:
            result["verdict"] = "NO_SETTLEMENT_RECORD"
            return self._emit_assessment(result)
        if result["settlementStatus"] in _REJECTED_STATES:
            result["verdict"] = "SETTLEMENT_FAILED"
            return self._emit_assessment(result)
        if result["settlementStatus"] not in _SETTLED_STATES:
            result["verdict"] = "INSTRUCTION_NOT_SETTLED"
            return self._emit_assessment(result)
        try:
            recon = self.get_reconciliation(instruction_id, correlation_id)
            result["reconciliationStatus"] = _status_word(recon.body)
        except GabNotFound:
            result["verdict"] = "SETTLEMENT_REPORTED_UNRECONCILED"
            return self._emit_assessment(result)
        if result["reconciliationStatus"] not in _RECONCILED_STATES:
            result["verdict"] = "SETTLEMENT_REPORTED_UNRECONCILED"
            return self._emit_assessment(result)
        if not independent_evidence:
            result["verdict"] = "RECONCILED_PENDING_INDEPENDENT_EVIDENCE"
            return self._emit_assessment(result)
        mismatches = []
        try:
            if _amount(independent_evidence.get("amount")) != Decimal(
                payload["amount"]
            ):
                mismatches.append("amount")
        except GabValidationError:
            mismatches.append("amount")
        if str(independent_evidence.get("currency", "")).upper() != payload["currency"]:
            mismatches.append("currency")
        if (
            str(independent_evidence.get("reference", "")).strip()
            != payload["reference"]
        ):
            mismatches.append("reference")
        if not str(independent_evidence.get("source", "")).strip():
            mismatches.append("source")
        if mismatches:
            result["independentEvidence"] = "MISMATCH:" + ",".join(mismatches)
            result["verdict"] = "INDEPENDENT_EVIDENCE_MISMATCH"
            return self._emit_assessment(result)
        result["independentEvidence"] = "MATCHED"
        result["beneficiaryCreditVerified"] = True
        result["verdict"] = "BENEFICIARY_CREDIT_VERIFIED"
        return self._emit_assessment(result)

    @staticmethod
    def _emit_assessment(result: Dict[str, Any]) -> Dict[str, Any]:
        event = _event(
            "GabBeneficiaryCreditAssessed",
            result["correlationId"],
            result["correlationId"],
            dict(result),
            severity="INFO" if result["beneficiaryCreditVerified"] else "MEDIUM",
        )
        _emit_audit(event)
        return result

    # -- diagnostics ------------------------------------------------------

    def connectivity_check(self) -> Dict[str, Any]:
        """GAB's nonfinancial signed GET of a deliberately missing reference.

        Expected: HTTP 404 ``GFS_NOT_FOUND`` with an ``X-Correlation-ID``. That
        is only a candidate pass: GAB confirms authentication by matching the
        correlation ID and timestamp against its authentication audit. Sent
        once, never retried (every attempt needs a fresh nonce anyway).
        """
        self._config.validate()
        correlation_id = str(uuid.uuid4())
        headers = self._headers("GET", PATH_CONNECTIVITY_CHECK, None, "")
        report: Dict[str, Any] = {
            "path": PATH_CONNECTIVITY_CHECK,
            "counterpartyId": self._config.sender_id,
            "signingProtocol": GFS1_VERSION,
            "sentTimestamp": int(headers[TIMESTAMP_HEADER]),
            "sentAtUtc": datetime.fromtimestamp(
                int(headers[TIMESTAMP_HEADER]), timezone.utc
            ).isoformat(),
            "correlationId": correlation_id,
        }
        try:
            response = self._session.request(
                "GET",
                self._url(PATH_CONNECTIVITY_CHECK),
                headers=headers,
                data=None,
                timeout=(self._config.connect_timeout_s, self._config.read_timeout_s),
                allow_redirects=False,
                verify=True,
            )
        except requests.exceptions.RequestException as exc:
            report.update(
                verdict="UNREACHABLE", error=f"{type(exc).__name__}: {str(exc)[:300]}"
            )
        else:
            decoded = self._decode(response)
            code = _gab_error_code(decoded)
            header_cid = response.headers.get(CORRELATION_HEADER, "")
            body_cid = _gab_body_correlation_id(decoded)
            report.update(
                statusCode=response.status_code,
                gabErrorCode=code,
                gabCorrelationId=header_cid or body_cid,
                responseDate=response.headers.get("Date", ""),
                cfRay=response.headers.get("CF-Ray", ""),
            )
            auditable = bool(header_cid or body_cid) and (
                not (header_cid and body_cid) or header_cid == body_cid
            )
            if response.status_code == 404 and code == "GFS_NOT_FOUND" and auditable:
                verdict = "SIGNED_REQUEST_ACCEPTED_PENDING_GAB_AUDIT_MATCH"
            elif isinstance(self._classify(response, decoded), GabGatewayUnavailable):
                verdict = "GATEWAY_UNAVAILABLE"
            elif response.status_code in (401, 403):
                verdict = "AUTHENTICATION_REJECTED"
            elif response.status_code == 409:
                verdict = "NONCE_REPLAY_REJECTED"
            else:
                verdict = "UNEXPECTED_RESPONSE"
            report["verdict"] = verdict
        ok = report["verdict"] == "SIGNED_REQUEST_ACCEPTED_PENDING_GAB_AUDIT_MATCH"
        event = _event(
            "GabH2HConnectivityCheckCompleted",
            correlation_id,
            correlation_id,
            report,
            severity="INFO" if ok else "HIGH",
        )
        (_emit_audit if ok else _emit_error)(event)
        return report

    def probe(self, timeout_s: float = 15.0) -> Dict[str, Any]:
        """Unauthenticated reachability check: landing page + 401 on status."""
        correlation_id = str(uuid.uuid4())
        report: Dict[str, Any] = {
            "host": urlsplit(self._config.base_url).hostname,
            "checkedAtUtc": _now_iso(),
            "correlationId": correlation_id,
        }
        try:
            landing = self._session.get(
                self._url("/"), timeout=timeout_s, allow_redirects=False, verify=True
            )
            report["tls"] = "VALID"
            body = self._decode(landing)
            tunnel_down = self._classify(landing, body)
            report["landingStatus"] = landing.status_code
            report["cfRay"] = landing.headers.get("CF-Ray", "")
            if isinstance(tunnel_down, GabGatewayUnavailable):
                report["verdict"] = "CLOUDFLARE_TUNNEL_DOWN"
            else:
                status = self._session.get(
                    self._url(
                        PATH_INSTRUCTION_STATUS.format(instructionId="korenet-probe")
                    ),
                    timeout=timeout_s,
                    allow_redirects=False,
                    verify=True,
                )
                report["unauthenticatedStatus"] = status.status_code
                report["verdict"] = (
                    "REACHABLE_AUTH_ENFORCED"
                    if status.status_code == 401
                    else "REACHABLE_UNEXPECTED_AUTH_RESPONSE"
                )
        except requests.exceptions.SSLError as exc:
            report.update(
                tls="INVALID", verdict="TLS_VALIDATION_FAILED", error=str(exc)[:300]
            )
        except requests.exceptions.RequestException as exc:
            report.update(
                verdict="UNREACHABLE", error=f"{type(exc).__name__}: {str(exc)[:300]}"
            )
        event = _event(
            "GabH2HProbeCompleted",
            correlation_id,
            correlation_id,
            report,
            severity=(
                "INFO" if report["verdict"] == "REACHABLE_AUTH_ENFORCED" else "HIGH"
            ),
        )
        (_emit_audit if event["severity"] == "INFO" else _emit_error)(event)
        return report


# --------------------------------------------------------------------------
# CLI (read-only operations only)
# --------------------------------------------------------------------------


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(
        prog="python -m korenet_infrastructure.banking_rails.aceudo_gab_h2h",
        description="GAB GFS API v1 read-only operations. Submissions go through the runbook.",
    )
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("probe", help="unauthenticated TLS/reachability check")
    sub.add_parser("config", help="show redacted configuration")
    sub.add_parser(
        "auth-check", help="GAB nonfinancial signed GET (expects 404 GFS_NOT_FOUND)"
    )
    for name in ("instruction", "settlement", "transaction", "reconciliation"):
        p = sub.add_parser(name, help=f"GET {name} status")
        p.add_argument("instruction_id")
    p = sub.add_parser(
        "build-fiat-credit",
        help="print the GFS v1 FIAT_CREDIT payload and approval fingerprint",
    )
    p.add_argument("--external-reference", required=True)
    p.add_argument("--amount", required=True)
    p.add_argument("--currency", default="USD")
    p.add_argument("--beneficiary-account", required=True)
    p.add_argument("--sender-institution", default="")
    p = sub.add_parser(
        "submit-fiat-credit",
        help="POST a FIAT_CREDIT instruction (runbook-gated, never auto-retried)",
    )
    p.add_argument("--payload-json", required=True,
                   help="path to the exact instruction JSON body")
    p.add_argument("--idempotency-key", required=True)
    p.add_argument("--authorization-json", required=True,
                   help="path to the GabSubmissionAuthorization JSON")
    args = parser.parse_args(argv)

    config = AceudoGabH2HConfig.from_env()
    if args.command == "build-fiat-credit":
        institution = args.sender_institution or config.sender_id
        if not institution:
            print(
                json.dumps(
                    {"error": "sender institution unknown; pass "
                     "--sender-institution or set ACEUDO_GAB_H2H_SENDER_ID"},
                    indent=2,
                )
            )
            return 2
        try:
            payload = fiat_credit_instruction_payload(
                institution,
                args.external_reference,
                args.currency,
                args.amount,
                args.beneficiary_account,
            )
        except GabValidationError as exc:
            print(json.dumps({"error": exc.code, "message": str(exc)}, indent=2))
            return 2
        print(
            json.dumps(
                {"payload": payload, "payloadFingerprint": fingerprint(payload)},
                indent=2,
            )
        )
        return 0
    if args.command == "config":
        print(json.dumps(config.redacted(), indent=2))
        return 0 if not config.missing_fields() else 2
    client = AceudoGabH2HClient(config)
    if args.command == "auth-check":
        try:
            report = client.connectivity_check()
        except GabH2HError as exc:
            print(json.dumps({"error": exc.code, "message": str(exc)}, indent=2))
            return 2
        print(json.dumps(report, indent=2))
        return 0 if report["verdict"].startswith("SIGNED_REQUEST_ACCEPTED") else 1
    if args.command == "probe":
        report = client.probe()
        print(json.dumps(report, indent=2))
        return 0 if report["verdict"] == "REACHABLE_AUTH_ENFORCED" else 1
    if args.command == "submit-fiat-credit":
        try:
            with open(args.payload_json, "r", encoding="utf-8") as handle:
                payload = json.load(handle)
            with open(args.authorization_json, "r", encoding="utf-8") as handle:
                auth_raw = json.load(handle)
            authorization = GabSubmissionAuthorization(**auth_raw)
        except (OSError, ValueError, TypeError) as exc:
            print(json.dumps({"error": "invalid input file", "message": str(exc)}, indent=2))
            return 2
        try:
            response = client.submit_fiat_credit_instruction(
                payload, args.idempotency_key, authorization
            )
        except GabH2HError as exc:
            print(
                json.dumps(
                    {
                        "error": exc.code,
                        "message": str(exc),
                        "gabErrorCode": getattr(exc, "gab_error_code", ""),
                        "gabCorrelationId": getattr(exc, "gab_correlation_id", ""),
                    },
                    indent=2,
                )
            )
            return 1
        print(json.dumps(response.to_dict(), indent=2, default=str))
        return 0
    reader = {
        "instruction": client.get_instruction_status,
        "settlement": client.get_settlement_status,
        "transaction": client.get_transaction_status,
        "reconciliation": client.get_reconciliation,
    }[args.command]
    try:
        print(json.dumps(reader(args.instruction_id).to_dict(), indent=2, default=str))
    except GabH2HError as exc:
        print(json.dumps({"error": exc.code, "message": str(exc)}, indent=2))
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
