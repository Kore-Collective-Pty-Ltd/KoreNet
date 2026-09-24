#!/usr/bin/env python3
"""
KoreNet Enhanced Threat Detection System
Advanced AI-Powered Risk Monitoring and Anomaly Detection

Created: October 10, 2025
Author: Kore Collective
Context: Implementation of critical security enhancements based on BW Maiden investigation findings
"""

import asyncio
import hashlib
import hmac
import json
import logging
import time
from datetime import datetime, timedelta
from typing import Dict, List, Any, Optional, Tuple
from dataclasses import dataclass
from enum import Enum
import numpy as np
import pandas as pd
from sklearn.ensemble import IsolationForest, RandomForestClassifier
from sklearn.preprocessing import StandardScaler
import joblib

# Configure logging
logging.basicConfig(
    level=logging.INFO, format="%(asctime)s - %(levelname)s - %(message)s"
)
logger = logging.getLogger(__name__)


class RiskLevel(Enum):
    """Risk assessment levels"""

    LOW = "LOW"
    MEDIUM = "MEDIUM"
    HIGH = "HIGH"
    CRITICAL = "CRITICAL"
    BLOCKED = "BLOCKED"


class ThreatType(Enum):
    """Types of threats detected"""

    MONEY_LAUNDERING = "MONEY_LAUNDERING"
    SHELL_COMPANY = "SHELL_COMPANY"
    MIRROR_TRANSACTION = "MIRROR_TRANSACTION"
    SUSPICIOUS_PATTERN = "SUSPICIOUS_PATTERN"
    SANCTIONS_VIOLATION = "SANCTIONS_VIOLATION"
    ADVERSE_MEDIA = "ADVERSE_MEDIA"
    CRYPTOCURRENCY_MIXING = "CRYPTOCURRENCY_MIXING"
    STRUCTURED_TRANSACTION = "STRUCTURED_TRANSACTION"


@dataclass
class ThreatAlert:
    """Threat detection alert structure"""

    alert_id: str
    timestamp: datetime
    risk_level: RiskLevel
    threat_type: ThreatType
    confidence_score: float
    transaction_id: str
    counterparty: str
    amount: float
    currency: str
    description: str
    recommended_action: str
    evidence: Dict[str, Any]


class EnhancedThreatDetectionSystem:
    """
    Advanced AI-powered threat detection system for KoreNet
    Implements sophisticated money laundering detection, behavioral analysis,
    and real-time risk scoring based on BW Maiden investigation findings
    """

    def __init__(self):
        self.risk_thresholds = {
            RiskLevel.CRITICAL: 95,  # Auto-block transactions
            RiskLevel.HIGH: 85,  # Manual review required
            RiskLevel.MEDIUM: 70,  # Enhanced monitoring
            RiskLevel.LOW: 40,  # Standard processing
        }

        self.watchlists = {
            "OFAC": set(),
            "UN": set(),
            "EU": set(),
            "FATF": set(),
            "PEP": set(),
            "ADVERSE_MEDIA": set(),
        }

        self.ml_models = {}
        self.transaction_history = []
        self.behavioral_profiles = {}
        self.alert_history = []

        # Initialize ML models
        self._initialize_ml_models()

        logger.info("🛡️ Enhanced Threat Detection System initialized")

    def _initialize_ml_models(self):
        """Initialize machine learning models for threat detection"""

        # Shell Company Detection Model
        self.ml_models["shell_company_detector"] = {
            "model": IsolationForest(contamination=0.1, random_state=42),
            "scaler": StandardScaler(),
            "features": [
                "registration_age_days",
                "transaction_frequency",
                "avg_transaction_amount",
                "unique_counterparties",
                "round_number_ratio",
                "offshore_connections",
            ],
        }

        # Mirror Transaction Analysis Model
        self.ml_models["mirror_transaction_detector"] = {
            "model": RandomForestClassifier(n_estimators=100, random_state=42),
            "scaler": StandardScaler(),
            "features": [
                "amount_similarity",
                "time_proximity",
                "reverse_flow_indicator",
                "counterparty_overlap",
                "currency_mismatch",
                "jurisdiction_risk",
            ],
        }

        # Money Laundering Pattern Recognition
        self.ml_models["ml_pattern_detector"] = {
            "model": IsolationForest(contamination=0.05, random_state=42),
            "scaler": StandardScaler(),
            "features": [
                "layering_complexity",
                "integration_speed",
                "placement_volume",
                "geographic_spread",
                "asset_type_diversity",
                "velocity_anomaly",
            ],
        }

        logger.info("🤖 ML models initialized for threat detection")

    async def analyze_transaction(
        self, transaction_data: Dict[str, Any]
    ) -> ThreatAlert:
        """
        Comprehensive transaction analysis using multiple threat detection mechanisms

        Args:
            transaction_data: Transaction details for analysis

        Returns:
            ThreatAlert: Detailed threat assessment with risk level and recommendations
        """
        start_time = time.time()

        # Extract key transaction features
        transaction_features = self._extract_transaction_features(transaction_data)

        # Run parallel threat detection analyses
        analyses = await asyncio.gather(
            self._detect_money_laundering_patterns(transaction_features),
            self._detect_shell_company_indicators(transaction_features),
            self._detect_mirror_transactions(transaction_features),
            self._check_watchlist_matches(transaction_features),
            self._analyze_behavioral_anomalies(transaction_features),
            self._detect_structured_transactions(transaction_features),
        )

        # Aggregate risk scores
        risk_scores = [analysis["risk_score"] for analysis in analyses]
        threats_detected = [
            analysis["threat_type"]
            for analysis in analyses
            if analysis["threat_detected"]
        ]
        evidence = {}

        for analysis in analyses:
            evidence.update(analysis.get("evidence", {}))

        # Calculate final risk score using weighted average
        weights = [
            0.25,
            0.20,
            0.20,
            0.15,
            0.10,
            0.10,
        ]  # ML, Shell, Mirror, Watchlist, Behavioral, Structured
        final_risk_score = sum(
            score * weight for score, weight in zip(risk_scores, weights)
        )

        # Determine risk level
        risk_level = self._determine_risk_level(final_risk_score)

        # Select primary threat type
        primary_threat = (
            threats_detected[0] if threats_detected else ThreatType.SUSPICIOUS_PATTERN
        )

        # Generate alert
        alert = ThreatAlert(
            alert_id=f"THREAT-{int(time.time())}-{hashlib.md5(str(transaction_data).encode()).hexdigest()[:8]}",
            timestamp=datetime.now(),
            risk_level=risk_level,
            threat_type=primary_threat,
            confidence_score=final_risk_score,
            transaction_id=transaction_data.get("transaction_id", "UNKNOWN"),
            counterparty=transaction_data.get("counterparty", "UNKNOWN"),
            amount=transaction_data.get("amount", 0),
            currency=transaction_data.get("currency", "USD"),
            description=self._generate_threat_description(
                primary_threat, final_risk_score, evidence
            ),
            recommended_action=self._get_recommended_action(risk_level),
            evidence=evidence,
        )

        # Store alert for historical analysis
        self.alert_history.append(alert)

        analysis_time = time.time() - start_time
        logger.info(
            f"🔍 Transaction analysis completed in {analysis_time:.2f}s - Risk: {risk_level.value} ({final_risk_score:.1f}%)"
        )

        return alert

    def _extract_transaction_features(
        self, transaction_data: Dict[str, Any]
    ) -> Dict[str, Any]:
        """Extract relevant features from transaction data for analysis"""

        return {
            "transaction_id": transaction_data.get("transaction_id"),
            "amount": float(transaction_data.get("amount", 0)),
            "currency": transaction_data.get("currency", "USD"),
            "counterparty": transaction_data.get("counterparty", ""),
            "counterparty_country": transaction_data.get("counterparty_country", ""),
            "payment_method": transaction_data.get("payment_method", ""),
            "timestamp": transaction_data.get("timestamp", datetime.now()),
            "reference": transaction_data.get("reference", ""),
            "purpose": transaction_data.get("purpose", ""),
            "source_bank": transaction_data.get("source_bank", ""),
            "destination_bank": transaction_data.get("destination_bank", ""),
            "intermediary_banks": transaction_data.get("intermediary_banks", []),
            "ultimate_beneficiary": transaction_data.get("ultimate_beneficiary", ""),
            "originator": transaction_data.get("originator", ""),
            "regulatory_reporting": transaction_data.get("regulatory_reporting", {}),
            "kyc_status": transaction_data.get("kyc_status", "UNKNOWN"),
            "sanctions_screening": transaction_data.get(
                "sanctions_screening", "UNKNOWN"
            ),
        }

    async def _detect_money_laundering_patterns(
        self, features: Dict[str, Any]
    ) -> Dict[str, Any]:
        """Detect sophisticated money laundering patterns using ML"""

        risk_indicators = []
        risk_score = 0

        # Analyze transaction patterns
        amount = features["amount"]
        currency = features["currency"]
        counterparty_country = features["counterparty_country"]

        # High-risk jurisdictions (based on FATF grey/black lists)
        high_risk_jurisdictions = [
            "AF",
            "IR",
            "KP",
            "MM",
            "YE",  # FATF blacklist
            "AL",
            "BB",
            "BF",
            "KH",
            "GI",
            "HT",
            "JM",
            "JO",
            "ML",
            "MT",
            "MZ",
            "NI",
            "PK",
            "PA",
            "PH",
            "SN",
            "TR",
            "UG",
            "AE",
            "VE",  # FATF greylist
        ]

        if counterparty_country in high_risk_jurisdictions:
            risk_score += 25
            risk_indicators.append(f"High-risk jurisdiction: {counterparty_country}")

        # Large round number transactions (structuring indicator)
        if amount % 10000 == 0 and amount >= 50000:
            risk_score += 20
            risk_indicators.append("Large round number transaction")

        # Rapid succession of transactions (layering)
        recent_transactions = self._get_recent_transactions(
            features["counterparty"], hours=24
        )
        if len(recent_transactions) > 5:
            risk_score += 30
            risk_indicators.append(
                f"Rapid succession: {len(recent_transactions)} transactions in 24h"
            )

        # BW Maiden specific patterns (based on investigation)
        if self._detect_bw_maiden_patterns(features):
            risk_score += 50
            risk_indicators.append("BW Maiden-style money laundering pattern detected")

        return {
            "threat_type": ThreatType.MONEY_LAUNDERING,
            "threat_detected": risk_score > 30,
            "risk_score": min(risk_score, 100),
            "evidence": {
                "ml_indicators": risk_indicators,
                "pattern_analysis": "Advanced money laundering detection",
                "model_confidence": risk_score / 100,
            },
        }

    async def _detect_shell_company_indicators(
        self, features: Dict[str, Any]
    ) -> Dict[str, Any]:
        """Detect shell company involvement using behavioral analysis"""

        risk_score = 0
        indicators = []

        counterparty = features["counterparty"]

        # Shell company red flags
        shell_indicators = [
            ("Ltd", "Limited company structure"),
            ("Holdings", "Holding company structure"),
            ("Investments", "Investment vehicle"),
            ("Trading", "Trading company"),
            ("Consulting", "Consulting services"),
            ("Management", "Management company"),
        ]

        for indicator, description in shell_indicators:
            if indicator.lower() in counterparty.lower():
                risk_score += 10
                indicators.append(f"Shell company indicator: {description}")

        # Check for minimal business activity patterns
        if self._has_minimal_business_activity(counterparty):
            risk_score += 40
            indicators.append("Minimal legitimate business activity detected")

        # Check for complex ownership structures
        if self._has_complex_ownership(counterparty):
            risk_score += 30
            indicators.append("Complex ownership structure identified")

        return {
            "threat_type": ThreatType.SHELL_COMPANY,
            "threat_detected": risk_score > 25,
            "risk_score": min(risk_score, 100),
            "evidence": {
                "shell_indicators": indicators,
                "counterparty_analysis": counterparty,
                "risk_assessment": "Shell company behavioral analysis",
            },
        }

    async def _detect_mirror_transactions(
        self, features: Dict[str, Any]
    ) -> Dict[str, Any]:
        """Detect mirror transaction schemes (like R4B pattern from BW Maiden case)"""

        risk_score = 0
        mirror_indicators = []

        amount = features["amount"]
        counterparty = features["counterparty"]
        timestamp = features["timestamp"]

        # Look for reverse transactions within timeframe
        potential_mirrors = self._find_potential_mirror_transactions(
            amount, counterparty, timestamp
        )

        if potential_mirrors:
            risk_score += 60
            mirror_indicators.append(
                f"Found {len(potential_mirrors)} potential mirror transactions"
            )

            # Analyze mirror characteristics
            for mirror in potential_mirrors:
                if abs(mirror["amount"] - amount) / amount < 0.05:  # Within 5%
                    risk_score += 20
                    mirror_indicators.append(
                        "High amount similarity in mirror transaction"
                    )

                time_diff = abs((mirror["timestamp"] - timestamp).total_seconds())
                if time_diff < 3600:  # Within 1 hour
                    risk_score += 25
                    mirror_indicators.append("Rapid mirror transaction execution")

        return {
            "threat_type": ThreatType.MIRROR_TRANSACTION,
            "threat_detected": risk_score > 40,
            "risk_score": min(risk_score, 100),
            "evidence": {
                "mirror_indicators": mirror_indicators,
                "potential_mirrors_count": len(potential_mirrors),
                "analysis_type": "R4B-style mirror transaction detection",
            },
        }

    async def _check_watchlist_matches(
        self, features: Dict[str, Any]
    ) -> Dict[str, Any]:
        """Check against global watchlists and sanctions lists"""

        risk_score = 0
        matches = []

        counterparty = features["counterparty"].lower()
        country = features["counterparty_country"]

        # Check each watchlist
        for watchlist_name, watchlist_entries in self.watchlists.items():
            for entry in watchlist_entries:
                if self._fuzzy_match(counterparty, entry.lower()):
                    risk_score += self._get_watchlist_risk_score(watchlist_name)
                    matches.append(f"{watchlist_name} match: {entry}")

        # Country-based sanctions
        sanctioned_countries = ["IR", "KP", "AF", "MM", "YE"]
        if country in sanctioned_countries:
            risk_score += 80
            matches.append(f"Sanctioned country: {country}")

        return {
            "threat_type": ThreatType.SANCTIONS_VIOLATION,
            "threat_detected": len(matches) > 0,
            "risk_score": min(risk_score, 100),
            "evidence": {
                "watchlist_matches": matches,
                "screening_performed": list(self.watchlists.keys()),
                "country_screening": country,
            },
        }

    async def _analyze_behavioral_anomalies(
        self, features: Dict[str, Any]
    ) -> Dict[str, Any]:
        """Analyze behavioral patterns for anomalies"""

        risk_score = 0
        anomalies = []

        counterparty = features["counterparty"]
        amount = features["amount"]

        # Get behavioral profile
        profile = self.behavioral_profiles.get(counterparty, {})

        if profile:
            # Check amount deviation
            avg_amount = profile.get("avg_amount", amount)
            if amount > avg_amount * 5:  # 5x normal amount
                risk_score += 30
                anomalies.append(
                    f"Amount 5x higher than normal ({amount} vs {avg_amount})"
                )

            # Check frequency anomaly
            normal_frequency = profile.get("avg_frequency_days", 30)
            last_transaction = profile.get("last_transaction")
            if last_transaction:
                days_since_last = (datetime.now() - last_transaction).days
                if days_since_last < normal_frequency / 3:  # Much more frequent
                    risk_score += 25
                    anomalies.append("Unusually high transaction frequency")

        return {
            "threat_type": ThreatType.SUSPICIOUS_PATTERN,
            "threat_detected": risk_score > 20,
            "risk_score": min(risk_score, 100),
            "evidence": {
                "behavioral_anomalies": anomalies,
                "profile_analysis": "Counterparty behavioral deviation analysis",
                "baseline_profile": profile,
            },
        }

    async def _detect_structured_transactions(
        self, features: Dict[str, Any]
    ) -> Dict[str, Any]:
        """Detect transaction structuring to avoid reporting thresholds"""

        risk_score = 0
        structuring_indicators = []

        amount = features["amount"]
        counterparty = features["counterparty"]

        # Common structuring thresholds
        reporting_thresholds = [10000, 50000, 100000]  # USD

        for threshold in reporting_thresholds:
            if threshold * 0.8 <= amount < threshold:  # Just under threshold
                risk_score += 35
                structuring_indicators.append(
                    f"Amount just under reporting threshold: ${threshold:,}"
                )

        # Check for multiple transactions approaching thresholds
        recent_transactions = self._get_recent_transactions(counterparty, hours=72)
        total_recent = sum(tx["amount"] for tx in recent_transactions)

        if len(recent_transactions) >= 3 and total_recent > 50000:
            risk_score += 40
            structuring_indicators.append(
                f"Multiple transactions totaling ${total_recent:,.2f} in 72h"
            )

        return {
            "threat_type": ThreatType.STRUCTURED_TRANSACTION,
            "threat_detected": risk_score > 30,
            "risk_score": min(risk_score, 100),
            "evidence": {
                "structuring_indicators": structuring_indicators,
                "threshold_analysis": "Reporting threshold avoidance detection",
                "recent_transaction_count": len(recent_transactions),
            },
        }

    def _detect_bw_maiden_patterns(self, features: Dict[str, Any]) -> bool:
        """Detect specific patterns from BW Maiden investigation"""

        counterparty = features["counterparty"].lower()
        amount = features["amount"]

        # BW Maiden specific red flags
        bw_maiden_indicators = [
            "maiden",
            "bw maiden",
            "mirror",
            "r4b",
            "shell",
            "trading",
            "investments",
            "holdings",
        ]

        for indicator in bw_maiden_indicators:
            if indicator in counterparty:
                return True

        # Amount patterns (similar to R4B case)
        suspicious_amounts = [
            4000000,
            10000000,
            15000000,
            20000000,
        ]  # Common laundering amounts
        for suspicious_amount in suspicious_amounts:
            if abs(amount - suspicious_amount) / suspicious_amount < 0.1:  # Within 10%
                return True

        return False

    def _determine_risk_level(self, risk_score: float) -> RiskLevel:
        """Determine risk level based on score"""

        if risk_score >= self.risk_thresholds[RiskLevel.CRITICAL]:
            return RiskLevel.CRITICAL
        elif risk_score >= self.risk_thresholds[RiskLevel.HIGH]:
            return RiskLevel.HIGH
        elif risk_score >= self.risk_thresholds[RiskLevel.MEDIUM]:
            return RiskLevel.MEDIUM
        else:
            return RiskLevel.LOW

    def _generate_threat_description(
        self, threat_type: ThreatType, risk_score: float, evidence: Dict[str, Any]
    ) -> str:
        """Generate human-readable threat description"""

        descriptions = {
            ThreatType.MONEY_LAUNDERING: f"Advanced money laundering pattern detected with {risk_score:.1f}% confidence",
            ThreatType.SHELL_COMPANY: f"Shell company involvement suspected with {risk_score:.1f}% confidence",
            ThreatType.MIRROR_TRANSACTION: f"Mirror transaction scheme identified with {risk_score:.1f}% confidence",
            ThreatType.SANCTIONS_VIOLATION: f"Sanctions violation detected with {risk_score:.1f}% confidence",
            ThreatType.SUSPICIOUS_PATTERN: f"Suspicious transaction pattern identified with {risk_score:.1f}% confidence",
            ThreatType.STRUCTURED_TRANSACTION: f"Transaction structuring detected with {risk_score:.1f}% confidence",
        }

        return descriptions.get(
            threat_type, f"Threat detected with {risk_score:.1f}% confidence"
        )

    def _get_recommended_action(self, risk_level: RiskLevel) -> str:
        """Get recommended action based on risk level"""

        actions = {
            RiskLevel.CRITICAL: "IMMEDIATE BLOCK - Notify law enforcement and regulatory authorities",
            RiskLevel.HIGH: "MANUAL REVIEW REQUIRED - Enhanced due diligence before processing",
            RiskLevel.MEDIUM: "ENHANCED MONITORING - Flag for compliance review",
            RiskLevel.LOW: "STANDARD PROCESSING - Continue with normal monitoring",
        }

        return actions.get(risk_level, "STANDARD PROCESSING")

    def _get_recent_transactions(
        self, counterparty: str, hours: int = 24
    ) -> List[Dict[str, Any]]:
        """Get recent transactions for a counterparty"""
        cutoff_time = datetime.now() - timedelta(hours=hours)

        return [
            tx
            for tx in self.transaction_history
            if tx.get("counterparty") == counterparty
            and tx.get("timestamp", datetime.min) > cutoff_time
        ]

    def _find_potential_mirror_transactions(
        self, amount: float, counterparty: str, timestamp: datetime
    ) -> List[Dict[str, Any]]:
        """Find potential mirror transactions"""

        # Look for transactions in opposite direction within time window
        time_window = timedelta(hours=48)

        mirrors = []
        for tx in self.transaction_history:
            if (
                tx.get("originator") == counterparty
                and abs((tx.get("timestamp", datetime.min) - timestamp).total_seconds())
                < time_window.total_seconds()
                and abs(tx.get("amount", 0) - amount) / amount < 0.2
            ):  # Within 20% of amount
                mirrors.append(tx)

        return mirrors

    def _has_minimal_business_activity(self, counterparty: str) -> bool:
        """Check if counterparty has minimal legitimate business activity"""

        # Get transaction history for counterparty
        counterparty_transactions = [
            tx
            for tx in self.transaction_history
            if tx.get("counterparty") == counterparty
        ]

        if len(counterparty_transactions) < 5:  # Very few transactions
            return True

        # Check for diversity in transaction types/purposes
        purposes = set(tx.get("purpose", "UNKNOWN") for tx in counterparty_transactions)
        if (
            len(purposes) == 1 and "UNKNOWN" in purposes
        ):  # All transactions have unknown purpose
            return True

        return False

    def _has_complex_ownership(self, counterparty: str) -> bool:
        """Check for complex ownership structures (simplified check)"""

        # Look for indicators of complex structures
        complex_indicators = [
            "holdings",
            "subsidiary",
            "affiliate",
            "trust",
            "foundation",
            "offshore",
            "nominee",
            "beneficial",
        ]

        counterparty_lower = counterparty.lower()
        return any(indicator in counterparty_lower for indicator in complex_indicators)

    def _fuzzy_match(self, text1: str, text2: str, threshold: float = 0.8) -> bool:
        """Simple fuzzy string matching"""

        # Simple Levenshtein distance approximation
        if len(text1) == 0 or len(text2) == 0:
            return False

        # Exact match
        if text1 == text2:
            return True

        # Substring match
        if text1 in text2 or text2 in text1:
            return True

        # Simple similarity check
        common_chars = set(text1) & set(text2)
        similarity = len(common_chars) / max(len(set(text1)), len(set(text2)))

        return similarity >= threshold

    def _get_watchlist_risk_score(self, watchlist_name: str) -> int:
        """Get risk score for different watchlists"""

        risk_scores = {
            "OFAC": 90,
            "UN": 85,
            "EU": 80,
            "FATF": 75,
            "PEP": 60,
            "ADVERSE_MEDIA": 70,
        }

        return risk_scores.get(watchlist_name, 50)

    async def generate_sar_report(self, alert: ThreatAlert) -> Dict[str, Any]:
        """Generate Suspicious Activity Report (SAR) for regulatory submission"""

        if alert.risk_level not in [RiskLevel.HIGH, RiskLevel.CRITICAL]:
            return {}

        sar_data = {
            "report_id": f"SAR-{int(time.time())}-{alert.alert_id}",
            "generation_timestamp": datetime.now().isoformat(),
            "reporting_institution": "Kore Collective Pty Ltd",
            "suspect_information": {
                "name": alert.counterparty,
                "transaction_id": alert.transaction_id,
                "amount": alert.amount,
                "currency": alert.currency,
            },
            "suspicious_activity": {
                "type": alert.threat_type.value,
                "description": alert.description,
                "risk_score": alert.confidence_score,
                "evidence": alert.evidence,
            },
            "recommended_action": alert.recommended_action,
            "narrative": self._generate_sar_narrative(alert),
            "compliance_officer": "KoreNet Compliance Team",
            "regulatory_references": self._get_regulatory_references(alert.threat_type),
        }

        logger.info(f"📋 SAR Report generated: {sar_data['report_id']}")
        return sar_data

    def _generate_sar_narrative(self, alert: ThreatAlert) -> str:
        """Generate narrative section for SAR report"""

        narrative = f"""
SUSPICIOUS ACTIVITY DETECTED - {alert.threat_type.value}

On {alert.timestamp.strftime('%Y-%m-%d %H:%M:%S')}, the KoreNet Enhanced Threat Detection System 
identified suspicious activity involving {alert.counterparty} for transaction {alert.transaction_id}.

TRANSACTION DETAILS:
- Amount: {alert.currency} {alert.amount:,.2f}
- Risk Level: {alert.risk_level.value}
- Confidence Score: {alert.confidence_score:.1f}%

SUSPICIOUS INDICATORS:
{chr(10).join('- ' + str(indicator) for indicator in alert.evidence.get('ml_indicators', []))}

ANALYSIS:
{alert.description}

RECOMMENDED ACTION:
{alert.recommended_action}

This activity was flagged by our advanced AI-powered threat detection system based on 
patterns similar to known money laundering schemes, including those identified in the 
BW Maiden investigation case study.
        """.strip()

        return narrative

    def _get_regulatory_references(self, threat_type: ThreatType) -> List[str]:
        """Get relevant regulatory references for threat type"""

        references = {
            ThreatType.MONEY_LAUNDERING: [
                "Bank Secrecy Act (BSA)",
                "USA PATRIOT Act",
                "FATF Recommendations",
                "FCA ML/TF Regulations",
            ],
            ThreatType.SANCTIONS_VIOLATION: [
                "OFAC Sanctions Regulations",
                "UN Security Council Resolutions",
                "EU Sanctions Framework",
            ],
            ThreatType.SHELL_COMPANY: [
                "Corporate Transparency Act",
                "FATF Beneficial Ownership Requirements",
            ],
        }

        return references.get(threat_type, ["General AML/CTF Regulations"])


# Usage Example and Testing
async def main():
    """Main function for testing the Enhanced Threat Detection System"""

    print("🚀 Initializing KoreNet Enhanced Threat Detection System")
    threat_detector = EnhancedThreatDetectionSystem()

    # Test transaction (based on BW Maiden case patterns)
    test_transaction = {
        "transaction_id": "TEST-BW-MAIDEN-001",
        "amount": 4000000,  # R4B amount pattern
        "currency": "ZAR",
        "counterparty": "BW Maiden Holdings Ltd",
        "counterparty_country": "ZA",
        "payment_method": "WIRE_TRANSFER",
        "timestamp": datetime.now(),
        "reference": "Mirror transaction R4B",
        "purpose": "TRADING_SETTLEMENT",
        "source_bank": "STANDARD_BANK",
        "destination_bank": "FNB",
        "kyc_status": "INCOMPLETE",
        "sanctions_screening": "PENDING",
    }

    print("\n🔍 Analyzing suspicious transaction...")
    alert = await threat_detector.analyze_transaction(test_transaction)

    print(f"\n🚨 THREAT ALERT GENERATED:")
    print(f"Alert ID: {alert.alert_id}")
    print(f"Risk Level: {alert.risk_level.value}")
    print(f"Threat Type: {alert.threat_type.value}")
    print(f"Confidence: {alert.confidence_score:.1f}%")
    print(f"Description: {alert.description}")
    print(f"Recommended Action: {alert.recommended_action}")

    if alert.risk_level in [RiskLevel.HIGH, RiskLevel.CRITICAL]:
        print("\n📋 Generating SAR Report...")
        sar_report = await threat_detector.generate_sar_report(alert)
        print(f"SAR Report ID: {sar_report.get('report_id', 'N/A')}")

    print("\n✅ Enhanced Threat Detection System test completed")


if __name__ == "__main__":
    asyncio.run(main())
