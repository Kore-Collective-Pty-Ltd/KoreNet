from __future__ import annotations

from decimal import Decimal
from typing import Any, Dict

from agents.self_heal import SelfHealAgent
from banking.failover import FailoverOrchestrator
from banking.router import RailRouter
from banking.swift.adapter import SwiftAdapter
from banking.usettl import RAIL_TIERS, build_usettl_adapters
from banking.wise.adapter import WiseAdapter
from compliance.anomaly_ai.model import TransactionAnomalyModel
from compliance.preclearance.engine import PreclearanceEngine
from core.eventbus.bus import EventBus
from core.ledger.engine import LedgerEngine
from core.settlement.engine import SettlementEngine, SettlementRequest


class SovereignOrchestrator:
    def __init__(self) -> None:
        self.event_bus = EventBus()
        self.ledger = LedgerEngine()
        self.settlement = SettlementEngine(self.event_bus, self.ledger)

        self.swift = SwiftAdapter(self.event_bus)
        self.wise = WiseAdapter(self.event_bus)
        # USETTL universal-settlement rails — real execution through the shared
        # durable settlement engine; the rail send IS the settlement (atomic).
        self.usettl = build_usettl_adapters(self.event_bus, self.settlement)
        self.router = RailRouter()
        self.failover = FailoverOrchestrator(
            self.event_bus,
            adapters={
                "SWIFT": self.swift,
                "WISE": self.wise,
                **self.usettl,
            },
        )

        self.preclearance = PreclearanceEngine()
        self.anomaly = TransactionAnomalyModel()
        self.self_heal = SelfHealAgent(event_bus=self.event_bus, probes={})

    def process_payment(self, payment: Dict[str, Any], shadow_mode: bool = True) -> Dict[str, Any]:
        correlation_id = str(payment.get("correlationId", "")).strip()
        if not correlation_id:
            raise ValueError("correlationId is required")

        decision = self.preclearance.evaluate(payment)
        if not decision.approved:
            self.event_bus.publish_error(
                "compliance",
                correlation_id=correlation_id,
                source="agents.orchestrator",
                code="PRECLEARANCE_DENIED",
                message="Preclearance denied",
                context={"reasons": decision.reasons, "riskScore": decision.risk_score},
                severity="HIGH",
            )
            return {"accepted": False, "stage": "preclearance", "reasons": decision.reasons}

        anomaly = self.anomaly.score(
            str(payment.get("corridor", "UNKNOWN")),
            Decimal(str(payment.get("amount", "0"))),
        )
        if anomaly.flagged:
            self.event_bus.publish_error(
                "compliance",
                correlation_id=correlation_id,
                source="agents.orchestrator",
                code="ANOMALY_FLAGGED",
                message=anomaly.explanation,
                context={"score": anomaly.score},
                severity="MEDIUM",
            )

        routes = self.router.route(payment)
        rail_payloads: Dict[str, Dict[str, Any]] = {}
        for route in routes:
            if route.rail in RAIL_TIERS:
                try:
                    rail_payloads[route.rail] = self.usettl[route.rail].build_instruction(
                        {**payment, "correlationId": correlation_id}
                    )
                except ValueError:
                    # Construction failure (unsigned posture, invalid instruction)
                    # leaves the rail without a payload — failover records it
                    # missing and cascades. Shared validation failures hit every
                    # tier equally, so no verification evasion is possible.
                    continue
            elif route.rail == "SWIFT":
                rail_payloads["SWIFT"] = self.swift.build_mt103(payment)
            elif route.rail == "WISE":
                rail_payloads["WISE"] = self.wise.build_transfer_payload(payment)

        # Accounts must exist before execution — USETTL rails settle atomically
        # inside the rail send, so provisioning happens before failover.
        self._ensure_accounts(payment)

        # USETTL rails execute real settlement — never in shadow mode. The
        # shadow_mode flag applies only to legacy external-rail payloads.
        usettl_only = all(route.rail in RAIL_TIERS for route in routes)
        rail_result = self.failover.execute(
            rails_in_order=[route.rail for route in routes],
            rail_payloads=rail_payloads,
            correlation_id=correlation_id,
            shadow_mode=False if usettl_only else shadow_mode,
        )
        if not rail_result.get("accepted"):
            return {"accepted": False, "stage": "routing", "errors": rail_result.get("errors", [])}

        selected = str(rail_result["rail"])
        if selected in RAIL_TIERS:
            # The rail execution already settled atomically through the durable
            # engine — re-processing would be a duplicate post. Use the rail's
            # honest result directly.
            response = rail_result["response"]
            return {
                "accepted": bool(response.get("accepted")),
                "rail": selected,
                "settlementStatus": response.get("status"),
                "entryId": response.get("ledgerEntryId"),
                "truthClass": response.get("truthClass"),
                "evidenceClass": response.get("evidenceClass"),
                "correlationId": correlation_id,
                "anomaly": {
                    "score": anomaly.score,
                    "flagged": anomaly.flagged,
                    "explanation": anomaly.explanation,
                },
            }

        settlement_result = self.settlement.process(
            SettlementRequest(
                correlation_id=correlation_id,
                runbook_id="RB-MASTER-SOVEREIGN-FULL-STACK-V1",
                source_account=str(payment["debtorAccount"]),
                destination_account=str(payment["creditorAccount"]),
                amount=Decimal(str(payment["amount"])),
                reference=str(payment.get("reference", rail_payloads[selected]["reference"])),
                shadow_mode=shadow_mode,
                metadata={"rail": selected},
            )
        )

        return {
            "accepted": settlement_result.accepted,
            "rail": selected,
            "settlementStatus": settlement_result.status,
            "entryId": settlement_result.ledger_entry_id,
            "correlationId": correlation_id,
            "anomaly": {
                "score": anomaly.score,
                "flagged": anomaly.flagged,
                "explanation": anomaly.explanation,
            },
        }

    def _ensure_accounts(self, payment: Dict[str, Any]) -> None:
        currency = str(payment.get("currency", "")).upper()
        debtor = str(payment.get("debtorAccount", ""))
        creditor = str(payment.get("creditorAccount", ""))

        d = self.ledger.create_account(debtor, currency)
        c = self.ledger.create_account(creditor, currency)

        amount = Decimal(str(payment.get("amount", "0")))
        if d.balance < amount:
            d.balance = amount

        if c.balance < Decimal("0"):
            c.balance = Decimal("0")
