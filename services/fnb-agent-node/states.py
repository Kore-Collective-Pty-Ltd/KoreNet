"""Deterministic FNB readiness state machine.

The state is DERIVED from measured checks. There is no setter, no override, and
no path that reaches PRODUCTION_READY without every required dependency having
actually passed. This module is pure — it performs no I/O — so the mapping from
evidence to state is unit-testable and cannot drift from what the probes saw.

Ordering matters: the states form a ladder, and the reported state is the
highest rung whose *entire* prefix is satisfied. That is what makes the result
honest — a green Service Bus check cannot mask a missing credential, because
SERVICEBUS_READY sits above CREDENTIAL_PENDING on the same ladder.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
from typing import Dict, List, Mapping, Optional, Sequence


class State(str, Enum):
    NOT_CONFIGURED = "NOT_CONFIGURED"
    CONFIGURED = "CONFIGURED"
    CREDENTIAL_PENDING = "CREDENTIAL_PENDING"
    ENDPOINT_PENDING = "ENDPOINT_PENDING"
    NETWORK_BLOCKED = "NETWORK_BLOCKED"
    AUTH_PENDING = "AUTH_PENDING"
    NODE_REACHABLE = "NODE_REACHABLE"
    BANK_AGENT_REACHABLE = "BANK_AGENT_REACHABLE"
    VAULT_READY = "VAULT_READY"
    LEDGER_READY = "LEDGER_READY"
    SERVICEBUS_READY = "SERVICEBUS_READY"
    SYNC_READY = "SYNC_READY"
    PRODUCTION_READY = "PRODUCTION_READY"
    DEGRADED = "DEGRADED"
    FAILED = "FAILED"


class Verdict(str, Enum):
    PASS = "PASS"
    FAIL = "FAIL"
    PENDING = "PENDING"
    BLOCKED = "BLOCKED"
    SKIPPED = "SKIPPED"
    UNKNOWN = "UNKNOWN"


@dataclass(frozen=True)
class Check:
    """One measured fact. ``evidence`` must be observed, never assumed."""

    name: str
    verdict: Verdict
    detail: str
    evidence: Optional[Dict[str, object]] = None

    @property
    def ok(self) -> bool:
        return self.verdict is Verdict.PASS

    def as_dict(self) -> Dict[str, object]:
        out: Dict[str, object] = {
            "check": self.name,
            "verdict": self.verdict.value,
            "detail": self.detail,
        }
        if self.evidence:
            out["evidence"] = self.evidence
        return out


# Check names are the contract between probe.py and this module.
CONFIGURATION = "configuration"
ENDPOINT = "endpoint"
DNS = "dns"
NETWORK = "network"
TLS = "tls"
CERTIFICATE_CHAIN = "certificateChain"
MTLS = "mtls"
CREDENTIALS = "credentials"
AUTHENTICATION = "authentication"
CLOCK = "clock"
NODE = "korenetNode"
BANK_AGENT = "bankAgentNode"
VAULT = "vault"
PRIMARY_LEDGER = "primaryLedger"
SHADOW_LEDGER = "shadowLedger"
SERVICE_BUS = "serviceBus"
LEDGER_SYNC = "ledgerSync"
RECONCILIATION = "reconciliation"
MONITORING = "monitoring"
AUDIT = "audit"
DEPLOYMENT = "deployment"

# The ladder. Each rung names the checks that must PASS to stand on it. A rung is
# only reachable when every rung beneath it is also satisfied.
_LADDER: Sequence[tuple] = (
    (State.CONFIGURED, (CONFIGURATION,)),
    (State.NODE_REACHABLE, (NODE, DEPLOYMENT)),
    (State.SERVICEBUS_READY, (SERVICE_BUS,)),
    (State.VAULT_READY, (VAULT,)),
    (State.LEDGER_READY, (PRIMARY_LEDGER, SHADOW_LEDGER)),
    # ENDPOINT belongs here, not merely in the narrative: without it there is no
    # bank to be reachable, and omitting it once let a fully-green fabric reach
    # PRODUCTION_READY with no FNB coordinates configured at all.
    (
        State.BANK_AGENT_REACHABLE,
        (ENDPOINT, BANK_AGENT, DNS, NETWORK, TLS, CERTIFICATE_CHAIN, CLOCK),
    ),
    (State.SYNC_READY, (LEDGER_SYNC, RECONCILIATION, MONITORING, AUDIT)),
    (State.PRODUCTION_READY, (CREDENTIALS, AUTHENTICATION, MTLS)),
)

# Checks whose failure is a hard stop rather than a lower rung.
_TERMINAL_ON_FAIL = (CONFIGURATION,)


@dataclass(frozen=True)
class Readiness:
    state: State
    checks: List[Check]
    blocking_gaps: List[str]

    @property
    def production_ready(self) -> bool:
        return self.state is State.PRODUCTION_READY

    def as_dict(self) -> Dict[str, object]:
        return {
            "state": self.state.value,
            "productionReady": self.production_ready,
            "checks": [c.as_dict() for c in self.checks],
            "blockingGaps": list(self.blocking_gaps),
        }


def _by_name(checks: Sequence[Check]) -> Mapping[str, Check]:
    return {c.name: c for c in checks}


def _gap(check: Check) -> str:
    return f"{check.name}: {check.detail}"


def evaluate(checks: Sequence[Check], *, production_enabled: bool = False) -> Readiness:
    """Derive the readiness state from measured checks.

    ``production_enabled`` is the operator's activation gate. It can only ever
    *withhold* PRODUCTION_READY — it can never grant it. A node whose checks all
    pass but which has not been activated reports SYNC_READY, which is the
    truthful "everything works, awaiting go-live" position.
    """
    index = _by_name(checks)
    gaps: List[str] = []

    for name in _TERMINAL_ON_FAIL:
        check = index.get(name)
        if check is not None and check.verdict is Verdict.FAIL:
            return Readiness(State.FAILED, list(checks), [_gap(check)])

    # A check that was never run is not a pass. Absent == UNKNOWN == not satisfied.
    def satisfied(name: str) -> bool:
        check = index.get(name)
        return check is not None and check.ok

    attained = State.NOT_CONFIGURED
    first_unmet: List[str] = []

    for rung, required in _LADDER:
        unmet = [n for n in required if not satisfied(n)]
        if unmet:
            first_unmet = unmet
            break
        attained = rung

    for name in first_unmet:
        check = index.get(name)
        gaps.append(_gap(check) if check is not None else f"{name}: not evaluated")

    # Anything that outright FAILED anywhere is reported, even on a rung we
    # already cleared — a passing ladder with a failing check is DEGRADED, not OK.
    failures = [c for c in checks if c.verdict is Verdict.FAIL]
    for check in failures:
        gap = _gap(check)
        if gap not in gaps:
            gaps.append(gap)

    state = _specialise(attained, index, failures)

    if state is State.PRODUCTION_READY and not production_enabled:
        state = State.SYNC_READY
        gaps.append(
            "productionEnabled: all checks pass; production operation awaits the "
            "operator activation gate (FNB_PRODUCTION_ENABLED)"
        )

    return Readiness(state, list(checks), gaps)


def _specialise(
    attained: State,
    index: Mapping[str, Check],
    failures: Sequence[Check],
) -> State:
    """Replace a bare ladder rung with the most specific truthful state.

    The ladder says *how far* we got. This says *why* we stopped, which is the
    part an operator can act on: "CREDENTIAL_PENDING" tells you to chase the
    bank, "NETWORK_BLOCKED" tells you to chase the firewall.
    """
    if attained is State.NOT_CONFIGURED:
        return State.NOT_CONFIGURED

    def verdict(name: str) -> Verdict:
        check = index.get(name)
        return check.verdict if check is not None else Verdict.UNKNOWN

    # Structural gaps first — they explain the others.
    if verdict(ENDPOINT) in (Verdict.PENDING, Verdict.FAIL, Verdict.UNKNOWN):
        return State.ENDPOINT_PENDING

    if verdict(NETWORK) in (Verdict.BLOCKED, Verdict.FAIL):
        return State.NETWORK_BLOCKED

    if verdict(CREDENTIALS) in (Verdict.PENDING, Verdict.FAIL):
        # Credentials absent is the single most common FNB state and must never
        # be reported as a generic failure — it is externally blocked on the bank.
        return State.CREDENTIAL_PENDING

    if verdict(AUTHENTICATION) in (Verdict.PENDING, Verdict.FAIL):
        return State.AUTH_PENDING

    if failures and attained is not State.PRODUCTION_READY:
        return State.DEGRADED

    return attained
