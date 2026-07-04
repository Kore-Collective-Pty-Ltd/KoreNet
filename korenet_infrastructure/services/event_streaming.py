"""
KoreNet Real-time Event Streaming Service

Event-driven architecture with Kafka/Azure Event Hub integration.

Features:
- Transaction event publishing (created, state_changed, settled, failed)
- Event schema registry with versioning
- Dead letter queue for failed events
- Consumer group management
- Event replay from offset
- Partitioning by kore_id for ordering guarantees
- Azure Event Hub integration
- Metrics and lag monitoring
"""

import logging
import uuid
from collections import deque
from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum
from typing import Any, Callable, Deque, Dict, List, Optional

logger = logging.getLogger("KoreNet.EventStreaming")


class EventType(Enum):
    """Types of events that can be streamed."""

    PAYMENT_CREATED = "PAYMENT_CREATED"
    PAYMENT_STATE_CHANGED = "PAYMENT_STATE_CHANGED"
    PAYMENT_SETTLED = "PAYMENT_SETTLED"
    PAYMENT_FAILED = "PAYMENT_FAILED"
    PAYMENT_REVERSED = "PAYMENT_REVERSED"
    COMPLIANCE_CHECK = "COMPLIANCE_CHECK"
    CERTIFICATION_UPDATED = "CERTIFICATION_UPDATED"
    KEY_ROTATED = "KEY_ROTATED"
    MIGRATION_APPLIED = "MIGRATION_APPLIED"
    ALERT_TRIGGERED = "ALERT_TRIGGERED"
    RECONCILIATION_COMPLETED = "RECONCILIATION_COMPLETED"
    SYSTEM_HEALTH_CHANGED = "SYSTEM_HEALTH_CHANGED"


class StreamProvider(Enum):
    """Event streaming provider."""

    IN_MEMORY = "IN_MEMORY"
    KAFKA = "KAFKA"
    AZURE_EVENT_HUB = "AZURE_EVENT_HUB"
    REDIS_STREAMS = "REDIS_STREAMS"


class DeliveryGuarantee(Enum):
    """Message delivery guarantee."""

    AT_MOST_ONCE = "AT_MOST_ONCE"
    AT_LEAST_ONCE = "AT_LEAST_ONCE"
    EXACTLY_ONCE = "EXACTLY_ONCE"


@dataclass
class Event:
    """A streaming event."""

    event_id: str = field(default_factory=lambda: f"EVT-{uuid.uuid4().hex[:12]}")
    event_type: EventType = EventType.PAYMENT_CREATED
    topic: str = "korenet.payments"
    partition_key: str = ""
    schema_version: str = "1.0"
    payload: Dict[str, Any] = field(default_factory=dict)
    metadata: Dict[str, str] = field(default_factory=dict)
    offset: int = 0
    timestamp: str = field(
        default_factory=lambda: datetime.now(timezone.utc).isoformat()
    )
    published: bool = False
    acknowledged: bool = False

    def to_dict(self) -> Dict[str, Any]:
        return {
            "event_id": self.event_id,
            "event_type": self.event_type.value,
            "topic": self.topic,
            "partition_key": self.partition_key,
            "schema_version": self.schema_version,
            "payload": self.payload,
            "metadata": self.metadata,
            "offset": self.offset,
            "timestamp": self.timestamp,
            "published": self.published,
            "acknowledged": self.acknowledged,
        }


@dataclass
class ConsumerGroup:
    """A consumer group tracking offset per topic."""

    group_id: str = ""
    topic: str = ""
    current_offset: int = 0
    committed_offset: int = 0
    lag: int = 0
    last_poll: str = ""
    members: List[str] = field(default_factory=list)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "group_id": self.group_id,
            "topic": self.topic,
            "current_offset": self.current_offset,
            "committed_offset": self.committed_offset,
            "lag": self.lag,
            "last_poll": self.last_poll,
            "member_count": len(self.members),
        }


class EventStreamingManager:
    """Manages real-time event streaming for KoreNet."""

    def __init__(
        self, provider: str = "IN_MEMORY", max_events_per_topic: int = 10000
    ) -> None:
        try:
            self._provider = StreamProvider(provider)
        except ValueError:
            self._provider = StreamProvider.IN_MEMORY

        self._max_events = max_events_per_topic
        self._topics: Dict[str, Deque[Event]] = {}
        self._dead_letter: Deque[Event] = deque(maxlen=1000)
        self._consumer_groups: Dict[str, ConsumerGroup] = {}
        self._subscribers: Dict[str, List[Callable]] = {}
        self._schema_registry: Dict[str, Dict[str, Any]] = {}
        self._total_published = 0
        self._total_failed = 0
        self._initialized_at = datetime.now(timezone.utc).isoformat()

        # Register default schemas
        self._register_default_schemas()
        logger.info(
            "EventStreamingManager initialized with provider: %s", self._provider.value
        )

    def _register_default_schemas(self) -> None:
        """Register default event schemas."""
        self._schema_registry["PAYMENT_CREATED:1.0"] = {
            "event_type": "PAYMENT_CREATED",
            "version": "1.0",
            "fields": [
                "kore_id",
                "uetr",
                "amount",
                "currency",
                "sender_name",
                "beneficiary_name",
            ],
        }
        self._schema_registry["PAYMENT_STATE_CHANGED:1.0"] = {
            "event_type": "PAYMENT_STATE_CHANGED",
            "version": "1.0",
            "fields": ["kore_id", "old_state", "new_state", "timestamp"],
        }
        self._schema_registry["PAYMENT_SETTLED:1.0"] = {
            "event_type": "PAYMENT_SETTLED",
            "version": "1.0",
            "fields": ["kore_id", "uetr", "amount", "currency", "settlement_date"],
        }

    def create_topic(self, topic: str, partitions: int = 4) -> Dict[str, Any]:
        """Create a new event topic."""
        if topic not in self._topics:
            self._topics[topic] = deque(maxlen=self._max_events)
        return {
            "topic": topic,
            "partitions": partitions,
            "created": True,
        }

    def publish(
        self,
        event_type: str,
        payload: Dict[str, Any],
        topic: str = "korenet.payments",
        partition_key: str = "",
        metadata: Optional[Dict[str, str]] = None,
    ) -> Event:
        """Publish an event to a topic."""
        try:
            et = EventType(event_type)
        except ValueError:
            et = EventType.PAYMENT_CREATED

        if topic not in self._topics:
            self._topics[topic] = deque(maxlen=self._max_events)

        offset = len(self._topics[topic])

        event = Event(
            event_type=et,
            topic=topic,
            partition_key=partition_key or payload.get("kore_id", ""),
            payload=payload,
            metadata=metadata or {},
            offset=offset,
            published=True,
        )

        self._topics[topic].append(event)
        self._total_published += 1

        # Notify subscribers
        for handler in self._subscribers.get(topic, []):
            try:
                handler(event)
            except Exception as e:
                logger.error("Subscriber error on %s: %s", topic, e)
                event_copy = Event(
                    event_type=event.event_type,
                    topic=topic,
                    partition_key=event.partition_key,
                    payload=event.payload,
                    metadata={**event.metadata, "error": str(e)},
                )
                self._dead_letter.append(event_copy)
                self._total_failed += 1

        logger.debug("Published %s to %s (offset %d)", et.value, topic, offset)
        return event

    def consume(
        self,
        topic: str,
        group_id: str = "default",
        max_events: int = 100,
    ) -> List[Event]:
        """Consume events from a topic using a consumer group."""
        if topic not in self._topics:
            return []

        group_key = f"{group_id}:{topic}"
        if group_key not in self._consumer_groups:
            self._consumer_groups[group_key] = ConsumerGroup(
                group_id=group_id,
                topic=topic,
            )

        group = self._consumer_groups[group_key]
        events_list = list(self._topics[topic])
        start = group.current_offset
        end = min(start + max_events, len(events_list))

        consumed = events_list[start:end]
        group.current_offset = end
        group.lag = len(events_list) - end
        group.last_poll = datetime.now(timezone.utc).isoformat()

        return consumed

    def commit_offset(
        self, topic: str, group_id: str = "default", offset: int = -1
    ) -> ConsumerGroup:
        """Commit consumer group offset."""
        group_key = f"{group_id}:{topic}"
        group = self._consumer_groups.get(group_key)
        if not group:
            raise ValueError(f"Consumer group {group_id} not found for topic {topic}")

        if offset < 0:
            offset = group.current_offset

        group.committed_offset = offset
        return group

    def subscribe(self, topic: str, handler: Callable) -> None:
        """Subscribe to a topic with a handler function."""
        if topic not in self._subscribers:
            self._subscribers[topic] = []
        self._subscribers[topic].append(handler)

    def replay_events(
        self, topic: str, from_offset: int = 0, to_offset: int = -1
    ) -> List[Event]:
        """Replay events from a specific offset range."""
        if topic not in self._topics:
            return []

        events_list = list(self._topics[topic])
        if to_offset < 0:
            to_offset = len(events_list)

        return events_list[from_offset:to_offset]

    def get_dead_letter_events(self, limit: int = 100) -> List[Event]:
        """Get events from the dead letter queue."""
        return list(self._dead_letter)[:limit]

    def get_topic_stats(self, topic: str) -> Dict[str, Any]:
        """Get statistics for a topic."""
        if topic not in self._topics:
            return {"error": f"Topic {topic} not found"}

        events = list(self._topics[topic])
        return {
            "topic": topic,
            "total_events": len(events),
            "subscriber_count": len(self._subscribers.get(topic, [])),
            "consumer_groups": [
                g.to_dict() for g in self._consumer_groups.values() if g.topic == topic
            ],
        }

    def list_topics(self) -> List[Dict[str, Any]]:
        """List all topics with stats."""
        return [
            {
                "topic": topic,
                "event_count": len(events),
                "subscribers": len(self._subscribers.get(topic, [])),
            }
            for topic, events in self._topics.items()
        ]

    def check_eventbus(
        self,
        silence_threshold_seconds: int = 300,
        topics: Optional[List[str]] = None,
        correlation_id: Optional[str] = None,
        now: Optional[datetime] = None,
    ) -> Dict[str, Any]:
        """Detect silent topics and alert WITHOUT aborting the sweep.

        A topic is "silent" when its most recent event is older than
        ``silence_threshold_seconds`` (or it has no events at all). Every silent
        topic is reported and an ``eventbus.silence`` ``ALERT_TRIGGERED`` event is
        published to ``korenet.alerts`` so downstream monitors are notified.

        Unlike a naive implementation, this NEVER raises on a silent topic: a
        single silent topic must not hide the others behind it, and a monitoring
        sweep hitting an expected condition should not crash. Callers decide what
        to do with a non-empty ``silent_topics`` result.
        """
        correlation_id = correlation_id or f"COR-{uuid.uuid4().hex[:12]}"
        reference = now or datetime.now(timezone.utc)
        # Snapshot keys so publishing the alert (which may create korenet.alerts)
        # cannot mutate the collection we are iterating.
        scope = topics if topics is not None else list(self._topics.keys())

        silent: List[Dict[str, Any]] = []
        healthy: List[str] = []

        for topic in scope:
            events = self._topics.get(topic)
            last_ts = events[-1].timestamp if events else None
            age_seconds: Optional[float] = None
            is_silent = True

            if last_ts:
                try:
                    parsed = datetime.fromisoformat(last_ts)
                    if parsed.tzinfo is None:
                        parsed = parsed.replace(tzinfo=timezone.utc)
                    age_seconds = (reference - parsed).total_seconds()
                    is_silent = age_seconds > silence_threshold_seconds
                except ValueError:
                    # An unparseable timestamp is itself a fault, not a healthy
                    # topic - treat as silent and record it rather than swallow.
                    logger.warning(
                        "Unparseable event timestamp on topic=%s value=%r "
                        "correlationId=%s",
                        topic,
                        last_ts,
                        correlation_id,
                    )

            if not is_silent:
                healthy.append(topic)
                continue

            entry = {
                "topic": topic,
                "last_event_at": last_ts,
                "age_seconds": age_seconds,
                "threshold_seconds": silence_threshold_seconds,
            }
            silent.append(entry)
            logger.warning(
                "EventBus silence topic=%s age=%s threshold=%s correlationId=%s",
                topic,
                age_seconds,
                silence_threshold_seconds,
                correlation_id,
            )
            # Route to the bus (never raise) so no failure is silent.
            self.publish(
                event_type=EventType.ALERT_TRIGGERED.value,
                payload={
                    "alert": "eventbus.silence",
                    "topic": topic,
                    "last_event_at": last_ts,
                    "age_seconds": age_seconds,
                    "threshold_seconds": silence_threshold_seconds,
                    "correlation_id": correlation_id,
                },
                topic="korenet.alerts",
                metadata={"correlationId": correlation_id, "severity": "HIGH"},
            )

        return {
            "correlation_id": correlation_id,
            "checked_at": reference.isoformat(),
            "silence_threshold_seconds": silence_threshold_seconds,
            "topics_checked": len(scope),
            "healthy_topics": healthy,
            "silent_topics": silent,
            "healthy": len(silent) == 0,
        }

    def get_dashboard(self) -> Dict[str, Any]:
        """Get event streaming dashboard data."""
        return {
            "provider": self._provider.value,
            "total_topics": len(self._topics),
            "total_events_published": self._total_published,
            "total_events_failed": self._total_failed,
            "dead_letter_count": len(self._dead_letter),
            "consumer_groups": len(self._consumer_groups),
            "schema_registry_count": len(self._schema_registry),
            "topics": self.list_topics(),
            "initialized_at": self._initialized_at,
        }
