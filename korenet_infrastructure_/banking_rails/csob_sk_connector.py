"""
KoreNet ČSOB Slovakia Connector — MultiCash host-to-host (SFTP file exchange).

Counterparty:
- Bank: Československá obchodná banka, a.s. (ČSOB SK)
- BIC:  CEKOSKBX
- Country: SK, base currency EUR
- Channel: ČSOB MultiCash — payment order files uploaded to the bank outbound
  directory, statements (camt.053/MT940) and status reports (pain.002) collected
  from the inbound directory.

This connector PREPARES and VALIDATES files. It never transmits.

Transmission is a Tier-2 state change and runs exclusively through the runbook
executor (``RB-CSOB-SK-MULTICASH-SUBMIT-001``) after a signed approval envelope,
the exact confirmation phrase, PNR Armed state and kill-switch checks. The
actual SFTP leg is performed by ``KoreSshDelivery.Module`` with a pinned
bank-issued host key. Calling :meth:`initiate_payment` here fails closed.

Every bank-issued value (host, port, username, key, host-key fingerprint,
directories, originator IBAN) is sourced from Key Vault via the environment.
Nothing is defaulted, guessed or fabricated — absence fails closed.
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
from decimal import ROUND_HALF_UP, Decimal, InvalidOperation
from enum import Enum
from typing import Any, Dict, List, Optional, Tuple, Union
from urllib.parse import urlparse
from xml.sax.saxutils import escape

from .base import (
    BankingRailConnector,
    BankingRailType,
    PaymentRequest,
    PaymentResponse,
    PaymentStatus,
    SlipCapture,
    StatementRetrievalUnavailableError,
)

logger = logging.getLogger("KoreNet.BankingRails.CsobSk")

CSOB_SK_BIC = "CEKOSKBX"
CSOB_SK_BANK_NAME = "Československá obchodná banka, a.s."
CSOB_SK_COUNTRY = "SK"
CSOB_SK_CURRENCY = "EUR"

#: Rails ČSOB MultiCash accepts for a Slovak EUR account.
CSOB_SK_SUPPORTED_RAILS = (
    BankingRailType.SEPA_SCT,
    BankingRailType.SEPA_INST,
    BankingRailType.TARGET2,
)

#: Runbook that owns the only permitted transmission path.
CSOB_SK_SUBMIT_RUNBOOK_ID = "RB-CSOB-SK-MULTICASH-SUBMIT-001"


class CsobSkChannel(Enum):
    """MultiCash delivery channels. Three distinct protocols, not variants."""

    #: SSH File Transfer Protocol. Pinned SSH host key.
    MULTICASH_SFTP = "MULTICASH_SFTP"
    #: FTP with mandatory explicit TLS (AUTH TLS). Pinned server certificate.
    MULTICASH_FTPS = "MULTICASH_FTPS"
    #: EBICS — XML over HTTPS with bank-issued subscriber keys. Not file transfer.
    MULTICASH_EBICS = "MULTICASH_EBICS"


_IBAN_RE = re.compile(r"^[A-Z]{2}[0-9]{2}[A-Z0-9]{11,30}$")
_SK_IBAN_LENGTH = 24
_SHA256_B64_RE = re.compile(r"^(SHA256:)?[A-Za-z0-9+/]{43}=?$")
_SHA256_HEX_OR_B64_RE = re.compile(r"^(SHA256:)?([A-Fa-f0-9]{64}|[A-Za-z0-9+/]{43}=?)$")


class CsobSkConfigurationError(RuntimeError):
    """Bank-issued MultiCash configuration is absent or incomplete."""


class CsobSkTransmissionBlocked(PermissionError):
    """Transmission was attempted outside the governed runbook path."""


class CsobSkUetrReuseError(RuntimeError):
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
        "source": "banking-rails-csob-sk",
        "severity": severity,
        "correlationId": correlation_id,
        "causationId": correlation_id,
        "timestamp": timestamp,
        "timestampUtc": timestamp,
        "bic": CSOB_SK_BIC,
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


def _split_sftp_target(value: str) -> Tuple[str, Optional[int], str]:
    """Split a bare hostname or an ``sftp://[user@]host[:port]`` URI."""
    raw = (value or "").strip()
    if "://" not in raw:
        return raw, None, ""
    parsed = urlparse(raw)
    if parsed.scheme.lower() not in {"sftp", "ssh"}:
        raise CsobSkConfigurationError(
            f"CSOB_SK_SFTP_HOST scheme {parsed.scheme!r} is not an SFTP target"
        )
    return (parsed.hostname or ""), parsed.port, (parsed.username or "")


def _validate_originator(iban: str, name: str) -> None:
    """Shared originator checks for every channel."""
    if not iban_is_valid(iban):
        raise CsobSkConfigurationError(
            "CSOB_SK_ORIGINATOR_IBAN failed IBAN checksum validation"
        )
    if not iban.startswith(CSOB_SK_COUNTRY):
        raise CsobSkConfigurationError(
            f"CSOB_SK_ORIGINATOR_IBAN must be a {CSOB_SK_COUNTRY} IBAN"
        )
    if len(iban) != _SK_IBAN_LENGTH:
        raise CsobSkConfigurationError(
            f"Slovak IBAN must be {_SK_IBAN_LENGTH} characters"
        )
    if not name:
        raise CsobSkConfigurationError("CSOB_SK_ORIGINATOR_NAME is required")


@dataclass(frozen=True)
class CsobSkH2HConfig:
    """Bank-issued MultiCash SFTP parameters. All values come from Key Vault."""

    sftp_host: str
    sftp_port: int
    sftp_username: str
    host_key_sha256: str
    outbound_dir: str
    inbound_dir: str
    ack_dir: str
    originator_iban: str
    originator_name: str
    private_key_present: bool
    enabled: bool
    password_present: bool = False

    channel = CsobSkChannel.MULTICASH_SFTP

    @classmethod
    def from_env(cls) -> "CsobSkH2HConfig":
        # The host may be stored as a bare hostname or as a full
        # sftp://[user@]host[:port] URI; the URI's parts win where present.
        host, uri_port, uri_user = _split_sftp_target(_env("CSOB_SK_SFTP_HOST"))
        raw_port = _env("CSOB_SK_SFTP_PORT") or (str(uri_port) if uri_port else "22")
        try:
            port = int(raw_port)
        except ValueError as exc:
            raise CsobSkConfigurationError(
                f"CSOB_SK_SFTP_PORT must be an integer, got {raw_port!r}"
            ) from exc
        inbound = _env("CSOB_SK_SFTP_INBOUND_DIR")
        return cls(
            sftp_host=host,
            sftp_port=port,
            sftp_username=_env("CSOB_SK_SFTP_USERNAME") or uri_user,
            host_key_sha256=_env("CSOB_SK_SFTP_HOST_KEY_SHA256"),
            outbound_dir=_env("CSOB_SK_SFTP_OUTBOUND_DIR"),
            inbound_dir=inbound,
            ack_dir=_env("CSOB_SK_SFTP_ACK_DIR") or inbound,
            originator_iban=_env("CSOB_SK_ORIGINATOR_IBAN").replace(" ", "").upper(),
            originator_name=_env("CSOB_SK_ORIGINATOR_NAME"),
            private_key_present=bool(_env("CSOB_SK_SFTP_PRIVATE_KEY")),
            password_present=bool(_env("CSOB_SK_SFTP_PASSWORD")),
            enabled=_env("CSOB_SK_H2H_ENABLED").lower() in {"1", "true", "yes", "on"},
        )

    def missing_fields(self) -> List[str]:
        """Names of absent mandatory settings. Never returns a value."""
        missing: List[str] = []
        if not self.sftp_host:
            missing.append("CSOB_SK_SFTP_HOST")
        if not self.sftp_username:
            missing.append("CSOB_SK_SFTP_USERNAME")
        # Either credential satisfies the server; it advertises which it accepts.
        if not (self.private_key_present or self.password_present):
            missing.append("CSOB_SK_SFTP_PRIVATE_KEY|CSOB_SK_SFTP_PASSWORD")
        if not self.host_key_sha256:
            missing.append("CSOB_SK_SFTP_HOST_KEY_SHA256")
        if not self.outbound_dir:
            missing.append("CSOB_SK_SFTP_OUTBOUND_DIR")
        if not self.inbound_dir:
            missing.append("CSOB_SK_SFTP_INBOUND_DIR")
        if not self.originator_iban:
            missing.append("CSOB_SK_ORIGINATOR_IBAN")
        if not self.originator_name:
            missing.append("CSOB_SK_ORIGINATOR_NAME")
        return missing

    def validate(self) -> None:
        """Fail closed on incomplete or malformed bank configuration."""
        missing = self.missing_fields()
        if missing:
            raise CsobSkConfigurationError(
                "CSOB SK MultiCash SFTP configuration incomplete; missing: "
                + ", ".join(missing)
            )
        if not _SHA256_B64_RE.match(self.host_key_sha256):
            raise CsobSkConfigurationError(
                "CSOB_SK_SFTP_HOST_KEY_SHA256 must be the bank-issued base64 "
                "SHA-256 host-key fingerprint (optionally 'SHA256:' prefixed)"
            )
        _validate_originator(self.originator_iban, self.originator_name)

    def redacted(self) -> Dict[str, Any]:
        """Diagnostics view. Contains no credential material."""
        return {
            "channel": self.channel.value,
            "sftpHost": self.sftp_host,
            "sftpPort": self.sftp_port,
            "sftpUsername": self.sftp_username,
            "hostKeyPinned": bool(self.host_key_sha256),
            "privateKeyPresent": self.private_key_present,
            "passwordPresent": self.password_present,
            "outboundDir": self.outbound_dir,
            "inboundDir": self.inbound_dir,
            "ackDir": self.ack_dir,
            "originatorIbanSuffix": (
                self.originator_iban[-4:] if self.originator_iban else ""
            ),
            "h2hEnabled": self.enabled,
        }


@dataclass(frozen=True)
class CsobSkFtpsConfig:
    """
    MultiCash over FTP with mandatory explicit TLS (AUTH TLS).

    Implicit FTPS and plaintext FTP are both refused: a payment file must never
    traverse an unencrypted control or data channel. The server certificate is
    pinned because FTPS gives no host-key equivalent.
    """

    host: str
    port: int
    username: str
    password_present: bool
    tls_mode: str
    cert_sha256: str
    outbound_dir: str
    inbound_dir: str
    ack_dir: str
    originator_iban: str
    originator_name: str
    enabled: bool

    channel = CsobSkChannel.MULTICASH_FTPS

    @classmethod
    def from_env(cls) -> "CsobSkFtpsConfig":
        raw_port = _env("CSOB_SK_FTPS_PORT") or "21"
        try:
            port = int(raw_port)
        except ValueError as exc:
            raise CsobSkConfigurationError(
                f"CSOB_SK_FTPS_PORT must be an integer, got {raw_port!r}"
            ) from exc
        inbound = _env("CSOB_SK_FTPS_INBOUND_DIR")
        return cls(
            host=_env("CSOB_SK_FTPS_HOST"),
            port=port,
            username=_env("CSOB_SK_FTPS_USERNAME"),
            password_present=bool(_env("CSOB_SK_FTPS_PASSWORD")),
            tls_mode=(_env("CSOB_SK_FTPS_TLS_MODE") or "explicit").lower(),
            cert_sha256=_env("CSOB_SK_FTPS_CERT_SHA256"),
            outbound_dir=_env("CSOB_SK_FTPS_OUTBOUND_DIR"),
            inbound_dir=inbound,
            ack_dir=_env("CSOB_SK_FTPS_ACK_DIR") or inbound,
            originator_iban=_env("CSOB_SK_ORIGINATOR_IBAN").replace(" ", "").upper(),
            originator_name=_env("CSOB_SK_ORIGINATOR_NAME"),
            enabled=_env("CSOB_SK_FTPS_ENABLED").lower() in {"1", "true", "yes", "on"},
        )

    def missing_fields(self) -> List[str]:
        missing: List[str] = []
        if not self.host:
            missing.append("CSOB_SK_FTPS_HOST")
        if not self.username:
            missing.append("CSOB_SK_FTPS_USERNAME")
        if not self.password_present:
            missing.append("CSOB_SK_FTPS_PASSWORD")
        if not self.cert_sha256:
            missing.append("CSOB_SK_FTPS_CERT_SHA256")
        if not self.outbound_dir:
            missing.append("CSOB_SK_FTPS_OUTBOUND_DIR")
        if not self.inbound_dir:
            missing.append("CSOB_SK_FTPS_INBOUND_DIR")
        if not self.originator_iban:
            missing.append("CSOB_SK_ORIGINATOR_IBAN")
        if not self.originator_name:
            missing.append("CSOB_SK_ORIGINATOR_NAME")
        return missing

    def validate(self) -> None:
        missing = self.missing_fields()
        if missing:
            raise CsobSkConfigurationError(
                "CSOB SK MultiCash FTPS configuration incomplete; missing: "
                + ", ".join(missing)
            )
        if self.tls_mode != "explicit":
            raise CsobSkConfigurationError(
                f"CSOB_SK_FTPS_TLS_MODE must be 'explicit' (AUTH TLS); got "
                f"{self.tls_mode!r}. Plaintext and implicit FTPS are refused."
            )
        if not _SHA256_HEX_OR_B64_RE.match(self.cert_sha256.replace(":", "")):
            raise CsobSkConfigurationError(
                "CSOB_SK_FTPS_CERT_SHA256 must be the server certificate SHA-256 "
                "fingerprint (hex or base64)"
            )
        _validate_originator(self.originator_iban, self.originator_name)

    def redacted(self) -> Dict[str, Any]:
        return {
            "channel": self.channel.value,
            "host": self.host,
            "port": self.port,
            "username": self.username,
            "tlsMode": self.tls_mode,
            "certPinned": bool(self.cert_sha256),
            "passwordPresent": self.password_present,
            "outboundDir": self.outbound_dir,
            "inboundDir": self.inbound_dir,
            "ackDir": self.ack_dir,
            "originatorIbanSuffix": (
                self.originator_iban[-4:] if self.originator_iban else ""
            ),
            "ftpsEnabled": self.enabled,
        }


@dataclass(frozen=True)
class CsobSkEbicsConfig:
    """
    MultiCash over EBICS — XML over HTTPS, not file transfer.

    Identity is the HostID/PartnerID/UserID triple. Security rests on three
    subscriber RSA key pairs (A006 signature, X002 authentication, E002
    encryption) held in a keystore, plus the bank's own public keys retrieved by
    HPB and verified against a hash confirmed out of band. Without that hash the
    bank keys are unauthenticated, so the channel stays closed.
    """

    url: str
    host_id: str
    partner_id: str
    user_id: str
    ebics_version: str
    keystore_present: bool
    keystore_passphrase_present: bool
    bank_key_hash: str
    upload_order_type: str
    download_order_type: str
    originator_iban: str
    originator_name: str
    enabled: bool

    channel = CsobSkChannel.MULTICASH_EBICS

    @classmethod
    def from_env(cls) -> "CsobSkEbicsConfig":
        version = (_env("CSOB_SK_EBICS_VERSION") or "H005").upper()
        # H005 is EBICS 3.0 (BTU/BTD); H004 is EBICS 2.5 (FUL/FDL).
        default_up, default_down = (
            ("BTU", "BTD") if version == "H005" else ("FUL", "FDL")
        )
        return cls(
            url=_env("CSOB_SK_EBICS_URL"),
            host_id=_env("CSOB_SK_EBICS_HOST_ID"),
            partner_id=_env("CSOB_SK_EBICS_PARTNER_ID"),
            user_id=_env("CSOB_SK_EBICS_USER_ID"),
            ebics_version=version,
            keystore_present=bool(_env("CSOB_SK_EBICS_KEYSTORE_P12")),
            keystore_passphrase_present=bool(_env("CSOB_SK_EBICS_KEYSTORE_PASSWORD")),
            bank_key_hash=_env("CSOB_SK_EBICS_BANK_KEY_HASH"),
            upload_order_type=_env("CSOB_SK_EBICS_UPLOAD_ORDER_TYPE") or default_up,
            download_order_type=_env("CSOB_SK_EBICS_DOWNLOAD_ORDER_TYPE")
            or default_down,
            originator_iban=_env("CSOB_SK_ORIGINATOR_IBAN").replace(" ", "").upper(),
            originator_name=_env("CSOB_SK_ORIGINATOR_NAME"),
            enabled=_env("CSOB_SK_EBICS_ENABLED").lower() in {"1", "true", "yes", "on"},
        )

    def missing_fields(self) -> List[str]:
        missing: List[str] = []
        if not self.url:
            missing.append("CSOB_SK_EBICS_URL")
        if not self.host_id:
            missing.append("CSOB_SK_EBICS_HOST_ID")
        if not self.partner_id:
            missing.append("CSOB_SK_EBICS_PARTNER_ID")
        if not self.user_id:
            missing.append("CSOB_SK_EBICS_USER_ID")
        if not self.keystore_present:
            missing.append("CSOB_SK_EBICS_KEYSTORE_P12")
        if not self.keystore_passphrase_present:
            missing.append("CSOB_SK_EBICS_KEYSTORE_PASSWORD")
        if not self.bank_key_hash:
            missing.append("CSOB_SK_EBICS_BANK_KEY_HASH")
        if not self.originator_iban:
            missing.append("CSOB_SK_ORIGINATOR_IBAN")
        if not self.originator_name:
            missing.append("CSOB_SK_ORIGINATOR_NAME")
        return missing

    def validate(self) -> None:
        missing = self.missing_fields()
        if missing:
            raise CsobSkConfigurationError(
                "CSOB SK MultiCash EBICS configuration incomplete; missing: "
                + ", ".join(missing)
            )
        if not self.url.lower().startswith("https://"):
            raise CsobSkConfigurationError(
                f"CSOB_SK_EBICS_URL must be HTTPS; got {self.url!r}"
            )
        if self.ebics_version not in {"H004", "H005"}:
            raise CsobSkConfigurationError(
                f"CSOB_SK_EBICS_VERSION must be H004 (2.5) or H005 (3.0); "
                f"got {self.ebics_version!r}"
            )
        if not _SHA256_HEX_OR_B64_RE.match(self.bank_key_hash.replace(":", "")):
            raise CsobSkConfigurationError(
                "CSOB_SK_EBICS_BANK_KEY_HASH must be the SHA-256 hash of the bank "
                "public keys as printed on the ČSOB HPB letter"
            )
        _validate_originator(self.originator_iban, self.originator_name)

    def redacted(self) -> Dict[str, Any]:
        return {
            "channel": self.channel.value,
            "url": self.url,
            "hostId": self.host_id,
            "partnerId": self.partner_id,
            "userId": self.user_id,
            "ebicsVersion": self.ebics_version,
            "keystorePresent": self.keystore_present,
            "keystorePassphrasePresent": self.keystore_passphrase_present,
            "bankKeyHashPinned": bool(self.bank_key_hash),
            "uploadOrderType": self.upload_order_type,
            "downloadOrderType": self.download_order_type,
            "originatorIbanSuffix": (
                self.originator_iban[-4:] if self.originator_iban else ""
            ),
            "ebicsEnabled": self.enabled,
        }


CsobSkTransportConfig = Union[CsobSkH2HConfig, CsobSkFtpsConfig, CsobSkEbicsConfig]


def _config_for(channel: CsobSkChannel) -> CsobSkTransportConfig:
    if channel is CsobSkChannel.MULTICASH_SFTP:
        return CsobSkH2HConfig.from_env()
    if channel is CsobSkChannel.MULTICASH_FTPS:
        return CsobSkFtpsConfig.from_env()
    return CsobSkEbicsConfig.from_env()


@dataclass
class MultiCashPaymentFile:
    """A prepared, unsent MultiCash payment order file."""

    file_name: str
    content: str
    content_sha256: str
    message_id: str
    payment_information_id: str
    end_to_end_id: str
    uetr: str
    kore_id: str
    currency: str
    amount: str
    remote_path: str
    instruction_fingerprint: str
    created_at: str = field(
        default_factory=lambda: datetime.now(timezone.utc).isoformat()
    )
    channel: str = CsobSkChannel.MULTICASH_SFTP.value

    def to_dict(self) -> Dict[str, Any]:
        return {
            "fileName": self.file_name,
            "contentSha256": self.content_sha256,
            "messageId": self.message_id,
            "paymentInformationId": self.payment_information_id,
            "endToEndId": self.end_to_end_id,
            "uetr": self.uetr,
            "koreId": self.kore_id,
            "currency": self.currency,
            "amount": self.amount,
            "remotePath": self.remote_path,
            "instructionFingerprint": self.instruction_fingerprint,
            "createdAt": self.created_at,
            "bic": CSOB_SK_BIC,
            "channel": self.channel,
        }


class CsobSkConnector(BankingRailConnector):
    """
    ČSOB Slovakia MultiCash host-to-host connector.

    Responsibilities:
    - validate bank-issued configuration (fail closed);
    - validate beneficiaries against IBAN/BIC rules;
    - build a deterministic pain.001 payment order file plus its SHA-256;
    - refuse transmission — that is the runbook executor's job.
    """

    def __init__(
        self,
        rail_type: BankingRailType = BankingRailType.SEPA_SCT,
        config: Optional[CsobSkTransportConfig] = None,
        channel: CsobSkChannel = CsobSkChannel.MULTICASH_SFTP,
    ) -> None:
        super().__init__(
            bank_name=CSOB_SK_BANK_NAME,
            bic=CSOB_SK_BIC,
            rail_type=rail_type,
        )
        if rail_type not in CSOB_SK_SUPPORTED_RAILS:
            raise CsobSkConfigurationError(
                f"{rail_type.value} is not a CSOB SK MultiCash rail; supported: "
                + ", ".join(r.value for r in CSOB_SK_SUPPORTED_RAILS)
            )
        self._config = config if config is not None else _config_for(channel)
        self._channel: CsobSkChannel = self._config.channel
        self._connectivity_status = "AUTH_CREDENTIALS_MISSING"
        self._prepared: Dict[str, MultiCashPaymentFile] = {}
        #: pain.002 verdicts keyed by the original message id.
        self._status_reports: Dict[str, Any] = {}

    @property
    def config(self) -> CsobSkTransportConfig:
        return self._config

    @property
    def channel(self) -> CsobSkChannel:
        return self._channel

    def _destination(self, file_name: str) -> str:
        """Where the prepared file goes: a remote path, or an EBICS order type."""
        if self._channel is CsobSkChannel.MULTICASH_EBICS:
            return f"ebics:{self._config.upload_order_type}"
        directory = getattr(self._config, "outbound_dir", "")
        return f"{directory.rstrip('/')}/{file_name}"

    @property
    def transmission_enabled(self) -> bool:
        """``CSOB_SK_H2H_ENABLED`` gates outbound transmission only, never collection."""
        return bool(self._config.enabled)

    def connect(self, credentials: Dict[str, Any]) -> bool:
        """
        Validate that a real MultiCash channel could be established.

        Checks configuration completeness only; it performs no network call.
        Returns True once the configuration is usable, because inbound collection
        is read-only and always permitted. ``CSOB_SK_H2H_ENABLED`` gates outbound
        transmission alone — see :attr:`transmission_enabled`.
        """
        try:
            self._config.validate()
        except CsobSkConfigurationError as exc:
            self._connected = False
            self._connectivity_status = "AUTH_CREDENTIALS_MISSING"
            _route_error(
                "korenet-payment-errors",
                "CsobSkConfigurationIncomplete",
                "HIGH",
                {"error": {"code": "CSOB_SK_CONFIG_INCOMPLETE", "message": str(exc)}},
            )
            raise

        self._connected = True
        self._connectivity_status = (
            "CONFIGURATION_VERIFIED"
            if self._config.enabled
            else "CONFIGURATION_VERIFIED_TRANSMISSION_DISABLED"
        )
        if not self._config.enabled:
            logger.info(
                json.dumps(
                    {
                        "eventType": "CsobSkTransmissionDisabled",
                        "source": "banking-rails-csob-sk",
                        "severity": "LOW",
                        "correlationId": _correlation_id(),
                        "timestampUtc": datetime.now(timezone.utc).isoformat(),
                        "detail": (
                            "CSOB_SK_H2H_ENABLED is not set; inbound collection "
                            "remains available, outbound transmission does not."
                        ),
                    }
                )
            )
        return True

    def validate_beneficiary(
        self, account: str, branch: str, account_type: str
    ) -> Dict[str, Any]:
        """Validate a SEPA beneficiary. ``account`` is the IBAN, ``branch`` the BIC."""
        errors: List[str] = []
        warnings: List[str] = []

        iban = (account or "").replace(" ", "").upper()
        if not iban:
            errors.append("Beneficiary IBAN is required")
        elif not iban_is_valid(iban):
            errors.append("Beneficiary IBAN failed checksum validation")

        bic = (branch or "").strip().upper()
        if bic and not re.match(r"^[A-Z]{6}[A-Z0-9]{2}([A-Z0-9]{3})?$", bic):
            errors.append(f"Beneficiary BIC {bic!r} is not a valid ISO 9362 BIC")
        elif not bic:
            warnings.append(
                "Beneficiary BIC omitted; permitted for SEPA IBAN-only routing"
            )

        return {
            "valid": not errors,
            "errors": errors,
            "warnings": warnings,
            "bank": CSOB_SK_BANK_NAME,
            "bic": CSOB_SK_BIC,
            "normalized_iban": iban,
            "normalized_bic": bic,
            "account_type": account_type,
        }

    def build_payment_file(self, request: PaymentRequest) -> MultiCashPaymentFile:
        """
        Build the pain.001 payment order for MultiCash upload.

        Deterministic: the same request yields the same content and hash, so a
        retry can never produce a second distinct instruction for one UETR.
        """
        self._config.validate()

        if request.rail_type not in CSOB_SK_SUPPORTED_RAILS:
            raise CsobSkConfigurationError(
                f"{request.rail_type.value} cannot be sent over ČSOB SK MultiCash"
            )
        if (request.currency or "").upper() != CSOB_SK_CURRENCY:
            raise CsobSkConfigurationError(
                f"ČSOB SK MultiCash SEPA orders must be {CSOB_SK_CURRENCY}, "
                f"got {request.currency!r}"
            )

        beneficiary = self.validate_beneficiary(
            request.beneficiary_account,
            request.beneficiary_bic,
            request.beneficiary_account_type,
        )
        if not beneficiary["valid"]:
            raise CsobSkConfigurationError(
                "Beneficiary validation failed: " + "; ".join(beneficiary["errors"])
            )

        amount = self._normalise_amount(request.amount)
        if not request.uetr:
            raise CsobSkConfigurationError(
                "PaymentRequest.uetr is required for idempotency"
            )

        fingerprint = self._instruction_fingerprint(
            request,
            amount,
            beneficiary["normalized_iban"],
            beneficiary["normalized_bic"],
        )
        cached = self._prepared.get(request.uetr)
        if cached is not None:
            if cached.instruction_fingerprint != fingerprint:
                raise CsobSkUetrReuseError(
                    f"UETR {request.uetr} was already prepared with different payment "
                    "instructions. Mint a new UETR rather than mutating an existing one."
                )
            return cached

        message_id = f"CSOB{request.uetr.replace('-', '')[:30]}".upper()
        payment_information_id = f"PMT{message_id[4:24]}"
        end_to_end_id = (request.payment_reference or request.kore_id or request.uetr)[
            :35
        ]

        content = self._render_pain001(
            message_id=message_id,
            payment_information_id=payment_information_id,
            end_to_end_id=end_to_end_id,
            amount=amount,
            beneficiary_iban=beneficiary["normalized_iban"],
            beneficiary_bic=beneficiary["normalized_bic"],
            beneficiary_name=request.beneficiary_name,
            remittance_info=request.remittance_info,
            rail_type=request.rail_type,
            created_at=request.created_at,
        )
        digest = hashlib.sha256(content.encode("utf-8")).hexdigest()
        file_name = f"KORE_CSOBSK_{message_id}.xml"
        prepared = MultiCashPaymentFile(
            file_name=file_name,
            content=content,
            content_sha256=digest,
            message_id=message_id,
            payment_information_id=payment_information_id,
            end_to_end_id=end_to_end_id,
            uetr=request.uetr,
            kore_id=request.kore_id,
            currency=CSOB_SK_CURRENCY,
            amount=amount,
            remote_path=self._destination(file_name),
            instruction_fingerprint=fingerprint,
            channel=self._channel.value,
        )
        self._prepared[request.uetr] = prepared
        return prepared

    def _instruction_fingerprint(
        self,
        request: PaymentRequest,
        amount: str,
        beneficiary_iban: str,
        beneficiary_bic: str,
    ) -> str:
        """Hash of the economically meaningful fields, excluding wall-clock time."""
        material = json.dumps(
            {
                "uetr": request.uetr,
                "koreId": request.kore_id,
                "amount": amount,
                "currency": CSOB_SK_CURRENCY,
                "rail": request.rail_type.value,
                "debtorIban": self._config.originator_iban,
                "creditorIban": beneficiary_iban,
                "creditorBic": beneficiary_bic,
                "creditorName": request.beneficiary_name,
                "reference": request.payment_reference,
                "remittance": request.remittance_info,
            },
            sort_keys=True,
            ensure_ascii=False,
        )
        return hashlib.sha256(material.encode("utf-8")).hexdigest()

    def initiate_payment(self, request: PaymentRequest) -> PaymentResponse:
        """
        Refuses. Preparing a file is permitted here; sending it is not.

        Use :meth:`build_payment_file` then execute
        ``RB-CSOB-SK-MULTICASH-SUBMIT-001`` through the runbook executor.
        """
        message = (
            "ČSOB SK MultiCash transmission is not available from the connector. "
            f"Prepare the file, then execute {CSOB_SK_SUBMIT_RUNBOOK_ID} via the "
            "runbook executor with a signed approval envelope and the exact "
            "confirmation phrase."
        )
        _route_error(
            "korenet-payment-errors",
            "CsobSkDirectTransmissionRefused",
            "HIGH",
            {
                "error": {"code": "CSOB_SK_TRANSMISSION_UNGATED", "message": message},
                "context": {"uetr": request.uetr, "koreId": request.kore_id},
            },
        )
        raise CsobSkTransmissionBlocked(message)

    def ingest_status_report(self, payload: bytes | str) -> "Any":
        """
        Record a ČSOB pain.002 verdict so :meth:`get_payment_status` can report it.

        Reports are keyed by the original message id, which is the same value
        used as ``MsgId`` when the payment file was built.
        """
        from .csob_sk_pain002 import parse_pain002

        report = parse_pain002(payload)
        self._status_reports[report.original_message_id] = report
        logger.info(
            json.dumps(
                {
                    "eventType": "CsobSkStatusReportIngested",
                    "source": "banking-rails-csob-sk",
                    "severity": "HIGH" if report.rejected else "LOW",
                    "correlationId": _correlation_id(),
                    "timestampUtc": datetime.now(timezone.utc).isoformat(),
                    "context": report.to_dict(),
                }
            )
        )
        return report

    def get_payment_status(self, rail_payment_id: str) -> PaymentResponse:
        """
        Status comes only from a parsed ČSOB pain.002 status report.

        Until one has been ingested the status is UNKNOWN. It is never inferred
        from the fact that a file was uploaded.
        """
        prepared = next(
            (p for p in self._prepared.values() if p.message_id == rail_payment_id),
            None,
        )
        report = self._status_reports.get(rail_payment_id)
        if report is None:
            return PaymentResponse(
                kore_id=prepared.kore_id if prepared else "",
                uetr=prepared.uetr if prepared else "",
                rail_payment_id=rail_payment_id,
                status=PaymentStatus.CREATED,
                rail_status="NO_BANK_STATUS_REPORT",
                status_message=(
                    "No ČSOB pain.002 status report ingested for this message. "
                    "Upload evidence alone is not bank acceptance."
                ),
                rail_type=self._rail_type,
            )

        # A rejected instruction governs the outcome even when the group was
        # accepted, so a partial acceptance is never reported as success.
        transaction = (
            report.for_end_to_end_id(prepared.end_to_end_id) if prepared else None
        )
        failed = next((t for t in report.transactions if not t.accepted), None)
        governing = failed or transaction

        return PaymentResponse(
            kore_id=prepared.kore_id if prepared else "",
            uetr=prepared.uetr if prepared else "",
            rail_payment_id=rail_payment_id,
            status=governing.status if governing else report.group_status,
            rail_status=governing.raw_status if governing else report.raw_group_status,
            status_message=(
                (governing.reason_info if governing else report.reason_info)
                or "ČSOB pain.002 status report ingested."
            ),
            rail_type=self._rail_type,
            error_code=(governing.reason_code if governing else report.reason_code),
            raw_response=report.to_dict(),
        )

    def capture_slip(self, rail_payment_id: str) -> SlipCapture:
        """Build a slip from prepared-file evidence. Not a bank confirmation."""
        prepared = next(
            (p for p in self._prepared.values() if p.message_id == rail_payment_id),
            None,
        )
        slip = SlipCapture(
            kore_id=prepared.kore_id if prepared else "",
            uetr=prepared.uetr if prepared else "",
            slip_type="MULTICASH_FILE_PREPARED",
            bank_name=CSOB_SK_BANK_NAME,
            reference_number=rail_payment_id,
            capture_method="API",
            raw_data=prepared.to_dict() if prepared else {"messageId": rail_payment_id},
        )
        slip.compute_hash()
        return slip

    def fetch_statement(self, account, *, since=None, until=None):
        """
        Collect and parse the latest inbound camt.053 statement.

        SFTP collects over a host-key-pinned session. FTPS and EBICS are not
        implemented and say so rather than returning nothing.

        An empty inbound directory raises :class:`NoInboundStatement`, a
        ``NotImplementedError``, so the ledger puller records an explicit skip.
        "No statement was published" must never be reported as "a statement with
        no transactions".
        """
        self._config.validate()

        if self._channel is not CsobSkChannel.MULTICASH_SFTP:
            source = (
                f"EBICS order type {self._config.download_order_type}"
                if self._channel is CsobSkChannel.MULTICASH_EBICS
                else repr(getattr(self._config, "inbound_dir", ""))
            )
            raise StatementRetrievalUnavailableError(
                f"CSOB SK statement collection for {self._channel.value} is not "
                f"implemented; configured source is {source}"
            )

        from .csob_sk_camt053 import parse_camt053
        from .csob_sk_collector import CsobSkSftpCollector, open_pinned_sftp

        sftp, transport = open_pinned_sftp(self._config)
        try:
            collected = CsobSkSftpCollector(self._config, sftp).collect_statements()
        finally:
            try:
                sftp.close()
            finally:
                transport.close()

        if not collected:
            raise NoInboundStatement(
                f"no camt.053 statement present in {self._config.inbound_dir!r}"
            )

        newest = collected[-1]
        statement = parse_camt053(newest.content, expected_currency=CSOB_SK_CURRENCY)
        # Provenance for the statement-store bridge (G-P0-007).
        import dataclasses

        statement = dataclasses.replace(
            statement,
            source_channel="csob-sk-multicash-sftp",
            source_format="camt053",
            source_file_name=newest.name,
            source_sha256=newest.sha256,
        )
        logger.info(
            json.dumps(
                {
                    "eventType": "CsobSkStatementCollected",
                    "source": "banking-rails-csob-sk",
                    "severity": "LOW",
                    "correlationId": _correlation_id(),
                    "timestampUtc": datetime.now(timezone.utc).isoformat(),
                    "context": {
                        "file": newest.name,
                        "sha256": newest.sha256,
                        "statementId": statement.statement_id,
                        "entryCount": len(statement.entries),
                        "balanced": statement.is_balanced(),
                    },
                }
            )
        )
        return statement

    def _normalise_amount(self, amount: Any) -> str:
        """Exact 2-decimal EUR amount. Rejects non-positive and unrepresentable values."""
        try:
            value = Decimal(str(amount))
        except (InvalidOperation, ValueError) as exc:
            raise CsobSkConfigurationError(
                f"Amount {amount!r} is not a number"
            ) from exc
        if value <= 0:
            raise CsobSkConfigurationError("Amount must be greater than zero")
        quantised = value.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
        if quantised != value:
            raise CsobSkConfigurationError(
                f"Amount {value} has more precision than EUR permits; "
                "round explicitly upstream rather than silently here"
            )
        return f"{quantised:.2f}"

    def _render_pain001(
        self,
        *,
        message_id: str,
        payment_information_id: str,
        end_to_end_id: str,
        amount: str,
        beneficiary_iban: str,
        beneficiary_bic: str,
        beneficiary_name: str,
        remittance_info: str,
        rail_type: BankingRailType,
        created_at: str,
    ) -> str:
        """Render an ISO 20022 pain.001.001.09 customer credit transfer initiation."""
        cfg = self._config
        execution_date = created_at[:10]
        local_instrument = "INST" if rail_type is BankingRailType.SEPA_INST else "SEPA"
        creditor_agent = (
            f"        <CdtrAgt><FinInstnId><BICFI>{escape(beneficiary_bic)}</BICFI></FinInstnId></CdtrAgt>\n"
            if beneficiary_bic
            else ""
        )
        remittance = (
            f"        <RmtInf><Ustrd>{escape(remittance_info[:140])}</Ustrd></RmtInf>\n"
            if remittance_info
            else ""
        )
        return (
            '<?xml version="1.0" encoding="UTF-8"?>\n'
            '<Document xmlns="urn:iso:std:iso:20022:tech:xsd:pain.001.001.09">\n'
            "  <CstmrCdtTrfInitn>\n"
            "    <GrpHdr>\n"
            f"      <MsgId>{escape(message_id)}</MsgId>\n"
            f"      <CreDtTm>{escape(created_at)}</CreDtTm>\n"
            "      <NbOfTxs>1</NbOfTxs>\n"
            f"      <CtrlSum>{amount}</CtrlSum>\n"
            f"      <InitgPty><Nm>{escape(cfg.originator_name)}</Nm></InitgPty>\n"
            "    </GrpHdr>\n"
            "    <PmtInf>\n"
            f"      <PmtInfId>{escape(payment_information_id)}</PmtInfId>\n"
            "      <PmtMtd>TRF</PmtMtd>\n"
            "      <BtchBookg>false</BtchBookg>\n"
            "      <NbOfTxs>1</NbOfTxs>\n"
            f"      <CtrlSum>{amount}</CtrlSum>\n"
            "      <PmtTpInf>\n"
            f"        <LclInstrm><Cd>{local_instrument}</Cd></LclInstrm>\n"
            "      </PmtTpInf>\n"
            f"      <ReqdExctnDt><Dt>{escape(execution_date)}</Dt></ReqdExctnDt>\n"
            f"      <Dbtr><Nm>{escape(cfg.originator_name)}</Nm></Dbtr>\n"
            f"      <DbtrAcct><Id><IBAN>{escape(cfg.originator_iban)}</IBAN></Id></DbtrAcct>\n"
            f"      <DbtrAgt><FinInstnId><BICFI>{CSOB_SK_BIC}</BICFI></FinInstnId></DbtrAgt>\n"
            "      <ChrgBr>SLEV</ChrgBr>\n"
            "      <CdtTrfTxInf>\n"
            f"        <PmtId><EndToEndId>{escape(end_to_end_id)}</EndToEndId></PmtId>\n"
            f'        <Amt><InstdAmt Ccy="{CSOB_SK_CURRENCY}">{amount}</InstdAmt></Amt>\n'
            f"{creditor_agent}"
            f"        <Cdtr><Nm>{escape(beneficiary_name[:140])}</Nm></Cdtr>\n"
            f"        <CdtrAcct><Id><IBAN>{escape(beneficiary_iban)}</IBAN></Id></CdtrAcct>\n"
            f"{remittance}"
            "      </CdtTrfTxInf>\n"
            "    </PmtInf>\n"
            "  </CstmrCdtTrfInitn>\n"
            "</Document>\n"
        )
