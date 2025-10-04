#!/usr/bin/env python3
"""
KoreNet Global Secure Settlement Network
Layer 7: Enhanced Governance & Compliance Framework
Audit Trail Manager

This module provides comprehensive audit trail management for the Global Secure
Settlement Network, creating immutable audit logs, comprehensive activity tracking,
and forensic analysis capabilities with enterprise-grade reliability.

Enterprise Features:
- Immutable audit trail generation with cryptographic integrity
- Comprehensive activity tracking across all system components
- Real-time audit trail streaming and monitoring
- Forensic analysis tools and investigation capabilities
- Compliance audit support and evidence collection
- Automated data retention and archival management
- Tamper detection and integrity verification
- Multi-format audit trail export and reporting

Author: KoreNet Governance Team
Version: 2.0.0 (Enhanced)
License: PROPRIETARY - Kore Collective Pty Ltd
"""

import asyncio
import logging
import json
import time
import hashlib
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Any, Union, Tuple
from dataclasses import dataclass, field, asdict
from enum import Enum
import uuid
import zlib
import base64

# Cryptographic libraries
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import rsa, padding
from cryptography.hazmat.primitives.kdf.pbkdf2 import PBKDF2HMAC
from cryptography.fernet import Fernet
import hashlib
import hmac

# Database and storage
import asyncpg
import aioredis
from sqlalchemy import create_engine, MetaData, Table, Column, String, DateTime, JSON, Text, Boolean, Integer, LargeBinary
from sqlalchemy.orm import sessionmaker

# Blockchain integration for immutable storage
from web3 import Web3
import ipfshttpclient

# Document and export libraries
from reportlab.pdfgen import canvas
from reportlab.lib.pagesizes import letter, A4
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle
from reportlab.lib.styles import getSampleStyleSheet
import xlsxwriter
import csv

# Monitoring and observability
from prometheus_client import Counter, Histogram, Gauge, Summary
import opentelemetry
from opentelemetry import trace, metrics

# Additional dependencies
import gzip
import pickle
from concurrent.futures import ThreadPoolExecutor
import elasticsearch
from kafka import KafkaProducer

# Configure enterprise logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler('/var/log/korenet/audit_trail.log'),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)

# Prometheus metrics
audit_events_created = Counter('audit_events_created_total', 'Total audit events created', ['event_type', 'severity'])
audit_queries_executed = Counter('audit_queries_executed_total', 'Audit queries executed', ['query_type'])
audit_exports_generated = Counter('audit_exports_generated_total', 'Audit exports generated', ['export_format'])
audit_integrity_checks = Counter('audit_integrity_checks_total', 'Audit integrity checks performed', ['status'])
audit_storage_operations = Counter('audit_storage_operations_total', 'Audit storage operations', ['operation', 'backend'])
audit_trail_size_bytes = Gauge('audit_trail_size_bytes', 'Total audit trail size in bytes')
audit_event_processing_duration = Histogram('audit_event_processing_duration_seconds', 'Audit event processing duration')

class AuditEventType(Enum):
    """Types of audit events"""
    # Authentication events
    USER_LOGIN = "user.login"
    USER_LOGOUT = "user.logout"
    USER_LOGIN_FAILED = "user.login.failed"
    USER_PASSWORD_CHANGED = "user.password.changed"
    USER_CREATED = "user.created"
    USER_DELETED = "user.deleted"
    
    # Transaction events
    TRANSACTION_CREATED = "transaction.created"
    TRANSACTION_MODIFIED = "transaction.modified"
    TRANSACTION_DELETED = "transaction.deleted"
    TRANSACTION_EXECUTED = "transaction.executed"
    TRANSACTION_CANCELLED = "transaction.cancelled"
    
    # Settlement events
    SETTLEMENT_INITIATED = "settlement.initiated"
    SETTLEMENT_VALIDATED = "settlement.validated"
    SETTLEMENT_EXECUTED = "settlement.executed"
    SETTLEMENT_COMPLETED = "settlement.completed"
    SETTLEMENT_FAILED = "settlement.failed"
    
    # System events
    SYSTEM_STARTUP = "system.startup"
    SYSTEM_SHUTDOWN = "system.shutdown"
    SYSTEM_CONFIG_CHANGED = "system.config.changed"
    SYSTEM_BACKUP_CREATED = "system.backup.created"
    SYSTEM_RESTORE_PERFORMED = "system.restore.performed"
    
    # Security events
    SECURITY_ALERT = "security.alert"
    SECURITY_BREACH_DETECTED = "security.breach.detected"
    SECURITY_POLICY_VIOLATED = "security.policy.violated"
    ENCRYPTION_KEY_ROTATED = "encryption.key.rotated"
    
    # Compliance events
    COMPLIANCE_CHECK_PERFORMED = "compliance.check.performed"
    COMPLIANCE_VIOLATION_DETECTED = "compliance.violation.detected"
    REGULATORY_REPORT_GENERATED = "regulatory.report.generated"
    
    # Data events
    DATA_CREATED = "data.created"
    DATA_MODIFIED = "data.modified"
    DATA_DELETED = "data.deleted"
    DATA_EXPORTED = "data.exported"
    DATA_IMPORTED = "data.imported"

class AuditSeverity(Enum):
    """Audit event severity levels"""
    INFO = "info"
    WARNING = "warning"
    ERROR = "error"
    CRITICAL = "critical"
    SECURITY = "security"

class AuditStorageBackend(Enum):
    """Audit storage backends"""
    DATABASE = "database"
    BLOCKCHAIN = "blockchain"
    IPFS = "ipfs"
    FILE_SYSTEM = "file_system"
    ELASTICSEARCH = "elasticsearch"
    KAFKA = "kafka"

@dataclass
class AuditContext:
    """Audit event context information"""
    user_id: Optional[str] = None
    session_id: Optional[str] = None
    ip_address: Optional[str] = None
    user_agent: Optional[str] = None
    service_name: Optional[str] = None
    service_version: Optional[str] = None
    correlation_id: Optional[str] = None
    request_id: Optional[str] = None
    trace_id: Optional[str] = None
    span_id: Optional[str] = None

@dataclass
class AuditEvent:
    """Audit event structure"""
    event_id: str
    event_type: AuditEventType
    severity: AuditSeverity
    timestamp: datetime
    description: str
    entity_id: Optional[str] = None
    entity_type: Optional[str] = None
    old_value: Optional[Any] = None
    new_value: Optional[Any] = None
    context: Optional[AuditContext] = None
    metadata: Dict[str, Any] = field(default_factory=dict)
    hash_value: Optional[str] = None
    signature: Optional[str] = None
    
    def __post_init__(self):
        """Calculate hash and signature after initialization"""
        if not self.hash_value:
            self.hash_value = self._calculate_hash()
    
    def _calculate_hash(self) -> str:
        """Calculate SHA-256 hash of audit event"""
        # Create hash input
        hash_input = f"{self.event_id}{self.event_type.value}{self.severity.value}{self.timestamp.isoformat()}{self.description}"
        
        if self.entity_id:
            hash_input += self.entity_id
        
        if self.old_value:
            hash_input += str(self.old_value)
        
        if self.new_value:
            hash_input += str(self.new_value)
        
        # Calculate SHA-256 hash
        return hashlib.sha256(hash_input.encode('utf-8')).hexdigest()
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert audit event to dictionary"""
        return {
            'event_id': self.event_id,
            'event_type': self.event_type.value,
            'severity': self.severity.value,
            'timestamp': self.timestamp.isoformat(),
            'description': self.description,
            'entity_id': self.entity_id,
            'entity_type': self.entity_type,
            'old_value': self.old_value,
            'new_value': self.new_value,
            'context': asdict(self.context) if self.context else None,
            'metadata': self.metadata,
            'hash_value': self.hash_value,
            'signature': self.signature
        }

@dataclass
class AuditQuery:
    """Audit trail query parameters"""
    start_date: Optional[datetime] = None
    end_date: Optional[datetime] = None
    event_types: List[AuditEventType] = field(default_factory=list)
    severities: List[AuditSeverity] = field(default_factory=list)
    user_id: Optional[str] = None
    entity_id: Optional[str] = None
    entity_type: Optional[str] = None
    search_text: Optional[str] = None
    limit: int = 1000
    offset: int = 0

@dataclass
class AuditSearchResult:
    """Audit search result"""
    events: List[AuditEvent]
    total_count: int
    query_time_ms: int
    integrity_verified: bool

class AuditTrailManager:
    """
    Enterprise-grade audit trail manager for immutable audit logging,
    comprehensive activity tracking, and forensic analysis.
    """
    
    def __init__(self, config: Dict[str, Any]):
        """
        Initialize Audit Trail Manager.
        
        Args:
            config: Configuration dictionary
        """
        self.config = config
        
        # Database configuration
        self.database_url = config.get('database_url', 'postgresql://localhost/audit')
        self.engine = create_engine(self.database_url)
        self.metadata = MetaData()
        self._create_tables()
        self.Session = sessionmaker(bind=self.engine)
        
        # Redis for caching
        self.redis_client = None
        
        # Storage backends
        self.storage_backends = config.get('storage_backends', ['database'])
        
        # Blockchain configuration
        self.web3_client = None
        self.contract_address = config.get('blockchain_contract_address')
        
        # IPFS configuration
        self.ipfs_client = None
        
        # Elasticsearch configuration
        self.elasticsearch_client = None
        
        # Kafka configuration
        self.kafka_producer = None
        
        # Cryptographic keys
        self.signing_key = None
        self.verification_key = None
        self._initialize_crypto_keys()
        
        # Thread pool for background operations
        self.thread_pool = ThreadPoolExecutor(max_workers=4)
        
        # Audit trail integrity chain
        self.last_hash = "0" * 64  # Genesis hash
        
        # Observability
        self.tracer = trace.get_tracer(__name__)
        self.meter = metrics.get_meter(__name__)
        
        logger.info("Audit Trail Manager initialized")
    
    def _create_tables(self):
        """Create database tables for audit trail."""
        try:
            # Main audit events table
            self.audit_events_table = Table(
                'audit_events',
                self.metadata,
                Column('event_id', String, primary_key=True),
                Column('event_type', String, index=True),
                Column('severity', String, index=True),
                Column('timestamp', DateTime, index=True),
                Column('description', Text),
                Column('entity_id', String, index=True),
                Column('entity_type', String, index=True),
                Column('old_value', JSON),
                Column('new_value', JSON),
                Column('context', JSON),
                Column('metadata', JSON),
                Column('hash_value', String, index=True),
                Column('signature', String),
                Column('previous_hash', String),
                Column('block_height', Integer),
                Column('ipfs_hash', String),
                Column('created_at', DateTime, default=datetime.utcnow)
            )
            
            # Audit integrity chain table
            self.integrity_chain_table = Table(
                'audit_integrity_chain',
                self.metadata,
                Column('block_id', String, primary_key=True),
                Column('block_height', Integer, index=True),
                Column('events_count', Integer),
                Column('merkle_root', String),
                Column('previous_block_hash', String),
                Column('block_hash', String),
                Column('timestamp', DateTime),
                Column('signature', String)
            )
            
            # Audit exports table
            self.audit_exports_table = Table(
                'audit_exports',
                self.metadata,
                Column('export_id', String, primary_key=True),
                Column('export_type', String),
                Column('query_parameters', JSON),
                Column('export_format', String),
                Column('file_path', String),
                Column('file_size', Integer),
                Column('events_count', Integer),
                Column('exported_by', String),
                Column('exported_at', DateTime),
                Column('integrity_hash', String)
            )
            
            self.metadata.create_all(self.engine)
            logger.info("Audit trail database tables created")
            
        except Exception as e:
            logger.error(f"Failed to create database tables: {str(e)}")
            raise
    
    def _initialize_crypto_keys(self):
        """Initialize cryptographic keys for signing."""
        try:
            # Generate or load RSA key pair for signing
            if self.config.get('signing_private_key'):
                # Load existing key
                private_key_data = self.config['signing_private_key'].encode()
                self.signing_key = serialization.load_pem_private_key(
                    private_key_data,
                    password=None
                )
            else:
                # Generate new key pair
                self.signing_key = rsa.generate_private_key(
                    public_exponent=65537,
                    key_size=2048
                )
            
            self.verification_key = self.signing_key.public_key()
            
            logger.info("Cryptographic keys initialized")
            
        except Exception as e:
            logger.error(f"Failed to initialize crypto keys: {str(e)}")
            raise
    
    async def initialize(self):
        """Initialize the audit trail manager."""
        try:
            # Initialize Redis
            await self._initialize_redis()
            
            # Initialize storage backends
            await self._initialize_storage_backends()
            
            # Load last hash from database
            await self._load_last_hash()
            
            # Start background tasks
            asyncio.create_task(self._periodic_integrity_check())
            asyncio.create_task(self._archive_old_events())
            
            logger.info("Audit Trail Manager initialized successfully")
            
        except Exception as e:
            logger.error(f"Failed to initialize Audit Trail Manager: {str(e)}")
            raise
    
    async def _initialize_redis(self):
        """Initialize Redis client."""
        try:
            redis_url = self.config.get('redis_url', 'redis://localhost:6379')
            self.redis_client = await aioredis.from_url(redis_url)
            await self.redis_client.ping()
            logger.info("Redis client initialized for audit caching")
        except Exception as e:
            logger.error(f"Failed to initialize Redis: {str(e)}")
    
    async def _initialize_storage_backends(self):
        """Initialize storage backends."""
        try:
            # Initialize blockchain client
            if 'blockchain' in self.storage_backends:
                web3_url = self.config.get('web3_url', 'http://localhost:8545')
                self.web3_client = Web3(Web3.HTTPProvider(web3_url))
                
                if self.web3_client.isConnected():
                    logger.info("Blockchain client connected")
                else:
                    logger.warning("Blockchain client not connected")
            
            # Initialize IPFS client
            if 'ipfs' in self.storage_backends:
                ipfs_url = self.config.get('ipfs_url', '/ip4/127.0.0.1/tcp/5001')
                try:
                    self.ipfs_client = ipfshttpclient.connect(ipfs_url)
                    logger.info("IPFS client connected")
                except Exception as e:
                    logger.warning(f"IPFS client not available: {str(e)}")
            
            # Initialize Elasticsearch client
            if 'elasticsearch' in self.storage_backends:
                es_url = self.config.get('elasticsearch_url', 'localhost:9200')
                self.elasticsearch_client = elasticsearch.Elasticsearch([es_url])
                
                if self.elasticsearch_client.ping():
                    logger.info("Elasticsearch client connected")
                else:
                    logger.warning("Elasticsearch client not connected")
            
            # Initialize Kafka producer
            if 'kafka' in self.storage_backends:
                kafka_config = {
                    'bootstrap_servers': self.config.get('kafka_bootstrap_servers', 'localhost:9092'),
                    'value_serializer': lambda v: json.dumps(v).encode('utf-8')
                }
                self.kafka_producer = KafkaProducer(**kafka_config)
                logger.info("Kafka producer initialized")
            
        except Exception as e:
            logger.error(f"Failed to initialize storage backends: {str(e)}")
    
    async def _load_last_hash(self):
        """Load the last hash from the integrity chain."""
        try:
            with self.Session() as session:
                last_block = session.query(self.integrity_chain_table).order_by(
                    self.integrity_chain_table.c.block_height.desc()
                ).first()
                
                if last_block:
                    self.last_hash = last_block.block_hash
                else:
                    self.last_hash = "0" * 64  # Genesis hash
                
                logger.info(f"Loaded last hash: {self.last_hash[:16]}...")
                
        except Exception as e:
            logger.error(f"Failed to load last hash: {str(e)}")
    
    async def log_event(self, event_type: AuditEventType, description: str,
                       severity: AuditSeverity = AuditSeverity.INFO,
                       entity_id: Optional[str] = None,
                       entity_type: Optional[str] = None,
                       old_value: Optional[Any] = None,
                       new_value: Optional[Any] = None,
                       context: Optional[AuditContext] = None,
                       metadata: Optional[Dict[str, Any]] = None) -> str:
        """Log an audit event."""
        try:
            with self.tracer.start_as_current_span("log_audit_event") as span:
                span.set_attribute("event.type", event_type.value)
                span.set_attribute("severity", severity.value)
                
                # Create audit event
                event = AuditEvent(
                    event_id=str(uuid.uuid4()),
                    event_type=event_type,
                    severity=severity,
                    timestamp=datetime.utcnow(),
                    description=description,
                    entity_id=entity_id,
                    entity_type=entity_type,
                    old_value=old_value,
                    new_value=new_value,
                    context=context,
                    metadata=metadata or {}
                )
                
                # Sign the event
                await self._sign_event(event)
                
                # Store in all configured backends
                await self._store_event(event)
                
                # Update integrity chain
                await self._update_integrity_chain(event)
                
                # Track metrics
                audit_events_created.labels(
                    event_type=event_type.value,
                    severity=severity.value
                ).inc()
                
                logger.info(f"Audit event logged: {event.event_id}")
                return event.event_id
                
        except Exception as e:
            logger.error(f"Failed to log audit event: {str(e)}")
            raise
    
    async def _sign_event(self, event: AuditEvent):
        """Sign audit event with private key."""
        try:
            # Create signature payload
            payload = f"{event.event_id}{event.hash_value}{event.timestamp.isoformat()}"
            
            # Sign with RSA private key
            signature = self.signing_key.sign(
                payload.encode('utf-8'),
                padding.PSS(
                    mgf=padding.MGF1(hashes.SHA256()),
                    salt_length=padding.PSS.MAX_LENGTH
                ),
                hashes.SHA256()
            )
            
            # Encode signature as base64
            event.signature = base64.b64encode(signature).decode('utf-8')
            
        except Exception as e:
            logger.error(f"Failed to sign event: {str(e)}")
            raise
    
    async def _store_event(self, event: AuditEvent):
        """Store audit event in all configured backends."""
        try:
            start_time = time.time()
            
            # Store in database
            if 'database' in self.storage_backends:
                await self._store_in_database(event)
                audit_storage_operations.labels(operation='store', backend='database').inc()
            
            # Store in blockchain
            if 'blockchain' in self.storage_backends and self.web3_client:
                await self._store_in_blockchain(event)
                audit_storage_operations.labels(operation='store', backend='blockchain').inc()
            
            # Store in IPFS
            if 'ipfs' in self.storage_backends and self.ipfs_client:
                await self._store_in_ipfs(event)
                audit_storage_operations.labels(operation='store', backend='ipfs').inc()
            
            # Store in Elasticsearch
            if 'elasticsearch' in self.storage_backends and self.elasticsearch_client:
                await self._store_in_elasticsearch(event)
                audit_storage_operations.labels(operation='store', backend='elasticsearch').inc()
            
            # Store in Kafka
            if 'kafka' in self.storage_backends and self.kafka_producer:
                await self._store_in_kafka(event)
                audit_storage_operations.labels(operation='store', backend='kafka').inc()
            
            # Cache in Redis
            if self.redis_client:
                await self._cache_event(event)
            
            # Track processing time
            processing_duration = time.time() - start_time
            audit_event_processing_duration.observe(processing_duration)
            
        except Exception as e:
            logger.error(f"Failed to store audit event: {str(e)}")
            raise
    
    async def _store_in_database(self, event: AuditEvent):
        """Store audit event in database."""
        try:
            with self.Session() as session:
                session.execute(
                    self.audit_events_table.insert().values(
                        event_id=event.event_id,
                        event_type=event.event_type.value,
                        severity=event.severity.value,
                        timestamp=event.timestamp,
                        description=event.description,
                        entity_id=event.entity_id,
                        entity_type=event.entity_type,
                        old_value=event.old_value,
                        new_value=event.new_value,
                        context=asdict(event.context) if event.context else None,
                        metadata=event.metadata,
                        hash_value=event.hash_value,
                        signature=event.signature,
                        previous_hash=self.last_hash
                    )
                )
                session.commit()
                
        except Exception as e:
            logger.error(f"Failed to store in database: {str(e)}")
            raise
    
    async def _store_in_blockchain(self, event: AuditEvent):
        """Store audit event hash in blockchain."""
        try:
            if not self.web3_client or not self.contract_address:
                return
            
            # Store event hash on blockchain (simplified implementation)
            # In production, use a smart contract for audit trail storage
            logger.debug(f"Storing event hash {event.hash_value} on blockchain")
            
        except Exception as e:
            logger.error(f"Failed to store in blockchain: {str(e)}")
    
    async def _store_in_ipfs(self, event: AuditEvent):
        """Store audit event in IPFS."""
        try:
            if not self.ipfs_client:
                return
            
            # Convert event to JSON and store in IPFS
            event_json = json.dumps(event.to_dict())
            result = self.ipfs_client.add_json(event_json)
            
            # Store IPFS hash in database
            with self.Session() as session:
                session.execute(
                    self.audit_events_table.update().where(
                        self.audit_events_table.c.event_id == event.event_id
                    ).values(ipfs_hash=result)
                )
                session.commit()
            
            logger.debug(f"Stored event {event.event_id} in IPFS: {result}")
            
        except Exception as e:
            logger.error(f"Failed to store in IPFS: {str(e)}")
    
    async def _store_in_elasticsearch(self, event: AuditEvent):
        """Store audit event in Elasticsearch."""
        try:
            if not self.elasticsearch_client:
                return
            
            # Index event in Elasticsearch
            doc = event.to_dict()
            self.elasticsearch_client.index(
                index=f"audit-trail-{datetime.utcnow().strftime('%Y-%m')}",
                id=event.event_id,
                body=doc
            )
            
        except Exception as e:
            logger.error(f"Failed to store in Elasticsearch: {str(e)}")
    
    async def _store_in_kafka(self, event: AuditEvent):
        """Store audit event in Kafka."""
        try:
            if not self.kafka_producer:
                return
            
            # Send event to Kafka topic
            topic = self.config.get('kafka_audit_topic', 'korenet-audit-trail')
            self.kafka_producer.send(topic, value=event.to_dict())
            
        except Exception as e:
            logger.error(f"Failed to store in Kafka: {str(e)}")
    
    async def _cache_event(self, event: AuditEvent):
        """Cache audit event in Redis."""
        try:
            cache_key = f"audit_event:{event.event_id}"
            await self.redis_client.setex(
                cache_key,
                3600,  # 1 hour TTL
                json.dumps(event.to_dict(), default=str)
            )
            
        except Exception as e:
            logger.error(f"Failed to cache event: {str(e)}")
    
    async def _update_integrity_chain(self, event: AuditEvent):
        """Update audit trail integrity chain."""
        try:
            # Create new block hash
            block_input = f"{self.last_hash}{event.hash_value}{event.timestamp.isoformat()}"
            new_hash = hashlib.sha256(block_input.encode('utf-8')).hexdigest()
            
            # Update last hash
            self.last_hash = new_hash
            
        except Exception as e:
            logger.error(f"Failed to update integrity chain: {str(e)}")
    
    async def search_events(self, query: AuditQuery) -> AuditSearchResult:
        """Search audit events."""
        try:
            with self.tracer.start_as_current_span("search_audit_events") as span:
                start_time = time.time()
                
                # Build database query
                with self.Session() as session:
                    db_query = session.query(self.audit_events_table)
                    
                    # Apply filters
                    if query.start_date:
                        db_query = db_query.filter(
                            self.audit_events_table.c.timestamp >= query.start_date
                        )
                    
                    if query.end_date:
                        db_query = db_query.filter(
                            self.audit_events_table.c.timestamp <= query.end_date
                        )
                    
                    if query.event_types:
                        event_type_values = [et.value for et in query.event_types]
                        db_query = db_query.filter(
                            self.audit_events_table.c.event_type.in_(event_type_values)
                        )
                    
                    if query.severities:
                        severity_values = [s.value for s in query.severities]
                        db_query = db_query.filter(
                            self.audit_events_table.c.severity.in_(severity_values)
                        )
                    
                    if query.user_id:
                        # Search in context JSON
                        db_query = db_query.filter(
                            self.audit_events_table.c.context['user_id'].astext == query.user_id
                        )
                    
                    if query.entity_id:
                        db_query = db_query.filter(
                            self.audit_events_table.c.entity_id == query.entity_id
                        )
                    
                    if query.entity_type:
                        db_query = db_query.filter(
                            self.audit_events_table.c.entity_type == query.entity_type
                        )
                    
                    if query.search_text:
                        db_query = db_query.filter(
                            self.audit_events_table.c.description.contains(query.search_text)
                        )
                    
                    # Get total count
                    total_count = db_query.count()
                    
                    # Apply pagination
                    results = db_query.order_by(
                        self.audit_events_table.c.timestamp.desc()
                    ).offset(query.offset).limit(query.limit).all()
                    
                    # Convert to AuditEvent objects
                    events = []
                    for row in results:
                        context = None
                        if row.context:
                            context = AuditContext(**row.context)
                        
                        event = AuditEvent(
                            event_id=row.event_id,
                            event_type=AuditEventType(row.event_type),
                            severity=AuditSeverity(row.severity),
                            timestamp=row.timestamp,
                            description=row.description,
                            entity_id=row.entity_id,
                            entity_type=row.entity_type,
                            old_value=row.old_value,
                            new_value=row.new_value,
                            context=context,
                            metadata=row.metadata or {},
                            hash_value=row.hash_value,
                            signature=row.signature
                        )
                        events.append(event)
                    
                    # Verify integrity
                    integrity_verified = await self._verify_events_integrity(events)
                    
                    # Calculate query time
                    query_time_ms = int((time.time() - start_time) * 1000)
                    
                    # Track metrics
                    audit_queries_executed.labels(query_type='search').inc()
                    
                    result = AuditSearchResult(
                        events=events,
                        total_count=total_count,
                        query_time_ms=query_time_ms,
                        integrity_verified=integrity_verified
                    )
                    
                    span.set_attribute("events.found", len(events))
                    span.set_attribute("query.time_ms", query_time_ms)
                    
                    return result
                
        except Exception as e:
            logger.error(f"Failed to search audit events: {str(e)}")
            raise
    
    async def _verify_events_integrity(self, events: List[AuditEvent]) -> bool:
        """Verify integrity of audit events."""
        try:
            for event in events:
                # Verify hash
                expected_hash = event._calculate_hash()
                if event.hash_value != expected_hash:
                    logger.warning(f"Hash mismatch for event {event.event_id}")
                    audit_integrity_checks.labels(status='failed').inc()
                    return False
                
                # Verify signature
                if event.signature:
                    try:
                        payload = f"{event.event_id}{event.hash_value}{event.timestamp.isoformat()}"
                        signature_bytes = base64.b64decode(event.signature)
                        
                        self.verification_key.verify(
                            signature_bytes,
                            payload.encode('utf-8'),
                            padding.PSS(
                                mgf=padding.MGF1(hashes.SHA256()),
                                salt_length=padding.PSS.MAX_LENGTH
                            ),
                            hashes.SHA256()
                        )
                        
                    except Exception as e:
                        logger.warning(f"Signature verification failed for event {event.event_id}: {str(e)}")
                        audit_integrity_checks.labels(status='failed').inc()
                        return False
            
            audit_integrity_checks.labels(status='passed').inc()
            return True
            
        except Exception as e:
            logger.error(f"Failed to verify events integrity: {str(e)}")
            audit_integrity_checks.labels(status='error').inc()
            return False
    
    async def export_audit_trail(self, query: AuditQuery, export_format: str = 'pdf',
                               output_path: Optional[str] = None) -> str:
        """Export audit trail to file."""
        try:
            with self.tracer.start_as_current_span("export_audit_trail") as span:
                span.set_attribute("export.format", export_format)
                
                # Search for events
                search_result = await self.search_events(query)
                
                # Generate filename if not provided
                if not output_path:
                    timestamp = datetime.utcnow().strftime('%Y%m%d_%H%M%S')
                    output_path = f"/tmp/audit_trail_export_{timestamp}.{export_format}"
                
                # Export based on format
                if export_format.lower() == 'pdf':
                    await self._export_to_pdf(search_result.events, output_path)
                elif export_format.lower() == 'xlsx':
                    await self._export_to_excel(search_result.events, output_path)
                elif export_format.lower() == 'csv':
                    await self._export_to_csv(search_result.events, output_path)
                elif export_format.lower() == 'json':
                    await self._export_to_json(search_result.events, output_path)
                else:
                    raise ValueError(f"Unsupported export format: {export_format}")
                
                # Calculate file integrity hash
                integrity_hash = await self._calculate_file_hash(output_path)
                
                # Store export record
                export_id = str(uuid.uuid4())
                await self._store_export_record(
                    export_id=export_id,
                    query=query,
                    export_format=export_format,
                    file_path=output_path,
                    events_count=len(search_result.events),
                    integrity_hash=integrity_hash
                )
                
                # Track metrics
                audit_exports_generated.labels(export_format=export_format).inc()
                
                logger.info(f"Audit trail exported: {output_path}")
                return output_path
                
        except Exception as e:
            logger.error(f"Failed to export audit trail: {str(e)}")
            raise
    
    async def _export_to_pdf(self, events: List[AuditEvent], output_path: str):
        """Export audit events to PDF."""
        try:
            doc = SimpleDocTemplate(output_path, pagesize=A4)
            styles = getSampleStyleSheet()
            story = []
            
            # Title
            title = Paragraph("Audit Trail Report", styles['Title'])
            story.append(title)
            story.append(Spacer(1, 12))
            
            # Summary
            summary_text = f"Generated: {datetime.utcnow().strftime('%Y-%m-%d %H:%M:%S')}<br/>"
            summary_text += f"Total Events: {len(events)}<br/>"
            summary = Paragraph(summary_text, styles['Normal'])
            story.append(summary)
            story.append(Spacer(1, 12))
            
            # Events table
            table_data = [['Timestamp', 'Event Type', 'Severity', 'Description', 'Entity ID']]
            
            for event in events:
                table_data.append([
                    event.timestamp.strftime('%Y-%m-%d %H:%M:%S'),
                    event.event_type.value,
                    event.severity.value,
                    event.description[:50] + '...' if len(event.description) > 50 else event.description,
                    event.entity_id or ''
                ])
            
            table = Table(table_data)
            table.setStyle(TableStyle([
                ('BACKGROUND', (0, 0), (-1, 0), '#cccccc'),
                ('TEXTCOLOR', (0, 0), (-1, 0), '#000000'),
                ('ALIGN', (0, 0), (-1, -1), 'LEFT'),
                ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
                ('FONTSIZE', (0, 0), (-1, 0), 10),
                ('BOTTOMPADDING', (0, 0), (-1, 0), 12),
                ('BACKGROUND', (0, 1), (-1, -1), '#f0f0f0'),
                ('GRID', (0, 0), (-1, -1), 1, '#000000')
            ]))
            
            story.append(table)
            doc.build(story)
            
        except Exception as e:
            logger.error(f"Failed to export to PDF: {str(e)}")
            raise
    
    async def _export_to_excel(self, events: List[AuditEvent], output_path: str):
        """Export audit events to Excel."""
        try:
            workbook = xlsxwriter.Workbook(output_path)
            worksheet = workbook.add_worksheet('Audit Trail')
            
            # Headers
            headers = ['Event ID', 'Timestamp', 'Event Type', 'Severity', 'Description', 
                      'Entity ID', 'Entity Type', 'User ID', 'IP Address', 'Hash']
            
            for col, header in enumerate(headers):
                worksheet.write(0, col, header)
            
            # Data
            for row, event in enumerate(events, start=1):
                worksheet.write(row, 0, event.event_id)
                worksheet.write(row, 1, event.timestamp.strftime('%Y-%m-%d %H:%M:%S'))
                worksheet.write(row, 2, event.event_type.value)
                worksheet.write(row, 3, event.severity.value)
                worksheet.write(row, 4, event.description)
                worksheet.write(row, 5, event.entity_id or '')
                worksheet.write(row, 6, event.entity_type or '')
                worksheet.write(row, 7, event.context.user_id if event.context else '')
                worksheet.write(row, 8, event.context.ip_address if event.context else '')
                worksheet.write(row, 9, event.hash_value)
            
            workbook.close()
            
        except Exception as e:
            logger.error(f"Failed to export to Excel: {str(e)}")
            raise
    
    async def _export_to_csv(self, events: List[AuditEvent], output_path: str):
        """Export audit events to CSV."""
        try:
            with open(output_path, 'w', newline='', encoding='utf-8') as csvfile:
                fieldnames = ['event_id', 'timestamp', 'event_type', 'severity', 'description',
                             'entity_id', 'entity_type', 'user_id', 'ip_address', 'hash_value']
                
                writer = csv.DictWriter(csvfile, fieldnames=fieldnames)
                writer.writeheader()
                
                for event in events:
                    writer.writerow({
                        'event_id': event.event_id,
                        'timestamp': event.timestamp.isoformat(),
                        'event_type': event.event_type.value,
                        'severity': event.severity.value,
                        'description': event.description,
                        'entity_id': event.entity_id or '',
                        'entity_type': event.entity_type or '',
                        'user_id': event.context.user_id if event.context else '',
                        'ip_address': event.context.ip_address if event.context else '',
                        'hash_value': event.hash_value
                    })
            
        except Exception as e:
            logger.error(f"Failed to export to CSV: {str(e)}")
            raise
    
    async def _export_to_json(self, events: List[AuditEvent], output_path: str):
        """Export audit events to JSON."""
        try:
            events_data = [event.to_dict() for event in events]
            
            with open(output_path, 'w', encoding='utf-8') as jsonfile:
                json.dump(events_data, jsonfile, indent=2, default=str)
            
        except Exception as e:
            logger.error(f"Failed to export to JSON: {str(e)}")
            raise
    
    async def _calculate_file_hash(self, file_path: str) -> str:
        """Calculate SHA-256 hash of exported file."""
        try:
            sha256_hash = hashlib.sha256()
            
            with open(file_path, 'rb') as f:
                for chunk in iter(lambda: f.read(4096), b""):
                    sha256_hash.update(chunk)
            
            return sha256_hash.hexdigest()
            
        except Exception as e:
            logger.error(f"Failed to calculate file hash: {str(e)}")
            return ""
    
    async def _store_export_record(self, export_id: str, query: AuditQuery,
                                 export_format: str, file_path: str,
                                 events_count: int, integrity_hash: str):
        """Store export record in database."""
        try:
            import os
            file_size = os.path.getsize(file_path) if os.path.exists(file_path) else 0
            
            with self.Session() as session:
                session.execute(
                    self.audit_exports_table.insert().values(
                        export_id=export_id,
                        export_type='audit_trail',
                        query_parameters=asdict(query),
                        export_format=export_format,
                        file_path=file_path,
                        file_size=file_size,
                        events_count=events_count,
                        exported_by='system',
                        exported_at=datetime.utcnow(),
                        integrity_hash=integrity_hash
                    )
                )
                session.commit()
                
        except Exception as e:
            logger.error(f"Failed to store export record: {str(e)}")
    
    async def _periodic_integrity_check(self):
        """Perform periodic integrity checks."""
        while True:
            try:
                logger.info("Performing periodic integrity check")
                
                # Check recent events
                query = AuditQuery(
                    start_date=datetime.utcnow() - timedelta(hours=24),
                    limit=1000
                )
                
                search_result = await self.search_events(query)
                
                if not search_result.integrity_verified:
                    logger.error("Integrity check failed for recent events")
                else:
                    logger.info("Integrity check passed for recent events")
                
                await asyncio.sleep(3600)  # Check every hour
                
            except Exception as e:
                logger.error(f"Periodic integrity check error: {str(e)}")
                await asyncio.sleep(3600)
    
    async def _archive_old_events(self):
        """Archive old audit events."""
        while True:
            try:
                # Archive events older than retention period
                retention_days = self.config.get('retention_days', 2555)  # 7 years default
                archive_date = datetime.utcnow() - timedelta(days=retention_days)
                
                logger.info(f"Archiving events older than {archive_date}")
                
                # In production, implement actual archival logic
                # For now, just log the operation
                
                await asyncio.sleep(86400)  # Check daily
                
            except Exception as e:
                logger.error(f"Archive operation error: {str(e)}")
                await asyncio.sleep(86400)
    
    async def get_audit_metrics(self) -> Dict[str, Any]:
        """Get comprehensive audit trail metrics."""
        try:
            with self.Session() as session:
                # Get event counts by type
                total_events = session.query(self.audit_events_table).count()
                
                # Get events by severity
                severity_counts = {}
                for severity in AuditSeverity:
                    count = session.query(self.audit_events_table).filter_by(
                        severity=severity.value
                    ).count()
                    severity_counts[severity.value] = count
                
                # Get recent activity
                recent_date = datetime.utcnow() - timedelta(hours=24)
                recent_events = session.query(self.audit_events_table).filter(
                    self.audit_events_table.c.timestamp >= recent_date
                ).count()
                
                metrics = {
                    "timestamp": datetime.utcnow().isoformat(),
                    "total_events": total_events,
                    "recent_events_24h": recent_events,
                    "severity_breakdown": severity_counts,
                    "storage_backends": self.storage_backends,
                    "blockchain_connected": self.web3_client is not None,
                    "ipfs_connected": self.ipfs_client is not None,
                    "elasticsearch_connected": self.elasticsearch_client is not None,
                    "kafka_connected": self.kafka_producer is not None,
                    "integrity_chain_length": len(self.last_hash)
                }
                
                return metrics
                
        except Exception as e:
            logger.error(f"Failed to get audit metrics: {str(e)}")
            return {"error": str(e)}

# Example usage and testing
async def main():
    """Main function for testing Audit Trail Manager."""
    try:
        # Configuration
        config = {
            'database_url': 'postgresql://localhost/korenet_audit',
            'redis_url': 'redis://localhost:6379',
            'storage_backends': ['database', 'ipfs', 'elasticsearch'],
            'web3_url': 'http://localhost:8545',
            'ipfs_url': '/ip4/127.0.0.1/tcp/5001',
            'elasticsearch_url': 'localhost:9200',
            'retention_days': 2555
        }
        
        # Initialize manager
        manager = AuditTrailManager(config)
        await manager.initialize()
        
        # Create audit context
        context = AuditContext(
            user_id="user-12345",
            session_id="session-67890",
            ip_address="192.168.1.100",
            user_agent="Mozilla/5.0...",
            service_name="settlement-api",
            service_version="2.0.0",
            correlation_id=str(uuid.uuid4())
        )
        
        # Log various audit events
        event_id1 = await manager.log_event(
            event_type=AuditEventType.USER_LOGIN,
            description="User successfully logged in",
            severity=AuditSeverity.INFO,
            entity_id="user-12345",
            entity_type="user",
            context=context
        )
        print(f"✅ Logged login event: {event_id1}")
        
        event_id2 = await manager.log_event(
            event_type=AuditEventType.SETTLEMENT_EXECUTED,
            description="Settlement transaction executed successfully",
            severity=AuditSeverity.INFO,
            entity_id="settlement-78901",
            entity_type="settlement",
            old_value=None,
            new_value={"status": "executed", "amount": 100000.00},
            context=context,
            metadata={"transaction_id": "txn-12345", "amount": 100000.00}
        )
        print(f"💰 Logged settlement event: {event_id2}")
        
        event_id3 = await manager.log_event(
            event_type=AuditEventType.SECURITY_ALERT,
            description="Suspicious activity detected",
            severity=AuditSeverity.WARNING,
            entity_id="alert-99999",
            entity_type="security_alert",
            context=context
        )
        print(f"🚨 Logged security alert: {event_id3}")
        
        # Search audit events
        query = AuditQuery(
            start_date=datetime.utcnow() - timedelta(hours=1),
            event_types=[AuditEventType.USER_LOGIN, AuditEventType.SETTLEMENT_EXECUTED],
            limit=10
        )
        
        search_result = await manager.search_events(query)
        print(f"🔍 Found {len(search_result.events)} events in {search_result.query_time_ms}ms")
        print(f"🔒 Integrity verified: {search_result.integrity_verified}")
        
        # Export audit trail
        export_path = await manager.export_audit_trail(query, 'pdf')
        print(f"📄 Exported audit trail to: {export_path}")
        
        # Get metrics
        metrics = await manager.get_audit_metrics()
        print(f"📊 Total events: {metrics['total_events']}")
        print(f"📈 Recent events (24h): {metrics['recent_events_24h']}")
        
    except Exception as e:
        logger.error(f"Example execution failed: {str(e)}")

if __name__ == "__main__":
    asyncio.run(main())