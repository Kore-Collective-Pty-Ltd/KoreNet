"""TreasuryClearingService — the wired facade over the clearing core.

Composes the domain registry, policy engine, ledger, UETR service, telemetry,
clearing orchestrator, liquidity service and sweep engine into a single object
that the FastAPI router (and any in-process caller) uses. Also exposes the
high-level flow helpers that guarantee the correct ordering:

    prefund -> (inbound) -> outbound / payroll -> sweep

``build_default_service`` returns a process-wide singleton so the FastAPI app
and background workers share one consistent view of clearing + liquidity.
"""

from __future__ import annotations

import os
import threading
from typing import Dict, List, Optional

from .adapters import BankAdapterRegistry, LedgerReferenceAdapter
from .beneficiary import Beneficiary, BeneficiaryValidator, PostalAddress
from .calendar import OperatingCalendarService
from .clearing import ClearingControlOrchestrator, ClearingInstruction, ClearingState
from .deadletter import RetryReplayEngine
from .domains import AccountDomain, DomainAccount, DomainRegistry, FlowType
from .exceptions import ExceptionWorkbench
from .exposure import ExposureEngine
from .fees import FeeAnalyticsEngine, FeeSchedule
from .forecasting import CashFlowEvent, LiquidityForecastEngine
from .instant import InstantPaymentReadinessEngine
from .instruction_store import build_instruction_store
from .iso20022 import CanonicalEntry, CanonicalPayment, Iso20022Serializer
from .liquidity import IntradayLiquidityPositionService
from .migration import MigrationController, RoutingMode
from .money import Money
from .multiparty import Allocation, MultiPartyWorkflow
from .payout import BatchPayoutPipeline, PayoutRequest
from .policy import TreasuryPolicy, TreasuryPolicyEngine
from .queue import QueueEntry, SettlementQueueEngine
from .queue_store import build_queue_store
from .reconciliation import MultiLayerReconciliationEngine
from .routing import RailDecisionEngine, Urgency
from .securities import (
    InstrumentPositionService,
    MaturityLadderService,
    SecuritiesForecastBridge,
    SecuritiesInventoryRegistry,
)
from .store import LedgerStore
from .store_sql import build_ledger_store
from .stress import StressScenario, StressTestEngine
from .sweep import EndOfDaySweepEngine, SweepPlan
from .telemetry import TelemetryEmitter, build_error_bus_sink
from .uetr import UetrService


class TreasuryClearingService:
    def __init__(self, policy: Optional[TreasuryPolicy] = None) -> None:
        self.registry = DomainRegistry()
        self.ledger = build_ledger_store()
        self.uetr = UetrService()
        self.telemetry = TelemetryEmitter(error_sink=build_error_bus_sink())
        self.policy_engine = TreasuryPolicyEngine(self.registry, policy)
        self.clearing = ClearingControlOrchestrator(
            self.registry,
            self.policy_engine,
            self.ledger,
            self.uetr,
            self.telemetry,
            store=build_instruction_store(),
        )
        self.liquidity = IntradayLiquidityPositionService(self.registry, self.ledger)
        self.sweep = EndOfDaySweepEngine(
            self.registry, self.ledger, self.clearing, self.telemetry
        )
        # Tier 2 — cutoff/calendar (#22), rail decisioning (#17), settlement queue (#9)
        self.calendar = OperatingCalendarService()
        self.routing = RailDecisionEngine(self.calendar)
        self.settlement_queue = SettlementQueueEngine(
            self.clearing,
            self.calendar,
            self.telemetry,
            store=build_queue_store(),
        )
        # Tier 3 — ISO 20022 canonical (#6), five-layer recon (#13), exception workbench (#14)
        self.iso20022 = Iso20022Serializer()
        self.reconciliation = MultiLayerReconciliationEngine(
            self.registry, self.ledger, self.clearing, self.uetr, self.telemetry
        )
        self.workbench = ExceptionWorkbench(
            self.clearing, self.settlement_queue, self.telemetry
        )
        # Tier 4 — forecasting (#15), stress (#16), dead-letter/retry/replay (#27)
        self.forecaster = LiquidityForecastEngine(self.liquidity)
        self.stress = StressTestEngine(self.forecaster)
        self.deadletter = RetryReplayEngine(self.telemetry)
        # Tier 5 — exposure (#20), fee analytics (#21), migration/rollback (#28)
        self.exposure = ExposureEngine(self.registry, self.clearing)
        self.fees = FeeAnalyticsEngine(self.clearing, self.routing)
        self.migration = MigrationController(self.policy_engine, self.telemetry)
        # Tier 6 — beneficiary validation (#7), payout pipeline (#11), multi-party (#12)
        self.beneficiary_validator = BeneficiaryValidator()
        self.payout_pipeline = BatchPayoutPipeline(self)
        self.multiparty = MultiPartyWorkflow(self)
        # #18 — instant payments readiness
        self.instant_readiness = InstantPaymentReadinessEngine(
            self.routing, self.calendar, self.ledger
        )
        # #5 — bank connectivity adapter layer (reference adapter for dev/test;
        # production registers live adapters via Key Vault creds into this registry).
        self.bank_adapters = BankAdapterRegistry()
        self.bank_adapters.register(LedgerReferenceAdapter(self))
        # #5 (live) — opt-in: register real bank connectors that authenticate with
        # env-injected Key Vault creds. Off by default; each bank goes live only
        # when its credentials are provisioned (unconfigured banks are skipped).
        if os.environ.get("KORENET_TREASURY_LIVE_BANK_ADAPTERS", "").strip() in (
            "1",
            "true",
            "TRUE",
        ):
            try:
                from .live_bank_adapters import wire_live_bank_adapters

                wire_live_bank_adapters(self.bank_adapters, strict=False)
            except Exception:  # never let bank wiring break service construction
                pass
        # Tier 7 — securities overlay (#67-#71): bonds / NCDs / T-bills surfaced as
        # treasury liquidity, collateral and forecast inputs. Read/decision-support
        # only — never moves cash or posts to the ledger.
        self.securities = SecuritiesInventoryRegistry()
        self.securities_positions = InstrumentPositionService(self.securities)
        self.maturity_ladder = MaturityLadderService(self.securities)
        self.securities_forecast_bridge = SecuritiesForecastBridge(self.securities)

    # ── topology ────────────────────────────────────────────────────────
    def register_account(self, account: DomainAccount) -> DomainAccount:
        return self.registry.register(account)

    def register_topology(self, accounts: List[DomainAccount]) -> None:
        self.registry.register_topology(accounts)

    # ── high-level flows (each fully governed through Clearing) ─────────
    def run_flow(
        self,
        *,
        flow_type: FlowType,
        source_id: str,
        dest_id: str,
        amount: Money,
        uetr: Optional[str] = None,
        correlation_id: Optional[str] = None,
        corridor: str = "",
        rail: str = "",
    ) -> ClearingInstruction:
        inst = self.clearing.receive(
            flow_type=flow_type,
            source_id=source_id,
            dest_id=dest_id,
            amount=amount,
            uetr=uetr,
            correlation_id=correlation_id,
            corridor=corridor,
            rail=rail,
        )
        self.clearing.process(inst.clearing_id)
        return self.clearing.get(inst.clearing_id)

    def prefund(
        self,
        *,
        treasury_core_id: str,
        operational_id: str,
        amount: Money,
        correlation_id: Optional[str] = None,
    ) -> ClearingInstruction:
        return self.run_flow(
            flow_type=FlowType.PREFUND,
            source_id=treasury_core_id,
            dest_id=operational_id,
            amount=amount,
            correlation_id=correlation_id,
            rail="INTERNAL_PREFUND",
        )

    def inbound(
        self,
        *,
        external_ref: str,
        switch_id: str,
        amount: Money,
        uetr: Optional[str] = None,
        correlation_id: Optional[str] = None,
        corridor: str = "",
        rail: str = "",
    ) -> ClearingInstruction:
        return self.run_flow(
            flow_type=FlowType.INBOUND,
            source_id=external_ref,
            dest_id=switch_id,
            amount=amount,
            uetr=uetr,
            correlation_id=correlation_id,
            corridor=corridor,
            rail=rail,
        )

    def outbound(
        self,
        *,
        settlement_id: str,
        external_ref: str,
        amount: Money,
        uetr: Optional[str] = None,
        correlation_id: Optional[str] = None,
        corridor: str = "",
        rail: str = "",
    ) -> ClearingInstruction:
        return self.run_flow(
            flow_type=FlowType.OUTBOUND,
            source_id=settlement_id,
            dest_id=external_ref,
            amount=amount,
            uetr=uetr,
            correlation_id=correlation_id,
            corridor=corridor,
            rail=rail,
        )

    def payroll(
        self,
        *,
        payroll_id: str,
        external_ref: str,
        amount: Money,
        uetr: Optional[str] = None,
        correlation_id: Optional[str] = None,
    ) -> ClearingInstruction:
        return self.run_flow(
            flow_type=FlowType.PAYROLL,
            source_id=payroll_id,
            dest_id=external_ref,
            amount=amount,
            uetr=uetr,
            correlation_id=correlation_id,
            rail="PAYROLL",
        )

    # ── Tier 2: rail decisioning (#17) + queued release (#9) ───────────
    def decide_rail(
        self,
        *,
        amount: Money,
        corridor: str = "",
        urgency: Optional[Urgency] = None,
        beneficiary_instant_capable: bool = True,
    ) -> dict:
        decision = self.routing.decide(
            amount=amount,
            corridor=corridor,
            urgency=urgency or Urgency.NORMAL,
            beneficiary_instant_capable=beneficiary_instant_capable,
        )
        return decision.to_dict()

    def submit_for_settlement(
        self,
        *,
        flow_type: FlowType,
        source_id: str,
        dest_id: str,
        amount: Money,
        rail: Optional[str] = None,
        urgency: Optional[Urgency] = None,
        corridor: str = "",
        uetr: Optional[str] = None,
        correlation_id: Optional[str] = None,
        beneficiary_instant_capable: bool = True,
    ) -> dict:
        """Receive -> validate -> clear -> (auto-route) -> enqueue for governed release.

        Does NOT settle; settlement happens on ``release`` / ``release_ready`` when
        the chosen rail's window is open. The no-bypass gate still guards settle.
        """
        urgency = urgency or Urgency.NORMAL
        if rail is None:
            decision = self.routing.decide(
                amount=amount,
                corridor=corridor,
                urgency=urgency,
                beneficiary_instant_capable=beneficiary_instant_capable,
            )
            rail = decision.selected
        inst = self.clearing.receive(
            flow_type=flow_type,
            source_id=source_id,
            dest_id=dest_id,
            amount=amount,
            uetr=uetr,
            correlation_id=correlation_id,
            corridor=corridor,
            rail=rail or "",
        )
        self.clearing.validate(inst.clearing_id)
        self.clearing.clear(inst.clearing_id)
        entry = self.settlement_queue.enqueue(
            inst.clearing_id, rail=rail or "", urgency=urgency
        )
        return {
            "instruction": self.clearing.get(inst.clearing_id).to_dict(),
            "queue_entry": entry.to_dict(),
        }

    def release_ready(self, *, limit: Optional[int] = None) -> List[dict]:
        return [e.to_dict() for e in self.settlement_queue.release_ready(limit=limit)]

    # ── Tier 3: reconciliation (#13) + exception workbench (#14) ───────
    def run_multilayer_reconciliation(
        self,
        *,
        bank_entries: Optional[List[CanonicalEntry]] = None,
        vault_balances: Optional[Dict[str, Money]] = None,
    ) -> dict:
        return self.reconciliation.reconcile(
            bank_entries=bank_entries, vault_balances=vault_balances
        ).to_dict()

    def list_exceptions(self, *, include_resolved: bool = False) -> List[dict]:
        return [
            i.to_dict()
            for i in self.workbench.list_open(include_resolved=include_resolved)
        ]

    # ── Tier 4: forecasting (#15) + stress (#16) ───────────────────────
    def schedule_cash_flow(self, event: CashFlowEvent) -> CashFlowEvent:
        return self.forecaster.schedule(event)

    def forecast_liquidity(
        self,
        *,
        currency: str,
        horizon_days: int = 14,
        today=None,
        buffer: Optional[Money] = None,
    ) -> dict:
        return self.forecaster.forecast(
            currency=currency, horizon_days=horizon_days, today=today, buffer=buffer
        ).to_dict()

    def run_stress(
        self,
        scenario: StressScenario,
        *,
        currency: str,
        horizon_days: int = 14,
        today=None,
        buffer: Optional[Money] = None,
    ) -> dict:
        return self.stress.run(
            scenario,
            currency=currency,
            horizon_days=horizon_days,
            today=today,
            buffer=buffer,
        ).to_dict()

    # ── Tier 5: exposure (#20) + fee analytics (#21) + migration (#28) ─
    def exposure_snapshot(self) -> dict:
        return self.exposure.snapshot()

    def fee_analytics(self) -> dict:
        return self.fees.analytics()

    def migration_status(self) -> dict:
        return self.migration.status()

    def evaluate_rollback(self) -> dict:
        kpis = self.validation_kpis()
        recon = self.run_multilayer_reconciliation()
        recon_summary = {"overall": recon["overall"]}
        recommendations = self.migration.evaluate_rollback_triggers(
            kpis=kpis, reconciliation=recon_summary
        )
        return {"recommendations": recommendations, "reconciliation": recon["overall"]}

    # ── Tier 6: beneficiary validation (#7) + batch payout (#11) ───────
    def validate_beneficiary(self, beneficiary: Beneficiary) -> dict:
        return self.beneficiary_validator.validate(beneficiary).to_dict()

    def submit_payout_batch(
        self, requests: List[PayoutRequest], *, correlation_id: Optional[str] = None
    ) -> dict:
        return self.payout_pipeline.submit_batch(
            requests, correlation_id=correlation_id
        ).to_dict()

    def assess_instant_readiness(
        self,
        *,
        amount: Money,
        source_id: str,
        corridor: str = "",
        beneficiary_instant_capable: bool = True,
        approved: bool = False,
    ) -> dict:
        return self.instant_readiness.assess(
            amount=amount,
            source_id=source_id,
            corridor=corridor,
            beneficiary_instant_capable=beneficiary_instant_capable,
            approved=approved,
        ).to_dict()

    # ── views ───────────────────────────────────────────────────────────
    def liquidity_snapshot(self) -> dict:
        return self.liquidity.snapshot()

    def clearing_reconciliation(self) -> dict:
        nets = self.clearing.clearing_net_balances()
        return {
            "clearing_accounts": {aid: bal.to_dict() for aid, bal in nets.items()},
            "all_zero": all(bal.is_zero for bal in nets.values()),
        }

    def concentration_breaches(self) -> Dict[str, dict]:
        return self.policy_engine.concentration_breaches(self.ledger.all_balances())

    def validation_kpis(self) -> dict:
        """Enhancement #29 seed — operational KPIs for the validation dashboard."""
        recon = self.clearing_reconciliation()
        instructions = self.clearing.list_instructions()
        by_state: Dict[str, int] = {}
        for inst in instructions:
            by_state[inst.state.value] = by_state.get(inst.state.value, 0) + 1
        residual_zba = self.sweep.verify_zba()
        currencies = {b.currency for b in self.ledger.all_balances().values()}
        concentration = {
            c: self.liquidity.treasury_core_concentration_ratio(c)
            for c in sorted(currencies)
        }
        return {
            "clearing_zero_compliance": recon["all_zero"],
            "instructions_by_state": by_state,
            "orphan_or_held": by_state.get(ClearingState.HELD.value, 0)
            + by_state.get(ClearingState.REJECTED.value, 0),
            "zba_residual_accounts": residual_zba,
            "treasury_core_concentration_ratio": concentration,
            "concentration_breaches": self.concentration_breaches(),
            "settlement_queue": self.settlement_queue.snapshot()["by_status"],
            "settlement_queue_depth": self.settlement_queue.snapshot()["depth"],
            "cutoff_status": self.calendar.status(),
            "exceptions": self.workbench.summary(),
            "reconciliation": self.run_multilayer_reconciliation()["overall"],
        }


# ── process-wide singleton ──────────────────────────────────────────────
_singleton_lock = threading.Lock()
_singleton: Optional[TreasuryClearingService] = None


def build_default_service() -> TreasuryClearingService:
    global _singleton
    with _singleton_lock:
        if _singleton is None:
            _singleton = TreasuryClearingService()
            _seed_default_topology(_singleton)
        return _singleton


def _seed_default_topology(service: TreasuryClearingService) -> None:
    """Register a canonical single-currency (ZAR) target topology.

    This mirrors the KoreNet target operating model so the service is usable out
    of the box; production deployments override via ``register_topology``.
    """
    ccy = "ZAR"
    service.register_topology(
        [
            DomainAccount(
                "TREASURY_CORE_ZAR",
                AccountDomain.TREASURY_CORE,
                ccy,
                display_name="Treasury Core (concentration)",
                sweep_target=True,
            ),
            DomainAccount(
                "CLEARING_ZAR",
                AccountDomain.CLEARING,
                ccy,
                display_name="Clearing Control",
            ),
            DomainAccount(
                "SWITCH_INFLOW_ZAR",
                AccountDomain.SWITCH_INFLOW,
                ccy,
                display_name="Switch / Collection",
            ),
            DomainAccount(
                "SETTLEMENT_OUT_ZAR",
                AccountDomain.SETTLEMENT_OUT,
                ccy,
                display_name="Settlement / Payout",
            ),
            DomainAccount(
                "PAYROLL_ZAR",
                AccountDomain.PAYROLL,
                ccy,
                display_name="Payroll (ring-fenced)",
            ),
            DomainAccount(
                "CORPORATE_OPS_ZAR",
                AccountDomain.CORPORATE_OPS,
                ccy,
                display_name="Corporate Ops",
            ),
        ]
    )
