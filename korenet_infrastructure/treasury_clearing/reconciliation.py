"""Enhancement #13 — Multi-Layer (Five-Layer) Reconciliation Engine.

Reconciles the treasury clearing core across five layers and emits a PASS/FAIL
report per layer plus an overall verdict (aligned with the Q.U.E.S.T. diagnostics
doctrine):

    1. BANK vs SETTLEMENT   external statement entries (camt.053) ↔ POSTED flows
    2. SETTLEMENT vs LEDGER POSTED flows ↔ booked sub-ledger movements (net 0/clr)
    3. LEDGER INTEGRITY     stored balances ↔ recomputed-from-movements + clr=0
    4. VAULT                Treasury-Core balance ↔ injected vault balance (opt.)
    5. INFRASTRUCTURE/AUDIT every POSTED flow has CLEARED/SETTLED/POSTED audit hops

Fail closed: any break makes the layer FAIL and the overall report FAIL.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Dict, List, Optional

from .clearing import ClearingControlOrchestrator, ClearingState
from .domains import AccountDomain, DomainRegistry, FlowType
from .iso20022 import CanonicalEntry
from .money import Money
from .store import LedgerStore
from .telemetry import TelemetryEmitter
from .uetr import UetrService

_EXTERNAL_FACING = {FlowType.INBOUND, FlowType.OUTBOUND, FlowType.PAYROLL}


@dataclass
class ReconLayerResult:
    layer: str
    status: str                 # "PASS" | "FAIL" | "SKIPPED"
    matched: int = 0
    breaks: List[dict] = field(default_factory=list)
    note: str = ""

    def to_dict(self) -> dict:
        return {
            "layer": self.layer,
            "status": self.status,
            "matched": self.matched,
            "break_count": len(self.breaks),
            "breaks": self.breaks,
            "note": self.note,
        }


@dataclass
class ReconciliationReport:
    generated_at: str
    layers: List[ReconLayerResult]

    @property
    def overall(self) -> str:
        return "FAIL" if any(l.status == "FAIL" for l in self.layers) else "PASS"

    def to_dict(self) -> dict:
        return {
            "generated_at": self.generated_at,
            "overall": self.overall,
            "layers": [l.to_dict() for l in self.layers],
        }


class MultiLayerReconciliationEngine:
    def __init__(
        self,
        registry: DomainRegistry,
        ledger: LedgerStore,
        orchestrator: ClearingControlOrchestrator,
        uetr_service: UetrService,
        telemetry: TelemetryEmitter,
    ) -> None:
        self._registry = registry
        self._ledger = ledger
        self._orchestrator = orchestrator
        self._uetr = uetr_service
        self._telemetry = telemetry

    def reconcile(
        self,
        *,
        bank_entries: Optional[List[CanonicalEntry]] = None,
        vault_balances: Optional[Dict[str, Money]] = None,
    ) -> ReconciliationReport:
        posted = [i for i in self._orchestrator.list_instructions() if i.state is ClearingState.POSTED]
        layers = [
            self._layer_bank_vs_settlement(posted, bank_entries),
            self._layer_settlement_vs_ledger(posted),
            self._layer_ledger_integrity(),
            self._layer_vault(vault_balances),
            self._layer_infrastructure_audit(posted),
        ]
        report = ReconciliationReport(
            generated_at=datetime.now(timezone.utc).isoformat(), layers=layers
        )
        severity = "HIGH" if report.overall == "FAIL" else "INFO"
        self._telemetry.emit(
            "reconciliation.multilayer",
            correlation_id="multilayer-recon",
            severity=severity if report.overall == "FAIL" else "INFO",
            category="settlement",
            payload=report.to_dict(),
        )
        return report

    # ── layer 1 ─────────────────────────────────────────────────────────
    def _layer_bank_vs_settlement(self, posted, bank_entries) -> ReconLayerResult:
        if bank_entries is None:
            return ReconLayerResult("BANK_VS_SETTLEMENT", "SKIPPED", note="no bank feed supplied")
        result = ReconLayerResult("BANK_VS_SETTLEMENT", "PASS")
        by_uetr = {i.uetr: i for i in posted if i.flow_type in _EXTERNAL_FACING}
        seen = set()
        for entry in bank_entries:
            if not entry.uetr:
                result.breaks.append({"type": "bank_entry_no_uetr", "reference": entry.reference})
                continue
            inst = by_uetr.get(entry.uetr)
            if inst is None:
                result.breaks.append({"type": "bank_only", "uetr": entry.uetr,
                                      "amount_minor": entry.amount.minor})
                continue
            seen.add(entry.uetr)
            if entry.amount.minor != inst.amount.minor or entry.amount.currency != inst.amount.currency:
                result.breaks.append({
                    "type": "amount_mismatch", "uetr": entry.uetr,
                    "bank_minor": entry.amount.minor, "settlement_minor": inst.amount.minor,
                })
            else:
                result.matched += 1
        for uetr, inst in by_uetr.items():
            if uetr not in seen:
                result.breaks.append({"type": "settlement_only", "uetr": uetr,
                                      "flow": inst.flow_type.value, "amount_minor": inst.amount.minor})
        result.status = "FAIL" if result.breaks else "PASS"
        return result

    # ── layer 2 ─────────────────────────────────────────────────────────
    def _layer_settlement_vs_ledger(self, posted) -> ReconLayerResult:
        result = ReconLayerResult("SETTLEMENT_VS_LEDGER", "PASS")
        for inst in posted:
            movements = self._ledger.movements(clearing_id=inst.clearing_id)
            if not movements:
                result.breaks.append({"type": "no_movements", "clearing_id": inst.clearing_id})
                continue
            clr_net = sum(
                m.signed_minor() for m in movements
                if m.account_id == inst.clearing_account_id
            )
            if clr_net != 0:
                result.breaks.append({"type": "clearing_nonzero", "clearing_id": inst.clearing_id,
                                      "net_minor": clr_net})
            else:
                result.matched += 1
        result.status = "FAIL" if result.breaks else "PASS"
        return result

    # ── layer 3 ─────────────────────────────────────────────────────────
    def _layer_ledger_integrity(self) -> ReconLayerResult:
        result = ReconLayerResult("LEDGER_INTEGRITY", "PASS")
        recomputed: Dict[tuple, int] = {}
        for m in self._ledger.movements():
            key = (m.account_id, m.currency)
            recomputed[key] = recomputed.get(key, 0) + m.signed_minor()
        for account_id, bal in self._ledger.all_balances().items():
            key = (account_id, bal.currency)
            if recomputed.get(key, 0) != bal.minor:
                result.breaks.append({
                    "type": "balance_drift", "account_id": account_id,
                    "stored_minor": bal.minor, "recomputed_minor": recomputed.get(key, 0),
                })
            else:
                result.matched += 1
        for acct in self._registry.accounts_in(AccountDomain.CLEARING):
            net = self._ledger.balance(acct.account_id, acct.currency).minor
            if net != 0:
                result.breaks.append({"type": "clearing_account_nonzero",
                                      "account_id": acct.account_id, "net_minor": net})
        result.status = "FAIL" if result.breaks else "PASS"
        return result

    # ── layer 4 ─────────────────────────────────────────────────────────
    def _layer_vault(self, vault_balances) -> ReconLayerResult:
        if vault_balances is None:
            return ReconLayerResult("VAULT", "SKIPPED", note="no vault balances supplied")
        result = ReconLayerResult("VAULT", "PASS")
        for account_id, vault_bal in vault_balances.items():
            ledger_bal = self._ledger.balance(account_id, vault_bal.currency)
            if ledger_bal.minor != vault_bal.minor:
                result.breaks.append({
                    "type": "vault_mismatch", "account_id": account_id,
                    "ledger_minor": ledger_bal.minor, "vault_minor": vault_bal.minor,
                })
            else:
                result.matched += 1
        result.status = "FAIL" if result.breaks else "PASS"
        return result

    # ── layer 5 ─────────────────────────────────────────────────────────
    def _layer_infrastructure_audit(self, posted) -> ReconLayerResult:
        result = ReconLayerResult("INFRASTRUCTURE_AUDIT", "PASS")
        required = {"CLEARED", "SETTLED", "POSTED"}
        for inst in posted:
            trace = self._uetr.get_trace(inst.uetr)
            stages = {h["stage"] for h in trace.hops} if trace else set()
            missing = required - stages
            if missing:
                result.breaks.append({"type": "missing_audit_hops", "uetr": inst.uetr,
                                      "missing": sorted(missing)})
            else:
                result.matched += 1
        result.status = "FAIL" if result.breaks else "PASS"
        return result
