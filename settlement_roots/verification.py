"""Bank evidence + route-verification workflow (SETTLEMENT-006).

A route progresses through spec.bankVerification.allowedBankStatuses and can
only reach VERIFIED when:

  1. every evidence type in spec.bankVerification.requiredEvidence has been
     registered from an authenticated external bank source; and
  2. two DISTINCT authorized reviewers approve.

Platform/dashboard reports are not evidence (spec platformEvidence
limitation). Synthetic references are prohibited (finalInstruction).

Also implements root activation: spec.activationRules conditions must all be
met AND handoff.productionActivationAuthorized must be true — the spec ships
it false, so activation always fails closed today.
"""
from __future__ import annotations

from typing import Any, Callable, Dict, List, Optional, Protocol

from .errors import SettlementBlocked
from .model import (BankEvidence, RailRoute, SettlementRoot,
                    REQUIRED_EVIDENCE, BANK_STATUSES)
from .spec import HandoffSpec


class EvidenceAuthenticator(Protocol):
    """Authenticates that an evidence artifact genuinely came from the
    claimed external bank channel."""

    def authenticate(self, source: str, artifact_hash: str,
                     detail: Dict[str, Any]) -> bool: ...


class StaticEvidenceAuthenticator:
    """Dev/test authenticator: a source is trusted iff pre-registered."""

    def __init__(self, trusted_sources: Optional[List[str]] = None):
        self.trusted = set(trusted_sources or [])

    def authenticate(self, source: str, artifact_hash: str,
                     detail: Dict[str, Any]) -> bool:
        return source in self.trusted and bool(artifact_hash)


# bank_status progression allowed by the workflow
_STATUS_ORDER = {
    "UNIDENTIFIED": 0,
    "IDENTIFIED": 1,
    "DUE_DILIGENCE_PENDING": 2,
    "ACCOUNT_VERIFICATION_PENDING": 3,
    "ROUTE_VERIFICATION_PENDING": 4,
    "VERIFIED": 5,
    "SUSPENDED": -1,
    "REJECTED": -2,
}


class VerificationService:
    def __init__(self, spec: HandoffSpec,
                 authenticator: Optional[EvidenceAuthenticator] = None,
                 authorized_reviewers: Optional[List[str]] = None):
        self.spec = spec
        self.authenticator = authenticator
        self.authorized_reviewers = set(authorized_reviewers or [])

    # -- evidence intake ----------------------------------------------------

    def register_evidence(self, route: RailRoute, evidence: BankEvidence, *,
                          correlation_id: str = "") -> None:
        """Register authenticated external bank evidence against a route."""
        if evidence.evidence_type not in self.spec.required_evidence:
            raise SettlementBlocked(
                "EVIDENCE_TYPE_UNKNOWN", "UNKNOWN_EVIDENCE_TYPE",
                f"evidence type {evidence.evidence_type!r} is not a required "
                "bank evidence type",
                category="VALIDATION", correlation_id=correlation_id,
                settlement_root_id=route.root_id)
        if self.authenticator is None:
            raise SettlementBlocked(
                "BANK_ROUTE_UNVERIFIED", "AUTHENTICATOR_MISSING",
                "no evidence authenticator configured — evidence cannot be "
                "accepted",
                category="SETTLEMENT", correlation_id=correlation_id,
                settlement_root_id=route.root_id)
        if not self.authenticator.authenticate(
                evidence.source, evidence.artifact_hash, {"type": evidence.evidence_type}):
            raise SettlementBlocked(
                "BANK_ROUTE_UNVERIFIED", "UNAUTHENTICATED_EVIDENCE",
                f"evidence source {evidence.source!r} failed authentication; "
                "platform-reported status is not bank evidence",
                category="SETTLEMENT", correlation_id=correlation_id,
                settlement_root_id=route.root_id)
        route.evidence.append(evidence)
        self._progress_bank_status(route)

    def _progress_bank_status(self, route: RailRoute) -> None:
        """Advance bank_status to the furthest warranted non-terminal step.
        VERIFIED is only ever set by approve(), never here."""
        have = {e.evidence_type for e in route.evidence}
        if {"BANK_LEGAL_IDENTITY", "BANK_REGULATORY_IDENTITY"} <= have:
            order = _STATUS_ORDER[route.bank_status]
            if 0 <= order < _STATUS_ORDER["DUE_DILIGENCE_PENDING"]:
                route.bank_status = "DUE_DILIGENCE_PENDING"
        if "ACCOUNT_OWNERSHIP_CONFIRMATION" in have and \
                "SETTLEMENT_ACCOUNT_CONFIRMATION" in have:
            if _STATUS_ORDER.get(route.bank_status, 0) < _STATUS_ORDER["ACCOUNT_VERIFICATION_PENDING"]:
                route.bank_status = "ACCOUNT_VERIFICATION_PENDING"
        if "ROUTING_IDENTIFIER_CONFIRMATION" in have:
            if _STATUS_ORDER.get(route.bank_status, 0) < _STATUS_ORDER["ROUTE_VERIFICATION_PENDING"]:
                route.bank_status = "ROUTE_VERIFICATION_PENDING"

    # -- route verification --------------------------------------------------

    def approve_route(self, route: RailRoute, *,
                      reviewer_one: str, reviewer_two: str,
                      correlation_id: str = "") -> None:
        """Two-reviewer verification of a bank route.

        Requires every spec.required_evidence type present, two distinct
        authorized reviewers, and the route not SUSPENDED/REJECTED.
        """
        if route.bank_status in ("SUSPENDED", "REJECTED"):
            raise SettlementBlocked(
                "BANK_ROUTE_UNVERIFIED", f"ROUTE_{route.bank_status}",
                f"route is {route.bank_status}",
                category="SETTLEMENT", severity="CRITICAL",
                correlation_id=correlation_id, settlement_root_id=route.root_id)
        missing = route.missing_evidence(self.spec.required_evidence)
        if missing:
            raise SettlementBlocked(
                "BANK_ROUTE_UNVERIFIED", "EVIDENCE_INCOMPLETE",
                f"missing required bank evidence: {', '.join(missing)}",
                category="SETTLEMENT", correlation_id=correlation_id,
                settlement_root_id=route.root_id)
        if not reviewer_one or not reviewer_two or reviewer_one == reviewer_two:
            raise SettlementBlocked(
                "AUTHORIZATION_MISSING", "FOUR_EYES_REQUIRED",
                "two distinct authorized reviewers must approve bank verification",
                category="COMPLIANCE", correlation_id=correlation_id,
                settlement_root_id=route.root_id)
        if self.authorized_reviewers and (
                reviewer_one not in self.authorized_reviewers
                or reviewer_two not in self.authorized_reviewers):
            raise SettlementBlocked(
                "AUTHORIZATION_MISSING", "REVIEWER_NOT_AUTHORIZED",
                "reviewer is not in the authorized reviewer set",
                category="COMPLIANCE", correlation_id=correlation_id,
                settlement_root_id=route.root_id)
        route.reviewer_approvals = [reviewer_one, reviewer_two]
        route.bank_status = "VERIFIED"
        route.bank_route_verified = True
        route.status = "VERIFIED"

    def suspend_route(self, route: RailRoute, reason: str) -> None:
        route.bank_status = "SUSPENDED"
        route.bank_route_verified = False
        route.enabled = False
        route.status = "SUSPENDED"

    # -- root activation ------------------------------------------------------

    def activation_readiness(self, root: SettlementRoot) -> List[str]:
        """Returns unmet activation conditions across the root's rails.

        Maps spec.activationRules entries to verifiable root/route state.
        Everything missing is listed; empty list means conditions met
        (productionActivationAuthorized is still checked separately)."""
        unmet: List[str] = []
        key_map = {
            "ZAR": {"EFT": "ZAR_EFT_ROOT_VERIFIED", "RTGS": "ZAR_RTGS_ROOT_VERIFIED"},
            "USD": {"ACH": "USD_ACH_ROOT_VERIFIED", "FEDWIRE": "USD_FEDWIRE_ROOT_VERIFIED"},
        }
        rules = self.spec.activation_rules
        for rail, route in root.routes.items():
            rule_key = key_map.get(root.currency, {}).get(rail)
            required = rules.get(rule_key, []) if rule_key else []
            for cond in required:
                ok = self._condition_met(root, route, cond)
                if not ok:
                    unmet.append(f"{rail}:{cond}")
        if root.originator.kyc_status != "VERIFIED":
            unmet.append("originator_kyc_not_verified")
        if root.beneficiary and root.beneficiary.kyc_status not in ("VERIFIED", ""):
            unmet.append("beneficiary_kyc_not_verified")
        return sorted(set(unmet))

    @staticmethod
    def _condition_met(root: SettlementRoot, route: RailRoute, cond: str) -> bool:
        orig = root.originator
        bene = root.beneficiary
        checks: Dict[str, Any] = {
            "originator_legal_entity_verified":
                bool(orig.legal_entity_id) and orig.kyc_status == "VERIFIED",
            "originating_account_verified":
                orig.account_ownership_status == "VERIFIED" and bool(orig.account_token),
            "sponsoring_or_originating_bank_verified":
                route.bank_route_verified,
            "sending_institution_verified": route.bank_route_verified,
            "receiving_institution_verified": route.bank_route_verified,
            "odfi_verified": route.bank_route_verified,
            "rdfi_verified": route.bank_route_verified,
            "sending_bank_verified": route.bank_route_verified,
            "receiving_bank_verified": route.bank_route_verified,
            "beneficiary_account_verified":
                bene.account_ownership_status == "VERIFIED" and bool(bene.account_token),
            "branch_and_bank_identifiers_verified": route.bank_route_verified,
            "institution_identifiers_verified": route.bank_route_verified,
            "ach_company_id_verified": route.bank_route_verified,
            "routing_identifiers_verified": route.bank_route_verified,
            "compliance_approved":
                orig.kyc_status == "VERIFIED" and bene.kyc_status in ("VERIFIED", ""),
            "authorized_signers_approved": bool(orig.authorized_signer_ids),
            "payment_authorization_approved": route.bank_route_verified,
            "successful_bank_connectivity_test":
                any(e.evidence_type == "BANK_CONNECTIVITY_TEST" for e in route.evidence),
        }
        return bool(checks.get(cond, False))

    def activate_root(self, root: SettlementRoot) -> None:
        """Attempt production activation of a root.

        Always blocked today: productionActivationAuthorized is false in the
        handoff and every condition must be met. This method can therefore
        only ever raise or (in a future authorized spec) enable the root.
        """
        unmet = self.activation_readiness(root)
        if unmet:
            raise SettlementBlocked(
                "BANK_ROUTE_UNVERIFIED", "ACTIVATION_CONDITIONS_UNMET",
                f"unmet activation conditions: {', '.join(unmet)}",
                category="SETTLEMENT", severity="CRITICAL",
                settlement_root_id=root.root_id)
        if not self.spec.production_activation_authorized:
            raise SettlementBlocked(
                "AUTHORIZATION_MISSING", "PRODUCTION_ACTIVATION_NOT_AUTHORIZED",
                "productionActivationAuthorized is false in the handoff — "
                "root activation is blocked",
                category="SETTLEMENT", severity="CRITICAL",
                settlement_root_id=root.root_id)
        root.status = "ACTIVE"
        root.enabled = True
        for route in root.routes.values():
            if route.bank_route_verified:
                route.enabled = True
