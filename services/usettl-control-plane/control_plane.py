"""USETTL institution-wide control-plane registry and scoped pairing evaluator.

This is a policy/readiness layer, NOT a financial authorization or bank
connector. A draft pairing cannot override an existing, separate, bank-approved
KSSCP pairing. Any financial release remains with the authoritative connector.
"""
from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Mapping

NONFINANCIAL = frozenset({"READ_READINESS", "PREPARE_PAIRING", "REVIEW_EVIDENCE"})
FINANCIAL = frozenset({
    "BANK_TRANSFER", "BENEFICIARY_CREDIT", "SETTLEMENT_RELEASE",
    "NOSTRO_CROSSING", "TOKEN_REDEMPTION",
})
SECRET_FIELDS = frozenset({
    "password", "secret", "token", "privateKey", "clientSecret",
    "apiKey", "accountNumber", "iban", "credentials",
})
EXPECTED_MEMBER_SOURCE = "KSSCP_TRUST_REGISTRY_EXPORT"


class ControlPlaneConfigError(ValueError):
    """Unsafe configuration must prevent readiness."""


@dataclass(frozen=True)
class PolicyDecision:
    institution_id: str
    operation: str
    correlation_id: str
    allowed: bool
    trusted: bool
    status: str
    reason: str
    policy_digest: str
    pairing_id: str | None = None
    bank_execution_performed: bool = False
    settlement_confirmed: bool = False
    scope_disposition: str = "MANAGED_PREPARED_PAIRING"

    def as_dict(self) -> dict[str, Any]:
        return {
            "institutionId": self.institution_id,
            "operation": self.operation,
            "correlationId": self.correlation_id,
            "allowed": self.allowed,
            "trusted": self.trusted,
            "status": self.status,
            "reason": self.reason,
            "policyDigest": self.policy_digest,
            "pairingId": self.pairing_id,
            "bankExecutionPerformed": self.bank_execution_performed,
            "settlementConfirmed": self.settlement_confirmed,
            "scopeDisposition": self.scope_disposition,
        }


def _digest(value: Any) -> str:
    payload = json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=True)
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def _required(value: Any, field: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise ControlPlaneConfigError(f"{field} must be a nonempty string")
    return value.strip()


def _timestamp(value: Any, field: str) -> datetime:
    raw = _required(value, field)
    try:
        stamp = datetime.fromisoformat(raw.replace("Z", "+00:00"))
    except ValueError as exc:
        raise ControlPlaneConfigError(f"{field} invalid") from exc
    if stamp.tzinfo is None:
        raise ControlPlaneConfigError(f"{field} requires timezone")
    return stamp.astimezone(timezone.utc)


class USETTLControlPlane:
    """All discovered USETTL members + explicitly protected draft pairings.

    The KSSCP registry export is used only to DISCOVER existing pairings.
    It never creates approval: a purported active pairing is handed back to
    the bank-controlled KSSCP validator. No bank payment is ever authorized
    by this control plane.
    """

    def __init__(
        self,
        pairing_registry: Mapping[str, Any],
        terms: Mapping[str, Any],
        member_registry: Mapping[str, Any] | None = None,
        *,
        now: datetime | None = None,
    ) -> None:
        if not isinstance(pairing_registry, Mapping) or not isinstance(terms, Mapping):
            raise ControlPlaneConfigError("pairing and policy inputs must be objects")
        if pairing_registry.get("schemaVersion") != "1.0.0" or terms.get("schemaVersion") != "1.0.0":
            raise ControlPlaneConfigError("unsupported registry or terms schema")
        if terms.get("defaultDeny") is not True:
            raise ControlPlaneConfigError("default deny required")
        if "financialExecutionEnabled" in terms:
            raise ControlPlaneConfigError("global financial execution switch is forbidden")
        if terms.get("financialExecutionPolicy") != "PER_INSTITUTION_PAIRING":
            raise ControlPlaneConfigError("per-pairing execution rules required")
        if terms.get("scope") != "PREPARED_PAIRINGS_ONLY":
            raise ControlPlaneConfigError("draft restrictions must be pairing-scoped")
        if terms.get("globalFinancialExecutionOverride") != "NONE":
            raise ControlPlaneConfigError("no global execution override permitted")
        if terms.get("unknownInstitutionDisposition") != "NOT_MANAGED_NO_AUTHORIZATION":
            raise ControlPlaneConfigError("unknown institutions cannot acquire authority")
        if set(terms.get("financialOperations", [])) != FINANCIAL:
            raise ControlPlaneConfigError("unsupported financial operation vocabulary")
        execution = pairing_registry.get("executionPolicy")
        flags = (
            "networkCallsAllowed", "externalBankDeploymentPerformed",
            "livePairingCompleted", "productionActivationAuthorized",
            "paymentAuthorization", "mayMoveFunds",
        )
        if not isinstance(execution, Mapping) or any(execution.get(x) is not False for x in flags):
            raise ControlPlaneConfigError("draft registry has unsafe execution flags")
        entries = pairing_registry.get("institutions")
        policies = terms.get("institutions")
        if not isinstance(entries, list) or not entries or not isinstance(policies, list):
            raise ControlPlaneConfigError("missing prepared pairing inventory")
        prepared_by_id: dict[str, dict[str, Any]] = {}
        protected_ids: dict[str, dict[str, Any]] = {}
        for row in entries:
            if not isinstance(row, dict):
                raise ControlPlaneConfigError("invalid prepared pairing row")
            inst_id = _required(row.get("institutionId"), "institutionId")
            pairing_id = _required(row.get("pairingId"), "pairingId")
            if inst_id in prepared_by_id or pairing_id in protected_ids:
                raise ControlPlaneConfigError("duplicate prepared institution or pairing")
            if row.get("status") != "PREPARED_UNVERIFIED" or any(
                row.get(k) is not False for k in
                ("productionEnabled", "paymentDispatchEnabled", "nodeDeskActivated")
            ):
                raise ControlPlaneConfigError("unapproved pairing enabled")
            if row.get("bankAcceptanceStatus") != "NOT_VERIFIED":
                raise ControlPlaneConfigError("bank acceptance lacks independent proof")
            prepared_by_id[inst_id] = row
            protected_ids[pairing_id] = row
        policy_by_id: dict[str, dict[str, Any]] = {}
        for p in policies:
            if not isinstance(p, dict):
                raise ControlPlaneConfigError("invalid institution policy")
            inst_id = _required(p.get("institutionId"), "policy institutionId")
            if inst_id in policy_by_id or inst_id not in prepared_by_id:
                raise ControlPlaneConfigError("duplicate or unmatched policy")
            if p.get("role") != prepared_by_id[inst_id].get("role"):
                raise ControlPlaneConfigError("role mismatch")
            if p.get("institutionalAgreementSigned") is not False:
                raise ControlPlaneConfigError("bank signature unverified")
            if p.get("financialExecutionEnabled") is not False:
                raise ControlPlaneConfigError("prepared pairing must be financially disabled")
            if p.get("activationStatus") != "PENDING_INSTITUTION_ACCEPTANCE":
                raise ControlPlaneConfigError("prepared pairing activation status invalid")
            candidate_ops = p.get("financialCandidateOperations")
            read_ops = p.get("nonFinancialOperations")
            if not isinstance(candidate_ops, list) or not set(candidate_ops).issubset(FINANCIAL):
                raise ControlPlaneConfigError("invalid candidate operations")
            if not isinstance(read_ops, list) or not set(read_ops).issubset(NONFINANCIAL):
                raise ControlPlaneConfigError("invalid internal operations")
            if p.get("role") == "OBSERVER_CANDIDATE" and candidate_ops:
                raise ControlPlaneConfigError("observer cannot have financial operations")
            business = p.get("businessTerms")
            if not isinstance(business, dict) or business.get("transferLimit") is not None:
                raise ControlPlaneConfigError("unsigned transfer limit must be null")
            policy_by_id[inst_id] = p
        if set(policy_by_id) != set(prepared_by_id):
            raise ControlPlaneConfigError("prepared policy coverage incomplete")
        relationships = pairing_registry.get("candidateRelationships")
        if not isinstance(relationships, list):
            raise ControlPlaneConfigError("candidate corridor inventory missing")
        corridors: dict[str, dict[str, Any]] = {}
        for r in relationships:
            if not isinstance(r, dict):
                raise ControlPlaneConfigError("invalid candidate corridor")
            rid = _required(r.get("relationshipId"), "relationshipId")
            if rid in corridors or r.get("permission") != "NOT_GRANTED" or r.get("routingEnabled") is not False:
                raise ControlPlaneConfigError("unauthorised candidate corridor")
            if r.get("from") not in prepared_by_id or r.get("to") not in prepared_by_id:
                raise ControlPlaneConfigError("unknown corridor party")
            corridors[rid] = r

        # Only an explicitly mounted KSSCP membership export may populate this
        # view. General bank catalogues, YAML institution inventories and names
        # are NOT proof of USETTL membership or of payment authority.
        members: dict[str, dict[str, Any]] = {}
        if member_registry is not None:
            if not isinstance(member_registry, Mapping):
                raise ControlPlaneConfigError("KSSCP member registry must be an object")
            if member_registry.get("schemaVersion") != "1.0.0":
                raise ControlPlaneConfigError("unsupported member registry version")
            if member_registry.get("source") != EXPECTED_MEMBER_SOURCE:
                raise ControlPlaneConfigError("general bank directory is not a membership registry")
            clock = (now or datetime.now(timezone.utc)).astimezone(timezone.utc)
            issued = _timestamp(member_registry.get("issuedAt"), "issuedAt")
            expires = _timestamp(member_registry.get("expiresAt"), "expiresAt")
            if issued > clock or expires <= clock or expires - issued > __import__("datetime").timedelta(hours=24):
                raise ControlPlaneConfigError("member registry stale, future-dated or overlong")
            records = member_registry.get("members")
            if not isinstance(records, list):
                raise ControlPlaneConfigError("member registry must contain members")
            for row in records:
                if not isinstance(row, dict):
                    raise ControlPlaneConfigError("invalid member record")
                inst_id = _required(row.get("institutionId"), "member institutionId")
                pairing_id = _required(row.get("pairingId"), "member pairingId")
                if pairing_id in members or pairing_id in protected_ids:
                    raise ControlPlaneConfigError("member pairing overlaps a protected draft pairing")
                if row.get("status") not in ("ACTIVE", "SUSPENDED", "REVOKED", "PENDING"):
                    raise ControlPlaneConfigError("invalid member status")
                if not isinstance(row.get("name"), str) or not row["name"]:
                    raise ControlPlaneConfigError("member name required")
                members[pairing_id] = row

        self._prepared_by_id = prepared_by_id
        self._protected_by_pairing = protected_ids
        self._policies = policy_by_id
        self._relationships = corridors
        self._members = members
        self._member_registry_loaded = member_registry is not None
        self._policy_digest = _digest({
            "prepared": pairing_registry, "terms": terms, "members": member_registry,
        })
        self._bundle_id = _required(terms.get("policyBundleId"), "policyBundleId")

    @classmethod
    def from_files(
        cls, pairings_path: str | Path, terms_path: str | Path,
        member_registry_path: str | Path | None = None,
    ) -> "USETTLControlPlane":
        with open(pairings_path, encoding="utf-8") as source:
            pairings = json.load(source)
        with open(terms_path, encoding="utf-8") as source:
            terms = json.load(source)
        members = None
        if member_registry_path is not None:
            with open(member_registry_path, encoding="utf-8") as source:
                members = json.load(source)
        return cls(pairings, terms, members)

    def list_institutions(self) -> dict[str, Any]:
        prepared = [
            {
                "institutionId": inst_id,
                "name": item["name"],
                "country": item["country"],
                "pairingId": item["pairingId"],
                "pairingStatus": "PREPARED_UNVERIFIED",
                "institutionMode": self._policies[inst_id]["mode"],
                "terms": self._policies[inst_id]["businessTerms"],
                "financialExecutionEnabled": False,
                "scope": "THIS_DRAFT_PAIRING_ONLY",
            }
            for inst_id, item in sorted(self._prepared_by_id.items())
        ]
        discovered = [
            {
                "institutionId": item["institutionId"],
                "name": item["name"],
                "pairingId": pid,
                "pairingStatus": item["status"],
                "scope": "EXISTING_KSSCP_ROUTE_UNCHANGED",
                "financialAuthority": "MUST_BE_VERIFIED_BY_EXISTING_KSSCP",
            }
            for pid, item in sorted(self._members.items())
        ]
        return {
            "policyBundleId": self._bundle_id,
            "policyDigest": self._policy_digest,
            "mode": "INSTITUTION_WIDE_DISCOVERY_AND_SCOPED_POLICY",
            "financialExecutionPolicy": "PER_PAIRING_ONLY",
            "globalFinancialExecutionOverride": "NONE",
            "memberRegistryConnected": self._member_registry_loaded,
            "memberCountFromKsscpExport": len(discovered),
            "preparedPairingCount": len(prepared),
            "bankExecutionSupportedByThisService": False,
            "institutions": prepared + discovered,
        }

    def evaluate(self, request: Mapping[str, Any]) -> PolicyDecision:
        if not isinstance(request, Mapping):
            raise ValueError("request must be an object")
        if any(k in request for k in SECRET_FIELDS):
            raise ValueError("sensitive fields prohibited in control-plane API")
        institution_id = request.get("institutionId")
        operation = request.get("operation")
        correlation_id = request.get("correlationId")
        if not all(isinstance(v, str) and v.strip() for v in
                   (institution_id, operation, correlation_id)):
            raise ValueError("institutionId, operation and correlationId required")
        pairing_id = request.get("pairingId")
        if pairing_id is not None and (not isinstance(pairing_id, str) or not pairing_id):
            raise ValueError("pairingId must be a nonempty string")

        def result(
            status: str, reason: str, *, allowed: bool = False,
            disposition: str = "MANAGED_PREPARED_PAIRING",
        ) -> PolicyDecision:
            return PolicyDecision(
                institution_id=institution_id, operation=operation,
                correlation_id=correlation_id, allowed=allowed, trusted=False,
                status=status, reason=reason, policy_digest=self._policy_digest,
                pairing_id=pairing_id or (
                    self._prepared_by_id[institution_id]["pairingId"]
                    if institution_id in self._prepared_by_id else None
                ),
                scope_disposition=disposition,
            )

        if pairing_id in self._protected_by_pairing:
            if self._protected_by_pairing[pairing_id]["institutionId"] != institution_id:
                return result("DENIED", "PAIRING_OWNERSHIP_MISMATCH")
        elif pairing_id in self._members:
            record = self._members[pairing_id]
            if record["institutionId"] != institution_id:
                return result("DENIED", "PAIRING_OWNERSHIP_MISMATCH")
            if record["status"] != "ACTIVE":
                return result("DENIED", "EXISTING_PAIRING_NOT_ACTIVE")
            # IMPORTANT: not permission to execute. The existing bank/edge
            # KSSCP guard and mandate validator remain the only authority.
            return result(
                "DELEGATE_TO_EXISTING_KSSCP", "AUTHORITATIVE_BANK_ROUTE_MUST_EVALUATE",
                disposition="EXISTING_PAIRING_UNCHANGED_NO_NEW_AUTHORIZATION",
            )
        elif pairing_id is not None:
            return result("DENIED", "UNKNOWN_PAIRING_OR_MEMBERSHIP",
                          disposition="UNRECOGNISED_NO_AUTHORIZATION")
        elif operation in FINANCIAL:
            # An institution may have BOTH an older approved pairing and a new
            # pending one. Without an exact pairing ID it would be unsafe to
            # apply the draft hold across the entire institution.
            return result("DENIED", "EXACT_PAIRING_ID_REQUIRED",
                          disposition="UNSCOPED_NOT_A_GLOBAL_ROUTE_HOLD")
        elif institution_id not in self._prepared_by_id:
            return result("DENIED", "UNKNOWN_PAIRING_OR_MEMBERSHIP",
                          disposition="UNRECOGNISED_NO_AUTHORIZATION")

        if institution_id not in self._policies:
            return result("DENIED", "UNKNOWN_PREPARED_INSTITUTION")
        policy = self._policies[institution_id]
        if operation in FINANCIAL:
            if operation not in policy["financialCandidateOperations"]:
                return result("DENIED", "OPERATION_OUTSIDE_DRAFT_TERMS")
            corridor = request.get("relationshipId")
            if corridor is not None:
                record = self._relationships.get(corridor)
                if not record or institution_id not in (record["from"], record["to"]):
                    return result("DENIED", "CROSS_INSTITUTION_CORRIDOR_NOT_IN_SCOPE")
            return result("BLOCKED", "PREPARED_PAIRING_NOT_BANK_AUTHORIZED")
        if operation not in NONFINANCIAL or operation not in policy["nonFinancialOperations"]:
            return result("DENIED", "OPERATION_OUTSIDE_DRAFT_TERMS")
        if operation == "REVIEW_EVIDENCE" and not request.get("evidenceReference"):
            return result("BLOCKED", "EVIDENCE_REFERENCE_REQUIRED")
        if operation == "PREPARE_PAIRING" and request.get("relationshipId"):
            record = self._relationships.get(request["relationshipId"])
            if not record or institution_id not in (record["from"], record["to"]):
                return result("DENIED", "CROSS_INSTITUTION_CORRIDOR_NOT_IN_SCOPE")
        return result("INTERNAL_PREPARATION_ONLY", "NO_BANK_AUTHORITY_GRANTED", allowed=True)
