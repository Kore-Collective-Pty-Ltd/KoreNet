#!/usr/bin/env python3
"""
KoreNet to kore.ai Full Integration Service
Provides AI-powered transaction processing, compliance analysis, and intelligent routing
"""

import os
import json
import asyncio
import httpx
from datetime import datetime, timezone
from typing import Dict, List, Any, Optional
from enum import Enum


class AIServiceType(Enum):
    """AI Service Types"""

    TRANSACTION_ANALYSIS = "transaction_analysis"
    COMPLIANCE_SCREENING = "compliance_screening"
    FRAUD_DETECTION = "fraud_detection"
    RISK_ASSESSMENT = "risk_assessment"
    ROUTE_OPTIMIZATION = "route_optimization"
    ANOMALY_DETECTION = "anomaly_detection"


class KoreAIIntegrationService:
    """
    Full integration between KoreNet financial infrastructure and kore.ai AI platform
    """

    def __init__(self):
        self.kore_ai_api_url = os.getenv(
            "KORE_AI_API_URL", "https://ai.korenet.cloud/v1"
        )
        self.korenet_api_url = os.getenv(
            "KORENET_API_URL", "https://api.korenet.cloud/api/v1"
        )
        self.api_key = os.getenv("KORE_AI_API_KEY", "")
        self.integration_enabled = (
            os.getenv("KORE_AI_INTEGRATION_ENABLED", "true").lower() == "true"
        )

    async def analyze_transaction(self, transaction: Dict[str, Any]) -> Dict[str, Any]:
        """
        AI-powered transaction analysis
        """
        analysis_request = {
            "service_type": AIServiceType.TRANSACTION_ANALYSIS.value,
            "transaction": transaction,
            "analysis_depth": "comprehensive",
            "include_predictions": True,
        }

        result = await self._call_ai_service(analysis_request)

        return {
            "transaction_id": transaction.get("transaction_id"),
            "ai_analysis": result,
            "risk_score": result.get("risk_score", 0),
            "fraud_probability": result.get("fraud_probability", 0),
            "compliance_status": result.get("compliance_status", "pending"),
            "recommended_action": result.get("recommended_action", "approve"),
            "ai_confidence": result.get("confidence", 0),
            "analysis_timestamp": datetime.now(timezone.utc).isoformat(),
        }

    async def screen_compliance(self, entity: Dict[str, Any]) -> Dict[str, Any]:
        """
        AI-powered compliance screening
        """
        screening_request = {
            "service_type": AIServiceType.COMPLIANCE_SCREENING.value,
            "entity": entity,
            "screening_databases": ["OFAC", "FATF", "UN", "EU", "SARB"],
            "include_pep_screening": True,
            "include_sanctions_check": True,
        }

        result = await self._call_ai_service(screening_request)

        return {
            "entity_id": entity.get("entity_id"),
            "compliance_result": result,
            "sanctions_match": result.get("sanctions_match", False),
            "pep_match": result.get("pep_match", False),
            "risk_rating": result.get("risk_rating", "low"),
            "databases_checked": result.get("databases_checked", []),
            "screening_timestamp": datetime.now(timezone.utc).isoformat(),
        }

    async def detect_fraud(self, transaction_data: Dict[str, Any]) -> Dict[str, Any]:
        """
        AI-powered fraud detection
        """
        fraud_request = {
            "service_type": AIServiceType.FRAUD_DETECTION.value,
            "transaction_data": transaction_data,
            "behavioral_analysis": True,
            "pattern_matching": True,
            "anomaly_detection": True,
        }

        result = await self._call_ai_service(fraud_request)

        return {
            "fraud_detected": result.get("fraud_detected", False),
            "fraud_score": result.get("fraud_score", 0),
            "fraud_indicators": result.get("fraud_indicators", []),
            "behavioral_anomalies": result.get("behavioral_anomalies", []),
            "recommended_action": result.get("recommended_action", "proceed"),
            "confidence_level": result.get("confidence_level", 0),
            "_degraded": result.get("_degraded", False),
        }

    async def assess_risk(self, assessment_data: Dict[str, Any]) -> Dict[str, Any]:
        """
        AI-powered risk assessment
        """
        risk_request = {
            "service_type": AIServiceType.RISK_ASSESSMENT.value,
            "assessment_data": assessment_data,
            "risk_factors": [
                "market",
                "credit",
                "operational",
                "liquidity",
                "compliance",
            ],
            "include_predictions": True,
        }

        result = await self._call_ai_service(risk_request)

        return {
            "overall_risk_score": result.get("overall_risk_score", 0),
            "risk_category": result.get("risk_category", "low"),
            "risk_factors": result.get("risk_factors", {}),
            "mitigation_recommendations": result.get("mitigation_recommendations", []),
            "predicted_risk_trend": result.get("predicted_risk_trend", "stable"),
            "assessment_timestamp": datetime.now(timezone.utc).isoformat(),
            "_degraded": result.get("_degraded", False),
        }

    async def optimize_route(self, routing_data: Dict[str, Any]) -> Dict[str, Any]:
        """
        AI-powered payment route optimization
        """
        routing_request = {
            "service_type": AIServiceType.ROUTE_OPTIMIZATION.value,
            "routing_data": routing_data,
            "optimization_criteria": ["cost", "speed", "reliability", "compliance"],
            "available_rails": ["SWIFT", "SEPA", "FEDWIRE", "CHAPS", "RTP", "CIPS"],
        }

        result = await self._call_ai_service(routing_request)

        return {
            "optimal_route": result.get("optimal_route", {}),
            "alternative_routes": result.get("alternative_routes", []),
            "cost_estimate": result.get("cost_estimate", 0),
            "estimated_duration": result.get("estimated_duration", ""),
            "reliability_score": result.get("reliability_score", 0),
            "route_efficiency": result.get("route_efficiency", 0),
        }

    async def detect_anomalies(self, data_stream: Dict[str, Any]) -> Dict[str, Any]:
        """
        AI-powered anomaly detection
        """
        anomaly_request = {
            "service_type": AIServiceType.ANOMALY_DETECTION.value,
            "data_stream": data_stream,
            "detection_algorithms": ["isolation_forest", "lstm", "autoencoder"],
            "sensitivity": "high",
        }

        result = await self._call_ai_service(anomaly_request)

        return {
            "anomalies_detected": result.get("anomalies_detected", []),
            "anomaly_count": result.get("anomaly_count", 0),
            "severity_distribution": result.get("severity_distribution", {}),
            "patterns_identified": result.get("patterns_identified", []),
            "recommendations": result.get("recommendations", []),
        }

    async def process_payment_with_ai(self, payment: Dict[str, Any]) -> Dict[str, Any]:
        """
        Process payment through full AI pipeline
        """
        analysis = await self.analyze_transaction(payment)

        fraud_check = await self.detect_fraud(payment)

        compliance = await self.screen_compliance(
            {
                "entity_id": payment.get("beneficiary_id"),
                "entity_name": payment.get("beneficiary_name"),
                "entity_country": payment.get("beneficiary_country"),
            }
        )

        risk = await self.assess_risk(
            {
                "transaction": payment,
                "fraud_score": fraud_check.get("fraud_score"),
                "compliance_status": compliance.get("compliance_result"),
            }
        )

        routing = await self.optimize_route(
            {
                "amount": payment.get("amount"),
                "currency": payment.get("currency"),
                "source_country": payment.get("source_country"),
                "destination_country": payment.get("destination_country"),
                "urgency": payment.get("urgency", "standard"),
            }
        )

        ai_decision = {
            "payment_id": payment.get("payment_id"),
            "ai_processing_complete": True,
            "analysis": analysis,
            "fraud_detection": fraud_check,
            "compliance_screening": compliance,
            "risk_assessment": risk,
            "route_optimization": routing,
            "final_recommendation": self._make_final_decision(
                analysis, fraud_check, compliance, risk
            ),
            "processing_timestamp": datetime.now(timezone.utc).isoformat(),
        }

        return ai_decision

    def _make_final_decision(
        self, analysis: Dict, fraud: Dict, compliance: Dict, risk: Dict
    ) -> Dict[str, Any]:
        """
        Make final AI-powered decision.
        Propagates degraded mode: if any upstream service returned _degraded=True,
        the final decision reflects AI service unavailability rather than
        recording false fraud/sanctions findings.
        """
        # Check if any upstream AI response was degraded
        is_degraded = any(
            source.get("_degraded", False)
            for source in [
                analysis.get("ai_analysis", {}),
                fraud,
                compliance.get("compliance_result", {}),
                risk,
            ]
        )

        if is_degraded:
            return {
                "decision": "MANUAL_REVIEW",
                "confidence": 0,
                "reasons": ["AI service unavailable — all checks deferred to manual review"],
                "requires_manual_review": True,
                "_degraded": True,
            }

        approve = True
        reasons = []

        if fraud.get("fraud_detected"):
            approve = False
            reasons.append("Fraud detected")

        if compliance.get("sanctions_match"):
            approve = False
            reasons.append("Sanctions match")

        if risk.get("overall_risk_score", 0) > 75:
            approve = False
            reasons.append("High risk score")

        if analysis.get("recommended_action") == "reject":
            approve = False
            reasons.append("AI analysis recommends rejection")

        return {
            "decision": "APPROVE" if approve else "REJECT",
            "confidence": min(
                [
                    analysis.get("ai_confidence", 0),
                    fraud.get("confidence_level", 0),
                    (100 - risk.get("overall_risk_score", 0)),
                ]
            ),
            "reasons": reasons if not approve else ["All AI checks passed"],
            "requires_manual_review": not approve
            or risk.get("overall_risk_score", 0) > 50,
        }

    async def _call_ai_service(self, request: Dict[str, Any]) -> Dict[str, Any]:
        """
        Call kore.ai service
        """
        if not self.integration_enabled:
            print("WARNING: AI integration disabled (KORE_AI_INTEGRATION_ENABLED=false). Returning degraded response.")
            return self._degraded_ai_response(request)

        try:
            async with httpx.AsyncClient() as client:
                response = await client.post(
                    f"{self.kore_ai_api_url}/ai/analyze",
                    json=request,
                    headers={
                        "Authorization": f"Bearer {self.api_key}",
                        "Content-Type": "application/json",
                    },
                    timeout=30.0,
                )
                response.raise_for_status()
                return response.json()
        except Exception as e:
            print(f"AI service call failed: {e}")
            return self._degraded_ai_response(request)

    def _degraded_ai_response(self, request: Dict[str, Any]) -> Dict[str, Any]:
        """
        Degraded AI response when kore.ai service is unreachable.
        Returns conservative defaults that flag transactions for manual review.
        """
        service_type = request.get("service_type")

        if service_type == AIServiceType.TRANSACTION_ANALYSIS.value:
            return {
                "risk_score": 50,
                "fraud_probability": 50,
                "compliance_status": "pending_manual_review",
                "recommended_action": "manual_review",
                "confidence": 0,
                "_degraded": True,
                "_reason": "AI service unavailable — conservative defaults applied",
            }
        elif service_type == AIServiceType.FRAUD_DETECTION.value:
            return {
                "fraud_detected": True,
                "fraud_score": 50,
                "fraud_indicators": ["AI_SERVICE_UNAVAILABLE"],
                "behavioral_anomalies": [],
                "recommended_action": "manual_review",
                "confidence_level": 0,
                "_degraded": True,
                "_reason": "AI service unavailable — fraud detection deferred to manual review",
            }
        elif service_type == AIServiceType.COMPLIANCE_SCREENING.value:
            return {
                "sanctions_match": True,
                "pep_match": True,
                "risk_rating": "unknown",
                "databases_checked": [],
                "_degraded": True,
                "_reason": "AI service unavailable — assume worst case for sanctions/PEP until manual review",
            }
        elif service_type == AIServiceType.RISK_ASSESSMENT.value:
            return {
                "overall_risk_score": 76,
                "risk_category": "high",
                "risk_factors": {
                    "market": 50,
                    "credit": 50,
                    "operational": 50,
                    "liquidity": 50,
                    "compliance": 50,
                },
                "mitigation_recommendations": ["Manual review required — AI risk assessment unavailable"],
                "predicted_risk_trend": "unknown",
                "_degraded": True,
                "_reason": "AI service unavailable — conservative risk scores applied",
            }
        elif service_type == AIServiceType.ANOMALY_DETECTION.value:
            return {
                "anomalies_detected": ["AI_SERVICE_UNAVAILABLE"],
                "anomaly_count": 1,
                "severity_distribution": {"high": 1},
                "patterns_identified": [],
                "recommendations": ["Manual anomaly review required — AI service unavailable"],
                "_degraded": True,
                "_reason": "AI service unavailable — assume anomalies present until manual review",
            }
        elif service_type == AIServiceType.ROUTE_OPTIMIZATION.value:
            return {
                "optimal_route": {},
                "alternative_routes": [],
                "cost_estimate": 0,
                "estimated_duration": "unknown",
                "reliability_score": 0,
                "route_efficiency": 0,
                "_degraded": True,
                "_reason": "AI service unavailable — route optimization deferred, use default SWIFT rail",
            }
        else:
            return {"status": "degraded", "confidence": 0, "_degraded": True, "_reason": "AI service unavailable"}


async def main():
    """Test kore.ai integration"""
    service = KoreAIIntegrationService()

    test_payment = {
        "payment_id": "TEST-001",
        "transaction_id": "TXN-TEST-001",
        "amount": 1000000,
        "currency": "USD",
        "beneficiary_id": "BEN-001",
        "beneficiary_name": "Test Beneficiary",
        "beneficiary_country": "US",
        "source_country": "ZA",
        "urgency": "high",
    }

    print("=" * 80)
    print("  KORENET to KORE.AI FULL INTEGRATION TEST")
    print("=" * 80)
    print()

    result = await service.process_payment_with_ai(test_payment)

    print(json.dumps(result, indent=2))
    print()
    print(f"Final Decision: {result['final_recommendation']['decision']}")
    print(f"Confidence: {result['final_recommendation']['confidence']}%")
    print(
        f"Manual Review Required: {result['final_recommendation']['requires_manual_review']}"
    )


if __name__ == "__main__":
    asyncio.run(main())
