#!/usr/bin/env python3
"""
Payment Processor Manager for KoreNet External Integration Service
Manages all payment processor integrations through Fabric-first architecture
"""

import asyncio
import hashlib
import hmac
import json
import logging
import os
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional
from urllib.parse import urljoin

import aiohttp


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
                "supported_methods": [
                    "card",
                    "upi",
                    "netbanking",
                    "wallet",
                    "bank_transfer",
                ],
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
            "akopay": {
                "name": "AkoPay",
                "api_base": os.environ.get(
                    "AKOPAY_BASE_URL", "https://api.akopay.io/v1"
                ),
                "supported_currencies": [
                    "USD",
                    "EUR",
                    "GBP",
                    "ZAR",
                    "NGN",
                    "KES",
                    "GHS",
                ],
                "supported_methods": [
                    "bank_transfer",
                    "mobile_money",
                    "wallet",
                    "card",
                    "usdt",
                ],
            },
        }

        # Active sessions
        self.sessions: Dict[str, aiohttp.ClientSession] = {}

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
                credentials = base64.b64encode(
                    f"{key_id}:{key_secret}".encode()
                ).decode()
                headers["Authorization"] = f"Basic {credentials}"
            elif processor_id == "stripe":
                headers["Authorization"] = f"Bearer {self._get_api_key(processor_id)}"
            elif processor_id in ["paystack", "flutterwave", "akopay"]:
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
            "akopay": "AKOPAY_API_KEY",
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
                "akopay": "/health",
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
            elif processor_id == "akopay":
                return await self._akopay_payment(session, payment_data)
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

        async with session.post(
            "https://api.razorpay.com/v1/orders", json=order_data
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
        self,
        payment_id: str,
        amount: Optional[float] = None,
        notes: Optional[Dict] = None,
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

            async with session.post(
                f"https://api.razorpay.com/v1/payments/{payment_id}/refund",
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

        async with session.post(
            "https://api.stripe.com/v1/payment_intents", data=stripe_data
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

        async with session.post(
            "https://api.paystack.co/transaction/initialize", json=paystack_data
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

        async with session.post(
            "https://api.flutterwave.com/v3/payments", json=flutterwave_data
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

        async with session.post(
            "https://api.vertofx.com/v1/transfers", json=vertofx_data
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

    async def _akopay_payment(
        self, session: aiohttp.ClientSession, payment_data: Dict[str, Any]
    ) -> Dict[str, Any]:
        """Process AkoPay payout payment"""

        base_url = self.processors["akopay"]["api_base"].rstrip("/")
        akopay_data = {
            "reference": payment_data.get(
                "transaction_id", f"KORE-AKO-{datetime.now().timestamp()}"
            ),
            "amount": payment_data.get("amount", 0),
            "currency": payment_data.get("currency", "USD"),
            "destination": {
                "type": payment_data.get("destination_type", "bank_transfer"),
                "account": payment_data.get("recipient_account"),
                "bank_code": payment_data.get("recipient_bank"),
                "name": payment_data.get("recipient_name"),
            },
            "metadata": {
                "korenet_transaction_id": payment_data.get("transaction_id", "")
            },
        }

        async with session.post(f"{base_url}/payouts", json=akopay_data) as response:
            try:
                result = await response.json()
            except Exception:
                result = {}

            data = result.get("data", result) if isinstance(result, dict) else {}
            if response.status in (200, 201) and data.get("id"):
                return {
                    "success": True,
                    "payment_id": data.get("id"),
                    "status": data.get("status", "submitted"),
                    "amount": payment_data.get("amount"),
                    "currency": payment_data.get("currency"),
                    "processor": "akopay",
                }
            else:
                return {
                    "success": False,
                    "error": (
                        result.get("message", "Unknown error")
                        if isinstance(result, dict)
                        else "Unknown error"
                    ),
                    "status_code": response.status,
                    "processor": "akopay",
                }

    async def _process_payout(
        self, processor_id: str, payout_data: Dict[str, Any]
    ) -> Dict[str, Any]:
        """Process payout transaction"""

        return {
            "success": True,
            "payout_id": f"{processor_id}-PAYOUT-{datetime.now().timestamp()}",
            "processor": processor_id,
            "amount": payout_data.get("amount"),
            "currency": payout_data.get("currency"),
            "status": "processing",
        }

    async def _process_refund(
        self, processor_id: str, refund_data: Dict[str, Any]
    ) -> Dict[str, Any]:
        """Process refund transaction"""

        return {
            "success": True,
            "refund_id": f"{processor_id}-REFUND-{datetime.now().timestamp()}",
            "processor": processor_id,
            "amount": refund_data.get("amount"),
            "currency": refund_data.get("currency"),
            "original_payment_id": refund_data.get("original_payment_id"),
            "status": "processing",
        }

    async def _process_transfer(
        self, processor_id: str, transfer_data: Dict[str, Any]
    ) -> Dict[str, Any]:
        """Process transfer transaction"""

        return {
            "success": True,
            "transfer_id": f"{processor_id}-TRANSFER-{datetime.now().timestamp()}",
            "processor": processor_id,
            "amount": transfer_data.get("amount"),
            "currency": transfer_data.get("currency"),
            "recipient": transfer_data.get("recipient"),
            "status": "processing",
        }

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
