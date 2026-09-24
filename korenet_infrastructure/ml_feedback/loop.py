"""Feedback-loop orchestrator: ingest -> curate -> stage -> evaluate -> gate -> publish.

Wires every stage together for one cycle. Designed to run as a scheduled job
(CronJob) or be invoked on demand. Azure SDKs are imported lazily inside the
collaborators, so importing this module never requires them.
"""

from __future__ import annotations

import json
import logging
import os
import uuid
from dataclasses import dataclass
from typing import Callable

from .config import FeedbackLoopSettings
from .curation import curate_records, write_jsonl
from .evaluation import FoundryEvaluator
from .ingestion import FeedbackIngestor
from .models import PromotionDecision
from .onelake import OneLakeStager
from .promotion import PromotionGate, PromotionThresholds

logger = logging.getLogger("korenet.ml_feedback.loop")


@dataclass(frozen=True, slots=True)
class CycleReport:
    correlation_id: str
    ingested: int
    curated: int
    dataset_path: str
    evaluation_id: str
    decision: PromotionDecision | None
    skipped_reason: str | None = None


class FeedbackLoop:
    """One-shot, fully-implemented feedback cycle."""

    def __init__(
        self,
        settings: FeedbackLoopSettings | None = None,
        *,
        ingestor: FeedbackIngestor | None = None,
        stager: OneLakeStager | None = None,
        evaluator: FoundryEvaluator | None = None,
        gate: PromotionGate | None = None,
        verdict_publisher: Callable[[dict], None] | None = None,
    ) -> None:
        self._settings = settings or FeedbackLoopSettings.from_env()
        self._ingestor = ingestor or FeedbackIngestor(self._settings)
        self._stager = stager or OneLakeStager(self._settings)
        self._evaluator = evaluator or FoundryEvaluator(self._settings)
        self._gate = gate or PromotionGate(self._load_thresholds())
        self._verdict_publisher = verdict_publisher or self._default_publisher

    def _load_thresholds(self) -> PromotionThresholds:
        raw = os.environ.get("FEEDBACK_PROMOTION_THRESHOLDS")
        if not raw:
            return PromotionThresholds()
        try:
            return PromotionThresholds.from_mapping(json.loads(raw))
        except (json.JSONDecodeError, ValueError, TypeError):
            logger.warning("invalid FEEDBACK_PROMOTION_THRESHOLDS; using defaults")
            return PromotionThresholds()

    def run_cycle(self) -> CycleReport:
        correlation_id = str(uuid.uuid4())
        logger.info("ml-feedback cycle start | correlationId=%s", correlation_id)

        events = self._ingestor.ingest_all()
        records = curate_records(events)
        if not records:
            logger.info("no curated records this cycle; skipping evaluation")
            return CycleReport(
                correlation_id=correlation_id,
                ingested=len(events),
                curated=0,
                dataset_path="",
                evaluation_id="",
                decision=None,
                skipped_reason="no-curated-records",
            )

        os.makedirs(self._settings.staging_dir, exist_ok=True)
        local_path = os.path.join(
            self._settings.staging_dir, f"feedback-{correlation_id}.jsonl"
        )
        write_jsonl(records, local_path)
        dataset_path = self._stager.upload(local_path)

        result = self._evaluator.submit(
            dataset_path, records, correlation_id=correlation_id
        )
        decision = self._gate.evaluate(result)
        self._verdict_publisher(decision.to_event())

        logger.info(
            "ml-feedback cycle done | correlationId=%s promote=%s reasons=%s",
            correlation_id,
            decision.promote,
            list(decision.reasons),
        )
        return CycleReport(
            correlation_id=correlation_id,
            ingested=len(events),
            curated=len(records),
            dataset_path=dataset_path,
            evaluation_id=result.evaluation_id,
            decision=decision,
        )

    def _default_publisher(self, event: dict) -> None:
        """Publish the promotion verdict to the verdict Service Bus topic."""
        from azure.identity import DefaultAzureCredential  # lazy
        from azure.servicebus import ServiceBusClient, ServiceBusMessage  # lazy

        s = self._settings
        credential = DefaultAzureCredential()
        with ServiceBusClient(s.servicebus_namespace, credential) as client:  # type: ignore[arg-type]
            sender = client.get_topic_sender(topic_name=s.verdict_topic)
            with sender:
                sender.send_messages(
                    ServiceBusMessage(
                        json.dumps(event, separators=(",", ":")),
                        content_type="application/json",
                        correlation_id=event.get("correlationId"),
                        subject=event.get("eventType"),
                    )
                )
