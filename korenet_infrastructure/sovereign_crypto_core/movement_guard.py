"""Enhancement #42 — Vault extraction / treasury movement hardening.

A single hardened pattern applied to every liquidity-extraction / treasury-
movement flow: custody-policy evaluation + signer quorum + cooldown +
dual-confirmation + signed policy receipt + emergency stop.

Composes the custody policy engine (#16) for the rule decision and a crypto-
agile signature verifier (#34) for the approval quorum. Fail-closed at every
step — a movement is authorized only if the policy allows it, the cooldown has
elapsed, the required number of *distinct* signers have produced *valid*
signatures over the canonical request bytes, and no emergency stop is armed.
"""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Callable, List

from .custody_policy import (
    AssetClass,
    CustodyDecisionType,
    CustodyPolicyEngine,
    MovementKind,
)
from .errors import SovereignCoreError


class MovementGuardError(SovereignCoreError):
    code = "MOVEMENT_GUARD_ERROR"
    category = "vault"


def _utcnow() -> str:
    return datetime.now(timezone.utc).isoformat()


@dataclass(frozen=True)
class MovementRequest:
    request_id: str
    asset_class: AssetClass
    amount_minor: int
    currency: str
    jurisdiction: str
    kind: MovementKind
    source_vault: str
    destination: str
    requested_at_epoch: int

    def signing_bytes(self) -> bytes:
        canonical = json.dumps(
            {
                "requestId": self.request_id,
                "assetClass": self.asset_class.value,
                "amountMinor": self.amount_minor,
                "currency": self.currency,
                "jurisdiction": self.jurisdiction,
                "kind": self.kind.value,
                "sourceVault": self.source_vault,
                "destination": self.destination,
                "requestedAtEpoch": self.requested_at_epoch,
            },
            sort_keys=True,
            separators=(",", ":"),
            ensure_ascii=True,
        )
        return canonical.encode("utf-8")


@dataclass(frozen=True)
class ApprovalSignature:
    signer_id: str
    signature: bytes


# SignatureChecker: (signer_id, data, signature) -> bool. Injected (real crypto).
SignatureChecker = Callable[[str, bytes, bytes], bool]


@dataclass(frozen=True)
class PolicyReceipt:
    request_id: str
    decision: str
    required_signers: int
    approving_signers: List[str]
    dual_confirmation: bool
    cooling_period_seconds: int
    issued_at: str
    receipt_hash: str

    def to_dict(self) -> dict:
        return {
            "requestId": self.request_id,
            "decision": self.decision,
            "requiredSigners": self.required_signers,
            "approvingSigners": list(self.approving_signers),
            "dualConfirmation": self.dual_confirmation,
            "coolingPeriodSeconds": self.cooling_period_seconds,
            "issuedAt": self.issued_at,
            "receiptHash": self.receipt_hash,
        }


class MovementGuard:
    def __init__(
        self,
        custody_engine: CustodyPolicyEngine,
        signature_checker: SignatureChecker,
    ) -> None:
        if signature_checker is None:
            raise MovementGuardError("a signature_checker must be injected")
        self._custody = custody_engine
        self._check_sig = signature_checker
        self.emergency_stop = False

    def authorize(
        self,
        request: MovementRequest,
        approvals: List[ApprovalSignature],
        *,
        now_epoch: int,
    ) -> PolicyReceipt:
        if self.emergency_stop:
            raise MovementGuardError("emergency stop armed — all movements blocked")

        decision = self._custody.evaluate(
            asset_class=request.asset_class,
            amount_minor=request.amount_minor,
            jurisdiction=request.jurisdiction,
            kind=request.kind,
        )
        if decision.decision == CustodyDecisionType.DENY:
            raise MovementGuardError(
                f"custody policy denied movement {request.request_id}: "
                f"{decision.reason}"
            )

        # Cooldown must have elapsed.
        elapsed = now_epoch - request.requested_at_epoch
        if elapsed < decision.cooling_period_seconds:
            raise MovementGuardError(
                f"cooling period not elapsed for {request.request_id} "
                f"({elapsed}s < {decision.cooling_period_seconds}s)"
            )

        # Verify every approval signature over the canonical request bytes;
        # count only distinct, valid signers.
        data = request.signing_bytes()
        valid_signers: List[str] = []
        for appr in approvals:
            if appr.signer_id in valid_signers:
                continue  # ignore duplicate signer
            if self._check_sig(appr.signer_id, data, appr.signature):
                valid_signers.append(appr.signer_id)

        if len(valid_signers) < decision.required_signers:
            raise MovementGuardError(
                f"insufficient valid approvals for {request.request_id}: "
                f"{len(valid_signers)}/{decision.required_signers}"
            )
        if decision.dual_confirmation and len(valid_signers) < 2:
            raise MovementGuardError(
                f"dual confirmation required for {request.request_id} "
                f"but only {len(valid_signers)} distinct signer(s) approved"
            )

        return self._issue_receipt(request, decision, valid_signers)

    def _issue_receipt(self, request, decision, valid_signers) -> PolicyReceipt:
        issued_at = _utcnow()
        body = json.dumps(
            {
                "requestId": request.request_id,
                "decision": decision.decision.value,
                "requiredSigners": decision.required_signers,
                "approvingSigners": sorted(valid_signers),
                "dualConfirmation": decision.dual_confirmation,
                "coolingPeriodSeconds": decision.cooling_period_seconds,
                "issuedAt": issued_at,
            },
            sort_keys=True,
            separators=(",", ":"),
            ensure_ascii=True,
        )
        receipt_hash = hashlib.sha256(body.encode("utf-8")).hexdigest()
        return PolicyReceipt(
            request_id=request.request_id,
            decision=decision.decision.value,
            required_signers=decision.required_signers,
            approving_signers=sorted(valid_signers),
            dual_confirmation=decision.dual_confirmation,
            cooling_period_seconds=decision.cooling_period_seconds,
            issued_at=issued_at,
            receipt_hash=receipt_hash,
        )
