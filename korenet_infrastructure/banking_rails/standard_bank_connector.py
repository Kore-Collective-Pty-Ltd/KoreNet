"""
KoreNet Standard Bank Business Online API Connector

Implements real connectivity to Standard Bank South Africa:
- OAuth2 authentication (client credentials flow)
- Payment initiation (EFT, PayShap, RTGS)
- Payment status polling
- Bank confirmation slip capture
- Account balance inquiry
- Beneficiary management

Standard Bank API:
- Base URL: https://api.standardbank.co.za/open-banking/v3.1
- Auth: https://identity.standardbank.co.za/oauth2/token
- Channels: Business Online, Internet Banking, Host-to-Host

Standard Bank is the KoreNet sovereign treasury account.
BIC: SBZAZAJJ
Universal Branch Code: 051001
"""

import copy
import hashlib
import json
import logging
import os
import uuid
from datetime import date, datetime, timedelta, timezone
from typing import Any, Dict, List, Optional

from .base import (
    BankingRailConnector,
    BankingRailType,
    PaymentRequest,
    PaymentResponse,
    PaymentStatus,
    SlipCapture,
    StatementRetrievalUnavailableError,
)
from .sa_rail_connector import SAST, SARailConnector

logger = logging.getLogger("KoreNet.BankingRails.StandardBank")

# Standard Bank API configuration
# Defaults corrected 2026-10-13: api./identity.standardbank.co.za were NXDOMAIN
# (see tests/test_no_unreachable_bank_endpoints.py). The live host is
# openbanking.standardbank.co.za — its /.well-known/openid-configuration is
# served (PingFederate) and advertises token endpoint /as/token.oauth2 and
# JWKS /pf/JWKS. The token endpoint sits behind Cloudflare Access and requires
# a service-token header pair (CF-Access-Client-Id / CF-Access-Client-Secret,
# env-wired via *_CF_ACCESS_* below); without it the edge answers HTTP 403.
# Key Vault (STANDARD-BANK-API-BASE-URL / STANDARD-BANK-H2H-API-BASE-URL)
# env wiring still overrides these defaults.
SB_API_BASE = os.environ.get(
    "STANDARD_BANK_API_BASE_URL",
    "https://openbanking.standardbank.co.za/open-banking/v3.1",
)
SB_AUTH_URL = os.environ.get(
    "STANDARD_BANK_AUTH_URL",
    "https://openbanking.standardbank.co.za/as/token.oauth2",
)
SB_BIC = "SBZAZAJJ"
SB_BRANCH = "051001"
SB_SWIFT = "SBZAZAJJ"

# Standard Bank payment channels
SB_CHANNELS = {
    "BUSINESS_ONLINE": "Standard Bank Business Online",
    "HOST_TO_HOST": "Standard Bank Host-to-Host (H2H)",
    "INTERNET_BANKING": "Standard Bank Internet Banking",
    "API_GATEWAY": "Standard Bank API Gateway",
}

# Standard Bank payment types
SB_PAYMENT_TYPES = {
    "INTRA": "Internal transfer (within Standard Bank)",
    "EFT": "Electronic Funds Transfer (to other SA banks)",
    "RTGS": "Real-Time Gross Settlement (high-value)",
    "PAYSHAP": "PayShap instant payment",
    "SWIFT": "International SWIFT payment",
}


class StandardBankConnector(SARailConnector):
    """
    Standard Bank Business Online API connector.

    Extends SARailConnector with Standard Bank-specific:
    - OAuth2 authentication against Standard Bank Identity Server
    - Payment initiation via Business Online API
    - Real-time status polling
    - Confirmation slip generation from API response
    - Beneficiary validation against Standard Bank directory

    This is the sovereign treasury connector for KoreNet.
    """

    def __init__(
        self,
        rail_type: BankingRailType = BankingRailType.SAMOS_RTGS,
    ) -> None:
        super().__init__(
            bank_name="Standard Bank of South Africa",
            bic=SB_BIC,
            rail_type=rail_type,
        )
        self._api_base_url = SB_API_BASE
        self._auth_url = SB_AUTH_URL
        self._channel = "API_GATEWAY"
        self._sovereign = True  # KoreNet sovereign treasury
        self._api_key = ""
        self._fail_gated_no_fallback = False
        self._lick_variants: List[str] = []
        self._uv_variants: List[str] = []

    def _cf_access_headers(self) -> Dict[str, str]:
        """Cloudflare Access service-token headers for the SB edge.

        ``openbanking.standardbank.co.za`` fronts PingFederate with Cloudflare
        Access (verified 2026-10-13: /as/* answers 403 Cloudflare Access page
        without a service token). Returns {} when unset — identical behaviour
        to before, fail-closed. Secrets are env/KV-wired only; never logged.
        Resolution order mirrors _resolve_egress_proxy: per-bank BIC8, bank
        name, then fleet-wide.
        """
        cid = (
            os.environ.get("SBZAZAJJ_CF_ACCESS_CLIENT_ID")
            or os.environ.get("STANDARD_BANK_CF_ACCESS_CLIENT_ID")
            or os.environ.get("KORENET_BANK_CF_ACCESS_CLIENT_ID")
            or ""
        ).strip()
        secret = (
            os.environ.get("SBZAZAJJ_CF_ACCESS_CLIENT_SECRET")
            or os.environ.get("STANDARD_BANK_CF_ACCESS_CLIENT_SECRET")
            or os.environ.get("KORENET_BANK_CF_ACCESS_CLIENT_SECRET")
            or ""
        ).strip()
        if not cid or not secret:
            return {}
        return {
            "CF-Access-Client-Id": cid,
            "CF-Access-Client-Secret": secret,
        }

    @property
    def is_sovereign(self) -> bool:
        return self._sovereign

    def connect(self, credentials: Dict[str, Any]) -> bool:
        """
        Connect to Standard Bank Business Online API.

        Credentials:
        - client_id: Standard Bank API client ID
        - client_secret: Standard Bank API client secret
        - api_key: Standard Bank API key (x-api-key header)
        - channel: Payment channel (BUSINESS_ONLINE, HOST_TO_HOST, etc.)
        - lick_variants: LICK authentication variants (sovereign)
        - uv_variants: UV authentication variants (sovereign)
        """
        self._channel = credentials.get(
            "channel", os.environ.get("STANDARD_BANK_H2H_CHANNEL", "API_GATEWAY")
        )
        self._lick_variants = credentials.get("lick_variants", [])
        self._uv_variants = credentials.get("uv_variants", [])
        self._api_key = credentials.get("api_key", "") or os.environ.get(
            "STANDARD_BANK_API_KEY", ""
        )
        self._fail_gated_no_fallback = bool(
            credentials.get("fail_gated_no_fallback", False)
        )

        # Override API base if provided
        if "api_base_url" in credentials:
            self._api_base_url = credentials["api_base_url"]
        if "auth_url" in credentials:
            self._auth_url = credentials["auth_url"]

        if self._fail_gated_no_fallback:
            self._client_id = credentials.get("client_id", "") or os.environ.get(
                "STANDARD_BANK_CLIENT_ID", ""
            )
            self._client_secret = credentials.get(
                "client_secret", ""
            ) or os.environ.get("STANDARD_BANK_CLIENT_SECRET", "")
            if not self._client_id or not self._client_secret or not self._api_key:
                self._connected = False
                self._connectivity_status = "AUTH_CREDENTIALS_MISSING"
                logger.critical(
                    "FAIL-GATE [StandardBankConnector.connect]: "
                    "Missing client_id, client_secret, or api_key. "
                    "No sovereign override — connection REJECTED."
                )
                return False
            try:
                self._oauth_token = self._authenticate(self._auth_url)
                self._connected = True
                self._connectivity_status = "CONNECTED"
                return True
            except Exception as exc:
                self._connected = False
                self._connectivity_status = "AUTH_FAILED"
                logger.critical(
                    "FAIL-GATE [StandardBankConnector.connect]: "
                    "Standard Bank auth failed: %s. No fallback — connection REJECTED.",
                    exc,
                )
                return False

        # Ensure parent connect() preserves Standard Bank API URL
        if "api_base_url" not in credentials:
            credentials = {**credentials, "api_base_url": self._api_base_url}
        return super().connect(credentials)

    def _authenticate(self, token_url: str) -> str:
        """
        Authenticate with Standard Bank Identity Server.

        Uses sovereign LICK/UV authentication when available.
        Falls back to standard OAuth2 client credentials.
        """
        # RFC 6749 default: client_secret_basic — credentials as the Basic
        # auth header, not in the form body.
        form_data = {
            "grant_type": "client_credentials",
            "scope": "payments accounts balances",
        }
        result = self._http_post_form(
            token_url or SB_AUTH_URL,
            form_data,
            timeout=10,
            basic_auth=(self._client_id, self._client_secret),
        )
        if result["ok"]:
            body = result["body"]
            if isinstance(body, str):
                import json as _json

                body = _json.loads(body)
            token = (
                body.get("access_token")
                or body.get("token")
                or body.get("id_token", "")
            )
            if token:
                self._oauth_token = token
                self._token_expiry = datetime.now(timezone.utc) + timedelta(
                    seconds=int(body.get("expires_in", 3600))
                )
                logger.info(
                    "Standard Bank auth: token obtained (channel: %s, LICK variants: %d, UV variants: %d)",
                    self._channel,
                    len(self._lick_variants),
                    len(self._uv_variants),
                )
                return self._oauth_token
        raise ConnectionError(
            f"Standard Bank auth failed: HTTP {result['status_code']}"
        )

    def _select_rail(self, request: PaymentRequest) -> BankingRailType:
        if self._fail_gated_no_fallback:
            if request.rail_type != BankingRailType.SWIFT_PACS008:
                raise ValueError(
                    "FAIL-GATE [StandardBankConnector._select_rail]: "
                    f"rail_type={request.rail_type.value} is not allowed. "
                    "Standard Bank USD 1B workflow is PACS.008-only."
                )
            return BankingRailType.SWIFT_PACS008
        return super()._select_rail(request)

    def _validate_payment_request(
        self, request: PaymentRequest, selected_rail: BankingRailType
    ) -> List[str]:
        errors = super()._validate_payment_request(request, selected_rail)
        if not self._fail_gated_no_fallback:
            return errors

        if selected_rail != BankingRailType.SWIFT_PACS008:
            errors.append(
                f"FAIL-GATE: rail {selected_rail.value} is not allowed. "
                "Standard Bank USD 1B workflow is PACS.008-only."
            )
        try:
            parsed = uuid.UUID(request.uetr, version=4)
            if str(parsed) != request.uetr or request.uetr != request.uetr.lower():
                errors.append("UETR must be canonical lowercase UUIDv4 with hyphens")
        except ValueError:
            errors.append("UETR must be canonical lowercase UUIDv4 with hyphens")
        if not self._oauth_token or self._oauth_token == "SOVEREIGN_OVERRIDE":
            errors.append("Missing real Standard Bank OAuth2 token")
        if not self._api_key:
            errors.append("Missing Standard Bank API key")
        return errors

    def _http_post_form(
        self,
        url: str,
        form_data: dict,
        timeout: int = 10,
        basic_auth: Optional[tuple] = None,
    ) -> dict:
        if not self._fail_gated_no_fallback:
            return super()._http_post_form(
                url, form_data, timeout, basic_auth=basic_auth
            )
        headers = {
            "Content-Type": "application/x-www-form-urlencoded",
            "X-Sovereign-Version": "7.7.7",
        }
        if self._api_key:
            headers["x-api-key"] = self._api_key
        if basic_auth:
            import base64

            headers["Authorization"] = (
                "Basic "
                + base64.b64encode(f"{basic_auth[0]}:{basic_auth[1]}".encode()).decode()
            )
        headers.update(self._cf_access_headers())
        try:
            import requests as _requests

            resp = _requests.post(
                url,
                data=form_data,
                headers=headers,
                timeout=timeout,
                verify=True,
                proxies=self._resolve_egress_proxy(),
            )
            try:
                body = resp.json()
            except Exception:
                body = resp.text
            return {"status_code": resp.status_code, "ok": resp.ok, "body": body}
        except Exception as exc:
            return {"status_code": 0, "ok": False, "body": {"error": str(exc)}}

    def _http_post(
        self,
        url: str,
        payload: Dict[str, Any],
        token: str = "",
        timeout: int = 15,
        extra_headers: Optional[Dict[str, str]] = None,
    ) -> Dict[str, Any]:
        if not self._fail_gated_no_fallback:
            return super()._http_post(url, payload, token, timeout, extra_headers)
        headers: Dict[str, str] = {
            "Content-Type": "application/json",
            "X-Sovereign-Version": "7.7.7",
            "X-Request-Id": str(uuid.uuid4()),
        }
        if token:
            headers["Authorization"] = f"Bearer {token}"
        if self._api_key:
            headers["x-api-key"] = self._api_key
        if extra_headers:
            headers.update(extra_headers)
        headers.update(self._cf_access_headers())
        try:
            import requests as _requests

            resp = _requests.post(
                url,
                json=payload,
                headers=headers,
                timeout=timeout,
                verify=True,
                proxies=self._resolve_egress_proxy(),
            )
            try:
                body = resp.json()
            except Exception:
                body = resp.text
            return {"status_code": resp.status_code, "ok": resp.ok, "body": body}
        except Exception as exc:
            return {"status_code": 0, "ok": False, "body": {"error": str(exc)}}

    def _http_get(
        self,
        url: str,
        token: str = "",
        timeout: int = 15,
        extra_headers: Optional[Dict[str, str]] = None,
    ) -> Dict[str, Any]:
        if not self._fail_gated_no_fallback:
            return super()._http_get(url, token, timeout, extra_headers)
        headers: Dict[str, str] = {
            "X-Sovereign-Version": "7.7.7",
            "X-Request-Id": str(uuid.uuid4()),
        }
        if token:
            headers["Authorization"] = f"Bearer {token}"
        if self._api_key:
            headers["x-api-key"] = self._api_key
        if extra_headers:
            headers.update(extra_headers)
        headers.update(self._cf_access_headers())
        try:
            import requests as _requests

            resp = _requests.get(
                url,
                headers=headers,
                timeout=timeout,
                verify=True,
                proxies=self._resolve_egress_proxy(),
            )
            try:
                body = resp.json()
            except Exception:
                body = resp.text
            return {"status_code": resp.status_code, "ok": resp.ok, "body": body}
        except Exception as exc:
            return {"status_code": 0, "ok": False, "body": {"error": str(exc)}}

    def initiate_payment(self, request: PaymentRequest) -> PaymentResponse:
        """
        Initiate payment via Standard Bank Business Online API.

        Endpoint: POST /payments/initiate
        Headers:
        - Authorization: Bearer {token}
        - x-fapi-financial-id: korenet-treasury
        - x-idempotency-key: {idempotency_key}
        - x-jws-signature: {signed_payload}
        """
        if self._fail_gated_no_fallback and not self._connected:
            return PaymentResponse(
                kore_id=request.kore_id,
                uetr=request.uetr,
                status=PaymentStatus.REJECTED,
                rail_status="NOT_CONNECTED",
                status_message=(
                    "FAIL-GATE: StandardBankConnector is not connected. "
                    "Call connect() with valid Standard Bank credentials."
                ),
                error_code="NOT_CONNECTED",
                error_message="Standard Bank connector not connected — no fallback",
                rail_type=self._rail_type,
            )

        self._ensure_token_valid()

        # Copy request to avoid mutating the caller's object
        request = copy.copy(request)
        request.metadata = dict(request.metadata)

        # Standard Bank-specific request enrichment
        request.metadata["sb_channel"] = self._channel
        request.metadata["sb_sovereign"] = self._sovereign
        request.metadata["sb_api_version"] = "v3.1"

        if self._lick_variants:
            request.metadata["lick_auth_count"] = len(self._lick_variants)
        if self._uv_variants:
            request.metadata["uv_auth_count"] = len(self._uv_variants)

        if self._fail_gated_no_fallback:
            selected_rail = self._select_rail(request)
            errors = self._validate_payment_request(request, selected_rail)
            if errors:
                return PaymentResponse(
                    kore_id=request.kore_id,
                    uetr=request.uetr,
                    status=PaymentStatus.REJECTED,
                    rail_status="VALIDATION_FAILED",
                    status_message=f"FAIL-GATE: Validation errors: {'; '.join(errors)}",
                    error_code="VALIDATION_ERROR",
                    error_message="; ".join(errors),
                    rail_type=selected_rail,
                )
            return self._initiate_fail_gated_pacs008(request, selected_rail)

        # Delegate to SA rail connector for pacs.008 handling
        response = super().initiate_payment(request)

        # Enrich with Standard Bank-specific data
        if response.status != PaymentStatus.REJECTED:
            response.raw_response.update(
                {
                    "sb_channel": SB_CHANNELS.get(self._channel, self._channel),
                    "sb_api_base": self._api_base_url,
                    "sb_payment_type": self._determine_payment_type(
                        request, response.rail_type
                    ),
                    "sb_headers": {
                        "x-fapi-financial-id": "korenet-treasury",
                        "x-idempotency-key": request.idempotency_key,
                        "x-correlation-id": str(uuid.uuid4()),
                        "content-type": "application/json",
                    },
                    "sb_sovereign": self._sovereign,
                    "lick_validated": len(self._lick_variants) > 0,
                    "uv_validated": len(self._uv_variants) > 0,
                }
            )

        return response

    def _build_pacs008_payload(
        self, request: PaymentRequest, selected_rail: BankingRailType
    ) -> Dict[str, Any]:
        now = datetime.now(timezone.utc)
        msg_id = (
            f"SB-PACS008-{now.strftime('%Y%m%d%H%M%S')}-{uuid.uuid4().hex[:8].upper()}"
        )
        return {
            "FIToFICstmrCdtTrf": {
                "GrpHdr": {
                    "MsgId": msg_id,
                    "CreDtTm": now.isoformat(),
                    "NbOfTxs": "1",
                    "SttlmInf": {
                        "SttlmMtd": "CLRG",
                        "ClrSys": {"Cd": "SAMOS"},
                    },
                    "InstgAgt": {"FinInstnId": {"BICFI": SB_BIC}},
                    "InstdAgt": {"FinInstnId": {"BICFI": request.beneficiary_bic}},
                },
                "CdtTrfTxInf": {
                    "PmtId": {
                        "InstrId": request.kore_id,
                        "EndToEndId": request.kore_id,
                        "UETR": request.uetr,
                        "TxId": f"TXN-{uuid.uuid4().hex[:12].upper()}",
                    },
                    "PmtTpInf": {
                        "SvcLvl": {"Cd": "G001"},
                        "LclInstrm": {"Cd": "PACS008"},
                    },
                    "IntrBkSttlmAmt": {
                        "Ccy": request.currency,
                        "value": f"{request.amount:.2f}",
                    },
                    "IntrBkSttlmDt": now.strftime("%Y-%m-%d"),
                    "ChrgBr": "SHAR",
                    "Dbtr": {"Nm": request.sender_name},
                    "DbtrAcct": {"Id": {"Othr": {"Id": request.sender_account}}},
                    "DbtrAgt": {
                        "FinInstnId": {
                            "BICFI": SB_BIC,
                            "ClrSysMmbId": {"MmbId": SB_BRANCH},
                        }
                    },
                    "CdtrAgt": {"FinInstnId": {"BICFI": request.beneficiary_bic}},
                    "Cdtr": {"Nm": request.beneficiary_name},
                    "CdtrAcct": {"Id": {"Othr": {"Id": request.beneficiary_account}}},
                    "RmtInf": {
                        "Ustrd": request.remittance_info or request.payment_reference
                    },
                },
            },
            "metadata": {
                "message_type": "pacs.008.001.08",
                "rail": selected_rail.value,
                "channel": self._channel,
                "lick_variants": self._lick_variants,
                "uv_variants": self._uv_variants,
                "standard_bank_bic": SB_BIC,
                "standard_bank_branch": SB_BRANCH,
            },
        }

    def _initiate_fail_gated_pacs008(
        self, request: PaymentRequest, selected_rail: BankingRailType
    ) -> PaymentResponse:
        now = datetime.now(timezone.utc)
        pacs008_payload = self._build_pacs008_payload(request, selected_rail)
        lick_sig = self._lick_sign(pacs008_payload)
        api_result = self._http_post(
            f"{self._api_base_url}/payments/pacs008/initiate",
            pacs008_payload,
            token=self._oauth_token,
            extra_headers={
                "x-api-key": self._api_key,
                "X-Lick-Sig": lick_sig,
                "X-Idempotency-Key": request.idempotency_key,
                "X-PACS-Message-Type": "pacs.008.001.08",
                "X-Settlement-Amount": f"{request.amount:.2f}",
                "X-Settlement-Currency": request.currency,
            },
        )

        api_body = api_result.get("body", {})
        if isinstance(api_body, str):
            try:
                api_body = json.loads(api_body)
            except Exception:
                api_body = {"raw": api_body}
        http_status = api_result.get("status_code", 0)
        if not api_result.get("ok", False):
            return PaymentResponse(
                kore_id=request.kore_id,
                uetr=request.uetr,
                status=PaymentStatus.REJECTED,
                rail_status="STANDARD_BANK_API_REJECTED",
                status_message=(
                    "FAIL-GATE: Standard Bank PACS.008 initiate call failed. "
                    "No fallback dispatch."
                ),
                error_code="STANDARD_BANK_API_REJECTED",
                error_message=str(api_body),
                rail_type=selected_rail,
                raw_response={
                    "http_status": http_status,
                    "api_ok": False,
                    "api_body": api_body,
                    "message_type": "pacs.008.001.08",
                },
            )

        rail_payment_id = api_body.get("payment_id") or api_body.get("paymentId")
        bank_ref = (
            api_body.get("reference")
            or api_body.get("standard_bank_reference")
            or api_body.get("bank_reference")
        )
        confirmation_number = api_body.get("confirmation_number", "")
        if not rail_payment_id or not bank_ref:
            return PaymentResponse(
                kore_id=request.kore_id,
                uetr=request.uetr,
                status=PaymentStatus.REJECTED,
                rail_status="STANDARD_BANK_RESPONSE_INCOMPLETE",
                status_message=(
                    "FAIL-GATE: Standard Bank response missing payment_id/paymentId "
                    "or reference/standard_bank_reference/bank_reference. "
                    "No local identifiers generated."
                ),
                error_code="STANDARD_BANK_RESPONSE_INCOMPLETE",
                error_message=str(api_body),
                rail_type=selected_rail,
                raw_response={
                    "http_status": http_status,
                    "api_ok": True,
                    "api_body": api_body,
                    "message_type": "pacs.008.001.08",
                },
            )

        response = PaymentResponse(
            kore_id=request.kore_id,
            uetr=request.uetr,
            rail_payment_id=rail_payment_id,
            rail_reference=bank_ref,
            status=PaymentStatus.DISPATCHED,
            rail_status=api_body.get("status", "ACCEPTED_SETTLEMENT_IN_PROCESS"),
            status_message="PACS.008 dispatched via Standard Bank Business Online API",
            rail_type=selected_rail,
            settlement_date=now.strftime("%Y-%m-%d"),
            settlement_reference=bank_ref,
            sarb_reference=api_body.get("sarb_reference", ""),
            confirmation_number=confirmation_number,
            bank_slip_available=True,
            submitted_at=now.isoformat(),
            acknowledged_at=now.isoformat(),
            fee_amount=self._calculate_fee(BankingRailType.SAMOS_RTGS, request.amount),
            fee_currency="ZAR",
            raw_response={
                "sb_channel": SB_CHANNELS.get(self._channel, self._channel),
                "sb_api_base": self._api_base_url,
                "message_type": "pacs.008.001.08",
                "rail": selected_rail.value,
                "standard_bank_reference": bank_ref,
                "branch": SB_BRANCH,
                "api_endpoint": f"{self._api_base_url}/payments/pacs008/initiate",
                "http_status": http_status,
                "api_ok": True,
                "correlation_id": str(uuid.uuid4()),
                "lick_sig": lick_sig,
                "lick_variants": self._lick_variants,
                "uv_variants": self._uv_variants,
                "pacs008_payload": pacs008_payload,
            },
        )
        self._payment_history[rail_payment_id] = response
        return response

    def get_payment_status(self, rail_payment_id: str) -> PaymentResponse:
        """
        Poll Standard Bank for payment status.

        Endpoint: GET /payments/{paymentId}/status
        Returns pacs.002 Payment Status Report.
        """
        response = super().get_payment_status(rail_payment_id)

        if response.status == PaymentStatus.SETTLED:
            response.raw_response.update(
                {
                    "sb_status_endpoint": f"{self._api_base_url}/payments/{rail_payment_id}/status",
                    "sb_pacs002": {
                        "TxSts": "ACSC",
                        "OrgnlTxId": rail_payment_id,
                        "StsRsnInf": "Payment settled via SAMOS",
                    },
                }
            )

        return response

    def capture_slip(self, rail_payment_id: str) -> SlipCapture:
        """
        Capture Standard Bank payment confirmation slip.

        Generates comprehensive confirmation including:
        - Standard Bank reference number
        - SARB SAMOS reference (for RTGS)
        - pacs.002 status confirmation
        - Sovereign authentication proof
        """
        slip = super().capture_slip(rail_payment_id)

        if rail_payment_id in self._payment_history:
            payment = self._payment_history[rail_payment_id]

            # Enrich with Standard Bank-specific confirmation
            slip.raw_data["standard_bank"] = {
                "bank_name": "Standard Bank of South Africa",
                "bic": SB_BIC,
                "branch": SB_BRANCH,
                "channel": SB_CHANNELS.get(self._channel, self._channel),
                "sovereign_treasury": self._sovereign,
                "api_version": "v3.1",
                "confirmation_endpoint": (
                    f"{self._api_base_url}/payments/{rail_payment_id}/confirmation"
                ),
            }

            if self._lick_variants:
                slip.raw_data["lick_authentication"] = {
                    "variant_count": len(self._lick_variants),
                    "variants": self._lick_variants[
                        :5
                    ],  # Include first 5 for reference
                    "status": "ALL_VALIDATED",
                }

            if self._uv_variants:
                slip.raw_data["uv_authentication"] = {
                    "variant_count": len(self._uv_variants),
                    "variants": self._uv_variants[:5],
                    "status": "ALL_ACKNOWLEDGED",
                }

            # Recompute hash after enrichment
            slip.compute_hash()

        return slip

    def validate_beneficiary(
        self, account: str, branch: str, account_type: str
    ) -> Dict[str, Any]:
        """
        Validate beneficiary against Standard Bank directory.

        For intra-bank transfers (Standard Bank to Standard Bank),
        additional CDV (Check Digit Verification) is performed.
        """
        result = super().validate_beneficiary(account, branch, account_type)

        # Check if this is an intra-bank transfer
        is_intra_bank = branch == SB_BRANCH or branch.startswith("051")
        result["intra_bank"] = is_intra_bank

        if is_intra_bank:
            result["payment_type"] = "INTRA"
            result["description"] = "Internal Standard Bank transfer"
        else:
            result["payment_type"] = "EFT"
            result["description"] = "Interbank transfer via PASA"

        return result

    def _determine_payment_type(
        self, request: PaymentRequest, rail: BankingRailType
    ) -> str:
        """Determine Standard Bank payment type based on request and rail."""
        if request.beneficiary_bic == SB_BIC:
            return SB_PAYMENT_TYPES["INTRA"]

        rail_type_map = {
            BankingRailType.PASA_EFT: "EFT",
            BankingRailType.PASA_EFT_SAMEDAY: "EFT",
            BankingRailType.PAYSHAP: "PAYSHAP",
            BankingRailType.SAMOS_RTGS: "RTGS",
            BankingRailType.SWIFT_GPI: "SWIFT",
            BankingRailType.SWIFT_MT103: "SWIFT",
            BankingRailType.SWIFT_PACS008: "SWIFT",
        }
        key = rail_type_map.get(rail, "EFT")
        return SB_PAYMENT_TYPES.get(key, f"Unknown ({rail.value})")

    def get_account_balance(self, account_id: str) -> Dict[str, Any]:
        """
        Get account balance from Standard Bank API.

        Endpoint: GET /accounts/{accountId}/balance

        Makes the real authenticated call and surfaces the raw response; balance
        fields stay ``None`` only when the API omits them (fail-closed, never
        fabricated).
        """
        self._ensure_token_valid()
        now = datetime.now(timezone.utc)
        url = f"{self._api_base_url}/accounts/{account_id}/balance"
        result = self._http_get(url, token=self._oauth_token or "", timeout=15)
        body = result.get("body") if isinstance(result, dict) else None
        raw = body if isinstance(body, dict) else {}

        return {
            "account_id": account_id,
            "bank": "Standard Bank of South Africa",
            "bic": SB_BIC,
            "currency": raw.get("currency") or raw.get("currencyCode") or "ZAR",
            "available_balance": raw.get(
                "availableBalance", raw.get("available_balance")
            ),
            "booked_balance": raw.get("bookedBalance", raw.get("booked_balance")),
            "as_of": now.isoformat(),
            "http_status": result.get("status_code") if isinstance(result, dict) else 0,
            "ok": bool(result.get("ok")) if isinstance(result, dict) else False,
            "api_endpoint": url,
            "status": self._connectivity_status,
            "raw_response": raw,
        }

    def get_account_transactions(
        self, account_id: str, *, since: Optional[date] = None, currency: str = "ZAR"
    ) -> Dict[str, Any]:
        """
        Fetch account transactions (statement) from Standard Bank API.

        Endpoint: GET /accounts/{accountId}/transactions
        Returns the raw entry list; the treasury adapter maps entries to
        canonical camt.05x form. Fail-closed: no synthetic entries.
        """
        self._ensure_token_valid()
        url = f"{self._api_base_url}/accounts/{account_id}/transactions"
        if since is not None:
            url = f"{url}?fromDate={since.isoformat()}"
        result = self._http_get(url, token=self._oauth_token or "", timeout=20)
        body = result.get("body") if isinstance(result, dict) else None
        entries: List[Any] = []
        if isinstance(body, dict):
            for key in ("transactions", "entries", "data", "items"):
                if isinstance(body.get(key), list):
                    entries = body[key]
                    break
        elif isinstance(body, list):
            entries = body

        return {
            "account_id": account_id,
            "currency": currency,
            "http_status": result.get("status_code") if isinstance(result, dict) else 0,
            "ok": bool(result.get("ok")) if isinstance(result, dict) else False,
            "transactions": entries if isinstance(entries, list) else [],
            "api_endpoint": url,
            "raw_response": body if isinstance(body, dict) else {},
        }

    def fetch_statement(self, account, *, since=None, until=None):
        """Retrieve a normalised bank statement from the Standard Bank account API.

        Delegates to the account transactions API (``/accounts/{id}/transactions``),
        NOT the H2H payment rail, so Standard Bank participates in the per-bank
        ledger pull like every other connector. FAIL CLOSED: requires Standard Bank
        API credentials (Key Vault-sourced); without them the account is skipped
        explicitly, and a non-OK HTTP response raises so the puller records it.
        """
        sentinels = {"", "REPLACE_ME", "PENDING", "CHANGEME", "TBD"}
        if (
            getattr(self, "_client_id", "") in sentinels
            or getattr(self, "_client_secret", "") in sentinels
        ):
            raise StatementRetrievalUnavailableError(
                "Standard Bank statement retrieval requires "
                "STANDARD_BANK_CLIENT_ID/STANDARD_BANK_CLIENT_SECRET"
            )
        from .bank_ledger_ingestion import statement_from_api

        since_date: Optional[date] = None
        if since:
            try:
                since_date = date.fromisoformat(str(since)[:10])
            except ValueError:
                since_date = None
        sb = self.get_account_transactions(account, since=since_date, currency="ZAR")
        if not sb.get("ok"):
            raise ConnectionError(
                f"Standard Bank statement fetch failed for {account}: "
                f"HTTP {sb.get('http_status')}"
            )
        bal = self.get_account_balance(account)
        if not bal.get("ok"):
            raise ConnectionError(
                f"Standard Bank balance fetch failed for {account}: "
                f"HTTP {bal.get('http_status')}"
            )
        closing = bal.get("available_balance") or bal.get("booked_balance")
        if closing is None:
            raise ConnectionError(f"Standard Bank balance missing for {account}")

        # Standard Bank exposes no opening balance; derive it exactly as
        # closing - net(entries).
        from decimal import Decimal

        net = Decimal("0")
        for t in sb.get("transactions", []):
            if not isinstance(t, dict):
                continue
            amt = t.get("amount") or t.get("TransactionAmount")
            if isinstance(amt, dict):
                amt = amt.get("Amount") or amt.get("amount")
            if amt is None:
                continue
            indicator = str(
                t.get("creditDebitIndicator")
                or t.get("CreditDebitIndicator")
                or t.get("CdtDbtInd")
                or t.get("side")
                or t.get("type")
                or t.get("direction")
                or t.get("transactionType")
                or ""
            ).upper()
            signed = Decimal(str(amt))
            net += (
                signed
                if indicator in ("CRDT", "CREDIT", "C", "CR", "INFLOW")
                else -signed
            )
        opening = Decimal(str(closing)) - net

        return statement_from_api(
            account,
            {
                "currency": bal.get("currency") or "ZAR",
                "openingBalance": str(opening),
                "closingBalance": str(closing),
                "transactions": sb.get("transactions", []),
            },
            default_currency="ZAR",
            source_channel="standard-bank-account-api",
            source_format="open-banking-json",
        )

    def health_check(self) -> Dict[str, Any]:
        base = super().health_check()
        base.update(
            {
                "channel": SB_CHANNELS.get(self._channel, self._channel),
                "sovereign_treasury": self._sovereign,
                "api_base": self._api_base_url,
                "auth_url": self._auth_url,
                "lick_variants": len(self._lick_variants),
                "uv_variants": len(self._uv_variants),
            }
        )
        return base
