"""Amount-banded approval policy for gated runbook proposals.

Owner policy (``release/korenet-777/approval-policy.json``, 2026-11-29):

  amount <= 5,000,000.00      STANDARD  confirmation phrase + PNR preflight + approval envelope
  amount >  5,000,000.00      APPROVER  plus one named human approver
  amount >  500,000,000.00    OWNER     the owner must be the approver
  amount >  5,000,000,000.00  QUORUM    two distinct human approvers, one of them the owner

An amount that is missing or not an exact DECIMAL_STRING is evaluated at the
highest band (fail-closed). Automated authorities never count as approvers.
Non-money runbooks need no named approver; the standard gate still applies.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from decimal import Decimal
from pathlib import Path
from typing import Any, Dict, List, Mapping, Optional, Sequence, Tuple

from korenet_infrastructure.release777.canonical import (
    MoneyFormatError,
    parse_decimal_string,
)

DEFAULT_POLICY_PATH = (
    Path(__file__).resolve().parents[2]
    / "release"
    / "korenet-777"
    / "approval-policy.json"
)


class ApprovalPolicyError(ValueError):
    """The approval policy is missing or malformed."""


@dataclass(frozen=True)
class Band:
    tier: str
    above: Decimal
    approvers: int
    owner_required: bool


@dataclass(frozen=True)
class ApprovalPolicy:
    policy_id: str
    owner_id: str
    amount_basis: str
    bands: Tuple[Band, ...]
    undetermined_tier: str
    non_money_tier: str

    def band(self, tier: str) -> Band:
        return next(b for b in self.bands if b.tier == tier)


def parse_policy(doc: Mapping[str, Any]) -> ApprovalPolicy:
    problems: List[str] = []
    if doc.get("schemaVersion") != "1.0.0":
        problems.append("schemaVersion must be 1.0.0")
    owner = (doc.get("owner") or {}).get("approverId")
    if not isinstance(owner, str) or not owner.strip():
        problems.append("owner.approverId is required")
    if doc.get("comparison") != "STRICTLY_GREATER_THAN":
        problems.append("comparison must be STRICTLY_GREATER_THAN")
    if doc.get("automatedApproversCount") is not False:
        problems.append("automatedApproversCount must be false")

    bands: List[Band] = []
    for index, raw in enumerate(doc.get("bands") or []):
        try:
            above = parse_decimal_string(raw.get("above"))
        except MoneyFormatError as exc:
            problems.append(f"bands[{index}].above: {exc}")
            continue
        approvers = raw.get("approvers")
        if (
            not isinstance(approvers, int)
            or isinstance(approvers, bool)
            or approvers < 0
        ):
            problems.append(f"bands[{index}].approvers must be a non-negative integer")
            continue
        owner_required = raw.get("ownerRequired")
        if not isinstance(owner_required, bool):
            problems.append(f"bands[{index}].ownerRequired must be a JSON boolean")
            continue
        bands.append(Band(str(raw.get("tier")), above, approvers, owner_required))

    if not bands:
        problems.append("at least one band is required")
    else:
        if bands[0].above != Decimal("0"):
            problems.append("the first band must start above 0.00")
        if len({b.tier for b in bands}) != len(bands):
            problems.append("band tiers must be unique")
        for lower, upper in zip(bands, bands[1:]):
            if upper.above <= lower.above:
                problems.append(f"band {upper.tier} must start above band {lower.tier}")
            if upper.approvers < lower.approvers or (
                lower.owner_required and not upper.owner_required
            ):
                problems.append(
                    f"band {upper.tier} may not relax the approval required by {lower.tier}"
                )
        for band in bands:
            if band.owner_required and band.approvers < 1:
                problems.append(f"band {band.tier} requires the owner but no approvers")

    tiers = [b.tier for b in bands]
    undetermined = doc.get("undeterminedAmountTier")
    if not bands or undetermined != tiers[-1]:
        problems.append("undeterminedAmountTier must be the highest band (fail-closed)")
    non_money = doc.get("nonMoneyRunbookTier")
    if non_money not in tiers:
        problems.append("nonMoneyRunbookTier must name a band")

    if problems:
        raise ApprovalPolicyError("; ".join(problems))
    return ApprovalPolicy(
        policy_id=str(doc.get("policyId")),
        owner_id=owner,
        amount_basis=str(doc.get("amountBasis")),
        bands=tuple(bands),
        undetermined_tier=str(undetermined),
        non_money_tier=str(non_money),
    )


def load_policy(path: Path | str = DEFAULT_POLICY_PATH) -> ApprovalPolicy:
    try:
        doc = json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise ApprovalPolicyError(f"cannot load approval policy {path}: {exc}") from exc
    if not isinstance(doc, dict):
        raise ApprovalPolicyError("approval policy root must be an object")
    return parse_policy(doc)


def required_approval(
    policy: ApprovalPolicy,
    amount: Any,
    *,
    moves_money: bool,
    currency: Optional[str] = None,
) -> Dict[str, Any]:
    """The approval a single gated execution needs, given its total amount."""
    if not moves_money:
        band, reason = policy.band(policy.non_money_tier), "runbook moves no money"
    else:
        try:
            value = parse_decimal_string(amount)
            if value < 0:
                raise MoneyFormatError("amount may not be negative")
        except MoneyFormatError as exc:
            band = policy.band(policy.undetermined_tier)
            reason = f"amount undetermined ({exc}); highest band applies"
        else:
            band = policy.bands[0]
            for candidate in policy.bands[1:]:
                if value > candidate.above:
                    band = candidate
            if band is policy.bands[0]:
                reason = f"{amount} is within the base band"
            else:
                reason = f"{amount} is above {band.above:,.2f}"
    return {
        "policyId": policy.policy_id,
        "tier": band.tier,
        "approversRequired": band.approvers,
        "ownerRequired": band.owner_required,
        "ownerId": policy.owner_id if band.owner_required else None,
        "amount": amount if moves_money else None,
        "currency": currency if moves_money else None,
        "amountBasis": policy.amount_basis,
        "automatedApproversCount": False,
        "reason": reason,
    }


def verify_approvals(
    requirement: Mapping[str, Any], approvals: Sequence[Mapping[str, Any]]
) -> List[str]:
    """Problems preventing ``approvals`` from satisfying ``requirement`` (empty = satisfied).

    Each approval must be an object declaring ``automated: false`` explicitly to
    count. Approver IDs are compared trimmed and case-insensitively, so one person
    cannot count twice by varying spacing or capitalisation.
    """
    humans = {
        normalise_approver_id(a.get("approverId"))
        for a in approvals
        if isinstance(a, Mapping)
        and a.get("automated") is False
        and normalise_approver_id(a.get("approverId"))
    }
    owner = normalise_approver_id(requirement.get("ownerId"))
    problems: List[str] = []
    needed = int(requirement["approversRequired"])
    if len(humans) < needed:
        problems.append(
            f"{requirement['tier']} needs {needed} distinct human approver(s), got {len(humans)}"
        )
    if requirement.get("ownerRequired") and (not owner or owner not in humans):
        problems.append(
            f"{requirement['tier']} requires approval by the owner ({requirement.get('ownerId')})"
        )
    return problems


def normalise_approver_id(value: Any) -> str:
    return value.strip().casefold() if isinstance(value, str) else ""
