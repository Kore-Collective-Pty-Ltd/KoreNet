#!/usr/bin/env python3
"""
NOTE (PostgreSQL retirement): this module is unwired enhanced-layer
scaffolding. The PostgreSQL connection defaults were removed; supply a
SQL Server URL (mssql+pyodbc:// / mssql+aioodbc://) via database_url or
KORENET_SQLALCHEMY_URL. Nothing here may connect to PostgreSQL.

KoreNet Global Secure Settlement Network
Layer 6: Enhanced Application & Orchestration Layer
Event Coordinator

This module provides comprehensive event-driven coordination for the Global Secure
Settlement Network, managing distributed events, event sourcing, CQRS patterns,
and real-time event processing with enterprise-grade reliability.

Enterprise Features:
- Apache Kafka integration for distributed event streaming
- Event sourcing and CQRS (Command Query Responsibility Segregation) patterns
- Real-time event processing and stream analytics
- Event replay and temporal queries
- Saga pattern implementation for distributed transactions
- Dead letter queue management and error handling
- Event schema registry and versioning
- Multi-region event replication and consistency

Author: KoreNet Application Team
Version: 2.0.0 (Enhanced)
License: PROPRIETARY - Kore Collective Pty Ltd
"""

import abc
import asyncio
import gzip
import hashlib
import json
import logging
import os
import pickle
import time
import uuid
from dataclasses import asdict, dataclass, field
from datetime import datetime, timedelta, timezone
from enum import Enum
from typing import Any, Callable, Dict, List, Optional, Union

import aioredis
import asyncio_mqtt

# Database and caching
import confluent_kafka

# Event sourcing and CQRS
import eventstore
import nats
import opentelemetry

# Additional dependencies
import pydantic
import requests
from cloudevents.http import CloudEvent
from cloudevents.kafka import from_binary, to_binary
from confluent_kafka import Consumer, KafkaException, Producer
from confluent_kafka.schema_registry import SchemaRegistryClient
from confluent_kafka.schema_registry.avro import AvroDeserializer, AvroSerializer
from eventsourcing.application import Application
from eventsourcing.domain import Aggregate, event
from eventsourcing.persistence import IntegrityError

# Apache Kafka and event streaming
from kafka import KafkaConsumer, KafkaProducer
from kafka.admin import KafkaAdminClient, NewTopic
from kafka.errors import KafkaError
from opentelemetry import metrics, trace
from opentelemetry.exporter.jaeger.thrift import JaegerExporter

# Monitoring and observability
from prometheus_client import Counter, Gauge, Histogram, Summary
from pydantic import BaseModel, Field
from sqlalchemy import (
    JSON,
    Column,
    DateTime,
    MetaData,
    String,
    Table,
    Text,
    create_engine,
)
from sqlalchemy.orm import sessionmaker

# Configure enterprise logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    handlers=[
        logging.FileHandler("/var/log/korenet/event_coordinator.log"),
        logging.StreamHandler(),
    ],
)
logger = logging.getLogger(__name__)

# Prometheus metrics
events_published_total = Counter(
    "events_published_total", "Total events published", ["event_type", "topic"]
)
events_consumed_total = Counter(
    "events_consumed_total", "Total events consumed", ["event_type", "topic"]
)
event_processing_duration = Histogram(
    "event_processing_duration_seconds", "Event processing duration", ["event_type"]
)
saga_executions_total = Counter(
    "saga_executions_total", "Total saga executions", ["saga_type", "status"]
)
dead_letter_events_total = Counter(
    "dead_letter_events_total",
    "Events sent to dead letter queue",
    ["event_type", "reason"],
)
event_store_operations = Counter(
    "event_store_operations_total", "Event store operations", ["operation", "status"]
)
active_event_streams = Gauge("active_event_streams", "Number of active event streams")
event_lag_seconds = Gauge(
    "event_lag_seconds", "Event processing lag in seconds", ["topic", "partition"]
)


class EventType(Enum):
    """Event types for the settlement network"""

    # Settlement events
    SETTLEMENT_REQUESTED = "settlement.requested"
    SETTLEMENT_VALIDATED = "settlement.validated"
    SETTLEMENT_EXECUTED = "settlement.executed"
    SETTLEMENT_COMPLETED = "settlement.completed"
    SETTLEMENT_FAILED = "settlement.failed"

    # Payment events
    PAYMENT_INITIATED = "payment.initiated"
    PAYMENT_AUTHORIZED = "payment.authorized"
    PAYMENT_PROCESSED = "payment.processed"
    PAYMENT_SETTLED = "payment.settled"
    PAYMENT_REJECTED = "payment.rejected"

    # KYC/AML events
    KYC_VERIFICATION_STARTED = "kyc.verification.started"
    KYC_VERIFICATION_COMPLETED = "kyc.verification.completed"
    AML_SCREENING_TRIGGERED = "aml.screening.triggered"
    AML_RISK_ASSESSED = "aml.risk.assessed"

    # Fraud detection events
    FRAUD_ALERT_RAISED = "fraud.alert.raised"
    FRAUD_INVESTIGATION_STARTED = "fraud.investigation.started"
    FRAUD_CASE_RESOLVED = "fraud.case.resolved"

    # System events
    SYSTEM_HEALTH_CHECK = "system.health.check"
    SYSTEM_ALERT = "system.alert"
    SYSTEM_MAINTENANCE = "system.maintenance"


class SagaStatus(Enum):
    """Saga execution status"""

    STARTED = "started"
    IN_PROGRESS = "in_progress"
    COMPLETED = "completed"
    FAILED = "failed"
    COMPENSATING = "compensating"
    CANCELLED = "cancelled"


class EventPriority(Enum):
    """Event priority levels"""

    LOW = 1
    NORMAL = 2
    HIGH = 3
    CRITICAL = 4


@dataclass
class EventMetadata:
    """Event metadata"""

    event_id: str
    correlation_id: str
    causation_id: str
    timestamp: datetime
    version: str
    source: str
    priority: EventPriority = EventPriority.NORMAL
    retry_count: int = 0
    trace_id: Optional[str] = None
    span_id: Optional[str] = None


@dataclass
class DomainEvent:
    """Domain event for event sourcing"""

    aggregate_id: str
    event_type: EventType
    event_data: Dict[str, Any]
    metadata: EventMetadata
    schema_version: str = "1.0.0"

    def to_dict(self) -> Dict[str, Any]:
        """Convert event to dictionary"""
        return {
            "aggregate_id": self.aggregate_id,
            "event_type": self.event_type.value,
            "event_data": self.event_data,
            "metadata": asdict(self.metadata),
            "schema_version": self.schema_version,
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "DomainEvent":
        """Create event from dictionary"""
        metadata_data = data["metadata"]
        metadata = EventMetadata(
            event_id=metadata_data["event_id"],
            correlation_id=metadata_data["correlation_id"],
            causation_id=metadata_data["causation_id"],
            timestamp=datetime.fromisoformat(metadata_data["timestamp"]),
            version=metadata_data["version"],
            source=metadata_data["source"],
            priority=EventPriority(
                metadata_data.get("priority", EventPriority.NORMAL.value)
            ),
            retry_count=metadata_data.get("retry_count", 0),
            trace_id=metadata_data.get("trace_id"),
            span_id=metadata_data.get("span_id"),
        )

        return cls(
            aggregate_id=data["aggregate_id"],
            event_type=EventType(data["event_type"]),
            event_data=data["event_data"],
            metadata=metadata,
            schema_version=data.get("schema_version", "1.0.0"),
        )


@dataclass
class SagaStep:
    """Saga step definition"""

    step_id: str
    service_name: str
    command: str
    compensation_command: Optional[str] = None
    timeout_seconds: int = 30
    retry_count: int = 3
    order: int = 0


@dataclass
class SagaDefinition:
    """Saga definition for distributed transactions"""

    saga_id: str
    saga_type: str
    steps: List[SagaStep]
    timeout_seconds: int = 300
    retry_policy: Dict[str, Any] = field(default_factory=dict)


@dataclass
class SagaExecution:
    """Saga execution state"""

    execution_id: str
    saga_definition: SagaDefinition
    status: SagaStatus
    current_step: int
    completed_steps: List[str]
    failed_steps: List[str]
    compensation_steps: List[str]
    started_at: datetime
    updated_at: datetime
    context: Dict[str, Any] = field(default_factory=dict)
    error_message: Optional[str] = None


class EventHandler(abc.ABC):
    """Base event handler interface — subclasses must implement handle() and can_handle()."""

    @abc.abstractmethod
    async def handle(self, event: DomainEvent) -> bool:
        """Handle event - returns True if handled successfully."""
        ...

    @abc.abstractmethod
    def can_handle(self, event_type: EventType) -> bool:
        """Check if handler can handle event type."""
        ...


class EventStore:
    """Event store for event sourcing"""

    def __init__(self, database_url: str):
        self.database_url = database_url
        self.engine = create_engine(database_url)
        self.metadata = MetaData()

        # Event store table
        self.events_table = Table(
            "events",
            self.metadata,
            Column("event_id", String, primary_key=True),
            Column("aggregate_id", String, index=True),
            Column("event_type", String, index=True),
            Column("event_data", JSON),
            Column("metadata", JSON),
            Column("schema_version", String),
            Column("timestamp", DateTime, index=True),
            Column("sequence_number", String, index=True),
        )

        # Saga executions table
        self.sagas_table = Table(
            "saga_executions",
            self.metadata,
            Column("execution_id", String, primary_key=True),
            Column("saga_type", String, index=True),
            Column("status", String, index=True),
            Column("saga_data", JSON),
            Column("created_at", DateTime),
            Column("updated_at", DateTime),
        )

        self.metadata.create_all(self.engine)
        self.Session = sessionmaker(bind=self.engine)

    async def save_event(self, event: DomainEvent) -> bool:
        """Save event to store"""
        try:
            with self.Session() as session:
                session.execute(
                    self.events_table.insert().values(
                        event_id=event.metadata.event_id,
                        aggregate_id=event.aggregate_id,
                        event_type=event.event_type.value,
                        event_data=event.event_data,
                        metadata=asdict(event.metadata),
                        schema_version=event.schema_version,
                        timestamp=event.metadata.timestamp,
                        sequence_number=f"{event.aggregate_id}:{event.metadata.timestamp.isoformat()}",
                    )
                )
                session.commit()

                event_store_operations.labels(operation="save", status="success").inc()
                return True

        except Exception as e:
            event_store_operations.labels(operation="save", status="error").inc()
            raise RuntimeError(
                f"Failed to save event {event.metadata.event_id}: {str(e)}"
            )

    async def get_events(
        self, aggregate_id: str, from_timestamp: Optional[datetime] = None
    ) -> List[DomainEvent]:
        """Get events for aggregate"""
        try:
            with self.Session() as session:
                query = session.query(self.events_table).filter_by(
                    aggregate_id=aggregate_id
                )

                if from_timestamp:
                    query = query.filter(
                        self.events_table.c.timestamp >= from_timestamp
                    )

                query = query.order_by(self.events_table.c.timestamp)
                results = query.all()

                events = []
                for row in results:
                    event_data = {
                        "aggregate_id": row.aggregate_id,
                        "event_type": row.event_type,
                        "event_data": row.event_data,
                        "metadata": row.metadata,
                        "schema_version": row.schema_version,
                    }
                    events.append(DomainEvent.from_dict(event_data))

                event_store_operations.labels(operation="get", status="success").inc()
                return events

        except Exception as e:
            event_store_operations.labels(operation="get", status="error").inc()
            raise RuntimeError(f"Failed to get events for {aggregate_id}: {str(e)}")


class EventCoordinator:
    """
    Enterprise-grade event coordinator for distributed event management,
    event sourcing, CQRS patterns, and saga orchestration.
    """

    def __init__(self, config: Dict[str, Any]):
        """
        Initialize Event Coordinator.

        Args:
            config: Configuration dictionary
        """
        self.config = config

        # Kafka configuration
        self.kafka_bootstrap_servers = config.get(
            "kafka_bootstrap_servers", "localhost:9092"
        )
        self.schema_registry_url = config.get(
            "schema_registry_url", "https://api.korenet.cloud"
        )

        # Initialize Kafka clients
        self.kafka_producer = None
        self.kafka_consumer = None
        self.kafka_admin = None
        self.schema_registry_client = None

        # Event store
        self.event_store = EventStore(
            config.get("database_url")
        )

        # Redis for caching and coordination
        self.redis_client = None

        # Event handlers registry
        self.event_handlers: Dict[EventType, List[EventHandler]] = {}

        # Saga orchestrator
        self.saga_definitions: Dict[str, SagaDefinition] = {}
        self.active_sagas: Dict[str, SagaExecution] = {}

        # Event streams and processors
        self.event_streams: Dict[str, Any] = {}
        self.stream_processors: List[asyncio.Task] = []

        # Dead letter queue
        self.dead_letter_topic = config.get("dead_letter_topic", "korenet-dead-letter")

        # Observability
        self.tracer = trace.get_tracer(__name__)
        self.meter = metrics.get_meter(__name__)

        logger.info("Event Coordinator initialized")

    async def initialize(self):
        """Initialize the event coordinator."""
        try:
            # Initialize Kafka
            await self._initialize_kafka()

            # Initialize Redis
            await self._initialize_redis()

            # Create topics
            await self._create_topics()

            # Register built-in event handlers
            await self._register_builtin_handlers()

            # Register built-in sagas
            await self._register_builtin_sagas()

            # Start event processors
            await self._start_event_processors()

            # Start saga orchestrator
            asyncio.create_task(self._saga_orchestrator())

            # Start monitoring tasks
            asyncio.create_task(self._monitor_event_lag())
            asyncio.create_task(self._cleanup_completed_sagas())

            logger.info("Event Coordinator initialized successfully")

        except Exception as e:
            logger.error(f"Failed to initialize Event Coordinator: {str(e)}")
            raise

    async def _initialize_kafka(self):
        """Initialize Kafka clients."""
        try:
            # Kafka Producer
            producer_config = {
                "bootstrap.servers": self.kafka_bootstrap_servers,
                "client.id": "korenet-event-coordinator",
                "acks": "all",
                "retries": 3,
                "batch.size": 16384,
                "linger.ms": 5,
                "compression.type": "snappy",
                "max.in.flight.requests.per.connection": 1,
                "enable.idempotence": True,
            }

            self.kafka_producer = Producer(producer_config)

            # Kafka Consumer
            consumer_config = {
                "bootstrap.servers": self.kafka_bootstrap_servers,
                "group.id": "korenet-event-coordinator",
                "auto.offset.reset": "latest",
                "enable.auto.commit": False,
                "session.timeout.ms": 30000,
                "heartbeat.interval.ms": 10000,
                "max.poll.interval.ms": 300000,
            }

            self.kafka_consumer = Consumer(consumer_config)

            # Kafka Admin
            admin_config = {"bootstrap.servers": self.kafka_bootstrap_servers}

            self.kafka_admin = KafkaAdminClient(admin_config)

            # Schema Registry
            if self.schema_registry_url:
                self.schema_registry_client = SchemaRegistryClient(
                    {"url": self.schema_registry_url}
                )

            logger.info("Kafka clients initialized")

        except Exception as e:
            logger.error(f"Failed to initialize Kafka: {str(e)}")
            raise

    async def _initialize_redis(self):
        """Initialize Redis client."""
        try:
            redis_url = self.config.get(
                "redis_url",
                "redis://korenet-redis.redis.cache.windows.net:6380,ssl=True,abortConnect=False",
            )
            self.redis_client = await aioredis.from_url(redis_url)

            # Test connection
            await self.redis_client.ping()

            logger.info("Redis client initialized")

        except Exception as e:
            raise RuntimeError(f"Failed to initialize Redis: {str(e)}")

    async def _create_topics(self):
        """Create Kafka topics."""
        try:
            topics = [
                # Settlement topics
                NewTopic(
                    "korenet-settlement-events", num_partitions=6, replication_factor=3
                ),
                NewTopic(
                    "korenet-payment-events", num_partitions=6, replication_factor=3
                ),
                NewTopic("korenet-kyc-events", num_partitions=3, replication_factor=3),
                NewTopic(
                    "korenet-fraud-events", num_partitions=3, replication_factor=3
                ),
                NewTopic(
                    "korenet-system-events", num_partitions=3, replication_factor=3
                ),
                # Saga orchestration
                NewTopic(
                    "korenet-saga-commands", num_partitions=3, replication_factor=3
                ),
                NewTopic("korenet-saga-events", num_partitions=3, replication_factor=3),
                # Dead letter queue
                NewTopic(
                    self.dead_letter_topic, num_partitions=3, replication_factor=3
                ),
                # CQRS read models
                NewTopic("korenet-read-models", num_partitions=6, replication_factor=3),
            ]

            # Create topics (ignore if they already exist)
            try:
                futures = self.kafka_admin.create_topics(topics)
                for topic, future in futures.items():
                    try:
                        future.result()
                        logger.info(f"Topic {topic} created")
                    except Exception as e:
                        if "already exists" in str(e):
                            logger.info(f"Topic {topic} already exists")
                        else:
                            logger.warning(f"Failed to create topic {topic}: {str(e)}")
            except Exception as e:
                logger.warning(f"Topic creation warning: {str(e)}")

        except Exception as e:
            raise RuntimeError(f"Failed to create topics: {str(e)}")

    async def _register_builtin_handlers(self):
        """Register built-in event handlers."""
        try:
            # Settlement event handlers
            self.register_handler(
                EventType.SETTLEMENT_REQUESTED, SettlementEventHandler()
            )
            self.register_handler(EventType.PAYMENT_INITIATED, PaymentEventHandler())
            self.register_handler(EventType.FRAUD_ALERT_RAISED, FraudEventHandler())
            self.register_handler(EventType.KYC_VERIFICATION_STARTED, KYCEventHandler())

            # System event handlers
            self.register_handler(EventType.SYSTEM_HEALTH_CHECK, SystemEventHandler())

            logger.info("Built-in event handlers registered")

        except Exception as e:
            raise RuntimeError(f"Failed to register built-in handlers: {str(e)}")

    async def _register_builtin_sagas(self):
        """Register built-in saga definitions."""
        try:
            # Settlement saga
            settlement_saga = SagaDefinition(
                saga_id="settlement-saga",
                saga_type="settlement",
                steps=[
                    SagaStep(
                        step_id="validate-settlement",
                        service_name="settlement-service",
                        command="validate_settlement",
                        compensation_command="revert_validation",
                        order=1,
                    ),
                    SagaStep(
                        step_id="reserve-funds",
                        service_name="account-service",
                        command="reserve_funds",
                        compensation_command="release_funds",
                        order=2,
                    ),
                    SagaStep(
                        step_id="execute-settlement",
                        service_name="settlement-service",
                        command="execute_settlement",
                        compensation_command="reverse_settlement",
                        order=3,
                    ),
                    SagaStep(
                        step_id="update-ledger",
                        service_name="ledger-service",
                        command="update_ledger",
                        compensation_command="revert_ledger",
                        order=4,
                    ),
                ],
                timeout_seconds=300,
            )

            self.register_saga(settlement_saga)

            # Cross-border payment saga
            payment_saga = SagaDefinition(
                saga_id="cross-border-payment-saga",
                saga_type="cross_border_payment",
                steps=[
                    SagaStep(
                        step_id="kyc-check",
                        service_name="kyc-service",
                        command="verify_identity",
                        order=1,
                    ),
                    SagaStep(
                        step_id="aml-screening",
                        service_name="aml-service",
                        command="screen_transaction",
                        order=2,
                    ),
                    SagaStep(
                        step_id="compliance-check",
                        service_name="compliance-service",
                        command="check_regulations",
                        order=3,
                    ),
                    SagaStep(
                        step_id="currency-conversion",
                        service_name="fx-service",
                        command="convert_currency",
                        compensation_command="revert_conversion",
                        order=4,
                    ),
                    SagaStep(
                        step_id="route-payment",
                        service_name="routing-service",
                        command="route_payment",
                        order=5,
                    ),
                    SagaStep(
                        step_id="execute-transfer",
                        service_name="transfer-service",
                        command="execute_transfer",
                        compensation_command="reverse_transfer",
                        order=6,
                    ),
                ],
                timeout_seconds=600,
            )

            self.register_saga(payment_saga)

            logger.info("Built-in saga definitions registered")

        except Exception as e:
            raise RuntimeError(f"Failed to register built-in sagas: {str(e)}")

    async def _start_event_processors(self):
        """Start event stream processors."""
        try:
            # Settlement events processor
            settlement_processor = asyncio.create_task(
                self._process_event_stream("korenet-settlement-events")
            )
            self.stream_processors.append(settlement_processor)

            # Payment events processor
            payment_processor = asyncio.create_task(
                self._process_event_stream("korenet-payment-events")
            )
            self.stream_processors.append(payment_processor)

            # Saga events processor
            saga_processor = asyncio.create_task(
                self._process_event_stream("korenet-saga-events")
            )
            self.stream_processors.append(saga_processor)

            # Update active streams metric
            active_event_streams.set(len(self.stream_processors))

            logger.info(f"Started {len(self.stream_processors)} event processors")

        except Exception as e:
            raise RuntimeError(f"Failed to start event processors: {str(e)}")

    async def _process_event_stream(self, topic: str):
        """Process events from a Kafka topic."""
        try:
            # Subscribe to topic
            self.kafka_consumer.subscribe([topic])

            while True:
                try:
                    message = self.kafka_consumer.poll(timeout=1.0)

                    if message is None:
                        continue

                    if message.error():
                        logger.error(f"Consumer error: {message.error()}")
                        continue

                    # Process message
                    await self._process_message(message, topic)

                    # Commit offset
                    self.kafka_consumer.commit(message)

                except Exception as e:
                    logger.error(f"Error processing message from {topic}: {str(e)}")
                    await asyncio.sleep(1)

        except Exception as e:
            raise RuntimeError(f"Event stream processor error for {topic}: {str(e)}")

    async def _process_message(self, message, topic: str):
        """Process individual Kafka message."""
        try:
            with self.tracer.start_as_current_span("process_message") as span:
                span.set_attribute("topic", topic)
                span.set_attribute("partition", message.partition())
                span.set_attribute("offset", message.offset())

                # Deserialize event
                event_data = json.loads(message.value().decode("utf-8"))
                event = DomainEvent.from_dict(event_data)

                span.set_attribute("event.type", event.event_type.value)
                span.set_attribute("event.id", event.metadata.event_id)
                span.set_attribute("correlation.id", event.metadata.correlation_id)

                # Track processing start time
                start_time = time.time()

                # Store event in event store
                await self.event_store.save_event(event)

                # Process event with handlers
                success = await self._handle_event(event)

                # Track metrics
                processing_duration = time.time() - start_time
                event_processing_duration.labels(
                    event_type=event.event_type.value
                ).observe(processing_duration)
                events_consumed_total.labels(
                    event_type=event.event_type.value, topic=topic
                ).inc()

                if not success:
                    # Send to dead letter queue
                    await self._send_to_dead_letter_queue(event, "handler_failed")

        except Exception as e:
            # Try to send to dead letter queue before raising
            try:
                if "event" in locals():
                    await self._send_to_dead_letter_queue(
                        event, f"processing_error: {str(e)}"
                    )
            except Exception:
                logger.error(f"Failed to send to DLQ after processing error: {str(e)}")
            raise RuntimeError(f"Failed to process message: {str(e)}")

    async def _handle_event(self, event: DomainEvent) -> bool:
        """Handle event with registered handlers."""
        try:
            handlers = self.event_handlers.get(event.event_type, [])

            if not handlers:
                logger.warning(
                    f"No handlers registered for event type: {event.event_type.value}"
                )
                return False

            success = True
            for handler in handlers:
                try:
                    if handler.can_handle(event.event_type):
                        handled = await handler.handle(event)
                        if not handled:
                            success = False
                            logger.warning(
                                f"Handler {handler.__class__.__name__} failed to handle event {event.metadata.event_id}"
                            )

                except Exception as e:
                    raise RuntimeError(
                        f"Handler {handler.__class__.__name__} error: {str(e)}"
                    )

            return success

        except Exception as e:
            raise RuntimeError(
                f"Error handling event {event.metadata.event_id}: {str(e)}"
            )

    async def publish_event(
        self, event: DomainEvent, topic: Optional[str] = None
    ) -> bool:
        """Publish event to Kafka."""
        try:
            with self.tracer.start_as_current_span("publish_event") as span:
                span.set_attribute("event.type", event.event_type.value)
                span.set_attribute("event.id", event.metadata.event_id)
                span.set_attribute("correlation.id", event.metadata.correlation_id)

                # Determine topic
                if not topic:
                    topic = self._get_topic_for_event_type(event.event_type)

                span.set_attribute("topic", topic)

                # Serialize event
                event_data = json.dumps(event.to_dict()).encode("utf-8")

                # Create CloudEvent
                cloud_event = CloudEvent(
                    {
                        "type": event.event_type.value,
                        "source": event.metadata.source,
                        "subject": event.aggregate_id,
                        "id": event.metadata.event_id,
                        "time": event.metadata.timestamp.isoformat(),
                        "datacontenttype": "application/json",
                        "correlationid": event.metadata.correlation_id,
                        "causationid": event.metadata.causation_id,
                    },
                    event.event_data,
                )

                # Convert to Kafka message
                headers, data = to_binary(cloud_event)

                # Publish to Kafka
                def delivery_callback(err, msg):
                    if err:
                        logger.error(
                            f"Failed to deliver event {event.metadata.event_id}: {err}"
                        )
                    else:
                        logger.debug(
                            f"Event {event.metadata.event_id} delivered to {msg.topic()}[{msg.partition()}]"
                        )

                self.kafka_producer.produce(
                    topic=topic,
                    key=event.aggregate_id.encode("utf-8"),
                    value=event_data,
                    headers=headers,
                    callback=delivery_callback,
                )

                # Flush to ensure delivery
                self.kafka_producer.flush(timeout=10)

                # Cache in Redis for read models
                if self.redis_client:
                    cache_key = f"event:{event.metadata.event_id}"
                    await self.redis_client.setex(
                        cache_key, 3600, json.dumps(event.to_dict())
                    )

                # Track metrics
                events_published_total.labels(
                    event_type=event.event_type.value, topic=topic
                ).inc()

                logger.info(f"Event published: {event.metadata.event_id} to {topic}")
                return True

        except Exception as e:
            raise RuntimeError(
                f"Failed to publish event {event.metadata.event_id}: {str(e)}"
            )

    def _get_topic_for_event_type(self, event_type: EventType) -> str:
        """Get Kafka topic for event type."""
        if event_type.value.startswith("settlement"):
            return "korenet-settlement-events"
        elif event_type.value.startswith("payment"):
            return "korenet-payment-events"
        elif event_type.value.startswith("kyc") or event_type.value.startswith("aml"):
            return "korenet-kyc-events"
        elif event_type.value.startswith("fraud"):
            return "korenet-fraud-events"
        elif event_type.value.startswith("system"):
            return "korenet-system-events"
        else:
            return "korenet-general-events"

    def register_handler(self, event_type: EventType, handler: EventHandler):
        """Register event handler."""
        if event_type not in self.event_handlers:
            self.event_handlers[event_type] = []

        self.event_handlers[event_type].append(handler)
        logger.info(
            f"Registered handler {handler.__class__.__name__} for {event_type.value}"
        )

    def register_saga(self, saga_definition: SagaDefinition):
        """Register saga definition."""
        self.saga_definitions[saga_definition.saga_type] = saga_definition
        logger.info(f"Registered saga definition: {saga_definition.saga_type}")

    async def start_saga(self, saga_type: str, context: Dict[str, Any]) -> str:
        """Start saga execution."""
        try:
            if saga_type not in self.saga_definitions:
                raise ValueError(f"Unknown saga type: {saga_type}")

            saga_definition = self.saga_definitions[saga_type]
            execution_id = str(uuid.uuid4())

            execution = SagaExecution(
                execution_id=execution_id,
                saga_definition=saga_definition,
                status=SagaStatus.STARTED,
                current_step=0,
                completed_steps=[],
                failed_steps=[],
                compensation_steps=[],
                started_at=datetime.now(timezone.utc),
                updated_at=datetime.now(timezone.utc),
                context=context,
            )

            self.active_sagas[execution_id] = execution

            # Store in Redis
            if self.redis_client:
                await self.redis_client.setex(
                    f"saga:{execution_id}",
                    3600,
                    json.dumps(asdict(execution), default=str),
                )

            # Publish saga started event
            saga_event = DomainEvent(
                aggregate_id=execution_id,
                event_type=EventType.SYSTEM_ALERT,  # Using system alert for saga events
                event_data={
                    "saga_type": saga_type,
                    "execution_id": execution_id,
                    "status": SagaStatus.STARTED.value,
                    "context": context,
                },
                metadata=EventMetadata(
                    event_id=str(uuid.uuid4()),
                    correlation_id=context.get("correlation_id", str(uuid.uuid4())),
                    causation_id=str(uuid.uuid4()),
                    timestamp=datetime.now(timezone.utc),
                    version="1.0.0",
                    source="saga-orchestrator",
                ),
            )

            await self.publish_event(saga_event, "korenet-saga-events")

            saga_executions_total.labels(saga_type=saga_type, status="started").inc()

            logger.info(f"Started saga execution: {execution_id} of type {saga_type}")
            return execution_id

        except Exception as e:
            logger.error(f"Failed to start saga {saga_type}: {str(e)}")
            raise

    async def _saga_orchestrator(self):
        """Saga orchestrator main loop."""
        while True:
            try:
                # Process active sagas
                for execution_id, execution in list(self.active_sagas.items()):
                    try:
                        await self._process_saga_execution(execution)
                    except Exception as e:
                        logger.error(f"Error processing saga {execution_id}: {str(e)}")

                await asyncio.sleep(5)  # Process sagas every 5 seconds

            except Exception as e:
                logger.error(f"Saga orchestrator error: {str(e)}")
                await asyncio.sleep(5)

    async def _process_saga_execution(self, execution: SagaExecution):
        """Process individual saga execution."""
        try:
            if execution.status == SagaStatus.COMPLETED:
                return

            if execution.status == SagaStatus.FAILED:
                # Start compensation if not already started
                if execution.status != SagaStatus.COMPENSATING:
                    execution.status = SagaStatus.COMPENSATING
                    await self._compensate_saga(execution)
                return

            # Check timeout
            if (
                datetime.now(timezone.utc) - execution.started_at
            ).total_seconds() > execution.saga_definition.timeout_seconds:
                execution.status = SagaStatus.FAILED
                execution.error_message = "Saga timeout"
                execution.updated_at = datetime.now(timezone.utc)
                await self._compensate_saga(execution)
                return

            # Process next step
            if execution.current_step < len(execution.saga_definition.steps):
                current_step = execution.saga_definition.steps[execution.current_step]

                # Execute step (simplified - in production, send commands to services)
                success = await self._execute_saga_step(execution, current_step)

                if success:
                    execution.completed_steps.append(current_step.step_id)
                    execution.current_step += 1
                    execution.updated_at = datetime.now(timezone.utc)

                    # Check if saga is complete
                    if execution.current_step >= len(execution.saga_definition.steps):
                        execution.status = SagaStatus.COMPLETED
                        execution.updated_at = datetime.now(timezone.utc)

                        saga_executions_total.labels(
                            saga_type=execution.saga_definition.saga_type,
                            status="completed",
                        ).inc()

                        logger.info(f"Saga completed: {execution.execution_id}")
                else:
                    execution.failed_steps.append(current_step.step_id)
                    execution.status = SagaStatus.FAILED
                    execution.updated_at = datetime.now(timezone.utc)

                    saga_executions_total.labels(
                        saga_type=execution.saga_definition.saga_type, status="failed"
                    ).inc()

                # Update in Redis
                if self.redis_client:
                    await self.redis_client.setex(
                        f"saga:{execution.execution_id}",
                        3600,
                        json.dumps(asdict(execution), default=str),
                    )

        except Exception as e:
            logger.error(
                f"Error processing saga execution {execution.execution_id}: {str(e)}"
            )
            execution.status = SagaStatus.FAILED
            execution.error_message = str(e)
            execution.updated_at = datetime.now(timezone.utc)

    async def _execute_saga_step(
        self, execution: SagaExecution, step: SagaStep
    ) -> bool:
        """Execute saga step via real service endpoints."""
        try:
            API_BASE_URL = os.getenv(
                "KORENET_API_URL", "https://api.korenet.cloud/api/v1"
            )

            logger.info(
                f"Executing saga step: {step.step_id} for saga {execution.execution_id}"
            )

            # Execute step via service endpoint
            url = f"{API_BASE_URL}/saga/{execution.execution_id}/steps/{step.step_id}/execute"
            headers = {
                "Content-Type": "application/json",
                "X-Idempotency-Key": str(uuid.uuid4()),
            }
            payload = {
                "saga_id": execution.execution_id,
                "step_id": step.step_id,
                "service_name": step.service_name,
                "command": step.command,
                "context": execution.context,
            }
            resp = requests.post(url, json=payload, headers=headers, timeout=15)
            if resp.status_code not in [200, 201, 202]:
                raise RuntimeError(
                    f"Saga step {step.step_id} failed: HTTP {resp.status_code} \u2014 {resp.text[:300]}"
                )
            result = resp.json()

            logger.info(f"Saga step completed: {step.step_id}")
            return True

        except Exception as e:
            raise RuntimeError(f"Error executing saga step {step.step_id}: {str(e)}")

    async def _compensate_saga(self, execution: SagaExecution):
        """Compensate failed saga by rolling back completed steps."""
        try:
            execution.status = SagaStatus.COMPENSATING

            # Reverse order of completed steps for compensation
            for step_id in reversed(execution.completed_steps):
                step = next(
                    (
                        s
                        for s in execution.saga_definition.steps
                        if s.step_id == step_id
                    ),
                    None,
                )

                if step and step.compensation_command:
                    logger.info(
                        f"Compensating step: {step.step_id} for saga {execution.execution_id}"
                    )

                    # Execute compensation (simplified)

                    execution.compensation_steps.append(step.step_id)

            execution.status = SagaStatus.CANCELLED
            execution.updated_at = datetime.now(timezone.utc)

            saga_executions_total.labels(
                saga_type=execution.saga_definition.saga_type, status="cancelled"
            ).inc()

            logger.info(f"Saga compensated and cancelled: {execution.execution_id}")

        except Exception as e:
            raise RuntimeError(
                f"Error compensating saga {execution.execution_id}: {str(e)}"
            )

    async def _send_to_dead_letter_queue(self, event: DomainEvent, reason: str):
        """Send event to dead letter queue."""
        try:
            dead_letter_event = {
                "original_event": event.to_dict(),
                "failure_reason": reason,
                "failed_at": datetime.now(timezone.utc).isoformat(),
                "retry_count": event.metadata.retry_count,
            }

            self.kafka_producer.produce(
                topic=self.dead_letter_topic,
                key=event.aggregate_id.encode("utf-8"),
                value=json.dumps(dead_letter_event).encode("utf-8"),
            )

            self.kafka_producer.flush()

            dead_letter_events_total.labels(
                event_type=event.event_type.value, reason=reason
            ).inc()

            logger.warning(
                f"Event sent to dead letter queue: {event.metadata.event_id}, reason: {reason}"
            )

        except Exception as e:
            raise RuntimeError(f"Failed to send event to dead letter queue: {str(e)}")

    async def _monitor_event_lag(self):
        """Monitor event processing lag."""
        while True:
            try:
                # Get consumer lag (simplified implementation)
                # In production, use Kafka admin client to get actual lag

                for topic in ["korenet-settlement-events", "korenet-payment-events"]:
                    # Calculate lag from consumer group offsets
                    lag_seconds = 0  # In production, calculate actual lag
                    event_lag_seconds.labels(topic=topic, partition=0).set(lag_seconds)

                await asyncio.sleep(30)  # Monitor every 30 seconds

            except Exception as e:
                logger.error(f"Event lag monitoring error: {str(e)}")
                await asyncio.sleep(30)

    async def _cleanup_completed_sagas(self):
        """Clean up completed saga executions."""
        while True:
            try:
                current_time = datetime.now(timezone.utc)
                cleanup_threshold = current_time - timedelta(hours=24)

                to_remove = []
                for execution_id, execution in self.active_sagas.items():
                    if (
                        execution.status in [SagaStatus.COMPLETED, SagaStatus.CANCELLED]
                        and execution.updated_at < cleanup_threshold
                    ):
                        to_remove.append(execution_id)

                for execution_id in to_remove:
                    del self.active_sagas[execution_id]

                    # Remove from Redis
                    if self.redis_client:
                        await self.redis_client.delete(f"saga:{execution_id}")

                if to_remove:
                    logger.info(
                        f"Cleaned up {len(to_remove)} completed saga executions"
                    )

                await asyncio.sleep(3600)  # Cleanup every hour

            except Exception as e:
                logger.error(f"Saga cleanup error: {str(e)}")
                await asyncio.sleep(3600)

    async def get_event_metrics(self) -> Dict[str, Any]:
        """Get comprehensive event coordinator metrics."""
        try:
            metrics = {
                "timestamp": datetime.now(timezone.utc).isoformat(),
                "active_event_streams": len(self.stream_processors),
                "registered_handlers": sum(
                    len(handlers) for handlers in self.event_handlers.values()
                ),
                "registered_sagas": len(self.saga_definitions),
                "active_sagas": len(self.active_sagas),
                "saga_status_breakdown": {},
                "event_store_health": "healthy",  # Simplified
                "kafka_health": "healthy",  # Simplified
                "redis_health": "healthy" if self.redis_client else "disconnected",
            }

            # Saga status breakdown
            status_counts = {}
            for execution in self.active_sagas.values():
                status = execution.status.value
                status_counts[status] = status_counts.get(status, 0) + 1

            metrics["saga_status_breakdown"] = status_counts

            return metrics

        except Exception as e:
            raise RuntimeError(f"Failed to get event metrics: {str(e)}")


# Built-in event handlers
class SettlementEventHandler(EventHandler):
    """Handler for settlement events"""

    async def handle(self, event: DomainEvent) -> bool:
        try:
            logger.info(f"Processing settlement event: {event.event_type.value}")

            if event.event_type == EventType.SETTLEMENT_REQUESTED:
                # Process settlement request
                settlement_data = event.event_data
                logger.info(
                    f"Settlement requested: {settlement_data.get('amount')} {settlement_data.get('currency')}"
                )

                # Validate settlement
                # In production, perform actual validation
                return True

            return True

        except Exception as e:
            raise RuntimeError(f"Settlement event handler error: {str(e)}")

    def can_handle(self, event_type: EventType) -> bool:
        return event_type.value.startswith("settlement")


class PaymentEventHandler(EventHandler):
    """Handler for payment events"""

    async def handle(self, event: DomainEvent) -> bool:
        try:
            logger.info(f"Processing payment event: {event.event_type.value}")
            return True

        except Exception as e:
            raise RuntimeError(f"Payment event handler error: {str(e)}")

    def can_handle(self, event_type: EventType) -> bool:
        return event_type.value.startswith("payment")


class FraudEventHandler(EventHandler):
    """Handler for fraud detection events"""

    async def handle(self, event: DomainEvent) -> bool:
        try:
            logger.info(f"Processing fraud event: {event.event_type.value}")

            if event.event_type == EventType.FRAUD_ALERT_RAISED:
                # Handle fraud alert
                alert_data = event.event_data
                logger.warning(
                    f"Fraud alert: {alert_data.get('risk_score')} for transaction {alert_data.get('transaction_id')}"
                )

            return True

        except Exception as e:
            raise RuntimeError(f"Fraud event handler error: {str(e)}")

    def can_handle(self, event_type: EventType) -> bool:
        return event_type.value.startswith("fraud")


class KYCEventHandler(EventHandler):
    """Handler for KYC/AML events"""

    async def handle(self, event: DomainEvent) -> bool:
        try:
            logger.info(f"Processing KYC event: {event.event_type.value}")
            return True

        except Exception as e:
            raise RuntimeError(f"KYC event handler error: {str(e)}")

    def can_handle(self, event_type: EventType) -> bool:
        return event_type.value.startswith("kyc") or event_type.value.startswith("aml")


class SystemEventHandler(EventHandler):
    """Handler for system events"""

    async def handle(self, event: DomainEvent) -> bool:
        try:
            logger.info(f"Processing system event: {event.event_type.value}")
            return True

        except Exception as e:
            raise RuntimeError(f"System event handler error: {str(e)}")

    def can_handle(self, event_type: EventType) -> bool:
        return event_type.value.startswith("system")


# Example usage and testing
async def main():
    """Main function for testing Event Coordinator."""
    try:
        # Configuration
        config = {
            "kafka_bootstrap_servers": "localhost:9092",
            "schema_registry_url": "https://api.korenet.cloud",
            "database_url": os.environ.get("KORENET_SQLALCHEMY_URL"),
            "redis_url": "redis://korenet-redis.redis.cache.windows.net:6380,ssl=True,abortConnect=False",
            "dead_letter_topic": "korenet-dead-letter",
        }

        # Initialize coordinator
        coordinator = EventCoordinator(config)
        await coordinator.initialize()

        # Create test event
        test_event = DomainEvent(
            aggregate_id="settlement-12345",
            event_type=EventType.SETTLEMENT_REQUESTED,
            event_data={
                "settlement_id": "settlement-12345",
                "amount": 100000.00,
                "currency": "USD",
                "from_account": "account-001",
                "to_account": "account-002",
                "reference": "REF-2024-001",
            },
            metadata=EventMetadata(
                event_id=str(uuid.uuid4()),
                correlation_id=str(uuid.uuid4()),
                causation_id=str(uuid.uuid4()),
                timestamp=datetime.now(timezone.utc),
                version="1.0.0",
                source="settlement-service",
                priority=EventPriority.HIGH,
            ),
        )

        # Publish event
        success = await coordinator.publish_event(test_event)
        if success:
            print(f"✅ Published test event: {test_event.metadata.event_id}")

        # Start settlement saga
        saga_context = {
            "settlement_id": "settlement-12345",
            "correlation_id": test_event.metadata.correlation_id,
            "amount": 100000.00,
            "currency": "USD",
        }

        execution_id = await coordinator.start_saga("settlement", saga_context)
        print(f"🔄 Started settlement saga: {execution_id}")

        # Wait for processing
        await asyncio.sleep(5)

        # Get metrics
        metrics = await coordinator.get_event_metrics()
        print(f"📊 Active streams: {metrics['active_event_streams']}")
        print(f"🎯 Registered handlers: {metrics['registered_handlers']}")
        print(f"🔄 Active sagas: {metrics['active_sagas']}")

        # Wait for saga completion
        await asyncio.sleep(10)

        print("✅ Event Coordinator test completed")

    except Exception as e:
        raise RuntimeError(f"Example execution failed: {str(e)}")


if __name__ == "__main__":
    asyncio.run(main())
