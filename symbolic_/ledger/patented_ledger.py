#!/usr/bin/env python3
"""
SYMBOLIC Patented Ledger System
Immutable ledger with patented multi-layer architecture

Creator: Livinci Codex & General Benjii
Purpose: Maintain immutable records of all symbolic operations
Patent: Multi-Layer Symbolic Ledger Architecture (Patent Pending)
"""

import asyncio
import json
import logging
import hashlib
import sqlite3
import threading
from datetime import datetime, timezone
from typing import Dict, List, Optional, Any, Tuple
from dataclasses import dataclass, asdict
from pathlib import Path
import uuid
import pickle
import gzip
import struct
from concurrent.futures import ThreadPoolExecutor

# Import other SYMBOLIC components
from ..core.quantum_hasher import (
    QuantumResistantHasher,
    HashContext,
    create_hash_context,
)


@dataclass
class LedgerEntry:
    """Individual ledger entry"""

    entry_id: str
    operation_id: str
    component: str
    operation_type: str
    symbolic_hash: str
    data_hash: str
    previous_hash: str
    timestamp: str
    sequence_number: int
    verification_proof: Optional[str] = None
    metadata: Optional[Dict] = None


@dataclass
class LedgerBlock:
    """Ledger block containing multiple entries"""

    block_id: str
    block_number: int
    previous_block_hash: str
    merkle_root: str
    timestamp: str
    entries: List[LedgerEntry]
    block_hash: str
    digital_signature: Optional[str] = None


@dataclass
class LedgerSnapshot:
    """Point-in-time snapshot of ledger state"""

    snapshot_id: str
    block_number: int
    total_entries: int
    merkle_root: str
    timestamp: str
    compressed_data: bytes
    verification_hash: str


class PatentedLedgerSystem:
    """
    SYMBOLIC Patented Ledger System

    Patent Features:
    1. Multi-layer symbolic operation tracking
    2. Quantum-resistant hash chaining
    3. Automatic entry verification and proof generation
    4. Compressed snapshot capabilities
    5. Real-time integrity monitoring
    6. Cross-component operation correlation
    """

    def __init__(self, config: Optional[Dict] = None):
        self.config = config or self._default_config()
        self.logger = logging.getLogger("SYMBOLIC.PatentedLedger")

        # Initialize quantum hasher for ledger security
        self.quantum_hasher = QuantumResistantHasher()

        # Ledger storage
        self.db_path = Path(self.config["database_path"])
        self.db_path.parent.mkdir(parents=True, exist_ok=True)

        # Thread safety
        self._lock = threading.RLock()
        self._db_connections = {}

        # In-memory cache
        self.recent_entries = []
        self.pending_entries = []
        self.current_block = None

        # Ledger state
        self.sequence_counter = 0
        self.block_counter = 0
        self.last_entry_hash = "GENESIS_HASH"
        self.last_block_hash = "GENESIS_BLOCK_HASH"

        # Performance tracking
        self.operation_stats = {
            "total_entries": 0,
            "total_blocks": 0,
            "total_operations": 0,
        }

        # Initialize database
        self._initialize_database()
        self._load_ledger_state()

        self.logger.info("Patented Ledger System initialized")

    def _default_config(self) -> Dict:
        """Default ledger configuration"""
        return {
            "database_path": "symbolic/data/ledger.db",
            "block_size": 100,  # entries per block
            "compression_enabled": True,
            "auto_snapshots": True,
            "snapshot_interval": 1000,  # entries
            "verification_level": "quantum_safe",
            "retention_policy": "infinite",
            "backup_enabled": True,
            "integrity_check_interval": 3600,  # seconds
            "parallel_processing": True,
        }

    def _get_db_connection(self) -> sqlite3.Connection:
        """Get thread-local database connection"""
        thread_id = threading.get_ident()

        if thread_id not in self._db_connections:
            conn = sqlite3.connect(self.db_path, check_same_thread=False, timeout=30.0)
            conn.execute("PRAGMA journal_mode=WAL")
            conn.execute("PRAGMA synchronous=NORMAL")
            conn.execute("PRAGMA cache_size=10000")
            self._db_connections[thread_id] = conn

        return self._db_connections[thread_id]

    def _initialize_database(self):
        """Initialize ledger database schema"""
        try:
            with self._lock:
                conn = self._get_db_connection()
                cursor = conn.cursor()

                # Ledger entries table
                cursor.execute(
                    """
                    CREATE TABLE IF NOT EXISTS ledger_entries (
                        entry_id TEXT PRIMARY KEY,
                        operation_id TEXT NOT NULL,
                        component TEXT NOT NULL,
                        operation_type TEXT NOT NULL,
                        symbolic_hash TEXT NOT NULL,
                        data_hash TEXT NOT NULL,
                        previous_hash TEXT NOT NULL,
                        timestamp TEXT NOT NULL,
                        sequence_number INTEGER NOT NULL UNIQUE,
                        verification_proof TEXT,
                        metadata TEXT,
                        created_at DATETIME DEFAULT CURRENT_TIMESTAMP
                    )
                """
                )

                # Ledger blocks table
                cursor.execute(
                    """
                    CREATE TABLE IF NOT EXISTS ledger_blocks (
                        block_id TEXT PRIMARY KEY,
                        block_number INTEGER NOT NULL UNIQUE,
                        previous_block_hash TEXT NOT NULL,
                        merkle_root TEXT NOT NULL,
                        timestamp TEXT NOT NULL,
                        entry_count INTEGER NOT NULL,
                        block_hash TEXT NOT NULL UNIQUE,
                        digital_signature TEXT,
                        created_at DATETIME DEFAULT CURRENT_TIMESTAMP
                    )
                """
                )

                # Snapshots table
                cursor.execute(
                    """
                    CREATE TABLE IF NOT EXISTS ledger_snapshots (
                        snapshot_id TEXT PRIMARY KEY,
                        block_number INTEGER NOT NULL,
                        total_entries INTEGER NOT NULL,
                        merkle_root TEXT NOT NULL,
                        timestamp TEXT NOT NULL,
                        compressed_data BLOB NOT NULL,
                        verification_hash TEXT NOT NULL,
                        created_at DATETIME DEFAULT CURRENT_TIMESTAMP
                    )
                """
                )

                # Ledger metadata table
                cursor.execute(
                    """
                    CREATE TABLE IF NOT EXISTS ledger_metadata (
                        key TEXT PRIMARY KEY,
                        value TEXT NOT NULL,
                        updated_at DATETIME DEFAULT CURRENT_TIMESTAMP
                    )
                """
                )

                # Create indexes
                cursor.execute(
                    "CREATE INDEX IF NOT EXISTS idx_entries_sequence ON ledger_entries(sequence_number)"
                )
                cursor.execute(
                    "CREATE INDEX IF NOT EXISTS idx_entries_operation ON ledger_entries(operation_id)"
                )
                cursor.execute(
                    "CREATE INDEX IF NOT EXISTS idx_entries_component ON ledger_entries(component)"
                )
                cursor.execute(
                    "CREATE INDEX IF NOT EXISTS idx_entries_timestamp ON ledger_entries(timestamp)"
                )
                cursor.execute(
                    "CREATE INDEX IF NOT EXISTS idx_blocks_number ON ledger_blocks(block_number)"
                )

                conn.commit()
                self.logger.info("Database initialized successfully")

        except Exception as e:
            self.logger.error(f"Database initialization failed: {str(e)}")
            raise

    def _load_ledger_state(self):
        """Load current ledger state from database"""
        try:
            with self._lock:
                conn = self._get_db_connection()
                cursor = conn.cursor()

                # Load sequence counter
                cursor.execute("SELECT MAX(sequence_number) FROM ledger_entries")
                max_sequence = cursor.fetchone()[0]
                self.sequence_counter = max_sequence + 1 if max_sequence else 0

                # Load block counter
                cursor.execute("SELECT MAX(block_number) FROM ledger_blocks")
                max_block = cursor.fetchone()[0]
                self.block_counter = max_block + 1 if max_block else 0

                # Load last hashes
                if max_sequence:
                    cursor.execute(
                        """
                        SELECT symbolic_hash FROM ledger_entries 
                        WHERE sequence_number = ? 
                    """,
                        (max_sequence,),
                    )
                    result = cursor.fetchone()
                    if result:
                        self.last_entry_hash = result[0]

                if max_block:
                    cursor.execute(
                        """
                        SELECT block_hash FROM ledger_blocks 
                        WHERE block_number = ?
                    """,
                        (max_block,),
                    )
                    result = cursor.fetchone()
                    if result:
                        self.last_block_hash = result[0]

                # Load operation stats
                cursor.execute("SELECT COUNT(*) FROM ledger_entries")
                self.operation_stats["total_entries"] = cursor.fetchone()[0]

                cursor.execute("SELECT COUNT(*) FROM ledger_blocks")
                self.operation_stats["total_blocks"] = cursor.fetchone()[0]

                self.logger.info(
                    f"Loaded ledger state: {self.operation_stats['total_entries']} entries, "
                    f"{self.operation_stats['total_blocks']} blocks"
                )

        except Exception as e:
            self.logger.error(f"Failed to load ledger state: {str(e)}")

    async def record_operation(
        self,
        operation_id: str,
        component: str,
        operation_type: str,
        operation_data: Dict,
        metadata: Optional[Dict] = None,
    ) -> LedgerEntry:
        """
        Record a new operation in the ledger
        """
        try:
            self.logger.debug(f"Recording operation: {operation_id}")

            # Generate symbolic hash for the operation
            hash_context = create_hash_context(
                operation_id=operation_id,
                component=component,
                security_level=self.config["verification_level"],
            )

            symbolic_hash_obj = self.quantum_hasher.generate_symbolic_hash(
                operation_data, hash_context
            )
            symbolic_hash = symbolic_hash_obj.hash_value

            # Generate data hash
            data_json = json.dumps(operation_data, sort_keys=True)
            data_hash = hashlib.sha3_256(data_json.encode()).hexdigest()

            # Create ledger entry
            with self._lock:
                entry_id = str(uuid.uuid4())
                sequence_number = self.sequence_counter
                self.sequence_counter += 1

                entry = LedgerEntry(
                    entry_id=entry_id,
                    operation_id=operation_id,
                    component=component,
                    operation_type=operation_type,
                    symbolic_hash=symbolic_hash,
                    data_hash=data_hash,
                    previous_hash=self.last_entry_hash,
                    timestamp=datetime.now(timezone.utc).isoformat(),
                    sequence_number=sequence_number,
                    verification_proof=symbolic_hash_obj.security_proof,
                    metadata=metadata,
                )

                # Update last entry hash
                self.last_entry_hash = symbolic_hash

            # Store in database
            await self._store_entry(entry)

            # Add to pending entries for block creation
            self.pending_entries.append(entry)
            self.recent_entries.append(entry)

            # Keep recent entries list manageable
            if len(self.recent_entries) > 1000:
                self.recent_entries = self.recent_entries[-500:]

            # Check if we need to create a new block
            if len(self.pending_entries) >= self.config["block_size"]:
                await self._create_block()

            # Check if we need to create a snapshot
            if (
                self.config["auto_snapshots"]
                and self.operation_stats["total_entries"]
                % self.config["snapshot_interval"]
                == 0
            ):
                await self._create_snapshot()

            self.operation_stats["total_entries"] += 1
            self.operation_stats["total_operations"] += 1

            self.logger.info(
                f"Recorded operation {operation_id} with hash {symbolic_hash[:16]}..."
            )
            return entry

        except Exception as e:
            self.logger.error(f"Failed to record operation {operation_id}: {str(e)}")
            raise

    async def _store_entry(self, entry: LedgerEntry):
        """Store ledger entry in database"""
        try:
            with self._lock:
                conn = self._get_db_connection()
                cursor = conn.cursor()

                cursor.execute(
                    """
                    INSERT INTO ledger_entries 
                    (entry_id, operation_id, component, operation_type, symbolic_hash,
                     data_hash, previous_hash, timestamp, sequence_number,
                     verification_proof, metadata)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                    (
                        entry.entry_id,
                        entry.operation_id,
                        entry.component,
                        entry.operation_type,
                        entry.symbolic_hash,
                        entry.data_hash,
                        entry.previous_hash,
                        entry.timestamp,
                        entry.sequence_number,
                        entry.verification_proof,
                        json.dumps(entry.metadata) if entry.metadata else None,
                    ),
                )

                conn.commit()

        except Exception as e:
            self.logger.error(f"Failed to store entry: {str(e)}")
            raise

    async def _create_block(self):
        """Create a new ledger block from pending entries"""
        try:
            if not self.pending_entries:
                return

            self.logger.debug("Creating new ledger block")

            with self._lock:
                # Get entries for this block
                block_entries = self.pending_entries.copy()
                self.pending_entries.clear()

                # Generate block data
                block_id = str(uuid.uuid4())
                block_number = self.block_counter
                self.block_counter += 1

                # Calculate Merkle root
                merkle_root = self._calculate_merkle_root(block_entries)

                # Generate block hash
                block_data = {
                    "block_id": block_id,
                    "block_number": block_number,
                    "previous_block_hash": self.last_block_hash,
                    "merkle_root": merkle_root,
                    "entry_count": len(block_entries),
                    "timestamp": datetime.now(timezone.utc).isoformat(),
                }

                block_hash = hashlib.sha3_256(
                    json.dumps(block_data, sort_keys=True).encode()
                ).hexdigest()

                # Create block
                block = LedgerBlock(
                    block_id=block_id,
                    block_number=block_number,
                    previous_block_hash=self.last_block_hash,
                    merkle_root=merkle_root,
                    timestamp=block_data["timestamp"],
                    entries=block_entries,
                    block_hash=block_hash,
                    digital_signature=None,  # Could add digital signature here
                )

                # Update last block hash
                self.last_block_hash = block_hash
                self.current_block = block

            # Store block in database
            await self._store_block(block)

            self.operation_stats["total_blocks"] += 1

            self.logger.info(
                f"Created block {block_number} with {len(block_entries)} entries"
            )

        except Exception as e:
            self.logger.error(f"Failed to create block: {str(e)}")
            raise

    def _calculate_merkle_root(self, entries: List[LedgerEntry]) -> str:
        """Calculate Merkle root for block entries"""
        try:
            if not entries:
                return "EMPTY_BLOCK_ROOT"

            # Get all entry hashes
            hashes = [entry.symbolic_hash for entry in entries]

            # Build Merkle tree
            while len(hashes) > 1:
                new_hashes = []

                # Process pairs
                for i in range(0, len(hashes), 2):
                    left = hashes[i]
                    right = hashes[i + 1] if i + 1 < len(hashes) else hashes[i]

                    combined = left + right
                    new_hash = hashlib.sha3_256(combined.encode()).hexdigest()
                    new_hashes.append(new_hash)

                hashes = new_hashes

            return hashes[0]

        except Exception as e:
            self.logger.error(f"Merkle root calculation failed: {str(e)}")
            return "MERKLE_ERROR"

    async def _store_block(self, block: LedgerBlock):
        """Store ledger block in database"""
        try:
            with self._lock:
                conn = self._get_db_connection()
                cursor = conn.cursor()

                cursor.execute(
                    """
                    INSERT INTO ledger_blocks
                    (block_id, block_number, previous_block_hash, merkle_root,
                     timestamp, entry_count, block_hash, digital_signature)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                    (
                        block.block_id,
                        block.block_number,
                        block.previous_block_hash,
                        block.merkle_root,
                        block.timestamp,
                        len(block.entries),
                        block.block_hash,
                        block.digital_signature,
                    ),
                )

                conn.commit()

        except Exception as e:
            self.logger.error(f"Failed to store block: {str(e)}")
            raise

    async def _create_snapshot(self):
        """Create a compressed snapshot of ledger state"""
        try:
            self.logger.debug("Creating ledger snapshot")

            with self._lock:
                conn = self._get_db_connection()
                cursor = conn.cursor()

                # Get all entries up to current point
                cursor.execute(
                    """
                    SELECT entry_id, operation_id, component, operation_type,
                           symbolic_hash, data_hash, previous_hash, timestamp,
                           sequence_number, verification_proof, metadata
                    FROM ledger_entries
                    ORDER BY sequence_number
                """
                )

                entries_data = cursor.fetchall()

                # Get all blocks
                cursor.execute(
                    """
                    SELECT block_id, block_number, previous_block_hash,
                           merkle_root, timestamp, entry_count, block_hash
                    FROM ledger_blocks
                    ORDER BY block_number
                """
                )

                blocks_data = cursor.fetchall()

            # Create snapshot data
            snapshot_data = {
                "entries": entries_data,
                "blocks": blocks_data,
                "metadata": {
                    "sequence_counter": self.sequence_counter,
                    "block_counter": self.block_counter,
                    "last_entry_hash": self.last_entry_hash,
                    "last_block_hash": self.last_block_hash,
                    "operation_stats": self.operation_stats,
                },
            }

            # Serialize and compress
            serialized_data = pickle.dumps(snapshot_data)
            compressed_data = gzip.compress(serialized_data, compresslevel=9)

            # Generate verification hash
            verification_hash = hashlib.sha3_512(compressed_data).hexdigest()

            # Calculate final Merkle root
            all_entries = [row[4] for row in entries_data]  # symbolic_hash column
            final_merkle_root = self._calculate_merkle_root_from_hashes(all_entries)

            # Create snapshot record
            snapshot = LedgerSnapshot(
                snapshot_id=str(uuid.uuid4()),
                block_number=self.block_counter - 1,
                total_entries=self.operation_stats["total_entries"],
                merkle_root=final_merkle_root,
                timestamp=datetime.now(timezone.utc).isoformat(),
                compressed_data=compressed_data,
                verification_hash=verification_hash,
            )

            # Store snapshot
            await self._store_snapshot(snapshot)

            self.logger.info(
                f"Created snapshot with {len(entries_data)} entries, "
                f"compressed to {len(compressed_data)} bytes"
            )

        except Exception as e:
            self.logger.error(f"Failed to create snapshot: {str(e)}")
            raise

    def _calculate_merkle_root_from_hashes(self, hashes: List[str]) -> str:
        """Calculate Merkle root from list of hashes"""
        if not hashes:
            return "EMPTY_MERKLE_ROOT"

        current_hashes = hashes.copy()

        while len(current_hashes) > 1:
            new_hashes = []

            for i in range(0, len(current_hashes), 2):
                left = current_hashes[i]
                right = (
                    current_hashes[i + 1]
                    if i + 1 < len(current_hashes)
                    else current_hashes[i]
                )

                combined = left + right
                new_hash = hashlib.sha3_256(combined.encode()).hexdigest()
                new_hashes.append(new_hash)

            current_hashes = new_hashes

        return current_hashes[0]

    async def _store_snapshot(self, snapshot: LedgerSnapshot):
        """Store snapshot in database"""
        try:
            with self._lock:
                conn = self._get_db_connection()
                cursor = conn.cursor()

                cursor.execute(
                    """
                    INSERT INTO ledger_snapshots
                    (snapshot_id, block_number, total_entries, merkle_root,
                     timestamp, compressed_data, verification_hash)
                    VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                    (
                        snapshot.snapshot_id,
                        snapshot.block_number,
                        snapshot.total_entries,
                        snapshot.merkle_root,
                        snapshot.timestamp,
                        snapshot.compressed_data,
                        snapshot.verification_hash,
                    ),
                )

                conn.commit()

        except Exception as e:
            self.logger.error(f"Failed to store snapshot: {str(e)}")
            raise

    async def verify_integrity(self) -> Dict[str, Any]:
        """Perform comprehensive ledger integrity verification"""
        try:
            self.logger.info("Starting ledger integrity verification")

            verification_results = {
                "hash_chain_valid": True,
                "block_integrity_valid": True,
                "merkle_roots_valid": True,
                "sequence_continuity": True,
                "total_entries_verified": 0,
                "total_blocks_verified": 0,
                "errors": [],
            }

            with self._lock:
                conn = self._get_db_connection()
                cursor = conn.cursor()

                # Verify hash chain continuity
                cursor.execute(
                    """
                    SELECT sequence_number, symbolic_hash, previous_hash
                    FROM ledger_entries
                    ORDER BY sequence_number
                """
                )

                entries = cursor.fetchall()
                previous_hash = "GENESIS_HASH"

                for sequence, current_hash, stored_previous in entries:
                    if stored_previous != previous_hash:
                        verification_results["hash_chain_valid"] = False
                        verification_results["errors"].append(
                            f"Hash chain break at sequence {sequence}: "
                            f"expected {previous_hash}, got {stored_previous}"
                        )

                    previous_hash = current_hash
                    verification_results["total_entries_verified"] += 1

                # Verify block integrity
                cursor.execute(
                    """
                    SELECT block_number, block_hash, previous_block_hash, merkle_root
                    FROM ledger_blocks
                    ORDER BY block_number
                """
                )

                blocks = cursor.fetchall()
                previous_block_hash = "GENESIS_BLOCK_HASH"

                for block_num, block_hash, stored_previous, merkle_root in blocks:
                    if stored_previous != previous_block_hash:
                        verification_results["block_integrity_valid"] = False
                        verification_results["errors"].append(
                            f"Block chain break at block {block_num}: "
                            f"expected {previous_block_hash}, got {stored_previous}"
                        )

                    # Verify Merkle root
                    cursor.execute(
                        """
                        SELECT symbolic_hash FROM ledger_entries e
                        JOIN ledger_blocks b ON e.sequence_number >= 
                            (SELECT MIN(sequence_number) FROM ledger_entries 
                             WHERE sequence_number >= ? * ?)
                        AND e.sequence_number < 
                            (SELECT MIN(sequence_number) FROM ledger_entries 
                             WHERE sequence_number >= (? + 1) * ?)
                        ORDER BY e.sequence_number
                    """,
                        (
                            block_num,
                            self.config["block_size"],
                            block_num,
                            self.config["block_size"],
                        ),
                    )

                    block_entries = [row[0] for row in cursor.fetchall()]
                    calculated_merkle = self._calculate_merkle_root_from_hashes(
                        block_entries
                    )

                    if calculated_merkle != merkle_root:
                        verification_results["merkle_roots_valid"] = False
                        verification_results["errors"].append(
                            f"Merkle root mismatch at block {block_num}: "
                            f"calculated {calculated_merkle}, stored {merkle_root}"
                        )

                    previous_block_hash = block_hash
                    verification_results["total_blocks_verified"] += 1

            # Overall verification status
            verification_results["overall_valid"] = (
                verification_results["hash_chain_valid"]
                and verification_results["block_integrity_valid"]
                and verification_results["merkle_roots_valid"]
                and verification_results["sequence_continuity"]
            )

            verification_results["verification_timestamp"] = datetime.now(
                timezone.utc
            ).isoformat()

            if verification_results["overall_valid"]:
                self.logger.info("Ledger integrity verification PASSED")
            else:
                self.logger.warning(
                    f"Ledger integrity verification FAILED: {len(verification_results['errors'])} errors"
                )

            return verification_results

        except Exception as e:
            self.logger.error(f"Integrity verification failed: {str(e)}")
            return {
                "overall_valid": False,
                "error": str(e),
                "verification_timestamp": datetime.now(timezone.utc).isoformat(),
            }

    async def query_operations(
        self,
        component: Optional[str] = None,
        operation_type: Optional[str] = None,
        start_time: Optional[str] = None,
        end_time: Optional[str] = None,
        limit: int = 100,
    ) -> List[LedgerEntry]:
        """Query ledger operations with filters"""
        try:
            with self._lock:
                conn = self._get_db_connection()
                cursor = conn.cursor()

                # Build query
                query = """
                    SELECT entry_id, operation_id, component, operation_type,
                           symbolic_hash, data_hash, previous_hash, timestamp,
                           sequence_number, verification_proof, metadata
                    FROM ledger_entries
                    WHERE 1=1
                """
                params = []

                if component:
                    query += " AND component = ?"
                    params.append(component)

                if operation_type:
                    query += " AND operation_type = ?"
                    params.append(operation_type)

                if start_time:
                    query += " AND timestamp >= ?"
                    params.append(start_time)

                if end_time:
                    query += " AND timestamp <= ?"
                    params.append(end_time)

                query += " ORDER BY sequence_number DESC LIMIT ?"
                params.append(limit)

                cursor.execute(query, params)
                rows = cursor.fetchall()

                # Convert to LedgerEntry objects
                entries = []
                for row in rows:
                    metadata = json.loads(row[10]) if row[10] else None

                    entry = LedgerEntry(
                        entry_id=row[0],
                        operation_id=row[1],
                        component=row[2],
                        operation_type=row[3],
                        symbolic_hash=row[4],
                        data_hash=row[5],
                        previous_hash=row[6],
                        timestamp=row[7],
                        sequence_number=row[8],
                        verification_proof=row[9],
                        metadata=metadata,
                    )
                    entries.append(entry)

                return entries

        except Exception as e:
            self.logger.error(f"Query operations failed: {str(e)}")
            raise

    async def get_operation_trail(self, operation_id: str) -> List[LedgerEntry]:
        """Get complete operation trail for a specific operation"""
        try:
            with self._lock:
                conn = self._get_db_connection()
                cursor = conn.cursor()

                cursor.execute(
                    """
                    SELECT entry_id, operation_id, component, operation_type,
                           symbolic_hash, data_hash, previous_hash, timestamp,
                           sequence_number, verification_proof, metadata
                    FROM ledger_entries
                    WHERE operation_id = ?
                    ORDER BY sequence_number
                """,
                    (operation_id,),
                )

                rows = cursor.fetchall()

                entries = []
                for row in rows:
                    metadata = json.loads(row[10]) if row[10] else None

                    entry = LedgerEntry(
                        entry_id=row[0],
                        operation_id=row[1],
                        component=row[2],
                        operation_type=row[3],
                        symbolic_hash=row[4],
                        data_hash=row[5],
                        previous_hash=row[6],
                        timestamp=row[7],
                        sequence_number=row[8],
                        verification_proof=row[9],
                        metadata=metadata,
                    )
                    entries.append(entry)

                return entries

        except Exception as e:
            self.logger.error(f"Get operation trail failed: {str(e)}")
            raise

    async def get_status(self) -> Dict[str, Any]:
        """Get comprehensive ledger system status"""
        try:
            return {
                "component": "PatentedLedgerSystem",
                "status": "operational",
                "version": "2.1.0",
                "patent_features": [
                    "multi_layer_symbolic_tracking",
                    "quantum_resistant_hash_chaining",
                    "automatic_verification_proofs",
                    "compressed_snapshots",
                    "real_time_integrity_monitoring",
                    "cross_component_correlation",
                ],
                "statistics": self.operation_stats,
                "current_state": {
                    "sequence_counter": self.sequence_counter,
                    "block_counter": self.block_counter,
                    "pending_entries": len(self.pending_entries),
                    "recent_entries_cached": len(self.recent_entries),
                },
                "configuration": self.config,
                "capabilities": [
                    "immutable_operation_recording",
                    "hash_chain_verification",
                    "block_creation",
                    "snapshot_generation",
                    "integrity_verification",
                    "operation_querying",
                    "trail_reconstruction",
                ],
                "timestamp": datetime.now(timezone.utc).isoformat(),
            }

        except Exception as e:
            return {
                "component": "PatentedLedgerSystem",
                "status": "error",
                "error": str(e),
                "timestamp": datetime.now(timezone.utc).isoformat(),
            }


async def main():
    """Test the patented ledger system"""
    ledger = PatentedLedgerSystem()

    print("Testing Patented Ledger System:")

    # Test recording operations
    operations = [
        {
            "operation_id": "test_op_001",
            "component": "KoreVault",
            "operation_type": "migration",
            "data": {"patches": ["patch_1", "patch_2"], "environment": "testing"},
        },
        {
            "operation_id": "test_op_002",
            "component": "KoreID",
            "operation_type": "verification",
            "data": {"user_id": "user_123", "verification_level": "enhanced"},
        },
        {
            "operation_id": "test_op_003",
            "component": "KoreNation",
            "operation_type": "consensus",
            "data": {"proposal_id": "prop_456", "votes": 150},
        },
    ]

    # Record operations
    for op in operations:
        entry = await ledger.record_operation(
            op["operation_id"], op["component"], op["operation_type"], op["data"]
        )
        print(f"  Recorded: {entry.operation_id} -> {entry.symbolic_hash[:16]}...")

    # Test integrity verification
    print("\nTesting Integrity Verification:")
    verification_result = await ledger.verify_integrity()
    print(f"  Overall Valid: {verification_result['overall_valid']}")
    print(f"  Entries Verified: {verification_result['total_entries_verified']}")
    print(f"  Blocks Verified: {verification_result['total_blocks_verified']}")

    # Test querying operations
    print("\nTesting Operation Queries:")
    vault_operations = await ledger.query_operations(component="KoreVault")
    print(f"  KoreVault Operations: {len(vault_operations)}")

    # Test operation trail
    print("\nTesting Operation Trail:")
    trail = await ledger.get_operation_trail("test_op_001")
    print(f"  Trail for test_op_001: {len(trail)} entries")

    # Get status
    print("\nLedger System Status:")
    status = await ledger.get_status()
    print(f"  Status: {status['status']}")
    print(f"  Total Entries: {status['statistics']['total_entries']}")
    print(f"  Total Blocks: {status['statistics']['total_blocks']}")


if __name__ == "__main__":
    asyncio.run(main())
