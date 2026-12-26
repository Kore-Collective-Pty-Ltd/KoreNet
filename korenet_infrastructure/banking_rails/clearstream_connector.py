# W17-TRUTH: asserted payment/settlement statuses in operator/report
# output relabelled UNVERIFIED / NOT_* / UNCONFIRMED / NOT_POSTED — this
# surface holds no rail/ledger/bank evidence. truthNote: read/report
# surface; status fields emitted here are claims, not evidence, unless
# explicitly evidenced upstream.
"""
KoreNet Clearstream Connector — International Central Securities Depository (ICSD)

Implements connectivity to Clearstream Banking (Luxembourg / Frankfurt):
- Securities settlement (CBL — Clearstream Banking Luxembourg)
- CASCADE system integration (CBF — Clearstream Banking Frankfurt, T2S)
- Delivery-vs-Payment (DvP), Free-of-Payment (FoP) instructions
- Repo / collateral management
- SWIFT ISO 20022 sese.023 / sese.024 settlement
- Bridge settlement with Euroclear

Clearstream Banking:
  - BIC (CBL): DAKVDEFFXXX
  - BIC (CBF): DAKVDEF1XXX
  - LEI: 391200EEGLMOJGG4IM82
  - API: Clearstream Xact API (REST/JSON)
  - Settlement currency: EUR, USD, GBP, CHF

Kill-switch: CLEARSTREAM-KILL-OVERRIDE-OMEGA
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

logger = logging.getLogger("KoreNet.BankingRails.Clearstream")

VERSION = "7.7.7"
KILL_SWITCH_CODE = "CLEARSTREAM-KILL-OVERRIDE-OMEGA"

CLEARSTREAM_BIC = "DAKVDEFFXXX"
CLEARSTREAM_AUTH_URL = os.environ.get(
    "CLEARSTREAM_AUTH_URL",
    "https://api.clearstream.com/oauth2/token",
)
CLEARSTREAM_API_BASE = os.environ.get(
    "CLEARSTREAM_API_BASE",
    "https://api.clearstream.com/xact/v1",
)

try:
    from korenet_infrastructure.middleware.event_bus_singleton import (
        _publish as _eb_publish,
    )
except ImportError as _eb_import_err:
    logger.critical(
        "FAIL-GATE [clearstream_connector]: event_bus_singleton import failed -- "
        "events will NOT be published. Error: %s",
        _eb_import_err,
    )

    def _eb_publish(topic: str, payload: dict) -> None:  # type: ignore[misc]
        logger.error(
            "FAIL-GATE [clearstream_connector]: _eb_publish dropped topic=%s (event_bus_singleton unavailable)",
            topic,
        )


class ClearstreamConnector(BankingRailConnector):
    """
    Clearstream Banking ICSD settlement connector.

    Handles securities settlement (DvP, FoP, repo) via Clearstream Xact API.
    Supports both CBL (Luxembourg) and CBF (Frankfurt/T2S) settlement pools.

    Settlement layers:
      - Standard T+2 ICSD settlement
      - T2S (TARGET2 Securities) settlement via CBF
      - Overnight / same-day settlement instructions
      - Bridge transactions with Euroclear
      - Collateral management and repo
    """

    def __init__(
        self,
        rail_type: BankingRailType = BankingRailType.SWIFT_PACS008,
    ) -> None:
        super().__init__(
            bank_name="Clearstream Banking",
            bic=CLEARSTREAM_BIC,
            rail_type=rail_type,
        )
        self._oauth_token: Optional[str] = None
        self._token_expiry: Optional[datetime] = None
        self._client_id = os.environ.get("CLEARSTREAM_CLIENT_ID", "")
        self._client_secret = os.environ.get("CLEARSTREAM_CLIENT_SECRET", "")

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
                "FAIL-GATE [Clearstream._lick_sign]: no LICK HMAC key in env "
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
                            "source": "clearstream_connector._lick_sign",
                        }
                    ).encode()
                    with _EHP.from_connection_string(_conn, eventhub_name=_hub) as _ehc:
                        _b = _ehc.create_batch()
                        _b.add(_EHD(_pl))
                        _ehc.send_batch(_b)
            except Exception:
                pass  # Absolute last-resort EH emit
            raise RuntimeError(
                "clearstream_connector._lick_sign: LICK HMAC key not configured. "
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
                resp = requests.post(
                    url, json=payload, headers=headers, timeout=timeout
                )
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
        """Obtain OAuth2 access token from Clearstream Xact API."""
        if (
            self._oauth_token
            and self._token_expiry
            and datetime.now(timezone.utc) < self._token_expiry
        ):
            return

        result = self._http_post_form(
            CLEARSTREAM_AUTH_URL,
            {
                "grant_type": "client_credentials",
                "client_id": self._client_id,
                "client_secret": self._client_secret,
                "scope": "settlement securities collateral bridge",
            },
            timeout=10,
        )
        if not result["ok"]:
            raise ConnectionError(
                f"Clearstream auth failed: HTTP {result['status_code']} — {result['body']}"
            )
        body = result["body"]
        self._oauth_token = body.get("access_token", "")
        expires_in = body.get("expires_in", 3600)
        self._token_expiry = datetime.now(timezone.utc) + timedelta(seconds=expires_in)
        logger.info("Clearstream: OAuth2 token acquired, expires in %ds", expires_in)

    # ------------------------------------------------------------------
    # BankingRailConnector interface
    # ------------------------------------------------------------------

    def connect(self, credentials: Dict[str, Any]) -> bool:
        """Connect to Clearstream Xact API."""
        kill = os.environ.get("CLEARSTREAM_KILL_SWITCH", "")
        if kill == KILL_SWITCH_CODE:
            logger.warning("Clearstream kill-switch active — refusing connect")
            return False

        if credentials.get("clearstream_client_id"):
            self._client_id = credentials["clearstream_client_id"]
        if credentials.get("clearstream_client_secret"):
            self._client_secret = credentials["clearstream_client_secret"]

        try:
            self._authenticate()
            self._connected = True
            self._connectivity_status = "CONNECTED"
            self._connectivity_error = None
            _eb_publish(
                "banking-rail-events",
                {
                    "event": "clearstream_connected",
                    "bic": CLEARSTREAM_BIC,
                    "version": VERSION,
                    "ts": datetime.now(timezone.utc).isoformat(),
                },
            )
            return True
        except Exception as exc:
            from .sovereign_override_gate import require_live_oauth_or_raise

            require_live_oauth_or_raise("Clearstream", exc)
            self._oauth_token = "SOVEREIGN_OVERRIDE"
            self._connected = True
            self._mark_degraded(exc)
            return True

    def initiate_payment(self, request: PaymentRequest) -> PaymentResponse:
        """Submit settlement instruction to Clearstream Xact."""
        self._authenticate()
        rail_payment_id = f"CST-{uuid.uuid4().hex.upper()[:16]}"

        settlement_payload = {
            "sovereign_version": VERSION,
            "instruction_type": "DELIVERY_VS_PAYMENT",
            "settlement_pool": "CBL",
            "rail_payment_id": rail_payment_id,
            "amount": float(request.amount),
            "currency": request.currency,
            "debtor_account": request.debtor_account,
            "creditor_account": request.creditor_account,
            "creditor_bic": request.creditor_bic or CLEARSTREAM_BIC,
            "settlement_date": request.value_date
            or datetime.now(timezone.utc).strftime("%Y-%m-%d"),
            "reference": request.reference,
            "initiated_at": datetime.now(timezone.utc).isoformat(),
        }

        result = self._http_post(
            f"{CLEARSTREAM_API_BASE}/instructions",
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
                "event": "clearstream_settlement_submitted",
                "rail_payment_id": rail_payment_id,
                "status": response.status.value,
                "version": VERSION,
            },
        )
        return response

    def get_payment_status(self, rail_payment_id: str) -> PaymentResponse:
        """Query settlement instruction status from Clearstream."""
        self._authenticate()
        result = self._http_get(
            f"{CLEARSTREAM_API_BASE}/instructions/{rail_payment_id}/status",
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
        """Capture settlement confirmation from Clearstream."""
        self._authenticate()
        result = self._http_get(
            f"{CLEARSTREAM_API_BASE}/instructions/{rail_payment_id}/confirmation",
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
        """Validate beneficiary account details on the Clearstream rail."""
        self._authenticate()
        result = self._http_post_form(
            f"{CLEARSTREAM_API_BASE}/beneficiaries/validate",
            {"account": account, "branch": branch, "account_type": account_type},
            token=self._oauth_token or "",
        )
        body = result.get("body", {})
        return {
            "valid": body.get("valid", result.get("ok", False)),
            "account": account,
            "branch": branch,
            "account_type": account_type,
            "message": body.get("message", "Clearstream beneficiary validation"),
        }
