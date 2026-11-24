"""USETTL master control-plane policy engine.

A single fail-closed authority for internal readiness decisions across multiple
institutions with distinct terms. It performs NO bank payment, account change,
currency issuance, node activation, or external transport.
"""
from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass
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


class ControlPlaneConfigError(ValueError):
    """Invalid policies must prevent the control plane from becoming ready."""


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
        }


def _json_digest(value: Any) -> str:
    canonical = json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=True)
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def _required_string(value: Any, label: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise ControlPlaneConfigError(f"{label} must be a nonempty string")
    return value


class USETTLControlPlane:
    """Immutable seven-institution policy registry and decision engine.

    Reading a prepared registry cannot grant bank authority. Approved
    financial operations require a separate, authenticated bank-controlled
    connector and verified KSSCP manifest. This service has neither.
    """

    def __init__(self, pairing_registry: Mapping[str, Any], terms: Mapping[str, Any]):
        if not isinstance(pairing_registry, Mapping) or not isinstance(terms, Mapping):
            raise ControlPlaneConfigError("registry and terms must be JSON objects")
        if pairing_registry.get("schemaVersion") != "1.0.0":
            raise ControlPlaneConfigError("unsupported pairing registry")
        if terms.get("schemaVersion") != "1.0.0":
            raise ControlPlaneConfigError("unsupported policy schema")
        if terms.get("defaultDeny") is not True:
            raise ControlPlaneConfigError("default deny cannot be disabled")
        if terms.get("financialExecutionEnabled") is not False:
            raise ControlPlaneConfigError("this release must never enable financial execution")
        execution = pairing_registry.get("executionPolicy")
        if not isinstance(execution, Mapping) or not all(
            execution.get(flag) is False for flag in (
                "networkCallsAllowed", "externalBankDeploymentPerformed",
                "livePairingCompleted", "productionActivationAuthorized",
                "paymentAuthorization", "mayMoveFunds",
            )
        ):
            raise ControlPlaneConfigError("unsafe pre-staging execution posture")
        institutions = pairing_registry.get("institutions")
        policies = terms.get("institutions")
        if not isinstance(institutions, list) or not institutions:
            raise ControlPlaneConfigError("empty pairing registry")
        if not isinstance(policies, list) or not policies:
            raise ControlPlaneConfigError("empty terms registry")
        pairings: dict[str, dict[str, Any]] = {}
        for record in institutions:
            if not isinstance(record, dict):
                raise ControlPlaneConfigError("invalid pairing")
            name = _required_string(record.get("institutionId"), "institutionId")
            if name in pairings:
                raise ControlPlaneConfigError("duplicate institutionId in pairings")
            if record.get("status") != "PREPARED_UNVERIFIED" or any(
                record.get(flag) is not False
                for flag in ("productionEnabled", "paymentDispatchEnabled", "nodeDeskActivated")
            ):
                raise ControlPlaneConfigError("live or unverified pairing flag is unsafe")
            if record.get("bankAcceptanceStatus") != "NOT_VERIFIED":
                raise ControlPlaneConfigError("bank acceptance requires independent verification")
            _required_string(record.get("pairingId"), "pairingId")
            pairings[name] = record
        policy_map: dict[str, dict[str, Any]] = {}
        for record in policies:
            if not isinstance(record, dict):
                raise ControlPlaneConfigError("invalid policy")
            name = _required_string(record.get("institutionId"), "policy institutionId")
            if name in policy_map:
                raise ControlPlaneConfigError("duplicate policy")
            role = _required_string(record.get("role"), "policy role")
            if name not in pairings or role != pairings[name].get("role"):
                raise ControlPlaneConfigError("institution/policy role mismatch")
            if record.get("institutionalAgreementSigned") is not False:
                raise ControlPlaneConfigError("agreement signature is not verified")
            ops = record.get("nonFinancialOperations")
            financial = record.get("financialCandidateOperations")
            if not isinstance(ops, list) or not set(ops).issubset(NONFINANCIAL):
                raise ControlPlaneConfigError("unknown nonfinancial operation")
            if not isinstance(financial, list) or not set(financial).issubset(FINANCIAL):
                raise ControlPlaneConfigError("unknown financial operation")
            if role == "OBSERVER_CANDIDATE" and financial:
                raise ControlPlaneConfigError("observer may not have financial operations")
            terms_for_bank = record.get("businessTerms")
            if not isinstance(terms_for_bank, dict) or terms_for_bank.get("transferLimit") is not None:
                raise ControlPlaneConfigError("unsigned transfer limit must remain null")
            policy_map[name] = record
        if set(pairings) != set(policy_map):
            raise ControlPlaneConfigError("every pairing requires one institution policy")
        relationships = pairing_registry.get("candidateRelationships")
        if not isinstance(relationships, list):
            raise ControlPlaneConfigError("candidate relationships missing")
        relation_ids: set[str] = set()
        for relation in relationships:
            if not isinstance(relation, dict):
                raise ControlPlaneConfigError("invalid corridor")
            rid = _required_string(relation.get("relationshipId"), "relationshipId")
            if rid in relation_ids or relation.get("permission") != "NOT_GRANTED":
                raise ControlPlaneConfigError("unsafe or duplicated relationship")
            if relation.get("routingEnabled") is not False:
                raise ControlPlaneConfigError("candidate corridor cannot route")
            if relation.get("from") not in pairings or relation.get("to") not in pairings:
                raise ControlPlaneConfigError("relationship references unknown institution")
            relation_ids.add(rid)
        if set(terms.get("financialOperations", [])) != FINANCIAL:
            raise ControlPlaneConfigError("financial operation vocabulary mismatch")
        self._pairings = pairings
        self._policies = policy_map
        self._relationships = {r["relationshipId"]: r for r in relationships}
        self._policy_digest = _json_digest({
            "pairings": pairing_registry, "terms": terms,
        })
        self._bundle_id = _required_string(terms.get("policyBundleId"), "policyBundleId")

    @classmethod
    def from_files(cls, pairings_path: str | Path, terms_path: str | Path) -> "USETTLControlPlane":
        with open(pairings_path, encoding="utf-8") as file:
            pairings = json.load(file)
        with open(terms_path, encoding="utf-8") as file:
            terms = json.load(file)
        return cls(pairings, terms)

    def list_institutions(self) -> dict[str, Any]:
        return {
            "policyBundleId": self._bundle_id,
            "policyDigest": self._policy_digest,
            "mode": "KORENET_INTERNAL_ONLY",
            "financialExecutionEnabled": False,
            "institutions": [
                {
                    "institutionId": name,
                    "name": item["name"],
                    "country": item["country"],
                    "pairingId": item["pairingId"],
                    "pairingStatus": "PREPARED_UNVERIFIED",
                    "institutionMode": self._policies[name]["mode"],
                    "terms": self._policies[name]["businessTerms"],
                    "productionEnabled": False,
                }
                for name, item in sorted(self._pairings.items())
            ],
        }

    def evaluate(self, request: Mapping[str, Any]) -> PolicyDecision:
        if not isinstance(request, Mapping):
            raise ValueError("request must be an object")
        if any(k in request for k in SECRET_FIELDS):
            raise ValueError("sensitive data is not accepted by the policy API")
        institution_id = request.get("institutionId")
        operation = request.get("operation")
        correlation_id = request.get("correlationId")
        if not all(isinstance(v, str) and v.strip() for v in (institution_id, operation, correlation_id)):
            raise ValueError("institutionId, operation, correlationId required")
        def result(status: str, reason: str, allowed: bool = False) -> PolicyDecision:
            pair = self._pairings.get(institution_id)
            return PolicyDecision(
                institution_id=institution_id,
                operation=operation,
                correlation_id=correlation_id,
                allowed=allowed,
                trusted=False,
                status=status,
                reason=reason,
                policy_digest=self._policy_digest,
                pairing_id=pair["pairingId"] if pair else None,
            )
        if institution_id not in self._policies:
            return result("DENIED", "UNKNOWN_INSTITUTION")
        policy = self._policies[institution_id]
        if operation in FINANCIAL:
            if operation not in policy["financialCandidateOperations"]:
                return result("DENIED", "OPERATION_OUTSIDE_INSTITUTION_AGREEMENT")
            corridor = request.get("relationshipId")
            if corridor is not None:
                relation = self._relationships.get(corridor)
                if not relation or institution_id not in (relation["from"], relation["to"]):
                    return result("DENIED", "CROSS_INSTITUTION_CORRIDOR_NOT_IN_SCOPE")
            return result("BLOCKED", "BANK_MANDATE_AND_PRODUCTION_CONNECTOR_REQUIRED")
        if operation not in NONFINANCIAL or operation not in policy["nonFinancialOperations"]:
            return result("DENIED", "OPERATION_OUTSIDE_INSTITUTION_AGREEMENT")
        if operation == "REVIEW_EVIDENCE" and not request.get("evidenceReference"):
            return result("BLOCKED", "EVIDENCE_REFERENCE_REQUIRED")
        if operation == "PREPARE_PAIRING" and request.get("relationshipId"):
            relation = self._relationships.get(request["relationshipId"])
            if not relation or institution_id not in (relation["from"], relation["to"]):
                return result("DENIED", "CROSS_INSTITUTION_CORRIDOR_NOT_IN_SCOPE")
        return result("INTERNAL_PREPARATION_ONLY", "NO_BANK_OR_FINANCIAL_AUTHORITY_GRANTED", allowed=True)
