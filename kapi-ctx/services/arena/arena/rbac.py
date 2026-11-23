"""Arena RBAC — §14 personas, §15 workspace entitlements, §17 action rights.

Entitlements derive ONLY from verified JWT claims (``roles`` / ``scp`` /
``groups``). An unverified or role-less principal maps to UNPROVISIONED:
health-tier visibility, zero action rights. Fail-closed by construction —
the default answer to "may this actor do this?" is no.
"""

from __future__ import annotations

from enum import Enum
from typing import Any, Dict, FrozenSet, List, Optional


class Persona(str, Enum):
    EXECUTIVE = "EXECUTIVE"
    TREASURY = "TREASURY"
    TREASURY_OPERATIONS = "TREASURY_OPERATIONS"
    PAYMENTS_OPERATIONS = "PAYMENTS_OPERATIONS"
    SETTLEMENT_OPERATIONS = "SETTLEMENT_OPERATIONS"
    BANK_OPERATIONS = "BANK_OPERATIONS"
    UNIVERSAL_BANKER = "UNIVERSAL_BANKER"
    COMPLIANCE = "COMPLIANCE"
    RISK = "RISK"
    AUDIT = "AUDIT"
    RECONCILIATION = "RECONCILIATION"
    TECHNICAL_OPERATIONS = "TECHNICAL_OPERATIONS"
    PLATFORM_OPERATIONS = "PLATFORM_OPERATIONS"
    SUPER_ADMIN = "SUPER_ADMIN"
    UNPROVISIONED = "UNPROVISIONED"


# Workspace catalog (§15). Value = personas granted read access.
# SUPER_ADMIN implicitly sees everything.
_ALL_OPS = frozenset({
    Persona.PAYMENTS_OPERATIONS, Persona.SETTLEMENT_OPERATIONS,
    Persona.BANK_OPERATIONS, Persona.TECHNICAL_OPERATIONS,
    Persona.PLATFORM_OPERATIONS,
})

WORKSPACES: Dict[str, Dict[str, Any]] = {
    "payments": {
        "title": "Payments",
        "personas": _ALL_OPS | {Persona.EXECUTIVE, Persona.TREASURY,
                                Persona.TREASURY_OPERATIONS, Persona.UNIVERSAL_BANKER,
                                Persona.COMPLIANCE, Persona.RISK, Persona.AUDIT,
                                Persona.RECONCILIATION},
        "tiles": ["payment-flow", "payment-exceptions", "payment-sla"],
    },
    "settlements": {
        "title": "Settlements",
        "personas": _ALL_OPS | {Persona.EXECUTIVE, Persona.TREASURY,
                                Persona.TREASURY_OPERATIONS, Persona.AUDIT,
                                Persona.RECONCILIATION, Persona.RISK},
        "tiles": ["settlement-pipeline", "universal-settlement", "settlement-fails"],
    },
    "ledger-live": {
        "title": "Ledger Live",
        "personas": _ALL_OPS | {Persona.AUDIT, Persona.RECONCILIATION,
                                Persona.TREASURY_OPERATIONS, Persona.RISK},
        "tiles": ["ledger-sources", "ledger-lag", "ledger-truth", "ledger-authority"],
    },
    "nostro": {
        "title": "Nostro",
        "personas": {Persona.TREASURY, Persona.TREASURY_OPERATIONS,
                     Persona.RECONCILIATION, Persona.SETTLEMENT_OPERATIONS,
                     Persona.BANK_OPERATIONS, Persona.AUDIT, Persona.RISK},
        "tiles": ["nostro-positions", "nostro-breaks", "nostro-intraday"],
    },
    "liquidity": {
        "title": "Liquidity",
        "personas": {Persona.TREASURY, Persona.TREASURY_OPERATIONS,
                     Persona.EXECUTIVE, Persona.RISK},
        "tiles": ["liquidity-positions", "liquidity-forecast"],
    },
    "vaults": {
        "title": "Vaults",
        "personas": {Persona.TREASURY, Persona.EXECUTIVE, Persona.AUDIT,
                     Persona.RISK, Persona.PLATFORM_OPERATIONS},
        "tiles": ["vault-status", "custody-packs"],
    },
    "banks": {
        "title": "Banks",
        "personas": _ALL_OPS | {Persona.EXECUTIVE, Persona.UNIVERSAL_BANKER,
                                Persona.COMPLIANCE, Persona.RISK},
        "tiles": ["bank-catalog", "bank-health", "bank-corridors"],
    },
    "countries": {
        "title": "Countries & Central Banks",
        "personas": _ALL_OPS | {Persona.EXECUTIVE, Persona.COMPLIANCE,
                                Persona.RISK, Persona.UNIVERSAL_BANKER},
        "tiles": ["jurisdiction-map", "policy-packs"],
    },
    "bridges": {
        "title": "Continental Bridge",
        "personas": _ALL_OPS | {Persona.EXECUTIVE, Persona.TECHNICAL_OPERATIONS},
        "tiles": ["bridge-topology", "bridge-routes", "bridge-readiness", "bridge-gaps"],
    },
    "connectors": {
        "title": "Connectors",
        "personas": {Persona.TECHNICAL_OPERATIONS, Persona.PLATFORM_OPERATIONS,
                     Persona.BANK_OPERATIONS, Persona.PAYMENTS_OPERATIONS},
        "tiles": ["connector-health", "connector-conformance", "connector-latency"],
    },
    "nodes": {
        "title": "Nodes & Supernodes",
        "personas": {Persona.TECHNICAL_OPERATIONS, Persona.PLATFORM_OPERATIONS,
                     Persona.BANK_OPERATIONS},
        "tiles": ["node-heartbeats", "node-inventory", "supernode-health"],
    },
    "agents": {
        "title": "Agents",
        "personas": {Persona.TECHNICAL_OPERATIONS, Persona.PLATFORM_OPERATIONS},
        "tiles": ["agent-heartbeats", "agent-inventory"],
    },
    "messaging": {
        "title": "Service Bus & Messaging",
        "personas": {Persona.TECHNICAL_OPERATIONS, Persona.PLATFORM_OPERATIONS},
        "tiles": ["queue-depth", "dlq", "event-lag"],
    },
    "iso-pipelines": {
        "title": "ISO Pipelines",
        "personas": {Persona.TECHNICAL_OPERATIONS, Persona.PAYMENTS_OPERATIONS,
                     Persona.BANK_OPERATIONS},
        "tiles": ["iso-pipeline-health", "message-flow"],
    },
    "runbooks": {
        "title": "Runbooks",
        "personas": _ALL_OPS,
        "tiles": ["runbook-catalog", "runbook-executions", "governed-proposals"],
    },
    "exceptions": {
        "title": "Exceptions",
        "personas": _ALL_OPS | {Persona.COMPLIANCE, Persona.RISK,
                                Persona.RECONCILIATION, Persona.AUDIT},
        "tiles": ["open-exceptions", "investigations", "escalations"],
    },
    "reconciliation": {
        "title": "Reconciliation",
        "personas": {Persona.RECONCILIATION, Persona.SETTLEMENT_OPERATIONS,
                     Persona.TREASURY_OPERATIONS, Persona.AUDIT, Persona.RISK,
                     Persona.PAYMENTS_OPERATIONS},
        "tiles": ["recon-runs", "recon-unmatched", "recon-breaks"],
    },
    "approvals": {
        "title": "Approvals",
        "personas": _ALL_OPS | {Persona.COMPLIANCE, Persona.RISK, Persona.AUDIT,
                                Persona.EXECUTIVE},
        "tiles": ["pending-approvals", "approval-history"],
    },
    "compliance": {
        "title": "Compliance",
        "personas": {Persona.COMPLIANCE, Persona.AUDIT, Persona.RISK,
                     Persona.EXECUTIVE},
        "tiles": ["compliance-state", "screening-results"],
    },
    "risk": {
        "title": "Risk",
        "personas": {Persona.RISK, Persona.COMPLIANCE, Persona.EXECUTIVE,
                     Persona.AUDIT},
        "tiles": ["risk-posture", "exposure"],
    },
    "alerts": {
        "title": "Alerts",
        "personas": _ALL_OPS | {Persona.COMPLIANCE, Persona.RISK},
        "tiles": ["active-alerts", "alert-history"],
    },
    "incidents": {
        "title": "Incidents",
        "personas": _ALL_OPS | {Persona.EXECUTIVE, Persona.RISK},
        "tiles": ["active-incidents", "incident-timeline"],
    },
    "sla": {
        "title": "SLA",
        "personas": _ALL_OPS | {Persona.EXECUTIVE, Persona.RISK,
                                Persona.TREASURY},
        "tiles": ["sla-monitors", "sla-breaches"],
    },
    "audit": {
        "title": "Audit",
        "personas": {Persona.AUDIT, Persona.COMPLIANCE, Persona.EXECUTIVE},
        "tiles": ["audit-chain", "action-history", "evidence-packs"],
    },
}

# JWT role/scp/group strings that map to each persona.
_ROLE_ALIASES: Dict[Persona, FrozenSet[str]] = {
    Persona.EXECUTIVE: frozenset({"arena.executive", "executive", "ARENA_EXECUTIVE"}),
    Persona.TREASURY: frozenset({"arena.treasury", "treasury", "ARENA_TREASURY"}),
    Persona.TREASURY_OPERATIONS: frozenset({"arena.treasury-ops", "treasury_operations", "ARENA_TREASURY_OPERATIONS"}),
    Persona.PAYMENTS_OPERATIONS: frozenset({"arena.payments-ops", "payments_operations", "ARENA_PAYMENTS_OPERATIONS"}),
    Persona.SETTLEMENT_OPERATIONS: frozenset({"arena.settlement-ops", "settlement_operations", "ARENA_SETTLEMENT_OPERATIONS"}),
    Persona.BANK_OPERATIONS: frozenset({"arena.bank-ops", "bank_operations", "ARENA_BANK_OPERATIONS"}),
    Persona.UNIVERSAL_BANKER: frozenset({"arena.universal-banker", "universal_banker", "ARENA_UNIVERSAL_BANKER"}),
    Persona.COMPLIANCE: frozenset({"arena.compliance", "compliance", "ARENA_COMPLIANCE"}),
    Persona.RISK: frozenset({"arena.risk", "risk", "ARENA_RISK"}),
    Persona.AUDIT: frozenset({"arena.audit", "audit", "ARENA_AUDIT"}),
    Persona.RECONCILIATION: frozenset({"arena.reconciliation", "reconciliation", "ARENA_RECONCILIATION"}),
    Persona.TECHNICAL_OPERATIONS: frozenset({"arena.tech-ops", "technical_operations", "ARENA_TECHNICAL_OPERATIONS"}),
    Persona.PLATFORM_OPERATIONS: frozenset({"arena.platform-ops", "platform_operations", "ARENA_PLATFORM_OPERATIONS"}),
    Persona.SUPER_ADMIN: frozenset({"arena.super-admin", "superadmin", "super_admin", "ARENA_SUPER_ADMIN"}),
}


def personas_from_claims(claims: Optional[Dict[str, Any]]) -> FrozenSet[Persona]:
    """Map verified JWT claims to Arena personas. Unverified → UNPROVISIONED."""
    if not claims or not claims.get("verified"):
        return frozenset({Persona.UNPROVISIONED})
    tokens = set()
    for key in ("roles", "groups"):
        raw = claims.get(key) or []
        tokens.update(str(r).lower() for r in (raw if isinstance(raw, list) else [raw]))
    scp = claims.get("scp") or ""
    tokens.update(s.lower() for s in str(scp).split())
    out = {p for p, aliases in _ROLE_ALIASES.items() if tokens & {a.lower() for a in aliases}}
    return frozenset(out) if out else frozenset({Persona.UNPROVISIONED})


def workspaces_for(personas: FrozenSet[Persona]) -> Dict[str, Dict[str, Any]]:
    if Persona.SUPER_ADMIN in personas:
        return dict(WORKSPACES)
    return {k: v for k, v in WORKSPACES.items() if personas & v["personas"]}


def can_access_workspace(personas: FrozenSet[Persona], workspace: str) -> bool:
    ws = WORKSPACES.get(workspace)
    if not ws:
        return False
    return Persona.SUPER_ADMIN in personas or bool(personas & ws["personas"])
