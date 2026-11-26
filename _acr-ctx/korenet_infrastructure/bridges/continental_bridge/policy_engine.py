"""Continental Bridge routing policy engine (§3, §30).

Routes are chosen by policy, not hard-coded. A decision is two phases:

1. Eligibility — hard filters, each elimination recorded with its reason:
   currency/asset, beneficiary institution, jurisdiction policy pack,
   compliance state, entitlement, route liveness (§31), operating window,
   cut-off, liquidity, confirmation capability, settlement mechanism.
2. Scoring — weighted cost, risk, SLA, settlement certainty and confirmation
   capability over eligible routes; DEGRADED routes are penalised.

The engine is decision-only: ``decisionOnly`` is always true. Submission is a
separate orchestrated step behind the existing approval gates. A route with
no fresh health evidence is never eligible — the engine prefers
NO_ROUTE_AVAILABLE over guessing.
"""

from __future__ import annotations

import hashlib
import json
import os
from dataclasses import dataclass, field
from datetime import datetime, time as dtime, timezone
from decimal import Decimal
from pathlib import Path
from typing import Any, Dict, Iterable, List, Mapping, Optional, Set

import yaml

from .canonical import BridgeConnector, BridgeEvent, BridgeRoute, RouteLiveness, route_liveness

DEFAULT_POLICY_DIR = Path(__file__).resolve().parents[3] / "config" / "continental-bridge" / "policy-packs"

DEFAULT_WEIGHTS = {
    "cost": Decimal("0.25"),
    "risk": Decimal("0.20"),
    "sla": Decimal("0.20"),
    "certainty": Decimal("0.20"),
    "confirmation": Decimal("0.15"),
}
DEGRADED_PENALTY = Decimal("0.20")


@dataclass
class PolicyPack:
    pack_id: str
    scope: Dict[str, List[str]] = field(default_factory=dict)  # country/currency/bank/rail/transactionType/legalEntity/tenant
    blocked_rails: Set[str] = field(default_factory=set)
    allowed_mechanisms: Optional[Set[str]] = None
    blocked_countries: Set[str] = field(default_factory=set)
    required_compliance_states: Set[str] = field(default_factory=lambda: {"CLEARED"})
    max_amount: Dict[str, Decimal] = field(default_factory=dict)  # currency → per-instruction ceiling
    requires_reporting: List[str] = field(default_factory=list)
    source: str = ""

    def applies(self, req: "RouteRequest") -> bool:
        probe = {
            "country": {req.source_country, req.destination_country},
            "currency": {req.currency},
            "bank": {req.beneficiary_institution},
            "transactionType": {req.transaction_type},
            "legalEntity": {req.legal_entity},
            "tenant": {req.tenant_id},
        }
        for dim, values in self.scope.items():
            if dim == "rail":
                continue  # rail scope is evaluated per-route
            if not (set(v.upper() for v in values) & {str(x).upper() for x in probe.get(dim, set()) if x}):
                return False
        return True

    def rail_in_scope(self, rail_id: Optional[str]) -> bool:
        rails = self.scope.get("rail")
        return not rails or (rail_id or "").upper() in {r.upper() for r in rails}


def load_policy_packs(directory: Optional[Path] = None) -> List[PolicyPack]:
    d = Path(os.environ.get("CONTINENTAL_BRIDGE_POLICY_DIR") or directory or DEFAULT_POLICY_DIR)
    packs: List[PolicyPack] = []
    if not d.exists():
        return packs
    for p in sorted(d.glob("*.yaml")):
        raw = yaml.safe_load(p.read_text(encoding="utf-8")) or {}
        packs.append(
            PolicyPack(
                pack_id=str(raw.get("packId") or p.stem),
                scope={k: [str(x) for x in v] for k, v in (raw.get("scope") or {}).items()},
                blocked_rails={str(x).upper() for x in raw.get("blockedRails") or []},
                allowed_mechanisms=({str(x).upper() for x in raw["allowedMechanisms"]} if raw.get("allowedMechanisms") else None),
                blocked_countries={str(x).upper() for x in raw.get("blockedCountries") or []},
                required_compliance_states={str(x).upper() for x in raw.get("requiredComplianceStates") or ["CLEARED"]},
                max_amount={k.upper(): Decimal(str(v)) for k, v in (raw.get("maxAmount") or {}).items() if v is not None},
                requires_reporting=list(raw.get("requiresReporting") or []),
                source=str(p.name),
            )
        )
    return packs


@dataclass
class RouteRequest:
    correlation_id: str
    currency: str
    amount: Decimal
    beneficiary_institution: str
    destination_country: Optional[str] = None
    source_country: Optional[str] = None
    asset: Optional[str] = None
    destination_account_ref: Optional[str] = None
    settlement_mechanism: Optional[str] = None
    compliance_state: str = "UNKNOWN"
    entitlements: Optional[Set[str]] = None  # route ids / rail ids the caller is entitled to; None = not resolved
    transaction_type: str = "CREDIT_TRANSFER"
    legal_entity: Optional[str] = None
    tenant_id: Optional[str] = None
    required_confirmation: Optional[str] = None  # evidence type the payer requires the rail to return
    now: Optional[datetime] = None

    @classmethod
    def from_mapping(cls, m: Mapping[str, Any]) -> "RouteRequest":
        ent = m.get("entitlements")
        return cls(
            correlation_id=str(m["correlationId"]),
            currency=str(m["currency"]).upper(),
            amount=Decimal(str(m["amount"])),
            beneficiary_institution=str(m["beneficiaryInstitution"]).upper(),
            destination_country=(m.get("destinationCountry") or None),
            source_country=(m.get("sourceCountry") or None),
            asset=m.get("asset"),
            destination_account_ref=m.get("destinationAccountRef"),
            settlement_mechanism=(str(m["settlementMechanism"]).upper() if m.get("settlementMechanism") else None),
            compliance_state=str(m.get("complianceState") or "UNKNOWN").upper(),
            entitlements=(set(ent) if ent is not None else None),
            transaction_type=str(m.get("transactionType") or "CREDIT_TRANSFER"),
            legal_entity=m.get("legalEntity"),
            tenant_id=m.get("tenantId"),
            required_confirmation=m.get("requiredConfirmation"),
        )


def _in_window(window: Optional[str], now: datetime) -> bool:
    if not window:
        return True
    start, end = (dtime.fromisoformat(x) for x in window.split("-"))
    t = now.timetz().replace(tzinfo=None)
    return start <= t <= end if start <= end else (t >= start or t <= end)


def _before_cutoff(cutoff: Optional[str], now: datetime) -> bool:
    return not cutoff or now.timetz().replace(tzinfo=None) <= dtime.fromisoformat(cutoff)


class RoutingPolicyEngine:
    def __init__(self, policy_packs: Optional[List[PolicyPack]] = None, weights: Optional[Dict[str, Decimal]] = None,
                 max_health_age_s: int = 300):
        self.packs = load_policy_packs() if policy_packs is None else policy_packs
        self.weights = weights or DEFAULT_WEIGHTS
        self.max_health_age_s = max_health_age_s

    def decide(
        self,
        req: RouteRequest,
        routes: Iterable[BridgeRoute],
        connectors: Mapping[str, BridgeConnector],
        liquidity: Optional[Mapping[str, Decimal]] = None,
    ) -> Dict[str, Any]:
        now = req.now or datetime.now(timezone.utc)
        liquidity = liquidity or {}
        packs = [p for p in self.packs if p.applies(req)]
        eliminated: List[Dict[str, Any]] = []
        eligible: List[Dict[str, Any]] = []
        flags: List[str] = []

        def drop(route: BridgeRoute, reason: str) -> None:
            eliminated.append({"routeId": route.route_id, "reason": reason})

        # request-level policy checks
        for p in packs:
            if req.compliance_state not in p.required_compliance_states:
                return self._result(req, None, [], [{"routeId": "*", "reason": f"COMPLIANCE_{req.compliance_state}:pack={p.pack_id}"}], ["BLOCKED_COMPLIANCE"], packs)
            if (req.destination_country or "").upper() in p.blocked_countries:
                return self._result(req, None, [], [{"routeId": "*", "reason": f"JURISDICTION_BLOCKED:{req.destination_country}:pack={p.pack_id}"}], ["BLOCKED_JURISDICTION"], packs)
            ceiling = p.max_amount.get(req.currency)
            if ceiling is not None and req.amount > ceiling:
                return self._result(req, None, [], [{"routeId": "*", "reason": f"AMOUNT_ABOVE_POLICY_CEILING:pack={p.pack_id}"}], ["BLOCKED_POLICY_LIMIT"], packs)
        if not packs and req.compliance_state != "CLEARED":
            return self._result(req, None, [], [{"routeId": "*", "reason": f"COMPLIANCE_{req.compliance_state}"}], ["BLOCKED_COMPLIANCE"], packs)

        for r in routes:
            rail_id = r.rail.rail_id if r.rail else None
            if r.currencies and req.currency not in {c.upper() for c in r.currencies}:
                drop(r, "CURRENCY_NOT_SUPPORTED")
                continue
            if req.asset and r.assets and req.asset not in r.assets:
                drop(r, "ASSET_NOT_SUPPORTED")
                continue
            if r.beneficiary_institutions and req.beneficiary_institution not in {b.upper() for b in r.beneficiary_institutions} and req.beneficiary_institution != r.destination.upper():
                drop(r, "BENEFICIARY_INSTITUTION_NOT_REACHABLE")
                continue
            if req.destination_country and r.countries and req.destination_country.upper() not in {c.upper() for c in r.countries}:
                drop(r, "COUNTRY_NOT_SERVED")
                continue
            blocked = [p.pack_id for p in packs if p.rail_in_scope(rail_id) and rail_id and rail_id.upper() in p.blocked_rails]
            if blocked:
                drop(r, f"RAIL_BLOCKED_BY_POLICY:{','.join(blocked)}")
                continue
            mech = r.rail.settlement_mechanism.value if r.rail else None
            disallowed = [p.pack_id for p in packs if p.allowed_mechanisms is not None and (mech or "") not in p.allowed_mechanisms]
            if disallowed:
                drop(r, f"MECHANISM_NOT_PERMITTED:{','.join(disallowed)}")
                continue
            if req.settlement_mechanism and mech != req.settlement_mechanism:
                drop(r, "SETTLEMENT_MECHANISM_MISMATCH")
                continue
            if req.entitlements is None:
                drop(r, "ENTITLEMENT_UNRESOLVED")
                continue
            if r.route_id not in req.entitlements and (rail_id or "") not in req.entitlements:
                drop(r, "NOT_ENTITLED")
                continue
            conn = connectors.get(r.connector_id or "")
            live = route_liveness(r, conn, self.max_health_age_s)
            if live not in (RouteLiveness.LIVE, RouteLiveness.DEGRADED):
                drop(r, f"ROUTE_{live.value}")
                continue
            if r.rail:
                if now.weekday() not in r.rail.operating_days:
                    drop(r, "OUTSIDE_OPERATING_DAYS")
                    continue
                if not _in_window(r.rail.operating_window_utc, now):
                    drop(r, "OUTSIDE_OPERATING_WINDOW")
                    continue
                if not _before_cutoff(r.rail.cutoff_utc, now):
                    drop(r, "PAST_CUTOFF")
                    continue
                if req.required_confirmation and req.required_confirmation not in r.rail.confirmation_capability:
                    drop(r, "CONFIRMATION_CAPABILITY_INSUFFICIENT")
                    continue
            liq = liquidity.get(f"{r.route_id}:{req.currency}")
            if liq is not None and liq < req.amount:
                drop(r, "INSUFFICIENT_LIQUIDITY")
                continue
            eligible.append({"route": r, "liveness": live, "liquidityObserved": liq is not None})

        if not eligible:
            return self._result(req, None, [], eliminated, ["NO_ROUTE_AVAILABLE"], packs)

        scored = [self._score(req, e) for e in eligible]
        scored.sort(key=lambda s: (-Decimal(s["score"]), s["routeId"]))
        if any(not e["liquidityObserved"] for e in eligible):
            flags.append("LIQUIDITY_UNOBSERVED_FOR_SOME_ROUTES")
        return self._result(req, scored[0], scored[1:], eliminated, flags, packs)

    def _score(self, req: RouteRequest, e: Dict[str, Any]) -> Dict[str, Any]:
        r: BridgeRoute = e["route"]
        w = self.weights
        cost = (r.cost_bps or Decimal(0)) * req.amount / Decimal(10000) + (r.fixed_cost or Decimal(0))
        cost_norm = Decimal(1) / (Decimal(1) + cost / max(req.amount, Decimal(1)) * Decimal(100))
        risk_norm = Decimal(1) - min(max(r.risk_score, Decimal(0)), Decimal(1))
        sla_norm = Decimal(1) / (Decimal(1) + Decimal(r.sla_seconds or 86400) / Decimal(3600))
        cert = r.rail.settlement_certainty if r.rail else Decimal(0)
        conf = Decimal(min(len(r.rail.confirmation_capability), 4)) / Decimal(4) if r.rail else Decimal(0)
        score = w["cost"] * cost_norm + w["risk"] * risk_norm + w["sla"] * sla_norm + w["certainty"] * cert + w["confirmation"] * conf
        if e["liveness"] is RouteLiveness.DEGRADED:
            score -= DEGRADED_PENALTY
        return {
            "routeId": r.route_id,
            "connectorId": r.connector_id,
            "rail": r.rail.rail_id if r.rail else None,
            "settlementMechanism": r.rail.settlement_mechanism.value if r.rail else None,
            "liveness": e["liveness"].value,
            "estimatedCost": str(cost.quantize(Decimal("0.01"))),
            "score": str(score.quantize(Decimal("0.0001"))),
            "components": {
                "cost": str(cost_norm.quantize(Decimal("0.0001"))),
                "risk": str(risk_norm.quantize(Decimal("0.0001"))),
                "sla": str(sla_norm.quantize(Decimal("0.0001"))),
                "certainty": str(cert),
                "confirmation": str(conf.quantize(Decimal("0.0001"))),
            },
            "nodePath": r.node_path,
            "agentPath": r.agent_path,
        }

    def _result(self, req, selected, alternatives, eliminated, flags, packs) -> Dict[str, Any]:
        verdict = "ROUTE_SELECTED" if selected else (flags[0] if flags else "NO_ROUTE_AVAILABLE")
        body = {
            "verdict": verdict,
            "decisionOnly": True,
            "correlationId": req.correlation_id,
            "request": {
                "currency": req.currency, "amount": str(req.amount), "beneficiaryInstitution": req.beneficiary_institution,
                "destinationCountry": req.destination_country, "complianceState": req.compliance_state,
                "settlementMechanism": req.settlement_mechanism,
            },
            "selected": selected,
            "alternatives": alternatives,
            "eliminated": eliminated,
            "flags": flags,
            "policyPacks": [p.pack_id for p in packs],
            "reportingObligations": sorted({x for p in packs for x in p.requires_reporting}),
        }
        digest = hashlib.sha256(json.dumps(body, sort_keys=True, default=str).encode()).hexdigest()
        body["decisionHash"] = digest
        body["event"] = BridgeEvent(
            event_type="bridge.route.selected" if selected else "bridge.route.failed",
            correlation_id=req.correlation_id,
            body={"verdict": verdict, "routeId": (selected or {}).get("routeId"), "decisionHash": digest},
            idempotency_key=f"{req.correlation_id}|{digest}",
        ).to_dict()
        return body
