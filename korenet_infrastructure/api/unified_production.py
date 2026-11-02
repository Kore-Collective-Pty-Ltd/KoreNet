"""KORENET-UNIFIED-PRODUCTION-001 configuration evaluator (observe-only, fail-closed).

Consumes ``config/unified-production/korenet-unified-production-001.json`` —
the unified production configuration covering the Cards control authority
(card.korenet.cloud), CRM reference (crm.korenet.cloud), the KCM1 M1-M4
event-routing surface, and the MQSTA global orchestrator.

This module implements the configuration's *decision semantics* only:

- ``eventContract``    -> :meth:`UnifiedProductionConfig.validate_event`
- ``kcm1.routing``     -> :meth:`UnifiedProductionConfig.kcm1_route`
- ``moneyMovement``    -> :meth:`UnifiedProductionConfig.evaluate_money_movement`
- ``errorOrchestration`` -> :meth:`error_route` / :meth:`validate_error_event`
  / :meth:`sanitize_error`
- ``omegaTierOrchestration`` -> :meth:`omega_status` / :meth:`orchestration_sequence`
- ``productionReleaseGate``  -> :meth:`evaluate_release_gate`
- ``cardControls``     -> PAN masking, CVV result policy, action requirements,
  institutional-BIN checks, attestation outcome
- ``runbooks``         -> runbook index, rollback/security triggers
- ``testSafety``       -> :meth:`assert_test_safety`

Doctrine (fail-closed): NOTHING in this module executes payments, settlement,
vault movement, or card mutation. It only *evaluates*. The configuration's own
deploymentPolicy is explicit — ``prohibitConfigurationFromImplyingAuthorization:
true`` — so the mere presence of this file or a passing evaluation NEVER
authorizes production. Real money movement remains human/PNR-armed through the
existing go-live gate (``POST /api/korenet/orchestrator/kcm1-go-live``).

Pure standard library. Deterministic, offline-testable.
"""

from __future__ import annotations

import json
import os
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any, Dict, Iterable, List, Mapping, Optional, Sequence, Tuple

__all__ = [
    "UnifiedProductionError",
    "EventValidation",
    "MoneyMovementVerdict",
    "ReleaseGateVerdict",
    "OmegaStatus",
    "UnifiedProductionConfig",
    "default_config_path",
    "load_configuration",
    "CONFIGURATION_ID",
    "EXPECTED_SCHEMA_VERSION",
]

CONFIGURATION_ID = "KORENET-UNIFIED-PRODUCTION-001"
EXPECTED_SCHEMA_VERSION = "1.1"

# Decision constants for money movement.
RELEASE = "RELEASE"
HOLD = "HOLD"
FREEZE = "FREEZE"
QUERY_AND_RECONCILE = "QUERY_AND_RECONCILE"


class UnifiedProductionError(Exception):
    """Raised on configuration faults or fail-closed rejects. Fail-closed."""


def _utcnow() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def default_config_path() -> str:
    """Repo-relative path to the persisted unified production configuration."""
    here = os.path.dirname(os.path.abspath(__file__))
    repo_root = os.path.abspath(os.path.join(here, "..", ".."))
    return os.path.join(
        repo_root,
        "config",
        "unified-production",
        "korenet-unified-production-001.json",
    )


def load_configuration(path: Optional[str] = None) -> Dict[str, Any]:
    """Load the unified production configuration. Fail-closed."""
    p = path or default_config_path()
    if not os.path.exists(p):
        raise UnifiedProductionError(f"unified production configuration not found: {p}")
    with open(p, "r", encoding="utf-8") as fh:
        try:
            data = json.load(fh)
        except json.JSONDecodeError as exc:
            raise UnifiedProductionError(
                f"unified production configuration is not valid JSON: {exc}"
            ) from exc
    if not isinstance(data, dict):
        raise UnifiedProductionError(
            "unified production configuration must be an object"
        )
    return data


def _missing(value: Any) -> bool:
    """A field counts as missing when absent, None, or an empty string."""
    return value is None or (isinstance(value, str) and not value.strip())


def _deep_strip_prohibited(node: Any, prohibited: frozenset) -> Any:
    """Return a copy of ``node`` with prohibited keys removed at every depth."""
    if isinstance(node, dict):
        return {
            k: _deep_strip_prohibited(v, prohibited)
            for k, v in node.items()
            if k not in prohibited
        }
    if isinstance(node, list):
        return [_deep_strip_prohibited(v, prohibited) for v in node]
    return node


def _deep_find_prohibited(
    node: Any, prohibited: frozenset, path: str = ""
) -> List[str]:
    """Return ``path.key`` locations of prohibited keys present at any depth."""
    hits: List[str] = []
    if isinstance(node, dict):
        for k, v in node.items():
            here = f"{path}.{k}" if path else k
            if k in prohibited:
                hits.append(here)
            else:
                hits.extend(_deep_find_prohibited(v, prohibited, here))
    elif isinstance(node, list):
        for i, v in enumerate(node):
            hits.extend(_deep_find_prohibited(v, prohibited, f"{path}[{i}]"))
    return hits


@dataclass(frozen=True)
class EventValidation:
    """Result of validating an event against the eventContract."""

    valid: bool
    violations: Sequence[str]

    def as_dict(self) -> Dict[str, Any]:
        return {"valid": self.valid, "violations": list(self.violations)}


@dataclass(frozen=True)
class MoneyMovementVerdict:
    """Advisory money-movement decision. NEVER executes anything.

    ``RELEASE`` means *eligible for release* under the configuration's
    straight-through rule — an authorized human/PNR path still performs any
    real movement. ``HOLD`` / ``FREEZE`` scope to the affected transaction /
    account / card only, per the release gate policy.
    """

    decision: str  # RELEASE | HOLD | FREEZE | QUERY_AND_RECONCILE
    reasons: Sequence[str]
    audit_event: str
    correlation_id: str
    at: str

    def as_dict(self) -> Dict[str, Any]:
        return {
            "decision": self.decision,
            "reasons": list(self.reasons),
            "auditEvent": self.audit_event,
            "correlationId": self.correlation_id,
            "timestamp": self.at,
            "note": "advisory only; real movement remains human/PNR-armed",
        }


@dataclass(frozen=True)
class ReleaseGateVerdict:
    """Production release gate evaluation — observe-only."""

    status: str  # "PASS" | "NOT_MET"
    satisfied: Sequence[str]
    missing: Sequence[str]
    correlation_id: str
    at: str

    def as_dict(self) -> Dict[str, Any]:
        return {
            "status": self.status,
            "satisfied": list(self.satisfied),
            "missing": list(self.missing),
            "correlationId": self.correlation_id,
            "timestamp": self.at,
            "note": "observe-only; PASS does not itself authorize production",
        }


@dataclass(frozen=True)
class OmegaStatus:
    """OMEGA-tier capability verification posture."""

    declared: int
    mapped: int
    verified: int
    active: int
    activation_ready: bool

    def as_dict(self) -> Dict[str, Any]:
        return {
            "declared": self.declared,
            "mapped": self.mapped,
            "verified": self.verified,
            "active": self.active,
            "activationReady": self.activation_ready,
            "note": "mapped never implies verified",
        }


class UnifiedProductionConfig:
    """Fail-closed evaluator over KORENET-UNIFIED-PRODUCTION-001."""

    _REQUIRED_SECTIONS = (
        "eventContract",
        "kcm1",
        "cardControls",
        "moneyMovement",
        "omegaTierOrchestration",
        "errorOrchestration",
        "productionReleaseGate",
    )

    def __init__(self, config: Mapping[str, Any]) -> None:
        if not isinstance(config, Mapping):
            raise UnifiedProductionError("configuration must be a mapping")
        schema = config.get("schemaVersion")
        if schema != EXPECTED_SCHEMA_VERSION:
            raise UnifiedProductionError(
                f"unsupported schemaVersion: {schema!r} "
                f"(expected {EXPECTED_SCHEMA_VERSION!r})"
            )
        if config.get("configurationId") != CONFIGURATION_ID:
            raise UnifiedProductionError(
                f"unexpected configurationId: {config.get('configurationId')!r}"
            )
        for section in self._REQUIRED_SECTIONS:
            if not isinstance(config.get(section), Mapping):
                raise UnifiedProductionError(
                    f"configuration missing required section: {section}"
                )
        self._c: Mapping[str, Any] = config

    # -- raw section access -------------------------------------------------

    def section(self, name: str) -> Mapping[str, Any]:
        s = self._c.get(name)
        if not isinstance(s, Mapping):
            raise UnifiedProductionError(f"section absent or malformed: {name}")
        return s

    # -- production posture -------------------------------------------------

    def production_authorized(self) -> bool:
        """Reported production authorization state. The configuration alone can
        NEVER make this true (``prohibitConfigurationFromImplyingAuthorization``)
        — this only exposes the recorded flag for reporting; callers must treat
        False as the fail-closed default."""
        prod = self._c.get("production")
        if not isinstance(prod, Mapping):
            return False
        return bool(prod.get("authorized", False))

    # -- eventContract ------------------------------------------------------

    def validate_event(self, event: Any) -> EventValidation:
        """Validate an event envelope against ``eventContract``.

        Returns violations — never mutates the event. Every validation flag in
        the configuration maps to a concrete violation code; the caller rejects
        on ``valid is False`` (the configuration's reject* flags are all true).
        """
        contract = self.section("eventContract")
        required = contract.get("requiredFields") or []
        allowed_sources = set(contract.get("allowedSources") or [])
        allowed_statuses = set(contract.get("allowedStatuses") or [])
        rules = contract.get("validation") or {}

        if not isinstance(event, Mapping):
            return EventValidation(False, ("NOT_AN_OBJECT",))

        violations: List[str] = []
        missing_codes = {
            "source": "MISSING_SOURCE",
            "eventId": "MISSING_EVENT_ID",
            "correlationId": "MISSING_CORRELATION_ID",
            "idempotencyKey": "MISSING_IDEMPOTENCY_KEY",
        }
        for f in required:
            if _missing(event.get(f)):
                violations.append(missing_codes.get(f, f"MISSING_FIELD:{f}"))

        source = event.get("source")
        if not _missing(source):
            if rules.get("rejectUnknownSource", True) and source not in allowed_sources:
                violations.append("UNKNOWN_SOURCE")
        status = event.get("status")
        if not _missing(status):
            if (
                rules.get("rejectInvalidStatus", True)
                and status not in allowed_statuses
            ):
                violations.append("INVALID_STATUS")

        return EventValidation(not violations, tuple(violations))

    # -- kcm1 ---------------------------------------------------------------

    def kcm1_sections(self) -> Sequence[str]:
        return tuple(self.section("kcm1").get("sections") or ())

    def kcm1_heading_route(self, source: str) -> str:
        headings = self.section("kcm1").get("headings") or {}
        entry = headings.get(source)
        if not isinstance(entry, Mapping) or _missing(entry.get("route")):
            raise UnifiedProductionError(
                f"kcm1: no heading route for source {source!r} (fail-closed)"
            )
        return str(entry["route"])

    def kcm1_route(self, source: str, status: str) -> str:
        """Resolve the KCM1 presentation route for a source+status.

        Fail-closed: unknown source or status raises — there is no default
        route and no cross-routing between M1-M4.
        """
        routing = self.section("kcm1").get("routing") or {}
        per_source = routing.get(source)
        if not isinstance(per_source, Mapping):
            raise UnifiedProductionError(
                f"kcm1: unknown source {source!r} (fail-closed)"
            )
        route = per_source.get(status)
        if _missing(route):
            raise UnifiedProductionError(
                f"kcm1: no route for {source}/{status} (fail-closed)"
            )
        return str(route)

    # -- moneyMovement --------------------------------------------------------

    def money_movement_requirements(self) -> Sequence[str]:
        mm = self.section("moneyMovement")
        auto = mm.get("automaticRelease") or {}
        return tuple(auto.get("requirements") or ())

    def evaluate_money_movement(
        self,
        *,
        requirement_results: Mapping[str, bool],
        exceptions: Iterable[str] = (),
        status_known: bool = True,
        correlation_id: str = "",
    ) -> MoneyMovementVerdict:
        """Evaluate the straight-through release rule for one transaction.

        ``requirement_results`` maps the automaticRelease requirement names to
        their verification outcomes; a requirement that is absent or False
        blocks release (fail-closed). ``exceptions`` carries raised exception
        condition names; freeze conditions take precedence over hold
        conditions, and any unrecognized exception holds (fail-closed — an
        exception is never ignored). An unknown transaction state always
        resolves to QUERY_AND_RECONCILE — never release, never blind retry.
        """
        mm = self.section("moneyMovement")
        controls = mm.get("exceptionControls") or {}
        hold_conditions = set(controls.get("holdConditions") or [])
        freeze_conditions = set(controls.get("freezeConditions") or [])
        unknown = mm.get("unknownTransactionState") or {}
        audit = mm.get("audit") or {}
        at = _utcnow()

        def _verdict(
            decision: str, reasons: List[str], audit_flag: str
        ) -> MoneyMovementVerdict:
            audit_event = (
                audit_flag if audit.get("enabled") and audit.get(audit_flag) else ""
            )
            return MoneyMovementVerdict(
                decision=decision,
                reasons=tuple(reasons),
                audit_event=audit_event,
                correlation_id=correlation_id,
                at=at,
            )

        raised = {str(e) for e in exceptions}

        # 1. Unknown state -> query & reconcile, never release / blind retry.
        if not status_known:
            return _verdict(
                QUERY_AND_RECONCILE,
                [
                    str(unknown.get("action") or QUERY_AND_RECONCILE),
                    "release_on_unknown_state=false",
                    "blind_retry_on_unknown_state=false",
                ],
                "auditReconciliation",
            )

        # 2. Confirmed security compromise -> freeze affected scope only.
        froze = sorted(raised & freeze_conditions)
        if froze:
            return _verdict(
                FREEZE, froze + ["FREEZE_AFFECTED_SCOPE_ONLY"], "auditFreeze"
            )

        # 3. Any hold-condition or unrecognized exception -> hold this txn only.
        held = sorted(raised & hold_conditions)
        unrecognized = sorted(raised - hold_conditions - freeze_conditions)
        reasons = held + [f"UNRECOGNIZED_EXCEPTION:{e}" for e in unrecognized]
        if reasons:
            return _verdict(HOLD, reasons, "auditHold")

        # 4. All automatic-release requirements must be present and True.
        failed = [
            name
            for name in self.money_movement_requirements()
            if requirement_results.get(name) is not True
        ]
        if failed:
            return _verdict(
                HOLD,
                [f"REQUIREMENT_NOT_MET:{n}" for n in failed],
                "auditHold",
            )

        return _verdict(RELEASE, ["ALL_REQUIREMENTS_PASS"], "auditRelease")

    # -- errorOrchestration ---------------------------------------------------

    def error_route(self, category: str) -> Dict[str, str]:
        """Resolve the Service Bus topic + Teams channel for an error category.

        Fail-closed: an unknown category raises — errors are never silently
        dropped or sent to a default sink.
        """
        eo = self.section("errorOrchestration")
        topics = ((eo.get("eventBus") or {}).get("topics")) or {}
        channels = ((eo.get("teams") or {}).get("channels")) or {}
        topic = topics.get(category)
        channel = channels.get(category)
        if _missing(topic) or _missing(channel):
            raise UnifiedProductionError(
                f"errorOrchestration: unknown category {category!r} (fail-closed)"
            )
        return {
            "provider": str((eo.get("eventBus") or {}).get("provider") or ""),
            "topic": str(topic),
            "teamsProvider": str((eo.get("teams") or {}).get("provider") or ""),
            "teamsChannel": str(channel),
        }

    def _prohibited_error_fields(self) -> frozenset:
        eo = self.section("errorOrchestration")
        return frozenset(eo.get("prohibitedErrorFields") or ())

    def validate_error_event(self, error: Any) -> EventValidation:
        """Validate an error envelope: required fields present AND no
        prohibited field (fullPAN/cvv/pin/keys/secrets) at any depth."""
        eo = self.section("errorOrchestration")
        required = eo.get("requiredErrorFields") or []
        if not isinstance(error, Mapping):
            return EventValidation(False, ("NOT_AN_OBJECT",))
        violations = [
            f"MISSING_ERROR_FIELD:{f}" for f in required if _missing(error.get(f))
        ]
        for hit in _deep_find_prohibited(error, self._prohibited_error_fields()):
            violations.append(f"PROHIBITED_FIELD:{hit}")
        return EventValidation(not violations, tuple(violations))

    def sanitize_error(self, error: Any) -> Dict[str, Any]:
        """Deep-copy an error payload with every prohibited field removed —
        the only form permitted on EventBus / Teams / logs."""
        if not isinstance(error, Mapping):
            raise UnifiedProductionError("error payload must be an object")
        return _deep_strip_prohibited(error, self._prohibited_error_fields())

    # -- omegaTierOrchestration -------------------------------------------------

    def omega_status(self) -> OmegaStatus:
        """Verification posture of the 20 OMEGA capabilities.

        Fail-closed: capabilities count as verified/active only on an explicit
        status — MAPPED_UNVERIFIED never implies verified, and Omega activation
        requires all 20 verified when the policy demands it.
        """
        ot = self.section("omegaTierOrchestration")
        caps = ot.get("capabilities") or []
        policy = ot.get("capabilityPolicy") or {}
        verification = ot.get("verification") or {}

        declared = int(policy.get("declaredCapabilityCount") or len(caps))
        mapped = sum(
            1
            for c in caps
            if isinstance(c, Mapping)
            and isinstance(c.get("status"), str)
            and c["status"].startswith("MAPPED")
        )
        verified = sum(
            1 for c in caps if isinstance(c, Mapping) and c.get("status") == "VERIFIED"
        )
        active = sum(
            1 for c in caps if isinstance(c, Mapping) and c.get("status") == "ACTIVE"
        )
        require_all = bool(
            verification.get("requireTwentyOfTwentyVerifiedForOmegaActivation", True)
        )
        activation_ready = (verified == declared) if require_all else (verified > 0)
        return OmegaStatus(declared, mapped, verified, active, activation_ready)

    def orchestration_sequence(self) -> Sequence[Tuple[str, ...]]:
        """MQSTA orchestration sequence as tuples of capability options.

        ``OMEGA-07_OR_OMEGA-08`` expands to ``("OMEGA-07", "OMEGA-08")`` — an
        either/or step; single entries are one-element tuples.
        """
        mqsta = (self.section("omegaTierOrchestration").get("mqsta")) or {}
        seq = mqsta.get("orchestrationSequence") or []
        return tuple(tuple(str(s).split("_OR_")) for s in seq)

    def orchestration_integrity(self) -> Sequence[str]:
        """References in the MQSTA sequence/cross-cutting lists that do not map
        to a declared capability. Empty means the sequence is self-consistent."""
        ot = self.section("omegaTierOrchestration")
        caps = {
            str(c.get("id"))
            for c in (ot.get("capabilities") or [])
            if isinstance(c, Mapping)
        }
        mqsta = ot.get("mqsta") or {}
        refs: List[str] = []
        for step in mqsta.get("orchestrationSequence") or []:
            refs.extend(str(step).split("_OR_"))
        refs.extend(str(x) for x in (mqsta.get("crossCuttingCapabilities") or []))
        return tuple(sorted(r for r in refs if r not in caps))

    # -- productionReleaseGate ---------------------------------------------------

    def release_gate_requirements(self) -> Sequence[str]:
        gate = self.section("productionReleaseGate")
        return tuple(gate.get("requirements") or ())

    def evaluate_release_gate(
        self,
        *,
        satisfied: Iterable[str],
        correlation_id: str = "",
    ) -> ReleaseGateVerdict:
        """Evaluate the CONDITIONAL production release gate.

        PASS requires every declared requirement to be supplied as satisfied —
        there is no partial pass and no implied satisfaction.
        """
        required = self.release_gate_requirements()
        have = {str(s) for s in satisfied}
        missing = [r for r in required if r not in have]
        return ReleaseGateVerdict(
            status="PASS" if not missing else "NOT_MET",
            satisfied=tuple(r for r in required if r in have),
            missing=tuple(missing),
            correlation_id=correlation_id,
            at=_utcnow(),
        )

    # -- cardControls --------------------------------------------------------------

    def mask_pan(self, last_four: Any) -> str:
        """Render a PAN in the configured masked display format.

        Accepts only the last four digits — a full PAN is refused outright
        because this module never handles one (``panProtection``).
        """
        pan = self.section("cardControls").get("panProtection") or {}
        fmt = str(pan.get("displayFormat") or "**** **** **** 1234")
        digits = str(last_four or "").strip()
        if len(digits) != 4 or not digits.isdigit():
            raise UnifiedProductionError(
                "mask_pan requires exactly the last 4 digits — never a full PAN"
            )
        return fmt[: len(fmt) - 4] + digits

    def cvv_result_allowed(self, result: str) -> bool:
        """Whether a CVV verification result value is one of the allowed
        result-only outcomes (the CVV itself never appears anywhere)."""
        cvv = self.section("cardControls").get("cvvProtection") or {}
        return result in set(cvv.get("allowedResults") or ())

    def card_action_requirements(self, action: str) -> Dict[str, Any]:
        """Requirements for a card lifecycle action (verify/freeze/unfreeze/
        replace/reissue/history). Unknown or disabled actions raise —
        fail-closed."""
        actions = self.section("cardControls").get("actions") or {}
        spec = actions.get(action)
        if not isinstance(spec, Mapping):
            raise UnifiedProductionError(
                f"cardControls: unknown action {action!r} (fail-closed)"
            )
        if not spec.get("enabled", False):
            raise UnifiedProductionError(
                f"cardControls: action {action!r} is disabled (fail-closed)"
            )
        req = dict(spec)
        req["requireRBAC"] = bool(actions.get("requireRBAC", True))
        req["requireAudit"] = bool(actions.get("requireAudit", True))
        return req

    def attestation_outcome(self, status: Any) -> str:
        """Classify an attestation status. Only VERIFIED is acceptable;
        expired/revoked/failed reject per the reject flags, anything else
        (including unknown statuses) rejects fail-closed."""
        att = self.section("cardControls").get("attestation") or {}
        allowed = set(att.get("allowedStatuses") or ())
        if status not in allowed:
            return "REJECT_UNKNOWN_STATUS"
        if status == "VERIFIED":
            return "ACCEPT"
        if status == "EXPIRED" and att.get("rejectExpired", True):
            return "REJECT_EXPIRED"
        if status == "REVOKED" and att.get("rejectRevoked", True):
            return "REJECT_REVOKED"
        if status == "FAILED" and att.get("rejectFailed", True):
            return "REJECT_FAILED"
        # PENDING (or a non-rejected known state): not acceptable, not a hard reject.
        return "PENDING"

    def authorization_default(self) -> str:
        authz = self.section("cardControls").get("authorization") or {}
        return str(authz.get("defaultAccess") or "DENY")

    def institutional_bin_checks(self) -> Sequence[str]:
        """Declared institutional-BIN match requirements."""
        binsec = self.section("cardControls").get("institutionalBin") or {}
        return tuple(
            k for k, v in binsec.items() if k.startswith("require") and v is True
        )

    # -- audit -------------------------------------------------------------------

    def audit_field_policy(self) -> Dict[str, bool]:
        """Field -> record? mapping from the audit section (recordX flags)."""
        audit = self.section("audit")
        out: Dict[str, bool] = {}
        for k, v in audit.items():
            if k.startswith("record"):
                field_name = k[len("record") :]
                field_name = field_name[:1].lower() + field_name[1:]
                out[field_name] = bool(v)
        return out

    # -- runbooks ------------------------------------------------------------------

    def runbook_index(self) -> Mapping[str, str]:
        return dict(self.section("runbooks").get("index") or {})

    def runbook_exists(self, runbook_id: str) -> bool:
        return runbook_id in self.runbook_index()

    def institutional_validation_steps(self) -> Sequence[str]:
        return tuple(self.section("runbooks").get("institutionalCardValidation") or ())

    def is_security_incident(self, signal: str) -> bool:
        triggers = set(self.section("runbooks").get("securityIncidentTriggers") or ())
        return signal in triggers

    def is_rollback_trigger(self, signal: str) -> bool:
        triggers = set(self.section("runbooks").get("rollbackTriggers") or ())
        return signal in triggers

    def rollback_actions(self) -> Sequence[str]:
        return tuple(self.section("runbooks").get("rollbackActions") or ())

    # -- testSafety ----------------------------------------------------------------

    def is_test_payload(self, payload: Any) -> bool:
        """Whether a payload carries the mandatory test flag."""
        ts = self.section("testSafety")
        flag = str(ts.get("testFlag") or "test")
        expected = ts.get("testFlagValue", True)
        return isinstance(payload, Mapping) and payload.get(flag) == expected

    def assert_test_safety(self, payload: Any) -> None:
        """Raise unless the payload is flagged as a test.

        Test-suite runners call this before any exercise of the configuration:
        with ``requireTestFlag`` set, an unflagged payload can never be treated
        as a test — and the configuration permits no real payment / vault
        movement / settlement / card mutation from a test harness at all.
        """
        ts = self.section("testSafety")
        if ts.get("requireTestFlag", True) and not self.is_test_payload(payload):
            raise UnifiedProductionError(
                "testSafety: payload lacks the mandatory test flag (fail-closed)"
            )
        for key in (
            "allowRealPayment",
            "allowRealVaultMovement",
            "allowRealSettlement",
            "allowProductionCardMutation",
        ):
            if ts.get(key, False):
                raise UnifiedProductionError(
                    f"testSafety: {key} is enabled in configuration — "
                    "test harness refuses to run (fail-closed)"
                )
