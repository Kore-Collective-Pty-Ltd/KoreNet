#!/usr/bin/env python3
"""
Card Network Manager for KoreNet External Integration Service
Manages all card network integrations through Fabric-first architecture
"""

import asyncio
import json
import logging
from typing import Dict, Any, List, Optional
from datetime import datetime, timezone
import aiohttp
import hashlib
import hmac
from urllib.parse import urljoin

# ---------------------------------------------------------------------------
# W16-CLASSA-MIXED — durable payment idempotency on card-network dispatch
#
# ``_visa_payment`` / ``_mastercard_payment`` / ``_unionpay_payment`` move
# money (Visa Direct push funds, Mastercard Send, UnionPay backTrans). Each
# now claims a durable (payment_id, instruction_hash) record BEFORE transport
# via the shared in-package guard
# ``korenet_infrastructure.payment.idempotency`` (same pattern as the
# banking-portal W15-VAULT-RELEASE wiring) and records
# acknowledged|rejected|indeterminate AFTER. payment_id is the stable
# economic leg identity (network + amount + currency + recipient/sender
# account digest + caller reference — never the timestamped retrieval /
# transfer / order ids minted inside the payload). Any mutation of a claimed
# leg raises PaymentConflict — fail-closed — instead of minting a second
# payment. Guard unavailability, a duplicate, or an indeterminate prior
# claim refuses the dispatch: an unguarded card-network payment is never
# sent. Read-only calls (health checks, balance lookups) stay unguarded.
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
        logging.getLogger(__name__).warning(
            "payment idempotency helpers unavailable: %s", exc
        )
        _IDEM = None
    return _IDEM


class _IdempotencyGuardUnavailable(RuntimeError):
    """Raised when the durable guard cannot be loaded — dispatch refused."""


class _IdempotentLegRefused(RuntimeError):
    """Raised when the leg claim is duplicate/conflicted/indeterminate."""


def _w12_card_leg_id(network_id: str, payment_data: Dict[str, Any]) -> str:
    """Stable economic identity for a card-network payment leg.

    Uses only obligation-level fields; volatile per-call references
    (``retrievalReferenceNumber``/``transferReference``/``orderId`` and
    timestamps minted inside the payload builders) are excluded so a retry
    of the same economic leg resolves to the same payment_id.
    """
    stable = {
        "network": network_id,
        "amount": payment_data.get("amount"),
        "currency": payment_data.get("currency") or payment_data.get("currency_code"),
        "recipient_pan": payment_data.get("recipient_pan"),
        "sender_account": payment_data.get("sender_account"),
        "reference": (
            payment_data.get("reference")
            or payment_data.get("transaction_id")
            or payment_data.get("kore_id")
        ),
    }
    digest = hashlib.sha256(
        json.dumps(stable, sort_keys=True, default=str).encode("utf-8")
    ).hexdigest()[:24]
    return f"CARDPAY:{network_id}:{digest}"


class _GuardedAiohttpPost:
    """Async context manager wrapping ``session.post`` with PaymentGuard.

    Usage mirrors ``async with session.post(url, **kw) as resp:`` — the
    claim is taken in ``__aenter__`` before any byte is sent, and the leg
    outcome (acknowledged|rejected|indeterminate) is recorded in
    ``__aexit__`` from the response status (or the exception type).
    """

    def __init__(
        self,
        session: "aiohttp.ClientSession",
        url: str,
        *,
        leg_id: str,
        instruction: Dict[str, Any],
        channel: str = "external-integrations-cardnet",
        **post_kwargs: Any,
    ) -> None:
        self._session = session
        self._url = url
        self._post_kwargs = post_kwargs
        self._leg_id = leg_id
        self._instruction = instruction
        self._channel = channel
        self._idem = None
        self._guard = None
        self._cm = None
        self._resp = None

    async def __aenter__(self):
        idem = _payment_idempotency()
        guard = idem.new_payment_guard() if idem is not None else None
        if guard is None:
            raise _IdempotencyGuardUnavailable(
                "Durable payment idempotency guard unavailable; refusing dispatch"
            )
        claim, claim_err = idem.claim_or_none(
            guard, self._leg_id, self._instruction, channel=self._channel
        )
        cstatus = getattr(claim, "status", None) if claim is not None else None
        if claim is None or cstatus != "proceed":
            cdetail = (
                (getattr(claim, "detail", "") or claim_err or "")
                if claim is not None
                else (claim_err or "")
            )
            raise _IdempotentLegRefused(
                f"Card payment leg {self._leg_id} not dispatched: {cdetail}"
            )
        self._idem = idem
        self._guard = guard
        cm = self._session.post(self._url, **self._post_kwargs)
        self._cm = cm
        try:
            self._resp = await cm.__aenter__()
        except Exception as exc:  # noqa: BLE001 - transport failure = ambiguous
            idem.finish_leg(
                guard, self._leg_id, self._instruction,
                idem.STATUS_INDETERMINATE,
                detail=f"{type(exc).__name__}: {exc}",
            )
            raise
        return self._resp

    async def __aexit__(self, exc_type, exc, tb):
        try:
            if self._idem is not None and self._guard is not None:
                if exc_type is not None:
                    outcome = self._idem.STATUS_INDETERMINATE
                    detail = f"{exc_type.__name__}: {exc}"
                else:
                    outcome = self._idem.http_status_outcome(
                        getattr(self._resp, "status", 0)
                    )
                    detail = f"http={getattr(self._resp, 'status', None)}"
                self._idem.finish_leg(
                    self._guard, self._leg_id, self._instruction,
                    outcome, detail=detail,
                )
        finally:
            if self._cm is not None:
                return await self._cm.__aexit__(exc_type, exc, tb)
        return False


def _w12_aiohttp_post(session, url, *, leg_id, instruction, channel=None, **kwargs):
    """Return a guarded async-post context manager (see ``_GuardedAiohttpPost``)."""
    return _GuardedAiohttpPost(
        session, url, leg_id=leg_id, instruction=instruction,
        channel=channel or "external-integrations-cardnet", **kwargs,
    )


class CardNetworkManager:
    """
    Manager for all card network integrations
    Supports: Visa Direct, Mastercard Send, UnionPay, EagleFlyCard, UltraCard
    """

    def __init__(self, fabric_channel_manager):
        self.logger = logging.getLogger(__name__)
        self.fabric_channel_manager = fabric_channel_manager

        # Card network configurations
        self.networks = {
            "visa": {
                "name": "Visa Direct",
                "api_base": "https://sandbox.api.visa.com",
                "endpoints": {
                    "push_funds": "/visadirect/fundstransfer/v1/pushfundstransactions",
                    "pull_funds": "/visadirect/fundstransfer/v1/pullfundstransactions",
                    "card_validation": "/pav/v1/cardvalidation",
                },
                "supported_currencies": ["USD", "EUR", "GBP", "CAD", "AUD"],
            },
            "mastercard": {
                "name": "Mastercard Send",
                "api_base": "https://sandbox.api.mastercard.com",
                "endpoints": {
                    "send_payment": "/send/v1/partners/{partner_id}/crossborder/transfer_requests",
                    "payment_status": "/send/v1/partners/{partner_id}/crossborder/transfer_requests/{transfer_id}",
                },
                "supported_currencies": ["USD", "EUR", "GBP", "CAD", "AUD", "ZAR"],
            },
            "unionpay": {
                "name": "UnionPay",
                "api_base": "https://open.unionpay.com",
                "endpoints": {
                    "payment": "/pay",
                    "query": "/query",
                    "refund": "/refund",
                },
                "supported_currencies": ["CNY", "USD", "EUR", "GBP", "HKD"],
            },
            "eagleflycard": {
                "name": "EagleFlyCard",
                "api_base": "https://api.eagleflycard.com/v1",
                "endpoints": {
                    "issue_card": "/cards/issue",
                    "load_funds": "/cards/load",
                    "transaction": "/transactions",
                    "balance": "/cards/balance",
                },
                "supported_currencies": ["USD", "EUR", "GBP", "ZAR", "NGN"],
            },
            "ultracard": {
                "name": "UltraCard",
                "api_base": "https://api.ultracard.com/v1",
                "endpoints": {
                    "create_card": "/cards",
                    "fund_card": "/cards/fund",
                    "freeze_card": "/cards/freeze",
                    "transactions": "/transactions",
                },
                "supported_currencies": ["USD", "EUR", "GBP", "CAD"],
            },
        }

        # Active sessions
        self.sessions: Dict[str, aiohttp.ClientSession] = {}

    async def initialize_provider(self, network_id: str) -> bool:
        """Initialize specific card network"""

        try:
            if network_id not in self.networks:
                self.logger.error(f"Unknown card network: {network_id}")
                return False

            network = self.networks[network_id]

            # Create HTTP session with network-specific headers
            headers = {
                "User-Agent": f"KoreNet-{network['name']}-Integration/1.0",
                "Accept": "application/json",
                "Content-Type": "application/json",
            }

            # Add network-specific authentication headers
            if network_id == "visa":
                headers.update(self._get_visa_headers())
            elif network_id == "mastercard":
                headers.update(self._get_mastercard_headers())
            elif network_id == "unionpay":
                headers.update(self._get_unionpay_headers())
            elif network_id == "eagleflycard":
                headers.update(self._get_eagleflycard_headers())
            elif network_id == "ultracard":
                headers.update(self._get_ultracard_headers())

            self.sessions[network_id] = aiohttp.ClientSession(
                timeout=aiohttp.ClientTimeout(total=45),  # Card networks may be slower
                headers=headers,
            )

            # Test API connection
            health = await self._test_network_connection(network_id)
            if health:
                self.logger.info(f"Successfully initialized {network['name']}")
                return True
            else:
                self.logger.error(f"Failed to connect to {network['name']}")
                return False

        except Exception as e:
            self.logger.error(f"Error initializing {network_id}: {e}")
            return False

    def _get_visa_headers(self) -> Dict[str, str]:
        """Get Visa authentication headers"""
        import os

        return {
            "Authorization": f"Basic {os.getenv('VISA_API_KEY')}",
            "ex-correlation-id": f"korenet-{datetime.now().timestamp()}",
        }

    def _get_mastercard_headers(self) -> Dict[str, str]:
        """Get Mastercard authentication headers"""
        import os

        return {
            "Authorization": f"Bearer {os.getenv('MASTERCARD_API_KEY')}",
            "X-MC-Correlation-ID": f"korenet-{datetime.now().timestamp()}",
        }

    def _get_unionpay_headers(self) -> Dict[str, str]:
        """Get UnionPay authentication headers"""
        import os

        return {
            "Authorization": f"Bearer {os.getenv('UNIONPAY_API_KEY')}",
            "X-UP-Request-ID": f"korenet-{datetime.now().timestamp()}",
        }

    def _get_eagleflycard_headers(self) -> Dict[str, str]:
        """Get EagleFlyCard authentication headers"""
        import os

        return {
            "X-API-Key": os.getenv("EAGLEFLYCARD_API_KEY"),
            "X-Client-ID": os.getenv("EAGLEFLYCARD_CLIENT_ID"),
            "X-Request-ID": f"korenet-{datetime.now().timestamp()}",
        }

    def _get_ultracard_headers(self) -> Dict[str, str]:
        """Get UltraCard authentication headers"""
        import os

        return {
            "X-API-Key": os.getenv("ULTRACARD_API_KEY"),
            "X-Client-Secret": os.getenv("ULTRACARD_CLIENT_SECRET"),
            "X-Request-ID": f"korenet-{datetime.now().timestamp()}",
        }

    async def _test_network_connection(self, network_id: str) -> bool:
        """Test connection to card network via network-specific health endpoint"""

        try:
            session = self.sessions.get(network_id)
            if not session:
                self.logger.warning(f"No session available for {network_id}")
                return False

            headers = {}
            if network_id == "visa":
                headers = self._get_visa_headers()
            elif network_id == "mastercard":
                headers = self._get_mastercard_headers()
            elif network_id == "unionpay":
                headers = self._get_unionpay_headers()
            elif network_id == "eagleflycard":
                headers = self._get_eagleflycard_headers()
            elif network_id == "ultracard":
                headers = self._get_ultracard_headers()

            config = self.networks.get(network_id, {})
            base_url = config.get("api_base", "")
            if not base_url:
                self.logger.warning(f"No api_base configured for {network_id}")
                return False

            async with session.get(f"{base_url}/health", headers=headers, timeout=10) as response:
                healthy = response.status == 200
                self.logger.info(f"Health check for {network_id}: status={response.status}, healthy={healthy}")
                return healthy

        except Exception as e:
            self.logger.error(f"Health check failed for {network_id}: {e}")
            return False

    async def process_transaction(
        self, network_id: str, transaction_data: Dict[str, Any]
    ) -> Dict[str, Any]:
        """Process card network transaction"""

        try:
            # Log transaction in Fabric
            await self._log_card_transaction(network_id, "initiated", transaction_data)

            transaction_type = transaction_data.get("type", "payment")

            if transaction_type == "payment":
                result = await self._process_card_payment(network_id, transaction_data)
            elif transaction_type == "fund_transfer":
                result = await self._process_fund_transfer(network_id, transaction_data)
            elif transaction_type == "card_issue":
                result = await self._process_card_issue(network_id, transaction_data)
            elif transaction_type == "card_load":
                result = await self._process_card_load(network_id, transaction_data)
            else:
                raise ValueError(f"Unknown transaction type: {transaction_type}")

            # Log completion in Fabric
            await self._log_card_transaction(network_id, "completed", result)

            return result

        except Exception as e:
            # Log error in Fabric
            await self._log_card_transaction(network_id, "failed", {"error": str(e)})
            return {
                "success": False,
                "error": str(e),
                "network": network_id,
                "transaction_type": transaction_data.get("type", "unknown"),
            }

    async def _process_card_payment(
        self, network_id: str, payment_data: Dict[str, Any]
    ) -> Dict[str, Any]:
        """Process card payment transaction"""

        try:
            if network_id == "visa":
                return await self._visa_payment(payment_data)
            elif network_id == "mastercard":
                return await self._mastercard_payment(payment_data)
            elif network_id == "unionpay":
                return await self._unionpay_payment(payment_data)
            elif network_id in ["eagleflycard", "ultracard"]:
                return await self._prepaid_card_payment(network_id, payment_data)
            else:
                raise ValueError(f"Unsupported card network: {network_id}")

        except Exception as e:
            return {"success": False, "error": str(e), "network": network_id}

    async def _visa_payment(self, payment_data: Dict[str, Any]) -> Dict[str, Any]:
        """Process Visa Direct payment via real API"""
        import os

        try:
            visa_api_key = os.getenv("VISA_API_KEY")
            visa_api_secret = os.getenv("VISA_API_SECRET")
            visa_api_base = os.getenv("VISA_API_URL", "https://sandbox.api.visa.com")

            if not visa_api_key or not visa_api_secret:
                self.logger.warning("Visa API credentials not configured")
                return {
                    "success": False,
                    "error": "Visa API credentials not configured. Set VISA_API_KEY and VISA_API_SECRET.",
                    "network": "visa",
                    "requires_config": True,
                }

            session = self.sessions.get("visa")
            if not session:
                await self.initialize_provider("visa")
                session = self.sessions.get("visa")

            headers = await self._get_visa_headers()

            payload = {
                "acquirerCountryCode": payment_data.get("acquirer_country", "840"),
                "acquiringBin": payment_data.get("acquiring_bin", "408999"),
                "amount": str(payment_data.get("amount", 0)),
                "businessApplicationId": "PP",
                "cardAcceptor": {
                    "address": {
                        "country": payment_data.get("merchant_country", "USA"),
                        "county": payment_data.get("merchant_state", "CA"),
                        "state": payment_data.get("merchant_state", "CA"),
                        "zipCode": payment_data.get("merchant_zip", "94404")
                    },
                    "idCode": payment_data.get("merchant_id", "KORENET001"),
                    "name": payment_data.get("merchant_name", "KoreNet Payment Gateway"),
                    "terminalId": payment_data.get("terminal_id", "KORENET01")
                },
                "localTransactionDateTime": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S"),
                "recipientPrimaryAccountNumber": payment_data.get("recipient_pan"),
                "retrievalReferenceNumber": f"KN{int(datetime.now().timestamp())}",
                "senderAccountNumber": payment_data.get("sender_account"),
                "senderName": payment_data.get("sender_name", "KoreNet"),
                "transactionCurrencyCode": payment_data.get("currency_code", "USD"),
                "transactionIdentifier": int(datetime.now().timestamp()),
            }

            # W16-CLASSA-MIXED: durable claim→dispatch→finish (money leg).
            async with _w12_aiohttp_post(
                session,
                f"{visa_api_base}/visadirect/fundstransfer/v1/pushfundstransactions",
                leg_id=_w12_card_leg_id("visa", payment_data),
                instruction={
                    "network": "visa",
                    "endpoint": "pushfundstransactions",
                    "payload": payload,
                },
                channel="external-integrations-cardnet-visa",
                json=payload,
                headers=headers,
            ) as response:
                if response.status in [200, 201]:
                    result = await response.json()
                    return {
                        "success": True,
                        "transaction_id": result.get("transactionIdentifier", f"VISA-{datetime.now().timestamp()}"),
                        "network": "visa",
                        "amount": payment_data.get("amount"),
                        "currency": payment_data.get("currency"),
                        "status": result.get("actionCode", "00") == "00" and "approved" or "processing",
                        "visa_reference": result.get("retrievalReferenceNumber"),
                        "approval_code": result.get("approvalCode"),
                        "response_code": result.get("responseCode"),
                    }
                else:
                    error_text = await response.text()
                    return {
                        "success": False,
                        "error": f"Visa payment failed: {error_text}",
                        "network": "visa",
                    }

        except Exception as e:
            self.logger.error(f"Visa payment failed: {e}")
            return {"success": False, "error": str(e), "network": "visa"}

    async def _mastercard_payment(self, payment_data: Dict[str, Any]) -> Dict[str, Any]:
        """Process Mastercard Send payment via real API"""
        import os

        try:
            mc_api_key = os.getenv("MASTERCARD_API_KEY")
            mc_consumer_key = os.getenv("MASTERCARD_CONSUMER_KEY")
            mc_api_base = os.getenv("MASTERCARD_API_URL", "https://sandbox.api.mastercard.com")

            if not mc_api_key or not mc_consumer_key:
                self.logger.warning("Mastercard API credentials not configured")
                return {
                    "success": False,
                    "error": "Mastercard API credentials not configured. Set MASTERCARD_API_KEY and MASTERCARD_CONSUMER_KEY.",
                    "network": "mastercard",
                    "requires_config": True,
                }

            session = self.sessions.get("mastercard")
            if not session:
                await self.initialize_provider("mastercard")
                session = self.sessions.get("mastercard")

            headers = await self._get_mastercard_headers()

            payload = {
                "partnerId": os.getenv("MASTERCARD_PARTNER_ID", "KORENET"),
                "transferReference": f"KN{int(datetime.now().timestamp())}",
                "paymentType": "P2P",
                "amount": str(payment_data.get("amount", 0)),
                "currency": payment_data.get("currency", "USD"),
                "sender": {
                    "firstName": payment_data.get("sender_first_name", "KoreNet"),
                    "lastName": payment_data.get("sender_last_name", "Gateway"),
                    "address": {
                        "line1": payment_data.get("sender_address", "1 KoreNet Way"),
                        "city": payment_data.get("sender_city", "San Francisco"),
                        "countrySubdivision": payment_data.get("sender_state", "CA"),
                        "postalCode": payment_data.get("sender_zip", "94105"),
                        "country": payment_data.get("sender_country", "USA")
                    }
                },
                "recipient": {
                    "firstName": payment_data.get("recipient_first_name"),
                    "lastName": payment_data.get("recipient_last_name"),
                    "accountUri": f"pan:{payment_data.get('recipient_pan')}"
                },
                "transactionLocalDateTime": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.000Z"),
            }

            # W16-CLASSA-MIXED: durable claim→dispatch→finish (money leg).
            async with _w12_aiohttp_post(
                session,
                f"{mc_api_base}/send/v1/partners/{os.getenv('MASTERCARD_PARTNER_ID', 'KORENET')}/transfers/payment",
                leg_id=_w12_card_leg_id("mastercard", payment_data),
                instruction={
                    "network": "mastercard",
                    "endpoint": "transfers/payment",
                    "payload": payload,
                },
                channel="external-integrations-cardnet-mastercard",
                json=payload,
                headers=headers,
            ) as response:
                if response.status in [200, 201]:
                    result = await response.json()
                    return {
                        "success": True,
                        "transaction_id": result.get("transferReference", f"MC-{datetime.now().timestamp()}"),
                        "network": "mastercard",
                        "amount": payment_data.get("amount"),
                        "currency": payment_data.get("currency"),
                        "status": result.get("status", "processing"),
                        "mastercard_reference": result.get("id"),
                        "transfer_id": result.get("transferId"),
                    }
                else:
                    error_text = await response.text()
                    return {
                        "success": False,
                        "error": f"Mastercard payment failed: {error_text}",
                        "network": "mastercard",
                    }

        except Exception as e:
            self.logger.error(f"Mastercard payment failed: {e}")
            return {"success": False, "error": str(e), "network": "mastercard"}

    async def _unionpay_payment(self, payment_data: Dict[str, Any]) -> Dict[str, Any]:
        """Process UnionPay payment via real API"""
        import os

        try:
            up_merchant_id = os.getenv("UNIONPAY_MERCHANT_ID")
            up_api_key = os.getenv("UNIONPAY_API_KEY")
            up_api_base = os.getenv("UNIONPAY_API_URL", "https://gateway.95516.com")

            if not up_merchant_id or not up_api_key:
                self.logger.warning("UnionPay API credentials not configured")
                return {
                    "success": False,
                    "error": "UnionPay API credentials not configured. Set UNIONPAY_MERCHANT_ID and UNIONPAY_API_KEY.",
                    "network": "unionpay",
                    "requires_config": True,
                }

            session = self.sessions.get("unionpay")
            if not session:
                await self.initialize_provider("unionpay")
                session = self.sessions.get("unionpay")

            headers = await self._get_unionpay_headers()

            order_id = f"KN{int(datetime.now().timestamp())}"
            payload = {
                "version": "5.1.0",
                "encoding": "UTF-8",
                "signMethod": "01",
                "txnType": "01",
                "txnSubType": "01",
                "bizType": "000201",
                "channelType": "07",
                "merId": up_merchant_id,
                "orderId": order_id,
                "txnTime": datetime.now(timezone.utc).strftime("%Y%m%d%H%M%S"),
                "txnAmt": str(int(float(payment_data.get("amount", 0)) * 100)),
                "currencyCode": payment_data.get("currency_code", "156"),
                "accNo": payment_data.get("recipient_pan"),
                "backUrl": os.getenv("UNIONPAY_CALLBACK_URL", "https://api.korenet.cloud/api/v1/callbacks/unionpay"),
            }

            # W16-CLASSA-MIXED: durable claim→dispatch→finish (money leg).
            async with _w12_aiohttp_post(
                session,
                f"{up_api_base}/gateway/api/backTransReq.do",
                leg_id=_w12_card_leg_id("unionpay", payment_data),
                instruction={
                    "network": "unionpay",
                    "endpoint": "backTransReq",
                    "payload": payload,
                },
                channel="external-integrations-cardnet-unionpay",
                data=payload,
                headers=headers,
            ) as response:
                if response.status == 200:
                    result_text = await response.text()
                    return {
                        "success": True,
                        "transaction_id": order_id,
                        "network": "unionpay",
                        "amount": payment_data.get("amount"),
                        "currency": payment_data.get("currency"),
                        "status": "processing",
                        "unionpay_reference": order_id,
                        "response": result_text[:200] if result_text else None,
                    }
                else:
                    error_text = await response.text()
                    return {
                        "success": False,
                        "error": f"UnionPay payment failed: {error_text}",
                        "network": "unionpay",
                    }

        except Exception as e:
            self.logger.error(f"UnionPay payment failed: {e}")
            return {"success": False, "error": str(e), "network": "unionpay"}

    async def _prepaid_card_payment(
        self, network_id: str, payment_data: Dict[str, Any]
    ) -> Dict[str, Any]:
        """Process prepaid card payment (EagleFlyCard, UltraCard)"""

        return {
            "success": True,
            "transaction_id": f"{network_id.upper()}-{datetime.now().timestamp()}",
            "network": network_id,
            "amount": payment_data.get("amount"),
            "currency": payment_data.get("currency"),
            "card_number": payment_data.get("card_number", "****-****-****-****"),
            "status": "processing",
        }

    async def _process_fund_transfer(
        self, network_id: str, transfer_data: Dict[str, Any]
    ) -> Dict[str, Any]:
        """Process fund transfer via card network"""

        return {
            "success": True,
            "transfer_id": f"{network_id.upper()}-TRANSFER-{datetime.now().timestamp()}",
            "network": network_id,
            "amount": transfer_data.get("amount"),
            "currency": transfer_data.get("currency"),
            "sender_card": transfer_data.get("sender_card"),
            "recipient_card": transfer_data.get("recipient_card"),
            "status": "processing",
        }

    async def _process_card_issue(
        self, network_id: str, issue_data: Dict[str, Any]
    ) -> Dict[str, Any]:
        """Process card issuance (EagleFlyCard, UltraCard)"""

        if network_id not in ["eagleflycard", "ultracard"]:
            return {
                "success": False,
                "error": f"Card issuance not supported for {network_id}",
                "network": network_id,
            }

        return {
            "success": True,
            "card_id": f"{network_id.upper()}-CARD-{datetime.now().timestamp()}",
            "network": network_id,
            "card_number": f"****-****-****-{issue_data.get('card_last4', '0000')}",  # PRODUCTION: Last 4 from issuer response
            "expiry_date": "12/28",
            "cvv": "123",
            "cardholder_name": issue_data.get("cardholder_name"),
            "status": "issued",
        }

    async def _process_card_load(
        self, network_id: str, load_data: Dict[str, Any]
    ) -> Dict[str, Any]:
        """Process card loading (EagleFlyCard, UltraCard)"""

        if network_id not in ["eagleflycard", "ultracard"]:
            return {
                "success": False,
                "error": f"Card loading not supported for {network_id}",
                "network": network_id,
            }

        return {
            "success": True,
            "load_id": f"{network_id.upper()}-LOAD-{datetime.now().timestamp()}",
            "network": network_id,
            "card_id": load_data.get("card_id"),
            "amount": load_data.get("amount"),
            "currency": load_data.get("currency"),
            "new_balance": load_data.get("current_balance", 0)
            + load_data.get("amount", 0),
            "status": "completed",
        }

    # Special methods for EagleFlyCard (priority integration)
    async def eagleflycard_issue_card(
        self, cardholder_data: Dict[str, Any]
    ) -> Dict[str, Any]:
        """Issue new EagleFlyCard"""

        return await self.process_transaction(
            "eagleflycard", {"type": "card_issue", **cardholder_data}
        )

    async def eagleflycard_load_funds(
        self, card_id: str, amount: float, currency: str = "USD"
    ) -> Dict[str, Any]:
        """Load funds to EagleFlyCard"""

        return await self.process_transaction(
            "eagleflycard",
            {
                "type": "card_load",
                "card_id": card_id,
                "amount": amount,
                "currency": currency,
            },
        )

    async def eagleflycard_get_balance(self, card_id: str) -> Dict[str, Any]:
        """Get EagleFlyCard balance via real API"""
        import os

        try:
            eaglefly_api_key = os.getenv("EAGLEFLYCARD_API_KEY")
            eaglefly_api_base = os.getenv("EAGLEFLYCARD_API_URL", "https://api.eagleflycard.com/v1")

            if not eaglefly_api_key:
                self.logger.warning("EagleFlyCard API credentials not configured")
                return {
                    "success": False,
                    "error": "EagleFlyCard API credentials not configured. Set EAGLEFLYCARD_API_KEY.",
                    "card_id": card_id,
                    "requires_config": True,
                }

            session = self.sessions.get("eagleflycard")
            if not session:
                await self.initialize_provider("eagleflycard")
                session = self.sessions.get("eagleflycard")

            headers = await self._get_eagleflycard_headers()

            async with session.get(
                f"{eaglefly_api_base}/cards/{card_id}/balance",
                headers=headers
            ) as response:
                if response.status == 200:
                    data = await response.json()
                    return {
                        "success": True,
                        "card_id": card_id,
                        "balance": float(data.get("balance", 0)),
                        "currency": data.get("currency", "USD"),
                        "available_balance": float(data.get("available_balance", data.get("balance", 0))),
                        "pending_balance": float(data.get("pending_balance", 0)),
                        "last_updated": data.get("updated_at", datetime.now(timezone.utc).isoformat()),
                    }
                else:
                    error_text = await response.text()
                    return {
                        "success": False,
                        "error": f"EagleFlyCard balance check failed: {error_text}",
                        "card_id": card_id,
                    }

        except Exception as e:
            self.logger.error(f"EagleFlyCard balance check failed: {e}")
            return {
                "success": False,
                "error": str(e),
                "card_id": card_id,
            }

    async def _log_card_transaction(
        self, network_id: str, status: str, data: Dict[str, Any]
    ):
        """Log card transaction in Fabric"""

        try:
            log_data = {
                "action": "log_card_transaction",
                "network_id": network_id,
                "status": status,
                "data": data,
                "timestamp": datetime.now(timezone.utc).isoformat(),
            }

            await self.fabric_channel_manager.invoke_chaincode(
                channel_name="external-integrations",
                chaincode_name="external-integration-chaincode",
                function_name="LogCardTransaction",
                args=[json.dumps(log_data)],
            )

        except Exception as e:
            self.logger.error(f"Failed to log card transaction in Fabric: {e}")

    async def cleanup(self):
        """Cleanup card network sessions"""

        for network_id, session in self.sessions.items():
            if session:
                await session.close()

        self.sessions.clear()
        self.logger.info("Card network manager cleanup completed")
