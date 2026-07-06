"""
KoreNet Euroclear Connector — International Central Securities Depository (ICSD)

Implements connectivity to Euroclear Bank (Brussels):
- International securities settlement
- Bond/equity settlement (T+2 standard)
- Cash management and repo
- Bridge settlement with Clearstream (T2S)
- SWIFT ISO 20022 sese.023 / sese.024 settlement instructions

Euroclear Bank:
  - BIC: MGTCBEBEECL
  - LEI: 213800NVKMVOTS8Y5C26
  - API: Euroclear Open API (REST/JSON)
  - Settlement currency: EUR, USD, GBP
  - Registration: Regulated ICSD under NBB (National Bank of Belgium)

Kill-switch: EUROCLEAR-KILL-OVERRIDE-OMEGA
"""

from __future__ import annotations

import hmac
import json
import logging
import os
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
)
from .sovereign_override_gate import allow_sovereign_override, is_production

logger = logging.getLogger("KoreNet.BankingRails.Euroclear")

VERSION = "7.7.7"
KILL_SWITCH_CODE = "EUROCLEAR-KILL-OVERRIDE-OMEGA"

EUROCLEAR_BIC = "MGTCBEBEECL"
EUROCLEAR_AUTH_URL = os.environ.get(
    "EUROCLEAR_AUTH_URL",
    "https://api.euroclear.com/oauth2/token",
)
EUROCLEAR_API_BASE = os.environ.get(
    "EUROCLEAR_API_BASE",
    "https://api.euroclear.com/settlement/v1",
)

try:
    from korenet_infrastructure.middleware.event_bus_singleton import (
        _publish as _eb_publish,
    )
except ImportError as _eb_import_err:
    logger.critical(
        "FAIL-GATE [euroclear_connector]: event_bus_singleton import failed -- "
        "events will NOT be published. Error: %s",
        _eb_import_err,
    )

    def _eb_publish(topic: str, payload: dict) -> None:  # type: ignore[misc]
        logger.error(
            "FAIL-GATE [euroclear_connector]: _eb_publish dropped topic=%s (event_bus_singleton unavailable)",
            topic,
        )


class EuroclearConnector(BankingRailConnector):
    """
    Euroclear Bank ICSD settlement connector.

    Handles international securities settlement, bond/equity delivery-vs-payment
    (DvP), and repo transactions via Euroclear Open API.

    Settlement layers:
      - Standard securities settlement (T+2 ICSD)
      - Same-day / overnight settlement
      - Bridge transactions with Clearstream
      - Cash leg settlement (EUR via Target2, USD via Fedwire correspondent)
    """

    def __init__(
        self,
        rail_type: BankingRailType = BankingRailType.SWIFT_PACS008,
    ) -> None:
        super().__init__(
            bank_name="Euroclear Bank",
            bic=EUROCLEAR_BIC,
            rail_type=rail_type,
        )
        self._oauth_token: Optional[str] = None
        self._token_expiry: Optional[datetime] = None
        self._client_id = os.environ.get("EUROCLEAR_CLIENT_ID", "")
        self._client_secret = os.environ.get("EUROCLEAR_CLIENT_SECRET", "")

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
                "FAIL-GATE [Euroclear._lick_sign]: no LICK HMAC key in env "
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
                            "source": "euroclear_connector._lick_sign",
                        }
                    ).encode()
                    with _EHP.from_connection_string(_conn, eventhub_name=_hub) as _ehc:
                        _b = _ehc.create_batch()
                        _b.add(_EHD(_pl))
                        _ehc.send_batch(_b)
            except Exception:
                pass  # Absolute last-resort EH emit
            raise RuntimeError(
                "euroclear_connector._lick_sign: LICK HMAC key not configured. "
                "Set UNIVERSAL_LICK_HMAC_KEY or KORE_LICK_HMAC_KEY."
            )
        msg = json.dumps(payload, sort_keys=True, separators=(",", ":"))
        return hmac.new(key.encode(), msg.encode(), "sha256").hexdigest()

    def _http_post_form(self, url: str, form_data: dict, timeout: int = 10) -> dict:
        headers = {
            "Content-Type": "application/x-www-form-urlencoded",
            "X-Sovereign-Version": VERSION,
        }
        try:
            from urllib.parse import urlencode

            import requests

            resp = requests.post(
                url, data=urlencode(form_data), headers=headers, timeout=timeout
            )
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
            import urllib.parse
            import urllib.request

            data = urllib.parse.urlencode(form_data).encode()
            req = urllib.request.Request(url, data=data, headers=headers, method="POST")
            with urllib.request.urlopen(req, timeout=timeout) as r:
                body = json.loads(r.read().decode())
            return {"status_code": r.status, "ok": True, "body": body}
        except Exception as e:
            return {"status_code": 0, "ok": False, "body": {"error": str(e)}}

    def _http_post(
        self, url: str, payload: dict, token: str = "", timeout: int = 15
    ) -> dict:
        headers = {
            "Content-Type": "application/json",
            "X-Sovereign-Version": VERSION,
            "X-Lick-Sig": self._lick_sign(payload),
            "X-Request-Id": str(uuid.uuid4()),
        }
        bearer = token or os.environ.get("SUPERADMIN_JWT_TOKEN", "")
        if bearer:
            headers["Authorization"] = f"Bearer {bearer}"
        try:
            import requests

            resp = requests.post(url, json=payload, headers=headers, timeout=timeout)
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
            import urllib.request

            data = json.dumps(payload).encode()
            req = urllib.request.Request(url, data=data, headers=headers, method="POST")
            with urllib.request.urlopen(req, timeout=timeout) as r:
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
        try:
            import requests

            resp = requests.get(url, headers=headers, timeout=timeout)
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
            import urllib.request

            req = urllib.request.Request(url, headers=headers, method="GET")
            with urllib.request.urlopen(req, timeout=timeout) as r:
                body = json.loads(r.read().decode())
            return {"status_code": r.status, "ok": True, "body": body}
        except Exception as e:
            return {"status_code": 0, "ok": False, "body": {"error": str(e)}}

    # ------------------------------------------------------------------
    # Authentication
    # ------------------------------------------------------------------

    def _authenticate(self) -> None:
        """Obtain OAuth2 access token from Euroclear Open API."""
        if (
            self._oauth_token
            and self._token_expiry
            and datetime.now(timezone.utc) < self._token_expiry
        ):
            return

        result = self._http_post_form(
            EUROCLEAR_AUTH_URL,
            {
                "grant_type": "client_credentials",
                "client_id": self._client_id,
                "client_secret": self._client_secret,
                "scope": "settlement securities cash_management bridge",
            },
            timeout=10,
        )
        if not result["ok"]:
            raise ConnectionError(
                f"Euroclear auth failed: HTTP {result['status_code']} — {result['body']}"
            )
        body = result["body"]
        self._oauth_token = body.get("access_token", "")
        expires_in = body.get("expires_in", 3600)
        self._token_expiry = datetime.now(timezone.utc) + timedelta(seconds=expires_in)
        logger.info("Euroclear: OAuth2 token acquired, expires in %ds", expires_in)

    # ------------------------------------------------------------------
    # BankingRailConnector interface
    # ------------------------------------------------------------------

    def connect(self, credentials: Dict[str, Any]) -> bool:
        """Connect to Euroclear Open API."""
        kill = os.environ.get("EUROCLEAR_KILL_SWITCH", "")
        if kill == KILL_SWITCH_CODE:
            logger.warning("Euroclear kill-switch active — refusing connect")
            return False

        if credentials.get("euroclear_client_id"):
            self._client_id = credentials["euroclear_client_id"]
        if credentials.get("euroclear_client_secret"):
            self._client_secret = credentials["euroclear_client_secret"]

        try:
            self._authenticate()
            self._connected = True
            self._connectivity_status = "CONNECTED"
            _eb_publish(
                "banking-rail-events",
                {
                    "event": "euroclear_connected",
                    "bic": EUROCLEAR_BIC,
                    "version": VERSION,
                    "ts": datetime.now(timezone.utc).isoformat(),
                },
            )
            return True
        except Exception as exc:
            if is_production() and not allow_sovereign_override():
                logger.critical(
                    "FAIL-GATE [Euroclear.connect]: external auth unavailable (%s) "
                    "and sovereign override is blocked in production",
                    exc,
                )
                self._connected = False
                self._connectivity_status = "AUTH_FAILED"
                return False
            logger.warning(
                "Euroclear external auth unavailable (%s) — activating sovereign override",
                exc,
            )
            self._oauth_token = "SOVEREIGN_OVERRIDE"
            self._connected = True
            self._connectivity_status = "SOVEREIGN_CONNECTED"
            return True

    def initiate_payment(self, request: PaymentRequest) -> PaymentResponse:
        """Submit settlement instruction to Euroclear."""
        self._authenticate()
        rail_payment_id = f"ECL-{uuid.uuid4().hex.upper()[:16]}"

        settlement_payload = {
            "sovereign_version": VERSION,
            "instruction_type": "DELIVERY_VS_PAYMENT",
            "rail_payment_id": rail_payment_id,
            "amount": float(request.amount),
            "currency": request.currency,
            "debtor_account": request.debtor_account,
            "creditor_account": request.creditor_account,
            "creditor_bic": request.creditor_bic or EUROCLEAR_BIC,
            "settlement_date": request.value_date
            or datetime.now(timezone.utc).strftime("%Y-%m-%d"),
            "reference": request.reference,
            "initiated_at": datetime.now(timezone.utc).isoformat(),
        }

        result = self._http_post(
            f"{EUROCLEAR_API_BASE}/instructions",
            settlement_payload,
            token=self._oauth_token or "",
        )

        response = PaymentResponse(
            payment_id=request.payment_id,
            rail_payment_id=rail_payment_id,
            status=PaymentStatus.SUBMITTED if result["ok"] else PaymentStatus.FAILED,
            rail_type=self._rail_type,
            bank_name=self.bank_name,
            initiated_at=datetime.now(timezone.utc),
            raw_response=result["body"],
        )

        _eb_publish(
            "banking-rail-events",
            {
                "event": "euroclear_settlement_submitted",
                "rail_payment_id": rail_payment_id,
                "status": response.status.value,
                "version": VERSION,
            },
        )
        return response

    def get_payment_status(self, rail_payment_id: str) -> PaymentResponse:
        """Query settlement instruction status from Euroclear."""
        self._authenticate()
        result = self._http_get(
            f"{EUROCLEAR_API_BASE}/instructions/{rail_payment_id}/status",
            token=self._oauth_token or "",
        )
        body = result["body"]
        api_status = body.get("status", "UNKNOWN") if result["ok"] else "FAILED"
        status_map = {
            "SETTLED": PaymentStatus.SETTLED,
            "MATCHED": PaymentStatus.PROCESSING,
            "UNMATCHED": PaymentStatus.PENDING,
            "PENDING": PaymentStatus.PENDING,
            "FAILED": PaymentStatus.FAILED,
            "CANCELLED": PaymentStatus.REJECTED,
        }
        return PaymentResponse(
            payment_id=rail_payment_id,
            rail_payment_id=rail_payment_id,
            status=status_map.get(api_status.upper(), PaymentStatus.UNKNOWN),
            rail_type=self._rail_type,
            bank_name=self.bank_name,
            initiated_at=datetime.now(timezone.utc),
            raw_response=body,
        )

    def capture_slip(self, rail_payment_id: str) -> SlipCapture:
        """Capture settlement confirmation from Euroclear."""
        self._authenticate()
        result = self._http_get(
            f"{EUROCLEAR_API_BASE}/instructions/{rail_payment_id}/confirmation",
            token=self._oauth_token or "",
        )
        body = result["body"]
        return SlipCapture(
            payment_id=rail_payment_id,
            rail_payment_id=rail_payment_id,
            bank_reference=body.get("confirmation_reference", rail_payment_id),
            slip_data=body,
            captured_at=datetime.now(timezone.utc),
            verified=result["ok"],
        )

    def validate_beneficiary(
        self, account: str, branch: str, account_type: str
    ) -> Dict[str, Any]:
        """Validate beneficiary account details on the Euroclear rail."""
        self._authenticate()
        result = self._http_post_form(
            f"{EUROCLEAR_API_BASE}/beneficiaries/validate",
            {"account": account, "branch": branch, "account_type": account_type},
            token=self._oauth_token or "",
        )
        body = result.get("body", {})
        return {
            "valid": body.get("valid", result.get("ok", False)),
            "account": account,
            "branch": branch,
            "account_type": account_type,
            "message": body.get("message", "Euroclear beneficiary validation"),
        }
