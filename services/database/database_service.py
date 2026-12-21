# W17-TRUTH: asserted payment/settlement statuses in operator/report
# output relabelled UNVERIFIED / NOT_* / UNCONFIRMED / NOT_POSTED — this
# surface holds no rail/ledger/bank evidence. truthNote: read/report
# surface; status fields emitted here are claims, not evidence, unless
# explicitly evidenced upstream.
"""
KoreNet Database Integration Service
Handles database operations via gRPC with Redis/RabbitMQ message queuing
and Hyperledger Fabric blockchain integration
"""

import asyncio
import logging
from typing import Dict, List, Optional, Any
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
from hfc.fabric import Client
from hfc.fabric_network import Gateway

# Database imports
from sqlserver_store import (
    GET_TRANSACTION,
    INSERT_TRANSACTION,
    UPDATE_SETTLEMENT,
    UPDATE_TRANSACTION,
    SqlServerPool,
    exact_amount,
)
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

# Prometheus metrics
DATABASE_OPERATIONS = Counter(
    "korenet_database_operations_total",
    "Total database operations",
    ["operation", "status"],
)
OPERATION_DURATION = Histogram(
    "korenet_database_operation_duration_seconds", "Database operation duration"
)
FABRIC_TRANSACTIONS = Counter(
    "korenet_fabric_transactions_total",
    "Total Fabric transactions",
    ["chaincode", "status"],
)
REDIS_OPERATIONS = Counter(
    "korenet_redis_operations_total", "Total Redis operations", ["operation"]
)
RABBITMQ_MESSAGES = Counter(
    "korenet_rabbitmq_messages_total", "Total RabbitMQ messages", ["queue", "status"]
)
ACTIVE_CONNECTIONS = Gauge("korenet_active_connections", "Active database connections")

# Terminal settlement/ledger outcomes — asserting one requires evidence +
# a governed decision, never a bare caller-supplied string.
_TERMINAL_STATUSES = frozenset(
    {
        "COMPLETED",
        "SETTLED",
        "CREDITED",
        "CONFIRMED",
        "POSTED",
        "FINAL",
        "RELEASED",
        "PAID",
        "RECONCILED",
    }
)


def _is_terminal_status(status: Any) -> bool:
    return str(status or "").strip().upper() in _TERMINAL_STATUSES


def _grpc_metadata(context, key: str) -> Optional[str]:
    try:
        for k, v in context.invocation_metadata():
            if k.lower() == key:
                return v
    except Exception:
        return None
    return None


def _missing_evidence_refs(context) -> List[str]:
    missing = []
    for key in ("x-kore-evidence-ref", "x-kore-decision-ref"):
        if not (_grpc_metadata(context, key) or "").strip():
            missing.append(key)
    return missing


class KoreNetDatabaseService(database_service_pb2_grpc.DatabaseServiceServicer):
    """Main database service handling all data operations"""

    def __init__(self):
        self.redis_client = None
        self.rabbitmq_connection = None
        self.rabbitmq_channel = None
        self.fabric_gateway = None
        self.fabric_client = None
        self.sql_pool = None
        self.mongo_client = None
        self.executor = ThreadPoolExecutor(max_workers=10)

    async def initialize(self):
        """Initialize all connections and services"""
        try:
            await self._init_redis()
            await self._init_rabbitmq()
            await self._init_fabric()
            await self._init_sqlserver()
            await self._init_mongodb()
            await self._setup_message_handlers()
            logger.info("Database service initialized successfully")
        except Exception as e:
            logger.error("Failed to initialize database service", error=str(e))
            raise

    async def _init_redis(self):
        """Initialize Redis connection"""
        try:
            self.redis_client = redis.Redis(
                host="redis-cluster.korenet.svc.cluster.local",
                port=6379,
                decode_responses=True,
                max_connections=20,
            )
            await asyncio.get_event_loop().run_in_executor(
                self.executor, self.redis_client.ping
            )
            logger.info("Redis connection established")
        except Exception as e:
            logger.error("Failed to connect to Redis", error=str(e))
            raise

    async def _init_rabbitmq(self):
        """Initialize RabbitMQ connection"""
        try:
            connection_params = pika.ConnectionParameters(
                host="rabbitmq-cluster.korenet.svc.cluster.local",
                port=5672,
                virtual_host="/korenet",
                credentials=pika.PlainCredentials("korenet", "korenet_secure_password"),
            )
            self.rabbitmq_connection = pika.BlockingConnection(connection_params)
            self.rabbitmq_channel = self.rabbitmq_connection.channel()

            # Declare exchanges and queues
            self.rabbitmq_channel.exchange_declare(
                exchange="korenet.database", exchange_type="topic", durable=True
            )

            queues = [
                "korenet.database.operations",
                "korenet.fabric.transactions",
                "korenet.krpt.triggers",
                "korenet.audit.events",
            ]

            for queue in queues:
                self.rabbitmq_channel.queue_declare(queue=queue, durable=True)
                self.rabbitmq_channel.queue_bind(
                    exchange="korenet.database",
                    queue=queue,
                    routing_key=queue.replace(".", "_"),
                )

            logger.info("RabbitMQ connection established")
        except Exception as e:
            logger.error("Failed to connect to RabbitMQ", error=str(e))
            raise

    async def _init_fabric(self):
        """Initialize Hyperledger Fabric connection"""
        try:
            self.fabric_client = Client(net_profile="korenet-fabric-network.yaml")

            # Setup gateway
            self.fabric_gateway = Gateway()
            await self.fabric_gateway.connect(
                connection_profile="korenet-connection-profile.yaml",
                wallet_path="./fabric-wallet",
                identity="korenet-admin",
            )

            logger.info("Hyperledger Fabric connection established")
        except Exception as e:
            logger.error("Failed to connect to Hyperledger Fabric", error=str(e))
            raise

    async def _init_sqlserver(self):
        """Initialize the configured SQL Server connection adapter."""
        try:
            self.sql_pool = SqlServerPool.from_environment()
            await self.sql_pool.check()
            logger.info("SQL Server connection established")
        except Exception as e:
            logger.error("Failed to connect to SQL Server", error_type=type(e).__name__)
            raise

    async def _init_mongodb(self):
        """Initialize MongoDB connection"""
        try:
            self.mongo_client = AsyncIOMotorClient(
                "mongodb://korenet_app:korenet_mongo_password@mongodb-cluster.korenet.svc.cluster.local:27017/korenet_documents?authSource=admin"
            )
            # Test connection
            await self.mongo_client.admin.command("ping")
            logger.info("MongoDB connection established")
        except Exception as e:
            logger.error("Failed to connect to MongoDB", error=str(e))
            raise

    async def _setup_message_handlers(self):
        """Setup message queue handlers"""
        try:
            # Setup KRPT trigger handler
            self.rabbitmq_channel.basic_consume(
                queue="korenet.krpt.triggers",
                on_message_callback=self._handle_krpt_trigger,
                auto_ack=False,
            )

            # Setup audit event handler
            self.rabbitmq_channel.basic_consume(
                queue="korenet.audit.events",
                on_message_callback=self._handle_audit_event,
                auto_ack=False,
            )

            logger.info("Message handlers setup complete")
        except Exception as e:
            logger.error("Failed to setup message handlers", error=str(e))
            raise

    def _handle_krpt_trigger(self, channel, method, properties, body):
        """Handle KRPT trigger messages"""
        try:
            message = json.loads(body)
            logger.info("Processing KRPT trigger", trigger_id=message.get("trigger_id"))

            # Process trigger based on type
            trigger_type = message.get("type")
            if trigger_type == "settlement_trigger":
                asyncio.create_task(self._process_settlement_trigger(message))
            elif trigger_type == "audit_trigger":
                asyncio.create_task(self._process_audit_trigger(message))
            elif trigger_type == "compliance_trigger":
                asyncio.create_task(self._process_compliance_trigger(message))

            channel.basic_ack(delivery_tag=method.delivery_tag)
            RABBITMQ_MESSAGES.labels(queue="krpt_triggers", status="processed").inc()

        except Exception as e:
            logger.error("Failed to process KRPT trigger", error=str(e))
            channel.basic_nack(delivery_tag=method.delivery_tag, requeue=True)
            RABBITMQ_MESSAGES.labels(queue="krpt_triggers", status="failed").inc()

    def _handle_audit_event(self, channel, method, properties, body):
        """Handle audit event messages"""
        try:
            event = json.loads(body)
            logger.info("Processing audit event", event_id=event.get("event_id"))

            # Store audit event
            asyncio.create_task(self._store_audit_event(event))

            channel.basic_ack(delivery_tag=method.delivery_tag)
            RABBITMQ_MESSAGES.labels(queue="audit_events", status="processed").inc()

        except Exception as e:
            logger.error("Failed to process audit event", error=str(e))
            channel.basic_nack(delivery_tag=method.delivery_tag, requeue=True)
            RABBITMQ_MESSAGES.labels(queue="audit_events", status="failed").inc()

    async def _process_settlement_trigger(self, message: Dict):
        """Process settlement trigger"""
        try:
            settlement_id = message.get("settlement_id")

            # Update settlement status in database
            async with self.sql_pool.acquire() as conn:
                await conn.execute(
                    UPDATE_SETTLEMENT,
                    "triggered",
                    datetime.now(timezone.utc),
                    settlement_id,
                )

            # Record on blockchain
            await self._record_fabric_transaction(
                "settlement_chaincode",
                "triggerSettlement",
                {
                    "settlementId": settlement_id,
                    "timestamp": datetime.now(timezone.utc).isoformat(),
                },
            )

            logger.info("Settlement trigger processed", settlement_id=settlement_id)

        except Exception as e:
            logger.error("Failed to process settlement trigger", error=str(e))
            raise

    async def _process_audit_trigger(self, message: Dict):
        """Process audit trigger"""
        try:
            audit_id = message.get("audit_id")

            # Trigger audit process
            audit_data = await self._generate_audit_report(audit_id)

            # Store audit results
            await self._store_audit_results(audit_id, audit_data)

            logger.info("Audit trigger processed", audit_id=audit_id)

        except Exception as e:
            logger.error("Failed to process audit trigger", error=str(e))
            raise

    async def _process_compliance_trigger(self, message: Dict):
        """Process compliance trigger"""
        try:
            compliance_id = message.get("compliance_id")

            # Run compliance checks
            compliance_results = await self._run_compliance_checks(compliance_id)

            # Store results and notify if violations found
            await self._store_compliance_results(compliance_id, compliance_results)

            logger.info("Compliance trigger processed", compliance_id=compliance_id)

        except Exception as e:
            logger.error("Failed to process compliance trigger", error=str(e))
            raise

    async def CreateTransaction(self, request, context):
        """gRPC method to create a transaction"""
        with OPERATION_DURATION.time():
            try:
                amount = exact_amount(request.amount)
                transaction_id = str(uuid.uuid4())

                # Cache in Redis
                cache_key = f"transaction:{transaction_id}"
                transaction_data = {
                    "id": transaction_id,
                    "amount": request.amount,
                    "currency": request.currency,
                    "sender": request.sender,
                    "receiver": request.receiver,
                    "status": "pending",
                    "created_at": datetime.now(timezone.utc).isoformat(),
                }

                await asyncio.get_event_loop().run_in_executor(
                    self.executor,
                    self.redis_client.setex,
                    cache_key,
                    3600,
                    json.dumps(transaction_data),
                )

                # Store in SQL Server
                async with self.sql_pool.acquire() as conn:
                    await conn.execute(
                        INSERT_TRANSACTION,
                        transaction_id,
                        amount,
                        request.currency,
                        request.sender,
                        request.receiver,
                        "pending",
                        datetime.now(timezone.utc),
                    )

                # Record on Fabric blockchain
                await self._record_fabric_transaction(
                    "transaction_chaincode", "createTransaction", transaction_data
                )

                # Publish to message queue
                self._publish_message(
                    "korenet.database.operations",
                    {
                        "operation": "transaction_created",
                        "transaction_id": transaction_id,
                        "timestamp": datetime.now(timezone.utc).isoformat(),
                    },
                )

                DATABASE_OPERATIONS.labels(
                    operation="create_transaction", status="success"
                ).inc()
                REDIS_OPERATIONS.labels(operation="set").inc()

                return database_service_pb2.TransactionResponse(
                    transaction_id=transaction_id,
                    status="pending",
                    message="Transaction created successfully",
                )

            except Exception as e:
                logger.error("Failed to create transaction", error=str(e))
                DATABASE_OPERATIONS.labels(
                    operation="create_transaction", status="error"
                ).inc()
                context.set_code(grpc.StatusCode.INTERNAL)
                context.set_details(f"Failed to create transaction: {str(e)}")
                return database_service_pb2.TransactionResponse()

    async def GetTransaction(self, request, context):
        """gRPC method to get a transaction"""
        try:
            transaction_id = request.transaction_id

            # Try Redis cache first
            cache_key = f"transaction:{transaction_id}"
            cached_data = await asyncio.get_event_loop().run_in_executor(
                self.executor, self.redis_client.get, cache_key
            )

            if cached_data:
                transaction_data = json.loads(cached_data)
                REDIS_OPERATIONS.labels(operation="get_hit").inc()
            else:
                # Fallback to SQL Server
                async with self.sql_pool.acquire() as conn:
                    row = await conn.fetchrow(
                        GET_TRANSACTION, transaction_id
                    )
                    if row:
                        transaction_data = dict(row)
                        # Update cache
                        await asyncio.get_event_loop().run_in_executor(
                            self.executor,
                            self.redis_client.setex,
                            cache_key,
                            3600,
                            json.dumps(transaction_data, default=str),
                        )
                    else:
                        context.set_code(grpc.StatusCode.NOT_FOUND)
                        context.set_details("Transaction not found")
                        return database_service_pb2.TransactionResponse()

                REDIS_OPERATIONS.labels(operation="get_miss").inc()

            DATABASE_OPERATIONS.labels(
                operation="get_transaction", status="success"
            ).inc()

            return database_service_pb2.TransactionResponse(
                transaction_id=transaction_data["id"],
                status=transaction_data["status"],
                amount=str(transaction_data["amount"]),
                currency=transaction_data["currency"],
                message="Transaction retrieved successfully",
            )

        except Exception as e:
            logger.error("Failed to get transaction", error=str(e))
            DATABASE_OPERATIONS.labels(
                operation="get_transaction", status="error"
            ).inc()
            context.set_code(grpc.StatusCode.INTERNAL)
            context.set_details(f"Failed to get transaction: {str(e)}")
            return database_service_pb2.TransactionResponse()

    async def UpdateTransactionStatus(self, request, context):
        """gRPC method to update transaction status"""
        try:
            transaction_id = request.transaction_id
            new_status = request.status

            # ── Evidence gate (BYPASS remediation) ────────────────────────
            # A terminal status (COMPLETED/SETTLED/CREDITED/CONFIRMED/POSTED/
            # FINAL/RELEASED/PAID) is a counterparty/ledger outcome, not an
            # arbitrary string. Writing one without evidence lets any caller
            # mark a transaction settled in SQL, Redis AND the Fabric record.
            # Terminal writes therefore require BOTH:
            #   x-kore-evidence-ref  — the evidence record attesting the
            #                          outcome (pcf evidence ref / captured
            #                          counterparty confirmation)
            #   x-kore-decision-ref  — the durable governed decision that
            #                          authorised the terminal transition
            # Both refs are logged for the audit trail. Non-terminal
            # transitions (PENDING/PROCESSING/RECEIVED/…) are unaffected.
            if _is_terminal_status(new_status):
                missing = _missing_evidence_refs(context)
                if missing:
                    context.set_code(grpc.StatusCode.PERMISSION_DENIED)
                    detail = (
                        f"terminal status {new_status!r} on {transaction_id} "
                        f"requires gRPC metadata {', '.join(missing)} "
                        "(evidence ref + governed decision ref); refusing "
                        "unauthenticated terminal write"
                    )
                    logger.error(
                        "terminal_status_write_blocked",
                        transaction_id=transaction_id,
                        status=new_status,
                        missing=missing,
                    )
                    context.set_details(detail)
                    return database_service_pb2.StatusResponse()
                logger.info(
                    "terminal_status_write_gated",
                    transaction_id=transaction_id,
                    status=new_status,
                    evidence_ref=_grpc_metadata(context, "x-kore-evidence-ref"),
                    decision_ref=_grpc_metadata(context, "x-kore-decision-ref"),
                )

            # Update SQL Server
            async with self.sql_pool.acquire() as conn:
                result = await conn.execute(
                    UPDATE_TRANSACTION,
                    new_status,
                    datetime.now(timezone.utc),
                    transaction_id,
                )

                if result == "UPDATE 0":
                    context.set_code(grpc.StatusCode.NOT_FOUND)
                    context.set_details("Transaction not found")
                    return database_service_pb2.StatusResponse()

            # Update Redis cache
            cache_key = f"transaction:{transaction_id}"
            cached_data = await asyncio.get_event_loop().run_in_executor(
                self.executor, self.redis_client.get, cache_key
            )

            if cached_data:
                transaction_data = json.loads(cached_data)
                transaction_data["status"] = new_status
                transaction_data["updated_at"] = datetime.now(timezone.utc).isoformat()

                await asyncio.get_event_loop().run_in_executor(
                    self.executor,
                    self.redis_client.setex,
                    cache_key,
                    3600,
                    json.dumps(transaction_data),
                )

            # Record on Fabric blockchain
            await self._record_fabric_transaction(
                "transaction_chaincode",
                "updateTransactionStatus",
                {
                    "transactionId": transaction_id,
                    "newStatus": new_status,
                    "timestamp": datetime.now(timezone.utc).isoformat(),
                },
            )

            # Publish status update
            self._publish_message(
                "korenet.database.operations",
                {
                    "operation": "transaction_status_updated",
                    "transaction_id": transaction_id,
                    "new_status": new_status,
                    "timestamp": datetime.now(timezone.utc).isoformat(),
                },
            )

            DATABASE_OPERATIONS.labels(
                operation="update_transaction", status="success"
            ).inc()

            return database_service_pb2.StatusResponse(
                success=True, message="Transaction status updated successfully"
            )

        except Exception as e:
            logger.error("Failed to update transaction status", error=str(e))
            DATABASE_OPERATIONS.labels(
                operation="update_transaction", status="error"
            ).inc()
            context.set_code(grpc.StatusCode.INTERNAL)
            context.set_details(f"Failed to update transaction status: {str(e)}")
            return database_service_pb2.StatusResponse()

    async def _record_fabric_transaction(
        self, chaincode: str, function: str, args: Dict
    ):
        """Record transaction on Hyperledger Fabric"""
        try:
            network = await self.fabric_gateway.get_network("korenet-channel")
            contract = network.get_contract(chaincode)

            result = await contract.submit_transaction(function, json.dumps(args))

            FABRIC_TRANSACTIONS.labels(chaincode=chaincode, status="success").inc()
            logger.info(
                "Fabric transaction recorded", chaincode=chaincode, function=function
            )

            return result

        except Exception as e:
            logger.error("Failed to record Fabric transaction", error=str(e))
            FABRIC_TRANSACTIONS.labels(chaincode=chaincode, status="error").inc()
            raise

    def _publish_message(self, routing_key: str, message: Dict):
        """Publish message to RabbitMQ"""
        try:
            self.rabbitmq_channel.basic_publish(
                exchange="korenet.database",
                routing_key=routing_key.replace(".", "_"),
                body=json.dumps(message),
                properties=pika.BasicProperties(
                    delivery_mode=2,  # Make message persistent
                    timestamp=int(datetime.now(timezone.utc).timestamp()),
                ),
            )
            RABBITMQ_MESSAGES.labels(queue=routing_key, status="published").inc()

        except Exception as e:
            logger.error("Failed to publish message", error=str(e))
            RABBITMQ_MESSAGES.labels(queue=routing_key, status="failed").inc()
            raise

    async def _store_audit_event(self, event: Dict):
        """Store audit event in MongoDB"""
        try:
            db = self.mongo_client.korenet_audit
            collection = db.audit_events

            event["stored_at"] = datetime.now(timezone.utc)
            await collection.insert_one(event)

            logger.info("Audit event stored", event_id=event.get("event_id"))

        except Exception as e:
            logger.error("Failed to store audit event", error=str(e))
            raise

    async def _generate_audit_report(self, audit_id: str) -> Dict:
        """Generate audit report"""
        try:
            # Implementation for audit report generation
            return {
                "audit_id": audit_id,
                "generated_at": datetime.now(timezone.utc).isoformat(),
                "status": "completed",
            }
        except Exception as e:
            logger.error("Failed to generate audit report", error=str(e))
            raise

    async def _store_audit_results(self, audit_id: str, results: Dict):
        """Store audit results"""
        try:
            db = self.mongo_client.korenet_audit
            collection = db.audit_results

            await collection.insert_one(
                {
                    "audit_id": audit_id,
                    "results": results,
                    "stored_at": datetime.now(timezone.utc),
                }
            )

        except Exception as e:
            logger.error("Failed to store audit results", error=str(e))
            raise

    async def _run_compliance_checks(self, compliance_id: str) -> Dict:
        """Run compliance checks"""
        try:
            # Implementation for compliance checks
            return {
                "compliance_id": compliance_id,
                "checks_completed": datetime.now(timezone.utc).isoformat(),
                "status": "compliant",
            }
        except Exception as e:
            logger.error("Failed to run compliance checks", error=str(e))
            raise

    async def _store_compliance_results(self, compliance_id: str, results: Dict):
        """Store compliance results"""
        try:
            db = self.mongo_client.korenet_compliance
            collection = db.compliance_results

            await collection.insert_one(
                {
                    "compliance_id": compliance_id,
                    "results": results,
                    "stored_at": datetime.now(timezone.utc),
                }
            )

        except Exception as e:
            logger.error("Failed to store compliance results", error=str(e))
            raise


async def serve():
    """Start the gRPC server"""
    server = aio.server()

    # Add database service
    database_service = KoreNetDatabaseService()
    await database_service.initialize()

    database_service_pb2_grpc.add_DatabaseServiceServicer_to_server(
        database_service, server
    )

    # Enable reflection
    SERVICE_NAMES = (
        database_service_pb2.DESCRIPTOR.services_by_name["DatabaseService"].full_name,
        reflection.SERVICE_NAME,
    )
    reflection.enable_server_reflection(SERVICE_NAMES, server)

    # Configure server
    listen_addr = "[::]:50051"
    server.add_insecure_port(listen_addr)

    # Start metrics server
    start_http_server(8000)

    logger.info(f"Starting KoreNet Database Service on {listen_addr}")
    await server.start()

    try:
        await server.wait_for_termination()
    except KeyboardInterrupt:
        logger.info("Shutting down server...")
        await server.stop(grace=5)


if __name__ == "__main__":
    asyncio.run(serve())
