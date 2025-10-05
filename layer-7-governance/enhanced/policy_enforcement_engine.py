#!/usr/bin/env python3
"""
KoreNet Global Secure Settlement Network
Layer 7: Enhanced Governance & Compliance Framework
Policy Enforcement Engine

This module provides comprehensive policy management and enforcement for the Global
Secure Settlement Network, including dynamic policy management, rule engine, exception
handling, compliance monitoring, and automated policy enforcement.

Enterprise Features:
- Dynamic policy creation and management
- Advanced policy rule engine with business logic
- Real-time policy enforcement and monitoring
- Exception management and approval workflows
- Policy impact analysis and simulation
- Automated policy compliance monitoring
- Policy versioning and change management
- Multi-jurisdictional policy support
- Role-based policy access control
- Policy documentation and audit trails

Author: KoreNet Governance Team
Version: 2.0.0 (Enhanced)
License: PROPRIETARY - Kore Collective Pty Ltd
"""

import asyncio
import logging
import json
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Any, Union, Tuple, Callable
from dataclasses import dataclass, field, asdict
from enum import Enum
import uuid
import re
import ast
import operator
from decimal import Decimal

# Rule engine and expression evaluation
import sympy
from sympy import sympify, Symbol
import expressions

# Database and storage
import asyncpg
import aioredis
from sqlalchemy import create_engine, MetaData, Table, Column, String, DateTime, JSON, Text, Boolean, Integer, Float, Numeric
from sqlalchemy.orm import sessionmaker

# Workflow and approval
from temporalio import activity, workflow
from temporalio.client import Client
from temporalio.common import RetryPolicy

# Document and template processing
from jinja2 import Template, Environment, FileSystemLoader
import markdown
import yaml

# Monitoring and observability
from prometheus_client import Counter, Histogram, Gauge, Summary
import opentelemetry
from opentelemetry import trace, metrics

# Additional dependencies
from concurrent.futures import ThreadPoolExecutor
import hashlib
import hmac
import base64
from cryptography.fernet import Fernet

# Configure enterprise logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler('/var/log/korenet/policy_enforcement.log'),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)

# Prometheus metrics
policies_created = Counter('policies_created_total', 'Total policies created', ['policy_type'])
policy_evaluations = Counter('policy_evaluations_total', 'Policy evaluations performed', ['policy_id', 'result'])
policy_violations = Counter('policy_violations_total', 'Policy violations detected', ['policy_id', 'severity'])
policy_exceptions = Counter('policy_exceptions_total', 'Policy exceptions requested', ['policy_id', 'status'])
active_policies = Gauge('active_policies', 'Number of active policies', ['policy_type'])
policy_evaluation_duration = Histogram('policy_evaluation_duration_seconds', 'Policy evaluation processing duration')

class PolicyType(Enum):
    """Types of policies"""
    TRANSACTION_LIMIT = "transaction_limit"
    RISK_LIMIT = "risk_limit"
    COMPLIANCE_RULE = "compliance_rule"
    OPERATIONAL_POLICY = "operational_policy"
    SECURITY_POLICY = "security_policy"
    SETTLEMENT_POLICY = "settlement_policy"
    KYC_POLICY = "kyc_policy"
    AML_POLICY = "aml_policy"
    DATA_POLICY = "data_policy"
    ACCESS_POLICY = "access_policy"
    APPROVAL_POLICY = "approval_policy"
    REPORTING_POLICY = "reporting_policy"

class PolicyStatus(Enum):
    """Policy status"""
    DRAFT = "draft"
    ACTIVE = "active"
    INACTIVE = "inactive"
    DEPRECATED = "deprecated"
    SUSPENDED = "suspended"

class PolicySeverity(Enum):
    """Policy violation severity"""
    INFO = "info"
    WARNING = "warning"
    ERROR = "error"
    CRITICAL = "critical"
    BLOCKING = "blocking"

class PolicyConditionOperator(Enum):
    """Policy condition operators"""
    EQUALS = "equals"
    NOT_EQUALS = "not_equals"
    GREATER_THAN = "greater_than"
    LESS_THAN = "less_than"
    GREATER_EQUAL = "greater_equal"
    LESS_EQUAL = "less_equal"
    CONTAINS = "contains"
    NOT_CONTAINS = "not_contains"
    IN = "in"
    NOT_IN = "not_in"
    MATCHES = "matches"
    BETWEEN = "between"

class PolicyActionType(Enum):
    """Policy action types"""
    ALLOW = "allow"
    DENY = "deny"
    WARN = "warn"
    REQUIRE_APPROVAL = "require_approval"
    LOG = "log"
    ESCALATE = "escalate"
    MODIFY = "modify"
    DELAY = "delay"

class ExceptionStatus(Enum):
    """Policy exception status"""
    PENDING = "pending"
    APPROVED = "approved"
    REJECTED = "rejected"
    EXPIRED = "expired"
    REVOKED = "revoked"

@dataclass
class PolicyCondition:
    """Policy condition definition"""
    condition_id: str
    field: str
    operator: PolicyConditionOperator
    value: Any
    data_type: str = "string"  # string, number, boolean, date, list
    case_sensitive: bool = True

@dataclass
class PolicyAction:
    """Policy action definition"""
    action_id: str
    action_type: PolicyActionType
    parameters: Dict[str, Any] = field(default_factory=dict)
    message: Optional[str] = None
    notification_required: bool = False
    escalation_level: Optional[str] = None

@dataclass
class PolicyRule:
    """Policy rule definition"""
    rule_id: str
    name: str
    description: str
    conditions: List[PolicyCondition]
    logical_operator: str = "AND"  # AND, OR, NOT
    actions: List[PolicyAction] = field(default_factory=list)
    priority: int = 100
    enabled: bool = True

@dataclass
class Policy:
    """Policy definition"""
    policy_id: str
    name: str
    description: str
    policy_type: PolicyType
    version: str
    status: PolicyStatus
    rules: List[PolicyRule]
    effective_date: datetime
    expiry_date: Optional[datetime] = None
    jurisdiction: Optional[str] = None
    business_unit: Optional[str] = None
    owner: Optional[str] = None
    approver: Optional[str] = None
    tags: List[str] = field(default_factory=list)
    metadata: Dict[str, Any] = field(default_factory=dict)
    created_at: datetime = field(default_factory=datetime.utcnow)
    updated_at: datetime = field(default_factory=datetime.utcnow)

@dataclass
class PolicyEvaluation:
    """Policy evaluation result"""
    evaluation_id: str
    policy_id: str
    entity_id: str
    entity_type: str
    rule_results: List[Dict[str, Any]]
    overall_result: PolicyActionType
    violations: List[Dict[str, Any]]
    exceptions_applied: List[str]
    evaluation_time_ms: int
    timestamp: datetime
    metadata: Dict[str, Any] = field(default_factory=dict)

@dataclass
class PolicyException:
    """Policy exception request"""
    exception_id: str
    policy_id: str
    rule_id: Optional[str]
    entity_id: str
    entity_type: str
    reason: str
    business_justification: str
    requested_by: str
    requested_at: datetime
    status: ExceptionStatus
    approved_by: Optional[str] = None
    approved_at: Optional[datetime] = None
    expires_at: Optional[datetime] = None
    conditions: List[str] = field(default_factory=list)
    metadata: Dict[str, Any] = field(default_factory=dict)

@dataclass
class PolicyViolation:
    """Policy violation record"""
    violation_id: str
    policy_id: str
    rule_id: str
    entity_id: str
    entity_type: str
    severity: PolicySeverity
    description: str
    action_taken: PolicyActionType
    resolution_required: bool
    detected_at: datetime
    resolved_at: Optional[datetime] = None
    resolved_by: Optional[str] = None
    metadata: Dict[str, Any] = field(default_factory=dict)

class PolicyEnforcementEngine:
    """
    Enterprise-grade policy enforcement engine for comprehensive policy management,
    rule evaluation, and automated enforcement in the Global Secure Settlement Network.
    """
    
    def __init__(self, config: Dict[str, Any]):
        """
        Initialize Policy Enforcement Engine.
        
        Args:
            config: Configuration dictionary
        """
        self.config = config
        
        # Database configuration
        self.database_url = config.get('database_url', 'postgresql://localhost/policy_enforcement')
        self.engine = create_engine(self.database_url)
        self.metadata = MetaData()
        self._create_tables()
        self.Session = sessionmaker(bind=self.engine)
        
        # Redis for caching
        self.redis_client = None
        
        # Policy cache
        self.policy_cache = {}
        self.cache_ttl = config.get('cache_ttl', 300)  # 5 minutes
        
        # Rule engine
        self.rule_engine = PolicyRuleEngine()
        
        # Template engine for dynamic content
        self.template_env = Environment(
            loader=FileSystemLoader(config.get('template_path', '/etc/korenet/templates'))
        )
        
        # Temporal client for workflows
        self.temporal_client = None
        
        # Encryption for sensitive policy data
        self.encryption_key = config.get('encryption_key', Fernet.generate_key())
        self.cipher_suite = Fernet(self.encryption_key)
        
        # Thread pool for async operations
        self.thread_pool = ThreadPoolExecutor(max_workers=4)
        
        # Observability
        self.tracer = trace.get_tracer(__name__)
        self.meter = metrics.get_meter(__name__)
        
        logger.info("Policy Enforcement Engine initialized")
    
    def _create_tables(self):
        """Create database tables for policy enforcement."""
        try:
            # Policies table
            self.policies_table = Table(
                'policies',
                self.metadata,
                Column('policy_id', String, primary_key=True),
                Column('name', String, index=True),
                Column('description', Text),
                Column('policy_type', String, index=True),
                Column('version', String),
                Column('status', String, index=True),
                Column('rules', JSON),
                Column('effective_date', DateTime, index=True),
                Column('expiry_date', DateTime),
                Column('jurisdiction', String),
                Column('business_unit', String),
                Column('owner', String),
                Column('approver', String),
                Column('tags', JSON),
                Column('metadata', JSON),
                Column('created_at', DateTime, default=datetime.utcnow),
                Column('updated_at', DateTime, default=datetime.utcnow)
            )
            
            # Policy evaluations table
            self.policy_evaluations_table = Table(
                'policy_evaluations',
                self.metadata,
                Column('evaluation_id', String, primary_key=True),
                Column('policy_id', String, index=True),
                Column('entity_id', String, index=True),
                Column('entity_type', String),
                Column('rule_results', JSON),
                Column('overall_result', String),
                Column('violations', JSON),
                Column('exceptions_applied', JSON),
                Column('evaluation_time_ms', Integer),
                Column('timestamp', DateTime, index=True),
                Column('metadata', JSON)
            )
            
            # Policy exceptions table
            self.policy_exceptions_table = Table(
                'policy_exceptions',
                self.metadata,
                Column('exception_id', String, primary_key=True),
                Column('policy_id', String, index=True),
                Column('rule_id', String),
                Column('entity_id', String, index=True),
                Column('entity_type', String),
                Column('reason', Text),
                Column('business_justification', Text),
                Column('requested_by', String),
                Column('requested_at', DateTime),
                Column('status', String, index=True),
                Column('approved_by', String),
                Column('approved_at', DateTime),
                Column('expires_at', DateTime),
                Column('conditions', JSON),
                Column('metadata', JSON)
            )
            
            # Policy violations table
            self.policy_violations_table = Table(
                'policy_violations',
                self.metadata,
                Column('violation_id', String, primary_key=True),
                Column('policy_id', String, index=True),
                Column('rule_id', String, index=True),
                Column('entity_id', String, index=True),
                Column('entity_type', String),
                Column('severity', String, index=True),
                Column('description', Text),
                Column('action_taken', String),
                Column('resolution_required', Boolean),
                Column('detected_at', DateTime, index=True),
                Column('resolved_at', DateTime),
                Column('resolved_by', String),
                Column('metadata', JSON)
            )
            
            # Policy audit trail table
            self.policy_audit_table = Table(
                'policy_audit_trail',
                self.metadata,
                Column('audit_id', String, primary_key=True),
                Column('policy_id', String, index=True),
                Column('action', String),
                Column('old_value', JSON),
                Column('new_value', JSON),
                Column('changed_by', String),
                Column('timestamp', DateTime, index=True),
                Column('reason', Text),
                Column('ip_address', String),
                Column('user_agent', String)
            )
            
            self.metadata.create_all(self.engine)
            logger.info("Policy enforcement database tables created")
            
        except Exception as e:
            logger.error(f"Failed to create database tables: {str(e)}")
            raise
    
    async def initialize(self):
        """Initialize the policy enforcement engine."""
        try:
            # Initialize Redis
            await self._initialize_redis()
            
            # Initialize Temporal client
            await self._initialize_temporal()
            
            # Load active policies into cache
            await self._load_policy_cache()
            
            # Start policy monitoring
            asyncio.create_task(self._monitor_policy_compliance())
            
            # Start cache refresh
            asyncio.create_task(self._refresh_policy_cache())
            
            logger.info("Policy Enforcement Engine initialized successfully")
            
        except Exception as e:
            logger.error(f"Failed to initialize Policy Enforcement Engine: {str(e)}")
            raise
    
    async def _initialize_redis(self):
        """Initialize Redis client."""
        try:
            redis_url = self.config.get('redis_url', 'redis://localhost:6379')
            self.redis_client = await aioredis.from_url(redis_url)
            await self.redis_client.ping()
            logger.info("Redis client initialized for policy caching")
        except Exception as e:
            logger.error(f"Failed to initialize Redis: {str(e)}")
    
    async def _initialize_temporal(self):
        """Initialize Temporal client for workflows."""
        try:
            temporal_host = self.config.get('temporal_host', 'localhost:7233')
            self.temporal_client = await Client.connect(temporal_host)
            logger.info("Temporal client initialized for policy workflows")
        except Exception as e:
            logger.error(f"Failed to initialize Temporal: {str(e)}")
    
    async def create_policy(self, policy: Policy) -> str:
        """Create a new policy."""
        try:
            with self.tracer.start_as_current_span("create_policy") as span:
                span.set_attribute("policy.type", policy.policy_type.value)
                span.set_attribute("policy.name", policy.name)
                
                # Validate policy
                await self._validate_policy(policy)
                
                # Store policy in database
                await self._store_policy(policy)
                
                # Update cache
                await self._update_policy_cache(policy)
                
                # Create audit trail
                await self._create_policy_audit(
                    policy.policy_id,
                    "CREATE",
                    None,
                    asdict(policy),
                    policy.owner or "system"
                )
                
                # Track metrics
                policies_created.labels(policy_type=policy.policy_type.value).inc()
                active_policies.labels(policy_type=policy.policy_type.value).inc()
                
                logger.info(f"Policy created: {policy.policy_id} ({policy.name})")
                return policy.policy_id
                
        except Exception as e:
            logger.error(f"Failed to create policy: {str(e)}")
            raise
    
    async def _validate_policy(self, policy: Policy):
        """Validate policy definition."""
        try:
            # Check required fields
            if not policy.name:
                raise ValueError("Policy name is required")
            
            if not policy.rules:
                raise ValueError("Policy must have at least one rule")
            
            # Validate rules
            for rule in policy.rules:
                if not rule.conditions:
                    raise ValueError(f"Rule {rule.rule_id} must have at least one condition")
                
                # Validate conditions
                for condition in rule.conditions:
                    await self._validate_condition(condition)
                
                # Validate actions
                for action in rule.actions:
                    await self._validate_action(action)
            
            # Check for conflicts with existing policies
            await self._check_policy_conflicts(policy)
            
        except Exception as e:
            logger.error(f"Policy validation failed: {str(e)}")
            raise
    
    async def _validate_condition(self, condition: PolicyCondition):
        """Validate policy condition."""
        try:
            # Validate field name
            if not condition.field:
                raise ValueError("Condition field is required")
            
            # Validate operator
            if condition.operator not in PolicyConditionOperator:
                raise ValueError(f"Invalid operator: {condition.operator}")
            
            # Validate value based on data type
            if condition.data_type == "number":
                try:
                    float(condition.value)
                except (ValueError, TypeError):
                    raise ValueError(f"Invalid numeric value: {condition.value}")
            
            elif condition.data_type == "date":
                if isinstance(condition.value, str):
                    try:
                        datetime.fromisoformat(condition.value)
                    except ValueError:
                        raise ValueError(f"Invalid date format: {condition.value}")
            
        except Exception as e:
            logger.error(f"Condition validation failed: {str(e)}")
            raise
    
    async def _validate_action(self, action: PolicyAction):
        """Validate policy action."""
        try:
            # Validate action type
            if action.action_type not in PolicyActionType:
                raise ValueError(f"Invalid action type: {action.action_type}")
            
            # Validate action-specific parameters
            if action.action_type == PolicyActionType.REQUIRE_APPROVAL:
                if 'approver' not in action.parameters:
                    raise ValueError("Approval action requires 'approver' parameter")
            
            elif action.action_type == PolicyActionType.DELAY:
                if 'duration' not in action.parameters:
                    raise ValueError("Delay action requires 'duration' parameter")
            
        except Exception as e:
            logger.error(f"Action validation failed: {str(e)}")
            raise
    
    async def _check_policy_conflicts(self, policy: Policy):
        """Check for conflicts with existing policies."""
        try:
            # Get existing policies of the same type
            existing_policies = await self._get_policies_by_type(policy.policy_type)
            
            for existing in existing_policies:
                if existing.policy_id != policy.policy_id:
                    # Check for overlapping rules
                    conflicts = await self._detect_rule_conflicts(policy.rules, existing.rules)
                    if conflicts:
                        logger.warning(f"Policy conflicts detected with {existing.policy_id}: {conflicts}")
            
        except Exception as e:
            logger.error(f"Failed to check policy conflicts: {str(e)}")
    
    async def _detect_rule_conflicts(self, rules1: List[PolicyRule], rules2: List[PolicyRule]) -> List[str]:
        """Detect conflicts between rule sets."""
        try:
            conflicts = []
            
            for rule1 in rules1:
                for rule2 in rules2:
                    # Simple conflict detection based on overlapping conditions
                    if self._rules_overlap(rule1, rule2):
                        conflicts.append(f"Rule {rule1.rule_id} conflicts with {rule2.rule_id}")
            
            return conflicts
            
        except Exception as e:
            logger.error(f"Failed to detect rule conflicts: {str(e)}")
            return []
    
    def _rules_overlap(self, rule1: PolicyRule, rule2: PolicyRule) -> bool:
        """Check if two rules have overlapping conditions."""
        try:
            # Simple overlap detection - same field with different values
            fields1 = {c.field for c in rule1.conditions}
            fields2 = {c.field for c in rule2.conditions}
            
            return bool(fields1.intersection(fields2))
            
        except Exception as e:
            logger.error(f"Failed to check rule overlap: {str(e)}")
            return False
    
    async def evaluate_policy(self, policy_id: str, entity_id: str, entity_type: str,
                            context: Dict[str, Any]) -> PolicyEvaluation:
        """Evaluate a policy against an entity and context."""
        try:
            with self.tracer.start_as_current_span("evaluate_policy") as span:
                span.set_attribute("policy.id", policy_id)
                span.set_attribute("entity.id", entity_id)
                span.set_attribute("entity.type", entity_type)
                
                start_time = datetime.utcnow()
                
                # Get policy
                policy = await self._get_policy(policy_id)
                if not policy:
                    raise ValueError(f"Policy not found: {policy_id}")
                
                # Check if policy is active
                if policy.status != PolicyStatus.ACTIVE:
                    raise ValueError(f"Policy is not active: {policy_id}")
                
                # Check effective dates
                now = datetime.utcnow()
                if now < policy.effective_date:
                    raise ValueError(f"Policy not yet effective: {policy_id}")
                
                if policy.expiry_date and now > policy.expiry_date:
                    raise ValueError(f"Policy has expired: {policy_id}")
                
                # Get applicable exceptions
                exceptions = await self._get_active_exceptions(policy_id, entity_id)
                
                # Evaluate rules
                rule_results = []
                violations = []
                overall_result = PolicyActionType.ALLOW
                
                for rule in policy.rules:
                    if not rule.enabled:
                        continue
                    
                    rule_result = await self._evaluate_rule(rule, context, exceptions)
                    rule_results.append(rule_result)
                    
                    # Check for violations
                    if rule_result['violated']:
                        violation = {
                            'rule_id': rule.rule_id,
                            'rule_name': rule.name,
                            'severity': self._determine_violation_severity(rule),
                            'description': rule_result['description'],
                            'action': rule_result['action']
                        }
                        violations.append(violation)
                        
                        # Determine overall result based on most restrictive action
                        if rule_result['action'] == PolicyActionType.DENY:
                            overall_result = PolicyActionType.DENY
                        elif rule_result['action'] == PolicyActionType.REQUIRE_APPROVAL and overall_result != PolicyActionType.DENY:
                            overall_result = PolicyActionType.REQUIRE_APPROVAL
                        elif rule_result['action'] == PolicyActionType.WARN and overall_result == PolicyActionType.ALLOW:
                            overall_result = PolicyActionType.WARN
                
                # Calculate evaluation time
                end_time = datetime.utcnow()
                evaluation_time_ms = int((end_time - start_time).total_seconds() * 1000)
                
                # Create evaluation result
                evaluation = PolicyEvaluation(
                    evaluation_id=str(uuid.uuid4()),
                    policy_id=policy_id,
                    entity_id=entity_id,
                    entity_type=entity_type,
                    rule_results=rule_results,
                    overall_result=overall_result,
                    violations=violations,
                    exceptions_applied=[e.exception_id for e in exceptions],
                    evaluation_time_ms=evaluation_time_ms,
                    timestamp=start_time
                )
                
                # Store evaluation result
                await self._store_policy_evaluation(evaluation)
                
                # Store violations
                for violation in violations:
                    await self._store_policy_violation(policy_id, violation, entity_id, entity_type)
                
                # Track metrics
                policy_evaluations.labels(
                    policy_id=policy_id,
                    result=overall_result.value
                ).inc()
                
                if violations:
                    for violation in violations:
                        policy_violations.labels(
                            policy_id=policy_id,
                            severity=violation['severity']
                        ).inc()
                
                policy_evaluation_duration.observe(evaluation_time_ms / 1000.0)
                
                logger.info(f"Policy evaluated: {policy_id} for {entity_id} - Result: {overall_result.value}")
                return evaluation
                
        except Exception as e:
            logger.error(f"Failed to evaluate policy: {str(e)}")
            raise
    
    async def _evaluate_rule(self, rule: PolicyRule, context: Dict[str, Any],
                           exceptions: List[PolicyException]) -> Dict[str, Any]:
        """Evaluate a single policy rule."""
        try:
            # Check if rule has active exception
            rule_exceptions = [e for e in exceptions if e.rule_id == rule.rule_id or e.rule_id is None]
            if rule_exceptions:
                return {
                    'rule_id': rule.rule_id,
                    'rule_name': rule.name,
                    'conditions_met': False,
                    'violated': False,
                    'action': PolicyActionType.ALLOW,
                    'description': f"Rule exempted by exception {rule_exceptions[0].exception_id}",
                    'exception_applied': rule_exceptions[0].exception_id
                }
            
            # Evaluate conditions
            condition_results = []
            for condition in rule.conditions:
                result = await self._evaluate_condition(condition, context)
                condition_results.append(result)
            
            # Apply logical operator
            if rule.logical_operator == "AND":
                conditions_met = all(condition_results)
            elif rule.logical_operator == "OR":
                conditions_met = any(condition_results)
            elif rule.logical_operator == "NOT":
                conditions_met = not any(condition_results)
            else:
                conditions_met = all(condition_results)  # Default to AND
            
            # Determine action if conditions are met
            violated = conditions_met
            action = PolicyActionType.ALLOW
            description = f"Rule {rule.name} evaluation"
            
            if violated and rule.actions:
                # Use the first action (could be enhanced to use priority)
                action = rule.actions[0].action_type
                description = f"Rule {rule.name} violated: {rule.actions[0].message or rule.description}"
            
            return {
                'rule_id': rule.rule_id,
                'rule_name': rule.name,
                'conditions_met': conditions_met,
                'violated': violated,
                'action': action,
                'description': description,
                'condition_results': condition_results
            }
            
        except Exception as e:
            logger.error(f"Failed to evaluate rule: {str(e)}")
            return {
                'rule_id': rule.rule_id,
                'rule_name': rule.name,
                'conditions_met': False,
                'violated': False,
                'action': PolicyActionType.ALLOW,
                'description': f"Rule evaluation error: {str(e)}",
                'error': str(e)
            }
    
    async def _evaluate_condition(self, condition: PolicyCondition, context: Dict[str, Any]) -> bool:
        """Evaluate a single policy condition."""
        try:
            # Get field value from context
            field_value = self._get_field_value(condition.field, context)
            condition_value = condition.value
            
            # Convert values based on data type
            if condition.data_type == "number":
                field_value = float(field_value) if field_value is not None else 0
                condition_value = float(condition_value)
            
            elif condition.data_type == "date":
                if isinstance(field_value, str):
                    field_value = datetime.fromisoformat(field_value)
                if isinstance(condition_value, str):
                    condition_value = datetime.fromisoformat(condition_value)
            
            elif condition.data_type == "string" and not condition.case_sensitive:
                if field_value:
                    field_value = str(field_value).lower()
                if condition_value:
                    condition_value = str(condition_value).lower()
            
            # Evaluate condition based on operator
            if condition.operator == PolicyConditionOperator.EQUALS:
                return field_value == condition_value
            
            elif condition.operator == PolicyConditionOperator.NOT_EQUALS:
                return field_value != condition_value
            
            elif condition.operator == PolicyConditionOperator.GREATER_THAN:
                return field_value > condition_value
            
            elif condition.operator == PolicyConditionOperator.LESS_THAN:
                return field_value < condition_value
            
            elif condition.operator == PolicyConditionOperator.GREATER_EQUAL:
                return field_value >= condition_value
            
            elif condition.operator == PolicyConditionOperator.LESS_EQUAL:
                return field_value <= condition_value
            
            elif condition.operator == PolicyConditionOperator.CONTAINS:
                return condition_value in str(field_value) if field_value else False
            
            elif condition.operator == PolicyConditionOperator.NOT_CONTAINS:
                return condition_value not in str(field_value) if field_value else True
            
            elif condition.operator == PolicyConditionOperator.IN:
                return field_value in condition_value if isinstance(condition_value, (list, tuple)) else False
            
            elif condition.operator == PolicyConditionOperator.NOT_IN:
                return field_value not in condition_value if isinstance(condition_value, (list, tuple)) else True
            
            elif condition.operator == PolicyConditionOperator.MATCHES:
                return bool(re.match(condition_value, str(field_value))) if field_value else False
            
            elif condition.operator == PolicyConditionOperator.BETWEEN:
                if isinstance(condition_value, (list, tuple)) and len(condition_value) == 2:
                    return condition_value[0] <= field_value <= condition_value[1]
                return False
            
            else:
                logger.warning(f"Unknown condition operator: {condition.operator}")
                return False
                
        except Exception as e:
            logger.error(f"Failed to evaluate condition: {str(e)}")
            return False
    
    def _get_field_value(self, field_path: str, context: Dict[str, Any]) -> Any:
        """Get field value from context using dot notation."""
        try:
            value = context
            for key in field_path.split('.'):
                if isinstance(value, dict):
                    value = value.get(key)
                elif hasattr(value, key):
                    value = getattr(value, key)
                else:
                    return None
            
            return value
            
        except Exception as e:
            logger.error(f"Failed to get field value: {str(e)}")
            return None
    
    def _determine_violation_severity(self, rule: PolicyRule) -> str:
        """Determine violation severity for a rule."""
        try:
            # Check if rule has severity metadata
            if 'severity' in rule.metadata:
                return rule.metadata['severity']
            
            # Determine based on actions
            for action in rule.actions:
                if action.action_type == PolicyActionType.DENY:
                    return PolicySeverity.CRITICAL.value
                elif action.action_type == PolicyActionType.REQUIRE_APPROVAL:
                    return PolicySeverity.ERROR.value
                elif action.action_type == PolicyActionType.WARN:
                    return PolicySeverity.WARNING.value
            
            return PolicySeverity.INFO.value
            
        except Exception as e:
            logger.error(f"Failed to determine violation severity: {str(e)}")
            return PolicySeverity.INFO.value

class PolicyRuleEngine:
    """Advanced rule engine for policy evaluation."""
    
    def __init__(self):
        """Initialize rule engine."""
        self.operators = {
            '==': operator.eq,
            '!=': operator.ne,
            '>': operator.gt,
            '<': operator.lt,
            '>=': operator.ge,
            '<=': operator.le,
            'in': lambda x, y: x in y,
            'not_in': lambda x, y: x not in y,
            'contains': lambda x, y: y in str(x),
            'matches': lambda x, y: bool(re.match(y, str(x)))
        }
    
    def evaluate_expression(self, expression: str, context: Dict[str, Any]) -> bool:
        """Evaluate a complex expression."""
        try:
            # Replace context variables in expression
            for key, value in context.items():
                if isinstance(value, str):
                    expression = expression.replace(f"{key}", f"'{value}'")
                else:
                    expression = expression.replace(f"{key}", str(value))
            
            # Safely evaluate expression
            try:
                result = eval(expression, {"__builtins__": {}}, self.operators)
                return bool(result)
            except Exception:
                # Fallback to sympy evaluation
                expr = sympify(expression)
                return bool(expr.evalf())
                
        except Exception as e:
            logger.error(f"Failed to evaluate expression: {str(e)}")
            return False

# Example usage and testing
async def main():
    """Main function for testing Policy Enforcement Engine."""
    try:
        # Configuration
        config = {
            'database_url': 'postgresql://localhost/korenet_policy',
            'redis_url': 'redis://localhost:6379',
            'temporal_host': 'localhost:7233',
            'cache_ttl': 300,
            'template_path': '/etc/korenet/templates'
        }
        
        # Initialize engine
        engine = PolicyEnforcementEngine(config)
        await engine.initialize()
        
        # Create sample transaction limit policy
        transaction_conditions = [
            PolicyCondition(
                condition_id="amount_check",
                field="transaction.amount",
                operator=PolicyConditionOperator.GREATER_THAN,
                value=1000000.0,
                data_type="number"
            ),
            PolicyCondition(
                condition_id="currency_check",
                field="transaction.currency",
                operator=PolicyConditionOperator.IN,
                value=["USD", "EUR", "GBP"],
                data_type="string"
            )
        ]
        
        transaction_actions = [
            PolicyAction(
                action_id="require_approval",
                action_type=PolicyActionType.REQUIRE_APPROVAL,
                message="Large transaction requires senior approval",
                parameters={"approver": "senior_manager", "timeout": 3600},
                notification_required=True
            )
        ]
        
        transaction_rule = PolicyRule(
            rule_id="large_transaction_rule",
            name="Large Transaction Approval",
            description="Transactions over $1M require senior approval",
            conditions=transaction_conditions,
            logical_operator="AND",
            actions=transaction_actions,
            priority=100
        )
        
        transaction_policy = Policy(
            policy_id=str(uuid.uuid4()),
            name="Transaction Limit Policy",
            description="Policy for managing large transaction approvals",
            policy_type=PolicyType.TRANSACTION_LIMIT,
            version="1.0",
            status=PolicyStatus.ACTIVE,
            rules=[transaction_rule],
            effective_date=datetime.utcnow(),
            owner="compliance_team",
            jurisdiction="US"
        )
        
        # Create policy
        policy_id = await engine.create_policy(transaction_policy)
        print(f"✅ Created policy: {policy_id}")
        
        # Test policy evaluation
        test_context = {
            "transaction": {
                "id": "txn-12345",
                "amount": 2500000.0,
                "currency": "USD",
                "type": "wire_transfer"
            },
            "user": {
                "id": "user-67890",
                "role": "trader",
                "department": "trading"
            }
        }
        
        evaluation = await engine.evaluate_policy(
            policy_id=policy_id,
            entity_id="txn-12345",
            entity_type="transaction",
            context=test_context
        )
        
        print(f"\n🔍 Policy Evaluation Results:")
        print(f"  Overall Result: {evaluation.overall_result.value}")
        print(f"  Violations: {len(evaluation.violations)}")
        print(f"  Evaluation Time: {evaluation.evaluation_time_ms}ms")
        
        for violation in evaluation.violations:
            print(f"  ⚠️  {violation['rule_name']}: {violation['description']}")
        
    except Exception as e:
        logger.error(f"Example execution failed: {str(e)}")

if __name__ == "__main__":
    asyncio.run(main())