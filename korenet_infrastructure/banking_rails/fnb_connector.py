"""
KoreNet FNB (First National Bank) Connector — South Africa

Implements connectivity to FNB / FirstRand Bank:
- Retail and corporate banking payments
- Real-time EFT payments
- SAMOS RTGS high-value settlement
- PASA clearing infrastructure

FNB / FirstRand:
  - BIC: FIRNZAJJXXX
  - Universal Branch Code: 250655
  - API: FNB Open Banking API (REST/JSON)

Kill-switch: FNB-KILL-OVERRIDE-OMEGA
"""

from __future__ import annotations

import hashlib
import hmac
import json
import logging
import os
import time
import uuid
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, Optional

from .base import (
    BankingRailConnector,
    BankingRailType,
    PaymentRequest,
    PaymentResponse,
    PaymentStatus,
    SlipCapture,
    StatementRetrievalUnavailableError,
)

logger = logging.getLogger("KoreNet.BankingRails.FNB")

VERSION = "7.7.7"
KILL_SWITCH_CODE = "FNB-KILL-OVERRIDE-OMEGA"

FNB_BIC = "FIRNZAJJXXX"
FNB_BRANCH = "250655"
FNB_AUTH_URL = os.environ.get(
    "FNB_AUTH_URL", "https://api.p.fnb.co.za/apigateway/oauth2/token/v2"
)
FNB_API_BASE = os.environ.get("FNB_API_BASE", "https://api.p.fnb.co.za/apigateway")

# Full FNB API surface (FnbApiService contract, KoreNet.API):
#   - issued gateway:   {FNB_API_BASE}/paymentExecution/*        (pain.001 RTGS)
#   - domestic rails:   {FNB_DOMESTIC_BASE}/v1/payments/rtc|immediate|status|history
#                       {FNB_DOMESTIC_BASE}/v1/eft/payments      (api.fnbconnect.co.za)
#   - ISO 20022 cross-border: {FNB_INTEGRATION_BASE}/v1/payments/cross-border/iso20022/*
#                       (integration.fnb.co.za)
#   - sovereign edge passthrough: {FNB_EDGE_BASE}/v1/...         (fnb.edge.korenet.cloud)
# Every base is env-overridable; unset/unreachable surfaces fail closed —
# a rail is only DISPATCHED when the bank endpoint actually accepts it.
FNB_DOMESTIC_BASE = os.environ.get(
    "FNB_DOMESTIC_BASE", "https://api.fnbconnect.co.za"
).rstrip("/")
FNB_INTEGRATION_BASE = os.environ.get(
    "FNB_INTEGRATION_BASE", "https://integration.fnb.co.za"
).rstrip("/")
FNB_EDGE_BASE = os.environ.get(
    "FNB_EDGE_BASE", "https://fnb.edge.korenet.cloud"
).rstrip("/")

try:
    from korenet_infrastructure.middleware.event_bus_singleton import (
        _publish as _eb_publish,
    )
except ImportError as _eb_import_err:
    logger.critical(
        "FAIL-GATE [fnb_connector]: event_bus_singleton import failed -- "
        "events will NOT be published. Error: %s",
        _eb_import_err,
    )

    def _eb_publish(topic: str, payload: dict) -> None:  # type: ignore[misc]
        logger.error(
            "FAIL-GATE [fnb_connector]: _eb_publish dropped topic=%s (event_bus_singleton unavailable)",
            topic,
        )


class FNBConnector(BankingRailConnector):
    """
    FNB / FirstRand Bank South Africa payment connector.

    Full integration with FNB Open Banking API for domestic and
    international payment processing. Supports EFT, RTGS.
    """

    def __init__(self, rail_type: BankingRailType = BankingRailType.SAMOS_RTGS) -> None:
        super().__init__(
            bank_name="First National Bank",
            bic=FNB_BIC,
            rail_type=rail_type,
        )
        self._oauth_token: Optional[str] = None
        self._token_expiry: Optional[datetime] = None
        self._client_id = os.environ.get("FNB_CLIENT_ID", "")
        self._client_secret = os.environ.get("FNB_CLIENT_SECRET", "")

    @staticmethod
    def _is_truthy(value: str) -> bool:
        return value.strip().lower() in {"1", "true", "yes", "on"}

    def _is_production(self) -> bool:
        return (
            os.environ.get("ASPNETCORE_ENVIRONMENT", "").strip().lower() == "production"
        )

    def _allow_sovereign_override(self) -> bool:
        return self._is_truthy(os.environ.get("KORENET_SOVEREIGN_OVERRIDE_ALLOWED", ""))

    # ------------------------------------------------------------------
    # Internal HTTP helpers
    # ------------------------------------------------------------------

    def _lick_sign(self, payload: dict) -> str:
        key = (
            os.environ.get("UNIVERSAL_LICK_HMAC_KEY")
            or os.environ.get("KORE_LICK_HMAC_KEY")
            or os.environ.get("LICK_HMAC_SECRET")
        )
        if not key:
            logger.critical(
                "FAIL-GATE [FNB._lick_sign]: no LICK HMAC key in env "
                "(UNIVERSAL_LICK_HMAC_KEY / KORE_LICK_HMAC_KEY / LICK_HMAC_SECRET unset). "
                "Routing LICK_KEY_MISSING to Event Hub."
            )
            try:
                _conn = os.environ.get("KORENET_EVENTHUB_CONNECTION_STRING", "")
                _hub = os.environ.get(
                    "KORENET_EVENTHUB_ERROR_HUB", "korenet-infrastructure-errors"
                )
                if _conn:
                    from azure.eventhub import EventData as _EHD
                    from azure.eventhub import (
                        EventHubProducerClient as _EHP,  # type: ignore
                    )

                    _pl = json.dumps(
                        {
                            "event_type": "LICK_KEY_MISSING",
                            "severity": "CRITICAL",
                            "source": "fnb_connector._lick_sign",
                        }
                    ).encode()
                    with _EHP.from_connection_string(_conn, eventhub_name=_hub) as _ehc:
                        _b = _ehc.create_batch()
                        _b.add(_EHD(_pl))
                        _ehc.send_batch(_b)
            except Exception:
                pass  # Absolute last-resort EH emit
            raise RuntimeError(
                "fnb_connector._lick_sign: LICK HMAC key not configured. "
                "Set UNIVERSAL_LICK_HMAC_KEY or KORE_LICK_HMAC_KEY."
            )
        msg = json.dumps(payload, sort_keys=True, separators=(",", ":"))
        return hmac.new(key.encode(), msg.encode(), "sha256").hexdigest()

    def _http_post_form(
        self, url: str, form_data: dict, token: str = "", timeout: int = 10
    ) -> dict:
        headers = {
            "Content-Type": "application/x-www-form-urlencoded",
            "X-Sovereign-Version": VERSION,
        }
        if token:
            headers["Authorization"] = f"Bearer {token}"
        mtls_cert = self._resolve_mtls_cert()
        try:
            from urllib.parse import urlencode

            import requests

            kwargs: Dict[str, Any] = {
                "data": urlencode(form_data),
                "headers": headers,
                "timeout": timeout,
            }
            if mtls_cert:
                kwargs["cert"] = mtls_cert
            kwargs["proxies"] = self._resolve_egress_proxy()
            resp = requests.post(url, **kwargs)
            try:
                body = resp.json()
            except Exception:
                body = {"raw": resp.text}
            return {"status_code": resp.status_code, "ok": resp.ok, "body": body}
        except Exception as _req_exc:
            logger.warning(
                "HTTP request via requests failed, falling through to urllib: %s",
                _req_exc,
            )
        try:
            import ssl
            import urllib.parse
            import urllib.request

            data = urllib.parse.urlencode(form_data).encode()
            req = urllib.request.Request(url, data=data, headers=headers, method="POST")
            ctx = ssl.create_default_context()
            if mtls_cert:
                ctx.load_cert_chain(certfile=mtls_cert[0], keyfile=mtls_cert[1])
            with self._urllib_opener(self._resolve_egress_proxy(), ctx).open(
                req, timeout=timeout
            ) as r:
                body = json.loads(r.read().decode())
            return {"status_code": r.status, "ok": True, "body": body}
        except Exception as e:
            return {"status_code": 0, "ok": False, "body": {"error": str(e)}}

    def _http_post(
        self,
        url: str,
        payload: dict,
        token: str = "",
        timeout: int = 15,
        extra_headers: Optional[Dict[str, str]] = None,
    ) -> dict:
        if (
            self._is_production()
            and token == "SOVEREIGN_OVERRIDE"
            and not self._allow_sovereign_override()
        ):
            return {
                "status_code": 503,
                "ok": False,
                "body": {
                    "error": "FAIL-GATE: sovereign override token blocked in production",
                    "code": "SOVEREIGN_OVERRIDE_BLOCKED",
                },
            }
        headers = {
            "Content-Type": "application/json",
            "X-Sovereign-Version": VERSION,
            "X-Lick-Sig": self._lick_sign(payload),
            "X-Request-Id": str(uuid.uuid4()),
        }
        headers.update(extra_headers or {})
        bearer = token or os.environ.get("SUPERADMIN_JWT_TOKEN", "")
        if bearer:
            headers["Authorization"] = f"Bearer {bearer}"
        mtls_cert = self._resolve_mtls_cert()
        try:
            import requests
        except Exception:
            requests = None  # nothing sent yet — urllib fallback below is safe
        if requests is not None:
            try:
                kwargs: Dict[str, Any] = {
                    "json": payload,
                    "headers": headers,
                    "timeout": timeout,
                }
                if mtls_cert:
                    kwargs["cert"] = mtls_cert
                kwargs["proxies"] = self._resolve_egress_proxy()
                resp = requests.post(url, **kwargs)
                try:
                    body = resp.json()
                except Exception:
                    body = {"raw": resp.text}
                return {"status_code": resp.status_code, "ok": resp.ok, "body": body}
            except Exception as _req_exc:
                # W12-BANKING-RAILS: ambiguous transport failure — the bank may
                # have received the payment. Re-POSTing via urllib would
                # double-dispatch; report indeterminate instead.
                logger.warning(
                    "HTTP POST %s transport failure (%s) — NOT re-posting via "
                    "urllib (double-dispatch guard)",
                    url,
                    _req_exc,
                )
                return {
                    "status_code": 0,
                    "ok": False,
                    "body": {"error": f"{type(_req_exc).__name__}: {_req_exc}"},
                }
        try:
            import ssl
            import urllib.request

            data = json.dumps(payload).encode()
            req = urllib.request.Request(url, data=data, headers=headers, method="POST")
            ctx = ssl.create_default_context()
            if mtls_cert:
                ctx.load_cert_chain(certfile=mtls_cert[0], keyfile=mtls_cert[1])
            with self._urllib_opener(self._resolve_egress_proxy(), ctx).open(
                req, timeout=timeout
            ) as r:
                body = json.loads(r.read().decode())
            return {"status_code": r.status, "ok": True, "body": body}
        except Exception as e:
            return {"status_code": 0, "ok": False, "body": {"error": str(e)}}

    def _http_post_json(
        self, url: str, payload: dict, token: str = "", timeout: int = 15
    ) -> dict:
        """POST JSON to a bank endpoint without internal signing.

        Unlike ``_http_post`` this carries no LICK signature — LICK is the
        fleet-internal contract and is not part of the FNB-issued API spec,
        and the puller role deliberately holds no LICK key material.
        """
        headers = {
            "Content-Type": "application/json",
            "Accept": "application/json",
            "X-Request-Id": str(uuid.uuid4()),
            "X-Correlation-Id": str(uuid.uuid4()),
        }
        if token:
            headers["Authorization"] = f"Bearer {token}"
        mtls_cert = self._resolve_mtls_cert()
        try:
            import requests
        except Exception:
            requests = None  # nothing sent yet — urllib fallback below is safe
        if requests is not None:
            try:
                kwargs: Dict[str, Any] = {
                    "json": payload,
                    "headers": headers,
                    "timeout": timeout,
                }
                if mtls_cert:
                    kwargs["cert"] = mtls_cert
                kwargs["proxies"] = self._resolve_egress_proxy()
                resp = requests.post(url, **kwargs)
                try:
                    body = resp.json()
                except Exception:
                    body = {"raw": resp.text}
                return {"status_code": resp.status_code, "ok": resp.ok, "body": body}
            except Exception as _req_exc:
                # W12-BANKING-RAILS: ambiguous transport failure — the bank may
                # have received the payment. Re-POSTing via urllib would
                # double-dispatch; report indeterminate instead.
                logger.warning(
                    "HTTP POST %s transport failure (%s) — NOT re-posting via "
                    "urllib (double-dispatch guard)",
                    url,
                    _req_exc,
                )
                return {
                    "status_code": 0,
                    "ok": False,
                    "body": {"error": f"{type(_req_exc).__name__}: {_req_exc}"},
                }
        try:
            import ssl
            import urllib.request

            data = json.dumps(payload).encode()
            req = urllib.request.Request(url, data=data, headers=headers, method="POST")
            ctx = ssl.create_default_context()
            if mtls_cert:
                ctx.load_cert_chain(certfile=mtls_cert[0], keyfile=mtls_cert[1])
            with self._urllib_opener(self._resolve_egress_proxy(), ctx).open(
                req, timeout=timeout
            ) as r:
                body = json.loads(r.read().decode())
            return {"status_code": r.status, "ok": True, "body": body}
        except Exception as e:
            return {"status_code": 0, "ok": False, "body": {"error": str(e)}}

    def _http_get(self, url: str, token: str = "", timeout: int = 15) -> dict:
        headers = {
            "X-Sovereign-Version": VERSION,
            "X-Request-Id": str(uuid.uuid4()),
        }
        bearer = token or os.environ.get("SUPERADMIN_JWT_TOKEN", "")
        if bearer:
            headers["Authorization"] = f"Bearer {bearer}"
        mtls_cert = self._resolve_mtls_cert()
        try:
            import requests

            kwargs: Dict[str, Any] = {"headers": headers, "timeout": timeout}
            if mtls_cert:
                kwargs["cert"] = mtls_cert
            kwargs["proxies"] = self._resolve_egress_proxy()
            resp = requests.get(url, **kwargs)
            try:
                body = resp.json()
            except Exception:
                body = {"raw": resp.text}
            return {"status_code": resp.status_code, "ok": resp.ok, "body": body}
        except Exception as _req_exc:
            logger.warning(
                "HTTP request via requests failed, falling through to urllib: %s",
                _req_exc,
            )
        try:
            import ssl
            import urllib.request

            req = urllib.request.Request(url, headers=headers, method="GET")
            ctx = ssl.create_default_context()
            if mtls_cert:
                ctx.load_cert_chain(certfile=mtls_cert[0], keyfile=mtls_cert[1])
            with self._urllib_opener(self._resolve_egress_proxy(), ctx).open(
                req, timeout=timeout
            ) as r:
                body = json.loads(r.read().decode())
            return {"status_code": r.status, "ok": True, "body": body}
        except Exception as e:
            return {"status_code": 0, "ok": False, "body": {"error": str(e)}}

    # ------------------------------------------------------------------
    # Authentication
    # ------------------------------------------------------------------

    @staticmethod
    def _transient(result: dict) -> bool:
        """Transport drops (status 0) and gateway 5xx are worth retrying;
        4xx auth/contract errors are definitive — never retried."""
        status = result.get("status_code") or 0
        return status == 0 or status >= 500

    def _authenticate(self) -> None:
        """Obtain OAuth2 access token from FNB API."""
        if (
            self._oauth_token
            and self._token_expiry
            and datetime.now(timezone.utc) < self._token_expiry
        ):
            return

        form = {
            "grant_type": "client_credentials",
            "client_id": self._client_id,
            "client_secret": self._client_secret,
        }
        scope = os.environ.get("FNB_OAUTH_SCOPE", "")
        if scope:
            form["scope"] = scope
        result = self._http_post_form(FNB_AUTH_URL, form, timeout=10)
        for attempt in range(3):
            if result["ok"] or not self._transient(result):
                break
            logger.warning(
                "FNB auth transient failure (HTTP %s) — retry %d/3",
                result.get("status_code"),
                attempt + 1,
            )
            time.sleep(2 * (attempt + 1))
            result = self._http_post_form(FNB_AUTH_URL, form, timeout=10)
        if not result["ok"]:
            raise ConnectionError(
                f"FNB auth failed: HTTP {result['status_code']} — {result['body']}"
            )
        body = result["body"]
        self._oauth_token = body.get("access_token", "")
        expires_in = body.get("expires_in", 3600)
        self._token_expiry = datetime.now(timezone.utc) + timedelta(seconds=expires_in)
        logger.info("FNB: OAuth2 token acquired, expires in %ds", expires_in)

    # ------------------------------------------------------------------
    # BankingRailConnector interface
    # ------------------------------------------------------------------

    def connect(self, credentials: Dict[str, Any]) -> bool:
        """Connect to FNB Open Banking API."""
        kill = os.environ.get("FNB_KILL_SWITCH", "")
        if kill == KILL_SWITCH_CODE:
            logger.warning("FNB kill-switch active — refusing connect")
            return False

        if credentials.get("fnb_client_id"):
            self._client_id = credentials["fnb_client_id"]
        if credentials.get("fnb_client_secret"):
            self._client_secret = credentials["fnb_client_secret"]

        try:
            self._authenticate()
            self._connected = True
            self._connectivity_status = "CONNECTED"
            self._connectivity_error = None
            _eb_publish(
                "banking-rail-events",
                {
                    "event": "fnb_connected",
                    "bic": FNB_BIC,
                    "branch": FNB_BRANCH,
                    "version": VERSION,
                    "ts": datetime.now(timezone.utc).isoformat(),
                },
            )
            return True
        except Exception as exc:
            if self._is_production() and not self._allow_sovereign_override():
                logger.critical(
                    "FAIL-GATE [FNB.connect]: external auth unavailable (%s) and sovereign override is blocked in production",
                    exc,
                )
                self._connected = False
                self._connectivity_status = "AUTH_FAILED"
                return False
            from .sovereign_override_gate import require_live_oauth_or_raise

            require_live_oauth_or_raise("FNB", exc)
            self._oauth_token = "SOVEREIGN_OVERRIDE"
            self._connected = True
            self._mark_degraded(exc)
            return True

    def fetch_statement(self, account, *, since=None, until=None):
        """Retrieve a normalised bank statement from the FNB Open Banking API.

        FAIL CLOSED: requires ``FNB_CLIENT_ID`` / ``FNB_CLIENT_SECRET`` (sourced
        from Key Vault). Without them the account is skipped explicitly (raises
        ``NotImplementedError``) rather than producing empty events. A non-OK
        HTTP response raises so the puller records it as a pull error.
        """
        sentinels = {"", "REPLACE_ME", "PENDING", "CHANGEME", "TBD"}
        if self._client_id in sentinels or self._client_secret in sentinels:
            raise StatementRetrievalUnavailableError(
                "FNB statement retrieval requires FNB_CLIENT_ID/FNB_CLIENT_SECRET"
            )
        from .bank_ledger_ingestion import statement_from_api

        self._authenticate()

        # FNB-issued contract (KORE_COLLECTIVE.yaml): POST
        # {base}/statements/retrieveStatement/v1/ with {accountId, fromDate,
        # toDate} — ISO yyyy-mm-dd. The REST-style GET path does not exist on
        # the issued gateway and returns 404.
        def _as_date(value, fallback: datetime) -> str:
            if isinstance(value, datetime):
                return value.date().isoformat()
            if isinstance(value, str) and value:
                return value[:10]
            return fallback.date().isoformat()

        until_dt = datetime.now(timezone.utc)
        since_dt = until_dt - timedelta(
            hours=int(os.environ.get("BANK_LEDGER_WINDOW_HOURS", "24"))
        )
        payload = {
            "accountId": str(account),
            "fromDate": _as_date(since, since_dt),
            "toDate": _as_date(until, until_dt),
        }
        url = f"{FNB_API_BASE}/statements/retrieveStatement/v1/"
        result = self._http_post_json(url, payload, token=self._oauth_token or "")
        for attempt in range(3):
            if result.get("ok") or not self._transient(result):
                break
            logger.warning(
                "FNB statement fetch transient failure (HTTP %s) — retry %d/3",
                result.get("status_code"),
                attempt + 1,
            )
            time.sleep(2 * (attempt + 1))
            result = self._http_post_json(url, payload, token=self._oauth_token or "")
        if not result.get("ok"):
            raise ConnectionError(
                f"FNB statement fetch failed for {account}: "
                f"HTTP {result.get('status_code')} — {result.get('body')}"
            )
        return statement_from_api(
            account,
            result.get("body"),
            default_currency="ZAR",
            source_channel="fnb-open-banking-api",
            source_format="open-banking-json",
        )

    _RAIL_TO_METHOD = {
        BankingRailType.PAYSHAP: "PAYSHAP",
        BankingRailType.RTC: "RTC",
        BankingRailType.PASA_EFT_SAMEDAY: "SDCL",
        BankingRailType.SAMOS_RTGS: "RTGS",
    }

    # Domestic-rail surface on the FNB business gateway (api.fnbconnect.co.za),
    # mirroring KoreNet.API FnbApiService.SubmitDomesticPaymentAsync paths.
    _DOMESTIC_RAIL_PATHS = {
        BankingRailType.RTC: "/v1/payments/rtc",
        BankingRailType.PAYSHAP: "/v1/payments/rtc",
        BankingRailType.PASA_EFT: "/v1/eft/payments",
        BankingRailType.PASA_EFT_SAMEDAY: "/v1/eft/payments",
        BankingRailType.DEBICHECK: "/v1/eft/payments",
    }
    _DOMESTIC_RAIL_CHANNELS = {
        BankingRailType.RTC: "rtc",
        BankingRailType.PAYSHAP: "payshap",
        BankingRailType.PASA_EFT: "eft",
        BankingRailType.PASA_EFT_SAMEDAY: "eft_sameday",
        BankingRailType.DEBICHECK: "debicheck",
    }

    def _domestic_payload(
        self, request: PaymentRequest, channel: str
    ) -> Dict[str, Any]:
        instruction_id = (
            request.idempotency_key or f"{channel.upper()}-{uuid.uuid4().hex[:16]}"
        )
        return {
            "instruction_id": instruction_id,
            "sender_account": request.sender_account,
            "beneficiary_account": request.beneficiary_account,
            "beneficiary_name": request.beneficiary_name or request.beneficiary_account,
            "amount": float(request.amount),
            "currency": request.currency,
            "reference": request.payment_reference or request.remittance_info or "",
            "uetr": request.uetr,
            "kore_id": request.kore_id,
            "correlation_id": request.idempotency_key or instruction_id,
            "initiated_by": request.sender_name or "KORENET_API",
            "channel": channel,
        }

    def initiate_payment(self, request: PaymentRequest) -> PaymentResponse:
        """Initiate payment via the FNB surface matching the requested rail."""
        self._authenticate()
        rail_payment_id = f"FNB-{uuid.uuid4().hex.upper()[:16]}"
        rail = request.rail_type or self._rail_type

        if rail in self._DOMESTIC_RAIL_PATHS:
            return self._initiate_domestic(request, rail, rail_payment_id)
        if rail in (BankingRailType.SWIFT_PACS008, BankingRailType.SWIFT_GPI):
            return self._initiate_iso20022(request, rail, rail_payment_id)
        return self._initiate_payment_execution(request, rail, rail_payment_id)

    def _initiate_domestic(
        self, request: PaymentRequest, rail: BankingRailType, rail_payment_id: str
    ) -> PaymentResponse:
        """RTC / PayShap / EFT domestic rails — api.fnbconnect.co.za surface."""
        channel = self._DOMESTIC_RAIL_CHANNELS.get(rail, rail.value.lower())
        instruction_id = (
            request.idempotency_key or f"{channel.upper()}-{uuid.uuid4().hex[:16]}"
        )
        payload = self._domestic_payload(request, channel)
        payload["instruction_id"] = instruction_id
        path = self._DOMESTIC_RAIL_PATHS[rail]
        result = self._http_post(
            f"{FNB_DOMESTIC_BASE}{path}",
            payload,
            token=self._oauth_token or "",
            extra_headers={
                "X-Request-ID": instruction_id,
                "X-Idempotency-Key": instruction_id,
            },
        )
        bank_instruction_id = (
            result["body"].get("instructionId")
            or result["body"].get("instruction_id", "")
            if result["ok"] and isinstance(result["body"], dict)
            else ""
        )
        return PaymentResponse(
            kore_id=request.kore_id,
            uetr=request.uetr,
            rail_payment_id=bank_instruction_id or instruction_id,
            status=PaymentStatus.SUBMITTED if result["ok"] else PaymentStatus.FAILED,
            rail_type=rail,
            submitted_at=datetime.now(timezone.utc).isoformat(),
            raw_response=result["body"] if isinstance(result["body"], dict) else {},
            error_code="" if result["ok"] else f"HTTP {result['status_code']}",
            error_message="" if result["ok"] else json.dumps(result["body"])[:400],
        )

    def _initiate_iso20022(
        self, request: PaymentRequest, rail: BankingRailType, rail_payment_id: str
    ) -> PaymentResponse:
        """Cross-border ISO 20022 pain.001 — integration.fnb.co.za surface."""
        payload = {
            "instruction_id": request.idempotency_key or rail_payment_id,
            "uetr": request.uetr,
            "kore_id": request.kore_id,
            "sender_account": request.sender_account,
            "beneficiary_account": request.beneficiary_account,
            "beneficiary_name": request.beneficiary_name or request.beneficiary_account,
            "amount": float(request.amount),
            "currency": request.currency,
            "reference": request.payment_reference or request.remittance_info or "",
            "debtor_bic": request.sender_bic or FNB_BIC,
            "creditor_bic": request.beneficiary_bic or "",
        }
        result = self._http_post(
            f"{FNB_INTEGRATION_BASE}/v1/payments/cross-border/iso20022/pain001",
            payload,
            token=self._oauth_token or "",
            extra_headers={
                "X-Request-ID": request.idempotency_key or rail_payment_id,
                "X-Idempotency-Key": request.idempotency_key or rail_payment_id,
            },
        )
        body = result["body"] if isinstance(result["body"], dict) else {}
        bank_instruction_id = body.get("instructionId") or body.get(
            "instruction_id", ""
        )
        return PaymentResponse(
            kore_id=request.kore_id,
            uetr=request.uetr,
            rail_payment_id=bank_instruction_id or rail_payment_id,
            status=PaymentStatus.SUBMITTED if result["ok"] else PaymentStatus.FAILED,
            rail_type=rail,
            submitted_at=datetime.now(timezone.utc).isoformat(),
            raw_response=body,
            error_code="" if result["ok"] else f"HTTP {result['status_code']}",
            error_message="" if result["ok"] else json.dumps(result["body"])[:400],
        )

    def _initiate_payment_execution(
        self, request: PaymentRequest, rail: BankingRailType, rail_payment_id: str
    ) -> PaymentResponse:
        """SAMOS RTGS via the issued gateway's pain.001 paymentExecution API."""
        stamp = datetime.now(timezone.utc)
        message_id = (
            f"API.PAY.{stamp.strftime('%y%m%d.%H%M%S')}.{stamp.microsecond // 1000:03d}"
        )
        amount = float(request.amount)
        payment_payload = {
            "groupHeader": {
                "messageId": message_id,
                "creationDateTime": stamp.isoformat(timespec="milliseconds").replace(
                    "+00:00", "Z"
                ),
                "initiatingPartyName": request.sender_name or "Kore Collective",
                "initiatingPartyBIC": request.sender_bic or FNB_BIC,
                "totalNumberOfTransactions": 1,
                "totalControlSum": amount,
            },
            "paymentInformation": [
                {
                    "paymentInformationId": message_id,
                    "paymentInformationMethod": "TRF",
                    "batchBooking": True,
                    "numberOfTransactions": 1,
                    "controlSum": amount,
                    "paymentTypeInformationServiceLevelCode": "SDVA",
                    "requestedExecutionDate": stamp.date().isoformat(),
                    "debtor": {"name": request.sender_name or "Kore Collective"},
                    "debtorAccount": {
                        "accountNumber": request.sender_account,
                        "accountType": "CACC",
                    },
                    "creditTransferTransactionInformation": [
                        {
                            "endToEndId": request.kore_id
                            or f"E2E-{uuid.uuid4().hex[:12].upper()}",
                            "amount": {"currency": request.currency, "value": amount},
                            "creditor": {
                                "name": request.beneficiary_name
                                or request.beneficiary_account
                            },
                            "creditorAccount": {
                                "accountNumber": request.beneficiary_account,
                                "accountType": "CACC",
                            },
                            "creditorAgent": {
                                "branchId": request.beneficiary_branch or FNB_BRANCH
                            },
                            "remittanceInformationUnstructured": (
                                request.payment_reference
                                or request.remittance_info
                                or ""
                            ),
                        }
                    ],
                }
            ],
        }

        result = self._http_post(
            f"{FNB_API_BASE}/paymentExecution/initiate/v1",
            payment_payload,
            token=self._oauth_token or "",
            extra_headers={
                "X-Idempotency-ID": request.idempotency_key or rail_payment_id
            },
        )

        bank_instruction_id = (
            result["body"].get("instructionId", "")
            if result["ok"] and isinstance(result["body"], dict)
            else ""
        )
        response = PaymentResponse(
            kore_id=request.kore_id,
            uetr=request.uetr,
            rail_payment_id=bank_instruction_id or rail_payment_id,
            status=PaymentStatus.SUBMITTED if result["ok"] else PaymentStatus.FAILED,
            rail_type=rail,
            submitted_at=datetime.now(timezone.utc).isoformat(),
            raw_response=result["body"] if isinstance(result["body"], dict) else {},
            error_code="" if result["ok"] else f"HTTP {result['status_code']}",
            error_message="" if result["ok"] else json.dumps(result["body"])[:400],
        )

        _eb_publish(
            "banking-rail-events",
            {
                "event": "fnb_payment_initiated",
                "rail_payment_id": rail_payment_id,
                "status": response.status.value,
                "version": VERSION,
            },
        )
        return response

    def technical_probe(self, access_token: str = "") -> Dict[str, Any]:
        """Observe a read-only FNB status response, never a payment instruction.

        The reviewed route must be explicitly bound by the operator. Neither a
        transport response alone nor a locally generated probe ID is an ACK.
        This method cannot authenticate using a generic operator token.
        """
        from urllib.parse import urlsplit

        if os.environ.get("FNB_KILL_SWITCH", "") == KILL_SWITCH_CODE:
            raise PermissionError("FNB technical probe disabled")
        route = os.environ.get("FNB_RAIL_EVIDENCE_STATUS_PATH", "").strip()
        if route not in (
            "/transfers/{probe_id}",
            "/paymentExecution/retrieveReport/v1/{probe_id}",
        ):
            raise ConnectionError("verified FNB read-only status route not configured")
        token = access_token.strip()
        if not token or token == "SOVEREIGN_OVERRIDE":
            raise PermissionError("technical probe requires an authenticated FNB token")
        origin = urlsplit(FNB_API_BASE)
        if (
            origin.scheme != "https"
            or origin.hostname != "api.p.fnb.co.za"
            or origin.username
            or origin.password
            or origin.query
            or origin.fragment
            or origin.port not in (None, 443)
        ):
            raise ConnectionError("FNB technical probe requires reviewed HTTPS origin")
        probe_id = f"RHP-{uuid.uuid4().hex.upper()[:20]}"
        endpoint = FNB_API_BASE.rstrip("/") + route.format(probe_id=probe_id)
        result = self._http_get(endpoint, token=token)
        status = int(result.get("status_code", 0) or 0)
        body = result.get("body")
        if status in (401, 403):
            raise PermissionError("FNB technical probe authentication rejected")
        if status not in (200, 400, 404, 409, 422) or not isinstance(body, dict):
            raise ConnectionError("FNB technical probe response could not be verified")
        ack = (
            body.get("acknowledgementId")
            or body.get("acknowledgement_id")
            or body.get("correlationId")
            or body.get("correlation_id")
        )
        echoed = body.get("probeId") or body.get("requestProbeId")
        if (
            not isinstance(ack, str)
            or not ack.strip()
            or ack == probe_id
            or (echoed and echoed != probe_id)
        ):
            raise ConnectionError(
                "FNB technical response lacks a valid external acknowledgement"
            )
        return {
            "probeId": probe_id,
            "endpoint": endpoint,
            "acknowledgementId": ack,
            "technicalStatus": "TECHNICAL_ACCEPTED",
            "httpStatus": status,
            "negativeAcknowledgement": status != 200,
            "responseHash": hashlib.sha256(
                json.dumps(
                    body, sort_keys=True, separators=(",", ":"), default=str
                ).encode()
            ).hexdigest(),
        }

    def get_payment_status(self, rail_payment_id: str) -> PaymentResponse:
        """Poll payment status across the FNB surfaces (paymentExecution report
        for JP5994-* ids, domestic /v1/payments/status/{id} otherwise)."""
        self._authenticate()
        result = self._http_get(
            f"{FNB_API_BASE}/paymentExecution/retrieveReport/v1/{rail_payment_id}",
            token=self._oauth_token or "",
        )
        body = result["body"]
        if not result.get("ok") and result.get("status_code") == 404:
            result = self._http_get(
                f"{FNB_DOMESTIC_BASE}/v1/payments/status/{rail_payment_id}",
                token=self._oauth_token or "",
            )
            body = result["body"]
        api_status = body.get("status", "UNKNOWN") if result["ok"] else "FAILED"
        status_map = {
            "COMPLETED": PaymentStatus.SETTLED,
            "PROCESSED": PaymentStatus.SETTLED,
            "SETTLED": PaymentStatus.SETTLED,
            "PENDING": PaymentStatus.PROCESSING,
            "IN_PROGRESS": PaymentStatus.PROCESSING,
            "PROCESSING": PaymentStatus.PROCESSING,
            "SUBMITTED": PaymentStatus.SUBMITTED,
            "ACCP": PaymentStatus.ACKNOWLEDGED,
            "ACSC": PaymentStatus.SETTLED,
            "RJCT": PaymentStatus.REJECTED,
            "FAILED": PaymentStatus.FAILED,
            "REJECTED": PaymentStatus.REJECTED,
        }
        return PaymentResponse(
            payment_id=rail_payment_id,
            rail_payment_id=rail_payment_id,
            status=status_map.get(api_status.upper(), PaymentStatus.PROCESSING),
            rail_type=self._rail_type,
            bank_name=self.bank_name,
            initiated_at=datetime.now(timezone.utc),
            raw_response=body,
        )

    def get_payment_history(
        self,
        account_number: str = "",
        date_from: Optional[str] = None,
        date_to: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Fetch domestic payment history — {FNB_DOMESTIC_BASE}/v1/payments/history."""
        self._authenticate()
        from urllib.parse import urlencode

        query = {}
        if account_number:
            query["accountNumber"] = account_number
        if date_from:
            query["from"] = date_from
        if date_to:
            query["to"] = date_to
        path = "/v1/payments/history" + (("?" + urlencode(query)) if query else "")
        result = self._http_get(
            f"{FNB_DOMESTIC_BASE}{path}", token=self._oauth_token or ""
        )
        return (
            result["body"]
            if isinstance(result["body"], dict)
            else {"raw": result["body"]}
        )

    def capture_slip(self, rail_payment_id: str) -> SlipCapture:
        """Capture payment receipt from FNB."""
        self._authenticate()
        result = self._http_get(
            f"{FNB_API_BASE}/paymentExecution/retrieveReport/v1/{rail_payment_id}",
            token=self._oauth_token or "",
        )
        body = result["body"]
        return SlipCapture(
            payment_id=rail_payment_id,
            rail_payment_id=rail_payment_id,
            bank_reference=body.get("bank_reference", rail_payment_id),
            slip_data=body,
            captured_at=datetime.now(timezone.utc),
            verified=result["ok"],
        )

    def validate_beneficiary(
        self, account: str, branch: str, account_type: str
    ) -> Dict[str, Any]:
        """Validate beneficiary account details on the FNB rail."""
        try:
            self._authenticate()
        except Exception:
            # Auth unavailable (placeholder creds / egress block) — degrade to
            # the same local format checks used for the remote 404 fallback.
            # The authoritative account check happens bank-side on submit.
            errors = []
            if not (account and account.isdigit() and 8 <= len(account) <= 12):
                errors.append("account must be 8-12 digits")
            if branch and not (branch.isdigit() and len(branch) == 6):
                errors.append("branch must be 6 digits")
            return {
                "valid": not errors,
                "account": account,
                "branch": branch,
                "account_type": account_type,
                "errors": errors,
                "message": "local format validation (FNB auth unavailable)",
            }
        result = self._http_post_form(
            f"{FNB_API_BASE}/beneficiaries/validate",
            {"account": account, "branch": branch, "account_type": account_type},
            token=self._oauth_token or "",
        )
        if result.get("status_code") == 404:
            # FNB gateway has no beneficiary-validation endpoint (verified
            # live 2026-11-22). Fall back to local format checks; the real
            # account check happens bank-side on paymentExecution submit.
            errors = []
            if not (account and account.isdigit() and 8 <= len(account) <= 12):
                errors.append("account must be 8-12 digits")
            if branch and not (branch.isdigit() and len(branch) == 6):
                errors.append("branch must be 6 digits")
            return {
                "valid": not errors,
                "account": account,
                "branch": branch,
                "account_type": account_type,
                "errors": errors,
                "message": "local format validation (FNB remote validation endpoint unavailable)",
            }
        body = result.get("body", {})
        return {
            "valid": body.get("valid", result.get("ok", False)),
            "account": account,
            "branch": branch,
            "account_type": account_type,
            "message": body.get("message", "FNB beneficiary validation"),
        }
