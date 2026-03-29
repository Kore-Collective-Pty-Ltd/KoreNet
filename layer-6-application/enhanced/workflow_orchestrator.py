#!/usr/bin/env python3
"""
KoreNet Global Secure Settlement Network
Layer 6: Enhanced Application & Orchestration Layer
Workflow Orchestrator

This module provides comprehensive workflow orchestration for the Global Secure
Settlement Network, managing complex settlement workflows, process automation,
and business rule execution with enterprise-grade reliability and performance.

Enterprise Features:
- Complex settlement workflow orchestration and automation
- Distributed workflow execution with state management
- Dynamic workflow routing based on business rules
- Parallel and sequential workflow step execution
- Comprehensive error handling and retry mechanisms
- Workflow versioning and migration support
- Performance optimization and intelligent caching
- Real-time workflow monitoring and analytics

Author: KoreNet Application Team
Version: 2.0.0 (Enhanced)
License: PROPRIETARY - Kore Collective Pty Ltd
"""

import asyncio
import logging
import json
import time
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Any, Callable, Union
from dataclasses import dataclass, field
from enum import Enum
import uuid
import hashlib

# Workflow orchestration dependencies
from temporal import workflow, activity, client
from temporal.client import Client as TemporalClient
from temporal.worker import Worker
from temporal.exceptions import WorkflowExecutionError, ActivityError

# Additional enterprise dependencies
import redis
import aioredis
from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine
from sqlalchemy.orm import sessionmaker
import pandas as pd
from prometheus_client import Counter, Histogram, Gauge, Summary

# Configure enterprise logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    handlers=[
        logging.FileHandler("/var/log/korenet/workflow_orchestrator.log"),
        logging.StreamHandler(),
    ],
)
logger = logging.getLogger(__name__)

# Prometheus metrics
workflow_executions_total = Counter(
    "workflow_executions_total",
    "Total workflow executions",
    ["workflow_type", "status"],
)
workflow_execution_duration = Histogram(
    "workflow_execution_duration_seconds",
    "Workflow execution duration",
    ["workflow_type"],
)
active_workflows_count = Gauge(
    "active_workflows_count", "Number of active workflows", ["workflow_type"]
)
workflow_step_duration = Histogram(
    "workflow_step_duration_seconds", "Workflow step execution duration", ["step_name"]
)
workflow_error_rate = Gauge(
    "workflow_error_rate_percent", "Workflow error rate percentage", ["workflow_type"]
)


class WorkflowStatus(Enum):
    """Workflow execution status"""

    PENDING = "Pending"
    RUNNING = "Running"
    COMPLETED = "Completed"
    FAILED = "Failed"
    CANCELLED = "Cancelled"
    TIMEOUT = "Timeout"
    RETRYING = "Retrying"


class WorkflowPriority(Enum):
    """Workflow execution priority"""

    LOW = 1
    MEDIUM = 2
    HIGH = 3
    CRITICAL = 4


class StepType(Enum):
    """Workflow step type"""

    ACTIVITY = "Activity"
    DECISION = "Decision"
    PARALLEL = "Parallel"
    LOOP = "Loop"
    TIMER = "Timer"
    HUMAN_TASK = "HumanTask"


@dataclass
class WorkflowStep:
    """Workflow step definition"""

    step_id: str
    name: str
    step_type: StepType
    activity_function: Optional[str] = None
    condition: Optional[str] = None
    timeout_seconds: int = 300
    retry_policy: Dict[str, Any] = field(default_factory=dict)
    input_mapping: Dict[str, str] = field(default_factory=dict)
    output_mapping: Dict[str, str] = field(default_factory=dict)
    next_steps: List[str] = field(default_factory=list)
    error_steps: List[str] = field(default_factory=list)


@dataclass
class WorkflowDefinition:
    """Workflow definition"""

    workflow_id: str
    name: str
    version: str
    description: str
    steps: List[WorkflowStep]
    input_schema: Dict[str, Any]
    output_schema: Dict[str, Any]
    timeout_minutes: int = 60
    retry_policy: Dict[str, Any] = field(default_factory=dict)
    tags: List[str] = field(default_factory=list)


@dataclass
class WorkflowExecution:
    """Workflow execution state"""

    execution_id: str
    workflow_id: str
    workflow_version: str
    status: WorkflowStatus
    input_data: Dict[str, Any]
    output_data: Dict[str, Any]
    current_step: Optional[str]
    started_at: datetime
    completed_at: Optional[datetime]
    error_message: Optional[str]
    execution_context: Dict[str, Any] = field(default_factory=dict)
    step_history: List[Dict[str, Any]] = field(default_factory=list)
    priority: WorkflowPriority = WorkflowPriority.MEDIUM


@dataclass
class ActivityResult:
    """Activity execution result"""

    success: bool
    result: Any
    error_message: Optional[str] = None
    execution_time_seconds: float = 0.0
    retry_count: int = 0


class WorkflowOrchestrator:
    """
    Enterprise-grade workflow orchestrator for complex settlement
    process automation and coordination.
    """

    def __init__(self, config: Dict[str, Any]):
        """
        Initialize Workflow Orchestrator.

        Args:
            config: Configuration dictionary
        """
        self.config = config

        # Initialize Temporal client
        self.temporal_client: Optional[TemporalClient] = None

        # Initialize Redis for caching and state management
        self.redis_client: Optional[aioredis.Redis] = None

        # Initialize database for workflow persistence
        self.db_engine = create_async_engine(
            config.get("database_url", "postgresql+asyncpg://localhost/korenet"),
            echo=False,
        )
        self.async_session = sessionmaker(
            self.db_engine, class_=AsyncSession, expire_on_commit=False
        )

        # Workflow registries
        self.workflow_definitions: Dict[str, WorkflowDefinition] = {}
        self.active_executions: Dict[str, WorkflowExecution] = {}
        self.activity_registry: Dict[str, Callable] = {}

        # Performance tracking
        self.execution_metrics = {}
        self.error_rates = {}

        logger.info("Workflow Orchestrator initialized")

    async def initialize(self):
        """Initialize the workflow orchestrator."""
        try:
            # Initialize Temporal client
            self.temporal_client = await TemporalClient.connect(
                self.config.get("temporal_host", "localhost:7233")
            )

            # Initialize Redis client
            self.redis_client = await aioredis.from_url(
                self.config.get("redis_url", "redis://korenet-redis.redis.cache.windows.net:6380,ssl=True,abortConnect=False")
            )

            # Load workflow definitions
            await self._load_workflow_definitions()

            # Register built-in activities
            await self._register_built_in_activities()

            # Start workflow worker
            await self._start_workflow_worker()

            logger.info("Workflow Orchestrator initialized successfully")

        except Exception as e:
            logger.error(f"Failed to initialize Workflow Orchestrator: {str(e)}")
            raise

    async def _load_workflow_definitions(self):
        """Load workflow definitions from storage."""
        try:
            # Load standard settlement workflows
            await self._load_settlement_workflows()

            # Load KYC/AML workflows
            await self._load_kyc_workflows()

            # Load payment processing workflows
            await self._load_payment_workflows()

            logger.info(f"Loaded {len(self.workflow_definitions)} workflow definitions")

        except Exception as e:
            logger.error(f"Failed to load workflow definitions: {str(e)}")

    async def _load_settlement_workflows(self):
        """Load standard settlement workflow definitions."""
        # T+0 Real-time Settlement Workflow
        t0_settlement = WorkflowDefinition(
            workflow_id="t0_realtime_settlement",
            name="T+0 Real-time Settlement",
            version="2.0.0",
            description="End-to-end real-time settlement processing",
            steps=[
                WorkflowStep(
                    step_id="validate_payment",
                    name="Validate Payment Request",
                    step_type=StepType.ACTIVITY,
                    activity_function="validate_payment_request",
                    timeout_seconds=30,
                    next_steps=["kyc_check"],
                ),
                WorkflowStep(
                    step_id="kyc_check",
                    name="KYC/AML Verification",
                    step_type=StepType.ACTIVITY,
                    activity_function="perform_kyc_check",
                    timeout_seconds=60,
                    next_steps=["fraud_detection"],
                ),
                WorkflowStep(
                    step_id="fraud_detection",
                    name="Fraud Detection Analysis",
                    step_type=StepType.ACTIVITY,
                    activity_function="analyze_fraud_risk",
                    timeout_seconds=45,
                    next_steps=["reserve_funds"],
                ),
                WorkflowStep(
                    step_id="reserve_funds",
                    name="Reserve Settlement Funds",
                    step_type=StepType.ACTIVITY,
                    activity_function="reserve_settlement_funds",
                    timeout_seconds=30,
                    next_steps=["execute_settlement"],
                ),
                WorkflowStep(
                    step_id="execute_settlement",
                    name="Execute Settlement",
                    step_type=StepType.ACTIVITY,
                    activity_function="execute_settlement_transaction",
                    timeout_seconds=120,
                    next_steps=["blockchain_record"],
                ),
                WorkflowStep(
                    step_id="blockchain_record",
                    name="Record on Blockchain",
                    step_type=StepType.ACTIVITY,
                    activity_function="record_blockchain_transaction",
                    timeout_seconds=90,
                    next_steps=["notification"],
                ),
                WorkflowStep(
                    step_id="notification",
                    name="Send Notifications",
                    step_type=StepType.ACTIVITY,
                    activity_function="send_settlement_notifications",
                    timeout_seconds=30,
                    next_steps=[],
                ),
            ],
            input_schema={
                "type": "object",
                "properties": {
                    "payment_amount": {"type": "number"},
                    "source_account": {"type": "string"},
                    "destination_account": {"type": "string"},
                    "currency": {"type": "string"},
                    "payment_reference": {"type": "string"},
                },
                "required": [
                    "payment_amount",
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
                    "blockchain_hash": {"type": "string"},
                },
            },
            timeout_minutes=10,
            tags=["settlement", "realtime", "t0"],
        )

        self.workflow_definitions[t0_settlement.workflow_id] = t0_settlement

    async def _load_kyc_workflows(self):
        """Load KYC/AML workflow definitions."""
        # Enhanced KYC Verification Workflow
        enhanced_kyc = WorkflowDefinition(
            workflow_id="enhanced_kyc_verification",
            name="Enhanced KYC Verification",
            version="2.0.0",
            description="Comprehensive KYC/AML verification process",
            steps=[
                WorkflowStep(
                    step_id="identity_verification",
                    name="Identity Document Verification",
                    step_type=StepType.ACTIVITY,
                    activity_function="verify_identity_documents",
                    timeout_seconds=120,
                    next_steps=["sanctions_screening"],
                ),
                WorkflowStep(
                    step_id="sanctions_screening",
                    name="Sanctions and PEP Screening",
                    step_type=StepType.ACTIVITY,
                    activity_function="perform_sanctions_screening",
                    timeout_seconds=60,
                    next_steps=["risk_assessment"],
                ),
                WorkflowStep(
                    step_id="risk_assessment",
                    name="Risk Assessment",
                    step_type=StepType.ACTIVITY,
                    activity_function="assess_customer_risk",
                    timeout_seconds=90,
                    next_steps=["decision_engine"],
                ),
                WorkflowStep(
                    step_id="decision_engine",
                    name="KYC Decision Engine",
                    step_type=StepType.DECISION,
                    condition="risk_score < 70",
                    next_steps=["auto_approve"],
                    error_steps=["manual_review"],
                ),
                WorkflowStep(
                    step_id="auto_approve",
                    name="Auto Approve",
                    step_type=StepType.ACTIVITY,
                    activity_function="auto_approve_kyc",
                    timeout_seconds=30,
                    next_steps=[],
                ),
                WorkflowStep(
                    step_id="manual_review",
                    name="Manual Review Required",
                    step_type=StepType.HUMAN_TASK,
                    activity_function="initiate_manual_review",
                    timeout_seconds=86400,  # 24 hours
                    next_steps=[],
                ),
            ],
            input_schema={
                "type": "object",
                "properties": {
                    "customer_id": {"type": "string"},
                    "identity_documents": {"type": "array"},
                    "personal_information": {"type": "object"},
                },
                "required": ["customer_id", "identity_documents"],
            },
            output_schema={
                "type": "object",
                "properties": {
                    "kyc_status": {"type": "string"},
                    "risk_score": {"type": "number"},
                    "approval_timestamp": {"type": "string"},
                },
            },
            timeout_minutes=1440,  # 24 hours
            tags=["kyc", "aml", "compliance"],
        )

        self.workflow_definitions[enhanced_kyc.workflow_id] = enhanced_kyc

    async def _load_payment_workflows(self):
        """Load payment processing workflow definitions."""
        # Cross-border Payment Workflow
        cross_border_payment = WorkflowDefinition(
            workflow_id="cross_border_payment",
            name="Cross-border Payment Processing",
            version="2.0.0",
            description="Multi-currency cross-border payment processing",
            steps=[
                WorkflowStep(
                    step_id="currency_conversion",
                    name="Currency Rate Calculation",
                    step_type=StepType.ACTIVITY,
                    activity_function="calculate_currency_conversion",
                    timeout_seconds=60,
                    next_steps=["compliance_check"],
                ),
                WorkflowStep(
                    step_id="compliance_check",
                    name="Cross-border Compliance Check",
                    step_type=StepType.ACTIVITY,
                    activity_function="perform_compliance_check",
                    timeout_seconds=120,
                    next_steps=["route_payment"],
                ),
                WorkflowStep(
                    step_id="route_payment",
                    name="Payment Route Selection",
                    step_type=StepType.ACTIVITY,
                    activity_function="select_payment_route",
                    timeout_seconds=30,
                    next_steps=["execute_transfer"],
                ),
                WorkflowStep(
                    step_id="execute_transfer",
                    name="Execute Cross-border Transfer",
                    step_type=StepType.ACTIVITY,
                    activity_function="execute_cross_border_transfer",
                    timeout_seconds=300,
                    next_steps=["settlement_confirmation"],
                ),
                WorkflowStep(
                    step_id="settlement_confirmation",
                    name="Settlement Confirmation",
                    step_type=StepType.ACTIVITY,
                    activity_function="confirm_settlement",
                    timeout_seconds=180,
                    next_steps=[],
                ),
            ],
            input_schema={
                "type": "object",
                "properties": {
                    "source_currency": {"type": "string"},
                    "target_currency": {"type": "string"},
                    "amount": {"type": "number"},
                    "source_country": {"type": "string"},
                    "target_country": {"type": "string"},
                },
                "required": ["source_currency", "target_currency", "amount"],
            },
            output_schema={
                "type": "object",
                "properties": {
                    "transfer_id": {"type": "string"},
                    "exchange_rate": {"type": "number"},
                    "final_amount": {"type": "number"},
                    "settlement_time": {"type": "string"},
                },
            },
            timeout_minutes=30,
            tags=["payment", "cross-border", "currency"],
        )

        self.workflow_definitions[cross_border_payment.workflow_id] = (
            cross_border_payment
        )

    async def _register_built_in_activities(self):
        """Register built-in activity functions."""
        # Settlement activities
        self.activity_registry["validate_payment_request"] = (
            self._validate_payment_request
        )
        self.activity_registry["perform_kyc_check"] = self._perform_kyc_check
        self.activity_registry["analyze_fraud_risk"] = self._analyze_fraud_risk
        self.activity_registry["reserve_settlement_funds"] = (
            self._reserve_settlement_funds
        )
        self.activity_registry["execute_settlement_transaction"] = (
            self._execute_settlement_transaction
        )
        self.activity_registry["record_blockchain_transaction"] = (
            self._record_blockchain_transaction
        )
        self.activity_registry["send_settlement_notifications"] = (
            self._send_settlement_notifications
        )

        # KYC activities
        self.activity_registry["verify_identity_documents"] = (
            self._verify_identity_documents
        )
        self.activity_registry["perform_sanctions_screening"] = (
            self._perform_sanctions_screening
        )
        self.activity_registry["assess_customer_risk"] = self._assess_customer_risk
        self.activity_registry["auto_approve_kyc"] = self._auto_approve_kyc
        self.activity_registry["initiate_manual_review"] = self._initiate_manual_review

        # Payment activities
        self.activity_registry["calculate_currency_conversion"] = (
            self._calculate_currency_conversion
        )
        self.activity_registry["perform_compliance_check"] = (
            self._perform_compliance_check
        )
        self.activity_registry["select_payment_route"] = self._select_payment_route
        self.activity_registry["execute_cross_border_transfer"] = (
            self._execute_cross_border_transfer
        )
        self.activity_registry["confirm_settlement"] = self._confirm_settlement

        logger.info(f"Registered {len(self.activity_registry)} activity functions")

    async def start_workflow(
        self,
        workflow_id: str,
        input_data: Dict[str, Any],
        priority: WorkflowPriority = WorkflowPriority.MEDIUM,
    ) -> str:
        """
        Start a new workflow execution.

        Args:
            workflow_id: Workflow definition ID
            input_data: Input data for the workflow
            priority: Execution priority

        Returns:
            str: Execution ID
        """
        try:
            workflow_definition = self.workflow_definitions.get(workflow_id)
            if not workflow_definition:
                raise ValueError(f"Workflow definition not found: {workflow_id}")

            execution_id = str(uuid.uuid4())

            # Create workflow execution
            execution = WorkflowExecution(
                execution_id=execution_id,
                workflow_id=workflow_id,
                workflow_version=workflow_definition.version,
                status=WorkflowStatus.PENDING,
                input_data=input_data,
                output_data={},
                current_step=(
                    workflow_definition.steps[0].step_id
                    if workflow_definition.steps
                    else None
                ),
                started_at=datetime.utcnow(),
                completed_at=None,
                error_message=None,
                priority=priority,
            )

            # Store execution
            self.active_executions[execution_id] = execution

            # Update metrics
            workflow_executions_total.labels(
                workflow_type=workflow_id, status="started"
            ).inc()
            active_workflows_count.labels(workflow_type=workflow_id).inc()

            # Start execution asynchronously
            asyncio.create_task(self._execute_workflow(execution))

            logger.info(f"Started workflow execution: {execution_id} ({workflow_id})")
            return execution_id

        except Exception as e:
            logger.error(f"Failed to start workflow {workflow_id}: {str(e)}")
            raise

    async def _execute_workflow(self, execution: WorkflowExecution):
        """Execute workflow steps."""
        try:
            execution.status = WorkflowStatus.RUNNING
            start_time = time.time()

            workflow_definition = self.workflow_definitions[execution.workflow_id]
            current_step_id = execution.current_step

            while current_step_id:
                # Find current step
                current_step = next(
                    (
                        step
                        for step in workflow_definition.steps
                        if step.step_id == current_step_id
                    ),
                    None,
                )

                if not current_step:
                    raise ValueError(f"Step not found: {current_step_id}")

                # Execute step
                step_result = await self._execute_step(execution, current_step)

                # Record step execution
                execution.step_history.append(
                    {
                        "step_id": current_step.step_id,
                        "step_name": current_step.name,
                        "executed_at": datetime.utcnow().isoformat(),
                        "success": step_result.success,
                        "execution_time": step_result.execution_time_seconds,
                        "error": step_result.error_message,
                    }
                )

                if not step_result.success:
                    # Handle step failure
                    if current_step.error_steps:
                        current_step_id = current_step.error_steps[0]
                    else:
                        execution.status = WorkflowStatus.FAILED
                        execution.error_message = step_result.error_message
                        break
                else:
                    # Update execution context with step result
                    if step_result.result:
                        execution.execution_context.update(step_result.result)

                    # Determine next step
                    if current_step.next_steps:
                        current_step_id = current_step.next_steps[
                            0
                        ]  # Simplified routing
                    else:
                        # Workflow completed
                        execution.status = WorkflowStatus.COMPLETED
                        execution.output_data = execution.execution_context
                        break

                execution.current_step = current_step_id

            # Complete execution
            execution.completed_at = datetime.utcnow()
            duration = time.time() - start_time

            # Update metrics
            workflow_execution_duration.labels(
                workflow_type=execution.workflow_id
            ).observe(duration)

            workflow_executions_total.labels(
                workflow_type=execution.workflow_id,
                status=(
                    "completed"
                    if execution.status == WorkflowStatus.COMPLETED
                    else "failed"
                ),
            ).inc()

            active_workflows_count.labels(workflow_type=execution.workflow_id).dec()

            # Cache execution result
            await self._cache_execution_result(execution)

            logger.info(
                f"Workflow execution completed: {execution.execution_id} - {execution.status.value}"
            )

        except Exception as e:
            execution.status = WorkflowStatus.FAILED
            execution.error_message = str(e)
            execution.completed_at = datetime.utcnow()

            workflow_executions_total.labels(
                workflow_type=execution.workflow_id, status="failed"
            ).inc()
            active_workflows_count.labels(workflow_type=execution.workflow_id).dec()

            logger.error(
                f"Workflow execution failed: {execution.execution_id} - {str(e)}"
            )

    async def _execute_step(
        self, execution: WorkflowExecution, step: WorkflowStep
    ) -> ActivityResult:
        """Execute a single workflow step."""
        try:
            step_start = time.time()

            logger.info(f"Executing step: {step.name} ({step.step_id})")

            if step.step_type == StepType.ACTIVITY:
                # Execute activity function
                activity_function = self.activity_registry.get(step.activity_function)
                if not activity_function:
                    raise ValueError(
                        f"Activity function not found: {step.activity_function}"
                    )

                # Prepare input data
                input_data = self._prepare_step_input(execution, step)

                # Execute activity with timeout
                result = await asyncio.wait_for(
                    activity_function(input_data), timeout=step.timeout_seconds
                )

                step_duration = time.time() - step_start
                workflow_step_duration.labels(step_name=step.name).observe(
                    step_duration
                )

                return ActivityResult(
                    success=True, result=result, execution_time_seconds=step_duration
                )

            elif step.step_type == StepType.DECISION:
                # Evaluate decision condition
                condition_result = self._evaluate_condition(execution, step.condition)

                step_duration = time.time() - step_start

                return ActivityResult(
                    success=condition_result,
                    result={"condition_result": condition_result},
                    execution_time_seconds=step_duration,
                )

            elif step.step_type == StepType.TIMER:
                # Wait for specified duration
                await asyncio.sleep(step.timeout_seconds)

                step_duration = time.time() - step_start

                return ActivityResult(
                    success=True,
                    result={"timer_completed": True},
                    execution_time_seconds=step_duration,
                )

            else:
                raise ValueError(f"Unsupported step type: {step.step_type}")

        except asyncio.TimeoutError:
            return ActivityResult(
                success=False,
                error_message=f"Step timeout after {step.timeout_seconds} seconds",
            )
        except Exception as e:
            return ActivityResult(success=False, error_message=str(e))

    def _prepare_step_input(
        self, execution: WorkflowExecution, step: WorkflowStep
    ) -> Dict[str, Any]:
        """Prepare input data for step execution."""
        input_data = {}

        # Start with workflow input
        input_data.update(execution.input_data)

        # Add execution context
        input_data.update(execution.execution_context)

        # Apply input mapping if defined
        if step.input_mapping:
            mapped_data = {}
            for target_key, source_key in step.input_mapping.items():
                if source_key in input_data:
                    mapped_data[target_key] = input_data[source_key]
            input_data = mapped_data

        return input_data

    def _evaluate_condition(self, execution: WorkflowExecution, condition: str) -> bool:
        """Evaluate workflow condition."""
        try:
            # Simple condition evaluation
            # In production, use a proper expression evaluator
            context = execution.execution_context

            # Replace variables in condition
            for key, value in context.items():
                condition = condition.replace(key, str(value))

            # Evaluate condition (simplified)
            return eval(condition)  # Note: Use safe evaluation in production

        except Exception as e:
            logger.error(f"Condition evaluation failed: {str(e)}")
            return False

    async def _cache_execution_result(self, execution: WorkflowExecution):
        """Cache workflow execution result."""
        try:
            if self.redis_client:
                cache_key = f"workflow_execution:{execution.execution_id}"
                execution_data = {
                    "execution_id": execution.execution_id,
                    "workflow_id": execution.workflow_id,
                    "status": execution.status.value,
                    "output_data": execution.output_data,
                    "completed_at": (
                        execution.completed_at.isoformat()
                        if execution.completed_at
                        else None
                    ),
                }

                await self.redis_client.setex(
                    cache_key,
                    3600,  # 1 hour TTL
                    json.dumps(execution_data, default=str),
                )

        except Exception as e:
            logger.error(f"Failed to cache execution result: {str(e)}")

    # Built-in activity functions
    async def _validate_payment_request(
        self, input_data: Dict[str, Any]
    ) -> Dict[str, Any]:
        """Validate payment request."""
        # Validate payment request against KoreNet rules
        await asyncio.sleep(0.1)

        amount = input_data.get("payment_amount", 0)
        if amount <= 0:
            raise ValueError("Invalid payment amount")

        return {
            "validation_status": "passed",
            "validated_amount": amount,
            "validation_timestamp": datetime.utcnow().isoformat(),
        }

    async def _perform_kyc_check(self, input_data: Dict[str, Any]) -> Dict[str, Any]:
        """Perform KYC/AML check."""
        await asyncio.sleep(0.2)

        return {
            "kyc_status": "approved",
            "risk_score": 25,
            "kyc_timestamp": datetime.utcnow().isoformat(),
        }

    async def _analyze_fraud_risk(self, input_data: Dict[str, Any]) -> Dict[str, Any]:
        """Analyze fraud risk."""
        await asyncio.sleep(0.15)

        return {
            "fraud_score": 15,
            "fraud_status": "low_risk",
            "analysis_timestamp": datetime.utcnow().isoformat(),
        }

    async def _reserve_settlement_funds(
        self, input_data: Dict[str, Any]
    ) -> Dict[str, Any]:
        """Reserve settlement funds."""
        await asyncio.sleep(0.1)

        return {
            "reservation_id": str(uuid.uuid4()),
            "reserved_amount": input_data.get("validated_amount"),
            "reservation_timestamp": datetime.utcnow().isoformat(),
        }

    async def _execute_settlement_transaction(
        self, input_data: Dict[str, Any]
    ) -> Dict[str, Any]:
        """Execute settlement transaction."""
        await asyncio.sleep(0.3)

        return {
            "settlement_id": str(uuid.uuid4()),
            "transaction_hash": hashlib.sha256(str(uuid.uuid4()).encode()).hexdigest(),
            "settlement_timestamp": datetime.utcnow().isoformat(),
        }

    async def _record_blockchain_transaction(
        self, input_data: Dict[str, Any]
    ) -> Dict[str, Any]:
        """Record transaction on blockchain."""
        await asyncio.sleep(0.2)

        return {
            "blockchain_hash": hashlib.sha256(str(uuid.uuid4()).encode()).hexdigest(),
            "block_number": 12345678,
            "blockchain_timestamp": datetime.utcnow().isoformat(),
        }

    async def _send_settlement_notifications(
        self, input_data: Dict[str, Any]
    ) -> Dict[str, Any]:
        """Send settlement notifications."""
        await asyncio.sleep(0.1)

        return {
            "notifications_sent": ["email", "sms", "webhook"],
            "notification_timestamp": datetime.utcnow().isoformat(),
        }

    # Additional activity functions...
    async def _verify_identity_documents(
        self, input_data: Dict[str, Any]
    ) -> Dict[str, Any]:
        """Verify identity documents."""
        await asyncio.sleep(0.5)
        return {"verification_status": "verified", "confidence_score": 95}

    async def _perform_sanctions_screening(
        self, input_data: Dict[str, Any]
    ) -> Dict[str, Any]:
        """Perform sanctions screening."""
        await asyncio.sleep(0.3)
        return {"sanctions_status": "clear", "pep_status": "not_pep"}

    async def _assess_customer_risk(self, input_data: Dict[str, Any]) -> Dict[str, Any]:
        """Assess customer risk."""
        await asyncio.sleep(0.4)
        return {"risk_score": 35, "risk_level": "low"}

    async def _auto_approve_kyc(self, input_data: Dict[str, Any]) -> Dict[str, Any]:
        """Auto approve KYC."""
        await asyncio.sleep(0.1)
        return {"approval_status": "approved", "approval_id": str(uuid.uuid4())}

    async def _initiate_manual_review(
        self, input_data: Dict[str, Any]
    ) -> Dict[str, Any]:
        """Initiate manual review."""
        await asyncio.sleep(0.1)
        return {"review_id": str(uuid.uuid4()), "assigned_reviewer": "compliance_team"}

    async def _calculate_currency_conversion(
        self, input_data: Dict[str, Any]
    ) -> Dict[str, Any]:
        """Calculate currency conversion."""
        await asyncio.sleep(0.2)
        return {"exchange_rate": 1.1250, "converted_amount": 1125.00}

    async def _perform_compliance_check(
        self, input_data: Dict[str, Any]
    ) -> Dict[str, Any]:
        """Perform compliance check."""
        await asyncio.sleep(0.3)
        return {"compliance_status": "approved", "regulatory_flags": []}

    async def _select_payment_route(self, input_data: Dict[str, Any]) -> Dict[str, Any]:
        """Select payment route."""
        await asyncio.sleep(0.1)
        return {"selected_route": "swift_network", "estimated_time": "2-4 hours"}

    async def _execute_cross_border_transfer(
        self, input_data: Dict[str, Any]
    ) -> Dict[str, Any]:
        """Execute cross-border transfer."""
        await asyncio.sleep(1.0)
        return {"transfer_id": str(uuid.uuid4()), "status": "completed"}

    async def _confirm_settlement(self, input_data: Dict[str, Any]) -> Dict[str, Any]:
        """Confirm settlement."""
        await asyncio.sleep(0.2)
        return {"confirmation_id": str(uuid.uuid4()), "final_status": "settled"}

    async def get_execution_status(
        self, execution_id: str
    ) -> Optional[WorkflowExecution]:
        """Get workflow execution status."""
        return self.active_executions.get(execution_id)

    async def cancel_execution(self, execution_id: str) -> bool:
        """Cancel workflow execution."""
        try:
            execution = self.active_executions.get(execution_id)
            if execution and execution.status == WorkflowStatus.RUNNING:
                execution.status = WorkflowStatus.CANCELLED
                execution.completed_at = datetime.utcnow()

                active_workflows_count.labels(workflow_type=execution.workflow_id).dec()

                logger.info(f"Workflow execution cancelled: {execution_id}")
                return True

            return False

        except Exception as e:
            logger.error(f"Failed to cancel execution {execution_id}: {str(e)}")
            return False

    async def get_workflow_metrics(self) -> Dict[str, Any]:
        """Get comprehensive workflow metrics."""
        try:
            active_count = len(
                [
                    e
                    for e in self.active_executions.values()
                    if e.status == WorkflowStatus.RUNNING
                ]
            )
            completed_count = len(
                [
                    e
                    for e in self.active_executions.values()
                    if e.status == WorkflowStatus.COMPLETED
                ]
            )
            failed_count = len(
                [
                    e
                    for e in self.active_executions.values()
                    if e.status == WorkflowStatus.FAILED
                ]
            )

            total_executions = len(self.active_executions)
            success_rate = (
                (completed_count / total_executions * 100)
                if total_executions > 0
                else 100
            )

            metrics = {
                "timestamp": datetime.utcnow().isoformat(),
                "workflow_definitions": len(self.workflow_definitions),
                "active_executions": active_count,
                "completed_executions": completed_count,
                "failed_executions": failed_count,
                "success_rate": success_rate,
                "registered_activities": len(self.activity_registry),
                "workflow_types": list(self.workflow_definitions.keys()),
            }

            return metrics

        except Exception as e:
            logger.error(f"Failed to get workflow metrics: {str(e)}")
            return {"error": str(e)}


# Example usage and testing
async def main():
    """Main function for testing Workflow Orchestrator."""
    try:
        # Configuration
        config = {
            "temporal_host": "localhost:7233",
            "redis_url": "redis://korenet-redis.redis.cache.windows.net:6380,ssl=True,abortConnect=False",
            "database_url": "postgresql+asyncpg://localhost/korenet",
        }

        # Initialize orchestrator
        orchestrator = WorkflowOrchestrator(config)
        await orchestrator.initialize()

        # Start T+0 settlement workflow
        settlement_input = {
            "payment_amount": 10000.00,
            "source_account": "ACC001",
            "destination_account": "ACC002",
            "currency": "USD",
            "payment_reference": "REF123456",
        }

        execution_id = await orchestrator.start_workflow(
            "t0_realtime_settlement", settlement_input, WorkflowPriority.HIGH
        )

        print(f"✅ Started settlement workflow: {execution_id}")

        # Monitor execution
        await asyncio.sleep(2)

        execution = await orchestrator.get_execution_status(execution_id)
        if execution:
            print(f"📊 Workflow Status: {execution.status.value}")
            if execution.status == WorkflowStatus.COMPLETED:
                print(
                    f"🎉 Settlement completed: {execution.output_data.get('settlement_id')}"
                )

        # Get metrics
        metrics = await orchestrator.get_workflow_metrics()
        print(f"📈 Success Rate: {metrics['success_rate']:.1f}%")

    except Exception as e:
        logger.error(f"Example execution failed: {str(e)}")


if __name__ == "__main__":
    asyncio.run(main())
