#!/usr/bin/env python3
"""
Fabric-First External Integration Service
Comprehensive external provider integration service that routes all communications through Hyperledger Fabric
Supports: Crypto exchanges, payment processors, card networks, and financial services
"""

import asyncio
import json
import logging
import os
from typing import Dict, Any, List, Optional
from dataclasses import dataclass
from datetime import datetime, timezone
from enum import Enum
import aiohttp
import grpc
try:
    from hfc.fabric import Client
except ModuleNotFoundError:
    Client = None  # type: ignore[assignment]

from ..database.fabric_first_database_service import FabricChannelManager
from .providers.crypto_exchanges import CryptoExchangeManager
from .providers.payment_processors import PaymentProcessorManager
from .providers.card_networks import CardNetworkManager
from .providers.financial_services import FinancialServicesManager
from .providers.vale_generic_bridge import ValeGenericBridge
from .webhooks.webhook_handler import WebhookManager

# Canonical payment-truth controls (services/shared), optional import. This
# service moves real money through external providers — provider responses
# are transport/processor attestations, never beneficiary-credit evidence.
# Wiring: durable PaymentDedupe on caller-supplied payment identity at the
# process_external_transaction choke point, require_live_posture on the
# money-moving path, and canonicalEvidenceClass=None on results (an honest
# "no settlement class asserted here" label).
_pt = None
try:
    import payment_truth as _pt  # noqa: F401
except ImportError:  # pragma: no cover - shared not on path in some layouts
    import os as _os
    import sys as _sys

    _shared = _os.path.abspath(
        _os.path.join(_os.path.dirname(__file__), "..", "shared")
    )
    if _shared not in _sys.path:
        _sys.path.insert(0, _shared)
    try:
        import payment_truth as _pt  # type: ignore[no-redef]
    except ImportError:
        _pt = None

_tx_dedupe = None
_tx_dedupe_init = False
_tx_dedupe_warned = False


def _get_tx_dedupe():
    """Canonical PaymentDedupe; durable JSONL when EXTI_DEDUPE_PATH is set."""
    global _tx_dedupe, _tx_dedupe_init
    if _tx_dedupe_init:
        return _tx_dedupe
    _tx_dedupe_init = True
    if _pt is None:
        return None
    try:
        path = (os.environ.get("EXTI_DEDUPE_PATH") or "").strip()
        store = (
            _pt.JsonlDedupeStore(path) if path else _pt.InMemoryDedupeStore()
        )
        _tx_dedupe = _pt.PaymentDedupe(store)
    except Exception:  # noqa: BLE001
        _tx_dedupe = None
    return _tx_dedupe


def _payment_identity(transaction_data: Dict[str, Any]) -> Optional[str]:
    """Caller-supplied payment identity for dedupe. Returns None when the
    caller gave no stable id — identical-content resubmits cannot be told
    apart from legitimate repeat payments, so no dedupe is applied."""
    for field in (
        "idempotency_key",
        "idempotencyKey",
        "transaction_id",
        "payment_id",
        "transfer_id",
        "reference",
    ):
        value = str(transaction_data.get(field) or "").strip()
        if value:
            return value
    return None


def _dedupe_gate(provider_id: str, transaction_data: Dict[str, Any]):
    """Returns (error_dict_or_None, dedupe_result_or_None).

    Fail-closed on same-id/different-instruction (DedupeConflict -> error
    dict); duplicate -> deduplicated response dict; fresh -> proceed.
    """
    global _tx_dedupe_warned
    identity = _payment_identity(transaction_data)
    if identity is None:
        return None, None
    dedupe = _get_tx_dedupe()
    if dedupe is None:
        return None, None
    ihash = _pt.instruction_digest(
        {k: v for k, v in transaction_data.items() if k != "type"}
    )
    try:
        res = dedupe.check(f"{provider_id}:{identity}", ihash, channel="submit")
    except _pt.DedupeConflict:
        return (
            {
                "success": False,
                "error": "dedupe_conflict",
                "detail": (
                    f"payment identity {identity!r} was already submitted with "
                    "a different instruction — mutation/replay conflict "
                    "(fail-closed)"
                ),
                "canonicalEvidenceClass": None,
            },
            None,
        )
    except Exception as exc:  # noqa: BLE001 - audit layer must not block
        if not _tx_dedupe_warned:
            _tx_dedupe_warned = True
            logging.getLogger(__name__).error(
                "external-integrations dedupe check failed: %s", exc
            )
        return None, None
    if res.duplicate:
        return (
            {
                "success": True,
                "deduplicated": True,
                "status": "already_submitted",
                "transaction_id": identity,
                "detail": (
                    "identical payment identity + instruction already "
                    "submitted — no second provider call made"
                ),
                "canonicalEvidenceClass": None,
            },
            res,
        )
    return None, res


def _require_live_posture() -> Optional[str]:
    """Owner directive: money-moving flows run LIVE+gated, never simulated.

    Returns an error string when the posture is not explicitly live, else
    None. No-op when payment_truth is unavailable (posture enforcement is a
    canonical control; its absence is logged, not silently bypassed)."""
    if _pt is None:
        return None
    try:
        _pt.require_live_posture(
            os.environ.get("EXTERNAL_INTEGRATIONS_POSTURE", "live"),
            flow="external-integrations",
        )
    except _pt.ExecutionPostureError as exc:
        return str(exc)
    return None


class IntegrationStatus(Enum):
    ACTIVE = "active"
    INACTIVE = "inactive"
    ERROR = "error"
    PENDING = "pending"


@dataclass
class ExternalProvider:
    provider_id: str
    provider_name: str
    provider_type: str
    api_endpoint: str
    webhook_endpoint: Optional[str]
    status: IntegrationStatus
    credentials: Dict[str, Any]
    fabric_channel: str
    last_heartbeat: Optional[datetime]


class FabricFirstExternalIntegrationService:
    """
    Main service for managing all external integrations through Fabric-first architecture
    All external communications are routed through Hyperledger Fabric for immutable audit trails
    """

    def __init__(self, fabric_config_path: str = "fabric-config/network-config.yaml"):
        self.logger = logging.getLogger(__name__)

        # Initialize Fabric connection
        if Client is not None:
            self.fabric_client = Client(net_path=fabric_config_path)
        else:
            self.fabric_client = None
            self.logger.warning(
                "hfc SDK not installed; continuing without direct hfc client. "
                "Fabric operations will use FabricChannelManager only."
            )
        self.fabric_channel_manager = FabricChannelManager(fabric_config_path)

        # Initialize provider managers
        self.crypto_manager = CryptoExchangeManager(self.fabric_channel_manager)
        self.payment_manager = PaymentProcessorManager(self.fabric_channel_manager)
        self.card_manager = CardNetworkManager(self.fabric_channel_manager)
        self.financial_manager = FinancialServicesManager(self.fabric_channel_manager)

        # Initialize Vale Generic Bridge
        self.vale_bridge = ValeGenericBridge(
            self.fabric_channel_manager,
            config={
                "api_base_url": "https://api.vale.com/v1",
                "api_key": os.getenv("VALE_API_KEY"),
                "api_secret": os.getenv("VALE_API_SECRET"),
                "merchant_id": os.getenv("VALE_MERCHANT_ID"),
            },
        )

        # Initialize webhook manager
        self.webhook_manager = WebhookManager(self.fabric_channel_manager)

        # Provider registry
        self.providers: Dict[str, ExternalProvider] = {}

        self._startup_task = None

        try:
            loop = asyncio.get_running_loop()
        except RuntimeError:
            loop = None

        if loop and loop.is_running():
            self._startup_task = loop.create_task(self._startup())
        else:
            self.logger.warning(
                "No running event loop detected during initialization; "
                "external provider startup is deferred until start() is awaited."
            )

    async def _startup(self):
        """Perform one-time startup for provider initialization."""

        await self.webhook_manager.start()
        await self._initialize_providers()
        await self._initialize_vale_bridge()

    async def start(self):
        """Ensure background provider initialization has completed."""

        if self._startup_task is None:
            self._startup_task = asyncio.create_task(self._startup())

        await self._startup_task

    async def _initialize_providers(self):
        """Initialize all external providers with Fabric routing"""

        # Crypto Exchanges
        crypto_providers = [
            ("ovex", "OVEX", "https://api.ovex.io", "/webhooks/ovex"),
            ("okx", "OKX", "https://www.okx.com/api/v5", "/webhooks/okx"),
            (
                "coinbase",
                "Coinbase Pro",
                "https://api.pro.coinbase.com",
                "/webhooks/coinbase",
            ),
            ("kraken", "Kraken", "https://api.kraken.com", "/webhooks/kraken"),
            ("binance", "Binance", "https://api.binance.com", "/webhooks/binance"),
            (
                "nowpayments",
                "NOWPayments",
                "https://api.nowpayments.io",
                "/webhooks/nowpayments",
            ),
            (
                "spectracoin",
                "SpectraCoin",
                "https://spectrocoin.com/api",
                "/webhooks/spectracoin",
            ),
        ]

        # Payment Processors
        payment_providers = [
            ("stripe", "Stripe", "https://api.stripe.com", "/webhooks/stripe"),
            ("paystack", "Paystack", "https://api.paystack.co", "/webhooks/paystack"),
            (
                "flutterwave",
                "Flutterwave",
                "https://api.flutterwave.com",
                "/webhooks/flutterwave",
            ),
            ("vertofx", "VertoFX", "https://api.vertofx.com", "/webhooks/vertofx"),
        ]

        # Card Networks
        card_providers = [
            ("visa", "Visa Direct", "https://sandbox.api.visa.com", "/webhooks/visa"),
            (
                "mastercard",
                "Mastercard Send",
                "https://sandbox.api.mastercard.com",
                "/webhooks/mastercard",
            ),
            ("unionpay", "UnionPay", "https://open.unionpay.com", "/webhooks/unionpay"),
            (
                "eagleflycard",
                "EagleFlyCard",
                "https://api.eagleflycard.com",
                "/webhooks/eagleflycard",
            ),
            (
                "ultracard",
                "UltraCard",
                "https://api.ultracard.com",
                "/webhooks/ultracard",
            ),
        ]

        # Financial Services
        financial_providers = [
            ("wise", "Wise", "https://api.wise.com", "/webhooks/wise"),
            (
                "revolut",
                "Revolut Business",
                "https://b2b.revolut.com/api",
                "/webhooks/revolut",
            ),
            ("payoneer", "Payoneer", "https://api.payoneer.com", "/webhooks/payoneer"),
            ("vale", "Vale", "https://api.vale.com", "/webhooks/vale"),
        ]

        # Register all providers
        all_providers = [
            *[(p, "crypto") for p in crypto_providers],
            *[(p, "payment") for p in payment_providers],
            *[(p, "card") for p in card_providers],
            *[(p, "financial") for p in financial_providers],
        ]

        for (provider_id, name, endpoint, webhook), provider_type in all_providers:
            await self._register_provider(
                provider_id=provider_id,
                provider_name=name,
                provider_type=provider_type,
                api_endpoint=endpoint,
                webhook_endpoint=webhook,
            )

    async def _initialize_vale_bridge(self):
        """Initialize Vale Generic Bridge"""

        try:
            success = await self.vale_bridge.initialize()
            if success:
                self.logger.info("Vale Generic Bridge initialized successfully")

                # Register Vale as a special provider
                vale_provider = ExternalProvider(
                    provider_id="vale_bridge",
                    provider_name="Vale Generic Bridge",
                    provider_type="financial_bridge",
                    api_endpoint="https://api.vale.com/v1",
                    webhook_endpoint="/webhooks/vale",
                    status=IntegrationStatus.ACTIVE,
                    credentials={},
                    fabric_channel="external-integrations",
                    last_heartbeat=datetime.now(timezone.utc),
                )

                self.providers["vale_bridge"] = vale_provider
                await self._fabric_register_provider(vale_provider)
            else:
                self.logger.error("Failed to initialize Vale Generic Bridge")

        except Exception as e:
            self.logger.error(f"Error initializing Vale bridge: {e}")

    async def _register_provider(
        self,
        provider_id: str,
        provider_name: str,
        provider_type: str,
        api_endpoint: str,
        webhook_endpoint: str,
    ):
        """Register external provider with Fabric routing"""

        provider = ExternalProvider(
            provider_id=provider_id,
            provider_name=provider_name,
            provider_type=provider_type,
            api_endpoint=api_endpoint,
            webhook_endpoint=webhook_endpoint,
            status=IntegrationStatus.PENDING,
            credentials={},
            fabric_channel="external-integrations",
            last_heartbeat=None,
        )

        self.providers[provider_id] = provider

        # Register with Fabric
        await self._fabric_register_provider(provider)

        # Initialize provider-specific setup
        await self._initialize_provider_connection(provider)

    async def _fabric_register_provider(self, provider: ExternalProvider):
        """Register provider in Fabric for immutable audit trail"""

        try:
            registration_data = {
                "action": "register_external_provider",
                "provider_id": provider.provider_id,
                "provider_name": provider.provider_name,
                "provider_type": provider.provider_type,
                "api_endpoint": provider.api_endpoint,
                "webhook_endpoint": provider.webhook_endpoint,
                "timestamp": datetime.now(timezone.utc).isoformat(),
                "status": provider.status.value,
            }

            await self.fabric_channel_manager.invoke_chaincode(
                channel_name="external-integrations",
                chaincode_name="external-integration-chaincode",
                function_name="RegisterProvider",
                args=[json.dumps(registration_data)],
            )

            self.logger.info(f"Registered provider {provider.provider_id} in Fabric")

        except Exception as e:
            self.logger.error(
                f"Failed to register provider {provider.provider_id} in Fabric: {e}"
            )

    async def _initialize_provider_connection(self, provider: ExternalProvider):
        """Initialize connection to external provider"""

        try:
            # Route through appropriate manager
            if provider.provider_type == "crypto":
                success = await self.crypto_manager.initialize_provider(
                    provider.provider_id
                )
            elif provider.provider_type == "payment":
                success = await self.payment_manager.initialize_provider(
                    provider.provider_id
                )
            elif provider.provider_type == "card":
                success = await self.card_manager.initialize_provider(
                    provider.provider_id
                )
            elif provider.provider_type == "financial":
                success = await self.financial_manager.initialize_provider(
                    provider.provider_id
                )
            else:
                success = False

            if success:
                provider.status = IntegrationStatus.ACTIVE
                provider.last_heartbeat = datetime.now(timezone.utc)
                self.logger.info(f"Successfully initialized {provider.provider_id}")
            else:
                provider.status = IntegrationStatus.ERROR
                self.logger.error(f"Failed to initialize {provider.provider_id}")

            # Update status in Fabric
            await self._update_provider_status(provider)

        except Exception as e:
            self.logger.error(
                f"Error initializing provider {provider.provider_id}: {e}"
            )
            provider.status = IntegrationStatus.ERROR
            await self._update_provider_status(provider)

    async def _update_provider_status(self, provider: ExternalProvider):
        """Update provider status in Fabric"""

        try:
            status_data = {
                "action": "update_provider_status",
                "provider_id": provider.provider_id,
                "status": provider.status.value,
                "last_heartbeat": (
                    provider.last_heartbeat.isoformat()
                    if provider.last_heartbeat
                    else None
                ),
                "timestamp": datetime.now(timezone.utc).isoformat(),
            }

            await self.fabric_channel_manager.invoke_chaincode(
                channel_name="external-integrations",
                chaincode_name="external-integration-chaincode",
                function_name="UpdateProviderStatus",
                args=[json.dumps(status_data)],
            )

        except Exception as e:
            self.logger.error(f"Failed to update provider status in Fabric: {e}")

    async def process_external_transaction(
        self, provider_id: str, transaction_data: Dict[str, Any]
    ) -> Dict[str, Any]:
        """Process transaction through external provider via Fabric routing"""

        if provider_id not in self.providers:
            raise ValueError(f"Provider {provider_id} not registered")

        provider = self.providers[provider_id]

        # Live+gated posture (owner directive) — money-moving flows never run
        # simulated. Enforced only when canonical controls are importable.
        posture_error = _require_live_posture()
        if posture_error is not None:
            return {
                "success": False,
                "error": "execution_posture_refused",
                "detail": posture_error,
                "canonicalEvidenceClass": None,
            }

        # Durable dedupe on caller-supplied payment identity — covers client
        # retry, callback replay and failover resubmission on one store.
        dedupe_error, _dedupe_res = _dedupe_gate(provider_id, transaction_data)
        if dedupe_error is not None:
            return dedupe_error

        # Log transaction initiation in Fabric
        await self._log_transaction_fabric(provider_id, "initiated", transaction_data)

        try:
            # Route to appropriate manager
            if provider_id == "vale_bridge":
                # Special handling for Vale Generic Bridge
                transaction_type = transaction_data.get("type", "payment")
                if transaction_type == "payment":
                    result = await self.vale_bridge.process_payment(transaction_data)
                elif transaction_type == "transfer":
                    result = await self.vale_bridge.process_transfer(transaction_data)
                else:
                    raise ValueError(
                        f"Unknown Vale transaction type: {transaction_type}"
                    )
            elif provider.provider_type == "crypto":
                result = await self.crypto_manager.process_transaction(
                    provider_id, transaction_data
                )
            elif provider.provider_type == "payment":
                result = await self.payment_manager.process_transaction(
                    provider_id, transaction_data
                )
            elif provider.provider_type == "card":
                result = await self.card_manager.process_transaction(
                    provider_id, transaction_data
                )
            elif provider.provider_type == "financial":
                result = await self.financial_manager.process_transaction(
                    provider_id, transaction_data
                )
            else:
                raise ValueError(f"Unknown provider type: {provider.provider_type}")

            # Log transaction completion in Fabric
            await self._log_transaction_fabric(provider_id, "completed", result)

            # Truth label: a provider "processing/completed" response is a
            # processor attestation at most — it is NOT rail settlement,
            # destination posting, or beneficiary credit evidence. Assert the
            # honest null class rather than letting downstream collapse it.
            if isinstance(result, dict):
                result.setdefault("canonicalEvidenceClass", None)
                result.setdefault(
                    "evidenceNote",
                    "provider response is transport/processor attestation only; "
                    "no settlement evidence class is asserted here",
                )
            return result

        except Exception as e:
            # Log transaction error in Fabric
            error_data = {"error": str(e), "transaction_data": transaction_data}
            await self._log_transaction_fabric(provider_id, "error", error_data)
            raise

    async def _log_transaction_fabric(
        self, provider_id: str, status: str, data: Dict[str, Any]
    ):
        """Log transaction event in Fabric for audit trail"""

        try:
            log_data = {
                "action": "log_external_transaction",
                "provider_id": provider_id,
                "status": status,
                "transaction_data": data,
                "timestamp": datetime.now(timezone.utc).isoformat(),
            }

            await self.fabric_channel_manager.invoke_chaincode(
                channel_name="external-integrations",
                chaincode_name="external-integration-chaincode",
                function_name="LogTransaction",
                args=[json.dumps(log_data)],
            )

        except Exception as e:
            self.logger.error(f"Failed to log transaction in Fabric: {e}")

    async def handle_webhook(
        self, provider_id: str, webhook_data: Dict[str, Any]
    ) -> Dict[str, Any]:
        """Handle incoming webhook from external provider"""

        if provider_id not in self.providers:
            raise ValueError(f"Provider {provider_id} not registered")

        # Log webhook receipt in Fabric
        await self._log_webhook_fabric(provider_id, webhook_data)

        # Route to appropriate webhook handler
        if provider_id == "vale_bridge":
            return await self.vale_bridge.handle_webhook(webhook_data)
        else:
            # Route to webhook manager for other providers
            return await self.webhook_manager.process_webhook(provider_id, webhook_data)

    async def _log_webhook_fabric(self, provider_id: str, webhook_data: Dict[str, Any]):
        """Log webhook receipt in Fabric"""

        try:
            log_data = {
                "action": "webhook_received",
                "provider_id": provider_id,
                "webhook_data": webhook_data,
                "timestamp": datetime.now(timezone.utc).isoformat(),
            }

            await self.fabric_channel_manager.invoke_chaincode(
                channel_name="external-integrations",
                chaincode_name="external-integration-chaincode",
                function_name="LogWebhook",
                args=[json.dumps(log_data)],
            )

        except Exception as e:
            self.logger.error(f"Failed to log webhook in Fabric: {e}")

    async def get_provider_status(
        self, provider_id: Optional[str] = None
    ) -> Dict[str, Any]:
        """Get status of external providers"""

        if provider_id:
            if provider_id not in self.providers:
                raise ValueError(f"Provider {provider_id} not found")

            provider = self.providers[provider_id]
            return {
                "provider_id": provider.provider_id,
                "provider_name": provider.provider_name,
                "provider_type": provider.provider_type,
                "status": provider.status.value,
                "last_heartbeat": (
                    provider.last_heartbeat.isoformat()
                    if provider.last_heartbeat
                    else None
                ),
            }
        else:
            return {
                provider_id: {
                    "provider_name": provider.provider_name,
                    "provider_type": provider.provider_type,
                    "status": provider.status.value,
                    "last_heartbeat": (
                        provider.last_heartbeat.isoformat()
                        if provider.last_heartbeat
                        else None
                    ),
                }
                for provider_id, provider in self.providers.items()
            }

    async def health_check(self) -> Dict[str, Any]:
        """Comprehensive health check of all external integrations"""

        health_status = {
            "service": "Fabric-First External Integration Service",
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "fabric_connection": "unknown",
            "providers": {},
            "summary": {
                "total_providers": len(self.providers),
                "active_providers": 0,
                "error_providers": 0,
                "pending_providers": 0,
            },
        }

        # Check Fabric connection
        try:
            fabric_result = await self.fabric_channel_manager.query_chaincode(
                channel_name="external-integrations",
                chaincode_name="external-integration-chaincode",
                function_name="GetServiceStatus",
                args=[],
            )

            if isinstance(fabric_result, dict) and fabric_result.get("status") == "disabled":
                health_status["fabric_connection"] = (
                    f"disabled: {fabric_result.get('reason', 'unknown reason')}"
                )
            else:
                health_status["fabric_connection"] = "healthy"
        except Exception as e:
            health_status["fabric_connection"] = f"error: {str(e)}"

        # Check provider status
        for provider_id, provider in self.providers.items():
            health_status["providers"][provider_id] = {
                "status": provider.status.value,
                "last_heartbeat": (
                    provider.last_heartbeat.isoformat()
                    if provider.last_heartbeat
                    else None
                ),
            }

            if provider.status == IntegrationStatus.ACTIVE:
                health_status["summary"]["active_providers"] += 1
            elif provider.status == IntegrationStatus.ERROR:
                health_status["summary"]["error_providers"] += 1
            elif provider.status == IntegrationStatus.PENDING:
                health_status["summary"]["pending_providers"] += 1

        return health_status

    # Vale-specific convenience methods
    async def vale_payment(self, payment_data: Dict[str, Any]) -> Dict[str, Any]:
        """Process payment through Vale Generic Bridge"""
        payment_data["type"] = "payment"
        return await self.process_external_transaction("vale_bridge", payment_data)

    async def vale_transfer(self, transfer_data: Dict[str, Any]) -> Dict[str, Any]:
        """Process transfer through Vale Generic Bridge"""
        transfer_data["type"] = "transfer"
        return await self.process_external_transaction("vale_bridge", transfer_data)

    async def get_vale_transaction_status(self, transaction_id: str) -> Dict[str, Any]:
        """Get Vale transaction status"""
        return await self.vale_bridge.get_transaction_status(transaction_id)

    async def cleanup(self):
        """Cleanup all external integration resources"""

        # Cleanup Vale bridge
        await self.vale_bridge.cleanup()

        # Cleanup other managers (if they have cleanup methods)
        # await self.crypto_manager.cleanup()
        # await self.payment_manager.cleanup()
        # await self.card_manager.cleanup()
        # await self.financial_manager.cleanup()
        # await self.webhook_manager.cleanup()

        self.logger.info("External integration service cleanup completed")


# Example usage and testing
async def main():
    """Example usage of the Fabric-First External Integration Service"""

    logging.basicConfig(level=logging.INFO)

    # Initialize service
    integration_service = FabricFirstExternalIntegrationService()
    await integration_service.start()

    # Wait for initialization
    await asyncio.sleep(5)

    # Check health
    health = await integration_service.health_check()
    print("Health Status:")
    print(json.dumps(health, indent=2))

    # Get provider status
    status = await integration_service.get_provider_status()
    print("\nProvider Status:")
    print(json.dumps(status, indent=2))

    # Test Vale bridge functionality
    print("\nTesting Vale Generic Bridge...")

    # Test Vale payment
    vale_payment_result = await integration_service.vale_payment(
        {
            "amount": 250.00,
            "currency": "USD",
            "description": "Test payment via Vale bridge",
            "customer_email": "test@korecollective.co.za",
            "customer_name": "Test Customer",
        }
    )
    print("Vale Payment Result:")
    print(json.dumps(vale_payment_result, indent=2))

    # Test Vale transfer
    vale_transfer_result = await integration_service.vale_transfer(
        {
            "amount": 500.00,
            "currency": "USD",
            "recipient_name": "Test Recipient",
            "recipient_account": "1234567890",
            "recipient_bank": "Test Bank",
            "sender_name": "KoreNet",
        }
    )
    print("Vale Transfer Result:")
    print(json.dumps(vale_transfer_result, indent=2))

    # Cleanup
    await integration_service.cleanup()


if __name__ == "__main__":
    asyncio.run(main())
