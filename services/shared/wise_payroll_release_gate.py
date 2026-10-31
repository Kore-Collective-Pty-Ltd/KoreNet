"""Wise payroll release gate (RB-WISE-PAYROLL-001): evaluation only.

Reads ``config/payroll/wise-payroll-release-gate.v1.json`` and decides
``WISE_PAYROLL_GO`` / ``WISE_PAYROLL_NO_GO`` from the recorded preflight
controls, approvals, vault mapping, batch amounts, reconciliation rules and
WISE-T01..T12 results. It never contacts Wise, never submits a payment and never
moves funds. A GO decision is an input to the human-operated release, not a
release.

Fail-closed: a placeholder value, a missing section, an unknown requirement or
reconciliation rule, or a config that weakens a control all evaluate NO_GO.
Every evaluation publishes a correlationId-tagged event; every NO_GO is also
routed to the category error topic with its Teams channel.
"""

from __future__ import annotations

import json
import re
import sys
from dataclasses import dataclass, field
from decimal import Decimal, InvalidOperation
from pathlib import Path
from typing import Any, Callable, Dict, List, Mapping, Optional, Tuple

from benjii_eventbus import ERROR_TOPIC_BY_CATEGORY, TOPICS, EventBus, build_event_bus
from benjii_runtime_domain import EventEnvelope, new_id

__all__ = [
    "GO",
    "NO_GO",
    "DEFAULT_CONFIG_PATH",
    "GateConfigError",
    "GateResult",
    "load_config",
    "evaluate",
    "evaluate_and_publish",
]

GO = "WISE_PAYROLL_GO"
NO_GO = "WISE_PAYROLL_NO_GO"
SOURCE = "wise-payroll-release-gate"
DEFAULT_CONFIG_PATH = (
    Path(__file__).resolve().parents[2]
    / "config"
    / "payroll"
    / "wise-payroll-release-gate.v1.json"
)

EXPECTED_TEST_IDS = tuple(f"WISE-T{i:02d}" for i in range(1, 13))
VAULT_ROLES = {
    "payroll": "PRIMARY_PAYROLL",
    "insurance": "INSURANCE_RESERVE",
    "cards": "CARD_FUNDING",
    "escrow": "PAYROLL_ESCROW",
}
# Rules that can only be evaluated after Wise returns a transfer reference and
# final status; they are enforced by the postSettlement runbook stage.
POST_SETTLEMENT_RULES = {
    "WISE_TRANSFER_REFERENCE_MATCHES_LEDGER",
    "FINAL_STATUS_CONFIRMED",
}

_PLACEHOLDER = re.compile(r"^\s*<[^>]*>\s*$")

# (path, required value): any other value means the config weakened a control.
INTEGRITY_INVARIANTS: Tuple[Tuple[str, Any], ...] = (
    ("separationOfFunds.enabled", True),
    ("separationOfFunds.automaticCrossVaultSweep", False),
    ("separationOfFunds.insuranceMayAutomaticallyCoverPayroll", False),
    ("separationOfFunds.cardsMayAutomaticallyCoverPayroll", False),
    ("separationOfFunds.escrowMayAutomaticallyCoverPayroll", False),
    ("separationOfFunds.crossVaultTransferRequiresAuthorization", True),
    ("separationOfFunds.crossVaultTransferRequiresReconciliation", True),
    ("moneyMovement.blindRetryAllowed", False),
    ("moneyMovement.onDuplicate", "REJECT"),
    ("moneyMovement.onInsufficientFunds", "REJECT"),
    ("moneyMovement.onUnknownStatus", "QUERY_AND_RECONCILE"),
    ("moneyMovement.onComplianceFailure", "HOLD_AFFECTED_PAYMENT"),
    ("moneyMovement.onSanctionsMatch", "HOLD_AFFECTED_PAYMENT"),
    ("moneyMovement.onFraudBlock", "HOLD_AFFECTED_PAYMENT"),
    ("moneyMovement.onSystemIntegrityFailure", "BLOCK_WISE_ROUTE"),
    ("reconciliation.required", True),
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
    ("releaseGate.onAnyRequirementFail", NO_GO),
    ("releaseGate.onUnknownTransactionStatus", "QUERY_AND_RECONCILE"),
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
    "CURRENT_WISE_GATEWAY_HEALTH_PASS": "INFRASTRUCTURE",
}

DEFAULT_PROHIBITED_KEYS = (
    "fullAccountNumber",
    "fullPAN",
    "cvv",
    "pin",
    "accessToken",
    "clientSecret",
    "privateKey",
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


def load_config(path: Optional[Path] = None) -> Dict[str, Any]:
    target = Path(path) if path else DEFAULT_CONFIG_PATH
    try:
        with target.open(encoding="utf-8") as fh:
            data = json.load(fh)
    except (OSError, json.JSONDecodeError) as exc:
        raise GateConfigError(f"cannot load {target}: {exc}") from exc
    if not isinstance(data, dict):
        raise GateConfigError(f"{target}: top level must be an object")
    return data


def _get(obj: Mapping[str, Any], dotted: str, default: Any = None) -> Any:
    cur: Any = obj
    for part in dotted.split("."):
        if not isinstance(cur, Mapping) or part not in cur:
            return default
        cur = cur[part]
    return cur


def _is_placeholder(value: Any) -> bool:
    return value is None or (
        isinstance(value, str)
        and (not value.strip() or bool(_PLACEHOLDER.match(value)))
    )


def _flag(section: Mapping[str, Any], key: str, label: str) -> List[str]:
    return [] if section.get(key) is True else [f"{label}.{key} is not true"]


def _real(value: Any, label: str) -> List[str]:
    return [f"{label} is a placeholder or empty"] if _is_placeholder(value) else []


def _amount(
    amounts: Mapping[str, Any], key: str
) -> Tuple[Optional[Decimal], List[str]]:
    raw = amounts.get(key)
    if _is_placeholder(raw):
        return None, [f"payrollBatch.amounts.{key} is a placeholder or empty"]
    try:
        value = Decimal(str(raw))
    except InvalidOperation:
        return None, [f"payrollBatch.amounts.{key} is not a decimal amount"]
    if not value.is_finite() or value <= 0:
        return None, [f"payrollBatch.amounts.{key} must be a positive amount"]
    return value, []


class _Evaluator:
    def __init__(self, wise: Mapping[str, Any]) -> None:
        self.wise = wise
        self.preflight: Mapping[str, Any] = self.wise.get("preflightControls") or {}
        self.auth: Mapping[str, Any] = self.wise.get("authorization") or {}
        self.batch: Mapping[str, Any] = self.wise.get("payrollBatch") or {}
        self.vaults: Mapping[str, Any] = self.wise.get("payrollVaultGroup") or {}
        self.amounts: Dict[str, Optional[Decimal]] = {}
        self.amount_errors: Dict[str, List[str]] = {}
        amounts = self.batch.get("amounts") or {}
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
        return [(name, self.vaults.get(name) or {}) for name in VAULT_ROLES]

    def account_verified(self) -> List[str]:
        mapping = self.wise.get("accountMapping") or {}
        reasons = _flag(self.preflight, "wiseAccountVerified", "preflightControls")
        reasons += _real(
            mapping.get("wiseBusinessAccountId"), "accountMapping.wiseBusinessAccountId"
        )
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
                    f"payrollVaultGroup.{name}.currency {vault.get('currency')!r} != batch currency {currency!r}"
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
            reasons += _real(vault_id, f"{label}.vaultId")
            if vault.get("role") != VAULT_ROLES[name]:
                reasons.append(
                    f"{label}.role {vault.get('role')!r} != {VAULT_ROLES[name]}"
                )
            reasons += _flag(vault, "verified", label)
            if not _is_placeholder(vault_id):
                if vault_id in seen:
                    reasons.append(
                        f"{label}.vaultId duplicates payrollVaultGroup.{seen[vault_id]}"
                    )
                seen[vault_id] = name
        return reasons

    def vaults_active(self) -> List[str]:
        return [
            f"payrollVaultGroup.{name}.status is {vault.get('status')!r}, not 'ACTIVE'"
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
        rules = _get(self.wise, "reconciliation.rules") or []
        if not rules:
            reasons.append("reconciliation.rules is empty")
        pre_release = {
            "BATCH_TOTAL_EQUALS_BENEFICIARY_TOTAL": lambda: self._amount_rule(
                "batchTotal",
                "beneficiaryTotal",
                lambda a, b: a == b,
                "BATCH_TOTAL_EQUALS_BENEFICIARY_TOTAL",
            ),
            "BENEFICIARY_TOTAL_EQUALS_APPROVED_PAYROLL_TOTAL": lambda: self._amount_rule(
                "beneficiaryTotal",
                "approvedPayrollTotal",
                lambda a, b: a == b,
                "BENEFICIARY_TOTAL_EQUALS_APPROVED_PAYROLL_TOTAL",
            ),
            "RESERVED_PAYROLL_TOTAL_GTE_APPROVED_PAYROLL_TOTAL": lambda: self._amount_rule(
                "reservedPayrollTotal",
                "approvedPayrollTotal",
                lambda a, b: a >= b,
                "RESERVED_PAYROLL_TOTAL_GTE_APPROVED_PAYROLL_TOTAL",
            ),
        }
        for rule in rules:
            if rule in pre_release:
                reasons += pre_release[rule]()
            elif rule not in POST_SETTLEMENT_RULES:
                reasons.append(f"unknown reconciliation rule {rule!r}")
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
        statuses = {
            t.get("id"): t.get("status")
            for t in self.wise.get("tests") or []
            if isinstance(t, Mapping)
        }
        return [
            f"{test_id} status is {statuses.get(test_id)!r}, not 'PASS'"
            for test_id in EXPECTED_TEST_IDS
            if statuses.get(test_id) != "PASS"
        ]

    def checks(self) -> Dict[str, Callable[[], List[str]]]:
        p = self.preflight
        return {
            "CURRENT_WISE_GATEWAY_HEALTH_PASS": lambda: _flag(
                p, "currentGatewayHealthPassed", "preflightControls"
            ),
            "WISE_ACCOUNT_VERIFIED": self.account_verified,
            "WISE_CURRENCY_MAPPING_PASS": self.currency_mapping,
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
            "WISE_T01_TO_T12_PASS": self.tests_passed,
        }


def _integrity_violations(wise: Mapping[str, Any]) -> List[str]:
    violations = [
        f"{path} is {_get(wise, path)!r}, must be {expected!r}"
        for path, expected in INTEGRITY_INVARIANTS
        if _get(wise, path) != expected
    ]
    if wise.get("enabled") is not True:
        violations.append("wiseBankIntegration.enabled is not true")
    if wise.get("provider") != "WISE":
        violations.append(
            f"wiseBankIntegration.provider is {wise.get('provider')!r}, must be 'WISE'"
        )
    declared = _get(wise, "releaseGate.status")
    if declared not in ("NO_GO", "GO"):
        violations.append(f"releaseGate.status {declared!r} must be NO_GO or GO")
    return violations


def evaluate(
    cfg: Mapping[str, Any], *, correlation_id: Optional[str] = None
) -> GateResult:
    """Pure evaluation: no I/O, no network, no side effects."""
    wise = cfg.get("wiseBankIntegration") if isinstance(cfg, Mapping) else None
    batch_cid = _get(wise or {}, "payrollBatch.correlationId")
    cid = correlation_id or (
        batch_cid if not _is_placeholder(batch_cid) else new_id("cor")
    )
    result = GateResult(
        decision=NO_GO,
        configuration_id=_get(cfg or {}, "configurationId"),
        correlation_id=cid,
    )

    if not isinstance(wise, Mapping):
        result.config_errors.append("wiseBankIntegration section is missing")
        return result
    requirements = _get(wise, "releaseGate.requirements")
    if not isinstance(requirements, list) or not requirements:
        result.config_errors.append("releaseGate.requirements is missing or empty")
        return result

    checks = _Evaluator(wise).checks()
    for name in checks:
        if name not in requirements:
            result.integrity_violations.append(
                f"releaseGate.requirements is missing {name}"
            )
    for name in requirements:
        check = checks.get(name)
        result.requirements[name] = (
            check() if check else [f"unknown requirement {name!r} (fail-closed)"]
        )
    result.integrity_violations += _integrity_violations(wise)

    passed = not (
        result.failed_requirements
        or result.integrity_violations
        or result.config_errors
    )
    if not passed and _get(wise, "releaseGate.status") == "GO":
        result.integrity_violations.append(
            "releaseGate.status is declared GO but the evaluation fails"
        )
    result.decision = GO if passed else NO_GO
    return result


def _redact(value: Any, prohibited: frozenset) -> Any:
    if isinstance(value, Mapping):
        return {
            k: _redact(v, prohibited) for k, v in value.items() if k not in prohibited
        }
    if isinstance(value, list):
        return [_redact(v, prohibited) for v in value]
    return value


def _routing(cfg: Mapping[str, Any]) -> Tuple[Dict[str, str], frozenset]:
    orch = _get(cfg, "wiseBankIntegration.errorOrchestration") or {}
    teams = orch.get("teams") if isinstance(orch.get("teams"), Mapping) else {}
    prohibited = orch.get("prohibitedErrorData") or DEFAULT_PROHIBITED_KEYS
    return dict(teams), frozenset(prohibited)


def evaluate_and_publish(
    cfg: Mapping[str, Any],
    bus: EventBus,
    *,
    correlation_id: Optional[str] = None,
) -> GateResult:
    """Evaluate and emit: one status event always, plus category error events on NO_GO."""
    try:
        result = evaluate(cfg, correlation_id=correlation_id)
    except Exception as exc:  # noqa: BLE001 - fail closed and surface it
        result = GateResult(
            decision=NO_GO,
            configuration_id=(
                _get(cfg, "configurationId") if isinstance(cfg, Mapping) else None
            ),
            correlation_id=correlation_id or new_id("cor"),
            config_errors=[f"evaluation error: {type(exc).__name__}: {exc}"],
        )
    teams, prohibited = _routing(cfg if isinstance(cfg, Mapping) else {})
    wise = _get(cfg, "wiseBankIntegration") if isinstance(cfg, Mapping) else {}
    wise = wise if isinstance(wise, Mapping) else {}
    context = {
        "configurationId": result.configuration_id,
        "runbookId": _get(wise, "runbook.runbookId"),
        "batchId": _get(wise, "payrollBatch.batchId"),
        "idempotencyKey": _get(wise, "payrollBatch.idempotencyKey"),
        "eventId": _get(wise, "payrollBatch.eventId"),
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
                source=SOURCE,
                severity=severity,
            )
        )

    publish(
        TOPICS["infrastructure_status"],
        "wise.payroll.release_gate.evaluated",
        {"decision": result.decision, "failedRequirements": result.failed_requirements},
        "INFO" if result.decision == GO else "WARNING",
    )
    if result.decision == GO:
        return result

    by_category: Dict[str, List[str]] = {}
    for name in result.failed_requirements:
        by_category.setdefault(REQUIREMENT_CATEGORY.get(name, "PAYMENT"), []).append(
            name
        )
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
            "wise.payroll.release_gate.no_go",
            payload,
            "ERROR",
        )
    return result


def main(argv: Optional[List[str]] = None) -> int:
    args = list(sys.argv[1:] if argv is None else argv)
    path = Path(args[0]) if args else None
    bus = build_event_bus()
    try:
        cfg: Mapping[str, Any] = load_config(path)
    except GateConfigError as exc:
        cfg = {"loadError": str(exc)}
    result = evaluate_and_publish(cfg, bus)
    print(json.dumps(result.to_dict(), indent=2))
    if result.config_errors:
        return 2
    return 0 if result.decision == GO else 1


if __name__ == "__main__":  # pragma: no cover
    sys.exit(main())
