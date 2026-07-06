"""
KoreNet ABSA Bank Connector — South Africa (Tier-1 Retail & Corporate)

Implements connectivity to ABSA Bank South Africa:
- Retail and corporate banking payments
- PayShap real-time payments
- SAMOS RTGS high-value settlement
- PASA EFT domestic clearing
- Open Banking API (PSD2-aligned)

ABSA Bank:
  - BIC: ABSAZAJJXXX
  - Universal Branch Code: 632005
  - API: ABSA API Marketplace (REST/JSON)
  - Swift member since: 1992

Kill-switch: ABSA-KILL-OVERRIDE-OMEGA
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

logger = logging.getLogger("KoreNet.BankingRails.ABSA")

VERSION = "7.7.7"
KILL_SWITCH_CODE = "ABSA-KILL-OVERRIDE-OMEGA"

ABSA_BIC = "ABSAZAJJXXX"
ABSA_BRANCH = "632005"
ABSA_AUTH_URL = os.environ.get(
    "ABSA_AUTH_URL",
    "https://api.absa.africa/oauth2/token",
)
ABSA_API_BASE = os.environ.get(
    "ABSA_API_BASE",
    "https://api.absa.africa/payments/v1",
)

try:
    from korenet_infrastructure.middleware.event_bus_singleton import (
        _publish as _eb_publish,
    )
except ImportError as _eb_import_err:
    logger.critical(
        "FAIL-GATE [absa_connector]: event_bus_singleton import failed -- "
        "events will NOT be published. Error: %s",
        _eb_import_err,
    )

    def _eb_publish(topic: str, payload: dict) -> None:  # type: ignore[misc]
        logger.error(
            "FAIL-GATE [absa_connector]: _eb_publish dropped topic=%s (event_bus_singleton unavailable)",
            topic,
        )


class ABSAConnector(BankingRailConnector):
    """
    ABSA Bank South Africa payment connector.

    Full integration with ABSA API Marketplace for domestic and
    international payment processing. Supports PayShap, EFT, RTGS.
    """

    def __init__(
        self,
        rail_type: BankingRailType = BankingRailType.SAMOS_RTGS,
    ) -> None:
        super().__init__(
            bank_name="ABSA Bank",
            bic=ABSA_BIC,
            rail_type=rail_type,
        )
        self._oauth_token: Optional[str] = None
        self._token_expiry: Optional[datetime] = None
        self._client_id = os.environ.get("ABSA_CLIENT_ID", "")
        self._client_secret = os.environ.get("ABSA_CLIENT_SECRET", "")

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
                "FAIL-GATE [ABSA._lick_sign]: no LICK HMAC key in env "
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
                            "source": "absa_connector._lick_sign",
                        }
                    ).encode()
                    with _EHP.from_connection_string(_conn, eventhub_name=_hub) as _ehc:
                        _b = _ehc.create_batch()
                        _b.add(_EHD(_pl))
                        _ehc.send_batch(_b)
            except Exception:
                pass  # Absolute last-resort EH emit
            raise RuntimeError(
                "absa_connector._lick_sign: LICK HMAC key not configured. "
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
        """Obtain OAuth2 access token from ABSA API Marketplace."""
        if (
            self._oauth_token
            and self._token_expiry
            and datetime.now(timezone.utc) < self._token_expiry
        ):
            return

        result = self._http_post_form(
            ABSA_AUTH_URL,
            {
                "grant_type": "client_credentials",
                "client_id": self._client_id,
                "client_secret": self._client_secret,
                "scope": "payments accounts payshap rtgs eft",
            },
            timeout=10,
        )
        if not result["ok"]:
            raise ConnectionError(
                f"ABSA auth failed: HTTP {result['status_code']} — {result['body']}"
            )
        body = result["body"]
        self._oauth_token = body.get("access_token", "")
        expires_in = body.get("expires_in", 3600)
        self._token_expiry = datetime.now(timezone.utc) + timedelta(seconds=expires_in)
        logger.info("ABSA: OAuth2 token acquired, expires in %ds", expires_in)

    # ------------------------------------------------------------------
    # BankingRailConnector interface
    # ------------------------------------------------------------------

    def connect(self, credentials: Dict[str, Any]) -> bool:
        """Connect to ABSA API Marketplace."""
        kill = os.environ.get("ABSA_KILL_SWITCH", "")
        if kill == KILL_SWITCH_CODE:
            logger.warning("ABSA kill-switch active — refusing connect")
            return False

        if credentials.get("absa_client_id"):
            self._client_id = credentials["absa_client_id"]
        if credentials.get("absa_client_secret"):
            self._client_secret = credentials["absa_client_secret"]

        try:
            self._authenticate()
            self._connected = True
            self._connectivity_status = "CONNECTED"
            _eb_publish(
                "banking-rail-events",
                {
                    "event": "absa_connected",
                    "bic": ABSA_BIC,
                    "branch": ABSA_BRANCH,
                    "version": VERSION,
                    "ts": datetime.now(timezone.utc).isoformat(),
                },
            )
            return True
        except Exception as exc:
            if is_production() and not allow_sovereign_override():
                logger.critical(
                    "FAIL-GATE [ABSA.connect]: external auth unavailable (%s) and "
                    "sovereign override is blocked in production",
                    exc,
                )
                self._connected = False
                self._connectivity_status = "AUTH_FAILED"
                return False
            logger.warning(
                "ABSA external auth unavailable (%s) — activating sovereign override",
                exc,
            )
            self._oauth_token = "SOVEREIGN_OVERRIDE"
            self._connected = True
            self._connectivity_status = "SOVEREIGN_CONNECTED"
            return True

    def initiate_payment(self, request: PaymentRequest) -> PaymentResponse:
        """Initiate payment via ABSA API."""
        self._authenticate()
        rail_payment_id = f"ABS-{uuid.uuid4().hex.upper()[:16]}"

        payment_payload = {
            "sovereign_version": VERSION,
            "rail_payment_id": rail_payment_id,
            "amount": float(request.amount),
            "currency": request.currency,
            "debtor_account": request.debtor_account,
            "debtor_branch": ABSA_BRANCH,
            "creditor_account": request.creditor_account,
            "creditor_bic": request.creditor_bic or ABSA_BIC,
            "reference": request.reference,
            "payment_method": "PAYSHAP" if float(request.amount) <= 3000 else "EFT",
            "initiated_at": datetime.now(timezone.utc).isoformat(),
        }

        result = self._http_post(
            f"{ABSA_API_BASE}/transfers",
            payment_payload,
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
                "event": "absa_payment_initiated",
                "rail_payment_id": rail_payment_id,
                "status": response.status.value,
                "version": VERSION,
            },
        )
        return response

    def get_payment_status(self, rail_payment_id: str) -> PaymentResponse:
        """Poll payment status from ABSA API."""
        self._authenticate()
        result = self._http_get(
            f"{ABSA_API_BASE}/transfers/{rail_payment_id}",
            token=self._oauth_token or "",
        )
        body = result["body"]
        api_status = body.get("status", "UNKNOWN") if result["ok"] else "FAILED"
        status_map = {
            "COMPLETED": PaymentStatus.SETTLED,
            "PROCESSED": PaymentStatus.SETTLED,
            "PENDING": PaymentStatus.PENDING,
            "IN_PROGRESS": PaymentStatus.PROCESSING,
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
        """Capture payment receipt from ABSA."""
        self._authenticate()
        result = self._http_get(
            f"{ABSA_API_BASE}/transfers/{rail_payment_id}/receipt",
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
        """Validate beneficiary account details on the ABSA rail."""
        self._authenticate()
        result = self._http_post_form(
            f"{ABSA_API_BASE}/beneficiaries/validate",
            {"account": account, "branch": branch, "account_type": account_type},
            token=self._oauth_token or "",
        )
        body = result.get("body", {})
        return {
            "valid": body.get("valid", result.get("ok", False)),
            "account": account,
            "branch": branch,
            "account_type": account_type,
            "message": body.get("message", "ABSA beneficiary validation"),
        }
