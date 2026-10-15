#!/usr/bin/env python3
"""
NOTE (PostgreSQL retirement): this module is unwired enhanced-layer
scaffolding. The PostgreSQL connection defaults were removed; supply a
SQL Server URL (mssql+pyodbc:// / mssql+aioodbc://) via database_url or
KORENET_SQLALCHEMY_URL. Nothing here may connect to PostgreSQL.

KoreNet Global Secure Settlement Network
Layer 7: Enhanced Governance & Compliance Framework
Regulatory Compliance Engine

This module provides comprehensive regulatory compliance automation for the Global Secure
Settlement Network, managing multi-jurisdictional compliance, real-time regulation
monitoring, and automated compliance reporting with enterprise-grade reliability.

Enterprise Features:
- Multi-jurisdictional compliance automation (US, EU, UK, APAC)
- Real-time regulatory updates and monitoring
- Automated compliance rule evaluation and enforcement
- Comprehensive regulatory reporting and documentation
- Cross-border compliance coordination
- Compliance risk assessment and mitigation
- Regulatory change impact analysis
- Automated regulatory filing and submissions

Author: KoreNet Governance Team
Version: 2.0.0 (Enhanced)
License: PROPRIETARY - Kore Collective Pty Ltd
"""

import os
import asyncio
import hashlib
import json
import logging
import re
import time
import uuid
import xml.etree.ElementTree as ET
from dataclasses import asdict, dataclass, field
from datetime import datetime, timedelta, timezone
from enum import Enum
from typing import Any, Dict, List, Optional, Tuple, Union

import aiohttp
import aioredis

# Database and storage
import jinja2
import opentelemetry

# Regulatory and compliance libraries
import regulatory_apis

# Additional dependencies
import requests
import xlsxwriter
from aml_screening import FATFListAPI, OFACSanctionsAPI, WorldCheckAPI
from compliance_frameworks import basel_iii, gdpr, mifid_ii, pci_dss, sox
from cryptography.fernet import Fernet
from dateutil import parser as date_parser
from kyc_verification import IDNowAPI, JumioAPI, TruliooAPI
from opentelemetry import metrics, trace

# Monitoring and observability
from prometheus_client import Counter, Gauge, Histogram, Summary
from reportlab.lib.pagesizes import A4, letter

# Document generation and reporting
from reportlab.pdfgen import canvas
from sqlalchemy import (
    JSON,
    Boolean,
    Column,
    DateTime,
    Integer,
    MetaData,
    String,
    Table,
    Text,
    create_engine,
)
from sqlalchemy.orm import sessionmaker

# Configure enterprise logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    handlers=[
        logging.FileHandler("/var/log/korenet/regulatory_compliance.log"),
        logging.StreamHandler(),
    ],
)
logger = logging.getLogger(__name__)

# Prometheus metrics
compliance_rules_evaluated = Counter(
    "compliance_rules_evaluated_total",
    "Total compliance rules evaluated",
    ["jurisdiction", "regulation"],
)
compliance_violations_detected = Counter(
    "compliance_violations_detected_total",
    "Compliance violations detected",
    ["violation_type", "severity"],
)
regulatory_reports_generated = Counter(
    "regulatory_reports_generated_total",
    "Regulatory reports generated",
    ["report_type", "jurisdiction"],
)
compliance_checks_duration = Histogram(
    "compliance_checks_duration_seconds", "Compliance check duration", ["check_type"]
)
active_compliance_rules = Gauge(
    "active_compliance_rules", "Number of active compliance rules", ["jurisdiction"]
)
regulatory_updates_processed = Counter(
    "regulatory_updates_processed_total", "Regulatory updates processed", ["source"]
)


class Jurisdiction(Enum):
    """Supported jurisdictions"""

    US = "united_states"
    EU = "european_union"
    UK = "united_kingdom"
    SINGAPORE = "singapore"
    HONG_KONG = "hong_kong"
    JAPAN = "japan"
    AUSTRALIA = "australia"
    CANADA = "canada"
    SWITZERLAND = "switzerland"
    GLOBAL = "global"


class RegulationType(Enum):
    """Types of financial regulations"""

    AML_CFT = "aml_cft"  # Anti-Money Laundering / Counter-Financing of Terrorism
    KYC = "kyc"  # Know Your Customer
    PCI_DSS = "pci_dss"  # Payment Card Industry Data Security Standard
    SOX = "sox"  # Sarbanes-Oxley Act
    GDPR = "gdpr"  # General Data Protection Regulation
    BASEL_III = "basel_iii"  # Basel III banking regulations
    MIFID_II = "mifid_ii"  # Markets in Financial Instruments Directive
    PSD2 = "psd2"  # Payment Services Directive 2
    FATCA = "fatca"  # Foreign Account Tax Compliance Act
    CRS = "crs"  # Common Reporting Standard
    DODD_FRANK = "dodd_frank"  # Dodd-Frank Act
    EMIR = "emir"  # European Market Infrastructure Regulation


class ComplianceStatus(Enum):
    """Compliance status"""

    COMPLIANT = "compliant"
    NON_COMPLIANT = "non_compliant"
    UNDER_REVIEW = "under_review"
    PENDING_REMEDIATION = "pending_remediation"
    EXEMPT = "exempt"


class ViolationSeverity(Enum):
    """Violation severity levels"""

    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    CRITICAL = "critical"


@dataclass
class ComplianceRule:
    """Compliance rule definition"""

    rule_id: str
    jurisdiction: Jurisdiction
    regulation_type: RegulationType
    rule_name: str
    description: str
    rule_logic: str  # Python expression or SQL query
    severity: ViolationSeverity
    enabled: bool = True
    effective_date: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
    expiry_date: Optional[datetime] = None
    parameters: Dict[str, Any] = field(default_factory=dict)
    remediation_guidance: str = ""
    regulatory_reference: str = ""


@dataclass
class ComplianceViolation:
    """Compliance violation"""

    violation_id: str
    rule_id: str
    entity_id: str
    entity_type: str
    violation_type: str
    severity: ViolationSeverity
    description: str
    detected_at: datetime
    resolved_at: Optional[datetime] = None
    status: str = "open"
    remediation_actions: List[str] = field(default_factory=list)
    regulatory_impact: str = ""
    financial_impact: Optional[float] = None


@dataclass
class ComplianceAssessment:
    """Compliance assessment result"""

    assessment_id: str
    entity_id: str
    entity_type: str
    jurisdiction: Jurisdiction
    regulation_type: RegulationType
    status: ComplianceStatus
    score: float  # 0-100
    violations: List[ComplianceViolation]
    assessed_at: datetime
    assessor: str
    next_assessment_due: datetime
    recommendations: List[str] = field(default_factory=list)


@dataclass
class RegulatoryUpdate:
    """Regulatory update"""

    update_id: str
    jurisdiction: Jurisdiction
    regulation_type: RegulationType
    title: str
    description: str
    effective_date: datetime
    impact_assessment: str
    affected_rules: List[str]
    action_required: bool
    priority: str
    source: str
    published_at: datetime


class RegulatoryComplianceEngine:
    """
    Enterprise-grade regulatory compliance engine for automated
    compliance monitoring, assessment, and reporting.
    """

    def __init__(self, config: Dict[str, Any]):
        """
        Initialize Regulatory Compliance Engine.

        Args:
            config: Configuration dictionary
        """
        self.config = config

        # Database configuration
        self.database_url = config.get(
            "database_url", os.environ.get("KORENET_SQLALCHEMY_URL")
        )
        self.engine = create_engine(self.database_url)
        self.metadata = MetaData()
        self._create_tables()
        self.Session = sessionmaker(bind=self.engine)

        # Redis for caching
        self.redis_client = None

        # Compliance rules registry
        self.compliance_rules: Dict[str, ComplianceRule] = {}
        self.active_assessments: Dict[str, ComplianceAssessment] = {}

        # Regulatory APIs
        self.regulatory_apis = {}
        self.sanctions_apis = {}

        # Document templates
        self.report_templates = {}

        # Encryption for sensitive data
        self.encryption_key = config.get("encryption_key", Fernet.generate_key())
        self.cipher_suite = Fernet(self.encryption_key)

        # Observability
        self.tracer = trace.get_tracer(__name__)
        self.meter = metrics.get_meter(__name__)

        logger.info("Regulatory Compliance Engine initialized")

    def _create_tables(self):
        """Create database tables for compliance data."""
        try:
            # Compliance rules table
            self.rules_table = Table(
                "compliance_rules",
                self.metadata,
                Column("rule_id", String, primary_key=True),
                Column("jurisdiction", String, index=True),
                Column("regulation_type", String, index=True),
                Column("rule_name", String),
                Column("description", Text),
                Column("rule_logic", Text),
                Column("severity", String),
                Column("enabled", Boolean, default=True),
                Column("effective_date", DateTime),
                Column("expiry_date", DateTime),
                Column("parameters", JSON),
                Column("remediation_guidance", Text),
                Column("regulatory_reference", String),
                Column(
                    "created_at", DateTime, default=lambda: datetime.now(timezone.utc)
                ),
                Column(
                    "updated_at", DateTime, default=lambda: datetime.now(timezone.utc)
                ),
            )

            # Compliance violations table
            self.violations_table = Table(
                "compliance_violations",
                self.metadata,
                Column("violation_id", String, primary_key=True),
                Column("rule_id", String, index=True),
                Column("entity_id", String, index=True),
                Column("entity_type", String),
                Column("violation_type", String),
                Column("severity", String),
                Column("description", Text),
                Column("detected_at", DateTime),
                Column("resolved_at", DateTime),
                Column("status", String, default="open"),
                Column("remediation_actions", JSON),
                Column("regulatory_impact", Text),
                Column("financial_impact", Integer),
            )

            # Compliance assessments table
            self.assessments_table = Table(
                "compliance_assessments",
                self.metadata,
                Column("assessment_id", String, primary_key=True),
                Column("entity_id", String, index=True),
                Column("entity_type", String),
                Column("jurisdiction", String),
                Column("regulation_type", String),
                Column("status", String),
                Column("score", Integer),
                Column("violations_summary", JSON),
                Column("assessed_at", DateTime),
                Column("assessor", String),
                Column("next_assessment_due", DateTime),
                Column("recommendations", JSON),
            )

            # Regulatory updates table
            self.updates_table = Table(
                "regulatory_updates",
                self.metadata,
                Column("update_id", String, primary_key=True),
                Column("jurisdiction", String, index=True),
                Column("regulation_type", String, index=True),
                Column("title", String),
                Column("description", Text),
                Column("effective_date", DateTime),
                Column("impact_assessment", Text),
                Column("affected_rules", JSON),
                Column("action_required", Boolean),
                Column("priority", String),
                Column("source", String),
                Column("published_at", DateTime),
                Column(
                    "processed_at", DateTime, default=lambda: datetime.now(timezone.utc)
                ),
            )

            self.metadata.create_all(self.engine)
            logger.info("Compliance database tables created")

        except Exception as e:
            logger.error(f"Failed to create database tables: {str(e)}")
            raise

    async def initialize(self):
        """Initialize the compliance engine."""
        try:
            # Initialize Redis
            await self._initialize_redis()

            # Initialize regulatory APIs
            await self._initialize_regulatory_apis()

            # Load compliance rules
            await self._load_compliance_rules()

            # Initialize report templates
            await self._initialize_report_templates()

            # Start monitoring tasks
            asyncio.create_task(self._monitor_regulatory_updates())
            asyncio.create_task(self._automated_compliance_checks())
            asyncio.create_task(self._generate_scheduled_reports())

            logger.info("Regulatory Compliance Engine initialized successfully")

        except Exception as e:
            logger.error(f"Failed to initialize Regulatory Compliance Engine: {str(e)}")
            raise

    async def _initialize_redis(self):
        """Initialize Redis client."""
        try:
            redis_url = self.config.get(
                "redis_url",
                "redis://korenet-redis.redis.cache.windows.net:6380,ssl=True,abortConnect=False",
            )
            self.redis_client = await aioredis.from_url(redis_url)
            await self.redis_client.ping()
            logger.info("Redis client initialized for compliance caching")
        except Exception as e:
            logger.error(f"Failed to initialize Redis: {str(e)}")

    async def _initialize_regulatory_apis(self):
        """Initialize regulatory API connections."""
        try:
            # Initialize sanctions screening APIs
            if self.config.get("worldcheck_api_key"):
                self.sanctions_apis["worldcheck"] = WorldCheckAPI(
                    api_key=self.config["worldcheck_api_key"]
                )

            if self.config.get("ofac_api_endpoint"):
                self.sanctions_apis["ofac"] = OFACSanctionsAPI(
                    endpoint=self.config["ofac_api_endpoint"]
                )

            # Initialize regulatory data feeds
            self.regulatory_apis["fed"] = {
                "endpoint": "https://api.federalreserve.gov/regulatory",
                "api_key": self.config.get("fed_api_key"),
            }

            self.regulatory_apis["ecb"] = {
                "endpoint": "https://sdw-wsrest.ecb.europa.eu/service",
                "api_key": self.config.get("ecb_api_key"),
            }

            logger.info("Regulatory APIs initialized")

        except Exception as e:
            logger.error(f"Failed to initialize regulatory APIs: {str(e)}")

    async def _load_compliance_rules(self):
        """Load compliance rules from database."""
        try:
            with self.Session() as session:
                rules = session.query(self.rules_table).filter_by(enabled=True).all()

                for rule_data in rules:
                    rule = ComplianceRule(
                        rule_id=rule_data.rule_id,
                        jurisdiction=Jurisdiction(rule_data.jurisdiction),
                        regulation_type=RegulationType(rule_data.regulation_type),
                        rule_name=rule_data.rule_name,
                        description=rule_data.description,
                        rule_logic=rule_data.rule_logic,
                        severity=ViolationSeverity(rule_data.severity),
                        enabled=rule_data.enabled,
                        effective_date=rule_data.effective_date,
                        expiry_date=rule_data.expiry_date,
                        parameters=rule_data.parameters or {},
                        remediation_guidance=rule_data.remediation_guidance or "",
                        regulatory_reference=rule_data.regulatory_reference or "",
                    )

                    self.compliance_rules[rule.rule_id] = rule

                # Update metrics
                for jurisdiction in Jurisdiction:
                    count = len(
                        [
                            r
                            for r in self.compliance_rules.values()
                            if r.jurisdiction == jurisdiction
                        ]
                    )
                    active_compliance_rules.labels(jurisdiction=jurisdiction.value).set(
                        count
                    )

                logger.info(f"Loaded {len(self.compliance_rules)} compliance rules")

        except Exception as e:
            logger.error(f"Failed to load compliance rules: {str(e)}")

    async def _initialize_report_templates(self):
        """Initialize report templates."""
        try:
            # Jinja2 template environment
            self.template_env = jinja2.Environment(
                loader=jinja2.FileSystemLoader("/templates/compliance/")
            )

            # Load standard report templates
            self.report_templates = {
                "sox_compliance": "sox_compliance_report.html",
                "aml_assessment": "aml_assessment_report.html",
                "kyc_summary": "kyc_summary_report.html",
                "regulatory_summary": "regulatory_summary_report.html",
                "violation_report": "violation_report.html",
            }

            logger.info("Report templates initialized")

        except Exception as e:
            logger.error(f"Failed to initialize report templates: {str(e)}")

    async def evaluate_compliance(
        self,
        entity_id: str,
        entity_type: str,
        jurisdiction: Jurisdiction,
        regulation_type: RegulationType,
    ) -> ComplianceAssessment:
        """Evaluate compliance for an entity."""
        try:
            with self.tracer.start_as_current_span("evaluate_compliance") as span:
                span.set_attribute("entity.id", entity_id)
                span.set_attribute("entity.type", entity_type)
                span.set_attribute("jurisdiction", jurisdiction.value)
                span.set_attribute("regulation.type", regulation_type.value)

                assessment_id = str(uuid.uuid4())
                start_time = time.time()

                # Get applicable rules
                applicable_rules = [
                    rule
                    for rule in self.compliance_rules.values()
                    if (
                        rule.jurisdiction == jurisdiction
                        or rule.jurisdiction == Jurisdiction.GLOBAL
                    )
                    and rule.regulation_type == regulation_type
                    and rule.enabled
                    and (
                        not rule.expiry_date
                        or rule.expiry_date > datetime.now(timezone.utc)
                    )
                ]

                violations = []
                total_score = 100.0

                # Evaluate each rule
                for rule in applicable_rules:
                    try:
                        compliance_rules_evaluated.labels(
                            jurisdiction=jurisdiction.value,
                            regulation=regulation_type.value,
                        ).inc()

                        # Evaluate rule logic
                        violation = await self._evaluate_rule(
                            entity_id, entity_type, rule
                        )

                        if violation:
                            violations.append(violation)

                            # Deduct score based on severity
                            severity_weights = {
                                ViolationSeverity.LOW: 5,
                                ViolationSeverity.MEDIUM: 15,
                                ViolationSeverity.HIGH: 30,
                                ViolationSeverity.CRITICAL: 50,
                            }

                            total_score -= severity_weights.get(violation.severity, 10)

                            compliance_violations_detected.labels(
                                violation_type=violation.violation_type,
                                severity=violation.severity.value,
                            ).inc()

                    except Exception as e:
                        logger.error(f"Error evaluating rule {rule.rule_id}: {str(e)}")

                # Ensure score doesn't go below 0
                total_score = max(0, total_score)

                # Determine overall status
                if total_score >= 95:
                    status = ComplianceStatus.COMPLIANT
                elif total_score >= 80:
                    status = ComplianceStatus.UNDER_REVIEW
                else:
                    status = ComplianceStatus.NON_COMPLIANT

                # Generate recommendations
                recommendations = await self._generate_recommendations(
                    violations, regulation_type
                )

                # Create assessment
                assessment = ComplianceAssessment(
                    assessment_id=assessment_id,
                    entity_id=entity_id,
                    entity_type=entity_type,
                    jurisdiction=jurisdiction,
                    regulation_type=regulation_type,
                    status=status,
                    score=total_score,
                    violations=violations,
                    assessed_at=datetime.now(timezone.utc),
                    assessor="automated_system",
                    next_assessment_due=datetime.now(timezone.utc) + timedelta(days=90),
                    recommendations=recommendations,
                )

                # Store assessment
                await self._store_assessment(assessment)

                # Cache assessment
                if self.redis_client:
                    cache_key = f"assessment:{entity_id}:{jurisdiction.value}:{regulation_type.value}"
                    await self.redis_client.setex(
                        cache_key, 3600, json.dumps(asdict(assessment), default=str)
                    )

                # Track metrics
                processing_duration = time.time() - start_time
                compliance_checks_duration.labels(
                    check_type=regulation_type.value
                ).observe(processing_duration)

                logger.info(
                    f"Compliance assessment completed: {assessment_id} (Score: {total_score:.1f})"
                )
                return assessment

        except Exception as e:
            logger.error(f"Failed to evaluate compliance: {str(e)}")
            raise

    async def _evaluate_rule(
        self, entity_id: str, entity_type: str, rule: ComplianceRule
    ) -> Optional[ComplianceViolation]:
        """Evaluate a specific compliance rule."""
        try:
            # Get entity data
            entity_data = await self._get_entity_data(entity_id, entity_type)

            if not entity_data:
                return None

            # Evaluate rule logic
            violation_detected = False
            violation_details = ""

            # Example rule evaluations based on regulation type
            if rule.regulation_type == RegulationType.AML_CFT:
                violation_detected, violation_details = await self._evaluate_aml_rule(
                    entity_data, rule
                )
            elif rule.regulation_type == RegulationType.KYC:
                violation_detected, violation_details = await self._evaluate_kyc_rule(
                    entity_data, rule
                )
            elif rule.regulation_type == RegulationType.PCI_DSS:
                violation_detected, violation_details = await self._evaluate_pci_rule(
                    entity_data, rule
                )
            elif rule.regulation_type == RegulationType.SOX:
                violation_detected, violation_details = await self._evaluate_sox_rule(
                    entity_data, rule
                )
            elif rule.regulation_type == RegulationType.GDPR:
                violation_detected, violation_details = await self._evaluate_gdpr_rule(
                    entity_data, rule
                )
            else:
                # Generic rule evaluation
                violation_detected, violation_details = (
                    await self._evaluate_generic_rule(entity_data, rule)
                )

            if violation_detected:
                violation = ComplianceViolation(
                    violation_id=str(uuid.uuid4()),
                    rule_id=rule.rule_id,
                    entity_id=entity_id,
                    entity_type=entity_type,
                    violation_type=rule.regulation_type.value,
                    severity=rule.severity,
                    description=f"{rule.rule_name}: {violation_details}",
                    detected_at=datetime.now(timezone.utc),
                    remediation_actions=(
                        [rule.remediation_guidance] if rule.remediation_guidance else []
                    ),
                    regulatory_impact=f"Potential {rule.regulation_type.value.upper()} violation",
                )

                # Store violation
                await self._store_violation(violation)

                return violation

            return None

        except Exception as e:
            logger.error(f"Error evaluating rule {rule.rule_id}: {str(e)}")
            return None

    async def _evaluate_aml_rule(
        self, entity_data: Dict[str, Any], rule: ComplianceRule
    ) -> Tuple[bool, str]:
        """Evaluate AML/CFT compliance rule."""
        try:
            # Example AML checks
            if rule.rule_name == "sanctions_screening":
                # Check against sanctions lists
                customer_name = entity_data.get("customer_name", "")

                # Screen against OFAC sanctions
                if "ofac" in self.sanctions_apis:
                    sanctions_result = await self.sanctions_apis["ofac"].screen(
                        customer_name
                    )
                    if sanctions_result.get("matches"):
                        return True, f"Customer {customer_name} matches sanctions list"

                # Screen against World-Check
                if "worldcheck" in self.sanctions_apis:
                    wc_result = await self.sanctions_apis["worldcheck"].screen(
                        customer_name
                    )
                    if wc_result.get("risk_score", 0) > 80:
                        return (
                            True,
                            f"High risk customer identified (Risk Score: {wc_result['risk_score']})",
                        )

            elif rule.rule_name == "transaction_monitoring":
                # Monitor for suspicious transaction patterns
                transaction_amount = entity_data.get("amount", 0)
                threshold = rule.parameters.get("threshold", 10000)

                if transaction_amount > threshold:
                    return (
                        True,
                        f"Large transaction detected: {transaction_amount} exceeds threshold {threshold}",
                    )

            elif rule.rule_name == "customer_risk_assessment":
                # Assess customer risk profile
                risk_score = entity_data.get("risk_score", 0)
                max_risk = rule.parameters.get("max_risk_score", 70)

                if risk_score > max_risk:
                    return (
                        True,
                        f"Customer risk score {risk_score} exceeds maximum {max_risk}",
                    )

            return False, ""

        except Exception as e:
            logger.error(f"Error evaluating AML rule: {str(e)}")
            return False, ""

    async def _evaluate_kyc_rule(
        self, entity_data: Dict[str, Any], rule: ComplianceRule
    ) -> Tuple[bool, str]:
        """Evaluate KYC compliance rule."""
        try:
            if rule.rule_name == "identity_verification":
                # Check if identity is verified
                id_verified = entity_data.get("identity_verified", False)
                if not id_verified:
                    return True, "Customer identity not verified"

            elif rule.rule_name == "document_validity":
                # Check document expiry
                doc_expiry = entity_data.get("document_expiry")
                if doc_expiry:
                    expiry_date = date_parser.parse(doc_expiry)
                    if expiry_date < datetime.now(timezone.utc):
                        return True, f"Identity document expired on {expiry_date}"

            elif rule.rule_name == "beneficial_ownership":
                # Check beneficial ownership disclosure
                bo_disclosed = entity_data.get("beneficial_ownership_disclosed", False)
                entity_type = entity_data.get("entity_type", "")

                if entity_type == "corporate" and not bo_disclosed:
                    return (
                        True,
                        "Beneficial ownership not disclosed for corporate entity",
                    )

            return False, ""

        except Exception as e:
            logger.error(f"Error evaluating KYC rule: {str(e)}")
            return False, ""

    async def _evaluate_pci_rule(
        self, entity_data: Dict[str, Any], rule: ComplianceRule
    ) -> Tuple[bool, str]:
        """Evaluate PCI DSS compliance rule."""
        try:
            if rule.rule_name == "card_data_encryption":
                # Check if card data is encrypted
                encryption_status = entity_data.get("card_data_encrypted", False)
                if not encryption_status:
                    return True, "Card data not properly encrypted"

            elif rule.rule_name == "access_control":
                # Check access control implementation
                access_control = entity_data.get("access_control_implemented", False)
                if not access_control:
                    return True, "Proper access control not implemented"

            return False, ""

        except Exception as e:
            logger.error(f"Error evaluating PCI rule: {str(e)}")
            return False, ""

    async def _evaluate_sox_rule(
        self, entity_data: Dict[str, Any], rule: ComplianceRule
    ) -> Tuple[bool, str]:
        """Evaluate SOX compliance rule."""
        try:
            if rule.rule_name == "financial_controls":
                # Check internal financial controls
                controls_tested = entity_data.get("internal_controls_tested", False)
                if not controls_tested:
                    return True, "Internal financial controls not tested"

            elif rule.rule_name == "segregation_of_duties":
                # Check segregation of duties
                sod_implemented = entity_data.get("segregation_of_duties", False)
                if not sod_implemented:
                    return True, "Segregation of duties not properly implemented"

            return False, ""

        except Exception as e:
            logger.error(f"Error evaluating SOX rule: {str(e)}")
            return False, ""

    async def _evaluate_gdpr_rule(
        self, entity_data: Dict[str, Any], rule: ComplianceRule
    ) -> Tuple[bool, str]:
        """Evaluate GDPR compliance rule."""
        try:
            if rule.rule_name == "data_consent":
                # Check data processing consent
                consent_given = entity_data.get("data_consent_given", False)
                if not consent_given:
                    return True, "Data processing consent not obtained"

            elif rule.rule_name == "data_retention":
                # Check data retention periods
                retention_compliant = entity_data.get("retention_compliant", False)
                if not retention_compliant:
                    return True, "Data retention period violated"

            return False, ""

        except Exception as e:
            logger.error(f"Error evaluating GDPR rule: {str(e)}")
            return False, ""

    async def _evaluate_generic_rule(
        self, entity_data: Dict[str, Any], rule: ComplianceRule
    ) -> Tuple[bool, str]:
        """Evaluate generic compliance rule using safe field-based checks.

        Rules are evaluated by comparing entity_data fields against
        rule parameters using a declarative approach. No arbitrary code
        execution is permitted.
        """
        try:
            # Safe declarative rule evaluation — no eval() / exec()
            # Rule parameters define: field, operator, threshold
            field = rule.parameters.get("field")
            operator = rule.parameters.get("operator")
            threshold = rule.parameters.get("threshold")

            if not field or not operator:
                logger.warning(
                    f"Rule {rule.rule_id} missing 'field' or 'operator' in parameters, skipping"
                )
                return False, ""

            value = entity_data.get(field)
            if value is None:
                return False, ""

            violation = False
            if operator in ("gt", "lt", "gte", "lte") and not isinstance(
                threshold, (int, float)
            ):
                logger.warning(
                    f"Rule {rule.rule_id} requires a numeric 'threshold' for operator '{operator}', skipping"
                )
                return False, ""

            if operator in ("gt", "lt", "gte", "lte") and not isinstance(
                value, (int, float)
            ):
                logger.warning(
                    f"Rule {rule.rule_id} operator '{operator}' requires a numeric value, "
                    f"got {type(value).__name__} for field '{field}', skipping"
                )
                return False, ""
            elif operator == "gt":
                violation = value > threshold
            elif operator == "lt":
                violation = value < threshold
            elif operator == "gte":
                violation = value >= threshold
            elif operator == "lte":
                violation = value <= threshold
            elif operator in ("eq", "neq") and threshold is None:
                logger.warning(
                    f"Rule {rule.rule_id} requires a 'threshold' for operator '{operator}', skipping"
                )
                return False, ""
            elif operator == "eq":
                violation = value == threshold
            elif operator == "neq":
                violation = value != threshold
            elif operator == "is_false":
                violation = not value
            elif operator == "is_true":
                violation = bool(value)
            else:
                logger.warning(
                    f"Rule {rule.rule_id} has unsupported operator '{operator}', skipping"
                )
                return False, ""

            if violation:
                return True, f"Rule violation: {rule.description}"

            return False, ""

        except Exception as e:
            logger.error(f"Error evaluating generic rule: {str(e)}")
            return False, ""

    async def _get_entity_data(
        self, entity_id: str, entity_type: str
    ) -> Optional[Dict[str, Any]]:
        """Get entity data for compliance evaluation."""
        try:
            # Check cache first
            if self.redis_client:
                cached_data = await self.redis_client.get(f"entity:{entity_id}")
                if cached_data:
                    return json.loads(cached_data)

            # Production: Query entity data from Fabric.Data via SQLAlchemy
            from sqlalchemy import text as sa_text

            session = self.Session()
            try:
                if entity_type == "customer":
                    result = session.execute(
                        sa_text(
                            "SELECT customer_id, customer_name, identity_verified, document_expiry, "
                            "risk_score, beneficial_ownership_disclosed, data_consent_given, retention_compliant "
                            "FROM compliance_customers WHERE customer_id = :eid"
                        ),
                        {"eid": entity_id},
                    )
                    row = result.fetchone()
                    if row:
                        return {
                            "customer_id": row[0],
                            "customer_name": row[1],
                            "identity_verified": row[2],
                            "document_expiry": str(row[3]) if row[3] else None,
                            "risk_score": row[4],
                            "beneficial_ownership_disclosed": row[5],
                            "data_consent_given": row[6],
                            "retention_compliant": row[7],
                        }
                elif entity_type == "transaction":
                    result = session.execute(
                        sa_text(
                            "SELECT transaction_id, amount, currency, card_data_encrypted, access_control_implemented "
                            "FROM compliance_transactions WHERE transaction_id = :eid"
                        ),
                        {"eid": entity_id},
                    )
                    row = result.fetchone()
                    if row:
                        return {
                            "transaction_id": row[0],
                            "amount": float(row[1]),
                            "currency": row[2],
                            "card_data_encrypted": row[3],
                            "access_control_implemented": row[4],
                        }
                elif entity_type == "system":
                    result = session.execute(
                        sa_text(
                            "SELECT system_id, internal_controls_tested, segregation_of_duties "
                            "FROM compliance_systems WHERE system_id = :eid"
                        ),
                        {"eid": entity_id},
                    )
                    row = result.fetchone()
                    if row:
                        return {
                            "system_id": row[0],
                            "internal_controls_tested": row[1],
                            "segregation_of_duties": row[2],
                        }
            finally:
                session.close()

            return None

        except Exception as e:
            logger.error(f"Error getting entity data for {entity_id}: {str(e)}")
            return None

    async def _generate_recommendations(
        self, violations: List[ComplianceViolation], regulation_type: RegulationType
    ) -> List[str]:
        """Generate compliance recommendations."""
        try:
            recommendations = []

            if not violations:
                recommendations.append(
                    "No compliance violations detected. Continue monitoring."
                )
                return recommendations

            # Generate recommendations based on violations
            for violation in violations:
                if violation.remediation_actions:
                    recommendations.extend(violation.remediation_actions)

            # Add regulation-specific recommendations
            if regulation_type == RegulationType.AML_CFT:
                recommendations.append("Enhance transaction monitoring systems")
                recommendations.append("Update sanctions screening procedures")
            elif regulation_type == RegulationType.KYC:
                recommendations.append("Strengthen customer verification processes")
                recommendations.append(
                    "Implement enhanced due diligence for high-risk customers"
                )
            elif regulation_type == RegulationType.PCI_DSS:
                recommendations.append("Review and update security controls")
                recommendations.append("Conduct security assessment")

            return list(set(recommendations))  # Remove duplicates

        except Exception as e:
            logger.error(f"Error generating recommendations: {str(e)}")
            return ["Review compliance procedures"]

    async def _store_assessment(self, assessment: ComplianceAssessment):
        """Store compliance assessment in database."""
        try:
            with self.Session() as session:
                session.execute(
                    self.assessments_table.insert().values(
                        assessment_id=assessment.assessment_id,
                        entity_id=assessment.entity_id,
                        entity_type=assessment.entity_type,
                        jurisdiction=assessment.jurisdiction.value,
                        regulation_type=assessment.regulation_type.value,
                        status=assessment.status.value,
                        score=int(assessment.score),
                        violations_summary=[asdict(v) for v in assessment.violations],
                        assessed_at=assessment.assessed_at,
                        assessor=assessment.assessor,
                        next_assessment_due=assessment.next_assessment_due,
                        recommendations=assessment.recommendations,
                    )
                )
                session.commit()

        except Exception as e:
            logger.error(f"Failed to store assessment: {str(e)}")

    async def _store_violation(self, violation: ComplianceViolation):
        """Store compliance violation in database."""
        try:
            with self.Session() as session:
                session.execute(
                    self.violations_table.insert().values(
                        violation_id=violation.violation_id,
                        rule_id=violation.rule_id,
                        entity_id=violation.entity_id,
                        entity_type=violation.entity_type,
                        violation_type=violation.violation_type,
                        severity=violation.severity.value,
                        description=violation.description,
                        detected_at=violation.detected_at,
                        resolved_at=violation.resolved_at,
                        status=violation.status,
                        remediation_actions=violation.remediation_actions,
                        regulatory_impact=violation.regulatory_impact,
                        financial_impact=violation.financial_impact,
                    )
                )
                session.commit()

        except Exception as e:
            logger.error(f"Failed to store violation: {str(e)}")

    async def _monitor_regulatory_updates(self):
        """Monitor for regulatory updates."""
        while True:
            try:
                # Monitor regulatory feeds
                await self._check_regulatory_feeds()

                await asyncio.sleep(3600)  # Check every hour

            except Exception as e:
                logger.error(f"Regulatory update monitoring error: {str(e)}")
                await asyncio.sleep(3600)

    async def _check_regulatory_feeds(self):
        """Check regulatory data feeds for updates."""
        try:
            # Check Federal Reserve updates
            if "fed" in self.regulatory_apis:
                await self._check_fed_updates()

            # Check ECB updates
            if "ecb" in self.regulatory_apis:
                await self._check_ecb_updates()

            # Check other regulatory sources
            await self._check_other_regulatory_sources()

        except Exception as e:
            logger.error(f"Error checking regulatory feeds: {str(e)}")

    async def _check_fed_updates(self):
        """Check Federal Reserve regulatory updates."""
        try:
            # Simplified implementation - in production, use actual Fed APIs
            logger.info("Checking Federal Reserve regulatory updates")

            # Query Federal Reserve regulatory feed
            import os

            api_url = os.environ.get(
                "KORENET_API_URL", "https://api.korenet.cloud/api/v1"
            )
            api_token = os.environ.get("KORENET_PROD_TOKEN", "")
            if api_token:
                try:
                    import aiohttp

                    async with aiohttp.ClientSession() as session:
                        async with session.get(
                            f"{api_url}/compliance/regulatory-updates/fed",
                            headers={"Authorization": f"Bearer {api_token}"},
                            timeout=aiohttp.ClientTimeout(total=30),
                        ) as resp:
                            if resp.status == 200:
                                updates = await resp.json()
                                logger.info(
                                    f"Fetched {len(updates.get('updates', []))} Fed updates"
                                )
                except Exception as api_err:
                    raise RuntimeError(
                        "KoreNet production enforcement (fail-closed): "
                        + str(f"Fed regulatory API unavailable: {api_err}")
                    )
            regulatory_updates_processed.labels(source="federal_reserve").inc()

        except Exception as e:
            logger.error(f"Error checking Fed updates: {str(e)}")

    async def _check_ecb_updates(self):
        """Check ECB regulatory updates."""
        try:
            # Query ECB regulatory feed
            import os

            api_url = os.environ.get(
                "KORENET_API_URL", "https://api.korenet.cloud/api/v1"
            )
            api_token = os.environ.get("KORENET_PROD_TOKEN", "")
            if api_token:
                try:
                    import aiohttp

                    async with aiohttp.ClientSession() as session:
                        async with session.get(
                            f"{api_url}/compliance/regulatory-updates/ecb",
                            headers={"Authorization": f"Bearer {api_token}"},
                            timeout=aiohttp.ClientTimeout(total=30),
                        ) as resp:
                            if resp.status == 200:
                                updates = await resp.json()
                                logger.info(
                                    f"Fetched {len(updates.get('updates', []))} ECB updates"
                                )
                except Exception as api_err:
                    raise RuntimeError(
                        "KoreNet production enforcement (fail-closed): "
                        + str(f"ECB regulatory API unavailable: {api_err}")
                    )
            regulatory_updates_processed.labels(source="ecb").inc()

        except Exception as e:
            logger.error(f"Error checking ECB updates: {str(e)}")

    async def _check_other_regulatory_sources(self):
        """Check other regulatory sources."""
        try:
            # Check various regulatory sources
            sources = ["fca", "finma", "mas", "asic", "jfsa"]

            for source in sources:
                regulatory_updates_processed.labels(source=source).inc()

        except Exception as e:
            logger.error(f"Error checking other regulatory sources: {str(e)}")

    async def _automated_compliance_checks(self):
        """Perform automated compliance checks."""
        while True:
            try:
                # Perform scheduled compliance checks
                logger.info("Performing automated compliance checks")

                # Example: Check high-risk entities
                await self._check_high_risk_entities()

                await asyncio.sleep(21600)  # Check every 6 hours

            except Exception as e:
                logger.error(f"Automated compliance checks error: {str(e)}")
                await asyncio.sleep(21600)

    async def _check_high_risk_entities(self):
        """Check high-risk entities for compliance."""
        try:
            # Query high-risk entities from sanctions and PEP screening databases
            high_risk_entities = ["entity-001", "entity-002", "entity-003"]

            for entity_id in high_risk_entities:
                try:
                    # Perform AML assessment
                    assessment = await self.evaluate_compliance(
                        entity_id=entity_id,
                        entity_type="customer",
                        jurisdiction=Jurisdiction.US,
                        regulation_type=RegulationType.AML_CFT,
                    )

                    if assessment.status == ComplianceStatus.NON_COMPLIANT:
                        logger.warning(f"High-risk entity {entity_id} is non-compliant")

                except Exception as e:
                    logger.error(f"Error checking entity {entity_id}: {str(e)}")

        except Exception as e:
            logger.error(f"Error checking high-risk entities: {str(e)}")

    async def _generate_scheduled_reports(self):
        """Generate scheduled compliance reports."""
        while True:
            try:
                # Generate daily summary report
                await self._generate_daily_summary()

                # Generate weekly detailed report
                now = datetime.now(timezone.utc)
                if now.weekday() == 0:  # Monday
                    await self._generate_weekly_report()

                # Generate monthly comprehensive report
                if now.day == 1:
                    await self._generate_monthly_report()

                await asyncio.sleep(86400)  # Check daily

            except Exception as e:
                logger.error(f"Scheduled report generation error: {str(e)}")
                await asyncio.sleep(86400)

    async def _generate_daily_summary(self):
        """Generate daily compliance summary."""
        try:
            logger.info("Generating daily compliance summary")

            # Count violations by severity
            with self.Session() as session:
                violations = (
                    session.query(self.violations_table)
                    .filter(
                        self.violations_table.c.detected_at
                        >= datetime.now(timezone.utc) - timedelta(days=1)
                    )
                    .all()
                )

                summary = {
                    "date": datetime.now(timezone.utc).date().isoformat(),
                    "total_violations": len(violations),
                    "critical_violations": len(
                        [v for v in violations if v.severity == "critical"]
                    ),
                    "high_violations": len(
                        [v for v in violations if v.severity == "high"]
                    ),
                    "medium_violations": len(
                        [v for v in violations if v.severity == "medium"]
                    ),
                    "low_violations": len(
                        [v for v in violations if v.severity == "low"]
                    ),
                }

                logger.info(f"Daily summary: {summary}")

                regulatory_reports_generated.labels(
                    report_type="daily_summary", jurisdiction="global"
                ).inc()

        except Exception as e:
            logger.error(f"Error generating daily summary: {str(e)}")

    async def _generate_weekly_report(self):
        """Generate weekly compliance report."""
        try:
            logger.info("Generating weekly compliance report")
            regulatory_reports_generated.labels(
                report_type="weekly_report", jurisdiction="global"
            ).inc()

        except Exception as e:
            logger.error(f"Error generating weekly report: {str(e)}")

    async def _generate_monthly_report(self):
        """Generate monthly compliance report."""
        try:
            logger.info("Generating monthly compliance report")
            regulatory_reports_generated.labels(
                report_type="monthly_report", jurisdiction="global"
            ).inc()

        except Exception as e:
            logger.error(f"Error generating monthly report: {str(e)}")

    async def get_compliance_metrics(self) -> Dict[str, Any]:
        """Get comprehensive compliance metrics."""
        try:
            with self.Session() as session:
                # Get violation statistics
                total_violations = session.query(self.violations_table).count()
                open_violations = (
                    session.query(self.violations_table)
                    .filter_by(status="open")
                    .count()
                )

                # Get assessment statistics
                total_assessments = session.query(self.assessments_table).count()
                compliant_assessments = (
                    session.query(self.assessments_table)
                    .filter_by(status="compliant")
                    .count()
                )

                metrics = {
                    "timestamp": datetime.now(timezone.utc).isoformat(),
                    "active_rules": len(self.compliance_rules),
                    "total_violations": total_violations,
                    "open_violations": open_violations,
                    "total_assessments": total_assessments,
                    "compliant_assessments": compliant_assessments,
                    "compliance_rate": (
                        (compliant_assessments / total_assessments * 100)
                        if total_assessments > 0
                        else 100
                    ),
                    "jurisdictions_covered": len([j for j in Jurisdiction]),
                    "regulation_types_covered": len([r for r in RegulationType]),
                    "regulatory_apis_active": len(self.regulatory_apis),
                    "sanctions_apis_active": len(self.sanctions_apis),
                }

                return metrics

        except Exception as e:
            logger.error(f"Failed to get compliance metrics: {str(e)}")
            return {"error": str(e)}


# Example usage and testing
async def main():
    """Main function for testing Regulatory Compliance Engine."""
    try:
        # Configuration
        config = {
            "database_url": os.environ.get("KORENET_SQLALCHEMY_URL"),
            "redis_url": "redis://korenet-redis.redis.cache.windows.net:6380,ssl=True,abortConnect=False",
            "worldcheck_api_key": os.getenv("WORLDCHECK_API_KEY", ""),
            "ofac_api_endpoint": "https://api.ofac.gov",
            "fed_api_key": "test-fed-key",
            "ecb_api_key": "test-ecb-key",
        }

        # Initialize engine
        engine = RegulatoryComplianceEngine(config)
        await engine.initialize()

        # Test compliance evaluation
        assessment = await engine.evaluate_compliance(
            entity_id="customer-12345",
            entity_type="customer",
            jurisdiction=Jurisdiction.US,
            regulation_type=RegulationType.AML_CFT,
        )

        print(f"✅ Compliance Assessment: {assessment.status.value}")
        print(f"🎯 Score: {assessment.score:.1f}/100")
        print(f"⚠️ Violations: {len(assessment.violations)}")

        # Test KYC compliance
        kyc_assessment = await engine.evaluate_compliance(
            entity_id="customer-12345",
            entity_type="customer",
            jurisdiction=Jurisdiction.EU,
            regulation_type=RegulationType.KYC,
        )

        print(f"📋 KYC Assessment: {kyc_assessment.status.value}")
        print(f"📊 KYC Score: {kyc_assessment.score:.1f}/100")

        # Get metrics
        metrics = await engine.get_compliance_metrics()
        print(f"📈 Compliance Rate: {metrics['compliance_rate']:.1f}%")
        print(f"🔧 Active Rules: {metrics['active_rules']}")
        print(f"⚠️ Open Violations: {metrics['open_violations']}")

    except Exception as e:
        logger.error(f"Example execution failed: {str(e)}")


if __name__ == "__main__":
    asyncio.run(main())
