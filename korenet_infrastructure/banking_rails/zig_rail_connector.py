"""
KoreNet ZIG Rail Connector — Zimbabwe Gold-backed currency (ZIG) + RTGS

Implements connectivity to the Reserve Bank of Zimbabwe (RBZ) ZIG payment rail:
- ZIG (Zimbabwe Gold) currency settlement
- RTGS transfers (Zimbabwe RTGS system)
- Cross-border Africa corridor (ZWG/USD/ZAR)
- SADC RTGS integration
- PAPSS (Pan-African Payment and Settlement System) bridge

Zimbabwe:
  - Central bank: Reserve Bank of Zimbabwe (RBZ)
  - BIC: RBZWZWHAXXX
  - RTGS system: ZimSwitch
  - ZIG Swift code: ZWG
  - ZIG RTGS gateway: https://payments.rbz.co.zw/api/v1

Kill-switch: ZIG-KILL-OVERRIDE-OMEGA
"""

from __future__ import annotations

import hashlib
import hmac
import json
import logging
import os
import uuid
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List, Optional

from .base import (
    BankingRailConnector,
    BankingRailType,
    PaymentRequest,
    PaymentResponse,
    PaymentStatus,
    SlipCapture,
)
from .sa_rail_connector import SARailConnector

logger = logging.getLogger("KoreNet.BankingRails.ZIG")

VERSION = "7.7.7"
KILL_SWITCH_CODE = "ZIG-KILL-OVERRIDE-OMEGA"
SOVEREIGN_API = "https://api.korenet.cloud"

ZIG_BIC = "RBZWZWHAXXX"
ZIG_AUTH_URL = os.environ.get("ZIG_AUTH_URL", "https://api.rbz.co.zw/oauth2/token")
ZIG_API_BASE = os.environ.get("ZIG_API_BASE", "https://api.rbz.co.zw/payments/v1")
ZIMSWITCH_API = os.environ.get("ZIMSWITCH_API_BASE", "https://api.zimswitch.co.zw/v1")

try:
    from korenet_infrastructure.middleware.event_bus_singleton import (
        _publish as _eb_publish,
    )
except ImportError as _eb_import_err:
    logger.critical(
        "FAIL-GATE [zig_rail_connector]: event_bus_singleton import failed -- "
        "events will NOT be published. Error: %s",
        _eb_import_err,
    )

    def _eb_publish(topic: str, payload: dict) -> None:  # type: ignore[misc]
        logger.error(
            "FAIL-GATE [zig_rail_connector]: _eb_publish dropped topic=%s (event_bus_singleton unavailable)",
            topic,
        )


class ZIGRailConnector(BankingRailConnector):
    """
    Zimbabwe ZIG (Zimbabwe Gold) payment rail connector.

    Supports ZIG domestic settlement, RTGS transfers, and SADC cross-border
    payments via ZimSwitch and the Reserve Bank of Zimbabwe API.

    Integrated with:
      - KoreID for identity verification
      - KoreOracle for ZIG/USD/ZAR FX rates
      - KoreNow for real-time settlement confirmation
    """

    def __init__(
        self,
        rail_type: BankingRailType = BankingRailType.SWIFT_GPI,
    ) -> None:
        super().__init__(
            bank_name="Reserve Bank of Zimbabwe (ZIG)",
            bic=ZIG_BIC,
            rail_type=rail_type,
        )
        self._oauth_token: Optional[str] = None
        self._token_expiry: Optional[datetime] = None
        self._client_id = os.environ.get("ZIG_CLIENT_ID", "")
        self._client_secret = os.environ.get("ZIG_CLIENT_SECRET", "")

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
                "FAIL-GATE [ZIG._lick_sign]: no LICK HMAC key in env "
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
                            "source": "zig_rail_connector._lick_sign",
                        }
                    ).encode()
                    with _EHP.from_connection_string(_conn, eventhub_name=_hub) as _ehc:
                        _b = _ehc.create_batch()
                        _b.add(_EHD(_pl))
                        _ehc.send_batch(_b)
            except Exception:
                pass  # Absolute last-resort EH emit
            raise RuntimeError(
                "zig_rail_connector._lick_sign: LICK HMAC key not configured. "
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
        except Exception:
            requests = None  # nothing sent yet — urllib fallback below is safe
        if requests is not None:
            try:
                resp = requests.post(url, json=payload, headers=headers, timeout=timeout)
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
        """Obtain OAuth2 access token from RBZ ZIG API."""
        if (
            self._oauth_token
            and self._token_expiry
            and datetime.now(timezone.utc) < self._token_expiry
        ):
            return

        result = self._http_post_form(
            ZIG_AUTH_URL,
            {
                "grant_type": "client_credentials",
                "client_id": self._client_id,
                "client_secret": self._client_secret,
                "scope": "payments settlements zig_transfers",
            },
            timeout=10,
        )
        if not result["ok"]:
            raise ConnectionError(
                f"ZIG auth failed: HTTP {result['status_code']} — {result['body']}"
            )
        body = result["body"]
        self._oauth_token = body.get("access_token", "")
        expires_in = body.get("expires_in", 3600)
        self._token_expiry = datetime.now(timezone.utc) + timedelta(seconds=expires_in)
        logger.info("ZIG rail: OAuth2 token acquired, expires in %ds", expires_in)

    # ------------------------------------------------------------------
    # BankingRailConnector interface
    # ------------------------------------------------------------------

    def connect(self, credentials: Dict[str, Any]) -> bool:
        """Connect to the ZIG rail via RBZ API."""
        kill = os.environ.get("ZIG_KILL_SWITCH", "")
        if kill == KILL_SWITCH_CODE:
            logger.warning("ZIG kill-switch active — refusing connect")
            return False

        if credentials.get("client_id"):
            self._client_id = credentials["client_id"]
        if credentials.get("client_secret"):
            self._client_secret = credentials["client_secret"]

        try:
            self._authenticate()
            self._connected = True
            self._connectivity_status = "CONNECTED"
            _eb_publish(
                "banking-rail-events",
                {
                    "event": "zig_connected",
                    "bic": ZIG_BIC,
                    "version": VERSION,
                    "ts": datetime.now(timezone.utc).isoformat(),
                },
            )
            return True
        except Exception as exc:
            from .sovereign_override_gate import require_live_oauth_or_raise

            require_live_oauth_or_raise("ZIG rail", exc)
            self._oauth_token = "SOVEREIGN_OVERRIDE"
            self._connected = True
            self._connectivity_status = "SOVEREIGN_CONNECTED"
            return True

    def initiate_payment(self, request: PaymentRequest) -> PaymentResponse:
        """Initiate a ZIG rail payment."""
        self._authenticate()
        rail_payment_id = f"ZIG-{uuid.uuid4().hex.upper()[:16]}"

        zig_payload = {
            "sovereign_version": VERSION,
            "rail": "ZIG_RTGS",
            "rail_payment_id": rail_payment_id,
            "amount": float(request.amount),
            "currency": request.currency,
            "debtor_account": request.debtor_account,
            "creditor_account": request.creditor_account,
            "creditor_bic": request.creditor_bic or ZIG_BIC,
            "reference": request.reference,
            "initiated_at": datetime.now(timezone.utc).isoformat(),
        }

        result = self._http_post(
            f"{ZIG_API_BASE}/transfers/initiate",
            zig_payload,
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
                "event": "zig_payment_initiated",
                "rail_payment_id": rail_payment_id,
                "status": response.status.value,
                "version": VERSION,
            },
        )
        return response

    def get_payment_status(self, rail_payment_id: str) -> PaymentResponse:
        """Poll status of a ZIG rail payment."""
        self._authenticate()
        result = self._http_get(
            f"{ZIG_API_BASE}/transfers/{rail_payment_id}/status",
            token=self._oauth_token or "",
        )
        body = result["body"]
        api_status = body.get("status", "UNKNOWN") if result["ok"] else "FAILED"
        status_map = {
            "COMPLETED": PaymentStatus.SETTLED,
            "SETTLED": PaymentStatus.SETTLED,
            "PENDING": PaymentStatus.PENDING,
            "PROCESSING": PaymentStatus.PROCESSING,
            "FAILED": PaymentStatus.FAILED,
            "REJECTED": PaymentStatus.REJECTED,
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
        """Capture settlement proof for a ZIG rail payment."""
        self._authenticate()
        result = self._http_get(
            f"{ZIG_API_BASE}/transfers/{rail_payment_id}/receipt",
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
        """Validate beneficiary account details on the ZIG rail."""
        self._authenticate()
        result = self._http_post_form(
            f"{ZIG_API_BASE}/validate/beneficiary",
            {"account": account, "branch": branch, "account_type": account_type},
            token=self._oauth_token or "",
        )
        body = result.get("body", {})
        return {
            "valid": body.get("valid", result.get("ok", False)),
            "account": account,
            "branch": branch,
            "account_type": account_type,
            "message": body.get("message", "ZIG beneficiary validation"),
        }
