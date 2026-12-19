<<<<<<< origin/main
"""Event bus abstraction for Kafka/Redpanda (local) and Azure Event Hubs (prod)."""

from __future__ import annotations

import json
from typing import Any, Callable

from confluent_kafka import Consumer, KafkaError, KafkaException, Producer
from essl_common.config import get_settings
from essl_common.logging import get_logger

logger = get_logger("bus")


class EventBus:
    def __init__(self) -> None:
        self.settings = get_settings()
        self._producer: Producer | None = None

    def _get_producer(self) -> Producer:
        if self._producer is None:
            conf = {
                "bootstrap.servers": self.settings.kafka_bootstrap_servers,
                "client.id": f"essl-{self.settings.otel_service_name}",
            }
            self._producer = Producer(conf)
            logger.info(
                "Kafka producer initialized",
                servers=self.settings.kafka_bootstrap_servers,
            )
        return self._producer

    def publish(self, topic: str, key: str, data: dict[str, Any]) -> None:
        producer = self._get_producer()
        payload = json.dumps(data, default=str).encode("utf-8")
        producer.produce(
            topic,
            key=key.encode("utf-8"),
            value=payload,
            callback=self._delivery_callback,
        )
        producer.flush(timeout=5)

    def _delivery_callback(self, err: KafkaError | None, msg: Any) -> None:
        if err is not None:
            logger.error("Message delivery failed", error=str(err))
        else:
            logger.debug(
                "Message delivered", topic=msg.topic(), partition=msg.partition()
            )

    def create_consumer(
        self,
        topics: list[str],
        group_id: str,
    ) -> Consumer:
        conf = {
            "bootstrap.servers": self.settings.kafka_bootstrap_servers,
            "group.id": group_id,
            "auto.offset.reset": "earliest",
            "enable.auto.commit": True,
        }
        consumer = Consumer(conf)
        consumer.subscribe(topics)
        logger.info("Kafka consumer subscribed", topics=topics, group_id=group_id)
        return consumer

    def consume_loop(
        self,
        topics: list[str],
        group_id: str,
        handler: Callable[[str, dict[str, Any]], None],
        timeout: float = 1.0,
    ) -> None:
        consumer = self.create_consumer(topics, group_id)
        try:
            while True:
                msg = consumer.poll(timeout=timeout)
                if msg is None:
                    continue
                if msg.error():
                    if msg.error().code() == KafkaError._PARTITION_EOF:
                        continue
                    raise KafkaException(msg.error())
                data: dict[str, Any] = json.loads(msg.value().decode("utf-8"))
                key = msg.key().decode("utf-8") if msg.key() else ""
                handler(key, data)
        finally:
            consumer.close()

    def check_health(self) -> bool:
        try:
            producer = self._get_producer()
            metadata = producer.list_topics(timeout=5)
            return metadata is not None
        except Exception:
            return False


_event_bus: EventBus | None = None


def get_event_bus() -> EventBus:
    global _event_bus
    if _event_bus is None:
        _event_bus = EventBus()
    return _event_bus
=======
"""Event bus abstraction for Kafka/Redpanda (local) and Azure Event Hubs (prod)."""

from __future__ import annotations

import json
from typing import Any, Callable

from confluent_kafka import Consumer, KafkaError, KafkaException, Producer
from essl_common.config import get_settings
from essl_common.logging import get_logger

logger = get_logger("bus")


class EventBus:
    def __init__(self) -> None:
        self.settings = get_settings()
        self._producer: Producer | None = None

    def _get_producer(self) -> Producer:
        if self._producer is None:
            conf = {
                "bootstrap.servers": self.settings.kafka_bootstrap_servers,
                "client.id": f"essl-{self.settings.otel_service_name}",
            }
            self._producer = Producer(conf)
            logger.info(
                "Kafka producer initialized",
                servers=self.settings.kafka_bootstrap_servers,
            )
        return self._producer

    def publish(self, topic: str, key: str, data: dict[str, Any]) -> None:
        producer = self._get_producer()
        payload = json.dumps(data, default=str).encode("utf-8")
        producer.produce(
            topic,
            key=key.encode("utf-8"),
            value=payload,
            callback=self._delivery_callback,
        )
        producer.flush(timeout=5)

    def _delivery_callback(self, err: KafkaError | None, msg: Any) -> None:
        if err is not None:
            logger.error("Message delivery failed", error=str(err))
        else:
            logger.debug(
                "Message delivered", topic=msg.topic(), partition=msg.partition()
            )

    def create_consumer(
        self,
        topics: list[str],
        group_id: str,
    ) -> Consumer:
        conf = {
            "bootstrap.servers": self.settings.kafka_bootstrap_servers,
            "group.id": group_id,
            "auto.offset.reset": "earliest",
            "enable.auto.commit": True,
        }
        consumer = Consumer(conf)
        consumer.subscribe(topics)
        logger.info("Kafka consumer subscribed", topics=topics, group_id=group_id)
        return consumer

    def consume_loop(
        self,
        topics: list[str],
        group_id: str,
        handler: Callable[[str, dict[str, Any]], None],
        timeout: float = 1.0,
    ) -> None:
        consumer = self.create_consumer(topics, group_id)
        try:
            while True:
                msg = consumer.poll(timeout=timeout)
                if msg is None:
                    continue
                if msg.error():
                    if msg.error().code() == KafkaError._PARTITION_EOF:
                        continue
                    raise KafkaException(msg.error())
                data: dict[str, Any] = json.loads(msg.value().decode("utf-8"))
                key = msg.key().decode("utf-8") if msg.key() else ""
                handler(key, data)
        finally:
            consumer.close()

    def check_health(self) -> bool:
        try:
            producer = self._get_producer()
            metadata = producer.list_topics(timeout=5)
            return metadata is not None
        except Exception:
            return False


_event_bus: EventBus | None = None


def get_event_bus() -> EventBus:
    global _event_bus
    if _event_bus is None:
        _event_bus = EventBus()
    return _event_bus
>>>>>>> e825439803fa980310c513c4d8e9dcba54a47a0f
