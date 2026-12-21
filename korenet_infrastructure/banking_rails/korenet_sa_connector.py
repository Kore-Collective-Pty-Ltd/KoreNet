"""
KoreNet SA rail connector for the KoreNet sovereign BIC ``KORENETZAXXX``.

``KORENETZAXXX`` is KoreNet's own synthetic sender BIC — it is not a bank.
This connector exists so ``RailDispatcher.dispatch_payment`` resolves the
sender BIC instead of failing closed with ``UNKNOWN_SENDER_BIC``, and so SA
domestic instructions submitted under the KoreNet identity reach the KoreNet
API SA rail surfaces:

- ``RTC`` (BankservAfrica Real-Time Clearing, sub-R5m) -> ``POST /rtc/submit``
- ``PASA_EFT`` / ``PASA_EFT_SAMEDAY`` / ``PAYSHAP`` / ``SAMOS_RTGS``
  -> ``POST /payments/initiate`` (pacs.008 payload)

Auth is a service JWT minted from ``KORENET_JWT_SECRET`` (or an explicit
``KORENET_API_BEARER_TOKEN`` / ``bearer_token`` credential). The connector
FAILS CLOSED: with no bearer credential it cannot connect, and dispatch then
returns ``TRANSPORT_UNAVAILABLE`` — never a synthetic dispatch.

Non-SA rails (SWIFT_*, ACH, SEPA, ...) are rejected: this connector only
carries South African domestic rail types.
"""

import logging
import os
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List, Optional, Tuple

from .base import BankingRailType, PaymentRequest
from .sa_rail_connector import SARailConnector

logger = logging.getLogger("KoreNet.BankingRails.KoreNetSA")

KORENET_SA_BIC = "KORENETZAXXX"

# South African domestic rails this connector will carry. Anything else
# (SWIFT_*, ACH, SEPA, ...) is rejected fail-closed in _submit_target.
KORENET_SA_RAIL_TYPES = frozenset(
    {
        BankingRailType.PASA_EFT,
        BankingRailType.PASA_EFT_SAMEDAY,
        BankingRailType.PAYSHAP,
        BankingRailType.RTC,
        BankingRailType.SAMOS_RTGS,
    }
)

# RTC is a sub-R5m rail; larger value must go to SAMOS RTGS.
RTC_MAX_AMOUNT = 5_000_000.0

_DEFAULT_API_BASE = (
    "http://korenet-akskoreneet-korenet-api.korenet.svc.cluster.local:8080/api/v1"
)

_BEARER_ENV_VARS = (
    "KORENET_API_BEARER_TOKEN",
    "KORENET_BEARER_TOKEN",
    "SUPERADMIN_JWT_TOKEN",
    "JWT_BEARER",
    "PNR_BEARER_TOKEN",
)


class KoreNetSAConnector(SARailConnector):
    """SA rail connector for the KoreNet sovereign sender BIC.

    Reuses SARailConnector's pacs.008 construction, beneficiary validation,
    status polling and slip capture, but authenticates with a KoreNet service
    JWT (not bank OAuth2) and routes RTC to the dedicated RTC submit surface
    which carries beneficiary account detail.
    """

    def __init__(
        self,
        bank_name: str = "KoreNet SA Settlement Hub",
        bic: str = KORENET_SA_BIC,
        rail_type: BankingRailType = BankingRailType.RTC,
    ) -> None:
        super().__init__(bank_name=bank_name, bic=bic, rail_type=rail_type)
        self._supported_rails = list(KORENET_SA_RAIL_TYPES)
        self._credentials: Dict[str, Any] = {}
        self._bearer_token: str = ""

    def get_supported_rails(self) -> List[BankingRailType]:
        return list(self._supported_rails)

    # ------------------------------------------------------------------
    # Auth: KoreNet service JWT (fail closed — no credential, no connect)
    # ------------------------------------------------------------------

    def _resolve_bearer(self, credentials: Optional[Dict[str, Any]] = None) -> str:
        creds = credentials or {}
        for key in ("bearer_token", "api_bearer_token", "access_token", "token"):
            value = creds.get(key)
            if isinstance(value, str) and value.strip():
                return value.strip()
        for env_name in _BEARER_ENV_VARS:
            value = (os.environ.get(env_name) or "").strip()
            if value:
                return value
        try:
            from ..runbook.http_auth import mint_service_jwt

            return mint_service_jwt()
        except Exception as exc:
            raise ConnectionError(
                f"KoreNet API bearer unavailable for {self._bic}: {exc}"
            ) from exc

    def connect(self, credentials: Dict[str, Any]) -> bool:
        """Connect to the KoreNet API SA rail surface with a service JWT.

        Required: a bearer credential — explicit ``bearer_token`` in
        credentials, ``KORENET_API_BEARER_TOKEN``/``KORENET_BEARER_TOKEN``/
        ``SUPERADMIN_JWT_TOKEN`` env, or a mintable service JWT from
        ``KORENET_JWT_SECRET``. Raises ConnectionError (fail closed) when
        none is available.
        """
        creds = dict(credentials or {})
        self._credentials = creds
        base = (
            creds.get("api_base_url")
            or os.environ.get("KORENET_API_BASE_URL")
            or os.environ.get("KORENET_SA_API_BASE_URL")
            or _DEFAULT_API_BASE
        ).rstrip("/")
        # Endpoints are versioned under /api/v1; tolerate a bare host root.
        if not base.endswith("/api/v1") and not base.endswith("/v1"):
            base = f"{base}/api/v1"
        self._api_base_url = base
        self._token_url = ""
        self._oauth_scope = None
        self._cert_path = creds.get("cert_path", "")
        try:
            bearer = self._resolve_bearer(creds)
        except Exception as exc:
            self._connected = False
            self._connectivity_status = "DISCONNECTED"
            self._connectivity_error = str(exc)
            logger.error(
                "FAIL-GATE [KoreNetSA.connect]: no KoreNet API credential for %s — %s",
                self._bic,
                exc,
            )
            raise
        self._bearer_token = bearer
        # SARailConnector passes _oauth_token as the bearer to _http_post.
        self._oauth_token = bearer
        self._token_expiry = datetime.now(timezone.utc) + timedelta(seconds=3500)
        self._connected = True
        self._connectivity_status = "CONNECTED"
        self._connectivity_error = None
        logger.info(
            "Connected to KoreNet SA rail surface: %s via %s",
            self._bank_name,
            self._api_base_url,
        )
        return True

    def _ensure_token_valid(self) -> None:
        """Re-mint the service JWT when it nears expiry (never OAuth refresh)."""
        if self._token_expiry and datetime.now(timezone.utc) >= self._token_expiry:
            bearer = self._resolve_bearer(self._credentials)
            self._bearer_token = bearer
            self._oauth_token = bearer
            self._token_expiry = datetime.now(timezone.utc) + timedelta(seconds=3500)

    # ------------------------------------------------------------------
    # Rail routing
    # ------------------------------------------------------------------

    def _submit_target(
        self,
        selected_rail: BankingRailType,
        request: PaymentRequest,
        pacs008: Dict[str, Any],
    ) -> Tuple[str, Dict[str, Any]]:
        """Route SA rails to the KoreNet API submission surfaces.

        RTC uses ``/rtc/submit`` (RailSubmissionRequest — carries beneficiary
        account detail and reaches the FNB RTC backend when configured).
        All other supported SA rails use ``/payments/initiate`` with the full
        pacs.008 instruction. Non-SA rails are rejected fail-closed.
        """
        if selected_rail not in KORENET_SA_RAIL_TYPES:
            raise ValueError(
                f"KoreNetSAConnector does not support rail {selected_rail.value} "
                f"for sender BIC {self._bic} (SA domestic rails only)"
            )
        if selected_rail == BankingRailType.RTC and request.amount >= RTC_MAX_AMOUNT:
            raise ValueError(
                f"RTC amount R{request.amount:.2f} exceeds R{RTC_MAX_AMOUNT:.2f} "
                "sub-R5m rail limit — route via SAMOS_RTGS"
            )

        base = self._api_base_url.rstrip("/")

        if selected_rail == BankingRailType.RTC:
            grp_hdr = pacs008.get("FIToFICstmrCdtTrf", {}).get("GrpHdr", {})
            return f"{base}/rtc/submit", {
                "koreId": request.kore_id,
                "uetr": request.uetr,
                "messageId": request.payment_reference or request.kore_id,
                "pacs008Id": grp_hdr.get("MsgId", ""),
                "amount": request.amount,
                "currency": request.currency,
                "senderBic": self._bic,
                "senderAccount": request.sender_account,
                "senderName": request.sender_name,
                "beneficiaryBic": request.beneficiary_bic,
                "beneficiary": {
                    "name": request.beneficiary_name,
                    "accountNumber": request.beneficiary_account,
                    "swiftBic": request.beneficiary_bic,
                    "branchCode": request.beneficiary_branch,
                    "bankName": request.beneficiary_bank,
                },
                "rail": "RTC",
                "reference": (
                    request.payment_reference
                    or request.remittance_info
                    or request.kore_id
                ),
            }

        return f"{base}/payments/initiate", {
            "idempotency_key": request.idempotency_key,
            "rail": selected_rail.value,
            "pacs008": pacs008,
            "kore_id": request.kore_id,
            "uetr": request.uetr,
            "sender_bic": self._bic,
            "beneficiary_bic": request.beneficiary_bic,
            "amount": request.amount,
            "currency": request.currency,
        }

    def _extract_submission_ids(
        self,
        resp_data: Dict[str, Any],
        rail_payment_id: str,
        settlement_ref: str,
        sarb_ref: str,
        confirmation_number: str,
    ) -> Tuple[str, str, str, str]:
        """KoreNet API nests rail references under ``data``."""
        data = resp_data.get("data")
        if not isinstance(data, dict):
            data = {}
        return (
            resp_data.get("payment_id")
            or data.get("railReference")
            or data.get("submissionId")
            or data.get("clearingId")
            or resp_data.get("id")
            or rail_payment_id,
            data.get("railReference")
            or data.get("submissionId")
            or data.get("pasaReference")
            or data.get("clearingId")
            or resp_data.get("settlement_reference")
            or resp_data.get("ref")
            or settlement_ref,
            data.get("sarbReference")
            or data.get("rtgsRef")
            or resp_data.get("sarb_reference")
            or resp_data.get("rtgs_ref")
            or sarb_ref,
            data.get("acknowledgmentId")
            or resp_data.get("confirmation_number")
            or resp_data.get("confirmation")
            or confirmation_number,
        )

    def health_check(self) -> Dict[str, Any]:
        base = super().health_check()
        base.update(
            {
                "supported_rails": [r.value for r in self._supported_rails],
                "api_base_url": self._api_base_url,
                "auth": "korenet-service-jwt",
                "token_valid": (
                    self._token_expiry is not None
                    and datetime.now(timezone.utc) < self._token_expiry
                ),
                "payment_count": len(self._payment_history),
            }
        )
        return base
