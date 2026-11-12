"""Designated account approval policy engine (KORE-DESIGNATED-ACCOUNT-APPROVAL-V1).

Fail-closed evaluation of designated payment-destination governance. The
canonical policy spec is ``config/payments/designated-account-approval.v1.json``;
this module is a pure-stdlib, deterministic evaluator over it: creation
controls, maker/checker approval separation, payment authorization, account
change controls, high-risk escalation, approval expiry, payment lock, payment
reconciliation, audit capture and the hard invariants.

Doctrine: deny-by-default, fail-closed (the spec's ``mode`` MUST be
``FAIL_CLOSED`` — any other mode refuses to load). Every denial carries the
failed conditions plus the spec-declared required actions so callers can route
the failure via ``error_routing`` (``korenet-payment-errors`` + Teams channels).
A condition or check that cannot be evaluated counts as FAILED — never skipped.
A payment is never *made* here; this engine only decides whether the payment
path may proceed, exactly like ``policy_engine.py`` (the runbook gate still
owns live execution).

Pure standard library, deterministic, offline-testable.
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable, Dict, Iterable, List, Mapping, Optional, Sequence

try:
    import koreid  # services/shared on sys.path (tests + runtime)
except ImportError:  # pragma: no cover - package-style import fallback
    from . import koreid  # type: ignore[no-redef]

__all__ = [
    "DesignatedAccountPolicyError",
    "DesignatedAccountDecision",
    "DesignatedAccountPolicy",
    "DEFAULT_POLICY_PATH",
    "load_policy",
]

_TYPE = "DAPOL"
_DOMAIN = "POLICY"

# Canonical spec location (repo-root relative).
DEFAULT_POLICY_PATH = (
    Path(__file__).resolve().parents[2]
    / "config"
    / "payments"
    / "designated-account-approval.v1.json"
)

# Outcomes (spec-declared where applicable).
ALLOW = "ALLOW"
BLOCK_PAYMENT = "BLOCK_PAYMENT"
REAPPROVAL_REQUIRED = "REAPPROVAL_REQUIRED"
PROHIBITED = "PROHIBITED"
INVALIDATE_PAYMENT_APPROVAL = "INVALIDATE_PAYMENT_APPROVAL"
BLOCK_NEW_PAYMENTS = "BLOCK_NEW_PAYMENTS"
MATCH = "MATCH"
PAYMENT_EXCEPTION = "PAYMENT_EXCEPTION"


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


class DesignatedAccountPolicyError(Exception):
    """Raised on malformed spec or invalid input. Fail-closed."""


@dataclass(frozen=True)
class DesignatedAccountDecision:
    """The explainable outcome of one policy evaluation."""

    id: str
    permitted: bool
    outcome: str
    failed: Sequence[str] = field(default_factory=tuple)
    required_actions: Sequence[str] = field(default_factory=tuple)
    policy_id: str = ""
    correlation_id: str = ""
    at: Optional[datetime] = None

    def as_dict(self) -> Dict[str, Any]:
        return {
            "id": self.id,
            "permitted": self.permitted,
            "outcome": self.outcome,
            "failed": list(self.failed),
            "required_actions": list(self.required_actions),
            "policy_id": self.policy_id,
            "correlation_id": self.correlation_id,
            "at": self.at.isoformat() if self.at else None,
        }


def _norm_field(name: str) -> str:
    """Normalise a spec field name (``BIC_SWIFT``) for comparison."""
    return name.strip().upper().replace("-", "_").replace(" ", "_")


def _truthy(value: Any) -> bool:
    return value is True or (
        isinstance(value, str) and value.strip().upper() in ("TRUE", "YES", "1")
    )


class DesignatedAccountPolicy:
    """Evaluates designated-account rules against a loaded policy spec."""

    def __init__(
        self,
        spec: Mapping[str, Any],
        *,
        clock: Optional[Callable[[], datetime]] = None,
        event_sink: Optional[Callable[[str, Mapping[str, Any]], None]] = None,
    ) -> None:
        rules = (
            spec.get("designated_account_approval_rules")
            if isinstance(spec, Mapping)
            else None
        )
        if not isinstance(rules, Mapping):
            raise DesignatedAccountPolicyError(
                "spec must contain 'designated_account_approval_rules'"
            )
        if rules.get("mode") != "FAIL_CLOSED":
            raise DesignatedAccountPolicyError(
                "policy mode must be FAIL_CLOSED; refusing to load "
                f"mode={rules.get('mode')!r}"
            )
        self._rules = rules
        self.policy_id = rules.get("policy_id", "")
        self._clock = clock or _utcnow
        self._sink = event_sink

    # ------------------------------------------------------------------ util

    def _emit(self, subject: str, body: Mapping[str, Any]) -> None:
        if self._sink is not None:
            self._sink(subject, dict(body))

    def _decision(
        self,
        outcome: str,
        *,
        permitted: bool,
        failed: Sequence[str] = (),
        required_actions: Sequence[str] = (),
        correlation_id: str = "",
        subject: str = "designated-account.decision",
    ) -> DesignatedAccountDecision:
        when = self._clock().astimezone(timezone.utc)
        kid = koreid.mint(
            _TYPE,
            _DOMAIN,
            {
                "outcome": outcome,
                "failed": sorted(failed),
                "policy_id": self.policy_id,
                "correlation_id": correlation_id,
            },
            when=when,
        )
        decision = DesignatedAccountDecision(
            id=kid,
            permitted=permitted,
            outcome=outcome,
            failed=tuple(failed),
            required_actions=tuple(required_actions),
            policy_id=self.policy_id,
            correlation_id=correlation_id,
            at=when,
        )
        self._emit(subject, decision.as_dict())
        return decision

    @property
    def account_statuses(self) -> Sequence[str]:
        return tuple(self._rules.get("account_statuses", ()))

    @property
    def immutable_identifiers(self) -> Sequence[str]:
        return tuple(
            self._rules.get("designated_account_binding", {}).get(
                "immutable_identifiers", ()
            )
        )

    @property
    def bound_fields(self) -> Sequence[str]:
        return tuple(
            self._rules.get("designated_account_binding", {}).get("bound_fields", ())
        )

    @property
    def hard_invariants(self) -> Sequence[str]:
        return tuple(self._rules.get("hard_invariants", ()))

    @property
    def error_routing(self) -> Mapping[str, Any]:
        return dict(self._rules.get("error_routing", {}))

    @property
    def silent_failure_permitted(self) -> bool:
        return _truthy(self.error_routing.get("silent_failure"))

    # ------------------------------------------------------------- creation

    def evaluate_creation(
        self,
        checks: Any,
        *,
        correlation_id: str = "",
    ) -> DesignatedAccountDecision:
        """Evaluate designated-account creation controls.

        ``checks`` is a mapping of check-name -> passed bool, or an iterable of
        the check names that passed. Every spec check must pass; an absent or
        false check denies creation (fail-closed).
        """
        required = self._rules.get("creation_controls", {}).get("checks", ())
        if isinstance(checks, Mapping):
            passed = {k for k, v in checks.items() if _truthy(v)}
        elif isinstance(checks, Iterable) and not isinstance(checks, (str, bytes)):
            passed = set(checks)
        else:
            raise DesignatedAccountPolicyError(
                "checks must be a mapping or an iterable of passed check names"
            )
        failed = [c for c in required if c not in passed]
        return self._decision(
            ALLOW if not failed else "CREATION_DENIED",
            permitted=not failed,
            failed=failed,
            required_actions=() if not failed else ("COMPLETE_FAILED_CHECKS",),
            correlation_id=correlation_id,
            subject="designated-account.creation",
        )

    # --------------------------------------------------- approval separation

    def evaluate_approval(
        self,
        request: Mapping[str, Any],
        *,
        correlation_id: str = "",
    ) -> DesignatedAccountDecision:
        """Evaluate maker/checker approval separation on a designated account.

        ``request`` carries:
          ``created_by``        — the account creator's actor id (required)
          ``approvals``         — mapping of approval-type -> approver actor id
          ``payment_operator``  — optional operator id who will execute payments
        """
        if not isinstance(request, Mapping):
            raise DesignatedAccountPolicyError("request must be a mapping")
        sep = self._rules.get("approval_separation", {})
        required = tuple(sep.get("required_approvals", ()))
        approvals = request.get("approvals")
        if not isinstance(approvals, Mapping):
            raise DesignatedAccountPolicyError(
                "request.approvals must be a mapping of approval-type -> approver"
            )
        creator = request.get("created_by") or ""
        operator = request.get("payment_operator") or ""
        if not creator:
            raise DesignatedAccountPolicyError("request.created_by is required")

        failed: List[str] = []
        for approval_type in required:
            approver = approvals.get(approval_type)
            if not approver:
                failed.append(f"MISSING_APPROVAL:{approval_type}")
                continue
            if sep.get("creator_cannot_approve") and approver == creator:
                failed.append(f"CREATOR_SELF_APPROVED:{approval_type}")
            if (
                sep.get("payment_operator_cannot_self_approve_destination")
                and operator
                and approver == operator
            ):
                failed.append(f"OPERATOR_SELF_APPROVED_DESTINATION:{approval_type}")

        return self._decision(
            ALLOW if not failed else "APPROVAL_DENIED",
            permitted=not failed,
            failed=failed,
            correlation_id=correlation_id,
            subject="designated-account.approval",
        )

    # ------------------------------------------------------- payment authz

    def _check_condition(
        self,
        condition: str,
        account: Mapping[str, Any],
        instruction: Mapping[str, Any],
        context: Mapping[str, Any],
    ) -> bool:
        """Evaluate one payment_authorization_rule condition. Unresolvable -> False."""
        dest = instruction.get("account")
        if not isinstance(dest, Mapping):
            dest = instruction

        if condition == "ACCOUNT_STATUS_EQUALS_APPROVED":
            return account.get("status") == "APPROVED"
        if condition == "BENEFICIARY_MATCHES_PAYMENT_INSTRUCTION":
            return bool(instruction.get("beneficiary_id")) and instruction.get(
                "beneficiary_id"
            ) == account.get("beneficiary_id")
        if condition == "DESIGNATED_ACCOUNT_MATCHES_PAYMENT_INSTRUCTION":
            if instruction.get("designated_account_id") != account.get(
                "designated_account_id"
            ):
                return False
            # The destination identifier itself is mandatory.
            if not dest.get("account_number_or_iban") or dest.get(
                "account_number_or_iban"
            ) != account.get("account_number_or_iban"):
                return False
            # Every bound field carried on the instruction must equal the
            # approved account's value — partial destination data never
            # silently passes.
            for f in self.bound_fields:
                key = f.lower()
                if key in ("permitted_payment_rails",):
                    continue
                if key in dest and dest.get(key) != account.get(key):
                    return False
            return True
        if condition == "CURRENCY_MATCHES_APPROVED_ACCOUNT":
            return bool(instruction.get("currency")) and instruction.get(
                "currency"
            ) == account.get("currency")
        if condition == "PAYMENT_RAIL_IS_PERMITTED":
            rail = instruction.get("payment_rail")
            permitted = account.get("permitted_payment_rails") or ()
            return bool(rail) and rail in permitted
        if condition == "COMPLIANCE_STATUS_CURRENT":
            status = context.get("compliance_status", account.get("compliance_status"))
            return status == "CURRENT" and not _truthy(
                context.get("compliance_hold", account.get("compliance_hold"))
            )
        if condition == "NO_ACCOUNT_HOLD":
            return not _truthy(
                context.get("account_hold", account.get("hold", account.get("on_hold")))
            )
        if condition == "NO_ACCOUNT_CHANGE_PENDING":
            return not _truthy(
                context.get(
                    "account_change_pending",
                    account.get("change_pending", account.get("pending_change")),
                )
            )
        # Unknown condition from the spec: fail closed (never auto-pass).
        return False

    def evaluate_payment_authorization(
        self,
        account: Mapping[str, Any],
        instruction: Mapping[str, Any],
        context: Optional[Mapping[str, Any]] = None,
        *,
        correlation_id: str = "",
    ) -> DesignatedAccountDecision:
        """Evaluate whether ``instruction`` may pay into ``account``.

        Honours the spec's ``operator`` (ALL | ANY) over the declared
        ``conditions``. Any failure applies the spec ``failure_action``
        (BLOCK_PAYMENT) and returns every failed condition.
        """
        if not isinstance(account, Mapping) or not isinstance(instruction, Mapping):
            raise DesignatedAccountPolicyError(
                "account and instruction must be mappings"
            )
        rule = self._rules.get("payment_authorization_rule", {})
        conditions = tuple(rule.get("conditions", ()))
        operator = str(rule.get("operator", "ALL")).upper()
        if operator not in ("ALL", "ANY"):
            raise DesignatedAccountPolicyError(f"unsupported operator {operator!r}")
        if not conditions:
            raise DesignatedAccountPolicyError(
                "payment_authorization_rule has no conditions"
            )
        ctx = context or {}

        failed = [
            c
            for c in conditions
            if not self._check_condition(c, account, instruction, ctx)
        ]
        permitted = (not failed) if operator == "ALL" else (
            len(failed) < len(conditions)
        )
        outcome = ALLOW if permitted else rule.get("failure_action", BLOCK_PAYMENT)
        return self._decision(
            outcome,
            permitted=permitted,
            failed=failed,
            required_actions=() if permitted else (outcome,),
            correlation_id=correlation_id,
            subject="designated-account.payment-authorization",
        )

    # -------------------------------------------------------- change control

    def evaluate_account_change(
        self,
        changed_fields: Iterable[str],
        context: Optional[Mapping[str, Any]] = None,
        *,
        correlation_id: str = "",
    ) -> DesignatedAccountDecision:
        """Evaluate a change to a designated account.

        ``changed_fields`` are the field names being modified (any casing).
        ``context`` may carry ``triggers`` (iterable of high-risk trigger names,
        e.g. PAYMENT_REDIRECT_REQUEST) and ``automatic_substitution`` (bool —
        always PROHIBITED by spec).
        """
        ctl = self._rules.get("account_change_controls", {})
        reapproval = {_norm_field(f) for f in ctl.get("changes_requiring_reapproval", ())}
        on_change = tuple(ctl.get("on_change", ()))
        hr = self._rules.get("high_risk_change_rule", {})
        trigger_names = {_norm_field(t) for t in hr.get("trigger_examples", ())}
        ctx = context or {}

        if _truthy(ctx.get("automatic_substitution")):
            return self._decision(
                PROHIBITED,
                permitted=False,
                failed=("AUTOMATIC_SUBSTITUTION_PROHIBITED",),
                required_actions=on_change,
                correlation_id=correlation_id,
                subject="designated-account.change",
            )

        triggers = {
            _norm_field(t) for t in ctx.get("triggers", ()) or ()
        } & trigger_names
        hit_fields = sorted({_norm_field(f) for f in changed_fields} & reapproval)

        if triggers:
            return self._decision(
                BLOCK_PAYMENT,
                permitted=False,
                failed=sorted(triggers) + hit_fields,
                required_actions=tuple(hr.get("action", ())),
                correlation_id=correlation_id,
                subject="designated-account.change",
            )
        if hit_fields:
            return self._decision(
                REAPPROVAL_REQUIRED,
                permitted=False,
                failed=hit_fields,
                required_actions=on_change,
                correlation_id=correlation_id,
                subject="designated-account.change",
            )
        return self._decision(
            ALLOW,
            permitted=True,
            correlation_id=correlation_id,
            subject="designated-account.change",
        )

    # --------------------------------------------------------- payment lock

    def evaluate_post_approval_destination_change(
        self,
        *,
        payment_approved: bool,
        destination_changed: bool,
        correlation_id: str = "",
    ) -> DesignatedAccountDecision:
        """Payment lock: destination is locked at payment approval; any
        post-approval change invalidates the approval."""
        lock = self._rules.get("payment_lock", {})
        if payment_approved and destination_changed:
            outcome = lock.get(
                "post_approval_destination_change", INVALIDATE_PAYMENT_APPROVAL
            )
            return self._decision(
                outcome,
                permitted=False,
                failed=("DESTINATION_CHANGED_AFTER_APPROVAL",),
                required_actions=(
                    lock.get("required_action", "REVALIDATE_AND_REAPPROVE_PAYMENT"),
                ),
                correlation_id=correlation_id,
                subject="designated-account.payment-lock",
            )
        return self._decision(
            ALLOW,
            permitted=True,
            correlation_id=correlation_id,
            subject="designated-account.payment-lock",
        )

    # ------------------------------------------------------------- expiry

    def evaluate_expiry(
        self,
        account: Mapping[str, Any],
        *,
        correlation_id: str = "",
    ) -> DesignatedAccountDecision:
        """Approval expiry: an EXPIRED (or flagged approval-expired) account
        blocks new payments."""
        expired = (
            account.get("status") == "EXPIRED"
            or _truthy(account.get("approval_expired"))
        )
        if expired:
            action = self._rules.get("approval_expiry", {}).get(
                "expired_account_action", BLOCK_NEW_PAYMENTS
            )
            return self._decision(
                action,
                permitted=False,
                failed=("ACCOUNT_APPROVAL_EXPIRED",),
                required_actions=(action,),
                correlation_id=correlation_id,
                subject="designated-account.expiry",
            )
        return self._decision(
            ALLOW,
            permitted=True,
            correlation_id=correlation_id,
            subject="designated-account.expiry",
        )

    # ------------------------------------------------------ reconciliation

    def evaluate_reconciliation(
        self,
        actual_credit_account: Any,
        approved_designated_account: Any,
        *,
        correlation_id: str = "",
    ) -> DesignatedAccountDecision:
        """ACTUAL_CREDIT_ACCOUNT_EQUALS_APPROVED_DESIGNATED_ACCOUNT."""
        rec = self._rules.get("payment_reconciliation", {})
        match = (
            actual_credit_account is not None
            and actual_credit_account == approved_designated_account
        )
        if match:
            return self._decision(
                MATCH,
                permitted=True,
                correlation_id=correlation_id,
                subject="designated-account.reconciliation",
            )
        actions = tuple(rec.get("mismatch_action", ()))
        return self._decision(
            PAYMENT_EXCEPTION,
            permitted=False,
            failed=("ACTUAL_CREDIT_ACCOUNT_MISMATCH",),
            required_actions=actions,
            correlation_id=correlation_id,
            subject="designated-account.reconciliation",
        )

    # -------------------------------------------------------------- audit

    def missing_audit_fields(self, record: Mapping[str, Any]) -> List[str]:
        """Return spec-required audit capture fields absent/empty in ``record``."""
        capture = self._rules.get("audit", {}).get("capture", ())
        return [
            f
            for f in capture
            if f.lower() not in record or record.get(f.lower()) in (None, "", (), [])
        ]

    def verify_invariants(
        self, attestations: Mapping[str, bool]
    ) -> List[str]:
        """Batch-check the spec's hard invariants against caller attestations.

        ``attestations`` maps invariant-name -> satisfied bool. An invariant
        that is not attested counts as VIOLATED (fail-closed).
        """
        return [
            name
            for name in self.hard_invariants
            if not _truthy(attestations.get(name))
        ]


def load_policy(
    path: Optional[Any] = None,
    **kwargs: Any,
) -> DesignatedAccountPolicy:
    """Load the canonical spec (default ``DEFAULT_POLICY_PATH``) into a policy."""
    p = Path(path) if path else DEFAULT_POLICY_PATH
    with open(p, encoding="utf-8-sig") as fh:
        spec = json.load(fh)
    return DesignatedAccountPolicy(spec, **kwargs)
