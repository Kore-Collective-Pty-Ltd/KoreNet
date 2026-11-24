#!/usr/bin/env python3
"""
Webhook Handler for KoreNet External Integration Service
Centralized webhook processing for all external providers through Fabric-first architecture
"""

import asyncio
import json
import logging
import os
from typing import Dict, Any, List, Optional, Callable
from datetime import datetime, timezone
import hashlib
import hmac
from dataclasses import dataclass


@dataclass
class WebhookEvent:
    provider_id: str
    event_type: str
    event_data: Dict[str, Any]
    signature: Optional[str]
    timestamp: datetime
    processed: bool = False


class WebhookManager:
    """
    Centralized webhook manager for all external provider webhooks
    Routes webhook events through Fabric for immutable audit trails
    """

    def __init__(self, fabric_channel_manager):
        self.logger = logging.getLogger(__name__)
        self.fabric_channel_manager = fabric_channel_manager

        # Webhook event handlers by provider
        self.event_handlers: Dict[str, Dict[str, Callable]] = {}

        # Webhook signature secrets by provider
        self.webhook_secrets: Dict[str, str] = {}

        # Event processing queue
        self.event_queue: asyncio.Queue = asyncio.Queue()

        # Initialize provider-specific handlers
        self._initialize_webhook_handlers()

        self._event_processor_task = None

        try:
            loop = asyncio.get_running_loop()
        except RuntimeError:
            loop = None

        if loop and loop.is_running():
            self._event_processor_task = loop.create_task(
                self._process_webhook_events()
            )
        else:
            self.logger.warning(
                "No running event loop detected during webhook manager initialization; "
                "event processor startup is deferred until start() is awaited."
            )

    async def start(self):
        """Ensure the background webhook event processor is running."""

        if self._event_processor_task is None or self._event_processor_task.done():
            self._event_processor_task = asyncio.create_task(
                self._process_webhook_events()
            )

        await asyncio.sleep(0)

    def _initialize_webhook_handlers(self):
        """Initialize webhook event handlers for all providers"""

        # Stripe webhook handlers
        self.event_handlers["stripe"] = {
            "payment_intent.succeeded": self._handle_stripe_payment_success,
            "payment_intent.payment_failed": self._handle_stripe_payment_failed,
            "charge.succeeded": self._handle_stripe_charge_success,
            "charge.failed": self._handle_stripe_charge_failed,
            "invoice.payment_succeeded": self._handle_stripe_invoice_paid,
            "customer.subscription.created": self._handle_stripe_subscription_created,
        }

        # Paystack webhook handlers
        self.event_handlers["paystack"] = {
            "charge.success": self._handle_paystack_payment_success,
            "charge.failed": self._handle_paystack_payment_failed,
            "transfer.success": self._handle_paystack_transfer_success,
            "transfer.failed": self._handle_paystack_transfer_failed,
        }

        # Flutterwave webhook handlers
        self.event_handlers["flutterwave"] = {
            "charge.completed": self._handle_flutterwave_payment_success,
            "charge.failed": self._handle_flutterwave_payment_failed,
            "transfer.completed": self._handle_flutterwave_transfer_success,
        }

        # AkoPay webhook handlers (payout status + callback events)
        self.event_handlers["akopay"] = {
            "payout.completed": self._handle_akopay_payout_completed,
            "payout.failed": self._handle_akopay_payout_failed,
            "payout.processing": self._handle_akopay_payout_processing,
            "payment.completed": self._handle_akopay_payment_completed,
            "payment.failed": self._handle_akopay_payment_failed,
            "callback.received": self._handle_akopay_callback_received,
        }

        # Razorpay webhook handlers
        self.event_handlers["razorpay"] = {
            "payment.authorized": self._handle_razorpay_payment_authorized,
            "payment.captured": self._handle_razorpay_payment_captured,
            "payment.failed": self._handle_razorpay_payment_failed,
            "order.paid": self._handle_razorpay_order_paid,
            "refund.created": self._handle_razorpay_refund_created,
            "refund.processed": self._handle_razorpay_refund_processed,
            "refund.failed": self._handle_razorpay_refund_failed,
            "settlement.processed": self._handle_razorpay_settlement_processed,
        }

        # Coinbase webhook handlers
        self.event_handlers["coinbase"] = {
            "charge:created": self._handle_coinbase_charge_created,
            "charge:confirmed": self._handle_coinbase_charge_confirmed,
            "charge:failed": self._handle_coinbase_charge_failed,
            "charge:delayed": self._handle_coinbase_charge_delayed,
        }

        # Wise webhook handlers
        self.event_handlers["wise"] = {
            "transfers#state-change": self._handle_wise_transfer_state_change,
            "balances#credit": self._handle_wise_balance_credit,
            "balances#debit": self._handle_wise_balance_debit,
        }

        # Revolut webhook handlers
        self.event_handlers["revolut"] = {
            "TransactionStateChanged": self._handle_revolut_transaction_state_changed,
            "PaymentCompleted": self._handle_revolut_payment_completed,
            "PaymentFailed": self._handle_revolut_payment_failed,
        }

        # Card network webhook handlers
        self.event_handlers["visa"] = {
            "transaction.authorized": self._handle_visa_transaction_authorized,
            "transaction.settled": self._handle_visa_transaction_settled,
            "transaction.failed": self._handle_visa_transaction_failed,
        }

        self.event_handlers["mastercard"] = {
            "payment.completed": self._handle_mastercard_payment_completed,
            "payment.failed": self._handle_mastercard_payment_failed,
            "transfer.completed": self._handle_mastercard_transfer_completed,
        }

        # EagleFlyCard webhook handlers (priority)
        self.event_handlers["eagleflycard"] = {
            "card.issued": self._handle_eagleflycard_card_issued,
            "card.loaded": self._handle_eagleflycard_card_loaded,
            "transaction.authorized": self._handle_eagleflycard_transaction_authorized,
            "transaction.settled": self._handle_eagleflycard_transaction_settled,
            "card.blocked": self._handle_eagleflycard_card_blocked,
        }

        # Crypto exchange webhook handlers
        self.event_handlers["ovex"] = {
            "trade.completed": self._handle_ovex_trade_completed,
            "deposit.confirmed": self._handle_ovex_deposit_confirmed,
            "withdrawal.completed": self._handle_ovex_withdrawal_completed,
        }

        self.event_handlers["binance"] = {
            "executionReport": self._handle_binance_execution_report,
            "balanceUpdate": self._handle_binance_balance_update,
        }

    async def process_webhook(
        self, provider_id: str, webhook_data: Dict[str, Any]
    ) -> Dict[str, Any]:
        """Process incoming webhook from external provider"""

        try:
            # Verify webhook signature
            if not await self._verify_webhook_signature(provider_id, webhook_data):
                return {
                    "success": False,
                    "error": "Invalid webhook signature",
                    "provider": provider_id,
                }

            # Extract event information
            event_type = self._extract_event_type(provider_id, webhook_data)

            # Create webhook event
            webhook_event = WebhookEvent(
                provider_id=provider_id,
                event_type=event_type,
                event_data=webhook_data,
                signature=webhook_data.get("signature"),
                timestamp=datetime.now(timezone.utc),
            )

            # Log webhook receipt in Fabric
            await self._log_webhook_fabric(webhook_event)

            # Queue event for processing
            await self.event_queue.put(webhook_event)

            return {
                "success": True,
                "provider": provider_id,
                "event_type": event_type,
                "queued": True,
                "timestamp": webhook_event.timestamp.isoformat(),
            }

        except Exception as e:
            self.logger.error(f"Webhook processing error for {provider_id}: {e}")
            return {"success": False, "error": str(e), "provider": provider_id}

    async def _verify_webhook_signature(
        self, provider_id: str, webhook_data: Dict[str, Any]
    ) -> bool:
        """Verify webhook signature"""

        try:
            import os

            # Get webhook secret for provider
            secret_env_vars = {
                "razorpay": "RAZORPAY_WEBHOOK_SECRET",
                "stripe": "STRIPE_WEBHOOK_SECRET",
                "paystack": "PAYSTACK_WEBHOOK_SECRET",
                "flutterwave": "FLUTTERWAVE_WEBHOOK_SECRET",
                "coinbase": "COINBASE_WEBHOOK_SECRET",
                "wise": "WISE_WEBHOOK_SECRET",
                "revolut": "REVOLUT_WEBHOOK_SECRET",
                "visa": "VISA_WEBHOOK_SECRET",
                "mastercard": "MASTERCARD_WEBHOOK_SECRET",
                "eagleflycard": "EAGLEFLYCARD_WEBHOOK_SECRET",
                "ovex": "OVEX_WEBHOOK_SECRET",
                "binance": "BINANCE_WEBHOOK_SECRET",
                "akopay": "AKOPAY_WEBHOOK_SECRET",
            }

            secret = os.getenv(secret_env_vars.get(provider_id), "")

            if not secret:
                # FAIL-CLOSED: a webhook that cannot be cryptographically verified
                # is REJECTED, never accepted as verified. Accepting unsigned /
                # forged webhooks for a provider with no configured secret is a
                # fail-open security hole (an attacker could post crafted payment
                # events). An operator may opt a specific provider into insecure
                # acceptance ONLY via an explicit, loud allow-list env
                # (WEBHOOK_ALLOW_UNVERIFIED_PROVIDERS, comma-separated) — the
                # default is closed and there is no silent bypass.
                allow_env = os.getenv("WEBHOOK_ALLOW_UNVERIFIED_PROVIDERS", "")
                allowed = {p.strip().lower() for p in allow_env.split(",") if p.strip()}
                if provider_id.lower() in allowed:
                    self.logger.error(
                        "Webhook secret missing for %s but it is on "
                        "WEBHOOK_ALLOW_UNVERIFIED_PROVIDERS - accepting UNVERIFIED "
                        "webhook (INSECURE, operator-authorized)",
                        provider_id,
                    )
                    return True
                self.logger.error(
                    "No webhook secret configured for %s - rejecting webhook "
                    "(fail-closed). Set %s, or add the provider to "
                    "WEBHOOK_ALLOW_UNVERIFIED_PROVIDERS to explicitly allow "
                    "unverified webhooks.",
                    provider_id,
                    secret_env_vars.get(provider_id, "<provider>_WEBHOOK_SECRET"),
                )
                return False

            provided_signature = webhook_data.get("signature", "")

            # Provider-specific signature verification
            if provider_id == "razorpay":
                return self._verify_razorpay_signature(webhook_data, secret)
            elif provider_id == "stripe":
                return self._verify_stripe_signature(webhook_data, secret)
            elif provider_id in ["paystack", "flutterwave"]:
                return self._verify_hmac_sha512_signature(
                    webhook_data, secret, provided_signature
                )
            elif provider_id == "akopay":
                return self._verify_akopay_signature(webhook_data, secret)
            elif provider_id == "coinbase":
                return self._verify_coinbase_signature(webhook_data, secret)
            else:
                return self._verify_generic_hmac_signature(
                    webhook_data, secret, provided_signature
                )

        except Exception as e:
            self.logger.error(f"Signature verification error for {provider_id}: {e}")
            return False

    def _verify_razorpay_signature(
        self, webhook_data: Dict[str, Any], secret: str
    ) -> bool:
        """Verify Razorpay webhook signature using HMAC SHA256"""

        try:
            provided_signature = webhook_data.get("signature", "")
            payload = json.dumps(
                webhook_data.get("payload", webhook_data), sort_keys=True
            )
            expected_signature = hmac.new(
                secret.encode(), payload.encode(), hashlib.sha256
            ).hexdigest()

            return hmac.compare_digest(provided_signature, expected_signature)

        except Exception:
            return False

    def _verify_stripe_signature(
        self, webhook_data: Dict[str, Any], secret: str
    ) -> bool:
        """Verify Stripe webhook signature using Stripe-Signature header format"""

        try:
            provided_signature = webhook_data.get("stripe_signature", "")
            if not provided_signature:
                self.logger.warning("Missing Stripe-Signature header in webhook data")
                return False

            # Parse Stripe signature header (t=timestamp,v1=signature)
            sig_parts = {}
            for part in provided_signature.split(","):
                if "=" in part:
                    key, value = part.split("=", 1)
                    sig_parts[key.strip()] = value.strip()

            timestamp = sig_parts.get("t", "")
            v1_signature = sig_parts.get("v1", "")

            if not timestamp or not v1_signature:
                self.logger.warning("Invalid Stripe-Signature format")
                return False

            # Reconstruct the signed payload
            payload = json.dumps(
                webhook_data.get("payload", webhook_data), sort_keys=True
            )
            signed_payload = f"{timestamp}.{payload}"
            expected_signature = hmac.new(
                secret.encode(), signed_payload.encode(), hashlib.sha256
            ).hexdigest()

            return hmac.compare_digest(v1_signature, expected_signature)

        except Exception as e:
            self.logger.error(f"Stripe signature verification error: {e}")
            return False

    def _verify_hmac_sha512_signature(
        self, webhook_data: Dict[str, Any], secret: str, provided_signature: str
    ) -> bool:
        """Verify HMAC SHA512 signature (Paystack, Flutterwave)"""

        try:
            payload = json.dumps(
                webhook_data.get("payload", webhook_data), sort_keys=True
            )
            expected_signature = hmac.new(
                secret.encode(), payload.encode(), hashlib.sha512
            ).hexdigest()

            return hmac.compare_digest(provided_signature, expected_signature)

        except Exception:
            return False

    def _verify_coinbase_signature(
        self, webhook_data: Dict[str, Any], secret: str
    ) -> bool:
        """Verify Coinbase webhook signature"""

        # Coinbase uses HMAC SHA256
        try:
            payload = json.dumps(
                webhook_data.get("payload", webhook_data), sort_keys=True
            )
            expected_signature = hmac.new(
                secret.encode(), payload.encode(), hashlib.sha256
            ).hexdigest()

            provided_signature = webhook_data.get("signature", "")
            return hmac.compare_digest(provided_signature, expected_signature)

        except Exception:
            return False

    def _verify_generic_hmac_signature(
        self, webhook_data: Dict[str, Any], secret: str, provided_signature: str
    ) -> bool:
        """Verify generic HMAC SHA256 signature"""

        try:
            payload = json.dumps(
                webhook_data.get("payload", webhook_data), sort_keys=True
            )
            expected_signature = hmac.new(
                secret.encode(), payload.encode(), hashlib.sha256
            ).hexdigest()

            return hmac.compare_digest(provided_signature, expected_signature)

        except Exception:
            return False

    def _extract_event_type(
        self, provider_id: str, webhook_data: Dict[str, Any]
    ) -> str:
        """Extract event type from webhook data"""

        # Provider-specific event type extraction
        if provider_id == "razorpay":
            return webhook_data.get("event", "unknown")
        elif provider_id == "stripe":
            return webhook_data.get("type", "unknown")
        elif provider_id in ["paystack", "flutterwave"]:
            return webhook_data.get("event", "unknown")
        elif provider_id == "akopay":
            return webhook_data.get(
                "event", webhook_data.get("type", "unknown")
            )
        elif provider_id == "coinbase":
            return webhook_data.get("type", "unknown")
        elif provider_id == "wise":
            return webhook_data.get("subscription_name", "unknown")
        elif provider_id == "revolut":
            return webhook_data.get("event_type", "unknown")
        else:
            return webhook_data.get("event_type", webhook_data.get("type", "unknown"))

    async def _process_webhook_events(self):
        """Background processor for webhook events"""

        while True:
            try:
                # Get webhook event from queue
                webhook_event = await self.event_queue.get()

                # Process the event
                await self._handle_webhook_event(webhook_event)

                # Mark event as processed
                webhook_event.processed = True

                # Log processing completion in Fabric
                await self._log_webhook_processing_fabric(webhook_event)

                # Mark task as done
                self.event_queue.task_done()

            except Exception as e:
                self.logger.error(f"Error processing webhook event: {e}")

    async def _handle_webhook_event(self, webhook_event: WebhookEvent):
        """Handle specific webhook event"""

        try:
            provider_handlers = self.event_handlers.get(webhook_event.provider_id, {})
            handler = provider_handlers.get(webhook_event.event_type)

            if handler:
                result = await handler(webhook_event)
                self.logger.info(
                    f"Processed {webhook_event.provider_id} {webhook_event.event_type}: {result}"
                )
            else:
                self.logger.warning(
                    f"No handler for {webhook_event.provider_id} {webhook_event.event_type}"
                )

        except Exception as e:
            self.logger.error(
                f"Error handling webhook event {webhook_event.provider_id} {webhook_event.event_type}: {e}"
            )

    # Stripe webhook handlers
    async def _handle_stripe_payment_success(
        self, webhook_event: WebhookEvent
    ) -> Dict[str, Any]:
        """Handle successful Stripe payment"""
        return {"status": "payment_success_processed", "provider": "stripe"}

    async def _handle_stripe_payment_failed(
        self, webhook_event: WebhookEvent
    ) -> Dict[str, Any]:
        """Handle failed Stripe payment"""
        return {"status": "payment_failure_processed", "provider": "stripe"}

    async def _handle_stripe_charge_success(
        self, webhook_event: WebhookEvent
    ) -> Dict[str, Any]:
        """Handle successful Stripe charge"""
        return {"status": "charge_success_processed", "provider": "stripe"}

    async def _handle_stripe_charge_failed(
        self, webhook_event: WebhookEvent
    ) -> Dict[str, Any]:
        """Handle failed Stripe charge"""
        return {"status": "charge_failure_processed", "provider": "stripe"}

    async def _handle_stripe_invoice_paid(
        self, webhook_event: WebhookEvent
    ) -> Dict[str, Any]:
        """Handle paid Stripe invoice"""
        return {"status": "invoice_paid_processed", "provider": "stripe"}

    async def _handle_stripe_subscription_created(
        self, webhook_event: WebhookEvent
    ) -> Dict[str, Any]:
        """Handle Stripe subscription creation"""
        return {"status": "subscription_created_processed", "provider": "stripe"}

    # EagleFlyCard webhook handlers (priority)
    async def _handle_eagleflycard_card_issued(
        self, webhook_event: WebhookEvent
    ) -> Dict[str, Any]:
        """Handle EagleFlyCard card issuance"""
        card_data = webhook_event.event_data
        self.logger.info(f"EagleFlyCard issued: {card_data.get('card_id', 'unknown')}")
        return {"status": "card_issued_processed", "provider": "eagleflycard"}

    async def _handle_eagleflycard_card_loaded(
        self, webhook_event: WebhookEvent
    ) -> Dict[str, Any]:
        """Handle EagleFlyCard fund loading"""
        load_data = webhook_event.event_data
        self.logger.info(
            f"EagleFlyCard loaded: ${load_data.get('amount', 0)} to card {load_data.get('card_id', 'unknown')}"
        )
        return {"status": "card_loaded_processed", "provider": "eagleflycard"}

    async def _handle_eagleflycard_transaction_authorized(
        self, webhook_event: WebhookEvent
    ) -> Dict[str, Any]:
        """Handle EagleFlyCard transaction authorization"""
        return {
            "status": "transaction_authorized_processed",
            "provider": "eagleflycard",
        }

    async def _handle_eagleflycard_transaction_settled(
        self, webhook_event: WebhookEvent
    ) -> Dict[str, Any]:
        """Handle EagleFlyCard transaction settlement"""
        return {"status": "transaction_settled_processed", "provider": "eagleflycard"}

    async def _handle_eagleflycard_card_blocked(
        self, webhook_event: WebhookEvent
    ) -> Dict[str, Any]:
        """Handle EagleFlyCard blocking"""
        return {"status": "card_blocked_processed", "provider": "eagleflycard"}

    # Paystack webhook handlers
    async def _handle_paystack_payment_success(
        self, webhook_event: WebhookEvent
    ) -> Dict[str, Any]:
        """Handle successful Paystack payment"""
        return {"status": "payment_success_processed", "provider": "paystack"}

    async def _handle_paystack_payment_failed(
        self, webhook_event: WebhookEvent
    ) -> Dict[str, Any]:
        """Handle failed Paystack payment"""
        return {"status": "payment_failure_processed", "provider": "paystack"}

    async def _handle_paystack_transfer_success(
        self, webhook_event: WebhookEvent
    ) -> Dict[str, Any]:
        """Handle successful Paystack transfer"""
        return {"status": "transfer_success_processed", "provider": "paystack"}

    async def _handle_paystack_transfer_failed(
        self, webhook_event: WebhookEvent
    ) -> Dict[str, Any]:
        """Handle failed Paystack transfer"""
        return {"status": "transfer_failure_processed", "provider": "paystack"}

    # Flutterwave webhook handlers
    async def _handle_flutterwave_payment_success(
        self, webhook_event: WebhookEvent
    ) -> Dict[str, Any]:
        """Handle successful Flutterwave payment"""
        return {"status": "payment_success_processed", "provider": "flutterwave"}

    async def _handle_flutterwave_payment_failed(
        self, webhook_event: WebhookEvent
    ) -> Dict[str, Any]:
        """Handle failed Flutterwave payment"""
        return {"status": "payment_failure_processed", "provider": "flutterwave"}

    async def _handle_flutterwave_transfer_success(
        self, webhook_event: WebhookEvent
    ) -> Dict[str, Any]:
        """Handle successful Flutterwave transfer"""
        return {"status": "transfer_success_processed", "provider": "flutterwave"}

    def _verify_akopay_signature(
        self, webhook_data: Dict[str, Any], secret: str
    ) -> bool:
        """Verify AkoPay webhook signature.

        AkoPay signs the raw JSON body with HMAC-SHA256 and sends the hex
        digest in the ``signature`` field (or ``X-AkoPay-Signature`` header,
        surfaced as ``signature`` by the ingress). The signing scheme is
        configurable via AKOPAY_WEBHOOK_ALGO (default sha256) so it can be
        tightened to sha512 if AkoPay's contract requires it.
        """
        import hashlib

        try:
            provided_signature = (
                webhook_data.get("signature")
                or webhook_data.get("akopay_signature")
                or ""
            )
            if not provided_signature:
                return False

            payload = webhook_data.get("raw_body")
            if payload is None:
                payload = json.dumps(
                    {k: v for k, v in webhook_data.items() if k != "signature"},
                    separators=(",", ":"),
                    sort_keys=True,
                )
            if isinstance(payload, str):
                payload = payload.encode("utf-8")

            algo = os.environ.get("AKOPAY_WEBHOOK_ALGO", "sha256").lower()
            digestmod = hashlib.sha512 if algo == "sha512" else hashlib.sha256
            expected_signature = hmac.new(
                secret.encode("utf-8"), payload, digestmod
            ).hexdigest()

            return hmac.compare_digest(
                str(provided_signature).lower(), expected_signature
            )
        except Exception as e:
            self.logger.error(f"AkoPay signature verification error: {e}")
            return False

    async def _handle_akopay_payout_completed(
        self, webhook_event: WebhookEvent
    ) -> Dict[str, Any]:
        """Handle completed AkoPay payout"""
        return {"status": "payout_completed_processed", "provider": "akopay"}

    async def _handle_akopay_payout_failed(
        self, webhook_event: WebhookEvent
    ) -> Dict[str, Any]:
        """Handle failed AkoPay payout"""
        return {"status": "payout_failed_processed", "provider": "akopay"}

    async def _handle_akopay_payout_processing(
        self, webhook_event: WebhookEvent
    ) -> Dict[str, Any]:
        """Handle in-flight AkoPay payout"""
        return {"status": "payout_processing_processed", "provider": "akopay"}

    async def _handle_akopay_payment_completed(
        self, webhook_event: WebhookEvent
    ) -> Dict[str, Any]:
        """Handle completed AkoPay payment"""
        return {"status": "payment_completed_processed", "provider": "akopay"}

    async def _handle_akopay_payment_failed(
        self, webhook_event: WebhookEvent
    ) -> Dict[str, Any]:
        """Handle failed AkoPay payment"""
        return {"status": "payment_failed_processed", "provider": "akopay"}

    async def _handle_akopay_callback_received(
        self, webhook_event: WebhookEvent
    ) -> Dict[str, Any]:
        """Handle generic AkoPay callback event"""
        return {"status": "callback_processed", "provider": "akopay"}

    # Additional webhook handlers for other providers would follow the same pattern...
    # (Coinbase, Wise, Revolut, Visa, Mastercard, OVEX, Binance, etc.)

    async def _handle_coinbase_charge_created(
        self, webhook_event: WebhookEvent
    ) -> Dict[str, Any]:
        """Handle Coinbase charge creation"""
        return {"status": "charge_created_processed", "provider": "coinbase"}

    async def _handle_coinbase_charge_confirmed(
        self, webhook_event: WebhookEvent
    ) -> Dict[str, Any]:
        """Handle Coinbase charge confirmation"""
        return {"status": "charge_confirmed_processed", "provider": "coinbase"}

    async def _handle_coinbase_charge_failed(
        self, webhook_event: WebhookEvent
    ) -> Dict[str, Any]:
        """Handle Coinbase charge failure"""
        return {"status": "charge_failed_processed", "provider": "coinbase"}

    async def _handle_coinbase_charge_delayed(
        self, webhook_event: WebhookEvent
    ) -> Dict[str, Any]:
        """Handle Coinbase charge delay"""
        return {"status": "charge_delayed_processed", "provider": "coinbase"}

    async def _handle_wise_transfer_state_change(
        self, webhook_event: WebhookEvent
    ) -> Dict[str, Any]:
        """Handle Wise transfer state change"""
        return {"status": "transfer_state_changed_processed", "provider": "wise"}

    async def _handle_wise_balance_credit(
        self, webhook_event: WebhookEvent
    ) -> Dict[str, Any]:
        """Handle Wise balance credit"""
        return {"status": "balance_credit_processed", "provider": "wise"}

    async def _handle_wise_balance_debit(
        self, webhook_event: WebhookEvent
    ) -> Dict[str, Any]:
        """Handle Wise balance debit"""
        return {"status": "balance_debit_processed", "provider": "wise"}

    async def _handle_revolut_transaction_state_changed(
        self, webhook_event: WebhookEvent
    ) -> Dict[str, Any]:
        """Handle Revolut transaction state change"""
        return {"status": "transaction_state_changed_processed", "provider": "revolut"}

    async def _handle_revolut_payment_completed(
        self, webhook_event: WebhookEvent
    ) -> Dict[str, Any]:
        """Handle Revolut payment completion"""
        return {"status": "payment_completed_processed", "provider": "revolut"}

    async def _handle_revolut_payment_failed(
        self, webhook_event: WebhookEvent
    ) -> Dict[str, Any]:
        """Handle Revolut payment failure"""
        return {"status": "payment_failed_processed", "provider": "revolut"}

    async def _handle_visa_transaction_authorized(
        self, webhook_event: WebhookEvent
    ) -> Dict[str, Any]:
        """Handle Visa transaction authorization"""
        return {"status": "transaction_authorized_processed", "provider": "visa"}

    async def _handle_visa_transaction_settled(
        self, webhook_event: WebhookEvent
    ) -> Dict[str, Any]:
        """Handle Visa transaction settlement"""
        return {"status": "transaction_settled_processed", "provider": "visa"}

    async def _handle_visa_transaction_failed(
        self, webhook_event: WebhookEvent
    ) -> Dict[str, Any]:
        """Handle Visa transaction failure"""
        return {"status": "transaction_failed_processed", "provider": "visa"}

    async def _handle_mastercard_payment_completed(
        self, webhook_event: WebhookEvent
    ) -> Dict[str, Any]:
        """Handle Mastercard payment completion"""
        return {"status": "payment_completed_processed", "provider": "mastercard"}

    async def _handle_mastercard_payment_failed(
        self, webhook_event: WebhookEvent
    ) -> Dict[str, Any]:
        """Handle Mastercard payment failure"""
        return {"status": "payment_failed_processed", "provider": "mastercard"}

    async def _handle_mastercard_transfer_completed(
        self, webhook_event: WebhookEvent
    ) -> Dict[str, Any]:
        """Handle Mastercard transfer completion"""
        return {"status": "transfer_completed_processed", "provider": "mastercard"}

    async def _handle_ovex_trade_completed(
        self, webhook_event: WebhookEvent
    ) -> Dict[str, Any]:
        """Handle OVEX trade completion"""
        return {"status": "trade_completed_processed", "provider": "ovex"}

    async def _handle_ovex_deposit_confirmed(
        self, webhook_event: WebhookEvent
    ) -> Dict[str, Any]:
        """Handle OVEX deposit confirmation"""
        return {"status": "deposit_confirmed_processed", "provider": "ovex"}

    async def _handle_ovex_withdrawal_completed(
        self, webhook_event: WebhookEvent
    ) -> Dict[str, Any]:
        """Handle OVEX withdrawal completion"""
        return {"status": "withdrawal_completed_processed", "provider": "ovex"}

    async def _handle_binance_execution_report(
        self, webhook_event: WebhookEvent
    ) -> Dict[str, Any]:
        """Handle Binance execution report"""
        return {"status": "execution_report_processed", "provider": "binance"}

    async def _handle_binance_balance_update(
        self, webhook_event: WebhookEvent
    ) -> Dict[str, Any]:
        """Handle Binance balance update"""
        return {"status": "balance_update_processed", "provider": "binance"}

    # Razorpay webhook handlers
    async def _handle_razorpay_payment_authorized(
        self, webhook_event: WebhookEvent
    ) -> Dict[str, Any]:
        """Handle Razorpay payment authorization"""
        payment = (
            webhook_event.event_data.get("payload", {})
            .get("payment", {})
            .get("entity", {})
        )
        self.logger.info(
            f"Razorpay payment authorized: {payment.get('id', 'unknown')} "
            f"amount={payment.get('amount', 0)/100} {payment.get('currency', 'INR')}"
        )
        return {"status": "payment_authorized_processed", "provider": "razorpay"}

    async def _handle_razorpay_payment_captured(
        self, webhook_event: WebhookEvent
    ) -> Dict[str, Any]:
        """Handle Razorpay payment capture"""
        payment = (
            webhook_event.event_data.get("payload", {})
            .get("payment", {})
            .get("entity", {})
        )
        self.logger.info(
            f"Razorpay payment captured: {payment.get('id', 'unknown')} "
            f"amount={payment.get('amount', 0)/100} {payment.get('currency', 'INR')}"
        )
        return {"status": "payment_captured_processed", "provider": "razorpay"}

    async def _handle_razorpay_payment_failed(
        self, webhook_event: WebhookEvent
    ) -> Dict[str, Any]:
        """Handle Razorpay payment failure"""
        payment = (
            webhook_event.event_data.get("payload", {})
            .get("payment", {})
            .get("entity", {})
        )
        self.logger.error(
            f"Razorpay payment failed: {payment.get('id', 'unknown')} "
            f"error={payment.get('error_description', 'unknown')}"
        )
        return {"status": "payment_failed_processed", "provider": "razorpay"}

    async def _handle_razorpay_order_paid(
        self, webhook_event: WebhookEvent
    ) -> Dict[str, Any]:
        """Handle Razorpay order paid"""
        order = (
            webhook_event.event_data.get("payload", {})
            .get("order", {})
            .get("entity", {})
        )
        self.logger.info(f"Razorpay order paid: {order.get('id', 'unknown')}")
        return {"status": "order_paid_processed", "provider": "razorpay"}

    async def _handle_razorpay_refund_created(
        self, webhook_event: WebhookEvent
    ) -> Dict[str, Any]:
        """Handle Razorpay refund creation"""
        return {"status": "refund_created_processed", "provider": "razorpay"}

    async def _handle_razorpay_refund_processed(
        self, webhook_event: WebhookEvent
    ) -> Dict[str, Any]:
        """Handle Razorpay refund processed"""
        return {"status": "refund_processed_processed", "provider": "razorpay"}

    async def _handle_razorpay_refund_failed(
        self, webhook_event: WebhookEvent
    ) -> Dict[str, Any]:
        """Handle Razorpay refund failure"""
        return {"status": "refund_failed_processed", "provider": "razorpay"}

    async def _handle_razorpay_settlement_processed(
        self, webhook_event: WebhookEvent
    ) -> Dict[str, Any]:
        """Handle Razorpay settlement processed"""
        return {"status": "settlement_processed_processed", "provider": "razorpay"}

    async def _log_webhook_fabric(self, webhook_event: WebhookEvent):
        """Log webhook receipt in Fabric"""

        try:
            log_data = {
                "action": "webhook_received",
                "provider_id": webhook_event.provider_id,
                "event_type": webhook_event.event_type,
                "timestamp": webhook_event.timestamp.isoformat(),
                "signature_verified": True,  # Assume verified if we got here
                "event_data_hash": hashlib.sha256(
                    json.dumps(webhook_event.event_data, sort_keys=True).encode()
                ).hexdigest(),
            }

            await self.fabric_channel_manager.invoke_chaincode(
                channel_name="external-integrations",
                chaincode_name="external-integration-chaincode",
                function_name="LogWebhookEvent",
                args=[json.dumps(log_data)],
            )

        except Exception as e:
            self.logger.error(f"Failed to log webhook in Fabric: {e}")

    async def _log_webhook_processing_fabric(self, webhook_event: WebhookEvent):
        """Log webhook processing completion in Fabric"""

        try:
            log_data = {
                "action": "webhook_processed",
                "provider_id": webhook_event.provider_id,
                "event_type": webhook_event.event_type,
                "processed": webhook_event.processed,
                "processed_at": datetime.now(timezone.utc).isoformat(),
            }

            await self.fabric_channel_manager.invoke_chaincode(
                channel_name="external-integrations",
                chaincode_name="external-integration-chaincode",
                function_name="LogWebhookProcessing",
                args=[json.dumps(log_data)],
            )

        except Exception as e:
            self.logger.error(f"Failed to log webhook processing in Fabric: {e}")

    async def cleanup(self):
        """Cleanup webhook manager resources"""

        # Wait for all queued events to be processed
        await self.event_queue.join()

        self.logger.info("Webhook manager cleanup completed")
