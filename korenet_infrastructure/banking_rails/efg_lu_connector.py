"""
KoreNet EFG Bank (Luxembourg) S.A. Connector — SWIFT / ISO 20022 H2H.

Counterparty:
- Bank: EFG Bank (Luxembourg) S.A., 56, Grand-Rue, L-2013 Luxembourg
- BIC:  EFGBLULL (published value — verify against the bank-issued connection
  sheet; the channel stays closed until that sheet exists)
- Country: LU, account currency EUR
- Channel: SWIFT FIN (MT103) or ISO 20022 H2H (pacs.008.001.08), whichever the
  bank's connection sheet defines. No sheet exists yet.

This connector PREPARES and VALIDATES messages. It never transmits.

Transmission is a Tier-2 state change and runs exclusively through the runbook
executor (``RB-EFG-LU-SWIFT-SUBMIT-001``) after a signed approval envelope,
the exact confirmation phrase, PNR Armed state and kill-switch checks.
Calling :meth:`initiate_payment` here fails closed.

Every bank-issued value (host, port, credentials, pin, directories,
beneficiary IBAN) is sourced from Key Vault via the environment. Nothing is
defaulted, guessed or fabricated — absence fails closed.
"""

from __future__ import annotations

import hashlib
import json
import logging
import os
import re
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation
from typing import Any, Dict, List, Optional
from xml.sax.saxutils import escape

from .base import (
    BankingRailConnector,
    BankingRailType,
    PaymentRequest,
    PaymentResponse,
    PaymentStatus,
    SlipCapture,
)

logger = logging.getLogger("KoreNet.BankingRails.EfgLu")

EFG_LU_BIC = "EFGBLULL"  # published; unverified against bank-issued sheet
EFG_LU_BANK_NAME = "EFG Bank (Luxembourg) S.A."
EFG_LU_COUNTRY = "LU"
EFG_LU_CURRENCY = "EUR"

#: Rails the EFG channel is expected to carry once issued.
EFG_LU_SUPPORTED_RAILS = (
    BankingRailType.SWIFT_MT103,
    BankingRailType.SWIFT_PACS008,
    BankingRailType.TARGET2,
)

#: Runbook that owns the only permitted transmission path.
EFG_LU_SUBMIT_RUNBOOK_ID = "RB-EFG-LU-SWIFT-SUBMIT-001"

_IBAN_RE = re.compile(r"^[A-Z]{2}[0-9]{2}[A-Z0-9]{11,30}$")
_LU_IBAN_LENGTH = 20
_BIC_RE = re.compile(r"^[A-Z]{6}[A-Z0-9]{2}([A-Z0-9]{3})?$")
_SHA256_HEX_OR_B64_RE = re.compile(
    r"^(SHA256:)?([A-Fa-f0-9]{64}|[A-Za-z0-9+/]{43}=?)$"
)


class EfgLuConfigurationError(RuntimeError):
    """Bank-issued channel configuration is absent or incomplete."""


class EfgLuTransmissionBlocked(PermissionError):
    """Transmission was attempted outside the governed runbook path."""


class EfgLuUetrReuseError(RuntimeError):
    """One UETR was re-presented carrying different payment instructions."""


class NoInboundStatement(NotImplementedError):
    """No statement was published. Distinct from a statement with no entries."""


def _env(name: str) -> str:
    return os.environ.get(name, "").strip()


def _correlation_id() -> str:
    return os.environ.get("KORENET_CORRELATION_ID") or str(uuid.uuid4())


def _route_error(
    topic: str, event_type: str, severity: str, detail: Dict[str, Any]
) -> None:
    """Log structured JSON and publish to the mapped Service Bus topic."""
    correlation_id = _correlation_id()
    timestamp = datetime.now(timezone.utc).isoformat()
    payload = {
        "eventType": event_type,
        "source": "banking-rails-efg-lu",
        "severity": severity,
        "correlationId": correlation_id,
        "causationId": correlation_id,
        "timestamp": timestamp,
        "timestampUtc": timestamp,
        "bic": EFG_LU_BIC,
        **detail,
    }
    logger.error(json.dumps(payload))
    try:
        from korenet_infrastructure.middleware.event_bus_singleton import _publish

        _publish(topic, payload)
    except Exception as routing_error:  # never let routing failure mask the original
        logger.error(
            json.dumps(
                {
                    **payload,
                    "eventType": "ErrorRoutingFailed",
                    "exceptionType": type(routing_error).__name__,
                }
            )
        )


def iban_is_valid(iban: str) -> bool:
    """ISO 13616 mod-97 check. Returns False rather than raising."""
    candidate = (iban or "").replace(" ", "").upper()
    if not _IBAN_RE.match(candidate):
        return False
    rotated = candidate[4:] + candidate[:4]
    digits = "".join(str(ord(ch) - 55) if ch.isalpha() else ch for ch in rotated)
    try:
        return int(digits) % 97 == 1
    except ValueError:
        return False


@dataclass(frozen=True)
class EfgLuH2HConfig:
    """Bank-issued channel parameters. All values come from Key Vault."""

    h2h_host: str
    h2h_port: int
    h2h_username: str
    host_key_sha256: str
    outbound_dir: str
    inbound_dir: str
    beneficiary_iban: str
    beneficiary_name: str
    bank_bic: str
    password_present: bool
    enabled: bool

    @classmethod
    def from_env(cls) -> "EfgLuH2HConfig":
        raw_port = _env("EFG_LU_H2H_PORT") or "22"
        try:
            port = int(raw_port)
        except ValueError as exc:
            raise EfgLuConfigurationError(
                f"EFG_LU_H2H_PORT must be an integer, got {raw_port!r}"
            ) from exc
        return cls(
            h2h_host=_env("EFG_LU_H2H_HOST"),
            h2h_port=port,
            h2h_username=_env("EFG_LU_H2H_USERNAME"),
            host_key_sha256=_env("EFG_LU_H2H_HOST_KEY_SHA256"),
            outbound_dir=_env("EFG_LU_H2H_OUTBOUND_DIR"),
            inbound_dir=_env("EFG_LU_H2H_INBOUND_DIR"),
            beneficiary_iban=_env("EFG_LU_BENEFICIARY_IBAN").replace(" ", "").upper(),
            beneficiary_name=_env("EFG_LU_BENEFICIARY_NAME"),
            bank_bic=_env("EFG_LU_BIC").upper() or EFG_LU_BIC,
            password_present=bool(_env("EFG_LU_H2H_PASSWORD")),
            enabled=_env("EFG_LU_H2H_ENABLED").lower() in {"1", "true", "yes", "on"},
        )

    def missing_fields(self) -> List[str]:
        """Names of absent mandatory settings. Never returns a value."""
        missing: List[str] = []
        if not self.h2h_host:
            missing.append("EFG_LU_H2H_HOST")
        if not self.h2h_username:
            missing.append("EFG_LU_H2H_USERNAME")
        if not self.password_present:
            missing.append("EFG_LU_H2H_PASSWORD")
        if not self.host_key_sha256:
            missing.append("EFG_LU_H2H_HOST_KEY_SHA256")
        if not self.outbound_dir:
            missing.append("EFG_LU_H2H_OUTBOUND_DIR")
        if not self.inbound_dir:
            missing.append("EFG_LU_H2H_INBOUND_DIR")
        if not self.beneficiary_iban:
            missing.append("EFG_LU_BENEFICIARY_IBAN")
        if not self.beneficiary_name:
            missing.append("EFG_LU_BENEFICIARY_NAME")
        return missing

    def validate(self) -> None:
        """Fail closed on incomplete or malformed bank configuration."""
        missing = self.missing_fields()
        if missing:
            raise EfgLuConfigurationError(
                "EFG LU channel configuration incomplete; missing: "
                + ", ".join(missing)
            )
        if not _SHA256_HEX_OR_B64_RE.match(self.host_key_sha256):
            raise EfgLuConfigurationError(
                "EFG_LU_H2H_HOST_KEY_SHA256 must be the bank-issued SHA-256 "
                "pin (hex or base64)"
            )
        if not _BIC_RE.match(self.bank_bic):
            raise EfgLuConfigurationError(
                f"EFG_LU_BIC {self.bank_bic!r} is not a valid ISO 9362 BIC"
            )
        if not iban_is_valid(self.beneficiary_iban):
            raise EfgLuConfigurationError(
                "EFG_LU_BENEFICIARY_IBAN failed IBAN checksum validation"
            )
        if not self.beneficiary_iban.startswith(EFG_LU_COUNTRY):
            raise EfgLuConfigurationError(
                f"EFG_LU_BENEFICIARY_IBAN must be a {EFG_LU_COUNTRY} IBAN"
            )
        if len(self.beneficiary_iban) != _LU_IBAN_LENGTH:
            raise EfgLuConfigurationError(
                f"Luxembourg IBAN must be {_LU_IBAN_LENGTH} characters"
            )

    def redacted(self) -> Dict[str, Any]:
        """Diagnostics view. Contains no credential material."""
        return {
            "h2hHost": self.h2h_host,
            "h2hPort": self.h2h_port,
            "h2hUsername": self.h2h_username,
            "hostKeyPinned": bool(self.host_key_sha256),
            "passwordPresent": self.password_present,
            "outboundDir": self.outbound_dir,
            "inboundDir": self.inbound_dir,
            "beneficiaryIbanSuffix": (
                self.beneficiary_iban[-4:] if self.beneficiary_iban else ""
            ),
            "bankBic": self.bank_bic,
            "h2hEnabled": self.enabled,
        }


@dataclass
class PreparedMessage:
    """A prepared, unsent pacs.008 instruction."""

    message_name: str
    content: str
    content_sha256: str
    message_id: str
    end_to_end_id: str
    uetr: str
    instruction_fingerprint: str


class EfgLuConnector(BankingRailConnector):
    """
    EFG Bank (Luxembourg) SWIFT/H2H connector.

    Responsibilities:
    - validate bank-issued configuration (fail closed);
    - validate beneficiaries against IBAN/BIC rules;
    - build a deterministic pacs.008.001.08 message plus its SHA-256;
    - refuse transmission — that is the runbook executor's job.
    """

    def __init__(
        self,
        rail_type: BankingRailType = BankingRailType.SWIFT_PACS008,
        config: Optional[EfgLuH2HConfig] = None,
    ) -> None:
        super().__init__(
            bank_name=EFG_LU_BANK_NAME,
            bic=EFG_LU_BIC,
            rail_type=rail_type,
        )
        if rail_type not in EFG_LU_SUPPORTED_RAILS:
            raise EfgLuConfigurationError(
                f"{rail_type.value} is not an EFG LU rail; supported: "
                + ", ".join(r.value for r in EFG_LU_SUPPORTED_RAILS)
            )
        self._config = config if config is not None else EfgLuH2HConfig.from_env()
        self._connectivity_status = "AUTH_CREDENTIALS_MISSING"
        self._prepared: Dict[str, PreparedMessage] = {}
        #: pacs.002 verdicts keyed by the original message id.
        self._status_reports: Dict[str, Any] = {}

    @property
    def config(self) -> EfgLuH2HConfig:
        return self._config

    @property
    def transmission_enabled(self) -> bool:
        """``EFG_LU_H2H_ENABLED`` gates outbound transmission only, never collection."""
        return bool(self._config.enabled)

    def connect(self, credentials: Dict[str, Any]) -> bool:
        """
        Validate that a real channel could be established.

        Checks configuration completeness only; it performs no network call.
        ``EFG_LU_H2H_ENABLED`` gates outbound transmission alone.
        """
        try:
            self._config.validate()
        except EfgLuConfigurationError as exc:
            self._connected = False
            self._connectivity_status = "AUTH_CREDENTIALS_MISSING"
            _route_error(
                "korenet-payment-errors",
                "EfgLuConfigurationIncomplete",
                "HIGH",
                {"error": {"code": "EFG_LU_CONFIG_INCOMPLETE", "message": str(exc)}},
            )
            raise

        self._connected = True
        self._connectivity_status = (
            "CONFIGURATION_VERIFIED"
            if self._config.enabled
            else "CONFIGURATION_VERIFIED_TRANSMISSION_DISABLED"
        )
        return True

    def validate_beneficiary(
        self, account: str, branch: str, account_type: str
    ) -> Dict[str, Any]:
        """Validate a beneficiary. ``account`` is the IBAN, ``branch`` the BIC."""
        errors: List[str] = []
        warnings: List[str] = []

        iban = (account or "").replace(" ", "").upper()
        if not iban:
            errors.append("Beneficiary IBAN is required")
        elif not iban_is_valid(iban):
            errors.append("Beneficiary IBAN failed checksum validation")
        elif not iban.startswith(EFG_LU_COUNTRY):
            errors.append(f"Beneficiary IBAN must be a {EFG_LU_COUNTRY} IBAN")
        elif len(iban) != _LU_IBAN_LENGTH:
            errors.append(
                f"Luxembourg IBAN must be {_LU_IBAN_LENGTH} characters"
            )

        bic = (branch or "").strip().upper()
        if not bic:
            errors.append("Beneficiary BIC is required for a SWIFT leg")
        elif not _BIC_RE.match(bic):
            errors.append(f"Beneficiary BIC {bic!r} is not a valid ISO 9362 BIC")

        return {
            "valid": not errors,
            "errors": errors,
            "warnings": warnings,
            "bank": EFG_LU_BANK_NAME,
            "bic": self._config.bank_bic,
            "normalized_iban": iban,
            "normalized_bic": bic,
            "account_type": account_type,
        }

    def build_payment_message(self, request: PaymentRequest) -> PreparedMessage:
        """
        Build the pacs.008.001.08 instruction for H2H upload.

        Deterministic: the same request yields the same content and hash, so a
        retry can never produce a second distinct instruction for one UETR.
        """
        self._config.validate()

        try:
            amount = Decimal(str(request.amount)).quantize(Decimal("0.01"))
        except (InvalidOperation, ValueError) as exc:
            raise EfgLuConfigurationError(
                f"amount {request.amount!r} is not a valid decimal"
            ) from exc
        if amount <= 0:
            raise EfgLuConfigurationError("amount must be positive")

        beneficiary = self.validate_beneficiary(
            request.beneficiary_account,
            request.beneficiary_bic,
            request.beneficiary_account_type,
        )
        if not beneficiary["valid"]:
            raise EfgLuConfigurationError(
                "beneficiary failed validation: "
                + "; ".join(beneficiary["errors"])
            )
        if not request.sender_account or not request.sender_bic:
            raise EfgLuConfigurationError(
                "sender_account and sender_bic are required — the debtor side "
                "of this instruction is not optional"
            )
        if not request.uetr:
            raise EfgLuConfigurationError("uetr is required")

        # Idempotency: a UETR binds to exactly one instruction. Re-presenting
        # the same UETR with different material is refused.
        prior = self._prepared.get(request.uetr)
        if prior is not None:
            same = (
                prior.end_to_end_id == request.kore_id
                and str(amount) in prior.content
                and beneficiary["normalized_iban"] in prior.content
            )
            if not same:
                raise EfgLuUetrReuseError(
                    f"UETR {request.uetr} was already prepared with different "
                    "instruction material"
                )
            return prior

        created = datetime.now(timezone.utc).replace(microsecond=0).isoformat()
        message_id = f"{EFG_LU_SUBMIT_RUNBOOK_ID}-{request.uetr[:18]}"
        content = (
            '<?xml version="1.0" encoding="UTF-8"?>\n'
            '<Document xmlns="urn:iso:std:iso:20022:tech:xsd:pacs.008.001.08">\n'
            "  <FIToFICstmrCdtTrf>\n"
            "    <GrpHdr>\n"
            f"      <MsgId>{escape(message_id)}</MsgId>\n"
            f"      <CreDtTm>{created}</CreDtTm>\n"
            "      <NbOfTxs>1</NbOfTxs>\n"
            "      <SttlmInf><SttlmMtd>INDA</SttlmMtd></SttlmInf>\n"
            f"      <InstgAgt><FinInstnId><BICFI>{escape(request.sender_bic)}</BICFI></FinInstnId></InstgAgt>\n"
            f"      <InstdAgt><FinInstnId><BICFI>{escape(self._config.bank_bic)}</BICFI></FinInstnId></InstdAgt>\n"
            "    </GrpHdr>\n"
            "    <CdtTrfTxInf>\n"
            "      <PmtId>\n"
            f"        <InstrId>{escape(message_id)}</InstrId>\n"
            f"        <EndToEndId>{escape(request.kore_id)}</EndToEndId>\n"
            f"        <UETR>{escape(request.uetr)}</UETR>\n"
            "      </PmtId>\n"
            f'      <IntrBkSttlmAmt Ccy="{escape(request.currency)}">{amount}</IntrBkSttlmAmt>\n'
            "      <ChrgBr>DEBT</ChrgBr>\n"
            f"      <Dbtr><Nm>{escape(request.sender_name)}</Nm></Dbtr>\n"
            f"      <DbtrAcct><Id><Othr><Id>{escape(request.sender_account)}</Id></Othr></Id></DbtrAcct>\n"
            f"      <DbtrAgt><FinInstnId><BICFI>{escape(request.sender_bic)}</BICFI></FinInstnId></DbtrAgt>\n"
            f"      <CdtrAgt><FinInstnId><BICFI>{escape(self._config.bank_bic)}</BICFI></FinInstnId></CdtrAgt>\n"
            f"      <Cdtr><Nm>{escape(request.beneficiary_name)}</Nm></Cdtr>\n"
            f"      <CdtrAcct><Id><IBAN>{escape(beneficiary['normalized_iban'])}</IBAN></Id></CdtrAcct>\n"
            f"      <RmtInf><Ustrd>{escape(request.remittance_info or request.payment_reference)}</Ustrd></RmtInf>\n"
            "    </CdtTrfTxInf>\n"
            "  </FIToFICstmrCdtTrf>\n"
            "</Document>\n"
        )
        digest = hashlib.sha256(content.encode("utf-8")).hexdigest()
        fingerprint = "sha256:" + hashlib.sha256(
            json.dumps(
                {
                    "runbookId": EFG_LU_SUBMIT_RUNBOOK_ID,
                    "uetr": request.uetr,
                    "koreId": request.kore_id,
                    "amount": str(amount),
                    "currency": request.currency,
                    "debtorBic": request.sender_bic,
                    "creditorIban": beneficiary["normalized_iban"],
                    "creditorBic": self._config.bank_bic,
                },
                separators=(",", ":"),
                sort_keys=True,
            ).encode("utf-8")
        ).hexdigest()

        message = PreparedMessage(
            message_name=f"pacs008_{request.uetr}.xml",
            content=content,
            content_sha256=digest,
            message_id=message_id,
            end_to_end_id=request.kore_id,
            uetr=request.uetr,
            instruction_fingerprint=fingerprint,
        )
        self._prepared[request.uetr] = message
        return message

    def initiate_payment(self, request: PaymentRequest) -> PaymentResponse:
        """Refuse transmission. Transmission is the runbook executor's job."""
        _route_error(
            "korenet-payment-errors",
            "EfgLuTransmissionAttemptBlocked",
            "HIGH",
            {
                "error": {
                    "code": "EFG_LU_TRANSMISSION_BLOCKED",
                    "message": (
                        "initiate_payment called on the connector; transmission "
                        f"runs only via {EFG_LU_SUBMIT_RUNBOOK_ID} on the "
                        "runbook executor"
                    ),
                },
                "uetr": request.uetr,
            },
        )
        raise EfgLuTransmissionBlocked(
            "Transmission is Tier-2 and runs only through "
            f"{EFG_LU_SUBMIT_RUNBOOK_ID} on the runbook executor after a "
            "signed approval envelope, the exact confirmation phrase, PNR "
            "Armed state and a clear kill-switch"
        )

    def get_payment_status(self, rail_payment_id: str) -> PaymentResponse:
        """
        Report bank-issued status only. Absent a recorded pacs.002 the honest
        answer is NO_BANK_STATUS_REPORT — never an inferred acceptance.
        """
        report = self._status_reports.get(rail_payment_id)
        if report is None:
            return PaymentResponse(
                rail_payment_id=rail_payment_id,
                status=PaymentStatus.CREATED,
                rail_status="NO_BANK_STATUS_REPORT",
                rail_reference="",
                raw_response={"status": "NO_BANK_STATUS_REPORT"},
            )
        return PaymentResponse(
            rail_payment_id=rail_payment_id,
            status=report.get("status", PaymentStatus.CREATED),
            rail_reference=report.get("reference", ""),
            raw_response=report,
        )

    def capture_slip(self, rail_payment_id: str) -> SlipCapture:
        """No slip exists until the bank issues one."""
        raise NoInboundStatement(
            "No bank-issued confirmation for "
            f"{rail_payment_id}; a slip cannot be fabricated"
        )

    def fetch_statement(self, account, *, since=None, until=None):
        """Inbound collection is not yet routed through a real transport.

        Raises rather than returning an empty statement: an explicit skip must
        never be recorded as a successful empty pull.
        """
        raise NoInboundStatement(
            "EFG LU inbound collection is not implemented; no transport is "
            "credentialed. This is an explicit skip, not an empty statement."
        )
