"""Provider payroll release gate: evaluation only.

Decides ``<PROVIDER>_PAYROLL_GO`` / ``<PROVIDER>_PAYROLL_NO_GO`` for a payroll
gateway (Wise, Revolut) from the recorded preflight controls, approvals, vault
mapping, batch amounts, reconciliation rules and ``<PREFIX>-T01..T12`` results.
It never contacts the provider, never submits a payment and never moves funds.
A GO decision is an input to the human-operated release, not a release.

Fail-closed: a placeholder value, a missing or malformed section, an unknown
requirement or reconciliation rule, a duplicated test result, or a config that
weakens a control all evaluate NO_GO. Every evaluation publishes a
correlationId-tagged event; every NO_GO is also routed to the category error
topic with its Teams channel.
"""

from __future__ import annotations

import json
import re
import sys
from dataclasses import dataclass, field
from decimal import Decimal, InvalidOperation
from pathlib import Path
from typing import Any, Callable, Dict, FrozenSet, List, Mapping, Optional, Tuple

from benjii_eventbus import ERROR_TOPIC_BY_CATEGORY, TOPICS, EventBus, build_event_bus
from benjii_runtime_domain import EventEnvelope, new_id

__all__ = [
    "ProviderProfile",
    "WISE",
    "REVOLUT",
    "VAULT_ROLES",
    "GateConfigError",
    "GateResult",
    "load_config",
    "evaluate",
    "evaluate_and_publish",
    "main",
]

_PAYROLL_CONFIG_DIR = Path(__file__).resolve().parents[2] / "config" / "payroll"


@dataclass(frozen=True)
class ProviderProfile:
    """Everything that differs between payroll gateway providers."""

    code: str
    section: str
    account_id_field: str
    account_verified_flag: str
    transfer_reference_control: str
    transfer_reference_rule: str
    config_filename: str

    @property
    def go(self) -> str:
        return f"{self.code}_PAYROLL_GO"

    @property
    def no_go(self) -> str:
        return f"{self.code}_PAYROLL_NO_GO"

    @property
    def source(self) -> str:
        return f"{self.code.lower()}-payroll-release-gate"

    @property
    def event_prefix(self) -> str:
        return f"{self.code.lower()}.payroll.release_gate"

    @property
    def default_config_path(self) -> Path:
        return _PAYROLL_CONFIG_DIR / self.config_filename

    @property
    def expected_test_ids(self) -> Tuple[str, ...]:
        return tuple(f"{self.code}-T{i:02d}" for i in range(1, 13))

    @property
    def post_settlement_rules(self) -> FrozenSet[str]:
        # Only evaluable once the provider returns a transfer reference and
        # final status; enforced by the postSettlement runbook stage.
        return frozenset({self.transfer_reference_rule, "FINAL_STATUS_CONFIRMED"})

    @property
    def health_requirement(self) -> str:
        return f"CURRENT_{self.code}_GATEWAY_HEALTH_PASS"

    @property
    def account_requirement(self) -> str:
        return f"{self.code}_ACCOUNT_VERIFIED"

    @property
    def currency_requirement(self) -> str:
        return f"{self.code}_CURRENCY_MAPPING_PASS"

    @property
    def tests_requirement(self) -> str:
        return f"{self.code}_T01_TO_T12_PASS"


WISE = ProviderProfile(
    code="WISE",
    section="wiseBankIntegration",
    account_id_field="wiseBusinessAccountId",
    account_verified_flag="wiseAccountVerified",
    transfer_reference_control="requireWiseTransferReference",
    transfer_reference_rule="WISE_TRANSFER_REFERENCE_MATCHES_LEDGER",
    config_filename="wise-payroll-release-gate.v1.json",
)
REVOLUT = ProviderProfile(
    code="REVOLUT",
    section="revolutBankIntegration",
    account_id_field="revolutBusinessAccountId",
    account_verified_flag="revolutAccountVerified",
    transfer_reference_control="requireRevolutTransactionId",
    transfer_reference_rule="REVOLUT_TRANSACTION_ID_MATCHES_LEDGER",
    config_filename="revolut-payroll-release-gate.v1.json",
)

VAULT_ROLES = {
    "payroll": "PRIMARY_PAYROLL",
    "insurance": "INSURANCE_RESERVE",
    "cards": "CARD_FUNDING",
    "escrow": "PAYROLL_ESCROW",
}

_PLACEHOLDER = re.compile(r"^\s*<[^>]*>\s*$")
# Config values are echoed into reasons (and so into events) only when they are
# short enum-like tokens; anything else may be sensitive and is withheld.
_SHOWABLE = re.compile(r"^[A-Za-z0-9_.\-]{1,40}$")

_SECTIONS = (
    "accountMapping",
    "payrollVaultGroup",
    "payrollBatch",
    "preflightControls",
    "moneyMovement",
    "reconciliation",
    "authorization",
    "security",
    "audit",
    "errorOrchestration",
    "releaseGate",
)

REQUIREMENT_CATEGORY = {
    "COMPLIANCE_PASS": "COMPLIANCE",
    "SANCTIONS_PASS": "COMPLIANCE",
    "FRAUD_PASS": "COMPLIANCE",
    "COMPLIANCE_APPROVAL": "COMPLIANCE",
    "ALL_PAYROLL_VAULT_IDS_VERIFIED": "VAULT",
    "PAYROLL_VAULTS_ACTIVE": "VAULT",
    "CURRENT_BALANCES_VERIFIED": "VAULT",
    "PAYROLL_RESERVATION_PASS": "VAULT",
    "RECONCILIATION_PASS": "SETTLEMENT",
}

DEFAULT_PROHIBITED_KEYS = (
    "fullAccountNumber",
    "fullPAN",
    "cvv",
    "pin",
    "accessToken",
    "refreshToken",
    "clientSecret",
    "privateKey",
    "apiToken",
)


def integrity_invariants(profile: ProviderProfile) -> Tuple[Tuple[str, Any], ...]:
    """(path, required value): any other value means the config weakened a control."""
    return (
        ("orchestration.payrollEnabled", True),
        ("separationOfFunds.enabled", True),
        ("separationOfFunds.automaticCrossVaultSweep", False),
        ("separationOfFunds.insuranceMayAutomaticallyCoverPayroll", False),
        ("separationOfFunds.cardsMayAutomaticallyCoverPayroll", False),
        ("separationOfFunds.escrowMayAutomaticallyCoverPayroll", False),
        ("separationOfFunds.crossVaultTransferRequiresAuthorization", True),
        ("separationOfFunds.crossVaultTransferRequiresReconciliation", True),
        ("moneyMovement.enabled", True),
        ("moneyMovement.onValidatedPayment", "RELEASE"),
        ("moneyMovement.blindRetryAllowed", False),
        ("moneyMovement.onDuplicate", "REJECT"),
        ("moneyMovement.onInsufficientFunds", "REJECT"),
        ("moneyMovement.onUnknownStatus", "QUERY_AND_RECONCILE"),
        ("moneyMovement.onComplianceFailure", "HOLD_AFFECTED_PAYMENT"),
        ("moneyMovement.onSanctionsMatch", "HOLD_AFFECTED_PAYMENT"),
        ("moneyMovement.onFraudBlock", "HOLD_AFFECTED_PAYMENT"),
        ("moneyMovement.onSystemIntegrityFailure", f"BLOCK_{profile.code}_ROUTE"),
        ("reconciliation.required", True),
        (f"reconciliation.{profile.transfer_reference_control}", True),
        ("reconciliation.requireEventId", True),
        ("reconciliation.requireCorrelationId", True),
        ("reconciliation.requireFinalPaymentStatus", True),
        ("reconciliation.requireLedgerPosting", True),
        ("reconciliation.requirePayrollVaultReconciliation", True),
        ("reconciliation.requirePayrollBatchReconciliation", True),
        ("security.defaultAccess", "DENY"),
        ("security.requireRBAC", True),
        ("security.requireStepUpForSensitiveActions", True),
        ("security.storeCredentialsInJson", False),
        ("security.storeAccessTokensInJson", False),
        ("security.storePrivateKeysInJson", False),
        ("security.logCredentials", False),
        ("security.logFullAccountNumber", False),
        ("security.requireManagedSecretStore", True),
        ("audit.enabled", True),
        ("errorOrchestration.failClosed", True),
        ("errorOrchestration.silentFallbackAllowed", False),
        ("errorOrchestration.auditEveryError", True),
        ("releaseGate.onAllRequirementsPass", profile.go),
        ("releaseGate.onAnyRequirementFail", profile.no_go),
        ("releaseGate.onUnknownTransactionStatus", "QUERY_AND_RECONCILE"),
    )


class GateConfigError(Exception):
    """The release-gate config could not be read or parsed."""


@dataclass
class GateResult:
    decision: str
    configuration_id: Optional[str]
    correlation_id: str
    requirements: Dict[str, List[str]] = field(default_factory=dict)
    integrity_violations: List[str] = field(default_factory=list)
    config_errors: List[str] = field(default_factory=list)

    @property
    def failed_requirements(self) -> List[str]:
        return [name for name, reasons in self.requirements.items() if reasons]

    def to_dict(self) -> Dict[str, Any]:
        return {
            "decision": self.decision,
            "configurationId": self.configuration_id,
            "correlationId": self.correlation_id,
            "failedRequirements": self.failed_requirements,
            "requirements": {
                name: {"passed": not reasons, "reasons": reasons}
                for name, reasons in self.requirements.items()
            },
            "integrityViolations": self.integrity_violations,
            "configErrors": self.config_errors,
        }


def load_config(
    path: Optional[Path] = None, profile: ProviderProfile = WISE
) -> Dict[str, Any]:
    target = Path(path) if path else profile.default_config_path
    try:
        with target.open(encoding="utf-8") as fh:
            data = json.load(fh)
    except (OSError, json.JSONDecodeError) as exc:
        raise GateConfigError(f"cannot load {target}: {exc}") from exc
    if not isinstance(data, dict):
        raise GateConfigError(f"{target}: top level must be an object")
    return data


def _get(obj: Any, dotted: str, default: Any = None) -> Any:
    cur: Any = obj
    for part in dotted.split("."):
        if not isinstance(cur, Mapping) or part not in cur:
            return default
        cur = cur[part]
    return cur


def _m(value: Any) -> Mapping[str, Any]:
    return value if isinstance(value, Mapping) else {}


def _seq(value: Any) -> List[Any]:
    return list(value) if isinstance(value, list) else []


def _shown(value: Any) -> str:
    if value is None or isinstance(value, bool):
        return repr(value)
    if isinstance(value, str) and _SHOWABLE.match(value):
        return repr(value)
    return "<withheld>"


def _is_placeholder(value: Any) -> bool:
    return value is None or (
        isinstance(value, str)
        and (not value.strip() or bool(_PLACEHOLDER.match(value)))
    )


def _flag(section: Mapping[str, Any], key: str, label: str) -> List[str]:
    return [] if section.get(key) is True else [f"{label}.{key} is not true"]


def _real(value: Any, label: str) -> List[str]:
    if _is_placeholder(value):
        return [f"{label} is a placeholder or empty"]
    if not isinstance(value, str):
        return [f"{label} must be a string identifier"]
    return []


def _amount(
    amounts: Mapping[str, Any], key: str
) -> Tuple[Optional[Decimal], List[str]]:
    raw = amounts.get(key)
    if _is_placeholder(raw):
        return None, [f"payrollBatch.amounts.{key} is a placeholder or empty"]
    if isinstance(raw, bool):
        return None, [f"payrollBatch.amounts.{key} is not a decimal amount"]
    try:
        value = Decimal(str(raw))
    except InvalidOperation:
        return None, [f"payrollBatch.amounts.{key} is not a decimal amount"]
    if not value.is_finite() or value <= 0:
        return None, [f"payrollBatch.amounts.{key} must be a positive amount"]
    return value, []


class _Evaluator:
    def __init__(self, section: Mapping[str, Any], profile: ProviderProfile) -> None:
        self.section = section
        self.profile = profile
        self.preflight = _m(section.get("preflightControls"))
        self.auth = _m(section.get("authorization"))
        self.batch = _m(section.get("payrollBatch"))
        self.vaults = _m(section.get("payrollVaultGroup"))
        self.amounts: Dict[str, Optional[Decimal]] = {}
        self.amount_errors: Dict[str, List[str]] = {}
        amounts = _m(self.batch.get("amounts"))
        for key in (
            "batchTotal",
            "beneficiaryTotal",
            "approvedPayrollTotal",
            "reservedPayrollTotal",
        ):
            self.amounts[key], self.amount_errors[key] = _amount(amounts, key)

    def _amount_rule(
        self, left: str, right: str, op: Callable[[Decimal, Decimal], bool], text: str
    ) -> List[str]:
        errors = self.amount_errors[left] + self.amount_errors[right]
        if errors:
            return errors
        a, b = self.amounts[left], self.amounts[right]
        return [] if op(a, b) else [f"{text} failed ({left}={a}, {right}={b})"]

    def _vault_entries(self) -> List[Tuple[str, Mapping[str, Any]]]:
        return [(name, _m(self.vaults.get(name))) for name in VAULT_ROLES]

    def account_verified(self) -> List[str]:
        mapping = _m(self.section.get("accountMapping"))
        field_name = self.profile.account_id_field
        reasons = _flag(
            self.preflight, self.profile.account_verified_flag, "preflightControls"
        )
        reasons += _real(mapping.get(field_name), f"accountMapping.{field_name}")
        reasons += _real(
            mapping.get("fundingAccountRef"), "accountMapping.fundingAccountRef"
        )
        for key in (
            "requireBusinessAccountVerification",
            "requireCurrencyAccountMapping",
            "requireFundingSourceVerification",
            "requireBeneficiaryValidation",
        ):
            reasons += _flag(mapping, key, "accountMapping")
        return reasons

    def currency_mapping(self) -> List[str]:
        reasons = _flag(self.preflight, "currencyMappingVerified", "preflightControls")
        currency = self.batch.get("currency")
        reasons += _real(currency, "payrollBatch.currency")
        for name, vault in self._vault_entries():
            if vault.get("currency") != currency:
                reasons.append(
                    f"payrollVaultGroup.{name}.currency {_shown(vault.get('currency'))}"
                    f" != batch currency {_shown(currency)}"
                )
        return reasons

    def vault_ids(self) -> List[str]:
        reasons: List[str] = []
        for key in (
            "actualVaultIdsVerified",
            "vaultOwnershipVerified",
            "vaultPurposesVerified",
        ):
            reasons += _flag(self.preflight, key, "preflightControls")
        reasons += _real(self.vaults.get("groupId"), "payrollVaultGroup.groupId")
        seen: Dict[str, str] = {}
        for name, vault in self._vault_entries():
            label = f"payrollVaultGroup.{name}"
            vault_id = vault.get("vaultId")
            id_errors = _real(vault_id, f"{label}.vaultId")
            reasons += id_errors
            if vault.get("role") != VAULT_ROLES[name]:
                reasons.append(
                    f"{label}.role {_shown(vault.get('role'))} != {VAULT_ROLES[name]}"
                )
            reasons += _flag(vault, "verified", label)
            if not id_errors:
                if vault_id in seen:
                    reasons.append(
                        f"{label}.vaultId duplicates payrollVaultGroup.{seen[vault_id]}"
                    )
                seen[vault_id] = name
        return reasons

    def vaults_active(self) -> List[str]:
        return [
            f"payrollVaultGroup.{name}.status is {_shown(vault.get('status'))}, not 'ACTIVE'"
            for name, vault in self._vault_entries()
            if vault.get("status") != "ACTIVE"
        ]

    def reservation(self) -> List[str]:
        return _flag(
            self.preflight, "payrollReservationVerified", "preflightControls"
        ) + self._amount_rule(
            "reservedPayrollTotal",
            "approvedPayrollTotal",
            lambda a, b: a >= b,
            "RESERVED_PAYROLL_TOTAL_GTE_APPROVED_PAYROLL_TOTAL",
        )

    def batch_validated(self) -> List[str]:
        reasons = _flag(self.preflight, "batchValidated", "preflightControls")
        for key in ("batchId", "eventId", "correlationId"):
            reasons += _real(self.batch.get(key), f"payrollBatch.{key}")
        return reasons + self._amount_rule(
            "batchTotal",
            "beneficiaryTotal",
            lambda a, b: a == b,
            "BATCH_TOTAL_EQUALS_BENEFICIARY_TOTAL",
        )

    def beneficiaries(self) -> List[str]:
        return _flag(
            self.preflight, "beneficiariesValidated", "preflightControls"
        ) + self._amount_rule(
            "beneficiaryTotal",
            "approvedPayrollTotal",
            lambda a, b: a == b,
            "BENEFICIARY_TOTAL_EQUALS_APPROVED_PAYROLL_TOTAL",
        )

    def idempotency(self) -> List[str]:
        reasons = _flag(self.preflight, "idempotencyPassed", "preflightControls")
        reasons += _flag(self.preflight, "duplicateCheckPassed", "preflightControls")
        return reasons + _real(
            self.batch.get("idempotencyKey"), "payrollBatch.idempotencyKey"
        )

    def reconciliation(self) -> List[str]:
        reasons = _flag(self.preflight, "reconciliationPassed", "preflightControls")
        rules = _get(self.section, "reconciliation.rules")
        if not isinstance(rules, list) or not rules:
            return reasons + ["reconciliation.rules is missing or empty"]
        pre_release = {
            "BATCH_TOTAL_EQUALS_BENEFICIARY_TOTAL": (
                "batchTotal",
                "beneficiaryTotal",
                lambda a, b: a == b,
            ),
            "BENEFICIARY_TOTAL_EQUALS_APPROVED_PAYROLL_TOTAL": (
                "beneficiaryTotal",
                "approvedPayrollTotal",
                lambda a, b: a == b,
            ),
            "RESERVED_PAYROLL_TOTAL_GTE_APPROVED_PAYROLL_TOTAL": (
                "reservedPayrollTotal",
                "approvedPayrollTotal",
                lambda a, b: a >= b,
            ),
        }
        for rule in rules:
            if isinstance(rule, str) and rule in pre_release:
                left, right, op = pre_release[rule]
                reasons += self._amount_rule(left, right, op, rule)
            elif not (
                isinstance(rule, str) and rule in self.profile.post_settlement_rules
            ):
                reasons.append(f"unknown reconciliation rule {_shown(rule)}")
        for rule in sorted(self.profile.post_settlement_rules):
            if rule not in rules:
                reasons.append(f"reconciliation.rules is missing {rule}")
        return reasons

    def four_eyes(self) -> List[str]:
        reasons = _flag(self.auth, "fourEyesApproved", "authorization")
        reasons += _flag(self.auth, "makerApproved", "authorization")
        return reasons + _flag(self.auth, "checkerApproved", "authorization")

    def final_release(self) -> List[str]:
        return _flag(self.auth, "finalReleaseApproved", "authorization") + _real(
            self.auth.get("authorizationRecordId"),
            "authorization.authorizationRecordId",
        )

    def tests_passed(self) -> List[str]:
        statuses: Dict[Any, List[Any]] = {}
        for t in _seq(self.section.get("tests")):
            if isinstance(t, Mapping):
                statuses.setdefault(t.get("id"), []).append(t.get("status"))
        reasons = []
        for test_id in self.profile.expected_test_ids:
            recorded = statuses.get(test_id, [])
            if len(recorded) > 1:
                reasons.append(
                    f"{test_id} has {len(recorded)} recorded results; exactly one is allowed"
                )
            elif recorded != ["PASS"]:
                status = recorded[0] if recorded else None
                reasons.append(f"{test_id} status is {_shown(status)}, not 'PASS'")
        return reasons

    def checks(self) -> Dict[str, Callable[[], List[str]]]:
        p = self.preflight
        prof = self.profile
        return {
            prof.health_requirement: lambda: _flag(
                p, "currentGatewayHealthPassed", "preflightControls"
            ),
            prof.account_requirement: self.account_verified,
            prof.currency_requirement: self.currency_mapping,
            "ALL_PAYROLL_VAULT_IDS_VERIFIED": self.vault_ids,
            "PAYROLL_VAULTS_ACTIVE": self.vaults_active,
            "CURRENT_BALANCES_VERIFIED": lambda: _flag(
                p, "currentBalancesVerified", "preflightControls"
            ),
            "PAYROLL_RESERVATION_PASS": self.reservation,
            "BATCH_VALIDATED": self.batch_validated,
            "BENEFICIARIES_PASS": self.beneficiaries,
            "COMPLIANCE_PASS": lambda: _flag(
                p, "compliancePassed", "preflightControls"
            ),
            "SANCTIONS_PASS": lambda: _flag(p, "sanctionsPassed", "preflightControls"),
            "FRAUD_PASS": lambda: _flag(p, "fraudScreeningPassed", "preflightControls"),
            "IDEMPOTENCY_PASS": self.idempotency,
            "PAYMENT_ROUTE_PASS": lambda: _flag(
                p, "paymentRouteValidated", "preflightControls"
            ),
            "RECONCILIATION_PASS": self.reconciliation,
            "MAKER_APPROVAL": lambda: _flag(
                self.auth, "makerApproved", "authorization"
            ),
            "CHECKER_APPROVAL": lambda: _flag(
                self.auth, "checkerApproved", "authorization"
            ),
            "TREASURY_APPROVAL": lambda: _flag(
                self.auth, "treasuryApproved", "authorization"
            ),
            "COMPLIANCE_APPROVAL": lambda: _flag(
                self.auth, "complianceApproved", "authorization"
            ),
            "FOUR_EYES_APPROVAL": self.four_eyes,
            "FINAL_RELEASE_APPROVAL": self.final_release,
            prof.tests_requirement: self.tests_passed,
        }


def _integrity_violations(
    section: Mapping[str, Any], profile: ProviderProfile
) -> List[str]:
    violations = [
        f"{path} is {_shown(_get(section, path))}, must be {expected!r}"
        for path, expected in integrity_invariants(profile)
        if _get(section, path) != expected
    ]
    if section.get("enabled") is not True:
        violations.append(f"{profile.section}.enabled is not true")
    if section.get("provider") != profile.code:
        violations.append(
            f"{profile.section}.provider is {_shown(section.get('provider'))},"
            f" must be {profile.code!r}"
        )
    declared = _get(section, "releaseGate.status")
    if declared not in ("NO_GO", "GO"):
        violations.append(f"releaseGate.status {_shown(declared)} must be NO_GO or GO")
    return violations


def evaluate(
    cfg: Mapping[str, Any],
    *,
    correlation_id: Optional[str] = None,
    profile: ProviderProfile = WISE,
) -> GateResult:
    """Pure evaluation: no I/O, no network, no side effects."""
    section = cfg.get(profile.section) if isinstance(cfg, Mapping) else None
    batch_cid = _get(section, "payrollBatch.correlationId")
    cid = correlation_id or (
        batch_cid
        if isinstance(batch_cid, str) and not _is_placeholder(batch_cid)
        else new_id("cor")
    )
    config_id = _get(cfg, "configurationId")
    result = GateResult(
        decision=profile.no_go,
        configuration_id=config_id if isinstance(config_id, str) else None,
        correlation_id=cid,
    )

    if not isinstance(section, Mapping):
        result.config_errors.append(f"{profile.section} section is missing")
        return result
    for name in _SECTIONS:
        if not isinstance(section.get(name), Mapping):
            result.config_errors.append(
                f"{profile.section}.{name} is missing or not an object"
            )
    requirements = _get(section, "releaseGate.requirements")
    if not isinstance(requirements, list) or not requirements:
        result.config_errors.append("releaseGate.requirements is missing or empty")
    if result.config_errors:
        return result

    checks = _Evaluator(section, profile).checks()
    for name in checks:
        if name not in requirements:
            result.integrity_violations.append(
                f"releaseGate.requirements is missing {name}"
            )
    for name in requirements:
        check = checks.get(name) if isinstance(name, str) else None
        key = name if isinstance(name, str) else _shown(name)
        result.requirements[key] = (
            check() if check else [f"unknown requirement {_shown(name)} (fail-closed)"]
        )
    result.integrity_violations += _integrity_violations(section, profile)

    passed = not (
        result.failed_requirements
        or result.integrity_violations
        or result.config_errors
    )
    if not passed and _get(section, "releaseGate.status") == "GO":
        result.integrity_violations.append(
            "releaseGate.status is declared GO but the evaluation fails"
        )
    result.decision = profile.go if passed else profile.no_go
    return result


def _redact(value: Any, prohibited: FrozenSet[str]) -> Any:
    if isinstance(value, Mapping):
        return {
            k: _redact(v, prohibited) for k, v in value.items() if k not in prohibited
        }
    if isinstance(value, list):
        return [_redact(v, prohibited) for v in value]
    return value


def _routing(
    cfg: Any, profile: ProviderProfile
) -> Tuple[Dict[str, str], FrozenSet[str]]:
    orch = _m(_get(cfg, f"{profile.section}.errorOrchestration"))
    teams = {
        k: v
        for k, v in _m(orch.get("teams")).items()
        if isinstance(k, str) and isinstance(v, str)
    }
    configured = [
        k for k in _seq(orch.get("prohibitedErrorData")) if isinstance(k, str)
    ]
    return teams, frozenset(DEFAULT_PROHIBITED_KEYS) | frozenset(configured)


def evaluate_and_publish(
    cfg: Mapping[str, Any],
    bus: EventBus,
    *,
    correlation_id: Optional[str] = None,
    profile: ProviderProfile = WISE,
) -> GateResult:
    """Evaluate and emit: one status event always, plus category error events on NO_GO."""
    try:
        result = evaluate(cfg, correlation_id=correlation_id, profile=profile)
    except Exception as exc:  # noqa: BLE001 - fail closed and surface it
        result = GateResult(
            decision=profile.no_go,
            configuration_id=None,
            correlation_id=correlation_id or new_id("cor"),
            config_errors=[f"evaluation error: {type(exc).__name__}"],
        )
    teams, prohibited = _routing(cfg, profile)
    section = _m(_get(cfg, profile.section))
    context = {
        key: value if isinstance(value, str) else None
        for key, value in (
            ("configurationId", result.configuration_id),
            ("runbookId", _get(section, "runbook.runbookId")),
            ("batchId", _get(section, "payrollBatch.batchId")),
            ("idempotencyKey", _get(section, "payrollBatch.idempotencyKey")),
            ("eventId", _get(section, "payrollBatch.eventId")),
        )
    }

    def publish(
        topic: str, event_type: str, payload: Dict[str, Any], severity: str
    ) -> None:
        bus.publish(
            EventEnvelope.create(
                topic,
                event_type,
                _redact({**context, **payload}, prohibited),
                correlation_id=result.correlation_id,
                source=profile.source,
                severity=severity,
            )
        )

    publish(
        TOPICS["infrastructure_status"],
        f"{profile.event_prefix}.evaluated",
        {"decision": result.decision, "failedRequirements": result.failed_requirements},
        "INFO" if result.decision == profile.go else "WARNING",
    )
    if result.decision == profile.go:
        return result

    category_of = {
        **REQUIREMENT_CATEGORY,
        profile.health_requirement: "INFRASTRUCTURE",
    }
    by_category: Dict[str, List[str]] = {}
    for name in result.failed_requirements:
        by_category.setdefault(category_of.get(name, "PAYMENT"), []).append(name)
    if result.integrity_violations or result.config_errors:
        by_category.setdefault("INFRASTRUCTURE", [])
    for category, names in by_category.items():
        payload: Dict[str, Any] = {
            "decision": result.decision,
            "category": category,
            "teamsChannel": teams.get(category),
            "failedRequirements": names,
            "reasons": {n: result.requirements[n] for n in names},
        }
        if category == "INFRASTRUCTURE":
            payload["integrityViolations"] = result.integrity_violations
            payload["configErrors"] = result.config_errors
        publish(
            ERROR_TOPIC_BY_CATEGORY[category.lower()],
            f"{profile.event_prefix}.no_go",
            payload,
            "ERROR",
        )
    return result


def main(argv: Optional[List[str]] = None, profile: ProviderProfile = WISE) -> int:
    args = list(sys.argv[1:] if argv is None else argv)
    path = Path(args[0]) if args else None
    bus = build_event_bus()
    try:
        cfg: Mapping[str, Any] = load_config(path, profile)
    except GateConfigError as exc:
        cfg = {"loadError": str(exc)}
    result = evaluate_and_publish(cfg, bus, profile=profile)
    print(json.dumps(result.to_dict(), indent=2))
    if result.config_errors:
        return 2
    return 0 if result.decision == profile.go else 1


if __name__ == "__main__":  # pragma: no cover
    sys.exit(main())
