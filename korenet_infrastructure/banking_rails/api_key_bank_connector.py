"""Shared API-key bank rail connector.

Some bank rails are enabled by a bank-issued API key rather than the generic
``INTL_BANK_API_*`` shared connector settings.  This connector resolves the
bank-specific key, submits the payment payload to the configured bank API, and
fails closed when no live credential or API endpoint is configured.

The class deliberately does not synthesise settlement evidence.  A provider
reference, confirmation number and settlement timestamp are only copied from
fields returned by the bank API.
"""

from __future__ import annotations

import copy
import hashlib
import json
import logging
import os
import uuid
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, Iterable, List, Optional, Sequence, Tuple

from .base import (
    BankingRailType,
    PaymentRequest,
    PaymentResponse,
    PaymentStatus,
    SlipCapture,
)
from .international_connector import InternationalConnector

logger = logging.getLogger("KoreNet.BankingRails.ApiKeyBank")

_ERROR_TOPIC = "korenet-payment-errors"
_RAIL_TOPIC = "banking-rail-events"

_ACCEPTED_PROVIDER_STATUSES = {
    "ACCP": PaymentStatus.ACKNOWLEDGED,
    "ACCEPTED": PaymentStatus.ACKNOWLEDGED,
    "ACSC": PaymentStatus.SETTLED,
    "AUTHORISED": PaymentStatus.AUTHORIZED,
    "AUTHORIZED": PaymentStatus.AUTHORIZED,
    "COMPLETED": PaymentStatus.COMPLETED,
    "CONFIRMED": PaymentStatus.CONFIRMED,
    "CREATED": PaymentStatus.CREATED,
    "DISPATCHED": PaymentStatus.DISPATCHED,
    "PENDING": PaymentStatus.PROCESSING,
    "PDNG": PaymentStatus.PROCESSING,
    "PROCESSING": PaymentStatus.PROCESSING,
    "RCVD": PaymentStatus.ACKNOWLEDGED,
    "SETTLED": PaymentStatus.SETTLED,
    "SETTLING": PaymentStatus.SETTLING,
    "SUBMITTED": PaymentStatus.SUBMITTED,
    "VALIDATING": PaymentStatus.VALIDATING,
}

_REJECTED_PROVIDER_STATUSES = {
    "CANCELLED": PaymentStatus.CANCELLED,
    "CANCELED": PaymentStatus.CANCELLED,
    "FAILED": PaymentStatus.FAILED,
    "REJECTED": PaymentStatus.REJECTED,
    "RJCT": PaymentStatus.REJECTED,
}


def _event_bus_publish(topic: str, payload: Dict[str, Any]) -> bool:
    try:
        from korenet_infrastructure.middleware.event_bus_singleton import _publish

        return bool(_publish(topic, payload))
    except Exception as exc:  # noqa: BLE001 - logging must never drop the rail response
        logger.critical(
            "EVENT-ROUTE-FAILED [ApiKeyBankConnector]: topic=%s error=%s",
            topic,
            exc,
        )
        return False


def _first_present(*values: Any) -> str:
    for value in values:
        if value is None:
            continue
        text = str(value).strip()
        if text:
            return text
    return ""


def _normalise_path(path: str, default: str) -> str:
    candidate = (path or default).strip() or default
    if not candidate.startswith("/"):
        candidate = "/" + candidate
    return candidate.rstrip("/") or "/"


class ApiKeyBankConnector(InternationalConnector):
    """Bank API rail authenticated by a bank-issued API key.

    ``env_prefixes`` defines the bank-specific environment namespace.  The first
    non-empty value wins for each suffix.  For example, prefixes
    ``("BARCLAYS",)`` resolve ``BARCLAYS_API_KEY`` and
    ``BARCLAYS_API_BASE_URL``; prefixes ``("DEUTSCHEBANK", "DEUTSCHE_BANK")``
    accept either naming convention.

    ``BANK_API_KEYS`` JSON (used by the transaction-processor secret bundle) is
    also honoured via ``api_key_slugs``.
    """

    def __init__(
        self,
        *,
        bank_name: str,
        bic: str,
        country: str,
        currency: str,
        rail_type: BankingRailType,
        supported_rails: Sequence[BankingRailType],
        env_prefixes: Sequence[str],
        api_key_slugs: Sequence[str],
        default_api_base_url: str,
        default_payment_path: str,
        default_status_path_template: str = "",
    ) -> None:
        super().__init__(
            bank_name=bank_name,
            bic=bic,
            country=country,
            currency=currency,
            rail_type=rail_type,
        )
        self._supported_rails = list(supported_rails)
        self._env_prefixes = tuple(env_prefixes)
        self._api_key_slugs = tuple(api_key_slugs)
        self._default_api_base_url = default_api_base_url.rstrip("/")
        self._default_payment_path = _normalise_path("", default_payment_path)
        self._default_status_path_template = default_status_path_template.strip()

        self._api_base_url = ""
        self._payment_path = self._default_payment_path
        self._status_path_template = self._default_status_path_template
        self._token_url = ""
        self._oauth_scope = ""
        self._client_id = ""
        self._client_secret = ""
        self._api_key = ""
        self._oauth_token = ""
        self._token_expiry: Optional[datetime] = None
        self._payment_history: Dict[str, PaymentResponse] = {}
        self._slip_archive: Dict[str, SlipCapture] = {}

    def get_supported_rails(self) -> List[BankingRailType]:
        return self._supported_rails

    # ------------------------------------------------------------------
    # Configuration / authentication
    # ------------------------------------------------------------------

    def _env(self, *suffixes: str) -> str:
        for prefix in self._env_prefixes:
            for suffix in suffixes:
                value = os.environ.get(f"{prefix}_{suffix}")
                if value and value.strip():
                    return value.strip()
        return ""

    @staticmethod
    def _parse_key_map(raw: Any) -> Dict[str, str]:
        if not raw:
            return {}
        if isinstance(raw, str):
            try:
                raw = json.loads(raw)
            except json.JSONDecodeError:
                return {}
        if not isinstance(raw, dict):
            return {}
        return {
            str(key).strip().lower().replace("_", "-"): str(value).strip()
            for key, value in raw.items()
            if str(value).strip()
        }

    def _api_key_from_map(self, raw: Any) -> str:
        key_map = self._parse_key_map(raw)
        aliases = {slug.lower().replace("_", "-") for slug in self._api_key_slugs}
        aliases.update({slug.replace("-", "") for slug in aliases})
        for slug in aliases:
            if key_map.get(slug):
                return key_map[slug]
        return ""

    def _resolve_api_key(self, credentials: Dict[str, Any]) -> str:
        slug_env_names = [
            slug.upper().replace("-", "_") + "_API_KEY" for slug in self._api_key_slugs
        ]
        explicit_env = self._env("API_KEY")
        slug_env = _first_present(*(os.environ.get(name) for name in slug_env_names))
        credential_names = [
            slug.lower().replace("-", "_") + "_api_key" for slug in self._api_key_slugs
        ]
        credential_values = [credentials.get(name) for name in credential_names]
        credential_values.extend(
            credentials.get(name) for name in ("bank_api_key", "apiKey", "api_key")
        )
        map_key = _first_present(
            self._api_key_from_map(credentials.get("bank_api_keys")),
            self._api_key_from_map(credentials.get("BANK_API_KEYS")),
            self._api_key_from_map(os.environ.get("BANK_API_KEYS")),
        )
        return _first_present(explicit_env, slug_env, *credential_values, map_key)

    def _resolve_configuration(self, credentials: Dict[str, Any]) -> None:
        self._api_base_url = _first_present(
            credentials.get("api_base_url"),
            credentials.get("base_url"),
            self._env("API_BASE", "API_BASE_URL", "BASE_URL"),
            self._default_api_base_url,
        ).rstrip("/")
        self._payment_path = _normalise_path(
            _first_present(
                credentials.get("payment_path"),
                credentials.get("payments_path"),
                self._env("PAYMENT_PATH", "PAYMENTS_PATH"),
            ),
            self._default_payment_path,
        )
        self._status_path_template = _first_present(
            credentials.get("status_path_template"),
            self._env("STATUS_PATH_TEMPLATE", "STATUS_PATH"),
            self._default_status_path_template,
        )
        self._token_url = _first_present(
            credentials.get("token_url"),
            credentials.get("auth_url"),
            self._env("TOKEN_URL", "AUTH_URL"),
        )
        self._client_id = _first_present(
            self._env("CLIENT_ID"), credentials.get("client_id")
        )
        self._client_secret = _first_present(
            self._env("CLIENT_SECRET"), credentials.get("client_secret")
        )
        self._oauth_scope = _first_present(
            self._env("OAUTH_SCOPE", "SCOPES", "SCOPE"),
            credentials.get("oauth_scope"),
            credentials.get("scopes"),
        )
        self._cert_path = _first_present(
            self._env("CERT_PATH", "CLIENT_CERT_PATH"),
            credentials.get("cert_path"),
        )
        self._cert_key_path = _first_present(
            self._env("CERT_KEY_PATH", "CLIENT_KEY_PATH", "KEY_PATH"),
            credentials.get("cert_key_path"),
            credentials.get("key_path"),
        )
        self._api_key = self._resolve_api_key(credentials)

    def _authenticate(self) -> str:
        form_data = {
            "grant_type": "client_credentials",
            "client_id": self._client_id,
            "client_secret": self._client_secret,
        }
        if self._oauth_scope:
            form_data["scope"] = self._oauth_scope
        result = self._http_post_form(self._token_url, form_data, timeout=10)
        body = result.get("body", {})
        if isinstance(body, str):
            try:
                body = json.loads(body)
            except json.JSONDecodeError:
                body = {"raw": body}
        if result.get("ok") and isinstance(body, dict):
            token = _first_present(
                body.get("access_token"),
                body.get("token"),
                body.get("id_token"),
            )
            if token:
                expires_in = int(body.get("expires_in", 3600) or 3600)
                self._token_expiry = datetime.now(timezone.utc) + timedelta(
                    seconds=expires_in
                )
                self._oauth_token = token
                return token
        raise ConnectionError(
            f"{self._bank_name} OAuth2 authentication failed: "
            f"HTTP {result.get('status_code', 0)}"
        )

    def _event(
        self,
        event_type: str,
        request: Optional[PaymentRequest] = None,
        **extra: Any,
    ) -> Dict[str, Any]:
        timestamp = datetime.now(timezone.utc).isoformat()
        correlation_id = (
            request.uetr
            if request is not None and request.uetr
            else os.environ.get("KORENET_CORRELATION_ID") or str(uuid.uuid4())
        )
        causation_id = (
            request.kore_id
            if request is not None and request.kore_id
            else correlation_id
        )
        event = {
            "event_id": hashlib.sha256(
                f"{event_type}:{self._bic}:{correlation_id}".encode()
            ).hexdigest(),
            "eventType": event_type,
            "source": f"banking-rails-{self._bank_name.lower().replace(' ', '-')}",
            "severity": extra.pop("severity", "INFO"),
            "correlationId": correlation_id,
            "causationId": causation_id,
            "timestamp": timestamp,
            "timestampUtc": timestamp,
            "bank": self._bank_name,
            "bic": self._bic,
        }
        event.update(extra)
        return event

    def _emit(
        self,
        topic: str,
        event_type: str,
        request: Optional[PaymentRequest] = None,
        **extra: Any,
    ) -> bool:
        event = self._event(event_type, request, **extra)
        logger.info(json.dumps(event, default=str))
        return _event_bus_publish(topic, event)

    def connect(self, credentials: Dict[str, Any]) -> bool:
        """Resolve the bank API credential and mark the rail connected.

        No payment or account call is made here.  A configured API key is the
        credential this rail was built for; OAuth is additionally supported
        when a bank token URL and client pair are configured.
        """
        self._resolve_configuration(credentials or {})
        oauth_error = ""

        if self._token_url and self._client_id and self._client_secret:
            try:
                self._authenticate()
            except Exception as exc:  # noqa: BLE001 - API-key auth may still be valid
                oauth_error = f"{type(exc).__name__}: {exc}"
                if not self._api_key:
                    self._connected = False
                    self._connectivity_status = "DISCONNECTED"
                    self._connectivity_error = oauth_error
                    self._emit(
                        _ERROR_TOPIC,
                        "bank_api_rail.connect_failed",
                        severity="HIGH",
                        errorCode="BANK_AUTH_FAILED",
                        error=oauth_error,
                    )
                    raise ConnectionError(
                        f"{self._bank_name} authentication failed: {exc}"
                    ) from exc
                logger.warning(
                    "%s OAuth failed but API-key auth is configured: %s",
                    self._bank_name,
                    exc,
                )

        if not self._api_key and not self._oauth_token:
            credential_names = ", ".join(
                f"{prefix}_API_KEY" for prefix in self._env_prefixes
            )
            self._connected = False
            self._connectivity_status = "DISCONNECTED"
            self._connectivity_error = "API_CREDENTIAL_MISSING"
            self._emit(
                _ERROR_TOPIC,
                "bank_api_rail.connect_failed",
                severity="HIGH",
                errorCode="API_CREDENTIAL_MISSING",
            )
            raise ConnectionError(
                f"{self._bank_name} API credential missing; set {credential_names} "
                "or BANK_API_KEYS for this bank"
            )

        self._connected = True
        self._connectivity_status = (
            "CONNECTED_API_KEY" if self._api_key else "CONNECTED_OAUTH"
        )
        self._connectivity_error = oauth_error or None
        self._emit(
            _RAIL_TOPIC,
            "bank_api_rail.connected",
            authMode="api-key" if self._api_key else "oauth2",
            apiBaseUrlConfigured=bool(self._api_base_url),
            oauthConfigured=bool(self._oauth_token),
            mtlsConfigured=bool(self._resolve_mtls_cert()),
        )
        return True

    def _ensure_token_valid(self) -> None:
        if (
            self._oauth_token
            and self._token_expiry
            and datetime.now(timezone.utc) >= self._token_expiry
            and self._token_url
            and self._client_id
            and self._client_secret
        ):
            self._authenticate()

    def _live_api_configured(self) -> bool:
        return bool(self._api_base_url)

    def _auth_headers(self) -> Dict[str, str]:
        return {"x-api-key": self._api_key} if self._api_key else {}

    # ------------------------------------------------------------------
    # Payment mapping hooks
    # ------------------------------------------------------------------

    def _select_rail(self, request: PaymentRequest) -> BankingRailType:
        if request.rail_type in self._supported_rails:
            return request.rail_type
        return self._rail_type

    def _payment_path_for_rail(self, rail: BankingRailType) -> str:
        return self._payment_path

    def _status_url(self, rail_payment_id: str, rail: BankingRailType) -> str:
        template = self._status_path_template
        if not template:
            template = f"{self._payment_path_for_rail(rail)}/{{payment_id}}"
        if "{payment_id}" not in template:
            template = template.rstrip("/") + "/{payment_id}"
        return self._api_base_url + _normalise_path("", template).format(
            payment_id=rail_payment_id
        )

    def _build_payment_payload(
        self, request: PaymentRequest, rail: BankingRailType
    ) -> Dict[str, Any]:
        return {
            "koreId": request.kore_id,
            "uetr": request.uetr,
            "instructionIdentification": request.idempotency_key or request.uetr,
            "endToEndIdentification": request.uetr or request.payment_reference,
            "rail": rail.value,
            "debtor": {
                "name": request.sender_name,
                "account": request.sender_account,
                "agentBic": request.sender_bic or self._bic,
                "branch": request.sender_branch,
            },
            "creditor": {
                "name": request.beneficiary_name,
                "account": request.beneficiary_account,
                "agentBic": request.beneficiary_bic,
                "branch": request.beneficiary_branch,
            },
            "instructedAmount": {
                "amount": f"{float(request.amount):.2f}",
                "currency": request.currency,
            },
            "remittanceInformation": {
                "reference": request.payment_reference,
                "unstructured": request.remittance_info,
            },
        }

    def _validate_payment_request(
        self, request: PaymentRequest, rail: BankingRailType
    ) -> List[str]:
        errors: List[str] = []
        if not request.kore_id:
            errors.append("Missing Kore ID")
        if not request.uetr:
            errors.append("Missing UETR")
        if request.amount <= 0:
            errors.append(f"Invalid amount: {request.amount}")
        if not request.sender_account:
            errors.append("Missing sender account")
        if not request.beneficiary_account:
            errors.append("Missing beneficiary account")
        if rail not in self._supported_rails:
            errors.append(f"Unsupported rail for {self._bank_name}: {rail.value}")
        return errors

    def _provider_status(self, body: Dict[str, Any]) -> Tuple[PaymentStatus, str]:
        raw_status = _first_present(
            body.get("paymentStatus"),
            body.get("transactionStatus"),
            body.get("status"),
            body.get("payment_status"),
            body.get("transaction_status"),
        )
        status_key = raw_status.upper().replace(" ", "_").replace("-", "_")
        if status_key in _REJECTED_PROVIDER_STATUSES:
            return _REJECTED_PROVIDER_STATUSES[status_key], raw_status
        if status_key in _ACCEPTED_PROVIDER_STATUSES:
            return _ACCEPTED_PROVIDER_STATUSES[status_key], raw_status
        return PaymentStatus.ACKNOWLEDGED, raw_status or "ACCEPTED"

    def _response_identifiers(self, body: Dict[str, Any]) -> Tuple[str, str, str]:
        payment_id = _first_present(
            body.get("paymentId"),
            body.get("payment_id"),
            body.get("domesticPaymentId"),
            body.get("internationalPaymentId"),
            body.get("transactionId"),
            body.get("transaction_id"),
            body.get("resourceId"),
            body.get("resource_id"),
        )
        reference = _first_present(
            body.get("reference"),
            body.get("paymentReference"),
            body.get("transactionReference"),
            body.get("bankReference"),
            body.get("instructionId"),
            body.get("endToEndIdentification"),
        )
        confirmation = _first_present(
            body.get("confirmationNumber"),
            body.get("confirmation_number"),
            body.get("settlementReference"),
            body.get("settlement_reference"),
            body.get("bankConfirmation"),
        )
        return payment_id, reference, confirmation

    @staticmethod
    def _body_as_dict(raw_body: Any) -> Dict[str, Any]:
        if isinstance(raw_body, dict):
            return raw_body
        if isinstance(raw_body, str):
            try:
                parsed = json.loads(raw_body)
            except json.JSONDecodeError:
                return {"raw": raw_body}
            return parsed if isinstance(parsed, dict) else {"items": parsed}
        return {"raw": raw_body}

    def _error_response(
        self,
        request: PaymentRequest,
        rail: BankingRailType,
        *,
        status: PaymentStatus,
        rail_status: str,
        status_message: str,
        error_code: str,
        error_message: str,
        raw_response: Optional[Dict[str, Any]] = None,
    ) -> PaymentResponse:
        self._emit(
            _ERROR_TOPIC,
            "bank_api_rail.payment_rejected",
            request,
            severity="HIGH",
            rail=rail.value,
            railStatus=rail_status,
            errorCode=error_code,
            errorMessage=error_message,
        )
        return PaymentResponse(
            kore_id=request.kore_id,
            uetr=request.uetr,
            status=status,
            rail_status=rail_status,
            status_message=status_message,
            error_code=error_code,
            error_message=error_message,
            rail_type=rail,
            raw_response=raw_response or {},
        )

    # ------------------------------------------------------------------
    # BankingRailConnector contract
    # ------------------------------------------------------------------

    def initiate_payment(self, request: PaymentRequest) -> PaymentResponse:
        request = copy.copy(request)
        request.metadata = dict(request.metadata or {})
        rail = self._select_rail(request)

        errors = self._validate_payment_request(request, rail)
        if errors:
            return self._error_response(
                request,
                rail,
                status=PaymentStatus.REJECTED,
                rail_status="VALIDATION_FAILED",
                status_message=f"Validation errors: {'; '.join(errors)}",
                error_code="VALIDATION_ERROR",
                error_message="; ".join(errors),
            )

        if not self._connected:
            return self._error_response(
                request,
                rail,
                status=PaymentStatus.FAILED,
                rail_status="NOT_CONNECTED",
                status_message=f"{self._bank_name} connector is not connected",
                error_code="NOT_CONNECTED",
                error_message="Connect the rail with a live API credential first",
            )

        if not self._live_api_configured():
            return self._error_response(
                request,
                rail,
                status=PaymentStatus.FAILED,
                rail_status="LIVE_BANK_API_NOT_CONFIGURED",
                status_message=f"{self._bank_name} API base URL is not configured",
                error_code="LIVE_BANK_API_NOT_CONFIGURED",
                error_message="Configure the bank API base URL before dispatch",
            )

        if not self._api_key and not self._oauth_token:
            return self._error_response(
                request,
                rail,
                status=PaymentStatus.FAILED,
                rail_status="API_CREDENTIAL_MISSING",
                status_message=f"{self._bank_name} API credential is not configured",
                error_code="API_CREDENTIAL_MISSING",
                error_message="Configure the bank API key before dispatch",
            )

        try:
            self._ensure_token_valid()
        except Exception as exc:  # noqa: BLE001 - refresh failure is a dispatch blocker
            return self._error_response(
                request,
                rail,
                status=PaymentStatus.FAILED,
                rail_status="BANK_AUTH_REFRESH_FAILED",
                status_message=f"{self._bank_name} OAuth token refresh failed",
                error_code="BANK_AUTH_REFRESH_FAILED",
                error_message=f"{type(exc).__name__}: {exc}",
            )

        payment_path = self._payment_path_for_rail(rail)
        payload = self._build_payment_payload(request, rail)
        api_result = self._http_post(
            self._api_base_url + payment_path,
            payload,
            token=self._oauth_token,
            extra_headers=self._auth_headers(),
        )
        body = self._body_as_dict(api_result.get("body"))

        if not api_result.get("ok"):
            status_code = int(api_result.get("status_code", 0) or 0)
            rejected = 400 <= status_code < 500
            return self._error_response(
                request,
                rail,
                status=PaymentStatus.REJECTED if rejected else PaymentStatus.FAILED,
                rail_status=(
                    "BANK_API_REJECTED" if rejected else "BANK_API_TRANSPORT_ERROR"
                ),
                status_message=f"{self._bank_name} API did not accept the payment",
                error_code=(
                    "BANK_API_REJECTED" if rejected else "BANK_API_TRANSPORT_ERROR"
                ),
                error_message=f"HTTP {status_code}: {json.dumps(body, default=str)[:500]}",
                raw_response={
                    "http_status": status_code,
                    "api_body": body,
                    "bank": self._bank_name,
                    "bic": self._bic,
                    "rail": rail.value,
                },
            )

        provider_status, raw_provider_status = self._provider_status(body)
        if provider_status in {
            PaymentStatus.REJECTED,
            PaymentStatus.FAILED,
            PaymentStatus.CANCELLED,
        }:
            return self._error_response(
                request,
                rail,
                status=provider_status,
                rail_status=raw_provider_status.upper() or "REJECTED",
                status_message=f"{self._bank_name} rejected the payment",
                error_code="BANK_PAYMENT_REJECTED",
                error_message=json.dumps(body, default=str)[:500],
                raw_response={
                    "http_status": api_result.get("status_code", 0),
                    "api_body": body,
                    "bank": self._bank_name,
                    "bic": self._bic,
                    "rail": rail.value,
                },
            )

        payment_id, reference, confirmation = self._response_identifiers(body)
        rail_payment_id = payment_id or request.uetr or request.kore_id
        now = datetime.now(timezone.utc)
        response = PaymentResponse(
            kore_id=request.kore_id,
            uetr=request.uetr,
            rail_payment_id=rail_payment_id,
            rail_reference=reference,
            status=provider_status,
            rail_status=raw_provider_status or provider_status.value,
            status_message=_first_present(
                body.get("statusMessage"),
                body.get("status_message"),
                body.get("message"),
                f"Payment accepted by {self._bank_name} API",
            ),
            rail_type=rail,
            settlement_date=_first_present(
                body.get("settlementDate"), body.get("settlement_date")
            ),
            settlement_reference=_first_present(
                body.get("settlementReference"), body.get("settlement_reference")
            ),
            confirmation_number=confirmation,
            bank_slip_available=bool(confirmation),
            submitted_at=now.isoformat(),
            acknowledged_at=now.isoformat(),
            settled_at=(
                now.isoformat()
                if provider_status
                in {
                    PaymentStatus.SETTLED,
                    PaymentStatus.CONFIRMED,
                    PaymentStatus.COMPLETED,
                }
                else ""
            ),
            fee_amount=float(body.get("feeAmount") or body.get("fee_amount") or 0.0),
            fee_currency=_first_present(
                body.get("feeCurrency"), body.get("fee_currency"), self._currency
            ),
            raw_response={
                "bank": self._bank_name,
                "bic": self._bic,
                "rail": rail.value,
                "api_payment_path": payment_path,
                "http_status": api_result.get("status_code", 0),
                "api_body": body,
            },
        )
        self._payment_history[rail_payment_id] = response
        self._emit(
            _RAIL_TOPIC,
            "bank_api_rail.payment_accepted",
            request,
            rail=rail.value,
            railPaymentId=rail_payment_id,
            providerStatus=raw_provider_status or provider_status.value,
            confirmationProvided=bool(confirmation),
        )
        return response

    def get_payment_status(self, rail_payment_id: str) -> PaymentResponse:
        cached = self._payment_history.get(rail_payment_id)
        rail = cached.rail_type if cached is not None else self._rail_type
        if not self._connected or not self._live_api_configured():
            if cached is not None:
                return cached
            return PaymentResponse(
                status=PaymentStatus.FAILED,
                error_code="STATUS_CHECK_UNAVAILABLE",
                error_message="Bank API status check is not configured",
                rail_type=rail,
            )

        result = self._http_get(
            self._status_url(rail_payment_id, rail),
            token=self._oauth_token,
            extra_headers=self._auth_headers(),
        )
        if not result.get("ok"):
            if cached is not None:
                return cached
            return PaymentResponse(
                status=PaymentStatus.FAILED,
                error_code="BANK_STATUS_CHECK_FAILED",
                error_message=f"HTTP {result.get('status_code', 0)}",
                rail_type=rail,
            )

        body = self._body_as_dict(result.get("body"))
        provider_status, raw_provider_status = self._provider_status(body)
        payment_id, reference, confirmation = self._response_identifiers(body)
        if cached is None:
            cached = PaymentResponse(
                rail_payment_id=payment_id or rail_payment_id,
                rail_reference=reference,
                rail_type=rail,
                confirmation_number=confirmation,
                bank_slip_available=bool(confirmation),
            )
        cached.status = provider_status
        cached.rail_status = raw_provider_status or provider_status.value
        cached.status_message = _first_present(
            body.get("statusMessage"), body.get("status_message"), cached.status_message
        )
        if reference:
            cached.rail_reference = reference
        if confirmation:
            cached.confirmation_number = confirmation
            cached.bank_slip_available = True
        if provider_status in {
            PaymentStatus.SETTLED,
            PaymentStatus.CONFIRMED,
            PaymentStatus.COMPLETED,
        }:
            cached.settled_at = datetime.now(timezone.utc).isoformat()
        cached.raw_response = {
            **(cached.raw_response or {}),
            "status_api_body": body,
            "status_http_status": result.get("status_code", 0),
        }
        self._payment_history[rail_payment_id] = cached
        return cached

    def capture_slip(self, rail_payment_id: str) -> SlipCapture:
        if rail_payment_id in self._slip_archive:
            return self._slip_archive[rail_payment_id]
        payment = self.get_payment_status(rail_payment_id)
        slip = SlipCapture(
            slip_type="BANK_API_CONFIRMATION",
            bank_name=self._bank_name,
            kore_id=payment.kore_id,
            uetr=payment.uetr,
            confirmation_number=payment.confirmation_number,
            reference_number=payment.rail_reference,
            capture_method="API",
            raw_data={
                "bank": self._bank_name,
                "bic": self._bic,
                "payment": payment.to_dict(),
            },
        )
        slip.compute_hash()
        self._slip_archive[rail_payment_id] = slip
        return slip

    def health_check(self) -> Dict[str, Any]:
        base = super().health_check()
        base.update(
            {
                "apiBaseUrlConfigured": bool(self._api_base_url),
                "apiKeyConfigured": bool(self._api_key),
                "oauthConfigured": bool(self._oauth_token),
                "supportedRails": [rail.value for rail in self._supported_rails],
            }
        )
        return base
