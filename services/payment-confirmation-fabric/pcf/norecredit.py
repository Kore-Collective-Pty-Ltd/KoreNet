"""NO_RECREDIT register (spec rule 24, §78, §125-§127).

Financial effects whose original outcome is unresolved but which already
carry internal settlement / GL / claimed-credit records are declared in
``config/omegafinal/no-recredit-register.v1.yaml`` (or ``PCF_NO_RECREDIT_CONFIG``).

``check(payment)`` is observational: it never moves, holds or releases value.

* exact configured identifier hit -> ``DO_NOT_RESUBMIT``
* same creditor account + currency + amount, no identifier hit ->
  ``MANUAL_REVIEW`` (possible resend under a new UETR/instruction id)

Amount alone never matches.
"""

from __future__ import annotations

import hashlib
import json
import os
from dataclasses import dataclass
from decimal import Decimal, InvalidOperation
from typing import Any, Dict, FrozenSet, List, Mapping, Optional, Tuple

import yaml

DEFAULT_NO_RECREDIT_CONFIG = os.environ.get(
    "PCF_NO_RECREDIT_CONFIG", "config/omegafinal/no-recredit-register.v1.yaml"
)

# Identifier kind -> payment fields compared by exact (case-insensitive) equality.
ID_FIELDS: Mapping[str, Tuple[str, ...]] = {
    "uetrs": ("uetr",),
    "endToEndIds": ("end_to_end_id",),
    "instructionIds": ("instruction_id", "end_to_end_id"),
    "externalReferences": (
        "external_reference",
        "bank_reference",
        "reference",
        "provider_reference",
        "settlement_reference",
    ),
    "koreIds": ("kore_id",),
    "instructionPks": ("instruction_pk", "source_escrow_pk"),
}

_ACCOUNT_FIELDS = ("creditor_account", "receiving_account", "account_number")


def _norm(value: Any) -> Optional[str]:
    if value is None:
        return None
    s = str(value).strip()
    return s.upper() if s else None


def _amount(value: Any) -> Optional[Decimal]:
    try:
        return (
            Decimal(str(value)).quantize(Decimal("0.01"))
            if value not in (None, "")
            else None
        )
    except (InvalidOperation, ValueError):
        return None


def _canon(obj: Any) -> str:
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), default=str)


@dataclass(frozen=True)
class NoRecreditCase:
    case_id: str
    state: str
    evidence_state: str
    reason: str
    identifiers: Mapping[str, FrozenSet[str]]
    account: Optional[str]
    currency: Optional[str]
    amount: Optional[Decimal]


class NoRecreditRegister:
    def __init__(
        self, cases: List[NoRecreditCase], config_hash: str, version: str = ""
    ) -> None:
        self.cases = cases
        self.config_hash = config_hash
        self.version = version

    @classmethod
    def load(cls, path: Optional[str] = None) -> "NoRecreditRegister":
        p = path or DEFAULT_NO_RECREDIT_CONFIG
        with open(p, encoding="utf-8") as fh:
            raw: Dict[str, Any] = yaml.safe_load(fh) or {}
        cases = []
        for c in raw.get("cases", []):
            ids = c.get("identifiers") or {}
            unknown = set(ids) - set(ID_FIELDS)
            if unknown:
                raise ValueError(
                    f"{c.get('caseId')}: unknown identifier kinds {sorted(unknown)}"
                )
            ben = c.get("beneficiary") or {}
            cases.append(
                NoRecreditCase(
                    case_id=c["caseId"],
                    state=c.get("state", "EVIDENCE_REQUIRED"),
                    evidence_state=c.get("evidenceState", "BLOCKED_EXTERNAL"),
                    reason=" ".join(str(c.get("reason", "")).split()),
                    identifiers={
                        k: frozenset(n for n in (_norm(v) for v in vals or []) if n)
                        for k, vals in ids.items()
                    },
                    account=_norm(ben.get("account")),
                    currency=_norm(ben.get("currency")),
                    amount=_amount(ben.get("amount")),
                )
            )
        return cls(
            cases,
            hashlib.sha256(_canon(raw).encode()).hexdigest(),
            str(raw.get("version", "")),
        )

    def check(self, payment: Mapping[str, Any]) -> Optional[Dict[str, Any]]:
        for case in self.cases:
            for kind, fields in ID_FIELDS.items():
                wanted = case.identifiers.get(kind)
                if not wanted:
                    continue
                for f in fields:
                    v = _norm(payment.get(f))
                    if v and v in wanted:
                        return self._result(
                            case,
                            "DO_NOT_RESUBMIT",
                            "NO_RECREDIT_REGISTERED_EFFECT",
                            kind,
                            f,
                        )
        for case in self.cases:
            if not (case.account and case.currency and case.amount is not None):
                continue
            accounts = {_norm(payment.get(f)) for f in _ACCOUNT_FIELDS} - {None}
            if (
                case.account in accounts
                and _norm(payment.get("currency")) == case.currency
                and _amount(payment.get("amount")) == case.amount
            ):
                return self._result(
                    case,
                    "MANUAL_REVIEW",
                    "POSSIBLE_RESEND_OF_NO_RECREDIT_EFFECT",
                    "beneficiary",
                    None,
                )
        return None

    def _result(
        self,
        case: NoRecreditCase,
        decision: str,
        reason: str,
        kind: str,
        field: Optional[str],
    ) -> Dict[str, Any]:
        return {
            "decision": decision,
            "reason": reason,
            "caseId": case.case_id,
            "caseState": case.state,
            "evidenceState": case.evidence_state,
            "matchedKind": kind,
            "matchedField": field,
            "caseReason": case.reason,
            "configHash": self.config_hash,
        }
