"""
KoreNet Fabric-First Database Service
All microservice communication goes through Hyperledger Fabric
APIs are only for external communication and fallback scenarios
"""

import asyncio
import logging
from typing import Dict, List, Optional, Any, Union
import grpc
from grpc import aio
import redis
import pika
import json
import uuid
from datetime import datetime, timezone
from concurrent.futures import ThreadPoolExecutor

# gRPC imports
from grpc_reflection.v1alpha import reflection
import database_service_pb2
import database_service_pb2_grpc

# Fabric SDK imports
try:
    from hfc.fabric import Client
    from hfc.fabric_network import Gateway, Network, Contract
except ModuleNotFoundError:
    Client = Any  # type: ignore[assignment]
    Gateway = Any  # type: ignore[assignment]
    Network = Any  # type: ignore[assignment]
    Contract = Any  # type: ignore[assignment]

# Database imports
import asyncpg
from motor.motor_asyncio import AsyncIOMotorClient

# Monitoring imports
from prometheus_client import Counter, Histogram, Gauge, start_http_server
import structlog

# Configure structured logging
structlog.configure(
    processors=[
        structlog.stdlib.filter_by_level,
        structlog.stdlib.add_logger_name,
        structlog.stdlib.add_log_level,
        structlog.stdlib.PositionalArgumentsFormatter(),
        structlog.processors.TimeStamper(fmt="iso"),
        structlog.processors.StackInfoRenderer(),
        structlog.processors.format_exc_info,
        structlog.processors.UnicodeDecoder(),
        structlog.processors.JSONRenderer(),
    ],
    context_class=dict,
    logger_factory=structlog.stdlib.LoggerFactory(),
    wrapper_class=structlog.stdlib.BoundLogger,
    cache_logger_on_first_use=True,
)

logger = structlog.get_logger()


async def assert_may_act(conn, action: str) -> None:
    """Autonomy latch — FOR SHARE read on the caller's connection (asyncpg).

    Standalone service: cannot import korenet_infrastructure at runtime, so the
    check is implemented inline against the same kore_control.autonomy_latch
    row. Fail-closed: no row or a non-ARMED state refuses the write. Call
    inside conn.transaction() so the row lock holds for the write."""
    row = await conn.fetchrow(
        "SELECT state FROM kore_control.autonomy_latch WHERE id = 1 FOR SHARE"
    )
    if not row or str(row["state"]).upper() != "ARMED":
        raise RuntimeError(
            f"Refused '{action}': autonomy latch not ARMED"
        )


class FabricChannelManager:
    """Manages Hyperledger Fabric channels for microservice communication"""

    def __init__(self, gateway: Gateway):
        self.gateway = gateway
        self.channels = {}
        self.contracts = {}
        self.contract_chaincodes = {}
        self.fabric_enabled = hasattr(gateway, "get_network")
        self.fabric_disabled_reason = None
        if not self.fabric_enabled:
            if isinstance(gateway, str):
                self.fabric_disabled_reason = (
                    f"Fabric gateway not initialized from config path: {gateway}"
                )
            elif gateway is None:
                self.fabric_disabled_reason = "Fabric gateway is not configured"
            else:
                self.fabric_disabled_reason = (
                    "Fabric gateway is not initialized with get_network support"
                )
        self.logger = structlog.get_logger(self.__class__.__name__)

        if not self.fabric_enabled:
            self.logger.warning(
                "FabricChannelManager running with Fabric disabled",
                reason=self.fabric_disabled_reason,
            )

    async def initialize_channels(self):
        """Initialize all Fabric channels for microservice communication"""
        channel_configs = {
            "microservice-comm": {
                "chaincode": "korenet-microservice-comm",
                "description": "Primary channel for microservice communication",
            },
            "transaction-channel": {
                "chaincode": "korenet-transactions",
                "description": "Transaction processing channel",
            },
            "settlement-channel": {
                "chaincode": "korenet-settlements",
                "description": "Settlement processing channel",
            },
            "compliance-channel": {
                "chaincode": "korenet-compliance",
                "description": "Compliance and audit channel",
            },
            "notification-channel": {
                "chaincode": "korenet-notifications",
                "description": "Service notifications and events",
            },
            "krpt-channel": {
                "chaincode": "korenet-krpt",
                "description": "KRPT trigger and automation channel",
            },
            "oracle-channel": {
                "chaincode": "korenet-oracle",
                "description": "Bridge oracle attestation and proof events",
            },
        }

        for channel_name, config in channel_configs.items():
            try:
                network = await self.gateway.get_network(channel_name)
                contract = network.get_contract(config["chaincode"])

                self.channels[channel_name] = network
                self.contracts[channel_name] = contract
                self.contract_chaincodes[channel_name] = config["chaincode"]

                self.logger.info(
                    "Initialized Fabric channel",
                    channel=channel_name,
                    chaincode=config["chaincode"],
                )
            except Exception as e:
                self.logger.error(
                    "Failed to initialize Fabric channel",
                    channel=channel_name,
                    error=str(e),
                )
                raise

    async def _resolve_contract(self, channel_name: str, chaincode_name: str):
        """Resolve and cache contract for a channel/chaincode pair."""
        if not self.fabric_enabled:
            raise RuntimeError(self.fabric_disabled_reason or "Fabric is disabled")

        existing_contract = self.contracts.get(channel_name)
        existing_chaincode = self.contract_chaincodes.get(channel_name)

        if existing_contract is not None and existing_chaincode == chaincode_name:
            return existing_contract

        if not hasattr(self.gateway, "get_network"):
            raise RuntimeError(
                "Fabric gateway is not initialized with get_network support"
            )

        network = self.channels.get(channel_name)
        if network is None:
            network = await self.gateway.get_network(channel_name)
            self.channels[channel_name] = network

        contract = network.get_contract(chaincode_name)
        self.contracts[channel_name] = contract
        self.contract_chaincodes[channel_name] = chaincode_name
        return contract

    @staticmethod
    def _decode_fabric_result(result: Any) -> Any:
        """Best-effort decode of Fabric response payloads."""
        if result is None:
            return None

        if isinstance(result, (bytes, bytearray)):
            decoded = result.decode("utf-8")
            try:
                return json.loads(decoded)
            except json.JSONDecodeError:
                return decoded

        if isinstance(result, str):
            try:
                return json.loads(result)
            except json.JSONDecodeError:
                return result

        return result

    async def invoke_chaincode(
        self,
        channel_name: str,
        chaincode_name: str,
        function_name: str,
        args: Optional[List[str]] = None,
        **_: Any,
    ) -> Any:
        """Invoke a chaincode transaction on Fabric."""
        if not self.fabric_enabled:
            self.logger.warning(
                "Skipping Fabric invoke because gateway is unavailable",
                channel_name=channel_name,
                chaincode_name=chaincode_name,
                function_name=function_name,
                reason=self.fabric_disabled_reason,
            )
            return {
                "status": "disabled",
                "reason": self.fabric_disabled_reason,
                "channel_name": channel_name,
                "chaincode_name": chaincode_name,
                "function_name": function_name,
            }

        contract = await self._resolve_contract(channel_name, chaincode_name)
        tx_args = args or []
        result = await contract.submit_transaction(function_name, *tx_args)
        return self._decode_fabric_result(result)

    async def query_chaincode(
        self,
        channel_name: str,
        chaincode_name: str,
        function_name: str,
        args: Optional[List[str]] = None,
        **_: Any,
    ) -> Any:
        """Query chaincode state from Fabric without submitting a transaction."""
        if not self.fabric_enabled:
            self.logger.warning(
                "Skipping Fabric query because gateway is unavailable",
                channel_name=channel_name,
                chaincode_name=chaincode_name,
                function_name=function_name,
                reason=self.fabric_disabled_reason,
            )
            return {
                "status": "disabled",
                "reason": self.fabric_disabled_reason,
                "channel_name": channel_name,
                "chaincode_name": chaincode_name,
                "function_name": function_name,
            }

        contract = await self._resolve_contract(channel_name, chaincode_name)
        query_args = args or []
        result = await contract.evaluate_transaction(function_name, *query_args)
        return self._decode_fabric_result(result)

    async def invoke_microservice_function(
        self,
        target_service: str,
        function: str,
        args: List[str],
        channel: str = "microservice-comm",
    ) -> Dict[str, Any]:
        """Invoke function on target microservice through Fabric"""
        try:
            contract = self.contracts[channel]

            # Prepare the microservice communication payload
            payload = {
                "target_service": target_service,
                "function": function,
                "args": args,
                "timestamp": datetime.now(timezone.utc).isoformat(),
                "request_id": str(uuid.uuid4()),
            }

            # Submit transaction to Fabric
            result = await contract.submit_transaction(
                "InvokeMicroservice", json.dumps(payload)
            )

            response = json.loads(result.decode("utf-8"))

            self.logger.info(
                "Microservice function invoked via Fabric",
                target_service=target_service,
                function=function,
                request_id=payload["request_id"],
            )

            return response

        except Exception as e:
            self.logger.error(
                "Failed to invoke microservice function via Fabric",
                target_service=target_service,
                function=function,
                error=str(e),
            )
            raise

    async def publish_service_event(
        self,
        event_type: str,
        event_data: Dict[str, Any],
        channel: str = "notification-channel",
    ) -> str:
        """Publish service event through Fabric for other microservices"""
        try:
            contract = self.contracts[channel]

            event_payload = {
                "event_type": event_type,
                "event_data": event_data,
                "source_service": "database-service",
                "timestamp": datetime.now(timezone.utc).isoformat(),
                "event_id": str(uuid.uuid4()),
            }

            result = await contract.submit_transaction(
                "PublishServiceEvent", json.dumps(event_payload)
            )

            self.logger.info(
                "Service event published via Fabric",
                event_type=event_type,
                event_id=event_payload["event_id"],
            )

            return event_payload["event_id"]

        except Exception as e:
            self.logger.error(
                "Failed to publish service event via Fabric",
                event_type=event_type,
                error=str(e),
            )
            raise


class KoreNetFabricDatabaseService(database_service_pb2_grpc.DatabaseServiceServicer):
    """
    Fabric-First Database Service
    All microservice communication routed through Hyperledger Fabric
    gRPC APIs serve only external clients and fallback scenarios
    """

    def __init__(self):
        self.logger = structlog.get_logger(self.__class__.__name__)

        # Fabric components (primary communication layer)
        self.fabric_gateway = None
        self.fabric_channel_manager = None

        # Traditional components (fallback and data persistence)
        self.redis_pool = None
        self.pg_pool = None
        self.mongo_client = None
        self.rabbitmq_connection = None
        self.rabbitmq_channel = None

        # Fabric-first metrics
        self.fabric_operations = Counter(
            "korenet_fabric_operations_total",
            "Total Fabric operations",
            ["channel", "operation", "status"],
        )
        self.microservice_calls = Counter(
            "korenet_microservice_calls_total",
            "Microservice calls via Fabric",
            ["target_service", "function", "status"],
        )
        self.fabric_events = Counter(
            "korenet_fabric_events_total",
            "Fabric service events",
            ["event_type", "status"],
        )
        self.api_fallbacks = Counter(
            "korenet_api_fallbacks_total",
            "API fallback usage when Fabric unavailable",
            ["operation"],
        )

        # Traditional metrics
        self.transaction_counter = Counter(
            "korenet_transactions_total",
            "Total transactions processed",
            ["operation", "status", "source"],
        )
        self.settlement_counter = Counter(
            "korenet_settlements_total",
            "Total settlements processed",
            ["status", "source"],
        )
        self.operation_duration = Histogram(
            "korenet_operation_duration_seconds",
            "Duration of operations",
            ["operation", "source"],
        )

    async def initialize(self):
        """Initialize service with Fabric-first architecture"""
        try:
            # Initialize Fabric first (primary communication layer)
            await self._init_fabric_gateway()
            await self._init_fabric_channels()

            # Initialize traditional components (data persistence and fallback)
            await self._init_redis()
            await self._init_postgresql()
            await self._init_mongodb()
            await self._init_rabbitmq()

            # Setup Fabric event listeners for microservice communication
            await self._setup_fabric_event_listeners()

            self.logger.info("Fabric-first database service initialized successfully")

        except Exception as e:
            self.logger.error(
                "Failed to initialize Fabric-first database service", error=str(e)
            )
            raise

    async def _init_fabric_gateway(self):
        """Initialize Hyperledger Fabric Gateway (primary communication layer)"""
        try:
            # Initialize Fabric client
            client = Client()

            # Load network configuration
            await client.load_from_config("/etc/fabric/network-config.yaml")

            # Initialize gateway
            self.fabric_gateway = Gateway(client)

            # Connect to gateway with user credentials
            await self.fabric_gateway.connect(
                "/etc/fabric/certs/user.key",
                "/etc/fabric/certs/user.crt",
                "KoreNetUser",
            )

            self.logger.info("Fabric Gateway initialized successfully")

        except Exception as e:
            self.logger.error("Failed to initialize Fabric Gateway", error=str(e))
            raise

    async def _init_fabric_channels(self):
        """Initialize Fabric channels for microservice communication"""
        try:
            self.fabric_channel_manager = FabricChannelManager(self.fabric_gateway)
            await self.fabric_channel_manager.initialize_channels()

            # Wire Fabric to the L.I.F.E. Bridge (and its escrow) so bridge
            # lifecycle + escrow events broadcast to the canonical channels.
            try:
                from korenet_infrastructure.bridges.life_bridge import (
                    set_fabric_channel_manager,
                )

                set_fabric_channel_manager(self.fabric_channel_manager)
            except Exception as exc:  # noqa: BLE001 - wiring is best-effort
                self.logger.warning(
                    "Could not wire Fabric channel manager to L.I.F.E. Bridge",
                    error=str(exc),
                )

            self.logger.info(
                "Fabric channels initialized for microservice communication"
            )

        except Exception as e:
            self.logger.error("Failed to initialize Fabric channels", error=str(e))
            raise

    async def _setup_fabric_event_listeners(self):
        """Setup Fabric event listeners for microservice communication"""
        try:
            # Listen for microservice communication events
            await self._setup_microservice_event_listener()

            # Listen for KRPT trigger events
            await self._setup_krpt_event_listener()

            # Listen for compliance events
            await self._setup_compliance_event_listener()

            self.logger.info("Fabric event listeners setup complete")

        except Exception as e:
            self.logger.error("Failed to setup Fabric event listeners", error=str(e))
            raise

    async def _setup_microservice_event_listener(self):
        """Listen for microservice communication events via Fabric"""
        try:
            contract = self.fabric_channel_manager.contracts["microservice-comm"]

            # Setup event listener for microservice requests
            await contract.add_contract_listener(
                "MicroserviceRequest", self._handle_microservice_request
            )

            self.logger.info("Microservice communication event listener active")

        except Exception as e:
            self.logger.error(
                "Failed to setup microservice event listener", error=str(e)
            )
            raise

    async def _handle_microservice_request(self, event):
        """Handle incoming microservice requests via Fabric"""
        try:
            payload = json.loads(event.payload.decode("utf-8"))

            target_service = payload.get("target_service")
            function = payload.get("function")
            args = payload.get("args", [])
            request_id = payload.get("request_id")

            self.logger.info(
                "Processing microservice request via Fabric",
                target_service=target_service,
                function=function,
                request_id=request_id,
            )

            # Process the microservice request
            if target_service == "database-service":
                result = await self._process_database_function(function, args)
            else:
                # Forward to appropriate microservice via Fabric
                result = await self.fabric_channel_manager.invoke_microservice_function(
                    target_service, function, args
                )

            # Publish response back via Fabric
            await self.fabric_channel_manager.publish_service_event(
                "microservice_response",
                {"request_id": request_id, "result": result, "status": "success"},
            )

            self.microservice_calls.labels(
                target_service=target_service, function=function, status="success"
            ).inc()

        except Exception as e:
            self.logger.error("Failed to handle microservice request", error=str(e))

            # Publish error response
            await self.fabric_channel_manager.publish_service_event(
                "microservice_response",
                {"request_id": request_id, "error": str(e), "status": "error"},
            )

            self.microservice_calls.labels(
                target_service=target_service, function=function, status="error"
            ).inc()

    async def _process_database_function(
        self, function: str, args: List[str]
    ) -> Dict[str, Any]:
        """Process database functions invoked via Fabric"""
        try:
            if function == "create_transaction":
                return await self._fabric_create_transaction(args)
            elif function == "update_transaction_status":
                return await self._fabric_update_transaction_status(args)
            elif function == "create_settlement":
                return await self._fabric_create_settlement(args)
            elif function == "process_compliance_check":
                return await self._fabric_process_compliance_check(args)
            elif function == "trigger_krpt_process":
                return await self._fabric_trigger_krpt_process(args)
            else:
                raise ValueError(f"Unknown database function: {function}")

        except Exception as e:
            self.logger.error(
                "Failed to process database function", function=function, error=str(e)
            )
            raise

    async def _fabric_create_transaction(self, args: List[str]) -> Dict[str, Any]:
        """Create transaction through Fabric-first workflow"""
        try:
            transaction_data = json.loads(args[0])

            # Record transaction in Fabric ledger first
            contract = self.fabric_channel_manager.contracts["transaction-channel"]
            result = await contract.submit_transaction(
                "CreateTransaction", json.dumps(transaction_data)
            )

            # Then persist to traditional database
            async with self.pg_pool.acquire() as conn:
                async with conn.transaction():
                    await assert_may_act(conn, "fabric_create_transaction")
                    await conn.execute(
                        """
                    INSERT INTO korenet.transactions
                    (id, amount, currency, sender_id, receiver_id, status, transaction_type, reference, description, metadata)
                    VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9, $10)
                    """,
                    transaction_data["id"],
                    float(transaction_data["amount"]),
                    transaction_data["currency"],
                    transaction_data["sender_id"],
                    transaction_data["receiver_id"],
                    transaction_data["status"],
                    transaction_data.get("transaction_type", "transfer"),
                    transaction_data.get("reference"),
                    transaction_data.get("description"),
                    json.dumps(transaction_data.get("metadata", {})),
                )

            # Cache in Redis
            cache_key = f"tx:{transaction_data['id']}"
            await self.redis_pool.setex(cache_key, 3600, json.dumps(transaction_data))

            # Notify other microservices via Fabric
            await self.fabric_channel_manager.publish_service_event(
                "transaction_created", transaction_data
            )

            self.transaction_counter.labels(
                operation="create", status="success", source="fabric"
            ).inc()

            self.logger.info(
                "Transaction created via Fabric-first workflow",
                transaction_id=transaction_data["id"],
            )

            return {
                "transaction_id": transaction_data["id"],
                "status": "created",
                "fabric_tx_id": result.transaction_id,
            }

        except Exception as e:
            self.logger.error("Failed to create transaction via Fabric", error=str(e))
            self.transaction_counter.labels(
                operation="create", status="error", source="fabric"
            ).inc()
            raise

    # External API methods (fallback when Fabric unavailable)
    async def CreateTransaction(
        self, request, context
    ) -> database_service_pb2.TransactionResponse:
        """
        External API for transaction creation (fallback scenario)
        Primary path is through Fabric microservice communication
        """
        try:
            # Check if Fabric is available
            if self.fabric_gateway and self.fabric_channel_manager:
                # Route through Fabric
                result = await self.fabric_channel_manager.invoke_microservice_function(
                    "database-service", "create_transaction", [request.transaction_data]
                )

                return database_service_pb2.TransactionResponse(
                    transaction_id=result["transaction_id"],
                    status=result["status"],
                    success=True,
                    message="Transaction created via Fabric",
                )
            else:
                # Fallback to direct API processing
                self.api_fallbacks.labels(operation="create_transaction").inc()
                return await self._fallback_create_transaction(request, context)

        except Exception as e:
            self.logger.error("Failed to create transaction", error=str(e))
            return database_service_pb2.TransactionResponse(
                success=False, message=f"Transaction creation failed: {str(e)}"
            )

    async def _fallback_create_transaction(self, request, context):
        """Fallback transaction creation when Fabric unavailable"""
        try:
            # Process transaction directly (traditional way)
            transaction_data = json.loads(request.transaction_data)
            transaction_id = str(uuid.uuid4())
            transaction_data["id"] = transaction_id

            # Store in PostgreSQL
            async with self.pg_pool.acquire() as conn:
                async with conn.transaction():
                    await assert_may_act(conn, "fallback_create_transaction")
                    await conn.execute(
                        """
                    INSERT INTO korenet.transactions 
                    (id, amount, currency, sender_id, receiver_id, status, transaction_type, reference, description)
                    VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9)
                    """,
                    transaction_id,
                    float(transaction_data["amount"]),
                    transaction_data["currency"],
                    transaction_data["sender_id"],
                    transaction_data["receiver_id"],
                    "pending",
                    transaction_data.get("transaction_type", "transfer"),
                    transaction_data.get("reference"),
                    transaction_data.get("description"),
                )

            # Cache in Redis
            cache_key = f"tx:{transaction_id}"
            await self.redis_pool.setex(cache_key, 3600, json.dumps(transaction_data))

            self.transaction_counter.labels(
                operation="create", status="success", source="api_fallback"
            ).inc()

            self.logger.warning(
                "Transaction created via API fallback",
                transaction_id=transaction_id,
                reason="Fabric unavailable",
            )

            return database_service_pb2.TransactionResponse(
                transaction_id=transaction_id,
                status="pending",
                success=True,
                message="Transaction created via API fallback",
            )

        except Exception as e:
            self.logger.error("Fallback transaction creation failed", error=str(e))
            raise


# Fabric-first initialization functions
async def _init_redis(self):
    """Initialize Redis connection (data cache and fallback)"""
    try:
        self.redis_pool = redis.ConnectionPool(
            host=os.getenv("REDIS_HOST", "localhost"),
            port=int(os.getenv("REDIS_PORT", 6379)),
            password=os.getenv("REDIS_PASSWORD"),
            db=int(os.getenv("REDIS_DB", 0)),
            max_connections=20,
            retry_on_timeout=True,
            health_check_interval=30,
        )

        # Test connection
        redis_client = redis.Redis(connection_pool=self.redis_pool)
        await redis_client.ping()

        self.logger.info("Redis connection established (cache and fallback)")

    except Exception as e:
        self.logger.error("Failed to initialize Redis", error=str(e))
        raise


async def serve_fabric_first():
    """Start the Fabric-first database service"""
    logger.info("Starting KoreNet Fabric-First Database Service")

    # Create service instance
    service = KoreNetFabricDatabaseService()
    await service.initialize()

    # Start Prometheus metrics server
    start_http_server(9090)

    # Create gRPC server for external APIs (fallback)
    server = aio.server(ThreadPoolExecutor(max_workers=10))
    database_service_pb2_grpc.add_DatabaseServiceServicer_to_server(service, server)

    # Enable gRPC reflection for debugging
    SERVICE_NAMES = (
        database_service_pb2.DESCRIPTOR.services_by_name["DatabaseService"].full_name,
        reflection.SERVICE_NAME,
    )
    reflection.enable_server_reflection(SERVICE_NAMES, server)

    # Configure server
    listen_addr = "[::]:50051"
    server.add_insecure_port(listen_addr)

    logger.info(f"Fabric-first database service starting on {listen_addr}")

    # Start server
    await server.start()

    try:
        await server.wait_for_termination()
    except KeyboardInterrupt:
        logger.info("Shutting down Fabric-first database service")
        await server.stop(5)

        # Cleanup Fabric connections
        if service.fabric_gateway:
            service.fabric_gateway.disconnect()


if __name__ == "__main__":
    asyncio.run(serve_fabric_first())
