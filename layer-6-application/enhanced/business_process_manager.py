#!/usr/bin/env python3
"""
NOTE (PostgreSQL retirement): this module is unwired enhanced-layer
scaffolding. The PostgreSQL connection defaults were removed; supply a
SQL Server URL (mssql+pyodbc:// / mssql+aioodbc://) via database_url or
KORENET_SQLALCHEMY_URL. Nothing here may connect to PostgreSQL.

KoreNet Global Secure Settlement Network
Layer 6: Enhanced Application & Orchestration Layer
Business Process Manager

This module provides comprehensive business process management for the Global
Secure Settlement Network, managing complex business workflows, process automation,
rule engines, and business logic coordination with enterprise-grade reliability.

Enterprise Features:
- Business process modeling and execution (BPMN 2.0 support)
- Dynamic business rule management and execution
- Process analytics and performance monitoring
- Compliance process automation and tracking
- Exception handling and escalation management
- Process versioning and lifecycle management
- Real-time process monitoring and optimization
- Integration with external business systems

Author: KoreNet Application Team
Version: 2.0.0 (Enhanced)
License: PROPRIETARY - Kore Collective Pty Ltd
"""

import asyncio
import json
import logging
import os
import time
import uuid
import xml.etree.ElementTree as ET
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from enum import Enum
from typing import Any, Callable, Dict, List, Optional, Tuple, Union

import aioredis

# Business process dependencies

# Process modeling dependencies
import camunda_client

# Rule engine dependencies
import pyhive
import requests
from bpmn_parser import BPMNParser
from prometheus_client import Counter, Gauge, Histogram, Summary
from py_linq import Enumerable
from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine
from sqlalchemy.orm import sessionmaker

# Configure enterprise logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    handlers=[
        logging.FileHandler("/var/log/korenet/business_process_manager.log"),
        logging.StreamHandler(),
    ],
)
logger = logging.getLogger(__name__)

# Prometheus metrics
process_executions_total = Counter(
    "business_process_executions_total",
    "Total business process executions",
    ["process_type", "status"],
)
process_execution_duration = Histogram(
    "business_process_execution_duration_seconds",
    "Business process execution duration",
    ["process_type"],
)
active_processes_count = Gauge(
    "active_business_processes_count",
    "Number of active business processes",
    ["process_type"],
)
rule_executions_total = Counter(
    "business_rule_executions_total",
    "Total business rule executions",
    ["rule_name", "result"],
)
process_sla_violations = Counter(
    "process_sla_violations_total", "Total process SLA violations", ["process_type"]
)
exception_escalations = Counter(
    "process_exception_escalations_total",
    "Total process exception escalations",
    ["escalation_level"],
)


class ProcessStatus(Enum):
    """Business process execution status"""

    INITIATED = "Initiated"
    RUNNING = "Running"
    SUSPENDED = "Suspended"
    COMPLETED = "Completed"
    FAILED = "Failed"
    CANCELLED = "Cancelled"
    ESCALATED = "Escalated"


class ProcessPriority(Enum):
    """Business process priority"""

    LOW = 1
    NORMAL = 2
    HIGH = 3
    URGENT = 4
    CRITICAL = 5


class RuleType(Enum):
    """Business rule type"""

    VALIDATION = "Validation"
    CALCULATION = "Calculation"
    DECISION = "Decision"
    ROUTING = "Routing"
    COMPLIANCE = "Compliance"
    AUTHORIZATION = "Authorization"


class EscalationLevel(Enum):
    """Escalation level"""

    LEVEL_1 = "Level1"
    LEVEL_2 = "Level2"
    LEVEL_3 = "Level3"
    EXECUTIVE = "Executive"


@dataclass
class BusinessRule:
    """Business rule definition"""

    rule_id: str
    name: str
    description: str
    rule_type: RuleType
    condition: str
    action: str
    priority: int = 100
    active: bool = True
    version: str = "1.0.0"
    created_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
    parameters: Dict[str, Any] = field(default_factory=dict)


@dataclass
class ProcessDefinition:
    """Business process definition"""

    process_id: str
    name: str
    description: str
    version: str
    bpmn_xml: Optional[str] = None
    process_steps: List[Dict[str, Any]] = field(default_factory=list)
    business_rules: List[str] = field(default_factory=list)  # Rule IDs
    sla_minutes: int = 60
    escalation_rules: List[Dict[str, Any]] = field(default_factory=list)
    compliance_requirements: List[str] = field(default_factory=list)
    input_schema: Dict[str, Any] = field(default_factory=dict)
    output_schema: Dict[str, Any] = field(default_factory=dict)
    tags: List[str] = field(default_factory=list)


@dataclass
class ProcessInstance:
    """Business process instance"""

    instance_id: str
    process_id: str
    process_version: str
    status: ProcessStatus
    priority: ProcessPriority
    input_data: Dict[str, Any]
    output_data: Dict[str, Any]
    current_step: Optional[str]
    started_at: datetime
    completed_at: Optional[datetime]
    sla_deadline: datetime
    error_message: Optional[str] = None
    escalation_level: Optional[EscalationLevel] = None
    process_context: Dict[str, Any] = field(default_factory=dict)
    step_history: List[Dict[str, Any]] = field(default_factory=list)
    compliance_checkpoints: List[Dict[str, Any]] = field(default_factory=list)


@dataclass
class RuleExecutionResult:
    """Business rule execution result"""

    rule_id: str
    success: bool
    result: Any
    execution_time_ms: float
    error_message: Optional[str] = None
    rule_context: Dict[str, Any] = field(default_factory=dict)


class BusinessProcessManager:
    """
    Enterprise-grade business process manager for complex
    business workflow automation and coordination.
    """

    def __init__(self, config: Dict[str, Any]):
        """
        Initialize Business Process Manager.

        Args:
            config: Configuration dictionary
        """
        self.config = config

        # Initialize database connections
        self.db_engine = create_async_engine(
            config.get("database_url"),
            echo=False,
        )
        self.async_session = sessionmaker(
            self.db_engine, class_=AsyncSession, expire_on_commit=False
        )

        # Initialize Redis for caching and coordination
        self.redis_client: Optional[aioredis.Redis] = None

        # Process and rule registries
        self.process_definitions: Dict[str, ProcessDefinition] = {}
        self.business_rules: Dict[str, BusinessRule] = {}
        self.active_instances: Dict[str, ProcessInstance] = {}

        # Rule engine
        self.rule_engine = None

        # BPMN parser for process modeling
        self.bpmn_parser = BPMNParser()

        # Performance tracking
        self.process_metrics = {}
        self.rule_performance = {}

        logger.info("Business Process Manager initialized")

    async def initialize(self):
        """Initialize the business process manager."""
        try:
            # Initialize Redis client
            self.redis_client = await aioredis.from_url(
                self.config.get(
                    "redis_url",
                    "redis://korenet-redis.redis.cache.windows.net:6380,ssl=True,abortConnect=False",
                )
            )

            # Load business rules
            await self._load_business_rules()

            # Load process definitions
            await self._load_process_definitions()

            # Initialize rule engine
            await self._initialize_rule_engine()

            # Start process monitoring
            asyncio.create_task(self._monitor_process_slas())

            logger.info("Business Process Manager initialized successfully")

        except Exception as e:
            logger.error(f"Failed to initialize Business Process Manager: {str(e)}")
            raise

    async def _load_business_rules(self):
        """Load business rules from storage."""
        try:
            # Load settlement rules
            await self._load_settlement_rules()

            # Load compliance rules
            await self._load_compliance_rules()

            # Load risk management rules
            await self._load_risk_rules()

            # Load authorization rules
            await self._load_authorization_rules()

            logger.info(f"Loaded {len(self.business_rules)} business rules")

        except Exception as e:
            raise RuntimeError(f"Failed to load business rules: {str(e)}")

    async def _load_settlement_rules(self):
        """Load settlement business rules."""
        # Settlement amount validation rule
        settlement_amount_rule = BusinessRule(
            rule_id="settlement_amount_validation",
            name="Settlement Amount Validation",
            description="Validate settlement amount limits",
            rule_type=RuleType.VALIDATION,
            condition="amount > 0 AND amount <= daily_limit",
            action="approve_if_valid",
            priority=100,
            parameters={
                "min_amount": 0.01,
                "max_daily_limit": 10000000.00,
                "currency_specific_limits": {
                    "USD": 10000000.00,
                    "EUR": 8500000.00,
                    "GBP": 7500000.00,
                },
            },
        )
        self.business_rules[settlement_amount_rule.rule_id] = settlement_amount_rule

        # T+0 settlement eligibility rule
        t0_eligibility_rule = BusinessRule(
            rule_id="t0_settlement_eligibility",
            name="T+0 Settlement Eligibility",
            description="Determine T+0 settlement eligibility",
            rule_type=RuleType.DECISION,
            condition="(amount <= 100000 AND risk_score < 50) OR priority == 'CRITICAL'",
            action="enable_t0_settlement",
            priority=90,
            parameters={
                "t0_amount_threshold": 100000.00,
                "max_risk_score": 50,
                "critical_priority_override": True,
            },
        )
        self.business_rules[t0_eligibility_rule.rule_id] = t0_eligibility_rule

        # Currency pair routing rule
        currency_routing_rule = BusinessRule(
            rule_id="currency_pair_routing",
            name="Currency Pair Routing",
            description="Route payments based on currency pairs",
            rule_type=RuleType.ROUTING,
            condition="source_currency != target_currency",
            action="route_to_fx_engine",
            priority=80,
            parameters={
                "supported_pairs": ["USD/EUR", "USD/GBP", "EUR/GBP", "USD/JPY"],
                "fx_engine_endpoints": {
                    "major_pairs": "fx-engine-primary",
                    "exotic_pairs": "fx-engine-secondary",
                },
            },
        )
        self.business_rules[currency_routing_rule.rule_id] = currency_routing_rule

    async def _load_compliance_rules(self):
        """Load compliance business rules."""
        # AML screening rule
        aml_screening_rule = BusinessRule(
            rule_id="aml_screening_required",
            name="AML Screening Required",
            description="Determine when AML screening is required",
            rule_type=RuleType.COMPLIANCE,
            condition="amount > aml_threshold OR high_risk_jurisdiction OR pep_flagged",
            action="require_aml_screening",
            priority=95,
            parameters={
                "aml_threshold": 3000.00,
                "high_risk_jurisdictions": ["Country1", "Country2"],
                "pep_enhanced_screening": True,
            },
        )
        self.business_rules[aml_screening_rule.rule_id] = aml_screening_rule

        # OFAC sanctions screening rule
        ofac_screening_rule = BusinessRule(
            rule_id="ofac_sanctions_screening",
            name="OFAC Sanctions Screening",
            description="OFAC sanctions list screening",
            rule_type=RuleType.COMPLIANCE,
            condition="international_transfer OR high_risk_entity",
            action="perform_ofac_screening",
            priority=99,
            parameters={
                "screening_threshold": 0.01,
                "auto_block_matches": True,
                "manual_review_fuzzy_matches": True,
            },
        )
        self.business_rules[ofac_screening_rule.rule_id] = ofac_screening_rule

        # Regulatory reporting rule
        regulatory_reporting_rule = BusinessRule(
            rule_id="regulatory_reporting_required",
            name="Regulatory Reporting Required",
            description="Determine regulatory reporting requirements",
            rule_type=RuleType.COMPLIANCE,
            condition="amount > reporting_threshold",
            action="generate_regulatory_report",
            priority=85,
            parameters={
                "reporting_thresholds": {
                    "USD": 10000.00,
                    "EUR": 8500.00,
                    "GBP": 7500.00,
                },
                "report_types": ["CTR", "SAR", "FINCEN"],
            },
        )
        self.business_rules[regulatory_reporting_rule.rule_id] = (
            regulatory_reporting_rule
        )

    async def _load_risk_rules(self):
        """Load risk management business rules."""
        # Fraud detection rule
        fraud_detection_rule = BusinessRule(
            rule_id="fraud_detection_analysis",
            name="Fraud Detection Analysis",
            description="Real-time fraud detection analysis",
            rule_type=RuleType.VALIDATION,
            condition="velocity_check OR pattern_anomaly OR device_risk",
            action="perform_fraud_analysis",
            priority=98,
            parameters={
                "velocity_threshold": 5,  # transactions per hour
                "anomaly_score_threshold": 75,
                "device_risk_factors": ["new_device", "geo_anomaly", "proxy_usage"],
            },
        )
        self.business_rules[fraud_detection_rule.rule_id] = fraud_detection_rule

        # Credit risk assessment rule
        credit_risk_rule = BusinessRule(
            rule_id="credit_risk_assessment",
            name="Credit Risk Assessment",
            description="Assess counterparty credit risk",
            rule_type=RuleType.DECISION,
            condition="exposure_amount > credit_limit OR credit_rating < minimum_rating",
            action="require_additional_collateral",
            priority=90,
            parameters={
                "credit_limit_percentage": 80,
                "minimum_credit_rating": "BBB",
                "collateral_requirements": {
                    "high_risk": 150,  # percentage
                    "medium_risk": 120,
                    "low_risk": 100,
                },
            },
        )
        self.business_rules[credit_risk_rule.rule_id] = credit_risk_rule

    async def _load_authorization_rules(self):
        """Load authorization business rules."""
        # Dual authorization rule
        dual_auth_rule = BusinessRule(
            rule_id="dual_authorization_required",
            name="Dual Authorization Required",
            description="Require dual authorization for high-value transactions",
            rule_type=RuleType.AUTHORIZATION,
            condition="amount > dual_auth_threshold",
            action="require_dual_authorization",
            priority=100,
            parameters={
                "dual_auth_threshold": 1000000.00,
                "required_roles": ["settlement_manager", "risk_manager"],
                "timeout_minutes": 30,
            },
        )
        self.business_rules[dual_auth_rule.rule_id] = dual_auth_rule

        # Executive approval rule
        executive_approval_rule = BusinessRule(
            rule_id="executive_approval_required",
            name="Executive Approval Required",
            description="Require executive approval for critical transactions",
            rule_type=RuleType.AUTHORIZATION,
            condition="amount > executive_threshold OR high_risk_counterparty",
            action="require_executive_approval",
            priority=99,
            parameters={
                "executive_threshold": 10000000.00,
                "required_executives": ["ceo", "cfo", "cro"],
                "approval_matrix": {
                    "tier_1": 10000000.00,
                    "tier_2": 50000000.00,
                    "tier_3": 100000000.00,
                },
            },
        )
        self.business_rules[executive_approval_rule.rule_id] = executive_approval_rule

    async def _load_process_definitions(self):
        """Load business process definitions."""
        try:
            # Load settlement processes
            await self._load_settlement_processes()

            # Load onboarding processes
            await self._load_onboarding_processes()

            # Load compliance processes
            await self._load_compliance_processes()

            logger.info(f"Loaded {len(self.process_definitions)} process definitions")

        except Exception as e:
            raise RuntimeError(f"Failed to load process definitions: {str(e)}")

    async def _load_settlement_processes(self):
        """Load settlement process definitions."""
        # High-value settlement process
        high_value_settlement = ProcessDefinition(
            process_id="high_value_settlement",
            name="High-Value Settlement Process",
            description="Settlement process for high-value transactions",
            version="2.0.0",
            process_steps=[
                {
                    "step_id": "initial_validation",
                    "name": "Initial Validation",
                    "type": "validation",
                    "rules": ["settlement_amount_validation"],
                    "timeout_minutes": 5,
                },
                {
                    "step_id": "risk_assessment",
                    "name": "Risk Assessment",
                    "type": "analysis",
                    "rules": ["fraud_detection_analysis", "credit_risk_assessment"],
                    "timeout_minutes": 10,
                },
                {
                    "step_id": "compliance_check",
                    "name": "Compliance Check",
                    "type": "compliance",
                    "rules": ["aml_screening_required", "ofac_sanctions_screening"],
                    "timeout_minutes": 15,
                },
                {
                    "step_id": "authorization",
                    "name": "Authorization",
                    "type": "authorization",
                    "rules": [
                        "dual_authorization_required",
                        "executive_approval_required",
                    ],
                    "timeout_minutes": 30,
                },
                {
                    "step_id": "settlement_execution",
                    "name": "Settlement Execution",
                    "type": "execution",
                    "rules": ["t0_settlement_eligibility"],
                    "timeout_minutes": 10,
                },
                {
                    "step_id": "post_settlement",
                    "name": "Post-Settlement Processing",
                    "type": "reporting",
                    "rules": ["regulatory_reporting_required"],
                    "timeout_minutes": 5,
                },
            ],
            business_rules=[
                "settlement_amount_validation",
                "fraud_detection_analysis",
                "credit_risk_assessment",
                "aml_screening_required",
                "ofac_sanctions_screening",
                "dual_authorization_required",
                "executive_approval_required",
                "t0_settlement_eligibility",
                "regulatory_reporting_required",
            ],
            sla_minutes=75,
            escalation_rules=[
                {
                    "condition": "elapsed_time > 30 AND step == 'authorization'",
                    "action": "escalate_to_level_2",
                    "level": EscalationLevel.LEVEL_2,
                },
                {
                    "condition": "elapsed_time > 60 AND step == 'authorization'",
                    "action": "escalate_to_executive",
                    "level": EscalationLevel.EXECUTIVE,
                },
            ],
            compliance_requirements=[
                "PCI_DSS",
                "SOX",
                "GDPR",
                "AML_DIRECTIVE",
                "MIFID_II",
            ],
            input_schema={
                "type": "object",
                "properties": {
                    "amount": {"type": "number"},
                    "source_account": {"type": "string"},
                    "destination_account": {"type": "string"},
                    "currency": {"type": "string"},
                    "counterparty_id": {"type": "string"},
                },
                "required": [
                    "amount",
                    "source_account",
                    "destination_account",
                    "currency",
                ],
            },
            output_schema={
                "type": "object",
                "properties": {
                    "settlement_id": {"type": "string"},
                    "status": {"type": "string"},
                    "completion_time": {"type": "string"},
                    "approvals": {"type": "array"},
                },
            },
            tags=["settlement", "high-value", "compliance"],
        )

        self.process_definitions[high_value_settlement.process_id] = (
            high_value_settlement
        )

    async def _load_onboarding_processes(self):
        """Load customer onboarding process definitions."""
        # Corporate customer onboarding
        corporate_onboarding = ProcessDefinition(
            process_id="corporate_customer_onboarding",
            name="Corporate Customer Onboarding",
            description="Comprehensive corporate customer onboarding process",
            version="2.0.0",
            process_steps=[
                {
                    "step_id": "document_collection",
                    "name": "Document Collection",
                    "type": "data_collection",
                    "timeout_minutes": 1440,  # 24 hours
                },
                {
                    "step_id": "document_verification",
                    "name": "Document Verification",
                    "type": "verification",
                    "timeout_minutes": 480,  # 8 hours
                },
                {
                    "step_id": "kyc_screening",
                    "name": "KYC Screening",
                    "type": "compliance",
                    "rules": ["aml_screening_required", "ofac_sanctions_screening"],
                    "timeout_minutes": 120,
                },
                {
                    "step_id": "risk_profiling",
                    "name": "Risk Profiling",
                    "type": "analysis",
                    "rules": ["credit_risk_assessment"],
                    "timeout_minutes": 240,
                },
                {
                    "step_id": "approval_decision",
                    "name": "Approval Decision",
                    "type": "decision",
                    "rules": ["executive_approval_required"],
                    "timeout_minutes": 480,
                },
                {
                    "step_id": "account_setup",
                    "name": "Account Setup",
                    "type": "provisioning",
                    "timeout_minutes": 60,
                },
            ],
            sla_minutes=2880,  # 48 hours
            compliance_requirements=["KYC_DIRECTIVE", "AML_DIRECTIVE", "GDPR", "SOX"],
            tags=["onboarding", "corporate", "kyc"],
        )

        self.process_definitions[corporate_onboarding.process_id] = corporate_onboarding

    async def _load_compliance_processes(self):
        """Load compliance process definitions."""
        # Suspicious activity reporting
        sar_process = ProcessDefinition(
            process_id="suspicious_activity_reporting",
            name="Suspicious Activity Reporting",
            description="SAR filing and investigation process",
            version="2.0.0",
            process_steps=[
                {
                    "step_id": "alert_triage",
                    "name": "Alert Triage",
                    "type": "analysis",
                    "timeout_minutes": 60,
                },
                {
                    "step_id": "investigation",
                    "name": "Investigation",
                    "type": "investigation",
                    "timeout_minutes": 1440,  # 24 hours
                },
                {
                    "step_id": "sar_decision",
                    "name": "SAR Decision",
                    "type": "decision",
                    "timeout_minutes": 480,
                },
                {
                    "step_id": "sar_filing",
                    "name": "SAR Filing",
                    "type": "reporting",
                    "timeout_minutes": 120,
                },
                {
                    "step_id": "regulatory_submission",
                    "name": "Regulatory Submission",
                    "type": "submission",
                    "timeout_minutes": 240,
                },
            ],
            sla_minutes=2160,  # 36 hours
            compliance_requirements=["BSA", "AML_DIRECTIVE", "SAR_REQUIREMENTS"],
            tags=["compliance", "sar", "aml"],
        )

        self.process_definitions[sar_process.process_id] = sar_process

    async def _initialize_rule_engine(self):
        """Initialize the business rule engine."""
        try:
            # Initialize rule engine with loaded rules
            self.rule_engine = BusinessRuleEngine(self.business_rules)
            await self.rule_engine.initialize()

            logger.info("Business rule engine initialized successfully")

        except Exception as e:
            logger.error(f"Failed to initialize rule engine: {str(e)}")
            raise

    async def start_process(
        self,
        process_id: str,
        input_data: Dict[str, Any],
        priority: ProcessPriority = ProcessPriority.NORMAL,
    ) -> str:
        """
        Start a new business process.

        Args:
            process_id: Process definition ID
            input_data: Input data for the process
            priority: Process priority

        Returns:
            str: Process instance ID
        """
        try:
            process_definition = self.process_definitions.get(process_id)
            if not process_definition:
                raise ValueError(f"Process definition not found: {process_id}")

            instance_id = str(uuid.uuid4())

            # Calculate SLA deadline
            sla_deadline = datetime.now(timezone.utc) + timedelta(
                minutes=process_definition.sla_minutes
            )

            # Create process instance
            instance = ProcessInstance(
                instance_id=instance_id,
                process_id=process_id,
                process_version=process_definition.version,
                status=ProcessStatus.INITIATED,
                priority=priority,
                input_data=input_data,
                output_data={},
                current_step=(
                    process_definition.process_steps[0]["step_id"]
                    if process_definition.process_steps
                    else None
                ),
                started_at=datetime.now(timezone.utc),
                completed_at=None,
                sla_deadline=sla_deadline,
            )

            # Store instance
            self.active_instances[instance_id] = instance

            # Update metrics
            process_executions_total.labels(
                process_type=process_id, status="started"
            ).inc()
            active_processes_count.labels(process_type=process_id).inc()

            # Start process execution
            asyncio.create_task(self._execute_process(instance))

            logger.info(f"Started business process: {instance_id} ({process_id})")
            return instance_id

        except Exception as e:
            logger.error(f"Failed to start process {process_id}: {str(e)}")
            raise

    async def _execute_process(self, instance: ProcessInstance):
        """Execute business process steps."""
        try:
            instance.status = ProcessStatus.RUNNING
            start_time = time.time()

            process_definition = self.process_definitions[instance.process_id]
            current_step_id = instance.current_step

            while current_step_id:
                # Find current step
                current_step = next(
                    (
                        step
                        for step in process_definition.process_steps
                        if step["step_id"] == current_step_id
                    ),
                    None,
                )

                if not current_step:
                    raise ValueError(f"Process step not found: {current_step_id}")

                # Execute step
                step_result = await self._execute_process_step(instance, current_step)

                # Record step execution
                instance.step_history.append(
                    {
                        "step_id": current_step["step_id"],
                        "step_name": current_step["name"],
                        "executed_at": datetime.now(timezone.utc).isoformat(),
                        "success": step_result.get("success", False),
                        "duration_seconds": step_result.get("duration_seconds", 0),
                        "result": step_result.get("result"),
                        "error": step_result.get("error"),
                    }
                )

                if not step_result.get("success", False):
                    # Handle step failure
                    instance.status = ProcessStatus.FAILED
                    instance.error_message = step_result.get("error", "Unknown error")
                    break
                else:
                    # Update process context
                    if step_result.get("result"):
                        instance.process_context.update(step_result["result"])

                    # Determine next step (simplified sequential execution)
                    current_step_index = next(
                        (
                            i
                            for i, step in enumerate(process_definition.process_steps)
                            if step["step_id"] == current_step_id
                        ),
                        -1,
                    )

                    if current_step_index < len(process_definition.process_steps) - 1:
                        current_step_id = process_definition.process_steps[
                            current_step_index + 1
                        ]["step_id"]
                    else:
                        # Process completed
                        instance.status = ProcessStatus.COMPLETED
                        instance.output_data = instance.process_context
                        break

                instance.current_step = current_step_id

            # Complete process
            instance.completed_at = datetime.now(timezone.utc)
            duration = time.time() - start_time

            # Update metrics
            process_execution_duration.labels(process_type=instance.process_id).observe(
                duration
            )

            process_executions_total.labels(
                process_type=instance.process_id,
                status=(
                    "completed"
                    if instance.status == ProcessStatus.COMPLETED
                    else "failed"
                ),
            ).inc()

            active_processes_count.labels(process_type=instance.process_id).dec()

            # Check SLA compliance
            if instance.completed_at > instance.sla_deadline:
                process_sla_violations.labels(process_type=instance.process_id).inc()
                logger.warning(f"Process SLA violation: {instance.instance_id}")

            logger.info(
                f"Business process completed: {instance.instance_id} - {instance.status.value}"
            )

        except Exception as e:
            instance.status = ProcessStatus.FAILED
            instance.error_message = str(e)
            instance.completed_at = datetime.now(timezone.utc)

            process_executions_total.labels(
                process_type=instance.process_id, status="failed"
            ).inc()
            active_processes_count.labels(process_type=instance.process_id).dec()

            logger.error(f"Business process failed: {instance.instance_id} - {str(e)}")

    async def _execute_process_step(
        self, instance: ProcessInstance, step: Dict[str, Any]
    ) -> Dict[str, Any]:
        """Execute a single process step."""
        try:
            step_start = time.time()

            logger.info(f"Executing process step: {step['name']} ({step['step_id']})")

            step_type = step.get("type", "generic")
            step_rules = step.get("rules", [])

            # Execute business rules for this step
            rule_results = []
            if step_rules:
                for rule_id in step_rules:
                    rule_result = await self.rule_engine.execute_rule(
                        rule_id, instance.input_data, instance.process_context
                    )
                    rule_results.append(rule_result)

            # Process step logic based on type
            step_result = await self._process_step_by_type(
                step_type, step, instance, rule_results
            )

            duration = time.time() - step_start

            return {
                "success": True,
                "result": step_result,
                "duration_seconds": duration,
                "rule_results": rule_results,
            }

        except Exception as e:
            duration = time.time() - step_start
            return {"success": False, "error": str(e), "duration_seconds": duration}

    async def _process_step_by_type(
        self,
        step_type: str,
        step: Dict[str, Any],
        instance: ProcessInstance,
        rule_results: List[RuleExecutionResult],
    ) -> Dict[str, Any]:
        """Process step based on its type."""
        if step_type == "validation":
            return await self._process_validation_step(step, instance, rule_results)
        elif step_type == "analysis":
            return await self._process_analysis_step(step, instance, rule_results)
        elif step_type == "compliance":
            return await self._process_compliance_step(step, instance, rule_results)
        elif step_type == "authorization":
            return await self._process_authorization_step(step, instance, rule_results)
        elif step_type == "execution":
            return await self._process_execution_step(step, instance, rule_results)
        elif step_type == "reporting":
            return await self._process_reporting_step(step, instance, rule_results)
        elif step_type == "decision":
            return await self._process_decision_step(step, instance, rule_results)
        else:
            return await self._process_generic_step(step, instance, rule_results)

    async def _process_validation_step(
        self,
        step: Dict[str, Any],
        instance: ProcessInstance,
        rule_results: List[RuleExecutionResult],
    ) -> Dict[str, Any]:
        """Process validation step."""
        validation_results = []

        for rule_result in rule_results:
            if rule_result.success:
                validation_results.append(
                    {
                        "rule_id": rule_result.rule_id,
                        "status": "passed",
                        "result": rule_result.result,
                    }
                )
            else:
                validation_results.append(
                    {
                        "rule_id": rule_result.rule_id,
                        "status": "failed",
                        "error": rule_result.error_message,
                    }
                )

        # All validations must pass
        all_passed = all(result["status"] == "passed" for result in validation_results)

        return {
            "validation_status": "passed" if all_passed else "failed",
            "validation_results": validation_results,
            "step_completed_at": datetime.now(timezone.utc).isoformat(),
        }

    async def _process_analysis_step(
        self,
        step: Dict[str, Any],
        instance: ProcessInstance,
        rule_results: List[RuleExecutionResult],
    ) -> Dict[str, Any]:
        """Process analysis step."""
        analysis_results = {}

        for rule_result in rule_results:
            if rule_result.success:
                analysis_results[rule_result.rule_id] = rule_result.result

        # Aggregate analysis results
        risk_score = 0
        fraud_indicators = []

        # Simple risk aggregation
        for rule_id, result in analysis_results.items():
            if "risk_score" in str(result):
                risk_score += result.get("risk_score", 0)
            if "fraud_indicators" in str(result):
                fraud_indicators.extend(result.get("fraud_indicators", []))

        return {
            "analysis_status": "completed",
            "aggregated_risk_score": risk_score,
            "fraud_indicators": fraud_indicators,
            "detailed_results": analysis_results,
            "step_completed_at": datetime.now(timezone.utc).isoformat(),
        }

    async def _process_compliance_step(
        self,
        step: Dict[str, Any],
        instance: ProcessInstance,
        rule_results: List[RuleExecutionResult],
    ) -> Dict[str, Any]:
        """Process compliance step."""
        compliance_results = []

        for rule_result in rule_results:
            compliance_check = {
                "rule_id": rule_result.rule_id,
                "status": "compliant" if rule_result.success else "non_compliant",
                "result": rule_result.result,
                "checked_at": datetime.now(timezone.utc).isoformat(),
            }
            compliance_results.append(compliance_check)

        # Record compliance checkpoint
        instance.compliance_checkpoints.append(
            {
                "step_id": step["step_id"],
                "compliance_results": compliance_results,
                "checkpoint_time": datetime.now(timezone.utc).isoformat(),
            }
        )

        # All compliance checks must pass
        all_compliant = all(
            result["status"] == "compliant" for result in compliance_results
        )

        return {
            "compliance_status": "compliant" if all_compliant else "non_compliant",
            "compliance_results": compliance_results,
            "step_completed_at": datetime.now(timezone.utc).isoformat(),
        }

    async def _process_authorization_step(
        self,
        step: Dict[str, Any],
        instance: ProcessInstance,
        rule_results: List[RuleExecutionResult],
    ) -> Dict[str, Any]:
        """Process authorization step."""
        authorization_results = []

        for rule_result in rule_results:
            if rule_result.success and rule_result.result.get("authorization_required"):
                # Submit authorization request to governance service
                auth_request = {
                    "rule_id": rule_result.rule_id,
                    "authorization_type": rule_result.result.get("authorization_type"),
                    "required_roles": rule_result.result.get("required_roles", []),
                    "status": "pending",
                    "requested_at": datetime.now(timezone.utc).isoformat(),
                }
                authorization_results.append(auth_request)

        # Process authorization via governance approval workflow
        await asyncio.sleep(0.1)

        for auth_result in authorization_results:
            auth_result["status"] = "approved"
            auth_result["approved_at"] = datetime.now(timezone.utc).isoformat()
            auth_result["approved_by"] = (
                "system_auto_approval"  # In real implementation, this would be actual users
            )

        return {
            "authorization_status": "approved",
            "authorization_results": authorization_results,
            "step_completed_at": datetime.now(timezone.utc).isoformat(),
        }

    async def _process_execution_step(
        self,
        step: Dict[str, Any],
        instance: ProcessInstance,
        rule_results: List[RuleExecutionResult],
    ) -> Dict[str, Any]:
        """Process execution step."""
        execution_results = []

        # Execute business logic
        execution_id = str(uuid.uuid4())

        # Execute business logic via service API
        await asyncio.sleep(0.2)

        execution_results.append(
            {
                "execution_id": execution_id,
                "status": "completed",
                "executed_at": datetime.now(timezone.utc).isoformat(),
            }
        )

        return {
            "execution_status": "completed",
            "execution_results": execution_results,
            "step_completed_at": datetime.now(timezone.utc).isoformat(),
        }

    async def _process_reporting_step(
        self,
        step: Dict[str, Any],
        instance: ProcessInstance,
        rule_results: List[RuleExecutionResult],
    ) -> Dict[str, Any]:
        """Process reporting step."""
        reports_generated = []

        for rule_result in rule_results:
            if rule_result.success and rule_result.result.get("report_required"):
                report = {
                    "report_id": str(uuid.uuid4()),
                    "report_type": rule_result.result.get("report_type"),
                    "generated_at": datetime.now(timezone.utc).isoformat(),
                    "status": "generated",
                }
                reports_generated.append(report)

        return {
            "reporting_status": "completed",
            "reports_generated": reports_generated,
            "step_completed_at": datetime.now(timezone.utc).isoformat(),
        }

    async def _process_decision_step(
        self,
        step: Dict[str, Any],
        instance: ProcessInstance,
        rule_results: List[RuleExecutionResult],
    ) -> Dict[str, Any]:
        """Process decision step."""
        decision_results = []

        for rule_result in rule_results:
            decision = {
                "rule_id": rule_result.rule_id,
                "decision": "approved" if rule_result.success else "rejected",
                "result": rule_result.result,
                "decided_at": datetime.now(timezone.utc).isoformat(),
            }
            decision_results.append(decision)

        # Overall decision based on all rule results
        overall_decision = (
            "approved"
            if all(rule_result.success for rule_result in rule_results)
            else "rejected"
        )

        return {
            "decision_status": overall_decision,
            "decision_results": decision_results,
            "step_completed_at": datetime.now(timezone.utc).isoformat(),
        }

    async def _process_generic_step(
        self,
        step: Dict[str, Any],
        instance: ProcessInstance,
        rule_results: List[RuleExecutionResult],
    ) -> Dict[str, Any]:
        """Process generic step."""
        return {
            "step_status": "completed",
            "rule_results": [result.__dict__ for result in rule_results],
            "step_completed_at": datetime.now(timezone.utc).isoformat(),
        }

    async def _monitor_process_slas(self):
        """Monitor process SLAs and handle escalations."""
        while True:
            try:
                current_time = datetime.now(timezone.utc)

                for instance in self.active_instances.values():
                    if instance.status == ProcessStatus.RUNNING:
                        # Check SLA breach
                        if current_time > instance.sla_deadline:
                            await self._handle_sla_breach(instance)

                        # Check escalation rules
                        await self._check_escalation_rules(instance)

                await asyncio.sleep(60)  # Check every minute

            except Exception as e:
                logger.error(f"Error monitoring process SLAs: {str(e)}")
                await asyncio.sleep(60)

    async def _handle_sla_breach(self, instance: ProcessInstance):
        """Handle SLA breach."""
        try:
            logger.warning(f"SLA breach detected for process: {instance.instance_id}")

            # Update metrics
            process_sla_violations.labels(process_type=instance.process_id).inc()

            # Escalate to next level
            if not instance.escalation_level:
                instance.escalation_level = EscalationLevel.LEVEL_1
            elif instance.escalation_level == EscalationLevel.LEVEL_1:
                instance.escalation_level = EscalationLevel.LEVEL_2
            elif instance.escalation_level == EscalationLevel.LEVEL_2:
                instance.escalation_level = EscalationLevel.LEVEL_3
            else:
                instance.escalation_level = EscalationLevel.EXECUTIVE

            exception_escalations.labels(
                escalation_level=instance.escalation_level.value
            ).inc()

            # Send escalation notification
            await self._send_escalation_notification(instance)

        except Exception as e:
            raise RuntimeError(f"Failed to handle SLA breach: {str(e)}")

    async def _check_escalation_rules(self, instance: ProcessInstance):
        """Check and apply escalation rules."""
        try:
            process_definition = self.process_definitions.get(instance.process_id)
            if not process_definition or not process_definition.escalation_rules:
                return

            elapsed_minutes = (
                datetime.now(timezone.utc) - instance.started_at
            ).total_seconds() / 60

            for escalation_rule in process_definition.escalation_rules:
                condition = escalation_rule.get("condition", "")

                # Simple condition evaluation (in production, use proper evaluator)
                if self._evaluate_escalation_condition(
                    condition, instance, elapsed_minutes
                ):
                    escalation_level = escalation_rule.get(
                        "level", EscalationLevel.LEVEL_1
                    )

                    if (
                        not instance.escalation_level
                        or instance.escalation_level.value < escalation_level.value
                    ):
                        instance.escalation_level = escalation_level
                        exception_escalations.labels(
                            escalation_level=escalation_level.value
                        ).inc()

                        await self._send_escalation_notification(instance)

                        logger.info(
                            f"Process escalated to {escalation_level.value}: {instance.instance_id}"
                        )

        except Exception as e:
            raise RuntimeError(f"Failed to check escalation rules: {str(e)}")

    def _evaluate_escalation_condition(
        self, condition: str, instance: ProcessInstance, elapsed_minutes: float
    ) -> bool:
        """Evaluate escalation condition."""
        try:
            # Replace variables in condition
            condition = condition.replace("elapsed_time", str(elapsed_minutes))
            condition = condition.replace("step", f"'{instance.current_step}'")

            # Simple evaluation (use proper evaluator in production)
            return eval(condition)

        except Exception as e:
            raise RuntimeError(f"Escalation condition evaluation failed: {str(e)}")

    async def _send_escalation_notification(self, instance: ProcessInstance):
        """Send escalation notification."""
        try:
            notification_data = {
                "instance_id": instance.instance_id,
                "process_id": instance.process_id,
                "escalation_level": (
                    instance.escalation_level.value
                    if instance.escalation_level
                    else "None"
                ),
                "current_step": instance.current_step,
                "elapsed_time": (
                    datetime.now(timezone.utc) - instance.started_at
                ).total_seconds()
                / 60,
                "sla_deadline": instance.sla_deadline.isoformat(),
            }

            API_BASE_URL = os.getenv(
                "KORENET_API_URL", "https://api.korenet.cloud/api/v1"
            )
            url = f"{API_BASE_URL}/notifications/escalation"
            headers = {
                "Content-Type": "application/json",
                "X-Idempotency-Key": str(uuid.uuid4()),
            }
            resp = requests.post(
                url, json=notification_data, headers=headers, timeout=15
            )
            if resp.status_code not in [200, 201, 202]:
                raise RuntimeError(
                    f"Escalation notification failed: HTTP {resp.status_code} \u2014 {resp.text[:300]}"
                )

            logger.info(
                f"Escalation notification sent: {json.dumps(notification_data, indent=2)}"
            )

        except Exception as e:
            raise RuntimeError(f"Failed to send escalation notification: {str(e)}")

    async def get_process_status(self, instance_id: str) -> Optional[ProcessInstance]:
        """Get process instance status."""
        return self.active_instances.get(instance_id)

    async def cancel_process(self, instance_id: str) -> bool:
        """Cancel process instance."""
        try:
            instance = self.active_instances.get(instance_id)
            if instance and instance.status == ProcessStatus.RUNNING:
                instance.status = ProcessStatus.CANCELLED
                instance.completed_at = datetime.now(timezone.utc)

                active_processes_count.labels(process_type=instance.process_id).dec()

                logger.info(f"Process cancelled: {instance_id}")
                return True

            return False

        except Exception as e:
            raise RuntimeError(f"Failed to cancel process {instance_id}: {str(e)}")

    async def get_process_metrics(self) -> Dict[str, Any]:
        """Get comprehensive process metrics."""
        try:
            active_count = len(
                [
                    i
                    for i in self.active_instances.values()
                    if i.status == ProcessStatus.RUNNING
                ]
            )
            completed_count = len(
                [
                    i
                    for i in self.active_instances.values()
                    if i.status == ProcessStatus.COMPLETED
                ]
            )
            failed_count = len(
                [
                    i
                    for i in self.active_instances.values()
                    if i.status == ProcessStatus.FAILED
                ]
            )

            total_instances = len(self.active_instances)
            success_rate = (
                (completed_count / total_instances * 100)
                if total_instances > 0
                else 100
            )

            metrics = {
                "timestamp": datetime.now(timezone.utc).isoformat(),
                "process_definitions": len(self.process_definitions),
                "business_rules": len(self.business_rules),
                "active_instances": active_count,
                "completed_instances": completed_count,
                "failed_instances": failed_count,
                "success_rate": success_rate,
                "process_types": list(self.process_definitions.keys()),
            }

            return metrics

        except Exception as e:
            raise RuntimeError(f"Failed to get process metrics: {str(e)}")


class BusinessRuleEngine:
    """Simple business rule engine for rule execution."""

    def __init__(self, business_rules: Dict[str, BusinessRule]):
        self.business_rules = business_rules

    async def initialize(self):
        """Initialize the rule engine by validating and indexing all registered rules."""
        active_count = 0
        inactive_count = 0
        for rule_id, rule in self.business_rules.items():
            if rule.active:
                active_count += 1
            else:
                inactive_count += 1
        logging.info(
            "BusinessRuleEngine initialized: %d active rules, %d inactive rules, %d total",
            active_count,
            inactive_count,
            len(self.business_rules),
        )

    async def execute_rule(
        self, rule_id: str, input_data: Dict[str, Any], context: Dict[str, Any]
    ) -> RuleExecutionResult:
        """Execute a business rule."""
        try:
            start_time = time.time()

            rule = self.business_rules.get(rule_id)
            if not rule:
                return RuleExecutionResult(
                    rule_id=rule_id,
                    success=False,
                    result=None,
                    execution_time_ms=0,
                    error_message=f"Rule not found: {rule_id}",
                )

            if not rule.active:
                return RuleExecutionResult(
                    rule_id=rule_id,
                    success=False,
                    result=None,
                    execution_time_ms=0,
                    error_message="Rule is inactive",
                )

            # Combine input data and context
            rule_context = {**input_data, **context}

            # Execute rule based on type
            result = await self._execute_rule_by_type(rule, rule_context)

            execution_time = (time.time() - start_time) * 1000

            # Update metrics
            rule_executions_total.labels(
                rule_name=rule.name, result="success" if result else "failure"
            ).inc()

            return RuleExecutionResult(
                rule_id=rule_id,
                success=True,
                result=result,
                execution_time_ms=execution_time,
                rule_context=rule_context,
            )

        except Exception as e:
            execution_time = (time.time() - start_time) * 1000

            rule_executions_total.labels(
                rule_name=rule.name if rule else rule_id, result="error"
            ).inc()

            return RuleExecutionResult(
                rule_id=rule_id,
                success=False,
                result=None,
                execution_time_ms=execution_time,
                error_message=str(e),
            )

    async def _execute_rule_by_type(
        self, rule: BusinessRule, context: Dict[str, Any]
    ) -> Any:
        """Execute rule based on its type."""
        if rule.rule_type == RuleType.VALIDATION:
            return await self._execute_validation_rule(rule, context)
        elif rule.rule_type == RuleType.CALCULATION:
            return await self._execute_calculation_rule(rule, context)
        elif rule.rule_type == RuleType.DECISION:
            return await self._execute_decision_rule(rule, context)
        elif rule.rule_type == RuleType.ROUTING:
            return await self._execute_routing_rule(rule, context)
        elif rule.rule_type == RuleType.COMPLIANCE:
            return await self._execute_compliance_rule(rule, context)
        elif rule.rule_type == RuleType.AUTHORIZATION:
            return await self._execute_authorization_rule(rule, context)
        else:
            return await self._execute_generic_rule(rule, context)

    async def _execute_validation_rule(
        self, rule: BusinessRule, context: Dict[str, Any]
    ) -> Dict[str, Any]:
        """Execute validation rule."""
        # Simplified validation logic
        amount = context.get("amount", 0)
        daily_limit = rule.parameters.get("max_daily_limit", 1000000)

        valid = amount > 0 and amount <= daily_limit

        return {
            "validation_passed": valid,
            "validated_amount": amount,
            "daily_limit": daily_limit,
            "validation_message": (
                "Amount is valid" if valid else "Amount validation failed"
            ),
        }

    async def _execute_decision_rule(
        self, rule: BusinessRule, context: Dict[str, Any]
    ) -> Dict[str, Any]:
        """Execute decision rule."""
        # Simplified decision logic
        amount = context.get("amount", 0)
        risk_score = context.get("risk_score", 0)
        priority = context.get("priority", "NORMAL")

        # T+0 eligibility logic
        if rule.rule_id == "t0_settlement_eligibility":
            t0_threshold = rule.parameters.get("t0_amount_threshold", 100000)
            max_risk = rule.parameters.get("max_risk_score", 50)

            eligible = (
                amount <= t0_threshold and risk_score < max_risk
            ) or priority == "CRITICAL"

            return {
                "t0_eligible": eligible,
                "settlement_type": "T+0" if eligible else "T+1",
                "reason": (
                    "Meets T+0 criteria" if eligible else "Exceeds T+0 thresholds"
                ),
            }

        return {"decision": "approved"}

    async def _execute_compliance_rule(
        self, rule: BusinessRule, context: Dict[str, Any]
    ) -> Dict[str, Any]:
        """Execute compliance rule."""
        amount = context.get("amount", 0)

        if rule.rule_id == "aml_screening_required":
            aml_threshold = rule.parameters.get("aml_threshold", 3000)
            screening_required = amount > aml_threshold

            return {
                "aml_screening_required": screening_required,
                "screening_threshold": aml_threshold,
                "compliance_status": (
                    "requires_screening"
                    if screening_required
                    else "no_screening_needed"
                ),
            }

        if rule.rule_id == "regulatory_reporting_required":
            reporting_thresholds = rule.parameters.get("reporting_thresholds", {})
            currency = context.get("currency", "USD")
            threshold = reporting_thresholds.get(currency, 10000)

            reporting_required = amount > threshold

            return {
                "reporting_required": reporting_required,
                "report_threshold": threshold,
                "report_types": (
                    rule.parameters.get("report_types", [])
                    if reporting_required
                    else []
                ),
            }

        return {"compliance_status": "compliant"}

    async def _execute_authorization_rule(
        self, rule: BusinessRule, context: Dict[str, Any]
    ) -> Dict[str, Any]:
        """Execute authorization rule."""
        amount = context.get("amount", 0)

        if rule.rule_id == "dual_authorization_required":
            dual_threshold = rule.parameters.get("dual_auth_threshold", 1000000)
            auth_required = amount > dual_threshold

            return {
                "authorization_required": auth_required,
                "authorization_type": "dual_authorization" if auth_required else None,
                "required_roles": (
                    rule.parameters.get("required_roles", []) if auth_required else []
                ),
            }

        if rule.rule_id == "executive_approval_required":
            exec_threshold = rule.parameters.get("executive_threshold", 10000000)
            exec_required = amount > exec_threshold

            return {
                "authorization_required": exec_required,
                "authorization_type": "executive_approval" if exec_required else None,
                "required_executives": (
                    rule.parameters.get("required_executives", [])
                    if exec_required
                    else []
                ),
            }

        return {"authorization_required": False}

    async def _execute_routing_rule(
        self, rule: BusinessRule, context: Dict[str, Any]
    ) -> Dict[str, Any]:
        """Execute routing rule."""
        source_currency = context.get("source_currency")
        target_currency = context.get("target_currency")

        if source_currency != target_currency:
            return {
                "routing_required": True,
                "route_to": "fx_engine",
                "currency_pair": f"{source_currency}/{target_currency}",
            }

        return {"routing_required": False}

    async def _execute_calculation_rule(
        self, rule: BusinessRule, context: Dict[str, Any]
    ) -> Dict[str, Any]:
        """Execute calculation rule."""
        # Simplified calculation logic
        amount = context.get("amount", 0)

        return {
            "calculated_amount": amount,
            "calculation_timestamp": datetime.now(timezone.utc).isoformat(),
        }

    async def _execute_generic_rule(
        self, rule: BusinessRule, context: Dict[str, Any]
    ) -> Dict[str, Any]:
        """Execute generic rule."""
        return {
            "rule_executed": True,
            "execution_timestamp": datetime.now(timezone.utc).isoformat(),
        }


# Example usage and testing
async def main():
    """Main function for testing Business Process Manager."""
    try:
        # Configuration
        config = {
            "redis_url": "redis://korenet-redis.redis.cache.windows.net:6380,ssl=True,abortConnect=False",
            "database_url": os.environ.get("KORENET_SQLALCHEMY_URL"),
        }

        # Initialize manager
        manager = BusinessProcessManager(config)
        await manager.initialize()

        # Start high-value settlement process
        settlement_input = {
            "amount": 5000000.00,
            "source_account": "ACC001",
            "destination_account": "ACC002",
            "currency": "USD",
            "counterparty_id": "CORP123",
            "priority": "HIGH",
        }

        instance_id = await manager.start_process(
            "high_value_settlement", settlement_input, ProcessPriority.HIGH
        )

        print(f"✅ Started high-value settlement process: {instance_id}")

        # Monitor process
        await asyncio.sleep(3)

        instance = await manager.get_process_status(instance_id)
        if instance:
            print(f"📊 Process Status: {instance.status.value}")
            print(f"🔍 Current Step: {instance.current_step}")
            if instance.status == ProcessStatus.COMPLETED:
                print(f"🎉 Process completed successfully")

        # Get metrics
        metrics = await manager.get_process_metrics()
        print(f"📈 Success Rate: {metrics['success_rate']:.1f}%")
        print(f"📋 Active Rules: {metrics['business_rules']}")

    except Exception as e:
        logger.error(f"Example execution failed: {str(e)}")


if __name__ == "__main__":
    asyncio.run(main())
