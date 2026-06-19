"""
KoreNet Compliance Reporting Service

Generate AML, PEP, and Sanctions compliance reports.

Features:
- AML transaction monitoring reports
- PEP screening reports
- Sanctions screening reports
- Consolidated compliance summary
- Export to JSON for regulators
- Risk scoring and trend analysis
"""

import logging
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum
from typing import Any, Dict, List, Optional

logger = logging.getLogger("KoreNet.ComplianceReporter")


class ReportType(Enum):
    """Types of compliance reports."""
    AML = "AML"
    PEP = "PEP"
    SANCTIONS = "SANCTIONS"
    CONSOLIDATED = "CONSOLIDATED"
    RISK_ASSESSMENT = "RISK_ASSESSMENT"
    REGULATORY = "REGULATORY"


class RiskLevel(Enum):
    """Risk level classification."""
    LOW = "LOW"
    MEDIUM = "MEDIUM"
    HIGH = "HIGH"
    CRITICAL = "CRITICAL"


@dataclass
class ComplianceAlert:
    """A compliance alert/finding."""
    alert_id: str = field(default_factory=lambda: str(uuid.uuid4()))
    alert_type: str = ""
    risk_level: str = "LOW"
    entity_name: str = ""
    entity_bic: str = ""
    transaction_id: str = ""
    description: str = ""
    details: Dict[str, Any] = field(default_factory=dict)
    is_resolved: bool = False
    resolved_by: str = ""
    resolved_at: str = ""
    created_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())

    def to_dict(self) -> Dict[str, Any]:
        return {
            "alert_id": self.alert_id,
            "alert_type": self.alert_type,
            "risk_level": self.risk_level,
            "entity_name": self.entity_name,
            "entity_bic": self.entity_bic,
            "transaction_id": self.transaction_id,
            "description": self.description,
            "details": self.details,
            "is_resolved": self.is_resolved,
            "resolved_by": self.resolved_by,
            "resolved_at": self.resolved_at,
            "created_at": self.created_at,
        }


@dataclass
class ComplianceReport:
    """A generated compliance report."""
    report_id: str = field(default_factory=lambda: f"RPT-{uuid.uuid4()}")
    report_type: str = "CONSOLIDATED"
    title: str = ""
    generated_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    generated_by: str = "system"
    period_start: str = ""
    period_end: str = ""
    total_transactions_scanned: int = 0
    total_alerts: int = 0
    high_risk_alerts: int = 0
    resolved_alerts: int = 0
    alerts: List[ComplianceAlert] = field(default_factory=list)
    summary: Dict[str, Any] = field(default_factory=dict)
    recommendations: List[str] = field(default_factory=list)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "report_id": self.report_id,
            "report_type": self.report_type,
            "title": self.title,
            "generated_at": self.generated_at,
            "generated_by": self.generated_by,
            "period_start": self.period_start,
            "period_end": self.period_end,
            "total_transactions_scanned": self.total_transactions_scanned,
            "total_alerts": self.total_alerts,
            "high_risk_alerts": self.high_risk_alerts,
            "resolved_alerts": self.resolved_alerts,
            "alerts": [a.to_dict() for a in self.alerts],
            "summary": self.summary,
            "recommendations": self.recommendations,
        }


class ComplianceReporter:
    """
    Compliance reporting service for KoreNet.

    Generates AML, PEP, Sanctions, and consolidated compliance reports
    from transaction data and compliance engine results.
    """

    def __init__(self, max_alerts: int = 50000) -> None:
        self._alerts: List[ComplianceAlert] = []
        self._reports: Dict[str, ComplianceReport] = {}
        self._max_alerts = max_alerts
        logger.info("ComplianceReporter initialized (max_alerts=%d)", max_alerts)

    def record_alert(
        self,
        alert_type: str,
        risk_level: str = "LOW",
        entity_name: str = "",
        entity_bic: str = "",
        transaction_id: str = "",
        description: str = "",
        details: Optional[Dict[str, Any]] = None,
    ) -> ComplianceAlert:
        """Record a compliance alert."""
        alert = ComplianceAlert(
            alert_type=alert_type,
            risk_level=risk_level,
            entity_name=entity_name,
            entity_bic=entity_bic,
            transaction_id=transaction_id,
            description=description,
            details=details or {},
        )
        self._alerts.append(alert)
        if len(self._alerts) > self._max_alerts:
            self._alerts = self._alerts[-self._max_alerts:]
        logger.info("Compliance alert: %s %s %s", alert_type, risk_level, entity_name)
        return alert

    def resolve_alert(self, alert_id: str, resolved_by: str = "system") -> Optional[ComplianceAlert]:
        """Mark an alert as resolved."""
        for alert in self._alerts:
            if alert.alert_id == alert_id:
                alert.is_resolved = True
                alert.resolved_by = resolved_by
                alert.resolved_at = datetime.now(timezone.utc).isoformat()
                return alert
        return None

    def run_aml_scan(self, transactions: List[Dict[str, Any]]) -> ComplianceReport:
        """Run AML scan on a set of transactions and generate report."""
        report = ComplianceReport(
            report_type=ReportType.AML.value,
            title="AML Transaction Monitoring Report",
            total_transactions_scanned=len(transactions),
        )
        now = datetime.now(timezone.utc).isoformat()
        report.period_end = now

        high_value_threshold = 100000.0
        structuring_threshold = 25000.0
        structuring_window: Dict[str, List[float]] = {}

        for txn in transactions:
            amount = float(txn.get("amount", 0))
            sender = txn.get("sender_name", "unknown")
            txn_id = txn.get("kore_id", txn.get("transaction_id", ""))

            # High-value transaction check
            if amount >= high_value_threshold:
                alert = self.record_alert(
                    alert_type="AML_HIGH_VALUE",
                    risk_level="HIGH",
                    entity_name=sender,
                    transaction_id=txn_id,
                    description=f"High-value transaction: {amount} {txn.get('currency', 'ZAR')}",
                    details={"amount": amount, "threshold": high_value_threshold},
                )
                report.alerts.append(alert)
                report.high_risk_alerts += 1

            # Structuring detection (multiple sub-threshold transactions)
            if sender not in structuring_window:
                structuring_window[sender] = []
            structuring_window[sender].append(amount)

        # Check for structuring patterns
        for sender, amounts in structuring_window.items():
            if len(amounts) >= 3 and all(a < structuring_threshold for a in amounts):
                total = sum(amounts)
                if total >= high_value_threshold:
                    alert = self.record_alert(
                        alert_type="AML_STRUCTURING",
                        risk_level="CRITICAL",
                        entity_name=sender,
                        description=f"Suspected structuring: {len(amounts)} txns totaling {total}",
                        details={"transaction_count": len(amounts), "total": total},
                    )
                    report.alerts.append(alert)
                    report.high_risk_alerts += 1

        report.total_alerts = len(report.alerts)
        report.summary = {
            "transactions_scanned": len(transactions),
            "high_value_flags": sum(1 for a in report.alerts if a.alert_type == "AML_HIGH_VALUE"),
            "structuring_flags": sum(1 for a in report.alerts if a.alert_type == "AML_STRUCTURING"),
            "risk_distribution": self._risk_distribution(report.alerts),
        }
        report.recommendations = self._generate_aml_recommendations(report)
        self._reports[report.report_id] = report
        return report

    def run_pep_screening(self, entities: List[Dict[str, str]]) -> ComplianceReport:
        """Run PEP screening on entities and generate report."""
        report = ComplianceReport(
            report_type=ReportType.PEP.value,
            title="PEP Screening Report",
            total_transactions_scanned=len(entities),
        )

        # PEP watchlist (reference entries)
        pep_keywords = [
            "minister", "president", "governor", "ambassador",
            "director-general", "commissioner", "secretary",
        ]

        for entity in entities:
            name = entity.get("name", "").lower()
            bic = entity.get("bic", "")
            for keyword in pep_keywords:
                if keyword in name:
                    alert = self.record_alert(
                        alert_type="PEP_MATCH",
                        risk_level="HIGH",
                        entity_name=entity.get("name", ""),
                        entity_bic=bic,
                        description=f"PEP keyword match: '{keyword}' in entity name",
                        details={"keyword": keyword, "match_type": "keyword"},
                    )
                    report.alerts.append(alert)
                    report.high_risk_alerts += 1
                    break

        report.total_alerts = len(report.alerts)
        report.summary = {
            "entities_screened": len(entities),
            "pep_matches": len(report.alerts),
            "risk_distribution": self._risk_distribution(report.alerts),
        }
        self._reports[report.report_id] = report
        return report

    def run_sanctions_screening(self, entities: List[Dict[str, str]]) -> ComplianceReport:
        """Run sanctions screening on entities and generate report."""
        report = ComplianceReport(
            report_type=ReportType.SANCTIONS.value,
            title="Sanctions Screening Report",
            total_transactions_scanned=len(entities),
        )

        # Sanctions reference countries
        sanctioned_jurisdictions = {"KP", "IR", "SY", "CU", "VE", "MM", "BY", "RU"}

        for entity in entities:
            bic = entity.get("bic", "")
            country = bic[4:6] if len(bic) >= 6 else ""
            if country in sanctioned_jurisdictions:
                alert = self.record_alert(
                    alert_type="SANCTIONS_JURISDICTION",
                    risk_level="CRITICAL",
                    entity_name=entity.get("name", ""),
                    entity_bic=bic,
                    description=f"Entity in sanctioned jurisdiction: {country}",
                    details={"jurisdiction": country, "bic": bic},
                )
                report.alerts.append(alert)
                report.high_risk_alerts += 1

        report.total_alerts = len(report.alerts)
        report.summary = {
            "entities_screened": len(entities),
            "sanctions_matches": len(report.alerts),
            "risk_distribution": self._risk_distribution(report.alerts),
        }
        self._reports[report.report_id] = report
        return report

    def generate_consolidated_report(
        self,
        transactions: Optional[List[Dict[str, Any]]] = None,
        entities: Optional[List[Dict[str, str]]] = None,
    ) -> ComplianceReport:
        """Generate a consolidated compliance report covering AML, PEP, and Sanctions."""
        transactions = transactions or []
        entities = entities or []

        aml_report = self.run_aml_scan(transactions)
        pep_report = self.run_pep_screening(entities)
        sanctions_report = self.run_sanctions_screening(entities)

        consolidated = ComplianceReport(
            report_type=ReportType.CONSOLIDATED.value,
            title="Consolidated Compliance Report",
            total_transactions_scanned=len(transactions) + len(entities),
        )

        all_alerts = aml_report.alerts + pep_report.alerts + sanctions_report.alerts
        consolidated.alerts = all_alerts
        consolidated.total_alerts = len(all_alerts)
        consolidated.high_risk_alerts = sum(
            1 for a in all_alerts if a.risk_level in ("HIGH", "CRITICAL")
        )
        consolidated.summary = {
            "aml": aml_report.summary,
            "pep": pep_report.summary,
            "sanctions": sanctions_report.summary,
            "overall_risk": self._compute_overall_risk(all_alerts),
            "risk_distribution": self._risk_distribution(all_alerts),
        }
        consolidated.recommendations = (
            aml_report.recommendations
            + [f"PEP: {len(pep_report.alerts)} matches require enhanced due diligence"]
            + [f"Sanctions: {len(sanctions_report.alerts)} jurisdiction flags require blocking"]
        )
        self._reports[consolidated.report_id] = consolidated
        return consolidated

    def _risk_distribution(self, alerts: List[ComplianceAlert]) -> Dict[str, int]:
        dist: Dict[str, int] = {}
        for alert in alerts:
            dist[alert.risk_level] = dist.get(alert.risk_level, 0) + 1
        return dist

    def _compute_overall_risk(self, alerts: List[ComplianceAlert]) -> str:
        if any(a.risk_level == "CRITICAL" for a in alerts):
            return "CRITICAL"
        if any(a.risk_level == "HIGH" for a in alerts):
            return "HIGH"
        if any(a.risk_level == "MEDIUM" for a in alerts):
            return "MEDIUM"
        return "LOW"

    def _generate_aml_recommendations(self, report: ComplianceReport) -> List[str]:
        recs: List[str] = []
        if report.high_risk_alerts > 0:
            recs.append("File Suspicious Activity Reports (SARs) for high-risk transactions")
        if any(a.alert_type == "AML_STRUCTURING" for a in report.alerts):
            recs.append("Investigate potential structuring activity — enhance monitoring thresholds")
        if report.total_transactions_scanned > 0 and report.total_alerts == 0:
            recs.append("No AML flags detected — maintain current monitoring posture")
        return recs

    def get_report(self, report_id: str) -> Optional[ComplianceReport]:
        """Get a report by ID."""
        return self._reports.get(report_id)

    def list_reports(self, report_type: Optional[str] = None,
                     limit: int = 50) -> List[ComplianceReport]:
        """List reports with optional type filter."""
        reports = list(self._reports.values())
        if report_type:
            reports = [r for r in reports if r.report_type == report_type]
        reports.sort(key=lambda r: r.generated_at, reverse=True)
        return reports[:limit]

    def list_alerts(self, resolved: Optional[bool] = None,
                    risk_level: Optional[str] = None,
                    limit: int = 100) -> List[ComplianceAlert]:
        """List alerts with optional filtering."""
        alerts = self._alerts[:]
        if resolved is not None:
            alerts = [a for a in alerts if a.is_resolved == resolved]
        if risk_level:
            alerts = [a for a in alerts if a.risk_level == risk_level]
        alerts.sort(key=lambda a: a.created_at, reverse=True)
        return alerts[:limit]

    def get_dashboard(self) -> Dict[str, Any]:
        """Get compliance reporting dashboard data."""
        return {
            "total_reports": len(self._reports),
            "total_alerts": len(self._alerts),
            "unresolved_alerts": sum(1 for a in self._alerts if not a.is_resolved),
            "high_risk_alerts": sum(1 for a in self._alerts if a.risk_level in ("HIGH", "CRITICAL")),
            "by_type": {
                rt.value: sum(1 for r in self._reports.values() if r.report_type == rt.value)
                for rt in ReportType
            },
            "overall_risk": self._compute_overall_risk(self._alerts),
        }

    def to_dict(self) -> Dict[str, Any]:
        return self.get_dashboard()
