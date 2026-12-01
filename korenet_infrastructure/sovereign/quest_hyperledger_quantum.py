"""QUEST Hyperledger Quantum — spec-backed sovereign module (v3.0.0).

Loads ``config/quest/quest-hyperledger-quantum-001.json`` (fail-closed) and
exposes the declared liquidity pools, payment rails, Lloyd's insurance wrap,
KoreChain ecosystem integration, compliance policy, smart-contract profile,
dashboard feature contract and deployment registry.

Governance posture (machine law — fail-closed, visible, auditable):

- Registry reads are pure spec reads. Pool depth, coverage figures and
  deployment targets are *declared* values from the configuration artifact;
  the module never fabricates balances, positions or live connectivity.
- The multi-asset converter requires a declared FX rate feed via
  ``QUEST_FX_RATES_JSON`` or ``QUEST_FX_RATES_PATH``. With no feed it returns
  a structured ``RATE_FEED_UNAVAILABLE`` result — it does not invent prices.
- Settlement slips are persisted *evidence artifacts* (ScaffoldStore +
  sovereign seal + optional LICK signature). Generating a slip records
  settlement intent; it does not move money. Money movement remains
  runbook-gated per AGENTS.md.
- Every operation emits a structured event carrying correlationId,
  causationId, timestampUtc and eventType; failures are routed through
  ``emit_error_event`` to the infrastructure error topic.
"""

from __future__ import annotations

import hashlib
import json
import logging
import os
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from decimal import Decimal
from functools import lru_cache
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from korenet_infrastructure.api._sovereign_gate import emit_error_event, lick_sign
from korenet_infrastructure.services.scaffold_persistence import ScaffoldStore

logger = logging.getLogger("KoreNet.QuestHyperledgerQuantum")

SPEC_CONFIGURATION_ID = "QUEST-HYPERLEDGER-QUANTUM-001"
SPEC_VERSION = "3.0.0"

_SLIP_STORE = ScaffoldStore("quest_hyperledger_settlement_slips")
_EVENT_STORE = ScaffoldStore("quest_hyperledger_events")

# Sections the spec MUST declare; a spec missing any of these is invalid and
# the module fails closed rather than serving a partial registry.
_REQUIRED_SECTIONS: Tuple[str, ...] = (
    "system",
    "liquidityArchitecture",
    "insurance",
    "koreIntegration",
    "compliance",
    "smartContracts",
    "dashboard",
    "deployment",
)

_REQUIRED_COVERAGE_KEYS: Tuple[str, ...] = (
    "transactionFailure",
    "cyberRisk",
    "custodialBreach",
    "regulatoryDispute",
)

_REQUIRED_POOL_GROUPS: Tuple[str, ...] = ("crypto", "fiat", "commodities", "bonds")
_REQUIRED_RAIL_GROUPS: Tuple[str, ...] = ("traditional", "digital", "blockchain")


class QuestSpecError(RuntimeError):
    """Raised when the QUEST Hyperledger Quantum spec cannot be loaded or fails validation."""


def _declared_rates(rates: Dict[str, Any]) -> Dict[str, Decimal]:
    """Parse a declared FX feed; a non-numeric, non-finite or non-positive rate
    is a broken feed and refuses, never a quote."""
    parsed: Dict[str, Decimal] = {}
    for pair, value in rates.items():
        try:
            rate = Decimal(str(value))
        except (ArithmeticError, ValueError) as exc:
            raise QuestSpecError(f"FX rate for {pair!r} is not numeric") from exc
        if not rate.is_finite() or rate <= 0:
            raise QuestSpecError(f"FX rate for {pair!r} must be finite and positive")
        parsed[str(pair).upper()] = rate
    return parsed


def _utcnow() -> str:
    return datetime.now(timezone.utc).isoformat()


def _repo_root() -> Path:
    # korenet_infrastructure/sovereign/quest_hyperledger_quantum.py -> repo root
    return Path(__file__).resolve().parents[2]


def _spec_path() -> Path:
    override = os.environ.get("QUEST_HYPERLEDGER_SPEC_PATH", "").strip()
    if override:
        return Path(override)
    return _repo_root() / "config" / "quest" / "quest-hyperledger-quantum-001.json"


def _emit_event(
    event_type: str,
    payload: Dict[str, Any],
    *,
    correlation_id: Optional[str] = None,
    causation_id: Optional[str] = None,
) -> Dict[str, Any]:
    """Emit a structured module event per KoreNet event law.

    Events are logged and appended to the module's event store so the
    audit trail is attributable; they are never silent.
    """
    event = {
        "eventId": f"QHQ-EVT-{uuid.uuid4().hex[:16].upper()}",
        "eventType": event_type,
        "correlationId": correlation_id or f"QHQ-{uuid.uuid4().hex[:16].upper()}",
        "causationId": causation_id,
        "timestampUtc": _utcnow(),
        "source": "quest_hyperledger_quantum",
        "payload": payload,
    }
    logger.info(json.dumps(event, ensure_ascii=False, default=str))
    try:
        _EVENT_STORE.append_audit(
            event_type,
            event["eventId"],
            {
                "correlationId": event["correlationId"],
                "causationId": causation_id,
                "payload": payload,
                "timestampUtc": event["timestampUtc"],
            },
        )
    except (
        Exception
    ) as exc:  # noqa: BLE001 — audit persistence is best-effort on dev fallback
        logger.warning("quest-hyperledger event audit persist failed: %s", exc)
    return event


def load_spec(path: Optional[Path] = None) -> Dict[str, Any]:
    """Load and validate the QUEST Hyperledger Quantum spec. Fail-closed.

    Raises QuestSpecError on a missing file, invalid JSON, wrong
    configurationId, or any missing required section/coverage key.
    """
    spec_path = path or _spec_path()
    if not spec_path.is_file():
        raise QuestSpecError(
            f"QUEST Hyperledger Quantum spec not found at {spec_path}. "
            "Set QUEST_HYPERLEDGER_SPEC_PATH or restore the config artifact."
        )
    try:
        spec = json.loads(spec_path.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError) as exc:
        raise QuestSpecError(
            f"QUEST Hyperledger Quantum spec unreadable: {exc}"
        ) from exc

    if not isinstance(spec, dict):
        raise QuestSpecError("QUEST Hyperledger Quantum spec is not a JSON object")

    configuration_id = spec.get("configurationId")
    if configuration_id != SPEC_CONFIGURATION_ID:
        raise QuestSpecError(
            f"Unexpected configurationId {configuration_id!r}; "
            f"expected {SPEC_CONFIGURATION_ID!r}"
        )

    missing = [s for s in _REQUIRED_SECTIONS if not isinstance(spec.get(s), dict)]
    if missing:
        raise QuestSpecError(f"Spec missing required sections: {', '.join(missing)}")

    pools = spec["liquidityArchitecture"].get("smartContractPools") or {}
    missing_pools = [
        g
        for g in _REQUIRED_POOL_GROUPS
        if not isinstance(pools.get(g), list) or not pools[g]
    ]
    if missing_pools:
        raise QuestSpecError(
            f"smartContractPools missing/empty groups: {', '.join(missing_pools)}"
        )

    rails = spec["liquidityArchitecture"].get("paymentRails") or {}
    missing_rails = [
        g
        for g in _REQUIRED_RAIL_GROUPS
        if not isinstance(rails.get(g), list) or not rails[g]
    ]
    if missing_rails:
        raise QuestSpecError(
            f"paymentRails missing/empty groups: {', '.join(missing_rails)}"
        )

    coverage = spec["insurance"].get("coverage") or {}
    missing_cov = [k for k in _REQUIRED_COVERAGE_KEYS if k not in coverage]
    if missing_cov:
        raise QuestSpecError(
            f"insurance.coverage missing keys: {', '.join(missing_cov)}"
        )

    return spec


@dataclass
class QuestHyperledgerQuantum:
    """Spec-backed QUEST Hyperledger Quantum registry and tooling."""

    spec: Dict[str, Any]
    spec_path: Path = field(default_factory=_spec_path)

    # ── Registry accessors (declared values — no fabrication) ────────────

    def system(self) -> Dict[str, Any]:
        return dict(self.spec["system"])

    def liquidity_map(self) -> Dict[str, Any]:
        pools = self.spec["liquidityArchitecture"]["smartContractPools"]
        return {
            "pools": {group: list(assets) for group, assets in pools.items()},
            "declaredDepth": pools.get("depth"),
            "assetClasses": [
                g for g in _REQUIRED_POOL_GROUPS if isinstance(pools.get(g), list)
            ],
            "note": "Pool composition and depth are declared spec values, not live balances.",
        }

    def payment_rails(self) -> Dict[str, List[str]]:
        rails = self.spec["liquidityArchitecture"]["paymentRails"]
        return {group: list(rails[group]) for group in _REQUIRED_RAIL_GROUPS}

    def rail_declared(self, rail: str) -> bool:
        return any(
            rail.upper() == declared.upper()
            for rails in self.payment_rails().values()
            for declared in rails
        )

    def insurance(self) -> Dict[str, Any]:
        ins = self.spec["insurance"]
        return {
            "provider": ins.get("provider"),
            "policy": ins.get("policy"),
            "coverage": dict(ins.get("coverage") or {}),
            "claims": dict(ins.get("claims") or {}),
            "note": "Coverage limits are declared policy values, not verified binder amounts.",
        }

    def kore_integration(self) -> Dict[str, List[str]]:
        return {
            domain: list(services)
            for domain, services in self.spec["koreIntegration"].items()
        }

    def compliance_policy(self) -> Dict[str, List[str]]:
        comp = self.spec["compliance"]
        return {
            "preTrade": list(comp.get("preTrade") or []),
            "postTrade": list(comp.get("postTrade") or []),
            "reporting": list(comp.get("reporting") or []),
        }

    def smart_contracts(self) -> Dict[str, Any]:
        sc = self.spec["smartContracts"]
        return {
            "type": sc.get("type"),
            "features": list(sc.get("features") or []),
            "security": sc.get("security"),
        }

    def dashboard_spec(self) -> Dict[str, Any]:
        dash = self.spec["dashboard"]
        return {
            "features": list(dash.get("features") or []),
            "access": list(dash.get("access") or []),
        }

    def deployment_registry(self) -> Dict[str, Any]:
        dep = self.spec["deployment"]
        return {
            "phase": dep.get("phase"),
            "exchanges": list(dep.get("exchanges") or []),
            "banks": list(dep.get("banks") or []),
            "sovereign": list(dep.get("sovereign") or []),
            "note": "Deployment targets are declared registry entries, not verified connectivity.",
        }

    def summary(self) -> Dict[str, Any]:
        return {
            "configurationId": self.spec.get("configurationId"),
            "schemaVersion": self.spec.get("schemaVersion"),
            "specPath": str(self.spec_path),
            "system": self.system(),
            "sections": {s: sorted(self.spec[s].keys()) for s in _REQUIRED_SECTIONS},
        }

    # ── Multi-asset converter ────────────────────────────────────────────

    def _fx_rates(self) -> Dict[str, Decimal]:
        """Declared FX feed. Empty when unconfigured — never invented."""
        raw = os.environ.get("QUEST_FX_RATES_JSON", "").strip()
        if raw:
            try:
                rates = json.loads(raw)
            except json.JSONDecodeError as exc:
                raise QuestSpecError(f"QUEST_FX_RATES_JSON invalid: {exc}") from exc
            return _declared_rates(rates)
        path = os.environ.get("QUEST_FX_RATES_PATH", "").strip()
        if path:
            p = Path(path)
            if not p.is_file():
                raise QuestSpecError(f"QUEST_FX_RATES_PATH not found: {p}")
            rates = json.loads(p.read_text(encoding="utf-8"))
            return _declared_rates(rates)
        return {}

    def convert(
        self,
        amount: Decimal,
        from_asset: str,
        to_asset: str,
        *,
        correlation_id: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Multi-asset conversion quote using the declared FX feed.

        Returns a structured quote, or RATE_FEED_UNAVAILABLE when no feed is
        configured for the pair. Same-asset conversions are identity.
        """
        amount = Decimal(str(amount))
        event = _emit_event(
            "quest.hyperledger.convert",
            {"from": from_asset, "to": to_asset, "amount": str(amount)},
            correlation_id=correlation_id,
        )
        base = {
            "correlationId": event["correlationId"],
            "from": from_asset.upper(),
            "to": to_asset.upper(),
            "amount": str(amount),
            "timestampUtc": _utcnow(),
        }
        if not amount.is_finite() or amount <= 0:
            return {**base, "status": "REJECTED", "reason": "amount must be positive"}
        if base["from"] == base["to"]:
            return {**base, "status": "QUOTED", "rate": "1", "converted": str(amount)}

        rates = self._fx_rates()
        pair = f"{base['from']}/{base['to']}"
        inverse = f"{base['to']}/{base['from']}"
        if pair in rates:
            rate = rates[pair]
            converted = amount * rate
        elif inverse in rates:
            rate = Decimal(1) / rates[inverse]
            converted = amount / rates[inverse]
        else:
            return {
                **base,
                "status": "RATE_FEED_UNAVAILABLE",
                "reason": (
                    "No declared FX rate for this pair. Configure "
                    "QUEST_FX_RATES_JSON or QUEST_FX_RATES_PATH."
                ),
            }
        return {
            **base,
            "status": "QUOTED",
            "rate": str(rate),
            "converted": str(converted),
            "rateSource": "DECLARED_FEED",
        }

    # ── Settlement slip generator (evidence artifact — not money movement) ──

    def generate_settlement_slip(
        self,
        *,
        originator: str,
        beneficiary: str,
        amount: Decimal,
        currency: str,
        rail: str,
        reference: Optional[str] = None,
        correlation_id: Optional[str] = None,
        causation_id: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Generate a persisted settlement-slip artifact.

        Records settlement *intent* against a declared rail. Fails closed on
        undeclared rails, missing parties, or non-positive amounts. The slip
        is sealed and optionally LICK-signed; it authorises nothing on its own.
        """
        amount = Decimal(str(amount))
        event = _emit_event(
            "quest.hyperledger.settlement_slip.requested",
            {"rail": rail, "currency": currency, "reference": reference},
            correlation_id=correlation_id,
            causation_id=causation_id,
        )
        cid = event["correlationId"]

        if not originator or not beneficiary:
            raise QuestSpecError("originator and beneficiary are required")
        if not amount.is_finite() or amount <= 0:
            raise QuestSpecError("amount must be positive")
        if not currency:
            raise QuestSpecError("currency is required")
        if not self.rail_declared(rail):
            raise QuestSpecError(
                f"rail {rail!r} is not declared in the spec paymentRails registry"
            )

        slip_id = f"QSLIP-{uuid.uuid4().hex[:16].upper()}"
        issued = _utcnow()
        seal_material = "|".join(
            [slip_id, originator, beneficiary, str(amount), currency, rail, issued]
        )
        slip = {
            "slipId": slip_id,
            "reference": reference or slip_id,
            "correlationId": cid,
            "causationId": causation_id,
            "issuedUtc": issued,
            "specId": SPEC_CONFIGURATION_ID,
            "originator": originator,
            "beneficiary": beneficiary,
            "amount": str(amount),
            "currency": currency.upper(),
            "rail": rail,
            "compliancePolicy": self.compliance_policy(),
            "sovereignSeal": hashlib.sha256(seal_material.encode()).hexdigest(),
            "status": "RECORDED_INTENT",
            "note": (
                "Settlement-slip evidence artifact. Records intent only — "
                "money movement requires the applicable governed runbook."
            ),
        }
        sig = lick_sign(slip)
        if sig:
            slip["lick"] = sig

        _SLIP_STORE.upsert(slip_id, slip)
        _emit_event(
            "quest.hyperledger.settlement_slip.recorded",
            {"slipId": slip_id, "rail": rail, "status": "RECORDED_INTENT"},
            correlation_id=cid,
            causation_id=event["eventId"],
        )
        return slip

    def get_slip(self, slip_id: str) -> Optional[Dict[str, Any]]:
        return _SLIP_STORE.get(slip_id)

    # ── Diagnostics (quest-diagnostics skill contract) ───────────────────

    def run_diagnostics(
        self, *, correlation_id: Optional[str] = None
    ) -> Dict[str, Any]:
        """Run spec-integrity diagnostics. Emits PASS/FAIL per check with
        failure details and recommended actions; diagnostic.failure events
        route on any FAIL."""
        event = _emit_event(
            "quest.hyperledger.diagnostics.requested", {}, correlation_id=correlation_id
        )
        cid = event["correlationId"]

        checks: List[Dict[str, Any]] = []

        def check(name: str, ok: bool, detail: str, action: str = "") -> None:
            checks.append(
                {
                    "check": name,
                    "result": "PASS" if ok else "FAIL",
                    "detail": detail,
                    "recommendedAction": action or None,
                }
            )

        pools = self.spec["liquidityArchitecture"]["smartContractPools"]
        check(
            "smart_contract_pools",
            all(pools.get(g) for g in _REQUIRED_POOL_GROUPS),
            f"groups={sorted(pools.keys())}",
            "Restore missing pool groups in the config artifact",
        )
        rails = self.payment_rails()
        check(
            "payment_rails",
            all(rails.get(g) for g in _REQUIRED_RAIL_GROUPS),
            f"traditional={len(rails['traditional'])} digital={len(rails['digital'])} blockchain={len(rails['blockchain'])}",
            "Declare the missing rail group in liquidityArchitecture.paymentRails",
        )
        coverage = self.spec["insurance"]["coverage"]
        check(
            "insurance_coverage",
            all(k in coverage for k in _REQUIRED_COVERAGE_KEYS),
            f"coverageKeys={sorted(coverage.keys())}",
            "Restore missing insurance.coverage keys",
        )
        comp = self.compliance_policy()
        check(
            "compliance_policy",
            bool(comp["preTrade"])
            and bool(comp["postTrade"])
            and bool(comp["reporting"]),
            f"preTrade={len(comp['preTrade'])} postTrade={len(comp['postTrade'])} reporting={len(comp['reporting'])}",
            "Declare the missing compliance control list",
        )
        sc = self.smart_contracts()
        check(
            "smart_contracts",
            bool(sc["features"]) and bool(sc["security"]),
            f"type={sc['type']} features={len(sc['features'])} security={sc['security']}",
            "Restore smartContracts features/security",
        )
        dash = self.dashboard_spec()
        check(
            "dashboard_contract",
            bool(dash["features"]) and bool(dash["access"]),
            f"features={len(dash['features'])} access={len(dash['access'])}",
            "Restore dashboard features/access lists",
        )
        dep = self.deployment_registry()
        check(
            "deployment_registry",
            bool(dep["exchanges"]) and bool(dep["banks"]) and bool(dep["sovereign"]),
            f"phase={dep['phase']} exchanges={len(dep['exchanges'])} banks={len(dep['banks'])} sovereign={len(dep['sovereign'])}",
            "Restore deployment target lists",
        )

        failures = [c for c in checks if c["result"] == "FAIL"]
        result = {
            "correlationId": cid,
            "timestampUtc": _utcnow(),
            "specId": SPEC_CONFIGURATION_ID,
            "overall": "PASS" if not failures else "FAIL",
            "checks": checks,
            "failureCount": len(failures),
        }
        if failures:
            emit_error_event(
                code="quest_hyperledger_diagnostics_failed",
                message=f"{len(failures)} diagnostic check(s) failed",
                category="infrastructure",
                correlation_id=cid,
                source="quest_hyperledger_quantum",
                severity="HIGH",
                context={"failures": [c["check"] for c in failures]},
            )
            _emit_event(
                "diagnostic.failure",
                {"overall": "FAIL", "checks": [c["check"] for c in failures]},
                correlation_id=cid,
                causation_id=event["eventId"],
            )
        return result


@lru_cache(maxsize=1)
def get_quest_hyperledger_quantum() -> QuestHyperledgerQuantum:
    """Process-wide spec-backed module instance. Fails closed at first load."""
    spec = load_spec()
    q = QuestHyperledgerQuantum(spec=spec, spec_path=_spec_path())
    _emit_event(
        "quest.hyperledger.spec_loaded",
        {
            "configurationId": spec.get("configurationId"),
            "version": spec["system"].get("version"),
        },
    )
    return q


def reload_quest_hyperledger_quantum() -> QuestHyperledgerQuantum:
    """Drop the cached instance and reload the spec from disk."""
    get_quest_hyperledger_quantum.cache_clear()
    return get_quest_hyperledger_quantum()
