from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal
from typing import Dict, Optional
import uuid

from core.eventbus.bus import EventBus
from core.ledger.engine import LedgerEngine, LedgerEntry


@dataclass
class SettlementRequest:
    correlation_id: str
    runbook_id: str
    source_account: str
    destination_account: str
    amount: Decimal
    reference: str
    shadow_mode: bool = True
    metadata: Optional[Dict[str, str]] = None


@dataclass
class SettlementResult:
    accepted: bool
    status: str
    reference: str
    correlation_id: str
    ledger_entry_id: Optional[str] = None
    reason: Optional[str] = None


class SettlementEngine:
    def __init__(self, event_bus: EventBus, ledger: LedgerEngine) -> None:
        self._event_bus = event_bus
        self._ledger = ledger

    def process(self, request: SettlementRequest) -> SettlementResult:
        try:
            if request.amount <= 0:
                raise ValueError("Settlement amount must be greater than zero")

            if request.source_account == request.destination_account:
                raise ValueError("Source and destination account cannot be the same")

            self._event_bus.publish(
                "korenet-ops-events",
                {
                    "correlationId": request.correlation_id,
                    "runbookId": request.runbook_id,
                    "stage": "settlement.precheck",
                    "status": "PASSED",
                    "timestampUtc": _utc(),
                    "payload": {
                        "reference": request.reference,
                        "shadowMode": request.shadow_mode,
                    },
                },
            )

            entry: LedgerEntry = self._ledger.post_double_entry(
                correlation_id=request.correlation_id,
                reference=request.reference,
                debit_account=request.source_account,
                credit_account=request.destination_account,
                amount=request.amount,
                idempotency_key=f"settlement:{request.reference}:{request.correlation_id}",
                metadata=request.metadata,
            )

            self._event_bus.publish(
                "korenet-settlement-events",
                {
                    "correlationId": request.correlation_id,
                    "runbookId": request.runbook_id,
                    "stage": "settlement.post",
                    "status": "SHADOW_SETTLED" if request.shadow_mode else "SETTLED",
                    "timestampUtc": _utc(),
                    "payload": {
                        "reference": request.reference,
                        "entryId": entry.entry_id,
                        "amount": str(entry.amount),
                        "currency": entry.currency,
                        "shadowMode": request.shadow_mode,
                    },
                },
            )

            return SettlementResult(
                accepted=True,
                status="SHADOW_SETTLED" if request.shadow_mode else "SETTLED",
                reference=request.reference,
                correlation_id=request.correlation_id,
                ledger_entry_id=entry.entry_id,
            )
        except Exception as exc:
            self._event_bus.publish_error(
                "settlement",
                correlation_id=request.correlation_id,
                source="core.settlement.engine",
                code="SETTLEMENT_REJECTED",
                message=str(exc),
                context={"reference": request.reference},
                severity="HIGH",
            )
            return SettlementResult(
                accepted=False,
                status="REJECTED",
                reference=request.reference,
                correlation_id=request.correlation_id,
                reason=str(exc),
            )


def _utc() -> str:
    from datetime import datetime, timezone

    return datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")
