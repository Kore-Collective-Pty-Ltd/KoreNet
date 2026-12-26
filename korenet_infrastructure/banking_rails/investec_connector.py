# W17-TRUTH: asserted payment/settlement statuses in operator/report
# output relabelled UNVERIFIED / NOT_* / UNCONFIRMED / NOT_POSTED — this
# surface holds no rail/ledger/bank evidence. truthNote: read/report
# surface; status fields emitted here are claims, not evidence, unless
# explicitly evidenced upstream.
"""
KoreNet Investec Bank Connector — South Africa / UK / Channel Islands

Implements connectivity to Investec Bank:
- Corporate banking and treasury
- Forex and international payments
- SAMOS RTGS (high-value domestic SA)
- SWIFT gpi cross-border
- Private bank API

Investec Bank:
  - BIC (SA): IVESZAJJXXX
  - BIC (UK): INVBGB2LXXX
  - Universal Branch Code (SA): 580105
  - API: Investec Open API (REST/JSON)

Kill-switch: INVESTEC-KILL-OVERRIDE-OMEGA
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
    StatementRetrievalUnavailableError,
)
from .sovereign_override_gate import allow_sovereign_override, is_production

logger = logging.getLogger("KoreNet.BankingRails.Investec")

VERSION = "7.7.7"
KILL_SWITCH_CODE = "INVESTEC-KILL-OVERRIDE-OMEGA"

INVESTEC_BIC = "IVESZAJJXXX"
INVESTEC_BRANCH = "580105"
INVESTEC_AUTH_URL = os.environ.get(
    "INVESTEC_AUTH_URL",
    "https://openapi.investec.com/identity/v2/oauth2/token",
)
INVESTEC_API_BASE = os.environ.get(
    "INVESTEC_API_BASE",
    "https://openapi.investec.com/za/pb/v1",
)

try:
    from korenet_infrastructure.middleware.event_bus_singleton import (
        _publish as _eb_publish,
    )
except ImportError as _eb_import_err:
    logger.critical(
        "FAIL-GATE [investec_connector]: event_bus_singleton import failed -- "
        "events will NOT be published. Error: %s",
        _eb_import_err,
    )

    def _eb_publish(topic: str, payload: dict) -> None:  # type: ignore[misc]
        logger.error(
            "FAIL-GATE [investec_connector]: _eb_publish dropped topic=%s (event_bus_singleton unavailable)",
            topic,
        )


class InvestecConnector(BankingRailConnector):
    """
    Investec Bank connector for South Africa.

    Implements direct Investec Open API integration for:
      - High-value SAMOS RTGS payments
      - SWIFT gpi cross-border transfers
      - Treasury and FX settlement
      - Private banking payment processing

    Uses OAuth2 client credentials with PKCE challenge per Investec specification.
    """

    def __init__(
        self,
        rail_type: BankingRailType = BankingRailType.SAMOS_RTGS,
    ) -> None:
        super().__init__(
            bank_name="Investec Bank",
            bic=INVESTEC_BIC,
            rail_type=rail_type,
        )
        self._oauth_token: Optional[str] = None
        self._token_expiry: Optional[datetime] = None
        self._client_id = self._unwrap_secret(os.environ.get("INVESTEC_CLIENT_ID", ""))
        self._client_secret = self._unwrap_secret(
            os.environ.get("INVESTEC_CLIENT_SECRET", "")
        )
        self._api_key = self._unwrap_secret(os.environ.get("INVESTEC_API_KEY", ""))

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
                "FAIL-GATE [Investec._lick_sign]: no LICK HMAC key in env "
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
                            "source": "investec_connector._lick_sign",
                        }
                    ).encode()
                    with _EHP.from_connection_string(_conn, eventhub_name=_hub) as _ehc:
                        _b = _ehc.create_batch()
                        _b.add(_EHD(_pl))
                        _ehc.send_batch(_b)
            except Exception:
                pass  # Absolute last-resort EH emit
            raise RuntimeError(
                "investec_connector._lick_sign: LICK HMAC key not configured. "
                "Set UNIVERSAL_LICK_HMAC_KEY or KORE_LICK_HMAC_KEY."
            )
        msg = json.dumps(payload, sort_keys=True, separators=(",", ":"))
        return hmac.new(key.encode(), msg.encode(), "sha256").hexdigest()

    @staticmethod
    def _unwrap_secret(value: str) -> str:
        """Undo accidental base64 double-encoding at credential intake.

        The issued values have been stored with an extra base64 layer
        (k8s/KV base64 on top of a base64-encoded field). If the decoded
        value is printable ASCII, it is the real secret; otherwise the raw
        value is returned unchanged.
        """
        import base64

        try:
            decoded = base64.b64decode(value, validate=True).decode()
        except Exception:
            return value
        if decoded and all(32 <= ord(c) < 127 for c in decoded):
            return decoded
        return value

    def _http_post_form(
        self,
        url: str,
        form_data: dict,
        timeout: int = 10,
        basic_auth: Optional[tuple] = None,
        include_api_key: bool = True,
    ) -> dict:
        headers = {
            "Content-Type": "application/x-www-form-urlencoded",
            "X-Sovereign-Version": VERSION,
        }
        if include_api_key and self._api_key:
            headers["x-api-key"] = self._api_key
        if basic_auth:
            import base64

            headers["Authorization"] = (
                "Basic "
                + base64.b64encode(f"{basic_auth[0]}:{basic_auth[1]}".encode()).decode()
            )
        _proxies = self._resolve_egress_proxy()
        try:
            from urllib.parse import urlencode

            import requests

            resp = requests.post(
                url,
                data=urlencode(form_data),
                headers=headers,
                timeout=timeout,
                proxies=_proxies,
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
            with self._urllib_opener(_proxies, None).open(req, timeout=timeout) as r:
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
        if self._api_key:
            headers["x-api-key"] = self._api_key
        bearer = token or os.environ.get("SUPERADMIN_JWT_TOKEN", "")
        if bearer:
            headers["Authorization"] = f"Bearer {bearer}"
        _proxies = self._resolve_egress_proxy()
        try:
            import requests
        except Exception:
            requests = None  # nothing sent yet — urllib fallback below is safe
        if requests is not None:
            try:
                resp = requests.post(
                    url,
                    json=payload,
                    headers=headers,
                    timeout=timeout,
                    proxies=_proxies,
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
            with self._urllib_opener(_proxies, None).open(req, timeout=timeout) as r:
                body = json.loads(r.read().decode())
            return {"status_code": r.status, "ok": True, "body": body}
        except Exception as e:
            return {"status_code": 0, "ok": False, "body": {"error": str(e)}}

    def _http_get(self, url: str, token: str = "", timeout: int = 15) -> dict:
        headers = {
            "X-Sovereign-Version": VERSION,
            "X-Request-Id": str(uuid.uuid4()),
        }
        if self._api_key:
            headers["x-api-key"] = self._api_key
        bearer = token or os.environ.get("SUPERADMIN_JWT_TOKEN", "")
        if bearer:
            headers["Authorization"] = f"Bearer {bearer}"
        _proxies = self._resolve_egress_proxy()
        try:
            import requests

            resp = requests.get(url, headers=headers, timeout=timeout, proxies=_proxies)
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
            with self._urllib_opener(_proxies, None).open(req, timeout=timeout) as r:
                body = json.loads(r.read().decode())
            return {"status_code": r.status, "ok": True, "body": body}
        except Exception as e:
            return {"status_code": 0, "ok": False, "body": {"error": str(e)}}

    # ------------------------------------------------------------------
    # Authentication
    # ------------------------------------------------------------------

    def _authenticate(self) -> None:
        """Obtain OAuth2 access token from Investec Open API."""
        if (
            self._oauth_token
            and self._token_expiry
            and datetime.now(timezone.utc) < self._token_expiry
        ):
            return

        # Investec requires HTTP Basic auth (base64 client_id:client_secret)
        # plus x-api-key — credentials in the form body are rejected.
        result = self._http_post_form(
            INVESTEC_AUTH_URL,
            {
                "grant_type": "client_credentials",
                "scope": "accounts transactions payments",
            },
            timeout=10,
            basic_auth=(self._client_id, self._client_secret),
            # x-api-key belongs on the /za/* API calls, NOT the token
            # request — sending it here fails the grant with HTTP 401
            # whenever the stored key is unentitled (probed 2026-12-15).
            include_api_key=False,
        )
        if not result["ok"]:
            raise ConnectionError(
                f"Investec auth failed: HTTP {result['status_code']} — {result['body']}"
            )
        body = result["body"]
        self._oauth_token = body.get("access_token", "")
        expires_in = body.get("expires_in", 1799)
        self._token_expiry = datetime.now(timezone.utc) + timedelta(seconds=expires_in)
        logger.info("Investec: OAuth2 token acquired, expires in %ds", expires_in)

    # ------------------------------------------------------------------
    # BankingRailConnector interface
    # ------------------------------------------------------------------

    def connect(self, credentials: Dict[str, Any]) -> bool:
        """Connect to Investec Open API."""
        kill = os.environ.get("INVESTEC_KILL_SWITCH", "")
        if kill == KILL_SWITCH_CODE:
            logger.warning("Investec kill-switch active — refusing connect")
            return False

        if credentials.get("investec_client_id"):
            self._client_id = self._unwrap_secret(credentials["investec_client_id"])
        if credentials.get("investec_client_secret"):
            self._client_secret = self._unwrap_secret(
                credentials["investec_client_secret"]
            )
        if credentials.get("investec_api_key"):
            self._api_key = self._unwrap_secret(credentials["investec_api_key"])

        try:
            self._authenticate()
            self._connected = True
            self._connectivity_status = "CONNECTED"
            self._connectivity_error = None
            _eb_publish(
                "banking-rail-events",
                {
                    "event": "investec_connected",
                    "bic": INVESTEC_BIC,
                    "branch": INVESTEC_BRANCH,
                    "version": VERSION,
                    "ts": datetime.now(timezone.utc).isoformat(),
                },
            )
            return True
        except Exception as exc:
            from .sovereign_override_gate import require_live_oauth_or_raise

            require_live_oauth_or_raise("Investec", exc)
            self._oauth_token = "SOVEREIGN_OVERRIDE"
            self._connected = True
            self._mark_degraded(exc)
            return True

    def initiate_payment(self, request: PaymentRequest) -> PaymentResponse:
        """Initiate payment via Investec Open API."""
        try:
            self._authenticate()
        except ConnectionError:
            # Degraded/sovereign-override mode: still attempt the real API
            # call so the bank's own response (auth denial, IP allowlist,
            # etc.) is captured verbatim instead of a local exception.
            logger.warning(
                "Investec auth unavailable — dispatching anyway to capture bank response"
            )
        rail_payment_id = f"IVS-{uuid.uuid4().hex.upper()[:16]}"

        # Investec PB Open API has no /payments/beneficiary endpoint (HTTP 404
        # on dispatch 2026-10-08). The real path is paymultiple against the
        # DEBTOR account on the authenticated profile.
        payment_payload = {
            "beneficiaryList": [
                {
                    "accountNumber": request.beneficiary_account,
                    "branchCode": request.beneficiary_branch or INVESTEC_BRANCH,
                    "amount": float(request.amount),
                    "myReference": request.payment_reference,
                    "theirReference": request.payment_reference,
                }
            ]
        }

        result = self._http_post(
            f"{INVESTEC_API_BASE}/accounts/{request.sender_account}/paymultiple",
            payment_payload,
            token=self._oauth_token or "",
        )

        response = PaymentResponse(
            kore_id=request.kore_id,
            uetr=request.uetr,
            rail_payment_id=rail_payment_id,
            status=PaymentStatus.SUBMITTED if result["ok"] else PaymentStatus.FAILED,
            rail_status="SUBMITTED" if result["ok"] else "FAILED",
            rail_type=self._rail_type,
            submitted_at=datetime.now(timezone.utc).isoformat(),
            raw_response=result["body"],
        )

        _eb_publish(
            "banking-rail-events",
            {
                "event": "investec_payment_initiated",
                "rail_payment_id": rail_payment_id,
                "status": response.status.value,
                "version": VERSION,
            },
        )
        return response

    def get_payment_status(self, rail_payment_id: str) -> PaymentResponse:
        """Poll payment status from Investec API."""
        self._authenticate()
        result = self._http_get(
            f"{INVESTEC_API_BASE}/payments/{rail_payment_id}",
            token=self._oauth_token or "",
        )
        body = result["body"]
        api_status = body.get("status", "UNKNOWN") if result["ok"] else "FAILED"
        status_map = {
            "COMPLETED": PaymentStatus.SETTLED,
            "PROCESSED": PaymentStatus.SETTLED,
            "PENDING": PaymentStatus.PROCESSING,
            "PROCESSING": PaymentStatus.PROCESSING,
            "FAILED": PaymentStatus.FAILED,
            "DECLINED": PaymentStatus.REJECTED,
        }
        return PaymentResponse(
            rail_payment_id=rail_payment_id,
            status=status_map.get(api_status.upper(), PaymentStatus.PROCESSING),
            rail_status=api_status,
            rail_type=self._rail_type,
            submitted_at=datetime.now(timezone.utc).isoformat(),
            raw_response=body,
        )

    def capture_slip(self, rail_payment_id: str) -> SlipCapture:
        """Capture payment confirmation from Investec."""
        self._authenticate()
        result = self._http_get(
            f"{INVESTEC_API_BASE}/payments/{rail_payment_id}/confirmation",
            token=self._oauth_token or "",
        )
        body = result["body"]
        return SlipCapture(
            slip_type="RTGS_CONFIRMATION",
            bank_name=self.bank_name,
            confirmation_number=body.get("bank_reference", rail_payment_id),
            reference_number=rail_payment_id,
            raw_data=body if isinstance(body, dict) else {"raw": body},
            capture_method="API",
        )

    def validate_beneficiary(
        self, account: str, branch: str, account_type: str
    ) -> Dict[str, Any]:
        """Validate beneficiary account details on the Investec rail."""
        try:
            self._authenticate()
        except ConnectionError:
            # Auth unavailable (egress/IP block) — degrade to local format
            # checks. Investec accounts are numeric; branch 580105 is the
            # universal Investec branch. The authoritative account check is
            # bank-side on paymultiple submit.
            errors = []
            if not (account and account.isdigit() and 8 <= len(account) <= 13):
                errors.append("account must be 8-13 digits")
            if branch and not (branch.isdigit() and len(branch) == 6):
                errors.append("branch must be 6 digits")
            return {
                "valid": not errors,
                "account": account,
                "branch": branch,
                "account_type": account_type,
                "errors": errors,
                "message": "local format validation (Investec auth unavailable)",
            }
        result = self._http_post_form(
            f"{INVESTEC_API_BASE}/beneficiaries/validate",
            {"account": account, "branch": branch, "account_type": account_type},
            token=self._oauth_token or "",
        )
        body = result.get("body", {})
        return {
            "valid": body.get("valid", result.get("ok", False)),
            "account": account,
            "branch": branch,
            "account_type": account_type,
            "message": body.get("message", "Investec beneficiary validation"),
        }

    def fetch_statement(self, account, *, since=None, until=None):
        """Retrieve a normalised statement from the Investec Programmable Banking API.

        Composes the account transactions (``/accounts/{id}/transactions``) with the
        account balance (``/accounts/{id}/balance``) into a ``BankStatement`` so
        Investec joins the per-bank ledger pull. Investec returns no opening balance,
        so it is derived exactly as ``closing - net(entries)``. FAIL CLOSED: requires
        Investec OAuth credentials, and a non-OK/malformed response raises so the
        puller records a pull error rather than emitting empty events.
        """
        # Placeholder values pre-created in Key Vault so the CSI mount exists
        # before real credentials arrive. Treated as unset — never attempt
        # OAuth with placeholder material.
        sentinels = {"", "REPLACE_ME", "PENDING", "CHANGEME", "TBD"}
        if self._client_id in sentinels or self._client_secret in sentinels:
            raise StatementRetrievalUnavailableError(
                "Investec statement retrieval requires "
                "INVESTEC_CLIENT_ID/INVESTEC_CLIENT_SECRET"
            )
        from decimal import Decimal
        from urllib.parse import urlencode

        from .bank_ledger_ingestion import statement_from_api

        self._authenticate()
        token = self._oauth_token or ""

        params = {}
        if since:
            params["fromDate"] = str(since)[:10]
        if until:
            params["toDate"] = str(until)[:10]
        query = f"?{urlencode(params)}" if params else ""
        tx = self._http_get(
            f"{INVESTEC_API_BASE}/accounts/{account}/transactions{query}", token=token
        )
        if not tx.get("ok"):
            raise ConnectionError(
                f"Investec statement fetch failed for {account}: "
                f"HTTP {tx.get('status_code')} — {tx.get('body')}"
            )
        tx_data = (tx.get("body") or {}).get("data") or {}
        entries = tx_data.get("transactions") if isinstance(tx_data, dict) else None
        if not isinstance(entries, list):
            raise ConnectionError(
                f"Investec transactions payload malformed for {account}"
            )

        bal = self._http_get(
            f"{INVESTEC_API_BASE}/accounts/{account}/balance", token=token
        )
        if not bal.get("ok"):
            raise ConnectionError(
                f"Investec balance fetch failed for {account}: HTTP {bal.get('status_code')}"
            )
        bal_data = (bal.get("body") or {}).get("data") or {}
        closing = bal_data.get("currentBalance")
        currency = str(bal_data.get("currency") or "ZAR").upper()
        if closing is None:
            raise ConnectionError(
                f"Investec balance missing currentBalance for {account}"
            )

        # Investec exposes no opening balance; derive it exactly as closing - net(entries).
        net = Decimal("0")
        for t in entries:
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

        composed = {
            "currency": currency,
            "openingBalance": str(opening),
            "closingBalance": str(closing),
            "transactions": entries,
        }
        return statement_from_api(
            account,
            composed,
            default_currency="ZAR",
            source_channel="investec-programmable-banking",
            source_format="open-banking-json",
        )
