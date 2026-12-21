"""Service Bus consumer for inbound bank confirmation requests.

Banks (or upstream services) may drop confirmation requests onto the
``korenet-confirmation-requests`` topic instead of calling the webhook. This consumer
receives them in peek-lock mode, dispatches each via the shared service layer, publishes
the result to the response topic, and settles the message (complete on success,
dead-letter on permanent/malformed failure, abandon on transient error).

Fully implemented — no stubs. Uses the mounted Service Bus connection string when present, otherwise Workload Identity
(DefaultAzureCredential). The consumer only starts when PCR_CONSUMER_ENABLED is set and
Service Bus is configured; otherwise it is a no-op so the webhook path still works standalone.
"""

from __future__ import annotations

import asyncio
import json
import logging
from typing import Optional
from uuid import uuid4

from .config import Settings
from .events import emit_error, emit_event
from .idempotency import build_dedup_cache
from .models import RequestType
from .service import handle_request
from .sources import Sources

logger = logging.getLogger("pcr.consumer")


class ConfirmationRequestConsumer:
    """Async peek-lock consumer for the confirmation-request topic."""

    def __init__(self, sources: Sources, settings: Settings) -> None:
        self._sources = sources
        self._settings = settings
        self._task: Optional[asyncio.Task] = None
        self._stop = asyncio.Event()
        # Durable by default (JsonlDedupCache on payment_truth.JsonlDedupeStore);
        # falls back to bounded in-memory DedupCache when PCR_DEDUP_STORE=memory.
        self._dedup = build_dedup_cache(settings)

    @property
    def enabled(self) -> bool:
        return bool(
            self._settings.consumer_enabled
            and (
                self._settings.service_bus_connection_string
                or self._settings.service_bus_fqdn
            )
        )

    def start(self) -> None:
        if not self.enabled:
            reason = (
                "PCR_CONSUMER_ENABLED=false"
                if not self._settings.consumer_enabled
                else "Service Bus not configured"
            )
            logger.info(
                json.dumps(
                    {
                        "severity": "LOW",
                        "source": "pcr.consumer",
                        "message": f"consumer disabled: {reason}",
                    }
                )
            )
            return
        self._stop.clear()
        self._task = asyncio.create_task(self._run(), name="pcr-confirmation-consumer")

    async def stop(self) -> None:
        self._stop.set()
        if self._task is not None:
            self._task.cancel()
            try:
                await self._task
            except asyncio.CancelledError:
                logger.info(
                    json.dumps(
                        {
                            "severity": "LOW",
                            "source": "pcr.consumer",
                            "message": "confirmation-request consumer stopped",
                        }
                    )
                )
            except Exception as exc:  # noqa: BLE001
                emit_error(
                    self._settings,
                    code="CONSUMER_SHUTDOWN_FAILED",
                    message=f"confirmation-request consumer shutdown failed: {exc}",
                    correlation_id=str(uuid4()),
                    category="infrastructure",
                    topic="korenet-infrastructure-errors",
                )
            finally:
                self._task = None

    async def _run(self) -> None:
        from azure.servicebus.aio import ServiceBusClient

        credential = None
        if self._settings.service_bus_connection_string:
            client = ServiceBusClient.from_connection_string(
                self._settings.service_bus_connection_string
            )
        else:
            from azure.identity.aio import DefaultAzureCredential

            credential = DefaultAzureCredential()
            client = ServiceBusClient(
                fully_qualified_namespace=self._settings.service_bus_fqdn,
                credential=credential,
            )
        try:
            async with client:
                receiver = client.get_subscription_receiver(
                    topic_name=self._settings.request_topic,
                    subscription_name=self._settings.request_subscription,
                    max_wait_time=5,
                )
                async with receiver:
                    while not self._stop.is_set():
                        messages = await receiver.receive_messages(
                            max_message_count=10, max_wait_time=5
                        )
                        for msg in messages:
                            await self._process(receiver, msg)
        except asyncio.CancelledError:  # pragma: no cover
            raise
        except Exception as exc:  # pragma: no cover - infra dependent
            emit_error(
                self._settings,
                code="CONSUMER_LOOP_FAILED",
                message=f"confirmation-request consumer loop failed: {exc}",
                correlation_id=str(uuid4()),
                category="infrastructure",
                topic="korenet-infrastructure-errors",
            )
        finally:
            if credential is not None:
                await credential.close()

    async def _process(self, receiver, msg) -> None:
        correlation_id = (msg.correlation_id or str(uuid4())) if msg else str(uuid4())
        causation_id = str(getattr(msg, "message_id", None) or correlation_id)

        # Idempotency: Service Bus is at-least-once, so a redelivered message we
        # already settled must not be reprocessed (it would re-emit the resolved
        # event). Skip and settle when the message id has been seen this replica.
        dedup_key = getattr(msg, "message_id", None) if msg else None
        if self._settings.dedup_enabled and dedup_key and dedup_key in self._dedup:
            emit_event(
                self._settings,
                event_type="BankConfirmationRequestDuplicateSkipped",
                correlation_id=correlation_id,
                payload={"messageId": str(dedup_key)},
                topic=self._settings.response_topic,
            )
            await receiver.complete_message(msg)
            return

        try:
            raw = str(msg)
            body = json.loads(raw)
        except Exception as exc:
            emit_error(
                self._settings,
                code="CONSUMER_MALFORMED_MESSAGE",
                message=f"malformed confirmation request: {exc}",
                correlation_id=correlation_id,
                causation_id=causation_id,
            )
            await receiver.dead_letter_message(
                msg, reason="malformed-json", error_description=str(exc)
            )
            return

        uetr = (body.get("uetr") or "").strip()
        raw_type = (body.get("requestType") or RequestType.CONFIRMATION.value).strip()
        if not uetr:
            emit_error(
                self._settings,
                code="CONSUMER_MISSING_UETR",
                message="confirmation request is missing required uetr",
                correlation_id=correlation_id,
                causation_id=causation_id,
            )
            await receiver.dead_letter_message(
                msg, reason="missing-uetr", error_description="uetr is required"
            )
            return
        try:
            req_type = RequestType(raw_type.lower())
        except ValueError:
            emit_error(
                self._settings,
                code="CONSUMER_UNKNOWN_REQUEST_TYPE",
                message=f"unknown confirmation request type: {raw_type}",
                correlation_id=correlation_id,
                causation_id=causation_id,
            )
            await receiver.dead_letter_message(
                msg, reason="unknown-request-type", error_description=raw_type
            )
            return

        try:
            outcome = await handle_request(
                request_type=req_type,
                uetr=uetr,
                requesting_bic=body.get("requestingBic"),
                correlation_id=correlation_id,
                sources=self._sources,
                settings=self._settings,
            )
            emit_event(
                self._settings,
                event_type="BankConfirmationRequestResolved",
                correlation_id=correlation_id,
                payload=outcome.to_dict(),
                topic=self._settings.response_topic,
            )
            # Record dedup BEFORE completing: a crash between complete and
            # dedup-add would redeliver an already-resolved request and emit
            # a duplicate BankConfirmationRequestResolved. Adding first means
            # a crash before complete is healed by the dedup-skip path above.
            if self._settings.dedup_enabled and dedup_key:
                self._dedup.add(dedup_key)
            await receiver.complete_message(msg)
        except Exception as exc:  # transient — allow redelivery
            emit_error(
                self._settings,
                code="CONSUMER_PROCESSING_ERROR",
                message=f"failed to process confirmation request for {uetr}: {exc}",
                correlation_id=correlation_id,
                causation_id=causation_id,
            )
            await receiver.abandon_message(msg)
