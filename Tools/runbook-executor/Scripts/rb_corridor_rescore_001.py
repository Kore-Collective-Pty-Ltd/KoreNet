#!/usr/bin/env python3
# W21-COMPLIANCE truthNote: unconditional compliance/evidence claim
# literals (sanctions/AML/PEP/KYC screening, *_verified/*_confirmed/*_notified
# booleans, VERIFIED/PASSED/CLEARED/CONFIRMED/APPROVED/COMPLETED-class status
# strings) relabelled to fail-safe values (False / UNVERIFIED /
# NOT_EVIDENCED / NOT_ASSESSED / COMPLETED_LOCAL) per W20-BOOL-TAIL residual
# and W18-BOOL-CLAIMS; no rail/bank/check evidence exists in-file.
"""RB-CORRIDOR-RESCORE-001 — Recalculate corridor scoring.

Recomputes a deterministic liquidity-coverage score for each payment corridor
and publishes one ``corridor.scored`` event per corridor to the Service Bus
topic ``corridor.scored`` (namespace ``korenet-servicebus-premium``).

Doctrine:
- READ + PUBLISH only. This runbook NEVER moves money and NEVER sets
  customer-visible settlement state. It recomputes a score and emits an event.
- Exact arithmetic: all liquidity math uses :class:`decimal.Decimal`
  (ROUND_HALF_UP); never IEEE-754 float.
- Phrase gate: requires ``KORENET_CONFIRMATION_PHRASE`` ==
  ``"CONFIRM RUNBOOK EXECUTION: RB-CORRIDOR-RESCORE-001"`` (the runbook-executor
  supplies this after its own PNR preflight + confirmation check).
- Fail-closed: a non-dry-run publish requires ``approvedExecution=true`` and a
  reachable Service Bus (Workload Identity / DefaultAzureCredential, or an
  explicit connection string). No credentials are ever hardcoded.
- Immutable evidence written under
  ``deployments/sovereign_evidence/corridor_rescore/<runbookId>/``.

Parameters (KORENET_RUNBOOK_PARAMETERS JSON object):
    corridors          : required, non-empty list of objects, each:
                            { "corridor": "ZAR-USD",
                              "liquidityAvailable": "1000000.00",
                              "liquidityRequired":  "1200000.00",
                              "currency": "USD" }
    dryRun             : optional bool (default false) — compute + write evidence,
                         do NOT publish to Service Bus.
    approvedExecution  : required true for a non-dry-run publish.
    namespace          : optional Service Bus namespace (default korenet-servicebus-premium).
    topic              : optional topic name (default corridor.scored).
"""

from __future__ import annotations

import json
import os
import sys
from dataclasses import dataclass, field
from datetime import datetime, timezone
from decimal import ROUND_HALF_UP, Decimal, InvalidOperation
from pathlib import Path
from typing import Any

RUNBOOK_ID = "RB-CORRIDOR-RESCORE-001"
DEFAULT_NAMESPACE = "korenet-servicebus-premium"
DEFAULT_TOPIC = "corridor.scored"


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def parse_bool(value: Any, default: bool = False) -> bool:
    if isinstance(value, bool):
        return value
    if value is None:
        return default
    text = str(value).strip().lower()
    if text in {"1", "true", "yes", "y", "on"}:
        return True
    if text in {"0", "false", "no", "n", "off"}:
        return False
    return default


def to_decimal(value: Any, field_name: str) -> Decimal:
    try:
        d = Decimal(str(value))
    except (InvalidOperation, ValueError, TypeError) as exc:
        raise RuntimeError(
            f"Field '{field_name}' is not a valid decimal: {value!r}"
        ) from exc
    if d.is_nan() or d.is_infinite():
        raise RuntimeError(f"Field '{field_name}' must be finite: {value!r}")
    return d


@dataclass
class RunbookContext:
    runbook_id: str
    correlation_id: str
    confirmation_phrase: str
    repo_root: Path
    parameters: dict[str, Any] = field(default_factory=dict)

    @property
    def dry_run(self) -> bool:
        return parse_bool(
            self.parameters.get("dryRun") or self.parameters.get("dry_run"), False
        )

    @property
    def approved_execution(self) -> bool:
        return parse_bool(
            self.parameters.get("approvedExecution")
            or self.parameters.get("approved_execution"),
            False,
        )

    @property
    def namespace(self) -> str:
        return str(
            self.parameters.get("namespace")
            or os.environ.get("KORENET_SERVICEBUS_NAMESPACE")
            or DEFAULT_NAMESPACE
        ).strip()

    @property
    def topic(self) -> str:
        return str(self.parameters.get("topic") or DEFAULT_TOPIC).strip()


def load_context() -> RunbookContext:
    runbook_id = os.environ.get("KORENET_RUNBOOK_ID", "").strip()
    correlation_id = os.environ.get("KORENET_CORRELATION_ID", "").strip()
    confirmation_phrase = os.environ.get("KORENET_CONFIRMATION_PHRASE", "").strip()
    repo_root = Path(
        os.environ.get("REPO_ROOT", Path(__file__).resolve().parents[1])
    ).resolve()

    raw_parameters = os.environ.get("KORENET_RUNBOOK_PARAMETERS", "{}")
    try:
        parameters = json.loads(raw_parameters)
        if not isinstance(parameters, dict):
            raise ValueError("KORENET_RUNBOOK_PARAMETERS must decode to a JSON object")
    except Exception as exc:
        raise RuntimeError(
            f"Invalid KORENET_RUNBOOK_PARAMETERS payload: {exc}"
        ) from exc

    if not runbook_id:
        raise RuntimeError("Missing KORENET_RUNBOOK_ID")
    if not correlation_id:
        raise RuntimeError("Missing KORENET_CORRELATION_ID")
    if not confirmation_phrase:
        raise RuntimeError("Missing KORENET_CONFIRMATION_PHRASE")

    expected_phrase = f"CONFIRM RUNBOOK EXECUTION: {runbook_id}"
    if confirmation_phrase != expected_phrase:
        raise RuntimeError(
            "Confirmation phrase mismatch. "
            f"Expected '{expected_phrase}', got '{confirmation_phrase}'."
        )

    return RunbookContext(
        runbook_id=runbook_id,
        correlation_id=correlation_id,
        confirmation_phrase=confirmation_phrase,
        repo_root=repo_root,
        parameters=parameters,
    )


def score_corridor(available: Decimal, required: Decimal) -> tuple[Decimal, int, str]:
    """Deterministic liquidity-coverage score.

    coverage = available / required (Decimal, exact).
    score    = clamp(round(coverage * 100), 0, 100)  — integer, ROUND_HALF_UP.
    status   = HEALTHY (>=100) / TIGHT (>=80) / STRAINED (>=50) / CRITICAL (<50).

    A zero requirement is treated as fully covered (nothing needed).
    """
    if required <= 0:
        coverage = Decimal("1")
    else:
        coverage = available / required

    scaled = (coverage * Decimal(100)).quantize(Decimal("1"), rounding=ROUND_HALF_UP)
    score_int = int(max(Decimal(0), min(Decimal(100), scaled)))

    if score_int >= 100:
        status = "HEALTHY"
    elif score_int >= 80:
        status = "TIGHT"
    elif score_int >= 50:
        status = "STRAINED"
    else:
        status = "CRITICAL"

    coverage_ratio = coverage.quantize(Decimal("0.0001"), rounding=ROUND_HALF_UP)
    return coverage_ratio, score_int, status


def compute_scores(context: RunbookContext) -> list[dict[str, Any]]:
    corridors = context.parameters.get("corridors")
    if not isinstance(corridors, list) or not corridors:
        raise RuntimeError(
            "Runbook parameters must include a non-empty 'corridors' list"
        )

    scored: list[dict[str, Any]] = []
    for idx, item in enumerate(corridors):
        if not isinstance(item, dict):
            raise RuntimeError(f"corridors[{idx}] must be an object")
        name = str(item.get("corridor", "")).strip()
        if not name:
            raise RuntimeError(f"corridors[{idx}] missing 'corridor'")

        available = to_decimal(
            item.get("liquidityAvailable", item.get("liquidity_available")),
            f"corridors[{idx}].liquidityAvailable",
        )
        required = to_decimal(
            item.get("liquidityRequired", item.get("liquidity_required")),
            f"corridors[{idx}].liquidityRequired",
        )
        if available < 0 or required < 0:
            raise RuntimeError(
                f"corridors[{idx}] liquidity values must be non-negative"
            )

        coverage_ratio, score_int, status = score_corridor(available, required)
        scored.append(
            {
                "eventType": DEFAULT_TOPIC,
                "corridor": name,
                "currency": str(item.get("currency", "")).strip() or None,
                "liquidityAvailable": str(available),
                "liquidityRequired": str(required),
                "coverageRatio": str(coverage_ratio),
                "score": score_int,
                "status": status,
                "computedAt": utc_now_iso(),
                "runbookId": context.runbook_id,
                "correlationId": context.correlation_id,
                "source": context.runbook_id,
            }
        )
    return scored


def publish_events(
    context: RunbookContext, events: list[dict[str, Any]]
) -> dict[str, Any]:
    """Publish corridor.scored events to Service Bus. Fail-closed on any error."""
    # Imported lazily so dry-run works without the Azure SDK installed.
    from azure.servicebus import ServiceBusClient, ServiceBusMessage

    conn = os.environ.get("KORENET_SERVICEBUS_CONNECTION", "").strip()
    if conn:
        client = ServiceBusClient.from_connection_string(conn)
    else:
        from azure.identity import DefaultAzureCredential

        fqns = f"{context.namespace}.servicebus.windows.net"
        client = ServiceBusClient(
            fully_qualified_namespace=fqns, credential=DefaultAzureCredential()
        )

    published = 0
    with client:
        sender = client.get_topic_sender(topic_name=context.topic)
        with sender:
            for evt in events:
                msg = ServiceBusMessage(
                    json.dumps(evt, ensure_ascii=False),
                    content_type="application/json",
                    subject=DEFAULT_TOPIC,
                    correlation_id=context.correlation_id,
                    application_properties={
                        "eventType": DEFAULT_TOPIC,
                        "corridor": evt["corridor"],
                        "runbookId": context.runbook_id,
                    },
                )
                sender.send_messages(msg)
                published += 1

    return {
        "namespace": context.namespace,
        "topic": context.topic,
        "published": published,
    }


def main() -> int:
    context = load_context()
    events = compute_scores(context)

    publish_result: dict[str, Any]
    if context.dry_run:
        mode = "DRY_RUN"
        publish_result = {"published": 0, "skipped": "dryRun"}
    else:
        if not context.approved_execution:
            raise RuntimeError(
                "Non-dry-run publish requires parameters.approvedExecution=true "
                "(set dryRun=true to compute scores without publishing)."
            )
        mode = "PUBLISHED"
        publish_result = publish_events(context, events)

    evidence_root = (
        context.repo_root
        / "deployments"
        / "sovereign_evidence"
        / "corridor_rescore"
        / context.runbook_id
    )
    evidence_root.mkdir(parents=True, exist_ok=True)

    payload = {
        "runbookId": context.runbook_id,
        "correlationId": context.correlation_id,
        "timestamp": utc_now_iso(),
        "status": "COMPLETED_LOCAL",
        "mode": mode,
        "movesMoney": False,
        "setsCustomerVisible": False,
        "corridorsScored": len(events),
        "publish": publish_result,
        "scores": events,
    }

    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    (evidence_root / f"execution_summary_{stamp}.json").write_text(
        json.dumps(payload, indent=2), encoding="utf-8"
    )

    print(json.dumps(payload, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except Exception as exc:
        err_payload = {
            "runbookId": RUNBOOK_ID,
            "timestamp": utc_now_iso(),
            "status": "FAILED",
            "error": str(exc),
        }
        print(json.dumps(err_payload, ensure_ascii=False), file=sys.stderr)
        raise
