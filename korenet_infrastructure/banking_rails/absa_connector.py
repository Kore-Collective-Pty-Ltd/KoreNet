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
    StatementRetrievalUnavailableError,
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


# ---------------------------------------------------------------------------
# W16-CLASSA-MIXED — durable payment idempotency on money dispatch
#
# ``initiate_payment`` (POST {base}/transfers) is a real money-moving leg.
# It now claims a durable (payment_id, instruction_hash) record BEFORE
# transport via the shared in-package guard
# ``korenet_infrastructure.payment.idempotency`` (which loads the canonical
# ``services/shared/payment_idempotency.py::PaymentGuard``) and records
# acknowledged|rejected|indeterminate AFTER. payment_id is the caller's
# stable ``request.payment_id`` obligation identity; the full payment
# payload is claimed as the instruction so any mutation raises
# PaymentConflict (fail-closed) instead of minting a second payment.
# Guard unavailability or a duplicate/indeterminate claim refuses the
# dispatch — an unguarded ABSA transfer is never sent. Auth token fetches
# (``_http_post_form`` to /oauth2/token) and beneficiary validation are
# non-money and stay unguarded.
# ---------------------------------------------------------------------------
_IDEM = None
_IDEM_LOADED = False


def _payment_idempotency():
    """Lazily load the shared in-package idempotency helpers (W10 pattern)."""
    global _IDEM, _IDEM_LOADED
    if _IDEM_LOADED:
        return _IDEM
    _IDEM_LOADED = True
    try:
        from korenet_infrastructure.payment import idempotency as _idem_mod

        _IDEM = _idem_mod
    except Exception as exc:  # noqa: BLE001
        logger.warning("payment idempotency helpers unavailable: %s", exc)
        _IDEM = None
    return _IDEM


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

    def _http_post_form(
        self,
        url: str,
        form_data: dict,
        timeout: int = 10,
        basic_auth: Optional[tuple] = None,
    ) -> dict:
        headers = {
            "Content-Type": "application/x-www-form-urlencoded",
            "X-Sovereign-Version": VERSION,
        }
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
        """Obtain OAuth2 access token from ABSA API Marketplace."""
        if (
            self._oauth_token
            and self._token_expiry
            and datetime.now(timezone.utc) < self._token_expiry
        ):
            return

        # RFC 6749 default: client_secret_basic — credentials as the Basic
        # auth header, not in the form body.
        result = self._http_post_form(
            ABSA_AUTH_URL,
            {
                "grant_type": "client_credentials",
                "scope": "payments accounts payshap rtgs eft",
            },
            timeout=10,
            basic_auth=(self._client_id, self._client_secret),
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
            self._connectivity_error = None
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
            from .sovereign_override_gate import require_live_oauth_or_raise

            require_live_oauth_or_raise("ABSA", exc)
            self._oauth_token = "SOVEREIGN_OVERRIDE"
            self._connected = True
            self._mark_degraded(exc)
            return True

    def _guarded_payment_post(
        self,
        url: str,
        payload: dict,
        *,
        payment_id: str,
        token: str = "",
        timeout: int = 15,
    ) -> dict:
        """Claim→dispatch→finish around ``_http_post`` for money legs.

        Returns the ``_http_post`` result dict on a completed exchange; on
        guard unavailability or a refused claim returns an honest
        ``ok=False`` payload WITHOUT dispatching.
        """
        idem = _payment_idempotency()
        guard = idem.new_payment_guard() if idem is not None else None
        if guard is None:
            return {
                "status_code": 0,
                "ok": False,
                "body": {
                    "error": "IDEMPOTENCY_GUARD_UNAVAILABLE",
                    "detail": "Durable payment idempotency guard unavailable; refusing dispatch",
                },
            }
        leg_id = f"RAILPAY:ABSA:{payment_id}"
        instruction = {"rail": "ABSA", "url": url, "payload": payload}
        claim, claim_err = idem.claim_or_none(
            guard, leg_id, instruction, channel="banking-rail-absa"
        )
        cstatus = getattr(claim, "status", None) if claim is not None else None
        if claim is None or cstatus != "proceed":
            cdetail = (
                (getattr(claim, "detail", "") or claim_err or "")
                if claim is not None
                else (claim_err or "")
            )
            return {
                "status_code": 0,
                "ok": False,
                "body": {
                    "error": f"IDEMPOTENT_{str(cstatus or 'error').upper()}",
                    "detail": f"ABSA payment leg {leg_id} not dispatched: {cdetail}",
                },
            }
        result = self._http_post(url, payload, token=token, timeout=timeout)
        code = int(result.get("status_code") or 0)
        outcome = idem.http_status_outcome(code)
        idem.finish_leg(
            guard,
            leg_id,
            instruction,
            outcome,
            detail=f"http={code} ok={result.get('ok')}",
        )
        return result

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

        # W16-CLASSA-MIXED: durable claim→dispatch→finish (money leg).
        result = self._guarded_payment_post(
            f"{ABSA_API_BASE}/transfers",
            payment_payload,
            payment_id=request.payment_id,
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

    def fetch_statement(self, account, *, since=None, until=None):
        """Retrieve a normalised statement from the ABSA API Marketplace.

        Composes ``GET {base}/accounts/{account}/transactions`` with
        ``GET {base}/accounts/{account}/balance`` into a ``BankStatement`` so
        ABSA joins the per-bank ledger pull. ABSA returns no opening balance,
        so it is derived exactly as ``closing - net(entries)``.

        NOTE (Absa Access / OBIE): account-information reads on ABSA's real
        channel are consent-gated — a PSU authorises an
        ``account-access-consent`` once via SSO, after which the stored grant
        authorises reads. ``client_credentials`` alone is not sufficient; the
        consent grant must be established during bank onboarding.

        FAIL CLOSED: requires ``ABSA_CLIENT_ID`` / ``ABSA_CLIENT_SECRET``
        (sourced from Key Vault). Without them the account is skipped
        explicitly rather than producing empty events. A non-OK or malformed
        response raises so the puller records a pull error.
        """
        # Placeholder values pre-created in Key Vault so the CSI mount exists
        # before real credentials arrive. Treated as unset — never attempt
        # OAuth with placeholder material.
        sentinels = {"", "REPLACE_ME", "PENDING", "CHANGEME", "TBD"}
        # ABSA_ACCESS_TOKEN: a consent-issued bearer token stored in KV after
        # the one-time PSU SSO consent grant. When present it authorises
        # account reads directly and client_credentials is not needed.
        consent_token = os.environ.get("ABSA_ACCESS_TOKEN", "").strip()
        if consent_token and consent_token not in sentinels:
            token = consent_token
        else:
            if self._client_id in sentinels or self._client_secret in sentinels:
                raise StatementRetrievalUnavailableError(
                    "ABSA statement retrieval requires "
                    "ABSA_CLIENT_ID/ABSA_CLIENT_SECRET or a consent-issued "
                    "ABSA_ACCESS_TOKEN"
                )
            self._authenticate()
            token = self._oauth_token or ""

        from decimal import Decimal
        from urllib.parse import urlencode

        from .bank_ledger_ingestion import statement_from_api

        params = {}
        if since:
            params["fromDate"] = str(since)[:10]
        if until:
            params["toDate"] = str(until)[:10]
        query = f"?{urlencode(params)}" if params else ""
        tx = self._http_get(
            f"{ABSA_API_BASE}/accounts/{account}/transactions{query}", token=token
        )
        if not tx.get("ok"):
            raise ConnectionError(
                f"ABSA statement fetch failed for {account}: "
                f"HTTP {tx.get('status_code')} — {tx.get('body')}"
            )
        # Tolerate both a flat ``data`` envelope and the OBIE ``Data``
        # envelope (``Data.Transaction`` / ``Data.Balance``).
        tx_body = tx.get("body") or {}
        tx_data = tx_body.get("data") or tx_body.get("Data") or {}
        entries = (
            (
                tx_data.get("transactions")
                if "transactions" in tx_data
                else tx_data.get("Transaction")
            )
            if isinstance(tx_data, dict)
            else None
        )
        if not isinstance(entries, list):
            raise ConnectionError(f"ABSA transactions payload malformed for {account}")

        bal = self._http_get(f"{ABSA_API_BASE}/accounts/{account}/balance", token=token)
        if not bal.get("ok"):
            raise ConnectionError(
                f"ABSA balance fetch failed for {account}: HTTP {bal.get('status_code')}"
            )
        bal_body = bal.get("body") or {}
        bal_data = bal_body.get("data") or bal_body.get("Data") or {}
        closing = bal_data.get("currentBalance")
        currency = str(bal_data.get("currency") or "ZAR").upper()
        if closing is None:
            # OBIE shape: {"Balance": [{"Type": "...", "Amount": {"Amount": "x", "Currency": "ZAR"}}]}
            balances = bal_data.get("Balance")
            if isinstance(balances, list):
                for b in balances:
                    if not isinstance(b, dict):
                        continue
                    b_type = str(b.get("Type") or "").upper()
                    amt = b.get("Amount") or {}
                    if b_type in (
                        "CLOSINGAVAILABLE",
                        "CLOSINGBOOKED",
                        "INTERIMAVAILABLE",
                        "INTERIMBOOKED",
                        "EXPECTED",
                        "FORWARDAVAILABLE",
                    ) and isinstance(amt, dict):
                        closing = amt.get("Amount")
                        currency = str(amt.get("Currency") or currency).upper()
                        break
        if closing is None:
            raise ConnectionError(f"ABSA balance missing currentBalance for {account}")

        # ABSA exposes no opening balance; derive it exactly as closing - net(entries).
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
            source_channel="absa-api-marketplace",
            source_format="open-banking-json",
        )
