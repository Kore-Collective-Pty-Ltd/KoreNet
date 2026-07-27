"""
KCM1 Launch Orchestrator — shadow-mode go-live readiness for the QFCE.

This closes the ``kcm1`` gap in
``korenet_infrastructure.orchestration.globalpipelines_orchestrator``, which
probes for this module to confirm the KCM1 integration point is present.

It is the Python counterpart of ``KCM1_LAUNCH/app/orchestrator.js``: it proves
the ten Quantum Financial Control Engine activation invariants hold, in the
same fixed, safe order, and returns a GO / NO-GO verdict.

**No financial execution.** Every check here models and validates a subsystem;
none of them move value. The governed PRODUCTION go-live (real money movement)
runs only via ``POST /api/korenet/orchestrator/kcm1-go-live`` behind the
fail-closed PNR preflight gate — this module can only *propose* it, never
invoke it.

Activation order (mirrors ``orchestrator.js`` exactly; EventBus enforcement runs
early so error routing is guaranteed for everything after it, compliance gates
before "live", and monitoring is last so it observes the fully-activated stack).

The three cross-cutting rules asserted are the real fail-closed KCM1 rules:
  * **crypto rule** — crypto settles to a WALLET only, never directly onto a card.
  * **card funding rule** — cards are funded by a wallet LOAD (convert -> load),
    never from a raw crypto balance.
  * **banking rule** — withdrawals are self-only and name-matched.

Fail-closed: a violated invariant produces NO-GO with the specific violation
recorded and an event routed to its mapped topic (NO_SILENT_FAILURES). The
verdict is never upgraded to GO on missing evidence — an unverifiable subsystem
is reported as such, not assumed healthy.
"""

from __future__ import annotations

import json
import logging
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Callable, Dict, List, Optional

logger = logging.getLogger("KoreNet.Kcm1LaunchOrchestrator")

SOURCE = "kcm1-launch-orchestrator"
INFRA_TOPIC = "korenet-infrastructure-errors"
COMPLIANCE_TOPIC = "korenet-compliance-errors"
VAULT_TOPIC = "korenet-vault-errors"

GO_LIVE_RUNBOOK = "RB-KCM1-GO-LIVE-001"
GO_LIVE_ENDPOINT = "POST /api/korenet/orchestrator/kcm1-go-live"

# Fixed activation order - mirrors KCM1_LAUNCH/app/orchestrator.js.
SEQUENCE: tuple[str, ...] = (
    "SECURITY_INITIALIZATION",
    "INFRASTRUCTURE_PRECHECK",
    "EVENTBUS_ENFORCEMENT",
    "VAULT_SYSTEM_ACTIVATION",
    "TREASURY_LIQUIDITY_ENGINE",
    "CRYPTO_ENGINE_ACTIVATION",
    "CARD_SYSTEM_ACTIVATION",
    "BANKING_RAILS_ACTIVATION",
    "COMPLIANCE_ENGINE",
    "MONITORING_SYSTEM",
)

# All five error topics must be registered before any subsystem is activated.
REQUIRED_TOPICS: tuple[str, ...] = (
    "korenet-payment-errors",
    "korenet-settlement-errors",
    "korenet-compliance-errors",
    "korenet-infrastructure-errors",
    "korenet-vault-errors",
)

# Vault classes that must exist and stay segregated.
REQUIRED_VAULTS: tuple[str, ...] = (
    "M1",
    "M2",
    "M3",
    "M4",
    "LOCKED",
    "SETTLEMENT",
    "FX_POOL",
    "RISK_RESERVE",
    "PREFUND",
)


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


@dataclass
class RunbookResult:
    """Outcome of one activation runbook (shadow-mode)."""

    name: str
    status: str = "PASS"  # PASS | FAIL | UNVERIFIED
    violations: List[str] = field(default_factory=list)
    checked_at: str = field(default_factory=_now_iso)

    def fail(self, violation: str) -> "RunbookResult":
        self.status = "FAIL"
        self.violations.append(violation)
        return self

    def unverified(self, reason: str) -> "RunbookResult":
        # Never upgrade to PASS on missing evidence.
        if self.status != "FAIL":
            self.status = "UNVERIFIED"
        self.violations.append(reason)
        return self

    def to_dict(self) -> Dict[str, Any]:
        return {
            "runbook": self.name,
            "status": self.status,
            "violations": list(self.violations),
            "checkedAt": self.checked_at,
        }


class Kcm1LaunchOrchestrator:
    """Shadow-mode KCM1 activation verifier and gated go-live proposer."""

    def __init__(
        self,
        state: Optional[Dict[str, Any]] = None,
        *,
        event_sink: Optional[Callable[[Dict[str, Any]], None]] = None,
    ) -> None:
        # ``state`` is the subsystem evidence bundle. None => nothing can be
        # verified, and every runbook reports UNVERIFIED rather than PASS.
        self._state = state or {}
        self._event_sink = event_sink
        self._results: List[RunbookResult] = []

    # -- events ----------------------------------------------------------- #
    def _emit(
        self,
        event_type: str,
        *,
        correlation_id: str,
        severity: str = "LOW",
        audit_topic: Optional[str] = None,
        data: Optional[Dict[str, Any]] = None,
    ) -> None:
        event = {
            "eventType": event_type,
            "correlationId": correlation_id,
            "timestamp": _now_iso(),
            "source": SOURCE,
            "severity": severity,
            "auditTopic": audit_topic,
            "data": data or {},
        }
        if severity in ("HIGH", "CRITICAL"):
            logger.warning(json.dumps(event))
        else:
            logger.info(json.dumps(event))
        if self._event_sink is not None:
            try:
                self._event_sink(event)
            except Exception:  # pragma: no cover
                logger.exception("kcm1 event sink failed")

    # -- evidence helpers -------------------------------------------------- #
    def _section(self, key: str) -> Optional[Dict[str, Any]]:
        value = self._state.get(key)
        return value if isinstance(value, dict) else None

    # -- the ten activation runbooks --------------------------------------- #
    def _security_initialization(self) -> RunbookResult:
        r = RunbookResult("SECURITY_INITIALIZATION")
        sec = self._section("security")
        if sec is None:
            return r.unverified("no security evidence supplied")
        if not sec.get("mtlsEnabled"):
            r.fail("mTLS must be enabled before activation")
        if not sec.get("secretsFromKeyVault"):
            r.fail("all secrets must resolve from Key Vault (no inline secrets)")
        return r

    def _infrastructure_precheck(self) -> RunbookResult:
        r = RunbookResult("INFRASTRUCTURE_PRECHECK")
        infra = self._section("infrastructure")
        if infra is None:
            return r.unverified("no infrastructure evidence supplied")
        unhealthy = [
            name
            for name, healthy in (infra.get("services") or {}).items()
            if not healthy
        ]
        if unhealthy:
            r.fail(f"unhealthy services: {', '.join(sorted(unhealthy))}")
        return r

    def _eventbus_enforcement(self) -> RunbookResult:
        r = RunbookResult("EVENTBUS_ENFORCEMENT")
        bus = self._section("eventbus")
        if bus is None:
            return r.unverified("no eventbus evidence supplied")
        registered = set(bus.get("topics") or [])
        missing = [t for t in REQUIRED_TOPICS if t not in registered]
        if missing:
            r.fail(f"error topics not registered: {', '.join(missing)}")
        return r

    def _vault_system_activation(self) -> RunbookResult:
        r = RunbookResult("VAULT_SYSTEM_ACTIVATION")
        vaults = self._section("vaults")
        if vaults is None:
            return r.unverified("no vault evidence supplied")
        present = set(vaults.get("classes") or [])
        missing = [v for v in REQUIRED_VAULTS if v not in present]
        if missing:
            r.fail(f"vault classes missing: {', '.join(missing)}")
        # Segregation invariant: user funds must never equal treasury funds.
        if vaults.get("userFundsSegregated") is not True:
            r.fail("user funds must be segregated from treasury funds")
        # The sanctioned bridge must be the ONLY cross-class path.
        paths = list(vaults.get("crossClassPaths") or [])
        unsanctioned = [p for p in paths if p != vaults.get("sanctionedBridge")]
        if unsanctioned:
            r.fail(
                "unsanctioned cross-class vault path(s): "
                + ", ".join(sorted(str(p) for p in unsanctioned))
            )
        return r

    def _treasury_liquidity_engine(self) -> RunbookResult:
        r = RunbookResult("TREASURY_LIQUIDITY_ENGINE")
        treasury = self._section("treasury")
        if treasury is None:
            return r.unverified("no treasury evidence supplied")
        if not treasury.get("routerDeterministic"):
            r.fail("liquidity router must be deterministic")
        if not treasury.get("routerFailClosed"):
            r.fail("liquidity router must be fail-closed")
        return r

    def _crypto_engine_activation(self) -> RunbookResult:
        r = RunbookResult("CRYPTO_ENGINE_ACTIVATION")
        crypto = self._section("crypto")
        if crypto is None:
            return r.unverified("no crypto evidence supplied")
        for required in (
            "walletsReady",
            "listenersReady",
            "amlReady",
            "priceFeedsReady",
        ):
            if not crypto.get(required):
                r.fail(f"crypto subsystem not ready: {required}")
        # Crypto rule: crypto settles to WALLET only, never directly to a card.
        destination = crypto.get("settlementDestination")
        if destination != "WALLET":
            r.fail(
                "crypto rule violated: crypto must settle to WALLET only "
                f"(received: {destination!r})"
            )
        return r

    def _card_system_activation(self) -> RunbookResult:
        r = RunbookResult("CARD_SYSTEM_ACTIVATION")
        cards = self._section("cards")
        if cards is None:
            return r.unverified("no card evidence supplied")
        if not cards.get("issuingReady"):
            r.fail("card issuing not ready")
        # Card funding rule: convert -> load, never a raw crypto balance.
        funding = cards.get("fundingPath")
        if funding != "CONVERT_THEN_LOAD":
            r.fail(
                "card funding rule violated: cards must be funded by wallet LOAD "
                f"(convert -> load), received: {funding!r}"
            )
        if cards.get("directCryptoFundingBlocked") is not True:
            r.fail("direct crypto card funding must be blocked")
        return r

    def _banking_rails_activation(self) -> RunbookResult:
        r = RunbookResult("BANKING_RAILS_ACTIVATION")
        banking = self._section("banking")
        if banking is None:
            return r.unverified("no banking evidence supplied")
        # Banking compliance: withdrawals are self-only and name-matched.
        if banking.get("withdrawalsSelfOnly") is not True:
            r.fail("banking rule violated: withdrawals must be self-only")
        if banking.get("nameMatchEnforced") is not True:
            r.fail("banking rule violated: withdrawals must be name-matched")
        if not banking.get("railDetectionReady"):
            r.fail("rail detection not ready")
        return r

    def _compliance_engine(self) -> RunbookResult:
        r = RunbookResult("COMPLIANCE_ENGINE")
        compliance = self._section("compliance")
        if compliance is None:
            return r.unverified("no compliance evidence supplied")
        for gate in ("amlReady", "kycReady", "sanctionsScreeningReady"):
            if not compliance.get(gate):
                r.fail(f"compliance gate not ready: {gate}")
        return r

    def _monitoring_system(self) -> RunbookResult:
        r = RunbookResult("MONITORING_SYSTEM")
        monitoring = self._section("monitoring")
        if monitoring is None:
            return r.unverified("no monitoring evidence supplied")
        if not monitoring.get("metricsReady"):
            r.fail("metrics pipeline not ready")
        if not monitoring.get("alertingReady"):
            r.fail("alerting not ready")
        return r

    def _runbook(self, name: str) -> Callable[[], RunbookResult]:
        mapping: Dict[str, Callable[[], RunbookResult]] = {
            "SECURITY_INITIALIZATION": self._security_initialization,
            "INFRASTRUCTURE_PRECHECK": self._infrastructure_precheck,
            "EVENTBUS_ENFORCEMENT": self._eventbus_enforcement,
            "VAULT_SYSTEM_ACTIVATION": self._vault_system_activation,
            "TREASURY_LIQUIDITY_ENGINE": self._treasury_liquidity_engine,
            "CRYPTO_ENGINE_ACTIVATION": self._crypto_engine_activation,
            "CARD_SYSTEM_ACTIVATION": self._card_system_activation,
            "BANKING_RAILS_ACTIVATION": self._banking_rails_activation,
            "COMPLIANCE_ENGINE": self._compliance_engine,
            "MONITORING_SYSTEM": self._monitoring_system,
        }
        runbook = mapping.get(name)
        if runbook is None:  # pragma: no cover - SEQUENCE is a closed set
            raise KeyError(f"runbook not found or not callable: {name}")
        return runbook

    # -- verification ------------------------------------------------------ #
    async def verify_readiness(self) -> Dict[str, Any]:
        """Run all ten runbooks in order and return a GO / NO-GO verdict.

        Shadow-mode only: proves the invariants hold. It never activates a
        subsystem and never moves value.
        """
        correlation_id = str(uuid.uuid4())
        started_at = _now_iso()
        self._results = [self._runbook(name)() for name in SEQUENCE]

        failed = [r for r in self._results if r.status == "FAIL"]
        unverified = [r for r in self._results if r.status == "UNVERIFIED"]
        # GO requires every runbook to actually PASS - missing evidence is NO-GO.
        verdict = "GO" if not failed and not unverified else "NO-GO"

        report: Dict[str, Any] = {
            "source": SOURCE,
            "verdict": verdict,
            "correlationId": correlation_id,
            "sequence": list(SEQUENCE),
            "results": [r.to_dict() for r in self._results],
            "passed": len(self._results) - len(failed) - len(unverified),
            "failed": len(failed),
            "unverified": len(unverified),
            "financialExecution": False,
            "startedAt": started_at,
            "completedAt": _now_iso(),
        }

        if verdict == "GO":
            self._emit(
                "korenet.kcm1.readiness.go.v1",
                correlation_id=correlation_id,
                data={"passed": report["passed"]},
            )
        else:
            # NO_SILENT_FAILURES: route violations to their mapped topic.
            violations = [
                {"runbook": r.name, "violations": r.violations}
                for r in failed + unverified
            ]
            topic = INFRA_TOPIC
            names = {r.name for r in failed}
            if "VAULT_SYSTEM_ACTIVATION" in names:
                topic = VAULT_TOPIC
            elif "COMPLIANCE_ENGINE" in names:
                topic = COMPLIANCE_TOPIC
            self._emit(
                "korenet.kcm1.readiness.nogo.v1",
                correlation_id=correlation_id,
                severity="HIGH",
                audit_topic=topic,
                data={"violations": violations},
            )
        return report

    # -- governed proposal (never executed here) ---------------------------- #
    def propose_go_live_runbook(
        self, readiness: Optional[Dict[str, Any]] = None
    ) -> Dict[str, Any]:
        """Propose the PNR-gated production go-live. Never invokes it.

        A proposal is only issued for a GO verdict: arming a go-live on an
        unproven stack is refused outright (fail-closed).
        """
        report = readiness or {}
        verdict = report.get("verdict")
        if verdict != "GO":
            return {
                "proposed": False,
                "reason": (
                    "refused: KCM1 readiness verdict is "
                    f"{verdict or 'UNKNOWN'} - a signed GO verdict is required"
                ),
                "source": SOURCE,
                "refusedAt": _now_iso(),
            }
        return {
            "proposed": True,
            "proposalId": str(uuid.uuid4()),
            "runbookId": GO_LIVE_RUNBOOK,
            "endpoint": GO_LIVE_ENDPOINT,
            "executed": False,
            "requiresConfirmationPhrase": (
                f"CONFIRM RUNBOOK EXECUTION: {GO_LIVE_RUNBOOK}"
            ),
            "gate": "runbook-executor + PNR preflight (fail-closed)",
            "note": (
                "Production go-live moves real value. This orchestrator "
                "proposes only; a human operator must confirm."
            ),
            "readinessCorrelationId": report.get("correlationId"),
            "proposedAt": _now_iso(),
            "source": SOURCE,
        }

    def status(self) -> Dict[str, Any]:
        """Read-only orchestrator status (safe to call at any time)."""
        return {
            "source": SOURCE,
            "sequenceLength": len(SEQUENCE),
            "requiredTopics": list(REQUIRED_TOPICS),
            "requiredVaults": list(REQUIRED_VAULTS),
            "lastResults": [r.to_dict() for r in self._results],
            "financialExecution": False,
            "gatedRunbook": GO_LIVE_RUNBOOK,
            "checkedAt": _now_iso(),
        }
