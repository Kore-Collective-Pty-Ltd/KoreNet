"""Q.U.E.S.T. Hyperledger Quantum v3 spec loader and validator.

Loads ``config/quest/quest-hyperledger-quantum.v3.yaml`` and enforces that no
production status is declared while any external claim (insurance, TVL,
counterparty deployment) lacks evidence. Pure validation: no network, no
financial state.
"""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, Iterable, List, Mapping, Optional

import yaml

DEFAULT_SPEC_PATH = (
    Path(__file__).resolve().parents[2]
    / "config"
    / "quest"
    / "quest-hyperledger-quantum.v3.yaml"
)

SYSTEM_STATUSES = {"PROPOSED", "PENDING", "PILOT", "GLOBAL_PRODUCTION_ACTIVE"}
PRODUCTION_STATUSES = {"PILOT", "GLOBAL_PRODUCTION_ACTIVE"}
DEPLOYMENT_PHASES = {"DESIGN", "PILOT", "GLOBAL_SCALE"}
VERIFICATION_STATUSES = {"UNVERIFIED", "VERIFIED", "REJECTED"}
RAIL_CONNECTIONS = {"NOT_CONNECTED", "INTERNAL", "SANDBOX", "PRODUCTION"}
COUNTERPARTY_KINDS = {"exchange", "bank", "sovereign"}
REQUIRED_SECTIONS = (
    "system",
    "liquidity_architecture",
    "insurance",
    "kore_integration",
    "compliance",
    "smart_contracts",
    "dashboard",
    "deployment",
)


class SpecError(Exception):
    """Raised when the spec file cannot be loaded."""


@dataclass(frozen=True)
class Claim:
    key: str
    description: str
    status: str
    evidence_ref: Optional[str]
    evidence_state: str = "NONE"

    @property
    def verified(self) -> bool:
        return self.status == "VERIFIED" and self.evidence_state == "APPROVED"


@dataclass
class ValidationReport:
    errors: List[str] = field(default_factory=list)
    claims: List[Claim] = field(default_factory=list)

    @property
    def ok(self) -> bool:
        return not self.errors

    @property
    def unverified_claims(self) -> List[Claim]:
        return [c for c in self.claims if not c.verified]

    def to_dict(self) -> Dict[str, Any]:
        return {
            "ok": self.ok,
            "errors": list(self.errors),
            "claims": [
                {
                    "key": c.key,
                    "description": c.description,
                    "status": c.status,
                    "evidenceRef": c.evidence_ref,
                    "evidenceState": c.evidence_state,
                    "verified": c.verified,
                }
                for c in self.claims
            ],
            "unverifiedCount": len(self.unverified_claims),
        }


def load_spec(path: Optional[os.PathLike] = None) -> Dict[str, Any]:
    p = Path(path or os.getenv("QUEST_SPEC_PATH") or DEFAULT_SPEC_PATH)
    try:
        data = yaml.safe_load(p.read_text(encoding="utf-8"))
    except (OSError, yaml.YAMLError) as exc:
        raise SpecError(f"cannot load Q.U.E.S.T. spec {p}: {exc}") from exc
    if not isinstance(data, dict):
        raise SpecError(f"Q.U.E.S.T. spec {p} must be a mapping")
    return data


def _verification(
    key: str,
    description: str,
    block: Any,
    errors: List[str],
    evidence: Mapping[str, Mapping[str, Any]],
) -> Claim:
    if not isinstance(block, Mapping):
        errors.append(f"{key}: missing verification block")
        return Claim(key, description, "UNVERIFIED", None)
    status = block.get("status")
    ref = block.get("evidence_ref")
    if status not in VERIFICATION_STATUSES:
        errors.append(
            f"{key}: verification.status must be one of {sorted(VERIFICATION_STATUSES)}"
        )
        status = "UNVERIFIED"
    ref = ref.strip() if isinstance(ref, str) and ref.strip() else None
    rec = evidence.get(ref) if ref else None
    if ref is None:
        state = "NONE"
    elif rec is None:
        state = "NOT_IN_REGISTER"
    elif rec.get("claimKey") != key:
        state = "WRONG_CLAIM"
    else:
        state = str(rec.get("state"))
    if status == "VERIFIED":
        if ref is None:
            errors.append(f"{key}: VERIFIED requires a non-empty evidence_ref")
        elif state != "APPROVED":
            errors.append(
                f"{key}: VERIFIED requires evidence_ref {ref} to be an APPROVED "
                f"evidence-register record for this claim (got {state})"
            )
    return Claim(key, description, status, ref, state)


def _coverage_limit(name: str, item: Any, errors: List[str]) -> int:
    if not isinstance(item, Mapping):
        errors.append(f"insurance.coverage.{name}: must be a mapping with limit_usd")
        return 0
    limit = item.get("limit_usd")
    if not isinstance(limit, int) or isinstance(limit, bool) or limit <= 0:
        errors.append(f"insurance.coverage.{name}.limit_usd must be a positive integer")
        return 0
    return limit


def validate_spec(
    spec: Mapping[str, Any], evidence: Optional[Iterable[Mapping[str, Any]]] = None
) -> ValidationReport:
    """Validate the spec. ``evidence`` is ``RegisterReport.records`` from
    quest_evidence; when omitted no claim can be VERIFIED (fail-closed)."""
    report = ValidationReport()
    errors = report.errors
    by_id = {str(r.get("id")): r for r in evidence or [] if isinstance(r, Mapping)}

    for section in REQUIRED_SECTIONS:
        if not isinstance(spec.get(section), Mapping):
            errors.append(f"missing section: {section}")
    if errors:
        return report

    system = spec["system"]
    status = system.get("status")
    if status not in SYSTEM_STATUSES:
        errors.append(f"system.status must be one of {sorted(SYSTEM_STATUSES)}")

    liq = spec["liquidity_architecture"]
    depth = (liq.get("smart_contract_pools") or {}).get("depth")
    if isinstance(depth, Mapping):
        report.claims.append(
            _verification(
                "liquidity.depth",
                f"Pool depth {depth.get('claimed')}",
                depth.get("verification"),
                errors,
                by_id,
            )
        )
    else:
        errors.append(
            "liquidity_architecture.smart_contract_pools.depth must carry a verification block"
        )

    for group, rails in (liq.get("payment_rails") or {}).items():
        for rail in rails or []:
            if (
                not isinstance(rail, Mapping)
                or rail.get("connection") not in RAIL_CONNECTIONS
            ):
                errors.append(
                    f"payment_rails.{group}: each rail needs connection in {sorted(RAIL_CONNECTIONS)}"
                )

    ins = spec["insurance"]
    report.claims.append(
        _verification(
            "insurance.policy",
            f"{ins.get('provider')} policy {ins.get('policy')}",
            ins.get("verification"),
            errors,
            by_id,
        )
    )
    for name, item in (ins.get("coverage") or {}).items():
        _coverage_limit(name, item, errors)

    dep = spec["deployment"]
    if dep.get("phase") not in DEPLOYMENT_PHASES:
        errors.append(f"deployment.phase must be one of {sorted(DEPLOYMENT_PHASES)}")
    for cp in dep.get("counterparties") or []:
        if not isinstance(cp, Mapping) or not cp.get("name"):
            errors.append("deployment.counterparties: each entry needs a name")
            continue
        if cp.get("kind") not in COUNTERPARTY_KINDS:
            errors.append(
                f"deployment.counterparties.{cp['name']}: kind must be one of {sorted(COUNTERPARTY_KINDS)}"
            )
        report.claims.append(
            _verification(
                f"deployment.{cp['name']}",
                f"{cp.get('kind')} deployment with {cp['name']}",
                cp.get("verification"),
                errors,
                by_id,
            )
        )

    unverified = [c.key for c in report.unverified_claims]
    if status in PRODUCTION_STATUSES and unverified:
        errors.append(f"system.status={status} blocked: unverified claims {unverified}")
    if dep.get("phase") == "GLOBAL_SCALE" and unverified:
        errors.append(
            f"deployment.phase=GLOBAL_SCALE blocked: unverified claims {unverified}"
        )

    return report


def coverage_summary(spec: Mapping[str, Any]) -> Dict[str, Any]:
    ins = spec.get("insurance") or {}
    lines = []
    for name, item in (ins.get("coverage") or {}).items():
        if isinstance(item, Mapping):
            lines.append(
                {
                    "name": name,
                    "limitUsd": item.get("limit_usd"),
                    "basis": item.get("basis"),
                }
            )
    verification = ins.get("verification") or {}
    return {
        "provider": ins.get("provider"),
        "policy": ins.get("policy"),
        "verificationStatus": verification.get("status", "UNVERIFIED"),
        "evidenceRef": verification.get("evidence_ref"),
        "coverage": lines,
    }


def liquidity_map(spec: Mapping[str, Any]) -> Dict[str, Any]:
    liq = spec.get("liquidity_architecture") or {}
    pools = dict(liq.get("smart_contract_pools") or {})
    depth = pools.pop("depth", {}) or {}
    return {
        "pools": pools,
        "depth": {
            "claimed": depth.get("claimed"),
            "verificationStatus": (depth.get("verification") or {}).get(
                "status", "UNVERIFIED"
            ),
        },
        "rails": liq.get("payment_rails") or {},
    }
