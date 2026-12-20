"""
KoreNet AkoPay Connector — external payment provider rail

Bidirectional adapter between KoreNet and the AkoPay payment rail:

Outbound (KoreNet -> AkoPay):
- Payout/transfer initiation via the AkoPay REST API
- Payment status polling
- Beneficiary validation
- Confirmation-slip (receipt) capture

Inbound (AkoPay -> KoreNet):
- Webhook/callback signature verification (HMAC-SHA256)
- Callback normalisation into the canonical payment model

Fail-closed rules:
- No API credential -> connect() returns False (connector unusable)
- Validation failure -> REJECTED, never dispatched
- Upstream HTTP failure -> FAILED with the raw error surfaced
- Statement retrieval stays on the base-class fail-closed default
  (StatementRetrievalUnavailableError) unless AKOPAY_STATEMENTS_ENABLED=1
  and credentials are present.

Configuration (env):
- AKOPAY_BASE_URL        provider API base (default https://api.akopay.io/v1)
- AKOPAY_BIC             connector identity BIC (default AKOPUS33XXX)
- AKOPAY_API_KEY         provider API key (or name the env var via
                         AKOPAY_API_KEY_ENV; Key Vault/CSI mounts surface
                         these as env vars in-cluster)
- AKOPAY_AUTH_STYLE      "bearer" (default) or "x-api-key"
- AKOPAY_WEBHOOK_SECRET  HMAC secret for inbound callback verification
- AKOPAY_HMAC_KEY        optional outbound request signing key
                         (X-AkoPay-Signature header)
- AKOPAY_STATEMENTS_ENABLED  "1" to enable fetch_statement via /statements
"""

from __future__ import annotations

import hashlib
import hmac
import json
import logging
import os
import uuid
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from .base import (
    BankingRailConnector,
    BankingRailType,
    PaymentRequest,
    PaymentResponse,
    PaymentStatus,
    SlipCapture,
)

logger = logging.getLogger("KoreNet.BankingRails.AkoPay")

VERSION = "1.0.0"
AKOPAY_PROVIDER = "akopay"

AKOPAY_BIC = os.environ.get("AKOPAY_BIC", "AKOPUS33XXX")
AKOPAY_BASE_URL = os.environ.get("AKOPAY_BASE_URL", "https://api.akopay.io/v1").rstrip(
    "/"
)

# Provider status -> canonical PaymentStatus. Unknown statuses map to
# PROCESSING rather than a terminal state — never fabricate settlement.
_STATUS_MAP = {
    "created": PaymentStatus.CREATED,
    "initiated": PaymentStatus.SUBMITTED,
    "pending": PaymentStatus.PROCESSING,
    "processing": PaymentStatus.PROCESSING,
    "submitted": PaymentStatus.SUBMITTED,
    "authorized": PaymentStatus.AUTHORIZED,
    "accepted": PaymentStatus.ACKNOWLEDGED,
    "completed": PaymentStatus.COMPLETED,
    "settled": PaymentStatus.SETTLED,
    "confirmed": PaymentStatus.CONFIRMED,
    "success": PaymentStatus.COMPLETED,
    "succeeded": PaymentStatus.COMPLETED,
    "failed": PaymentStatus.FAILED,
    "rejected": PaymentStatus.REJECTED,
    "cancelled": PaymentStatus.CANCELLED,
    "canceled": PaymentStatus.CANCELLED,
    "expired": PaymentStatus.FAILED,
    "reversed": PaymentStatus.FAILED,
}


def _utcnow() -> str:
    return datetime.now(timezone.utc).isoformat()


def _canonical_json(payload: Any) -> str:
    return json.dumps(payload, sort_keys=True, separators=(",", ":"), default=str)


class AkoPayConnector(BankingRailConnector):
    """BankingRailConnector implementation for the AkoPay payment rail.

    Unlike the bank connectors this is a *provider* rail: the "bank" side is
    the AkoPay API, and beneficiary details are provider-native (account /
    wallet / mobile-money style destinations supplied in the request
    metadata or beneficiary fields).
    """

    def __init__(
        self,
        rail_type: BankingRailType = BankingRailType.AKOPAY,
    ) -> None:
        super().__init__(
            bank_name="AkoPay",
            bic=AKOPAY_BIC,
            rail_type=rail_type,
        )
        self._api_base_url = AKOPAY_BASE_URL
        self._api_key = ""
        self._auth_style = os.environ.get("AKOPAY_AUTH_STYLE", "bearer").strip().lower()
        self._webhook_secret = os.environ.get("AKOPAY_WEBHOOK_SECRET", "")
        self._hmac_key = os.environ.get("AKOPAY_HMAC_KEY", "")
        self._payment_history: Dict[str, PaymentResponse] = {}

    # ------------------------------------------------------------------
    # Credential + signature helpers
    # ------------------------------------------------------------------

    def _resolve_api_key(self, credentials: Optional[Dict[str, Any]] = None) -> str:
        """Resolve the provider API key. credentials > AKOPAY_API_KEY > env named by AKOPAY_API_KEY_ENV."""
        if credentials:
            for key in ("api_key", "apikey", "secret_key", "client_secret"):
                value = credentials.get(key)
                if value:
                    return str(value)
        direct = os.environ.get("AKOPAY_API_KEY", "")
        if direct:
            return direct
        indirect_name = os.environ.get("AKOPAY_API_KEY_ENV", "")
        if indirect_name:
            return os.environ.get(indirect_name, "")
        return ""

    def _auth_headers(self, token: str = "") -> Dict[str, str]:
        headers = {
            "Content-Type": "application/json",
            "Accept": "application/json",
            "User-Agent": f"KoreNet-AkoPay-Connector/{VERSION}",
            "X-Sovereign-Version": VERSION,
        }
        key = token or self._api_key
        if key:
            if self._auth_style == "x-api-key":
                headers["X-API-Key"] = key
            else:
                headers["Authorization"] = f"Bearer {key}"
        return headers

    def _sign_outbound(self, payload: Dict[str, Any]) -> str:
        """Optional outbound HMAC signature (X-AkoPay-Signature) when AKOPAY_HMAC_KEY is set."""
        if not self._hmac_key:
            return ""
        return hmac.new(
            self._hmac_key.encode(), _canonical_json(payload).encode(), hashlib.sha256
        ).hexdigest()

    # ------------------------------------------------------------------
    # HTTP helpers (requests preferred, urllib fallback — house style)
    # ------------------------------------------------------------------

    def _http_get(
        self, path: str, params: Optional[Dict[str, Any]] = None, timeout: int = 20
    ) -> Dict[str, Any]:
        url = f"{self._api_base_url}/{path.lstrip('/')}"
        headers = self._auth_headers()
        try:
            import requests

            resp = requests.get(
                url, params=params or None, headers=headers, timeout=timeout
            )
            try:
                body = resp.json()
            except Exception:
                body = {"raw": resp.text}
            return {"status_code": resp.status_code, "ok": resp.ok, "body": body}
        except Exception as exc:  # noqa: BLE001 - fall through to urllib
            logger.warning(
                "AkoPay GET via requests failed, falling through to urllib: %s", exc
            )
        try:
            import urllib.parse
            import urllib.request

            if params:
                url = f"{url}?{urllib.parse.urlencode(params)}"
            req = urllib.request.Request(url, headers=headers, method="GET")
            with urllib.request.urlopen(req, timeout=timeout) as r:
                body = json.loads(r.read().decode())
            return {"status_code": r.status, "ok": 200 <= r.status < 300, "body": body}
        except Exception as e:
            return {"status_code": 0, "ok": False, "body": {"error": str(e)}}

    def _http_post(
        self, path: str, payload: Dict[str, Any], timeout: int = 30
    ) -> Dict[str, Any]:
        url = f"{self._api_base_url}/{path.lstrip('/')}"
        headers = self._auth_headers()
        sig = self._sign_outbound(payload)
        if sig:
            headers["X-AkoPay-Signature"] = sig
        try:
            import requests

            resp = requests.post(url, json=payload, headers=headers, timeout=timeout)
            try:
                body = resp.json()
            except Exception:
                body = {"raw": resp.text}
            return {"status_code": resp.status_code, "ok": resp.ok, "body": body}
        except Exception as exc:  # noqa: BLE001 - fall through to urllib
            logger.warning(
                "AkoPay POST via requests failed, falling through to urllib: %s", exc
            )
        try:
            import urllib.request

            data = json.dumps(payload).encode()
            req = urllib.request.Request(url, data=data, headers=headers, method="POST")
            with urllib.request.urlopen(req, timeout=timeout) as r:
                body = json.loads(r.read().decode())
            return {"status_code": r.status, "ok": 200 <= r.status < 300, "body": body}
        except Exception as e:
            return {"status_code": 0, "ok": False, "body": {"error": str(e)}}

    # ------------------------------------------------------------------
    # BankingRailConnector interface
    # ------------------------------------------------------------------

    def connect(self, credentials: Dict[str, Any]) -> bool:
        """Connect to the AkoPay rail. Requires an API key — fail closed without one."""
        self._api_key = self._resolve_api_key(credentials)
        if not self._api_key:
            self._connected = False
            self._connectivity_status = "DISCONNECTED"
            logger.critical(
                "FAIL-GATE [AkoPay.connect]: no API key configured "
                "(AKOPAY_API_KEY / AKOPAY_API_KEY_ENV / credentials.api_key all unset)"
            )
            return False

        # Lightweight liveness probe; unreachable provider -> DISCONNECTED.
        probe = self._http_get("health", timeout=10)
        if not probe["ok"] and probe["status_code"] == 0:
            self._connected = False
            self._connectivity_status = "UNREACHABLE"
            logger.error("AkoPay health probe unreachable: %s", probe["body"])
            return False
        # HTTP error statuses (401/403/404/5xx) still mean the rail exists but
        # credentials may be wrong — mark DEGRADED rather than silently passing.
        self._connected = True
        self._connectivity_status = "CONNECTED" if probe["ok"] else "DEGRADED"
        logger.info(
            "AkoPay connector connected: %s (probe http %s)",
            self._api_base_url,
            probe["status_code"],
        )
        return True

    def _validate_request(self, request: PaymentRequest) -> List[str]:
        errors: List[str] = []
        if not request.kore_id:
            errors.append("Missing Kore ID")
        if not request.uetr:
            errors.append("Missing UETR")
        if request.amount is None or float(request.amount) <= 0:
            errors.append(f"Invalid amount: {request.amount}")
        beneficiary = (request.beneficiary_account or "").strip()
        if not beneficiary:
            errors.append("Missing beneficiary account")
        if not (request.beneficiary_name or "").strip():
            errors.append("Missing beneficiary name")
        currency = (request.currency or "").strip().upper()
        if not currency:
            errors.append("Missing currency")
        return errors

    def _build_payout_payload(
        self, request: PaymentRequest, rail_payment_id: str
    ) -> Dict[str, Any]:
        meta = dict(request.metadata or {})
        meta.setdefault("source", "korenet")
        meta.setdefault("kore_id", request.kore_id)
        meta.setdefault("uetr", request.uetr)
        return {
            "reference": request.payment_reference or request.kore_id,
            "idempotency_key": request.idempotency_key,
            "amount": float(request.amount),
            "currency": (request.currency or "").upper(),
            "description": request.remittance_info or request.payment_reference or "",
            "beneficiary": {
                "name": request.beneficiary_name,
                "account": request.beneficiary_account,
                "bank": request.beneficiary_bank or "",
                "branch": request.beneficiary_branch or "",
                "bic": request.beneficiary_bic or "",
                "account_type": request.beneficiary_account_type or "",
                "destination": meta.get("destination", {}),
            },
            "sender": {
                "name": request.sender_name or "",
                "account": request.sender_account or "",
                "bic": request.sender_bic or "",
                "bank": request.sender_bank or "",
            },
            "rail_payment_id": rail_payment_id,
            "uetr": request.uetr,
            "urgency": request.urgency or "normal",
            "metadata": meta,
        }

    @staticmethod
    def _extract_payment_id(body: Any) -> str:
        """Pull the provider payment/payout id out of common response shapes."""
        if not isinstance(body, dict):
            return ""
        data = body.get("data") if isinstance(body.get("data"), dict) else body
        for key in ("id", "payment_id", "payout_id", "transfer_id", "reference_id"):
            value = data.get(key)
            if value:
                return str(value)
        return ""

    @staticmethod
    def _map_status(raw: Any) -> PaymentStatus:
        text = str(raw or "").strip().lower()
        if not text:
            return PaymentStatus.CREATED
        # Unknown provider statuses stay non-terminal — never fabricate settlement.
        return _STATUS_MAP.get(text, PaymentStatus.PROCESSING)

    def initiate_payment(self, request: PaymentRequest) -> PaymentResponse:
        """Submit a payout to the AkoPay rail (KoreNet -> AkoPay outbound leg)."""
        errors = self._validate_request(request)
        if errors:
            logger.error("AkoPay payment validation failed: %s", errors)
            return PaymentResponse(
                kore_id=request.kore_id,
                uetr=request.uetr,
                status=PaymentStatus.REJECTED,
                rail_status="VALIDATION_FAILED",
                status_message=f"Validation errors: {'; '.join(errors)}",
                error_code="VALIDATION_ERROR",
                error_message="; ".join(errors),
                rail_type=self._rail_type,
            )

        rail_payment_id = f"AKP-{uuid.uuid4().hex[:16].upper()}"
        payload = self._build_payout_payload(request, rail_payment_id)
        result = self._http_post("payouts", payload)

        if not result["ok"]:
            body = result["body"]
            msg = (
                body.get("message") or body.get("error") or str(body)[:300]
                if isinstance(body, dict)
                else str(body)[:300]
            )
            logger.error(
                "AkoPay payout submission failed [%s]: %s",
                result["status_code"],
                msg,
            )
            return PaymentResponse(
                kore_id=request.kore_id,
                uetr=request.uetr,
                rail_payment_id=rail_payment_id,
                status=PaymentStatus.FAILED,
                rail_status="SUBMISSION_FAILED",
                status_message=f"AkoPay API error {result['status_code']}: {msg}",
                error_code="AKOPAY_SUBMISSION_ERROR",
                error_message=str(body)[:500],
                rail_type=self._rail_type,
                submitted_at=_utcnow(),
                raw_response={"http_status": result["status_code"], "body": body},
            )

        body = result["body"]
        provider_id = self._extract_payment_id(body) or rail_payment_id
        raw_status = ""
        if isinstance(body, dict):
            data = body.get("data") if isinstance(body.get("data"), dict) else body
            raw_status = data.get("status", "")
        status = self._map_status(raw_status) if raw_status else PaymentStatus.SUBMITTED

        now = _utcnow()
        response = PaymentResponse(
            kore_id=request.kore_id,
            uetr=request.uetr,
            rail_payment_id=provider_id,
            rail_reference=provider_id,
            status=status,
            rail_status=str(raw_status or "accepted").upper(),
            status_message=f"Payout {provider_id} submitted to AkoPay",
            rail_type=self._rail_type,
            submitted_at=now,
            acknowledged_at=now if status != PaymentStatus.SUBMITTED else "",
            confirmation_number=(
                str(body.get("confirmation_number", ""))
                if isinstance(body, dict)
                else ""
            ),
            raw_response={
                "provider": AKOPAY_PROVIDER,
                "http_status": result["status_code"],
                "idempotency_key": request.idempotency_key,
                "body": body,
            },
        )
        self._payment_history[provider_id] = response
        logger.info(
            "AkoPay payout submitted: %s (kore_id=%s, uetr=%s, status=%s)",
            provider_id,
            request.kore_id,
            request.uetr,
            status.value,
        )
        return response

    def get_payment_status(self, rail_payment_id: str) -> PaymentResponse:
        """Poll payout status from AkoPay."""
        result = self._http_get(f"payouts/{rail_payment_id}")
        body = result["body"]
        if not result["ok"]:
            cached = self._payment_history.get(rail_payment_id)
            if cached is not None:
                return cached
            return PaymentResponse(
                rail_payment_id=rail_payment_id,
                status=PaymentStatus.FAILED,
                rail_status="STATUS_QUERY_FAILED",
                status_message=f"AkoPay status query failed: HTTP {result['status_code']}",
                error_code="AKOPAY_STATUS_ERROR",
                error_message=str(body)[:500],
                rail_type=self._rail_type,
                raw_response={"http_status": result["status_code"], "body": body},
            )
        data = (
            body.get("data")
            if isinstance(body, dict) and isinstance(body.get("data"), dict)
            else body
        )
        raw_status = data.get("status", "") if isinstance(data, dict) else ""
        status = self._map_status(raw_status)
        resp = PaymentResponse(
            rail_payment_id=rail_payment_id,
            rail_reference=(
                str(data.get("reference", "")) if isinstance(data, dict) else ""
            ),
            status=status,
            rail_status=str(raw_status or "unknown").upper(),
            status_message=f"AkoPay payout status: {raw_status or 'unknown'}",
            rail_type=self._rail_type,
            settlement_reference=(
                str(data.get("settlement_reference", ""))
                if isinstance(data, dict)
                else ""
            ),
            settled_at=(
                str(data.get("settled_at", "")) if isinstance(data, dict) else ""
            ),
            raw_response=body if isinstance(body, dict) else {"body": body},
        )
        self._payment_history[rail_payment_id] = resp
        return resp

    def capture_slip(self, rail_payment_id: str) -> SlipCapture:
        """Capture the AkoPay confirmation/receipt artifact for a payout."""
        result = self._http_get(f"payouts/{rail_payment_id}/receipt")
        body = result["body"]
        if not result["ok"]:
            # Fall back to the payment record itself as slip evidence.
            result = self._http_get(f"payouts/{rail_payment_id}")
            body = result["body"]
        slip = SlipCapture(
            kore_id="",
            uetr="",
            slip_type=(
                "AKOPAY_PAYOUT_RECEIPT" if result["ok"] else "AKOPAY_SLIP_UNAVAILABLE"
            ),
            bank_name="AkoPay",
            confirmation_number=rail_payment_id,
            reference_number=rail_payment_id,
            content_type="application/json",
            raw_data={
                "provider": AKOPAY_PROVIDER,
                "rail_payment_id": rail_payment_id,
                "http_status": result["status_code"],
                "body": body,
            },
            capture_method="API",
        )
        slip.compute_hash()
        cached = self._payment_history.get(rail_payment_id)
        if cached is not None:
            slip.kore_id = cached.kore_id
            slip.uetr = cached.uetr
        return slip

    def validate_beneficiary(
        self, account: str, branch: str, account_type: str
    ) -> Dict[str, Any]:
        """Validate a beneficiary destination on the AkoPay rail."""
        payload = {
            "account": account,
            "branch": branch,
            "account_type": account_type,
        }
        result = self._http_post("beneficiaries/validate", payload, timeout=15)
        body = result["body"] if isinstance(result["body"], dict) else {}
        valid = bool(body.get("valid", result["ok"]))
        return {
            "valid": valid and result["ok"],
            "account": account,
            "branch": branch,
            "account_type": account_type,
            "provider": AKOPAY_PROVIDER,
            "message": body.get("message", "AkoPay beneficiary validation"),
            "errors": (
                body.get("errors", []) if isinstance(body.get("errors"), list) else []
            ),
            "http_status": result["status_code"],
        }

    # ------------------------------------------------------------------
    # Inbound leg: AkoPay -> KoreNet callback verification + normalisation
    # ------------------------------------------------------------------

    def verify_callback_signature(self, raw_body: bytes, signature: str) -> bool:
        """Verify an inbound AkoPay webhook signature (HMAC-SHA256 hex).

        FAIL CLOSED: no configured secret -> False. Signature compare is
        constant-time.
        """
        secret = self._webhook_secret or os.environ.get("AKOPAY_CALLBACK_SECRET", "")
        if not secret or not signature:
            return False
        expected = hmac.new(secret.encode(), raw_body, hashlib.sha256).hexdigest()
        # Providers sometimes prefix the scheme ("sha256=" or "v1=").
        provided = signature.split("=", 1)[-1] if "=" in signature[:8] else signature
        return hmac.compare_digest(expected, provided.strip())

    def normalise_callback(self, payload: Dict[str, Any]) -> Dict[str, Any]:
        """Normalise an AkoPay callback into the canonical payment event shape."""
        data = payload.get("data") if isinstance(payload.get("data"), dict) else payload
        event_type = str(
            payload.get("type")
            or payload.get("event")
            or data.get("status")
            or "unknown"
        )
        payment_id = self._extract_payment_id(payload) or str(
            data.get("rail_payment_id", "") or data.get("reference", "")
        )
        return {
            "provider": AKOPAY_PROVIDER,
            "event_type": event_type,
            "rail_payment_id": payment_id,
            "status": self._map_status(data.get("status", "")).value,
            "raw_status": str(data.get("status", "")),
            "amount": data.get("amount"),
            "currency": data.get("currency"),
            "reference": data.get("reference", ""),
            "kore_id": (
                (data.get("metadata") or {}).get("kore_id", "")
                if isinstance(data.get("metadata"), dict)
                else ""
            ),
            "uetr": (
                (data.get("metadata") or {}).get("uetr", "")
                if isinstance(data.get("metadata"), dict)
                else ""
            ),
            "received_at": _utcnow(),
            "payload": payload,
        }

    # ------------------------------------------------------------------
    # Optional statement retrieval (fail-closed unless explicitly enabled)
    # ------------------------------------------------------------------

    def fetch_statement(
        self, account: str, *, since: Optional[str] = None, until: Optional[str] = None
    ) -> Any:
        """Retrieve a normalised statement from the AkoPay API.

        FAIL CLOSED by default: raises StatementRetrievalUnavailableError unless
        AKOPAY_STATEMENTS_ENABLED=1 is set AND an API key is configured.
        """
        from .bank_ledger_ingestion import statement_from_api
        from .base import StatementRetrievalUnavailableError

        if os.environ.get("AKOPAY_STATEMENTS_ENABLED", "") != "1":
            raise StatementRetrievalUnavailableError(
                "AkoPay statement retrieval disabled (set AKOPAY_STATEMENTS_ENABLED=1 to enable)"
            )
        if not self._api_key:
            raise StatementRetrievalUnavailableError(
                "AkoPay statement retrieval requires AKOPAY_API_KEY"
            )
        params: Dict[str, Any] = {}
        if since:
            params["from"] = since
        if until:
            params["to"] = until
        result = self._http_get(f"accounts/{account}/statement", params=params)
        if not result["ok"]:
            raise ConnectionError(
                f"AkoPay statement fetch failed for {account}: "
                f"HTTP {result['status_code']} — {result['body']}"
            )
        return statement_from_api(
            account,
            result["body"],
            default_currency="ZAR",
            source_channel="akopay-api",
            source_format="open-banking-json",
        )

    def health_check(self) -> Dict[str, Any]:
        base = super().health_check()
        base.update(
            {
                "provider": AKOPAY_PROVIDER,
                "api_base_url": self._api_base_url,
                "auth_style": self._auth_style,
                "credential_configured": bool(self._api_key),
                "webhook_secret_configured": bool(self._webhook_secret),
                "tracked_payments": len(self._payment_history),
            }
        )
        return base
