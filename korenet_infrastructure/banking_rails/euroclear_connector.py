# W17-TRUTH: asserted payment/settlement statuses in operator/report
# output relabelled UNVERIFIED / NOT_* / UNCONFIRMED / NOT_POSTED — this
# surface holds no rail/ledger/bank evidence. truthNote: read/report
# surface; status fields emitted here are claims, not evidence, unless
# explicitly evidenced upstream.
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

import hashlib
import hmac
import json
import logging
import os
import time
from datetime import datetime, timedelta, timezone
from decimal import Decimal, InvalidOperation
from pathlib import Path
from typing import Any, Dict, Optional
from urllib.parse import urlparse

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

# Rejection-event throttle. The orchestrator cycle builds a fresh
# RailDispatcher (and thus a fresh connector) every few minutes, so the
# state must live on the class, not the instance. First rejection emits
# immediately; repeat rejections of the same signature are suppressed and
# counted until the heartbeat interval elapses (default 1h, override via
# EUROCLEAR_ERROR_HEARTBEAT_SECONDS). Fail-closed behaviour is unchanged —
# connect() still returns False on every attempt.
_REJECT_EMIT_HEARTBEAT_SECONDS = float(
    os.environ.get("EUROCLEAR_ERROR_HEARTBEAT_SECONDS", "3600")
)

# Unprovisioned-status heartbeat. When NO Euroclear configuration exists at all
# the rail is intentionally unprovisioned (instruments are registered in the
# KoreNet registry but direct Open API connectivity was never onboarded), so
# connect() must not attempt authentication and must not emit a HIGH error.
# Instead it emits a heartbeat-throttled informational status so the blocked
# state stays visible. Partial configuration is still a fail-closed error.
_UNPROVISIONED_EMIT_HEARTBEAT_SECONDS = float(
    os.environ.get("EUROCLEAR_STATUS_HEARTBEAT_SECONDS", "3600")
)


def rail_request_id(value: str) -> str:
    return hashlib.sha256(value.encode("utf-8")).hexdigest()[:32]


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
    # class-level so throttle state survives the fresh connector instance the
    # orchestrator cycle creates each run
    _reject_emit_state: Dict[str, Any] = {
        "sig": None,
        "last_emit": 0.0,
        "suppressed": 0,
    }
    # class-level for the same reason as _reject_emit_state: survives the
    # fresh connector instance the orchestrator cycle creates each run
    _unprovisioned_emit_state: Dict[str, Any] = {
        "last_emit": 0.0,
        "suppressed": 0,
    }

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
        self._auth_url = os.environ.get("EUROCLEAR_AUTH_URL", "")
        self._api_base = os.environ.get("EUROCLEAR_API_BASE", "").rstrip("/")
        self._client_cert_path = os.environ.get("EUROCLEAR_CLIENT_CERT_PATH", "")
        self._client_key_path = os.environ.get("EUROCLEAR_CLIENT_KEY_PATH", "")

    def _is_unprovisioned(self) -> bool:
        """True only when ZERO Euroclear configuration exists.

        All six values empty means the rail was never onboarded — an
        intentional state, not an outage. Any partial configuration is a
        misconfiguration and must still fail closed with an error.
        """
        return not any(
            str(v).strip()
            for v in (
                self._client_id,
                self._client_secret,
                self._auth_url,
                self._api_base,
                self._client_cert_path,
                self._client_key_path,
            )
        )

    def _emit_unprovisioned(self) -> None:
        state = EuroclearConnector._unprovisioned_emit_state
        now = time.monotonic()
        if (now - state["last_emit"]) < _UNPROVISIONED_EMIT_HEARTBEAT_SECONDS:
            state["suppressed"] += 1
            return
        suppressed = state["suppressed"]
        state["suppressed"] = 0
        state["last_emit"] = now
        _eb_publish(
            "korenet-infrastructure-events",
            {
                "eventType": "EUROCLEAR_RAIL_UNPROVISIONED",
                "correlationId": rail_request_id("euroclear.unprovisioned"),
                "causationId": "euroclear.connect",
                "timestampUtc": datetime.now(timezone.utc).isoformat(),
                "severity": "WARNING",
                "source": "euroclear-connector",
                "bic": EUROCLEAR_BIC,
                "connectivityStatus": "UNPROVISIONED",
                "detail": (
                    "No EUROCLEAR_* connectivity configured — instruments are "
                    "registered in the KoreNet registry but direct Euroclear "
                    "Open API access was never provisioned. Rail fail-closed "
                    "until credentials are supplied; settlement continues via "
                    "custodian/SWIFT path."
                ),
                "suppressedCount": suppressed,
            },
        )

    @staticmethod
    def _require_https(name: str, value: str) -> str:
        parsed = urlparse(value)
        if parsed.scheme != "https" or not parsed.netloc:
            raise RuntimeError(f"{name} must be an explicit absolute HTTPS URL")
        return value.rstrip("/")

    def _require_configuration(self) -> None:
        missing = [
            name
            for name, value in (
                ("EUROCLEAR_CLIENT_ID", self._client_id),
                ("EUROCLEAR_CLIENT_SECRET", self._client_secret),
                ("EUROCLEAR_AUTH_URL", self._auth_url),
                ("EUROCLEAR_API_BASE", self._api_base),
                ("EUROCLEAR_CLIENT_CERT_PATH", self._client_cert_path),
                ("EUROCLEAR_CLIENT_KEY_PATH", self._client_key_path),
            )
            if not str(value).strip()
        ]
        if missing:
            raise RuntimeError(
                "Euroclear connectivity is not configured: " + ", ".join(missing)
            )
        self._auth_url = self._require_https("EUROCLEAR_AUTH_URL", self._auth_url)
        self._api_base = self._require_https("EUROCLEAR_API_BASE", self._api_base)
        for name, path in (
            ("EUROCLEAR_CLIENT_CERT_PATH", self._client_cert_path),
            ("EUROCLEAR_CLIENT_KEY_PATH", self._client_key_path),
        ):
            if not Path(path).is_file():
                raise RuntimeError(f"{name} does not reference a readable file")
        # Resolve the LICK key before any external call.
        self._lick_sign({"operation": "euroclear_configuration_preflight"})

    def _mtls_cert(self) -> tuple[str, str]:
        return self._client_cert_path, self._client_key_path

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
                url,
                data=urlencode(form_data),
                headers=headers,
                cert=self._mtls_cert(),
                timeout=timeout,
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
            raise RuntimeError(
                "urllib fallback does not support required Euroclear mTLS"
            )
        except Exception as e:
            return {"status_code": 0, "ok": False, "body": {"error": str(e)}}

    def _http_post(
        self, url: str, payload: dict, token: str = "", timeout: int = 15
    ) -> dict:
        headers = {
            "Content-Type": "application/json",
            "X-Sovereign-Version": VERSION,
            "X-Lick-Sig": self._lick_sign(payload),
            "X-Request-Id": payload.get("idempotency_key", ""),
        }
        bearer = token or os.environ.get("SUPERADMIN_JWT_TOKEN", "")
        if bearer:
            headers["Authorization"] = f"Bearer {bearer}"
        try:
            import requests

            resp = requests.post(
                url,
                json=payload,
                headers=headers,
                cert=self._mtls_cert(),
                timeout=timeout,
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
            raise RuntimeError(
                "urllib fallback does not support required Euroclear mTLS"
            )
        except Exception as e:
            return {"status_code": 0, "ok": False, "body": {"error": str(e)}}

    def _http_get(self, url: str, token: str = "", timeout: int = 15) -> dict:
        headers = {
            "X-Sovereign-Version": VERSION,
            "X-Request-Id": rail_request_id(url),
        }
        bearer = token or os.environ.get("SUPERADMIN_JWT_TOKEN", "")
        if bearer:
            headers["Authorization"] = f"Bearer {bearer}"
        try:
            import requests

            resp = requests.get(
                url, headers=headers, cert=self._mtls_cert(), timeout=timeout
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
            raise RuntimeError(
                "urllib fallback does not support required Euroclear mTLS"
            )
        except Exception as e:
            return {"status_code": 0, "ok": False, "body": {"error": str(e)}}

    # ------------------------------------------------------------------
    # Authentication
    # ------------------------------------------------------------------

    def _authenticate(self) -> None:
        """Obtain OAuth2 access token from Euroclear Open API."""
        self._require_configuration()
        if (
            self._oauth_token
            and self._token_expiry
            and datetime.now(timezone.utc) < self._token_expiry
        ):
            return

        result = self._http_post_form(
            self._auth_url,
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
        self._oauth_token = str(body.get("access_token", "")).strip()
        if not self._oauth_token:
            raise ConnectionError(
                "Euroclear auth response did not include access_token"
            )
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
        if credentials.get("euroclear_auth_url"):
            self._auth_url = str(credentials["euroclear_auth_url"]).strip()
        if credentials.get("euroclear_api_base"):
            self._api_base = str(credentials["euroclear_api_base"]).strip().rstrip("/")
        if credentials.get("euroclear_client_cert_path"):
            self._client_cert_path = str(
                credentials["euroclear_client_cert_path"]
            ).strip()
        if credentials.get("euroclear_client_key_path"):
            self._client_key_path = str(
                credentials["euroclear_client_key_path"]
            ).strip()

        if self._is_unprovisioned():
            self._connected = False
            self._connectivity_status = "UNPROVISIONED"
            logger.info(
                "Euroclear rail unprovisioned — skipping auth attempt "
                "(instruments registered, connectivity pending)"
            )
            self._emit_unprovisioned()
            return False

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
            self._oauth_token = None
            self._token_expiry = None
            self._connected = False
            self._connectivity_status = "BLOCKED_AUTH_OR_TRANSPORT"
            logger.error("Euroclear connection refused: %s", exc)
            state = EuroclearConnector._reject_emit_state
            sig = rail_request_id(str(exc))
            now = time.monotonic()
            if (
                state["sig"] != sig
                or (now - state["last_emit"]) >= _REJECT_EMIT_HEARTBEAT_SECONDS
            ):
                state["sig"] = sig
                state["last_emit"] = now
                suppressed = state["suppressed"]
                state["suppressed"] = 0
                _eb_publish(
                    "korenet-infrastructure-errors",
                    {
                        "eventType": "EUROCLEAR_CONNECTION_REJECTED",
                        "correlationId": sig,
                        "causationId": "euroclear.connect",
                        "timestampUtc": datetime.now(timezone.utc).isoformat(),
                        "severity": "HIGH",
                        "source": "euroclear-connector",
                        "error": str(exc),
                        "suppressedCount": suppressed,
                    },
                )
            else:
                state["suppressed"] += 1
            return False

    def initiate_payment(self, request: PaymentRequest) -> PaymentResponse:
        """Submit settlement instruction to Euroclear."""
        if not self._connected:
            raise RuntimeError("Euroclear connector is not authenticated")
        self._authenticate()
        try:
            amount = Decimal(str(request.amount))
        except (InvalidOperation, ValueError) as exc:
            raise ValueError("Euroclear amount must be an exact decimal") from exc
        if amount <= 0:
            raise ValueError("Euroclear amount must be positive")
        if not request.idempotency_key or not request.uetr or not request.kore_id:
            raise ValueError(
                "Euroclear submission requires idempotency_key, UETR, and KoreID"
            )

        settlement_payload = {
            "sovereign_version": VERSION,
            "instruction_type": "DELIVERY_VS_PAYMENT",
            "idempotency_key": request.idempotency_key,
            "uetr": request.uetr,
            "kore_id": request.kore_id,
            "amount": format(amount, "f"),
            "currency": request.currency,
            "debtor_account": request.sender_account,
            "creditor_account": request.beneficiary_account,
            "creditor_bic": request.beneficiary_bic or EUROCLEAR_BIC,
            "settlement_date": str(request.metadata.get("settlement_date", "")),
            "reference": request.payment_reference,
            "initiated_at": datetime.now(timezone.utc).isoformat(),
        }

        result = self._http_post(
            f"{self._api_base}/instructions",
            settlement_payload,
            token=self._oauth_token or "",
        )
        body = result.get("body") if isinstance(result.get("body"), dict) else {}
        rail_payment_id = str(
            body.get("instructionId") or body.get("instruction_id") or ""
        ).strip()
        accepted = bool(result.get("ok")) and bool(rail_payment_id)

        response = PaymentResponse(
            kore_id=request.kore_id,
            uetr=request.uetr,
            rail_payment_id=rail_payment_id,
            rail_reference=str(body.get("reference") or ""),
            status=PaymentStatus.SUBMITTED if accepted else PaymentStatus.FAILED,
            rail_type=self._rail_type,
            submitted_at=datetime.now(timezone.utc).isoformat() if accepted else "",
            raw_response=body,
            error_code="" if accepted else "EUROCLEAR_PROVIDER_ID_MISSING",
            error_message=(
                ""
                if accepted
                else "Euroclear did not return a provider-issued instruction ID"
            ),
        )

        _eb_publish(
            "banking-rail-events" if accepted else "korenet-settlement-errors",
            {
                "eventType": (
                    "EUROCLEAR_SETTLEMENT_SUBMITTED"
                    if accepted
                    else "EUROCLEAR_SETTLEMENT_REJECTED"
                ),
                "correlationId": request.uetr,
                "causationId": request.idempotency_key,
                "timestampUtc": datetime.now(timezone.utc).isoformat(),
                "railPaymentId": rail_payment_id or None,
                "status": response.status.value,
                "version": VERSION,
            },
        )
        return response

    def get_payment_status(self, rail_payment_id: str) -> PaymentResponse:
        """Query settlement instruction status from Euroclear."""
        self._authenticate()
        result = self._http_get(
            f"{self._api_base}/instructions/{rail_payment_id}/status",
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
            rail_payment_id=rail_payment_id,
            status=status_map.get(api_status.upper(), PaymentStatus.UNKNOWN),
            rail_type=self._rail_type,
            raw_response=body,
        )

    def capture_slip(self, rail_payment_id: str) -> SlipCapture:
        """Capture settlement confirmation from Euroclear."""
        self._authenticate()
        result = self._http_get(
            f"{self._api_base}/instructions/{rail_payment_id}/confirmation",
            token=self._oauth_token or "",
        )
        body = result["body"]
        confirmation_reference = str(body.get("confirmation_reference") or "").strip()
        if not result["ok"] or not confirmation_reference:
            raise RuntimeError(
                "Euroclear confirmation is not verified: provider confirmation reference missing"
            )
        slip = SlipCapture(
            slip_type="EUROCLEAR_SETTLEMENT_CONFIRMATION",
            bank_name=self.bank_name,
            confirmation_number=confirmation_reference,
            reference_number=rail_payment_id,
            raw_data=body,
            capture_method="EUROCLEAR_API",
        )
        slip.compute_hash()
        return slip

    def validate_beneficiary(
        self, account: str, branch: str, account_type: str
    ) -> Dict[str, Any]:
        """Validate beneficiary account details on the Euroclear rail."""
        self._authenticate()
        result = self._http_post(
            f"{self._api_base}/beneficiaries/validate",
            {
                "idempotency_key": rail_request_id(
                    f"{account}|{branch}|{account_type}"
                ),
                "account": account,
                "branch": branch,
                "account_type": account_type,
            },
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
