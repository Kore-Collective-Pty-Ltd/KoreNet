#!/usr/bin/env python3
# W17-TRUTH: asserted payment/settlement statuses in operator/report
# output relabelled UNVERIFIED / NOT_* / UNCONFIRMED / NOT_POSTED — this
# surface holds no rail/ledger/bank evidence. truthNote: read/report
# surface; status fields emitted here are claims, not evidence, unless
# explicitly evidenced upstream.
"""
KoreNet Portal Orchestrator
Comprehensive cross-module integration with AI/ML, personas, and smart contracts
"""

import hashlib
import hmac
import json
import os
import time
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from enum import Enum
from typing import Any, Dict, List, Optional

import requests

KORENET_API_URL = os.getenv("KORENET_API_URL", "https://api.korenet.cloud/api/v1")
KOREROUTER_URL = os.getenv("KOREROUTER_URL", "https://router.korenet.cloud/api/v1")
ORACLE_URL = os.getenv("ORACLE_URL", "https://koreoracle.korenet.cloud/api/v1")
SETTLEMENT_URL = os.getenv("SETTLEMENT_URL", "https://settlement.korenet.cloud/api/v1")
SYMBOLIC_URL = os.getenv("SYMBOLIC_URL", "https://symbolic.korenet.cloud/api/v1")
PASSPORT_URL = os.getenv("PASSPORT_URL", "https://passport.korenet.cloud/api/v1")
KORENOW_URL = os.getenv("KORENOW_URL", "https://now.korenet.cloud/api/v1")
ESCROW_URL = os.getenv("ESCROW_URL", "https://escrow.korenet.cloud/api/v1")
NVIDIA_AI_URL = os.getenv("NVIDIA_AI_URL", "https://ai.nvidia.com/api/v1")
KOREPULSE_URL = os.getenv("KOREPULSE_URL", "https://pulse.korenet.cloud/api/v1")

# Credentials resolve from the environment only — no in-source defaults.
# With either unset, module calls fail closed below rather than presenting a
# publicly-known key as a signature.
JWT_SECRET = os.getenv("JWT_SECRET_KEY", "")
LICK_HMAC_KEY = os.getenv("LICK_HMAC_KEY", "")


class PersonaType(Enum):
    """AI Persona Types"""

    SETTLEMENT_EXPERT = "settlement-expert"
    COMPLIANCE_OFFICER = "compliance-officer"
    BLOCKCHAIN_ANALYST = "blockchain-analyst"
    RISK_MANAGER = "risk-manager"
    OPERATIONS_LEAD = "operations-lead"
    FRAUD_DETECTIVE = "fraud-detective"


class ModuleType(Enum):
    """KoreNet Module Types"""

    ROUTER = "router"
    ORACLE = "oracle"
    SETTLEMENT = "settlement"
    SYMBOLIC = "symbolic"
    PASSPORT = "passport"
    KORENOW = "korenow"
    ESCROW = "escrow"
    KOREPULSE = "korepulse"
    E2E = "e2e"


@dataclass
class TransactionContext:
    """Transaction context for AI/ML processing"""

    reference: str
    amount: float
    currency: str
    status: str
    koreid: str
    blockchain_anchor: Optional[str] = None
    escrow_contract: Optional[str] = None
    bank_msg_id: Optional[str] = None
    swift_ref: Optional[str] = None
    timestamp: Optional[str] = None
    metadata: Optional[Dict[str, Any]] = None


@dataclass
class AIModelResponse:
    """AI Model Response"""

    persona: PersonaType
    message: str
    confidence: float
    predictions: List[Dict[str, Any]]
    recommendations: List[str]
    risk_score: float
    timestamp: str
    evidence_source: str = "unknown"


@dataclass
class OrchestratorResponse:
    """Orchestrator Response"""

    success: bool
    transaction_id: str
    modules_executed: List[str]
    ai_insights: List[AIModelResponse]
    validation_results: Dict[str, Any]
    monitoring_data: Dict[str, Any]
    timestamp: str
    errors: Optional[List[str]] = None


class KoreNetOrchestrator:
    """
    Comprehensive KoreNet Orchestrator
    Integrates all modules with AI/ML, personas, and smart contracts
    """

    def __init__(self):
        self.session = requests.Session()
        self.session.headers.update(
            {
                "Authorization": f"Bearer {JWT_SECRET}",
                "Content-Type": "application/json",
            }
        )

    def _generate_lick_signature(self, data: Dict[str, Any]) -> str:
        """Generate LICK HMAC-SHA256 signature (empty when no key configured)."""
        if not LICK_HMAC_KEY:
            return ""
        payload = json.dumps(data, sort_keys=True)
        signature = hmac.new(
            LICK_HMAC_KEY.encode(), payload.encode(), hashlib.sha256
        ).hexdigest()
        return signature

    def _call_module(
        self, module: ModuleType, endpoint: str, data: Dict[str, Any]
    ) -> Dict[str, Any]:
        """Call a KoreNet module with authentication"""
        module_urls = {
            ModuleType.ROUTER: KOREROUTER_URL,
            ModuleType.ORACLE: ORACLE_URL,
            ModuleType.SETTLEMENT: SETTLEMENT_URL,
            ModuleType.SYMBOLIC: SYMBOLIC_URL,
            ModuleType.PASSPORT: PASSPORT_URL,
            ModuleType.KORENOW: KORENOW_URL,
            ModuleType.ESCROW: ESCROW_URL,
            ModuleType.KOREPULSE: KOREPULSE_URL,
        }

        base_url = module_urls.get(module, KORENET_API_URL)
        url = f"{base_url}/{endpoint}"

        if not JWT_SECRET or not LICK_HMAC_KEY:
            # Fail closed: without configured credentials we cannot make an
            # authenticated call, and we must not send a forgeable signature.
            return {
                "success": False,
                "error": "service credentials not configured "
                "(JWT_SECRET_KEY / LICK_HMAC_KEY)",
                "module": module.value,
            }

        data["lick_signature"] = self._generate_lick_signature(data)
        data["timestamp"] = datetime.now(timezone.utc).isoformat().replace("+00:00","Z")

        try:
            response = self.session.post(url, json=data, timeout=30)
            response.raise_for_status()
            return response.json()
        except requests.exceptions.RequestException as e:
            return {"success": False, "error": str(e), "module": module.value}

    def route_transaction(self, context: TransactionContext) -> Dict[str, Any]:
        """Route transaction through KoreRouter"""
        return self._call_module(
            ModuleType.ROUTER,
            "route",
            {
                "reference": context.reference,
                "amount": context.amount,
                "currency": context.currency,
                "koreid": context.koreid,
                "routing_strategy": "optimal",
                "priority": "high",
            },
        )

    def get_oracle_data(self, context: TransactionContext) -> Dict[str, Any]:
        """Get oracle data feeds"""
        return self._call_module(
            ModuleType.ORACLE,
            "query",
            {
                "reference": context.reference,
                "data_types": ["exchange_rate", "compliance", "risk_score"],
                "currency_pair": f"{context.currency}/USD",
            },
        )

    def orchestrate_settlement(self, context: TransactionContext) -> Dict[str, Any]:
        """Orchestrate settlement process"""
        return self._call_module(
            ModuleType.SETTLEMENT,
            "orchestrate",
            {
                "reference": context.reference,
                "amount": context.amount,
                "currency": context.currency,
                "koreid": context.koreid,
                "settlement_type": "instant",
                "escrow_contract": context.escrow_contract,
            },
        )

    def verify_symbolic(self, context: TransactionContext) -> Dict[str, Any]:
        """Verify symbolic representation"""
        return self._call_module(
            ModuleType.SYMBOLIC,
            "verify",
            {
                "reference": context.reference,
                "koreid": context.koreid,
                "verification_type": "full",
            },
        )

    def verify_passport(self, context: TransactionContext) -> Dict[str, Any]:
        """Verify passport identity"""
        return self._call_module(
            ModuleType.PASSPORT,
            "verify",
            {
                "reference": context.reference,
                "koreid": context.koreid,
                "verification_level": "enhanced",
            },
        )

    def execute_korenow(self, context: TransactionContext) -> Dict[str, Any]:
        """Execute KoreNow instant processing"""
        return self._call_module(
            ModuleType.KORENOW,
            "execute",
            {
                "reference": context.reference,
                "amount": context.amount,
                "currency": context.currency,
                "koreid": context.koreid,
                "execution_mode": "instant",
            },
        )

    def manage_escrow(self, context: TransactionContext, action: str) -> Dict[str, Any]:
        """Manage escrow smart contract"""
        return self._call_module(
            ModuleType.ESCROW,
            f"contract/{action}",
            {
                "reference": context.reference,
                "contract_address": context.escrow_contract,
                "amount": context.amount,
                "currency": context.currency,
                "koreid": context.koreid,
            },
        )

    def monitor_pulse(self, context: TransactionContext) -> Dict[str, Any]:
        """Monitor KorePulse real-time data"""
        return self._call_module(
            ModuleType.KOREPULSE,
            "monitor",
            {
                "reference": context.reference,
                "koreid": context.koreid,
                "metrics": ["latency", "throughput", "error_rate", "success_rate"],
            },
        )

    def get_ai_insights(
        self, context: TransactionContext, persona: PersonaType
    ) -> AIModelResponse:
        """Get AI/ML insights from NVIDIA AI Foundry"""

        ai_context = {
            "transaction": asdict(context),
            "persona": persona.value,
            "analysis_type": "comprehensive",
        }

        evidence_source = "nvidia-ai-foundry"
        try:
            response = self.session.post(
                f"{NVIDIA_AI_URL}/analyze", json=ai_context, timeout=30
            )

            if response.status_code == 200:
                data = response.json()
            else:
                data = self._generate_fallback_insights(context, persona)
                evidence_source = "heuristic-fallback-no-external-evidence"

        except requests.exceptions.RequestException:
            data = self._generate_fallback_insights(context, persona)
            evidence_source = "heuristic-fallback-no-external-evidence"
        except ValueError:
            data = self._generate_fallback_insights(context, persona)
            evidence_source = "heuristic-fallback-no-external-evidence"

        return AIModelResponse(
            persona=persona,
            message=data.get("message", ""),
            confidence=data.get("confidence", 0.2),
            predictions=data.get("predictions", []),
            recommendations=data.get("recommendations", []),
            risk_score=data.get("risk_score", 0.5),
            timestamp=datetime.now(timezone.utc).isoformat().replace("+00:00","Z"),
            evidence_source=evidence_source,
        )

    @staticmethod
    def _heuristic_risk_score(context: TransactionContext) -> float:
        """Unvalidated heuristic risk estimate derived ONLY from supplied fields.

        This is not a model output and asserts nothing about the transaction's
        real-world risk; it exists so the response shape stays stable while the
        AI endpoint is unreachable. ``evidence_source`` on the response marks
        it as heuristic.
        """
        score = 0.3
        try:
            if float(context.amount or 0) > 1_000_000:
                score += 0.2
        except (TypeError, ValueError):
            pass
        if (context.status or "").upper() not in {
            "SETTLED",
            "COMPLETED",
            "CONFIRMED",
            "FINAL",
        }:
            score += 0.2
        if not context.koreid:
            score += 0.1
        if not context.blockchain_anchor:
            score += 0.1
        return round(min(score, 0.95), 2)

    def _generate_fallback_insights(
        self, context: TransactionContext, persona: PersonaType
    ) -> Dict[str, Any]:
        """Honest fallback when the AI endpoint is unreachable.

        Every statement below is derived strictly from fields the caller
        supplied. Nothing here asserts compliance clearance, sanctions
        results, on-chain confirmations, escrow state, or system health —
        no external system was consulted. ``evidence_source`` on the
        AIModelResponse marks these as heuristic.
        """
        ref = context.reference or "(no reference)"
        amount = context.amount
        currency = context.currency or ""
        status = context.status or "UNKNOWN"
        missing = []
        if not context.koreid:
            missing.append("koreid")
        if not context.blockchain_anchor:
            missing.append("blockchain_anchor")
        if not context.escrow_contract:
            missing.append("escrow_contract")
        missing_note = (
            f" Missing context fields: {', '.join(missing)}."
            if missing
            else " All optional context fields were supplied."
        )
        risk = self._heuristic_risk_score(context)
        base_recs = [
            "Re-run this query once the AI endpoint is reachable for an "
            "evidence-backed assessment",
            "Verify settlement state against the ledger/rail evidence "
            "directly rather than relying on this heuristic note",
        ]
        persona_notes = {
            PersonaType.SETTLEMENT_EXPERT: (
                "Settlement lens: confirm the reference appears in the "
                "settlement pipeline before treating it as in-flight."
            ),
            PersonaType.COMPLIANCE_OFFICER: (
                "Compliance lens: this fallback performed NO AML/KYC/"
                "sanctions screening — route to the compliance service for "
                "a real check."
            ),
            PersonaType.BLOCKCHAIN_ANALYST: (
                "Chain lens: an anchor value was "
                + ("supplied but NOT verified on-chain" if context.blockchain_anchor
                   else "not supplied")
                + "; use the chain RPC verifier for confirmation data."
            ),
            PersonaType.RISK_MANAGER: (
                "Risk lens: the score below is a context-only heuristic, "
                "not a model assessment."
            ),
            PersonaType.OPERATIONS_LEAD: (
                "Operations lens: no infrastructure telemetry was consulted "
                "for this note."
            ),
            PersonaType.FRAUD_DETECTIVE: (
                "Fraud lens: no behavioural or threat-intel data was "
                "analysed — absence of flags here means nothing was checked."
            ),
        }
        note = persona_notes.get(persona, "")
        return {
            "message": (
                f"Heuristic note for {ref} ({amount} {currency}, status "
                f"{status}): the AI endpoint was unreachable, so this is "
                f"derived only from the fields you supplied.{missing_note} "
                f"{note}"
            ),
            "confidence": 0.2,
            "predictions": [
                {"metric": "risk_score_basis", "value": "heuristic-context-only"},
                {"metric": "external_evidence", "value": "none-consulted"},
            ],
            "recommendations": base_recs,
            "risk_score": risk,
        }

    def orchestrate_e2e_transaction(
        self, context: TransactionContext
    ) -> OrchestratorResponse:
        """
        Orchestrate end-to-end transaction with full cross-module integration
        """

        modules_executed = []
        ai_insights = []
        validation_results = {}
        monitoring_data = {}
        errors = []

        try:
            routing_result = self.route_transaction(context)
            modules_executed.append("router")
            validation_results["routing"] = routing_result

            oracle_result = self.get_oracle_data(context)
            modules_executed.append("oracle")
            validation_results["oracle"] = oracle_result

            symbolic_result = self.verify_symbolic(context)
            modules_executed.append("symbolic")
            validation_results["symbolic"] = symbolic_result

            passport_result = self.verify_passport(context)
            modules_executed.append("passport")
            validation_results["passport"] = passport_result

            korenow_result = self.execute_korenow(context)
            modules_executed.append("korenow")
            validation_results["korenow"] = korenow_result

            escrow_result = self.manage_escrow(context, "verify")
            modules_executed.append("escrow")
            validation_results["escrow"] = escrow_result

            settlement_result = self.orchestrate_settlement(context)
            modules_executed.append("settlement")
            validation_results["settlement"] = settlement_result

            pulse_result = self.monitor_pulse(context)
            modules_executed.append("korepulse")
            monitoring_data["pulse"] = pulse_result

            for persona in PersonaType:
                try:
                    insight = self.get_ai_insights(context, persona)
                    ai_insights.append(insight)
                except Exception as e:
                    errors.append(f"AI insight error for {persona.value}: {str(e)}")

            monitoring_data["modules_status"] = {
                module: result.get("success", False)
                for module, result in validation_results.items()
            }
            monitoring_data["overall_health"] = all(
                result.get("success", False) for result in validation_results.values()
            )
            monitoring_data["timestamp"] = datetime.now(timezone.utc).isoformat().replace("+00:00","Z")

        except Exception as e:
            errors.append(f"Orchestration error: {str(e)}")

        return OrchestratorResponse(
            success=len(errors) == 0,
            transaction_id=context.reference,
            modules_executed=modules_executed,
            ai_insights=ai_insights,
            validation_results=validation_results,
            monitoring_data=monitoring_data,
            timestamp=datetime.now(timezone.utc).isoformat().replace("+00:00","Z"),
            errors=errors if errors else None,
        )

    def validate_transaction(self, context: TransactionContext) -> Dict[str, Any]:
        """Validate transaction across all modules"""

        validations = {
            "lick_signature": self._validate_lick_signature(context),
            "blockchain_anchor": self._validate_blockchain_anchor(context),
            "escrow_contract": self._validate_escrow_contract(context),
            "compliance": self._validate_compliance(context),
            "risk_score": self._calculate_risk_score(context),
        }

        return {
            "valid": all(v.get("valid", False) for v in validations.values()),
            "validations": validations,
            "timestamp": datetime.now(timezone.utc).isoformat().replace("+00:00","Z"),
        }

    def _validate_lick_signature(self, context: TransactionContext) -> Dict[str, Any]:
        """Validate LICK signature — honest: no signature material is held here."""
        return {
            "valid": False,
            "status": "UNVERIFIABLE",
            "reason": "no LICK signature material supplied in context; "
            "signature verification requires the signing service",
            "timestamp": datetime.now(timezone.utc).isoformat().replace("+00:00","Z"),
        }

    def _validate_blockchain_anchor(
        self, context: TransactionContext
    ) -> Dict[str, Any]:
        """Validate blockchain anchor — presence is not on-chain confirmation."""
        return {
            "valid": False,
            "status": "UNVERIFIED",
            "anchor_present": context.blockchain_anchor is not None,
            "detail": "anchor presence is not confirmation; query the chain "
            "RPC verifier for receipt/confirmation evidence",
            "timestamp": datetime.now(timezone.utc).isoformat().replace("+00:00","Z"),
        }

    def _validate_escrow_contract(self, context: TransactionContext) -> Dict[str, Any]:
        """Validate escrow smart contract — no contract registry is consulted."""
        return {
            "valid": False,
            "status": "UNVERIFIED",
            "contract_present": context.escrow_contract is not None,
            "detail": "no escrow registry consulted; contract state unknown",
            "timestamp": datetime.now(timezone.utc).isoformat().replace("+00:00","Z"),
        }

    def _validate_compliance(self, context: TransactionContext) -> Dict[str, Any]:
        """Validate compliance — no screening provider is consulted here."""
        return {
            "valid": False,
            "status": "NOT_ASSESSED",
            "detail": "no AML/KYC/sanctions provider was queried; compliance "
            "is not assessed by this surface",
            "timestamp": datetime.now(timezone.utc).isoformat().replace("+00:00","Z"),
        }

    def _calculate_risk_score(self, context: TransactionContext) -> Dict[str, Any]:
        """Context-only heuristic risk estimate — explicitly not a model score."""
        score = self._heuristic_risk_score(context)
        return {
            "valid": score < 0.5,
            "score": score,
            "level": (
                "low" if score < 0.4 else "medium" if score < 0.7 else "high"
            ),
            "basis": "heuristic-context-only",
            "evidence": "none",
            "timestamp": datetime.now(timezone.utc).isoformat().replace("+00:00","Z"),
        }


orchestrator = KoreNetOrchestrator()


def orchestrate_portal_transaction(transaction_data: Dict[str, Any]) -> Dict[str, Any]:
    """
    Main entry point for portal transaction orchestration
    """

    context = TransactionContext(
        reference=transaction_data.get("reference", ""),
        amount=transaction_data.get("amount", 0.0),
        currency=transaction_data.get("currency", "USD"),
        status=transaction_data.get("status", "PENDING"),
        koreid=transaction_data.get("koreid", ""),
        blockchain_anchor=transaction_data.get("blockchain_anchor"),
        escrow_contract=transaction_data.get("escrow_contract"),
        bank_msg_id=transaction_data.get("bank_msg_id"),
        swift_ref=transaction_data.get("swift_ref"),
        timestamp=datetime.now(timezone.utc).isoformat().replace("+00:00","Z"),
        metadata=transaction_data.get("metadata", {}),
    )

    result = orchestrator.orchestrate_e2e_transaction(context)

    return {
        "success": result.success,
        "transaction_id": result.transaction_id,
        "modules_executed": result.modules_executed,
        "ai_insights": [
            {
                "persona": insight.persona.value,
                "message": insight.message,
                "confidence": insight.confidence,
                "predictions": insight.predictions,
                "recommendations": insight.recommendations,
                "risk_score": insight.risk_score,
                "evidence_source": getattr(insight, "evidence_source", "unknown"),
                "timestamp": insight.timestamp,
            }
            for insight in result.ai_insights
        ],
        "validation_results": result.validation_results,
        "monitoring_data": result.monitoring_data,
        "timestamp": result.timestamp,
        "errors": result.errors,
    }


def validate_portal_transaction(transaction_data: Dict[str, Any]) -> Dict[str, Any]:
    """
    Validate portal transaction
    """

    context = TransactionContext(
        reference=transaction_data.get("reference", ""),
        amount=transaction_data.get("amount", 0.0),
        currency=transaction_data.get("currency", "USD"),
        status=transaction_data.get("status", "PENDING"),
        koreid=transaction_data.get("koreid", ""),
        blockchain_anchor=transaction_data.get("blockchain_anchor"),
        escrow_contract=transaction_data.get("escrow_contract"),
        bank_msg_id=transaction_data.get("bank_msg_id"),
        swift_ref=transaction_data.get("swift_ref"),
    )

    return orchestrator.validate_transaction(context)


if __name__ == "__main__":
    test_transaction = {
        "reference": "FINAL-TEST-20251022",
        "amount": 1000000.0,
        "currency": "USD",
        "status": "PENDING",
        "koreid": "KORE-TXN-TEST-001",
        "blockchain_anchor": "0x1234567890abcdef",
        "escrow_contract": "ESC-TEST-001",
        "bank_msg_id": "SWIFT-TEST-001",
        "swift_ref": "TEST-REF-001",
    }

    result = orchestrate_portal_transaction(test_transaction)
    print(json.dumps(result, indent=2))
