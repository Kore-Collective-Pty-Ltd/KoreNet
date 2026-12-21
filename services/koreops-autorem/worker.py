"""KoreOps auto-remediation worker.

Consumes operational events from Azure Service Bus in peek-lock mode,
classifies each against the KoreOps auto-remediation grant, executes the
bounded remediation set (workload restarts) when every gate passes, and
audits every decision onto the bus. Reports upward to benjii-prime on
every emitted event.

WHAT THIS WORKER DOES NOT DO
----------------------------
It does not touch money. Events classified financial — payment, settlement,
ledger, vault, treasury, escrow, runbook, bank-instruction surfaces — are
audited and escalated and nothing more. State-changing work is returned to
the gated runbook executor as a proposal; a bus message is never sufficient
authority to move KoreNet's book, exactly the property the FNB worker's
vault binding encodes for postings.

It does not purge or rewrite foreign dead-letter traffic. Queue and
dead-letter conditions are identified, audited and proposed — the decision
to resubmit or discard stays with the owner.

GATE ORDER (all must pass before any action):
  1. AUTOREM_ARMED=true        — operator soft brake
  2. PNR kill-switch clear     — owner kill-switch is supreme; unreadable
                                 status fails closed (observe-only)
  3. classification != financial — hardcoded boundary, not configurable
  4. action in the armed set   — restart-deployment / restart-pod only
  5. namespace allowlist       — denylisted names become proposals
  6. per-target cooldown       — a remediator in a restart loop is an incident
  7. global hourly cap         — bounds blast radius of a bad rule

PEEK-LOCK DISCIPLINE
--------------------
Every received message is settled exactly once — complete, abandon, or
dead-letter — within the lock duration. There is no branch that returns
without settling.
"""

from __future__ import annotations

import json
import os
import sys
import tempfile
import time
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Mapping, Optional, Tuple

sys.path.insert(0, os.path.dirname(__file__))

import classify
from config import AutoremConfig, TOPIC_ALERTS, TOPIC_AUDIT, TOPIC_ERRORS, load_config
from eventbus import EventPublisher, PublishError
from remediate import Actuator, ActuatorUnavailable

SERVICE = "koreops-autorem"
VERSION = "1.0.0"

READINESS_MAX_AGE_S = 90


def _readiness_path() -> Path:
    return Path(tempfile.gettempdir()) / "koreops-autorem-ready.json"


def _set_ready(ready: bool) -> None:
    marker = _readiness_path()
    if not ready:
        marker.unlink(missing_ok=True)
        return
    pending = marker.with_suffix(".pending")
    pending.write_text(
        json.dumps({"ready": True, "updatedAt": time.time()}), encoding="utf-8"
    )
    os.replace(pending, marker)


def is_ready() -> bool:
    try:
        marker = json.loads(_readiness_path().read_text(encoding="utf-8"))
        updated = marker["updatedAt"]
        return (
            marker.get("ready") is True
            and type(updated) in (int, float)
            and time.time() - updated < READINESS_MAX_AGE_S
        )
    except Exception:
        return False


def _log(correlation_id: str, severity: str, message: str, **fields: Any) -> None:
    sys.stdout.write(
        json.dumps(
            {
                "timestamp": datetime.now(timezone.utc).isoformat(),
                "source": SERVICE,
                "severity": severity,
                "message": message,
                "correlationId": correlation_id,
                **fields,
            },
            default=str,
        )
        + "\n"
    )
    sys.stdout.flush()


class _RateWindow:
    """Sliding-window cap on executed actions per hour."""

    def __init__(self, limit: int) -> None:
        self._limit = limit
        self._stamps: List[float] = []

    def allow(self) -> bool:
        now = time.time()
        self._stamps = [t for t in self._stamps if now - t < 3600]
        if len(self._stamps) >= self._limit:
            return False
        self._stamps.append(now)
        return True


class AutoremWorker:
    def __init__(
        self,
        config: AutoremConfig,
        *,
        publisher: EventPublisher,
        actuator: Actuator,
    ) -> None:
        self._config = config
        self._publisher = publisher
        self._actuator = actuator
        self._cooldowns: Dict[Tuple[str, str, str], float] = {}
        self._rate = _RateWindow(config.actions_per_hour_max)
        self._seen: Dict[str, float] = {}

    # ------------------------------------------------------------ dedup/cooldown
    def _duplicate(self, message_id: str) -> bool:
        now = time.time()
        self._seen = {k: v for k, v in self._seen.items() if now - v < 3600}
        if message_id in self._seen:
            return True
        self._seen[message_id] = now
        return False

    def _cooled_down(self, key: Tuple[str, str, str]) -> bool:
        last = self._cooldowns.get(key, 0.0)
        return time.time() - last >= self._config.action_cooldown_s

    # ------------------------------------------------------------------ emit
    def _audit(
        self,
        event_type: str,
        correlation_id: str,
        causation_id: Optional[str],
        payload: Dict[str, Any],
        severity: str = "INFO",
    ) -> None:
        try:
            self._publisher.publish(
                TOPIC_AUDIT,
                event_type,
                correlation_id=correlation_id,
                causation_id=causation_id,
                payload=payload,
                severity=severity,
            )
        except PublishError as exc:
            _log(
                correlation_id,
                "HIGH",
                "audit event not published",
                error=str(exc),
                eventType=event_type,
            )

    def _alert(
        self,
        correlation_id: str,
        causation_id: Optional[str],
        payload: Dict[str, Any],
        severity: str = "HIGH",
    ) -> None:
        try:
            self._publisher.publish(
                TOPIC_ALERTS,
                "KOREOPS.AUTOREMEDIATION.ALERT",
                correlation_id=correlation_id,
                causation_id=causation_id,
                payload=payload,
                severity=severity,
            )
        except PublishError as exc:
            _log(
                correlation_id, "MEDIUM", "alert not published", error=str(exc)
            )

    # ----------------------------------------------------------------- process
    def process(
        self,
        event: Mapping[str, Any],
        *,
        topic: str,
        delivery_count: int,
        broker_message_id: str = "",
    ) -> Dict[str, Any]:
        correlation_id = str(event.get("correlationId") or uuid.uuid4())
        causation_id = str(event.get("eventId") or "") or None
        message_id = (
            broker_message_id
            or str(event.get("eventId") or event.get("messageId") or "")
        )

        # Never act on our own emissions — audit loops are still loops.
        if event.get("producer") == SERVICE:
            return {"action": "complete", "reason": "self-produced"}

        if message_id and self._duplicate(message_id):
            return {"action": "complete", "reason": "duplicate"}

        if delivery_count > self._config.max_delivery_attempts:
            self._publisher.publish_error(
                correlation_id=correlation_id,
                error_code="KOREOPS_AUTOREM_POISON_MESSAGE",
                message=(
                    f"message exceeded {self._config.max_delivery_attempts} "
                    "delivery attempts"
                ),
                context={"topic": topic, "eventType": event.get("eventType")},
            )
            return {"action": "deadletter", "reason": "poison-message"}

        cls = classify.classify(event, topic)
        intent = classify.resolve_intent(event, cls)

        # --- escalate / observe / propose paths (never execute) ---
        if intent["kind"] == "escalate":
            self._audit(
                "KOREOPS.AUTOREMEDIATION.ESCALATED",
                correlation_id,
                causation_id,
                {
                    "class": cls,
                    "sourceTopic": topic,
                    "sourceEventType": event.get("eventType"),
                    "reason": intent["reason"],
                    "detail": intent.get("detail", ""),
                },
                severity="HIGH" if cls == classify.CLASS_FINANCIAL else "INFO",
            )
            self._alert(
                correlation_id,
                causation_id,
                {
                    "class": cls,
                    "sourceTopic": topic,
                    "sourceEventType": event.get("eventType"),
                    "reason": intent["reason"],
                },
            )
            return {"action": "complete", "reason": f"escalated:{cls}"}

        if intent["kind"] == "observe":
            self._audit(
                "KOREOPS.AUTOREMEDIATION.OBSERVED",
                correlation_id,
                causation_id,
                {
                    "class": cls,
                    "sourceTopic": topic,
                    "sourceEventType": event.get("eventType"),
                    "reason": intent["reason"],
                },
            )
            return {"action": "complete", "reason": "observed"}

        if intent["kind"] == "propose":
            self._audit(
                "KOREOPS.AUTOREMEDIATION.PROPOSED",
                correlation_id,
                causation_id,
                {
                    "class": cls,
                    "sourceTopic": topic,
                    "sourceEventType": event.get("eventType"),
                    "reason": intent["reason"],
                    "detail": intent.get("detail", ""),
                    "requestedAction": intent.get("requestedAction"),
                },
            )
            return {"action": "complete", "reason": "proposed"}

        # --- action path: every gate must pass ---
        if not intent["namespace"]:
            ns, detail = self._actuator.resolve_namespace(
                "pod" if intent["action"] == "restart-pod" else "deployment",
                intent["name"],
                self._config.remediation_namespaces,
            )
            if ns is None:
                self._audit(
                    "KOREOPS.AUTOREMEDIATION.DENIED",
                    correlation_id,
                    causation_id,
                    {
                        "action": intent["action"],
                        "name": intent["name"],
                        "reason": detail,
                    },
                    severity="HIGH",
                )
                return {"action": "complete", "reason": f"denied:{detail}"}
            intent["namespace"] = ns

        if intent.get("denylisted"):
            self._audit(
                "KOREOPS.AUTOREMEDIATION.DENIED",
                correlation_id,
                causation_id,
                {
                    "action": intent["action"],
                    "namespace": intent["namespace"],
                    "name": intent["name"],
                    "reason": "financial-or-gating-surface-target",
                },
                severity="HIGH",
            )
            return {"action": "complete", "reason": "denied:denylist"}

        if intent["namespace"] not in self._config.remediation_namespaces:
            self._audit(
                "KOREOPS.AUTOREMEDIATION.DENIED",
                correlation_id,
                causation_id,
                {
                    "action": intent["action"],
                    "namespace": intent["namespace"],
                    "name": intent["name"],
                    "reason": "namespace-not-in-allowlist",
                },
                severity="HIGH",
            )
            return {"action": "complete", "reason": "denied:namespace"}

        key = (intent["action"], intent["namespace"], intent["name"])
        if not self._cooled_down(key):
            self._audit(
                "KOREOPS.AUTOREMEDIATION.SKIPPED_COOLDOWN",
                correlation_id,
                causation_id,
                {"action": intent["action"], "namespace": intent["namespace"],
                 "name": intent["name"]},
            )
            return {"action": "complete", "reason": "cooldown"}

        if not self._config.autorem_armed:
            self._audit(
                "KOREOPS.AUTOREMEDIATION.DENIED",
                correlation_id,
                causation_id,
                {"action": intent["action"], "namespace": intent["namespace"],
                 "name": intent["name"], "reason": "AUTOREM_ARMED=false"},
            )
            return {"action": "complete", "reason": "denied:not-armed"}

        clear, detail = self._actuator.pnr_status()
        if not clear:
            self._audit(
                "KOREOPS.AUTOREMEDIATION.DENIED",
                correlation_id,
                causation_id,
                {
                    "action": intent["action"],
                    "namespace": intent["namespace"],
                    "name": intent["name"],
                    "reason": "kill-switch-or-pnr-fail-closed",
                    "pnrDetail": detail,
                },
                severity="HIGH",
            )
            return {"action": "complete", "reason": "denied:killswitch"}

        if not self._rate.allow():
            self._audit(
                "KOREOPS.AUTOREMEDIATION.DENIED",
                correlation_id,
                causation_id,
                {
                    "action": intent["action"],
                    "reason": "hourly-action-cap-reached",
                    "cap": self._config.actions_per_hour_max,
                },
                severity="HIGH",
            )
            return {"action": "complete", "reason": "denied:rate-cap"}

        try:
            if intent["action"] == "restart-deployment":
                outcome = self._actuator.restart_deployment(
                    intent["namespace"], intent["name"]
                )
            elif intent["action"] == "restart-pod":
                outcome = self._actuator.restart_pod(
                    intent["namespace"], intent["name"]
                )
            else:  # unreachable — resolve_intent only emits ALLOWED_ACTIONS
                return {"action": "complete", "reason": "unreachable-action"}
        except ActuatorUnavailable as exc:
            self._publisher.publish_error(
                correlation_id=correlation_id,
                error_code="KOREOPS_AUTOREM_ACTUATOR_UNAVAILABLE",
                message=str(exc),
                context={"intent": intent},
            )
            return {"action": "abandon", "reason": "actuator-unavailable"}
        except Exception as exc:  # noqa: BLE001
            self._audit(
                "KOREOPS.AUTOREMEDIATION.FAILED",
                correlation_id,
                causation_id,
                {"intent": intent, "error": f"{type(exc).__name__}: {exc}"},
                severity="HIGH",
            )
            return {"action": "abandon", "reason": "execution-failed"}

        self._cooldowns[key] = time.time()
        self._audit(
            "KOREOPS.AUTOREMEDIATION.EXECUTED",
            correlation_id,
            causation_id,
            {"intent": intent, "outcome": outcome, "pnr": detail},
        )
        _log(
            correlation_id,
            "INFO",
            "remediation executed",
            action=intent["action"],
            namespace=intent["namespace"],
            name=intent["name"],
        )
        return {"action": "complete", "reason": "executed"}


# ---------------------------------------------------------------------------
# Service Bus receive loop
# ---------------------------------------------------------------------------
def _dependency_gaps(
    publisher: EventPublisher, actuator: Actuator
) -> List[str]:
    gaps = []
    if not publisher.enabled():
        gaps.append("Service Bus not configured (SERVICE_BUS_NAMESPACE_FQDN)")
    else:
        reachable, detail = publisher.verify()
        if not reachable:
            gaps.append(f"Service Bus unreachable: {detail.splitlines()[0][:160]}")
    if not actuator.configured():
        gaps.append("kubernetes client library unavailable")
    else:
        reachable, detail = actuator.verify()
        if not reachable:
            gaps.append(detail.splitlines()[0][:160])
    return gaps


def run(config: Optional[AutoremConfig] = None) -> int:  # pragma: no cover
    _set_ready(False)
    config = config or load_config()
    publisher = EventPublisher(config.service_bus_namespace, source=SERVICE)
    actuator = Actuator(
        config.pnr_status_url, config.pnr_required, config.pnr_cache_s
    )
    worker = AutoremWorker(config, publisher=publisher, actuator=actuator)
    startup = str(uuid.uuid4())

    announced = False
    while True:
        gaps = _dependency_gaps(publisher, actuator)
        if not gaps:
            break
        if not announced:
            _log(
                startup,
                "CRITICAL",
                "worker idle: dependencies not provisioned; consuming nothing",
                unmetRequirements=gaps,
            )
            publisher.publish_error(
                correlation_id=startup,
                error_code="KOREOPS_AUTOREM_IDLE",
                message="auto-remediation worker cannot consume; dependencies unprovisioned",
                context={"unmetRequirements": gaps},
            )
            announced = True
        time.sleep(config.dependency_retry_s)

    _log(
        startup,
        "INFO",
        "worker starting",
        subscriptions=[f"{t}/{s}" for t, s in config.subscriptions],
        armed=config.autorem_armed,
    )

    while True:
        try:
            _consume(config, worker)
        except Exception as exc:  # noqa: BLE001
            _set_ready(False)
            _log(
                startup,
                "HIGH",
                "receive loop failed; returning to dependency wait",
                error=f"{type(exc).__name__}: {exc}",
            )
            publisher.publish_error(
                correlation_id=startup,
                error_code="KOREOPS_AUTOREM_RECEIVE_LOOP_FAILED",
                message=f"{type(exc).__name__}: {exc}",
            )
            time.sleep(config.dependency_retry_s)
            while _dependency_gaps(publisher, actuator):
                time.sleep(config.dependency_retry_s)


def _consume(  # pragma: no cover - live Azure
    config: AutoremConfig, worker: "AutoremWorker"
) -> None:
    from azure.identity import DefaultAzureCredential
    from azure.servicebus import ServiceBusClient

    client = ServiceBusClient(
        config.service_bus_namespace, DefaultAzureCredential()
    )
    with client:
        receivers = [
            (
                topic,
                client.get_subscription_receiver(
                    topic_name=topic,
                    subscription_name=sub,
                    max_wait_time=10,
                ),
            )
            for topic, sub in config.subscriptions
        ]
        try:
            while True:
                idle = True
                for topic, receiver in receivers:
                    messages = receiver.receive_messages(
                        max_message_count=5, max_wait_time=5
                    )
                    _set_ready(True)
                    if not messages:
                        continue
                    idle = False
                    for message in messages:
                        correlation_id = (
                            message.correlation_id or str(uuid.uuid4())
                        )
                        try:
                            event = json.loads(str(message))
                        except (TypeError, ValueError) as exc:
                            receiver.dead_letter_message(
                                message,
                                reason="malformed-json",
                                error_description=str(exc),
                            )
                            continue
                        result = worker.process(
                            event,
                            topic=topic,
                            delivery_count=message.delivery_count or 1,
                            broker_message_id=str(message.message_id or ""),
                        )
                        action = result["action"]
                        # Exactly one settlement per message. No fall-through.
                        if action == "complete":
                            receiver.complete_message(message)
                        elif action == "abandon":
                            receiver.abandon_message(message)
                        else:
                            receiver.dead_letter_message(
                                message,
                                reason=result.get("reason", "unprocessable"),
                                error_description=result.get("detail", "")[:4096],
                            )
                        _log(
                            correlation_id,
                            "INFO",
                            "message settled",
                            topic=topic,
                            action=action,
                            reason=result.get("reason"),
                        )
                if idle:
                    time.sleep(1)
        finally:
            for _, receiver in receivers:
                try:
                    receiver.close()
                except Exception:  # noqa: BLE001
                    pass


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(
        (0 if is_ready() else 1) if sys.argv[1:] == ["--check-ready"] else run()
    )
