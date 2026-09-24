"""Agent Identity Registry for KoreNet (Enhancement #7, Rank 3).

Authoritative registry of fleet agent identities, tiers, roles, cert thumbprints,
LICK key refs, and tool grants. It is the *subject* database for the Policy-as-Code
Engine (#21) and ABAC (#61): ``authz_input`` produces exactly the input shape the
OPA ``korenet.authz`` policy consumes (``actor.tier`` / ``actor.role`` / ``action``).

Doctrine:
  - FAIL-CLOSED: an unknown, suspended, or revoked agent NEVER attests and NEVER
    yields an authz input (raises) — deny is the only safe default.
  - APPEND-ONLY + ANCHORED: every register / revoke / suspend / grant mutation is
    committed to a KoreID hash-chain (NO_SIGNATURE_NO_TRUST); the chain is
    tamper-evident and independently verifiable.
  - LEAST PRIVILEGE: a tool grant is scoped READ|WRITE and may be flagged ``gated``
    (state-change tools always route through the runbook confirmation gate).
  - DRIFT DETECTION: ``detect_drift`` reconciles the registry against the fleet
    source-of-truth (config/fleet/*.option3.yaml) and reports divergence.

Pure standard library, deterministic, offline-testable.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Dict, List, Mapping, Optional, Sequence

try:
    import koreid  # services/shared on sys.path (tests + runtime)
except ImportError:  # pragma: no cover - package-style import fallback
    from . import koreid  # type: ignore[no-redef]

__all__ = [
    "IdentityError",
    "ToolGrant",
    "AgentIdentity",
    "AgentRegistry",
    "VALID_TIERS",
    "VALID_STATES",
]

_TYPE = "AGT"
_DOMAIN = "IDENT"

# Sovereignty tiers, lowest -> highest (AGENTS.md: uniform quantum-sovereign floor).
VALID_TIERS = ("standard", "sovereign", "master-sovereign", "quantum-sovereign")
_TIER_RANK = {tier: rank for rank, tier in enumerate(VALID_TIERS)}

VALID_STATES = ("active", "suspended", "revoked")
VALID_ACCESS = ("READ", "WRITE")


class IdentityError(ValueError):
    """Raised on invalid identity input or a fail-closed access attempt."""


@dataclass(frozen=True)
class ToolGrant:
    """A single scoped tool grant for an agent."""

    tool: str
    access: str = "READ"
    gated: bool = False

    def __post_init__(self) -> None:
        if not self.tool or not isinstance(self.tool, str):
            raise IdentityError("tool grant requires a non-empty tool name")
        if self.access not in VALID_ACCESS:
            raise IdentityError(
                f"grant access must be one of {VALID_ACCESS}, got {self.access!r}"
            )

    def as_dict(self) -> Dict[str, object]:
        return {"tool": self.tool, "access": self.access, "gated": self.gated}


@dataclass
class AgentIdentity:
    """A fleet agent's registered identity surface."""

    agent_id: str
    display_name: str
    tier: str
    role: str
    jwt_sub: str
    cert_thumbprint: str
    lick_key_ref: str
    authority: str = "standard"
    state: str = "active"
    grants: Dict[str, ToolGrant] = field(default_factory=dict)
    anchor_id: Optional[str] = None

    def committed_payload(self) -> Dict[str, object]:
        """The content committed to the KoreID anchor (excludes the anchor id)."""
        return {
            "agentId": self.agent_id,
            "displayName": self.display_name,
            "tier": self.tier,
            "role": self.role,
            "jwtSub": self.jwt_sub,
            "certThumbprint": self.cert_thumbprint,
            "lickKeyRef": self.lick_key_ref,
            "authority": self.authority,
            "state": self.state,
            "grants": sorted(g.as_dict() for g in self.grants.values()),  # type: ignore[type-var]
        }


def _now(when: Optional[datetime]) -> datetime:
    return (when or datetime.now(timezone.utc)).astimezone(timezone.utc)


class AgentRegistry:
    """In-memory, append-only, KoreID-anchored agent identity registry."""

    def __init__(self) -> None:
        self._agents: Dict[str, AgentIdentity] = {}
        self._chain_head: str = koreid.GENESIS_ROOT
        self._log: List[Dict[str, object]] = []

    # -- internal ----------------------------------------------------------

    def _anchor(self, event: str, payload: Mapping[str, object], when: datetime) -> str:
        record = {"event": event, "at": when.isoformat(), "payload": dict(payload)}
        anchor_id = koreid.mint(
            _TYPE, _DOMAIN, record, parent=self._chain_head, when=when
        )
        self._chain_head = anchor_id
        self._log.append({"anchorId": anchor_id, **record})
        return anchor_id

    def _require(self, agent_id: str) -> AgentIdentity:
        agent = self._agents.get(agent_id)
        if agent is None:
            raise IdentityError(f"unknown agent: {agent_id!r}")
        return agent

    # -- registration ------------------------------------------------------

    def register(self, agent: AgentIdentity, *, when: Optional[datetime] = None) -> str:
        """Register a new agent and anchor it. Fails if the id already exists."""
        if agent.agent_id in self._agents:
            raise IdentityError(f"agent already registered: {agent.agent_id!r}")
        if agent.tier not in VALID_TIERS:
            raise IdentityError(
                f"tier must be one of {VALID_TIERS}, got {agent.tier!r}"
            )
        if agent.state not in VALID_STATES:
            raise IdentityError(
                f"state must be one of {VALID_STATES}, got {agent.state!r}"
            )
        for required in (
            "agent_id",
            "role",
            "jwt_sub",
            "cert_thumbprint",
            "lick_key_ref",
        ):
            if not getattr(agent, required):
                raise IdentityError(f"agent field {required!r} is required")
        ts = _now(when)
        agent.anchor_id = self._anchor("registered", agent.committed_payload(), ts)
        self._agents[agent.agent_id] = agent
        return agent.anchor_id

    def get(self, agent_id: str) -> Optional[AgentIdentity]:
        return self._agents.get(agent_id)

    def list_agents(self) -> List[str]:
        return sorted(self._agents)

    # -- attestation (fail-closed) ----------------------------------------

    def attest(self, agent_id: str, jwt_sub: str, cert_thumbprint: str) -> bool:
        """Verify a caller's identity. Fail-closed: never raises, returns False on
        any mismatch, unknown agent, or non-active state."""
        agent = self._agents.get(agent_id)
        if agent is None or agent.state != "active":
            return False
        return agent.jwt_sub == jwt_sub and agent.cert_thumbprint == cert_thumbprint

    # -- lifecycle transitions (anchored) ---------------------------------

    def revoke(
        self,
        agent_id: str,
        actor_sub: str,
        reason: str,
        *,
        when: Optional[datetime] = None,
    ) -> str:
        agent = self._require(agent_id)
        agent.state = "revoked"
        agent.grants.clear()  # revocation removes all access
        ts = _now(when)
        agent.anchor_id = self._anchor(
            "revoked",
            {"agentId": agent_id, "actorSub": actor_sub, "reason": reason},
            ts,
        )
        return agent.anchor_id

    def suspend(
        self,
        agent_id: str,
        actor_sub: str,
        reason: str,
        *,
        when: Optional[datetime] = None,
    ) -> str:
        agent = self._require(agent_id)
        if agent.state == "revoked":
            raise IdentityError("cannot suspend a revoked agent")
        agent.state = "suspended"
        ts = _now(when)
        agent.anchor_id = self._anchor(
            "suspended",
            {"agentId": agent_id, "actorSub": actor_sub, "reason": reason},
            ts,
        )
        return agent.anchor_id

    def reactivate(
        self, agent_id: str, actor_sub: str, *, when: Optional[datetime] = None
    ) -> str:
        agent = self._require(agent_id)
        if agent.state != "suspended":
            raise IdentityError("only a suspended agent can be reactivated")
        agent.state = "active"
        ts = _now(when)
        agent.anchor_id = self._anchor(
            "reactivated", {"agentId": agent_id, "actorSub": actor_sub}, ts
        )
        return agent.anchor_id

    # -- tool grants -------------------------------------------------------

    def grant_tool(
        self, agent_id: str, grant: ToolGrant, *, when: Optional[datetime] = None
    ) -> str:
        agent = self._require(agent_id)
        if agent.state != "active":
            raise IdentityError("cannot grant a tool to a non-active agent")
        agent.grants[grant.tool] = grant
        ts = _now(when)
        return self._anchor(
            "tool_granted", {"agentId": agent_id, **grant.as_dict()}, ts
        )

    def revoke_tool(
        self, agent_id: str, tool: str, *, when: Optional[datetime] = None
    ) -> str:
        agent = self._require(agent_id)
        agent.grants.pop(tool, None)
        ts = _now(when)
        return self._anchor("tool_revoked", {"agentId": agent_id, "tool": tool}, ts)

    def has_tool(self, agent_id: str, tool: str, access: str = "READ") -> bool:
        """Fail-closed tool check: only an active agent with a matching (or higher)
        grant returns True. A WRITE grant satisfies a READ check; not vice versa."""
        if access not in VALID_ACCESS:
            return False
        agent = self._agents.get(agent_id)
        if agent is None or agent.state != "active":
            return False
        grant = agent.grants.get(tool)
        if grant is None:
            return False
        if access == "READ":
            return True  # any grant (READ or WRITE) permits READ
        return grant.access == "WRITE"

    def tier_at_least(self, agent_id: str, minimum: str) -> bool:
        """True iff the agent's tier >= minimum (fail-closed on unknown)."""
        agent = self._agents.get(agent_id)
        if agent is None or agent.state != "active" or minimum not in _TIER_RANK:
            return False
        return _TIER_RANK[agent.tier] >= _TIER_RANK[minimum]

    # -- policy bridge (feeds OPA korenet.authz, enhancement #21) ----------

    def authz_input(
        self,
        agent_id: str,
        action_name: str,
        *,
        money_movement: bool = False,
        resource: Optional[Mapping[str, object]] = None,
    ) -> Dict[str, object]:
        """Build the OPA policy input for an active agent. FAIL-CLOSED: raises for an
        unknown/non-active agent so a caller can never accidentally authorize one."""
        agent = self._require(agent_id)
        if agent.state != "active":
            raise IdentityError(
                f"agent {agent_id!r} is not active (state={agent.state})"
            )
        payload: Dict[str, object] = {
            "actor": {
                "sub": agent.jwt_sub,
                "tier": agent.tier,
                "role": agent.role,
                "authority": agent.authority,
            },
            "action": {"name": action_name, "money_movement": bool(money_movement)},
        }
        if resource is not None:
            payload["resource"] = dict(resource)
        return payload

    # -- drift detection vs fleet source-of-truth --------------------------

    def detect_drift(
        self, expected: Mapping[str, Mapping[str, str]]
    ) -> List[Dict[str, str]]:
        """Reconcile against a fleet mapping ``{agent_id: {tier, role, ...}}``.

        Returns a list of divergence records (missing agents, extra agents, or field
        mismatches). An empty list means the registry matches the source-of-truth.
        """
        drift: List[Dict[str, str]] = []
        for agent_id, want in expected.items():
            agent = self._agents.get(agent_id)
            if agent is None:
                drift.append({"agentId": agent_id, "kind": "missing_in_registry"})
                continue
            for field_name, want_value in want.items():
                have_value = getattr(agent, field_name, None)
                if have_value != want_value:
                    drift.append(
                        {
                            "agentId": agent_id,
                            "kind": "field_mismatch",
                            "field": field_name,
                            "expected": str(want_value),
                            "actual": str(have_value),
                        }
                    )
        for agent_id in self._agents:
            if agent_id not in expected:
                drift.append({"agentId": agent_id, "kind": "extra_in_registry"})
        return drift

    # -- audit chain -------------------------------------------------------

    @property
    def chain_head(self) -> str:
        return self._chain_head

    def audit_log(self) -> Sequence[Dict[str, object]]:
        return tuple(self._log)

    def verify_chain(self) -> bool:
        """Recompute the KoreID hash-chain end-to-end; True iff untampered."""
        parent = koreid.GENESIS_ROOT
        for entry in self._log:
            anchor_id = entry["anchorId"]
            record = {
                "event": entry["event"],
                "at": entry["at"],
                "payload": entry["payload"],
            }
            when = datetime.fromisoformat(str(entry["at"]))
            expected = koreid.mint(_TYPE, _DOMAIN, record, parent=parent, when=when)
            if expected != anchor_id:
                return False
            parent = str(anchor_id)
        return parent == self._chain_head
