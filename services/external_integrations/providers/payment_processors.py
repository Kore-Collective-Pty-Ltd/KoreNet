#!/usr/bin/env python3
"""
Payment Processor Manager for KoreNet External Integration Service
Manages all payment processor integrations through Fabric-first architecture
"""

import asyncio
import json
import logging
import re
from typing import Dict, Any, List, Optional
from datetime import datetime, timezone
import aiohttp
import hashlib
import hmac
from urllib.parse import urljoin

# ---------------------------------------------------------------------------
# W15-VAULT-RELEASE — durable payment idempotency on processor dispatches
#
# Every money-moving POST below (Razorpay order/refund, Stripe
# payment_intent, Paystack initialize, Flutterwave payment, VertoFX
# transfer) now claims a durable (payment_id, instruction_hash) record via
# the shared PaymentGuard (``Scripts/payment_idempotency.py``, reached
# through ``korenet_infrastructure.payment.idempotency`` when that package
# is importable) BEFORE the aiohttp dispatch and records
# acknowledged|rejected|indeterminate AFTER. payment_id is the stable
# economic leg identity (transaction_id/reference when supplied, else a
# hash of the economic fields — never timestamps or run ids); the full
# instruction is claimed so any mutation raises PaymentConflict
# (fail-closed). Duplicate -> refused; indeterminate -> reconcile, never
# auto-resubmit. Guard unavailability refuses the dispatch — an unguarded
# payment is never sent. Read-only GETs (health checks, payment lookups,
# signature verification fetches) pass through unguarded.
# ---------------------------------------------------------------------------
_IDEM_GUARD = None
_IDEM_GUARD_FAILED = False
_IDEM_VOLATILE_KEY = re.compile(
    r"(?i)(timestamp|time$|uuid|nonce|signature|lick|idempot|request_?id|"
    r"trace|correlation|x[-_])"  # W16: was "x[-_]|" — empty branch matched every key
)
_STATUS_ACK = "acknowledged"
_STATUS_REJ = "rejected"
_STATUS_IND = "indeterminate"


class _IdemRefused(RuntimeError):
    """Raised when the idempotency claim refuses a processor dispatch."""


def _idem_guard():
    """Lazily build the shared PaymentGuard, or None when unavailable."""
    global _IDEM_GUARD, _IDEM_GUARD_FAILED
    if _IDEM_GUARD is not None or _IDEM_GUARD_FAILED:
        return _IDEM_GUARD
    try:
        from korenet_infrastructure.payment import idempotency as _idem_mod

        _IDEM_GUARD = _idem_mod.new_payment_guard()
    except Exception:  # noqa: BLE001
        try:
            import payment_idempotency as _pi

            _IDEM_GUARD = _pi.PaymentGuard()
        except Exception:  # noqa: BLE001
            _IDEM_GUARD = None
    _IDEM_GUARD_FAILED = _IDEM_GUARD is None
    return _IDEM_GUARD


class _GuardedAiohttpPost:
    """``async with`` wrapper around ``session.post`` with claim→finish."""

    def __init__(self, mgr, session, url, payment_id, instruction, **kwargs):
        self._mgr = mgr
        self._session = session
        self._url = url
        self._pid = payment_id
        self._instr = instruction
        self._kwargs = kwargs
        self._guard = None
        self._resp = None

    async def __aenter__(self):
        g = _idem_guard()
        if g is None:
            raise _IdemRefused(
                f"{self._pid}: payment idempotency guard unavailable — "
                "refusing unguarded dispatch"
            )
        claim = g.claim(self._pid, self._instr, channel="payment-processor")
        cstatus = getattr(claim, "status", None)
        if cstatus == "duplicate":
            raise _IdemRefused(
                f"{self._pid}: {getattr(claim, 'detail', '') or 'already dispatched — refusing duplicate'}"
            )
        if cstatus == "indeterminate":
            raise _IdemRefused(
                f"{self._pid}: {getattr(claim, 'detail', '') or 'prior outcome unknown — reconcile, never auto-resubmit'}"
            )
        self._guard = g
        try:
            self._resp = await self._session.post(self._url, **self._kwargs)
        except Exception as exc:  # noqa: BLE001 - transport failure = ambiguous
            self._finish(_STATUS_IND, f"{type(exc).__name__}: {exc}")
            raise
        return self._resp

    def _finish(self, outcome, detail=""):
        try:
            self._guard.finish(self._pid, self._instr, outcome, detail=detail[:500])
        except Exception:  # noqa: BLE001 - audit must never break dispatch
            pass

    async def __aexit__(self, exc_type, exc, tb):
        if exc_type is not None:
            self._finish(_STATUS_IND, f"{exc_type.__name__}: {exc}")
            return False
        code = getattr(self._resp, "status", 0) or 0
        if code >= 500:
            self._finish(_STATUS_IND, f"HTTP {code}")
        elif 400 <= code < 500:
            self._finish(_STATUS_REJ, f"HTTP {code}")
        else:
            self._finish(_STATUS_ACK, f"HTTP {code}")
        return False


class PaymentProcessorManager:
    """
    Manager for all payment processor integrations
    Supports: Stripe, Paystack, Flutterwave, VertoFX
    """

    def __init__(self, fabric_channel_manager):
        self.logger = logging.getLogger(__name__)
        self.fabric_channel_manager = fabric_channel_manager

        # Payment processor configurations
        self.processors = {
            "razorpay": {
                "name": "Razorpay",
                "api_base": "https://api.razorpay.com/v1",
                "supported_currencies": ["INR", "USD", "EUR", "GBP", "ZAR"],
                "supported_methods": ["card", "upi", "netbanking", "wallet", "bank_transfer"],
            },
            "stripe": {
                "name": "Stripe",
                "api_base": "https://api.stripe.com/v1",
                "supported_currencies": ["USD", "EUR", "GBP", "CAD", "AUD", "ZAR"],
                "supported_methods": ["card", "bank_transfer", "wallet"],
            },
            "paystack": {
                "name": "Paystack",
                "api_base": "https://api.paystack.co",
                "supported_currencies": ["NGN", "USD", "GHS", "ZAR", "KES"],
                "supported_methods": ["card", "bank_transfer", "mobile_money", "ussd"],
            },
            "flutterwave": {
                "name": "Flutterwave",
                "api_base": "https://api.flutterwave.com/v3",
                "supported_currencies": [
                    "NGN",
                    "USD",
                    "EUR",
                    "GBP",
                    "CAD",
                    "KES",
                    "UGX",
                    "ZAR",
                ],
                "supported_methods": [
                    "card",
                    "bank_transfer",
                    "mobile_money",
                    "crypto",
                ],
            },
            "vertofx": {
                "name": "VertoFX",
                "api_base": "https://api.vertofx.com/v1",
                "supported_currencies": ["USD", "EUR", "GBP", "ZAR", "NGN"],
                "supported_methods": ["bank_transfer", "swift", "local_transfer"],
            },
        }

        # Active sessions
        self.sessions: Dict[str, aiohttp.ClientSession] = {}

    # -- W15 idempotent dispatch helpers ----------------------------------

    @staticmethod
    def _leg_ids(kind: str, data: Dict[str, Any]):
        """Stable (payment_id, instruction) for a processor dispatch leg."""
        txn = (
            data.get("transaction_id")
            or data.get("payment_id")
            or data.get("reference")
            or data.get("tx_ref")
        )
        if txn:
            pid = f"PMP:{kind}:{txn}"
        else:
            economic = {
                k: data.get(k)
                for k in (
                    "amount", "currency", "customer_email", "customer_name",
                    "recipient_name", "recipient_account", "recipient_bank",
                    "payment_method", "description",
                )
                if data.get(k) is not None
            }
            canon = json.dumps(
                {"kind": kind, "e": economic}, sort_keys=True, default=str
            )
            pid = f"PMP:{kind}:{hashlib.sha256(canon.encode('utf-8')).hexdigest()[:20]}"
        instruction = {
            "processor_kind": kind,
            "transaction": {
                k: v for k, v in dict(data).items()
                if not _IDEM_VOLATILE_KEY.search(str(k))
            },
        }
        return pid, instruction

    def _guarded_post(self, session, url, *, kind, leg_data, **kwargs):
        """Return an async-with POST wrapper with durable claim→finish."""
        pid, instruction = self._leg_ids(kind, leg_data)
        return _GuardedAiohttpPost(
            self, session, url, pid, instruction, **kwargs
        )

    async def initialize_provider(self, processor_id: str) -> bool:
        """Initialize specific payment processor"""

        try:
            if processor_id not in self.processors:
                self.logger.error(f"Unknown payment processor: {processor_id}")
                return False

            processor = self.processors[processor_id]

            # Create HTTP session with processor-specific headers
            headers = {
                "User-Agent": f"KoreNet-{processor['name']}-Integration/1.0",
                "Accept": "application/json",
                "Content-Type": "application/json",
            }

            # Add processor-specific authentication headers
            if processor_id == "razorpay":
                import base64
                key_id = self._get_api_key("razorpay")
                key_secret = self._get_api_secret("razorpay")
                credentials = base64.b64encode(f"{key_id}:{key_secret}".encode()).decode()
                headers["Authorization"] = f"Basic {credentials}"
            elif processor_id == "stripe":
                headers["Authorization"] = f"Bearer {self._get_api_key(processor_id)}"
            elif processor_id in ["paystack", "flutterwave"]:
                headers["Authorization"] = f"Bearer {self._get_api_key(processor_id)}"
            elif processor_id == "vertofx":
                headers["X-API-Key"] = self._get_api_key(processor_id)

            self.sessions[processor_id] = aiohttp.ClientSession(
                timeout=aiohttp.ClientTimeout(total=30), headers=headers
            )

            # Test API connection
            health = await self._test_processor_connection(processor_id)
            if health:
                self.logger.info(f"Successfully initialized {processor['name']}")
                return True
            else:
                self.logger.error(f"Failed to connect to {processor['name']}")
                return False

        except Exception as e:
            self.logger.error(f"Error initializing {processor_id}: {e}")
            return False

    def _get_api_key(self, processor_id: str) -> str:
        """Get API key for payment processor"""

        import os

        key_mapping = {
            "razorpay": "RAZORPAY_KEY_ID",
            "stripe": "STRIPE_SECRET_KEY",
            "paystack": "PAYSTACK_SECRET_KEY",
            "flutterwave": "FLUTTERWAVE_SECRET_KEY",
            "vertofx": "VERTOFX_API_KEY",
        }

        return os.getenv(key_mapping.get(processor_id), "")

    def _get_api_secret(self, processor_id: str) -> str:
        """Get API secret for payment processor"""

        import os

        secret_mapping = {
            "razorpay": "RAZORPAY_KEY_SECRET",
        }

        return os.getenv(secret_mapping.get(processor_id), "")

    async def _test_processor_connection(self, processor_id: str) -> bool:
        """Test connection to payment processor"""

        try:
            processor = self.processors[processor_id]
            session = self.sessions[processor_id]

            # Processor-specific health check endpoints
            health_endpoints = {
                "razorpay": "/payments?count=1",
                "stripe": "/account",
                "paystack": "/bank",
                "flutterwave": "/banks/NG",
                "vertofx": "/health",
            }

            endpoint = health_endpoints.get(processor_id, "/")

            async with session.get(
                urljoin(processor["api_base"], endpoint)
            ) as response:
                return response.status in [200, 201]

        except Exception as e:
            self.logger.error(f"Health check failed for {processor_id}: {e}")
            return False

    async def process_transaction(
        self, processor_id: str, transaction_data: Dict[str, Any]
    ) -> Dict[str, Any]:
        """Process payment transaction"""

        try:
            # Log transaction in Fabric
            await self._log_payment_transaction(
                processor_id, "initiated", transaction_data
            )

            transaction_type = transaction_data.get("type", "payment")

            if transaction_type == "payment":
                result = await self._process_payment(processor_id, transaction_data)
            elif transaction_type == "payout":
                result = await self._process_payout(processor_id, transaction_data)
            elif transaction_type == "refund":
                result = await self._process_refund(processor_id, transaction_data)
            elif transaction_type == "transfer":
                result = await self._process_transfer(processor_id, transaction_data)
            else:
                raise ValueError(f"Unknown transaction type: {transaction_type}")

            # Log completion in Fabric
            await self._log_payment_transaction(processor_id, "completed", result)

            return result

        except Exception as e:
            # Log error in Fabric
            await self._log_payment_transaction(
                processor_id, "failed", {"error": str(e)}
            )
            return {
                "success": False,
                "error": str(e),
                "processor": processor_id,
                "transaction_type": transaction_data.get("type", "unknown"),
            }

    async def _process_payment(
        self, processor_id: str, payment_data: Dict[str, Any]
    ) -> Dict[str, Any]:
        """Process payment transaction"""

        try:
            session = self.sessions[processor_id]
            processor = self.processors[processor_id]

            # Processor-specific payment processing
            if processor_id == "razorpay":
                return await self._razorpay_payment(session, payment_data)
            elif processor_id == "stripe":
                return await self._stripe_payment(session, payment_data)
            elif processor_id == "paystack":
                return await self._paystack_payment(session, payment_data)
            elif processor_id == "flutterwave":
                return await self._flutterwave_payment(session, payment_data)
            elif processor_id == "vertofx":
                return await self._vertofx_payment(session, payment_data)
            else:
                raise ValueError(f"Unsupported processor: {processor_id}")

        except Exception as e:
            return {"success": False, "error": str(e), "processor": processor_id}

    async def _razorpay_payment(
        self, session: aiohttp.ClientSession, payment_data: Dict[str, Any]
    ) -> Dict[str, Any]:
        """Process Razorpay payment - create order then verify"""

        # Step 1: Create Razorpay Order
        amount_paise = int(payment_data.get("amount", 0) * 100)  # Convert to paise
        order_data = {
            "amount": amount_paise,
            "currency": payment_data.get("currency", "INR").upper(),
            "receipt": payment_data.get(
                "transaction_id", f"KORE-RZP-{datetime.now().timestamp()}"
            ),
            "notes": {
                "korenet_transaction_id": payment_data.get("transaction_id", ""),
                "customer_email": payment_data.get("customer_email", ""),
                "description": payment_data.get("description", "KoreNet Payment"),
            },
        }

        async with self._guarded_post(
            session,
            "https://api.razorpay.com/v1/orders",
            kind="razorpay-order",
            leg_data=payment_data,
            json=order_data,
        ) as response:
            result = await response.json()

            if response.status == 200:
                return {
                    "success": True,
                    "order_id": result["id"],
                    "amount": payment_data.get("amount"),
                    "amount_paise": amount_paise,
                    "currency": result.get("currency", payment_data.get("currency")),
                    "receipt": result.get("receipt"),
                    "status": result.get("status", "created"),
                    "processor": "razorpay",
                }
            else:
                return {
                    "success": False,
                    "error": result.get("error", {}).get(
                        "description", "Razorpay order creation failed"
                    ),
                    "processor": "razorpay",
                }

    async def razorpay_verify_payment(
        self, payment_id: str, order_id: str, signature: str
    ) -> Dict[str, Any]:
        """Verify Razorpay payment signature"""

        try:
            key_secret = self._get_api_secret("razorpay")
            message = f"{order_id}|{payment_id}"
            expected_signature = hmac.new(
                key_secret.encode(), message.encode(), hashlib.sha256
            ).hexdigest()

            if hmac.compare_digest(signature, expected_signature):
                # Fetch payment details for confirmation
                session = self.sessions.get("razorpay")
                if session:
                    async with session.get(
                        f"https://api.razorpay.com/v1/payments/{payment_id}"
                    ) as resp:
                        payment_details = await resp.json()
                        return {
                            "success": True,
                            "verified": True,
                            "payment_id": payment_id,
                            "order_id": order_id,
                            "amount": payment_details.get("amount", 0) / 100,
                            "currency": payment_details.get("currency", "INR"),
                            "method": payment_details.get("method", "unknown"),
                            "status": payment_details.get("status", "captured"),
                            "email": payment_details.get("email", ""),
                            "contact": payment_details.get("contact", ""),
                            "processor": "razorpay",
                        }
                return {
                    "success": True,
                    "verified": True,
                    "payment_id": payment_id,
                    "order_id": order_id,
                    "processor": "razorpay",
                }
            else:
                return {
                    "success": False,
                    "verified": False,
                    "error": "Payment signature verification failed",
                    "processor": "razorpay",
                }
        except Exception as e:
            return {
                "success": False,
                "verified": False,
                "error": str(e),
                "processor": "razorpay",
            }

    async def razorpay_refund(
        self, payment_id: str, amount: Optional[float] = None, notes: Optional[Dict] = None
    ) -> Dict[str, Any]:
        """Process Razorpay refund"""

        try:
            session = self.sessions.get("razorpay")
            if not session:
                return {"success": False, "error": "Razorpay session not initialized"}

            refund_data: Dict[str, Any] = {}
            if amount is not None:
                refund_data["amount"] = int(amount * 100)  # Convert to paise
            if notes:
                refund_data["notes"] = notes

            async with self._guarded_post(
                session,
                f"https://api.razorpay.com/v1/payments/{payment_id}/refund",
                kind="razorpay-refund",
                leg_data={"payment_id": payment_id, "amount": amount, "notes": notes},
                json=refund_data,
            ) as response:
                result = await response.json()

                if response.status == 200:
                    return {
                        "success": True,
                        "refund_id": result.get("id"),
                        "payment_id": payment_id,
                        "amount": result.get("amount", 0) / 100,
                        "currency": result.get("currency", "INR"),
                        "status": result.get("status", "processed"),
                        "processor": "razorpay",
                    }
                else:
                    return {
                        "success": False,
                        "error": result.get("error", {}).get(
                            "description", "Razorpay refund failed"
                        ),
                        "processor": "razorpay",
                    }
        except Exception as e:
            return {"success": False, "error": str(e), "processor": "razorpay"}

    async def _stripe_payment(
        self, session: aiohttp.ClientSession, payment_data: Dict[str, Any]
    ) -> Dict[str, Any]:
        """Process Stripe payment"""

        stripe_data = {
            "amount": int(payment_data.get("amount", 0) * 100),  # Convert to cents
            "currency": payment_data.get("currency", "usd").lower(),
            "payment_method": payment_data.get("payment_method"),
            "confirmation_method": "manual",
            "confirm": True,
            "metadata": {
                "korenet_transaction_id": payment_data.get("transaction_id", ""),
                "customer_email": payment_data.get("customer_email", ""),
            },
        }

        async with self._guarded_post(
            session,
            "https://api.stripe.com/v1/payment_intents",
            kind="stripe-payment-intent",
            leg_data=payment_data,
            data=stripe_data,
        ) as response:
            result = await response.json()

            if response.status == 200:
                return {
                    "success": True,
                    "payment_id": result["id"],
                    "status": result["status"],
                    "amount": payment_data.get("amount"),
                    "currency": payment_data.get("currency"),
                    "processor": "stripe",
                }
            else:
                return {
                    "success": False,
                    "error": result.get("error", {}).get("message", "Unknown error"),
                    "processor": "stripe",
                }

    async def _paystack_payment(
        self, session: aiohttp.ClientSession, payment_data: Dict[str, Any]
    ) -> Dict[str, Any]:
        """Process Paystack payment"""

        paystack_data = {
            "amount": int(payment_data.get("amount", 0) * 100),  # Convert to kobo
            "currency": payment_data.get("currency", "NGN"),
            "email": payment_data.get("customer_email"),
            "reference": payment_data.get(
                "transaction_id", f"KORE-{datetime.now().timestamp()}"
            ),
            "metadata": {
                "korenet_transaction_id": payment_data.get("transaction_id", "")
            },
        }

        async with self._guarded_post(
            session,
            "https://api.paystack.co/transaction/initialize",
            kind="paystack-initialize",
            leg_data=payment_data,
            json=paystack_data,
        ) as response:
            result = await response.json()

            if response.status == 200 and result.get("status"):
                return {
                    "success": True,
                    "payment_id": result["data"]["reference"],
                    "payment_url": result["data"]["authorization_url"],
                    "status": "pending",
                    "amount": payment_data.get("amount"),
                    "currency": payment_data.get("currency"),
                    "processor": "paystack",
                }
            else:
                return {
                    "success": False,
                    "error": result.get("message", "Unknown error"),
                    "processor": "paystack",
                }

    async def _flutterwave_payment(
        self, session: aiohttp.ClientSession, payment_data: Dict[str, Any]
    ) -> Dict[str, Any]:
        """Process Flutterwave payment"""

        flutterwave_data = {
            "tx_ref": payment_data.get(
                "transaction_id", f"KORE-FLW-{datetime.now().timestamp()}"
            ),
            "amount": payment_data.get("amount", 0),
            "currency": payment_data.get("currency", "NGN"),
            "customer": {
                "email": payment_data.get("customer_email"),
                "name": payment_data.get("customer_name", ""),
            },
            "meta": {"korenet_transaction_id": payment_data.get("transaction_id", "")},
        }

        async with self._guarded_post(
            session,
            "https://api.flutterwave.com/v3/payments",
            kind="flutterwave-payment",
            leg_data=payment_data,
            json=flutterwave_data,
        ) as response:
            result = await response.json()

            if response.status == 200 and result.get("status") == "success":
                return {
                    "success": True,
                    "payment_id": result["data"]["id"],
                    "payment_url": result["data"]["link"],
                    "status": "pending",
                    "amount": payment_data.get("amount"),
                    "currency": payment_data.get("currency"),
                    "processor": "flutterwave",
                }
            else:
                return {
                    "success": False,
                    "error": result.get("message", "Unknown error"),
                    "processor": "flutterwave",
                }

    async def _vertofx_payment(
        self, session: aiohttp.ClientSession, payment_data: Dict[str, Any]
    ) -> Dict[str, Any]:
        """Process VertoFX payment"""

        vertofx_data = {
            "reference": payment_data.get(
                "transaction_id", f"KORE-VFX-{datetime.now().timestamp()}"
            ),
            "amount": payment_data.get("amount", 0),
            "currency": payment_data.get("currency", "USD"),
            "recipient": {
                "name": payment_data.get("recipient_name"),
                "account": payment_data.get("recipient_account"),
                "bank": payment_data.get("recipient_bank"),
            },
            "metadata": {
                "korenet_transaction_id": payment_data.get("transaction_id", "")
            },
        }

        async with self._guarded_post(
            session,
            "https://api.vertofx.com/v1/transfers",
            kind="vertofx-transfer",
            leg_data=payment_data,
            json=vertofx_data,
        ) as response:
            result = await response.json()

            if response.status == 200:
                return {
                    "success": True,
                    "transfer_id": result.get("id"),
                    "status": result.get("status", "processing"),
                    "amount": payment_data.get("amount"),
                    "currency": payment_data.get("currency"),
                    "processor": "vertofx",
                }
            else:
                return {
                    "success": False,
                    "error": result.get("message", "Unknown error"),
                    "processor": "vertofx",
                }

    # -- W16 stub fail-close -------------------------------------------------
    #
    # These three transaction types previously returned a FABRICATED
    # ``success: True`` + minted ``{processor}-PAYOUT/REFUND/TRANSFER-
    # <timestamp>`` id with NO provider dispatch — a downstream caller could
    # treat that shape as a settled payout/refund/transfer (W15-VAULT-RELEASE
    # flag). Per the repo anti-fabrication convention
    # (services/shared/fabricated_write_guard.py: an outcome may only be
    # reported by the system that produced it), they now fail closed:
    # ``success: False`` + ``status: "NOT_IMPLEMENTED"`` naming the missing
    # provider endpoint. ``process_transaction`` still logs the attempt to
    # Fabric as "completed" with this refusal payload — the log records what
    # was requested and refused, not a settlement.
    #
    # The one real provider call that exists in this file for these shapes —
    # Razorpay refunds (``razorpay_refund``, already idempotency-guarded) —
    # is wired through when the caller supplies ``original_payment_id``.

    @staticmethod
    def _not_implemented(kind: str, processor_id: str, data: Dict[str, Any]) -> Dict[str, Any]:
        return {
            "success": False,
            "status": "NOT_IMPLEMENTED",
            "error": "no_backend_integration",
            "processor": processor_id,
            "transaction_type": kind,
            "amount": data.get("amount"),
            "currency": data.get("currency"),
            "message": (
                f"{processor_id} {kind} is not wired to a provider payout/"
                "refund/transfer endpoint; refusing to report an outcome "
                "that was never dispatched (anti-fabrication policy)."
            ),
        }

    async def _process_payout(
        self, processor_id: str, payout_data: Dict[str, Any]
    ) -> Dict[str, Any]:
        """Process payout transaction — NOT IMPLEMENTED (fail closed)."""

        self.logger.warning(
            "payout requested on %s but no provider payout endpoint is wired — "
            "refusing fabricated success", processor_id,
        )
        return self._not_implemented("payout", processor_id, payout_data)

    async def _process_refund(
        self, processor_id: str, refund_data: Dict[str, Any]
    ) -> Dict[str, Any]:
        """Process refund transaction.

        Razorpay refunds dispatch to the real ``razorpay_refund`` provider
        call when ``original_payment_id`` is supplied; every other
        processor/type combination fails closed NOT_IMPLEMENTED.
        """

        original_payment_id = refund_data.get("original_payment_id")
        if processor_id == "razorpay" and original_payment_id:
            return await self.razorpay_refund(
                payment_id=str(original_payment_id),
                amount=refund_data.get("amount"),
                notes=refund_data.get("notes"),
            )

        self.logger.warning(
            "refund requested on %s without a wired provider refund endpoint — "
            "refusing fabricated success", processor_id,
        )
        return self._not_implemented("refund", processor_id, refund_data)

    async def _process_transfer(
        self, processor_id: str, transfer_data: Dict[str, Any]
    ) -> Dict[str, Any]:
        """Process transfer transaction — NOT IMPLEMENTED (fail closed)."""

        self.logger.warning(
            "transfer requested on %s but no provider transfer endpoint is "
            "wired — refusing fabricated success", processor_id,
        )
        return self._not_implemented("transfer", processor_id, transfer_data)

    async def _log_payment_transaction(
        self, processor_id: str, status: str, data: Dict[str, Any]
    ):
        """Log payment transaction in Fabric"""

        try:
            log_data = {
                "action": "log_payment_transaction",
                "processor_id": processor_id,
                "status": status,
                "data": data,
                "timestamp": datetime.now(timezone.utc).isoformat(),
            }

            await self.fabric_channel_manager.invoke_chaincode(
                channel_name="external-integrations",
                chaincode_name="external-integration-chaincode",
                function_name="LogPaymentTransaction",
                args=[json.dumps(log_data)],
            )

        except Exception as e:
            self.logger.error(f"Failed to log payment transaction in Fabric: {e}")

    async def cleanup(self):
        """Cleanup payment processor sessions"""

        for processor_id, session in self.sessions.items():
            if session:
                await session.close()

        self.sessions.clear()
        self.logger.info("Payment processor manager cleanup completed")
