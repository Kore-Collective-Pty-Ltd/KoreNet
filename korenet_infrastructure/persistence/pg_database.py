"""
KoreNet PostgreSQL Persistence Layer
Azure PostgreSQL Flexible Server — Fabric DB + per-module databases.

Architecture:
- Fabric DB (korenet_fabric): Shared ledger, audit trail, cross-module data
- Persistence DB (korenet_persistence): Transactions, state history, bank slips
- Onboarding DB (korenet_onboarding): Bank onboarding records, checklists
- Topology DB (korenet_topology): Corridors, regional connectivity
- SWIFT DB (korenet_swift): SWIFT messages, gpi trackers, correspondent chains

Connection string from Azure Key Vault via KORENET_PG_CONNECTION_STRING env var.

Falls back to SQLite (KoreNetDatabase) when PostgreSQL is unavailable,
ensuring the system always works in development/testing.
"""

import json
import logging
import os
import uuid
from contextlib import contextmanager
from datetime import datetime, timezone
from typing import Any, Dict, Generator, List, Optional

logger = logging.getLogger("KoreNet.PostgreSQL")

# Connection string from Key Vault
PG_CONNECTION_STRING = os.environ.get("KORENET_PG_CONNECTION_STRING", "")

# Per-module database names
DB_FABRIC = os.environ.get("KORENET_DB_FABRIC", "korenet_fabric")
DB_PERSISTENCE = os.environ.get("KORENET_DB_PERSISTENCE", "korenet_persistence")
DB_ONBOARDING = os.environ.get("KORENET_DB_ONBOARDING", "korenet_onboarding")
DB_TOPOLOGY = os.environ.get("KORENET_DB_TOPOLOGY", "korenet_topology")
DB_SWIFT = os.environ.get("KORENET_DB_SWIFT", "korenet_swift")


def _parse_connection_string(conn_str: str) -> Dict[str, str]:
    """
    Parse an Azure PostgreSQL connection string.

    Supports formats:
    - Key=Value pairs: "host=x;port=5432;dbname=y;user=z;password=w;sslmode=require"
    - PostgreSQL URI: "postgresql://user:pass@host:port/dbname?sslmode=require"
    """
    params: Dict[str, str] = {}
    if conn_str.startswith("postgresql://") or conn_str.startswith("postgres://"):
        params["dsn"] = conn_str
        return params

    for pair in conn_str.split(";"):
        pair = pair.strip()
        if not pair:
            continue
        if "=" in pair:
            key, _, value = pair.partition("=")
            params[key.strip().lower()] = value.strip()
    return params


def _pg_available() -> bool:
    """Check if psycopg2 is available."""
    try:
        import psycopg2  # noqa: F401
        return True
    except ImportError:
        return False


class KoreNetPGDatabase:
    """
    PostgreSQL persistence layer for KoreNet.

    Fabric DB + per-module databases on Azure PostgreSQL Flexible Server.
    Falls back to SQLite when PostgreSQL is not available.

    Thread-safe via per-call connections (no connection pooling in this layer;
    use PgBouncer or Azure's built-in connection pooling in production).
    """

    SCHEMA_VERSION = 2

    def __init__(
        self,
        connection_string: str = "",
        database: str = "",
    ) -> None:
        self._connection_string = connection_string or PG_CONNECTION_STRING
        self._database = database
        self._pg_available = _pg_available() and bool(self._connection_string)

        if self._pg_available:
            self._initialize_pg_schema()
            logger.info(
                "KoreNetPGDatabase initialized (PostgreSQL) — db=%s",
                self._database or "default",
            )
        else:
            reason = (
                "psycopg2 not installed"
                if not _pg_available()
                else "KORENET_PG_CONNECTION_STRING not set"
            )
            logger.info(
                "KoreNetPGDatabase: PostgreSQL unavailable (%s) — "
                "use KoreNetDatabase (SQLite) as fallback",
                reason,
            )

    @property
    def is_pg(self) -> bool:
        """True if connected to PostgreSQL, False if fallback."""
        return self._pg_available

    @property
    def backend(self) -> str:
        return "postgresql" if self._pg_available else "sqlite_fallback"

    @contextmanager
    def _connect(self) -> Generator[Any, None, None]:
        """Context manager for PostgreSQL connections."""
        import psycopg2
        import psycopg2.extras

        params = _parse_connection_string(self._connection_string)
        if self._database:
            params["dbname"] = self._database

        if "dsn" in params:
            dsn = params.pop("dsn")
            conn = psycopg2.connect(dsn, **params)
        else:
            conn = psycopg2.connect(**params)

        conn.autocommit = False
        try:
            yield conn
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()

    def _initialize_pg_schema(self) -> None:
        """Create PostgreSQL schema for the target database."""
        schema = self._get_schema_for_database()
        if not schema:
            return
        with self._connect() as conn:
            cur = conn.cursor()
            cur.execute(schema)
            # Set schema version
            cur.execute(
                """
                INSERT INTO metadata (key, value)
                VALUES ('schema_version', %s)
                ON CONFLICT (key) DO UPDATE SET value = EXCLUDED.value
                """,
                (str(self.SCHEMA_VERSION),),
            )

    def _get_schema_for_database(self) -> str:
        """Get the appropriate schema SQL for this database."""
        db = self._database

        if db == DB_FABRIC or not db:
            return _FABRIC_SCHEMA
        elif db == DB_PERSISTENCE:
            return _PERSISTENCE_SCHEMA
        elif db == DB_ONBOARDING:
            return _ONBOARDING_SCHEMA
        elif db == DB_TOPOLOGY:
            return _TOPOLOGY_SCHEMA
        elif db == DB_SWIFT:
            return _SWIFT_SCHEMA
        return _FABRIC_SCHEMA

    # ── Fabric DB: Shared operations ──────────────────────────────

    def save_audit(
        self, action: str, entity_id: str, details: str, module: str = ""
    ) -> str:
        """Write an audit log entry to the Fabric DB."""
        audit_id = str(uuid.uuid4())
        with self._connect() as conn:
            cur = conn.cursor()
            cur.execute(
                """
                INSERT INTO audit_trail (id, action, entity_id, details, module, timestamp)
                VALUES (%s, %s, %s, %s, %s, %s)
                """,
                (
                    audit_id,
                    action,
                    entity_id,
                    details,
                    module,
                    datetime.now(timezone.utc).isoformat(),
                ),
            )
        return audit_id

    def get_audit_trail(
        self, entity_id: Optional[str] = None, module: Optional[str] = None,
        limit: int = 100,
    ) -> List[Dict[str, Any]]:
        """Get audit trail entries from Fabric DB."""
        with self._connect() as conn:
            cur = conn.cursor()
            conditions = []
            params: List[Any] = []
            if entity_id:
                conditions.append("entity_id = %s")
                params.append(entity_id)
            if module:
                conditions.append("module = %s")
                params.append(module)

            where = ""
            if conditions:
                where = "WHERE " + " AND ".join(conditions)

            cur.execute(
                f"SELECT * FROM audit_trail {where} ORDER BY timestamp DESC LIMIT %s",
                params + [limit],
            )
            columns = [desc[0] for desc in cur.description]
            return [dict(zip(columns, row)) for row in cur.fetchall()]

    def save_ledger_record(self, record: Dict[str, Any]) -> str:
        """Save a ledger record to the Fabric DB."""
        record_id = record.get("record_id", str(uuid.uuid4()))
        with self._connect() as conn:
            cur = conn.cursor()
            cur.execute(
                """
                INSERT INTO ledger_records (
                    record_id, kore_id, uetr, entry_type, amount,
                    currency, account, posted_at, ledger_name, status
                ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                ON CONFLICT (record_id) DO NOTHING
                """,
                (
                    record_id,
                    record.get("kore_id", ""),
                    record.get("uetr", ""),
                    record.get("entry_type", ""),
                    record.get("amount", 0.0),
                    record.get("currency", "ZAR"),
                    record.get("account", ""),
                    record.get("posted_at", datetime.now(timezone.utc).isoformat()),
                    record.get("ledger_name", ""),
                    record.get("status", "POSTED"),
                ),
            )
        return record_id

    def get_ledger_records(self, kore_id: str) -> List[Dict[str, Any]]:
        """Get all ledger records for a transaction."""
        with self._connect() as conn:
            cur = conn.cursor()
            cur.execute(
                "SELECT * FROM ledger_records WHERE kore_id = %s ORDER BY posted_at",
                (kore_id,),
            )
            columns = [desc[0] for desc in cur.description]
            return [dict(zip(columns, row)) for row in cur.fetchall()]

    # ── Persistence DB: Transactions ──────────────────────────────

    def save_transaction(self, txn_data: Dict[str, Any]) -> str:
        """Save or update a transaction in the Persistence DB."""
        kore_id = txn_data["kore_id"]
        uetr = txn_data.get("uetr", "")
        with self._connect() as conn:
            cur = conn.cursor()
            cur.execute(
                """
                INSERT INTO transactions (
                    kore_id, uetr, amount, currency,
                    sender_bic, receiver_bic, sender_name, beneficiary_name,
                    beneficiary_account, beneficiary_country, payment_type,
                    current_state, risk_classification, created_at,
                    compliance_result, route, escrow, settlement,
                    reconciliation, paypack_path, visibility_broadcast,
                    metadata, full_data
                ) VALUES (
                    %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s,
                    %s, %s, %s, %s, %s, %s, %s, %s, %s
                )
                ON CONFLICT (kore_id) DO UPDATE SET
                    current_state = EXCLUDED.current_state,
                    compliance_result = EXCLUDED.compliance_result,
                    route = EXCLUDED.route,
                    escrow = EXCLUDED.escrow,
                    settlement = EXCLUDED.settlement,
                    reconciliation = EXCLUDED.reconciliation,
                    paypack_path = EXCLUDED.paypack_path,
                    visibility_broadcast = EXCLUDED.visibility_broadcast,
                    metadata = EXCLUDED.metadata,
                    full_data = EXCLUDED.full_data,
                    updated_at = NOW()
                """,
                (
                    kore_id,
                    uetr,
                    txn_data.get("amount", 0.0),
                    txn_data.get("currency", "ZAR"),
                    txn_data.get("sender_bic", ""),
                    txn_data.get("receiver_bic", ""),
                    txn_data.get("sender_name", ""),
                    txn_data.get("beneficiary_name", ""),
                    txn_data.get("beneficiary_account", ""),
                    txn_data.get("beneficiary_country", "ZA"),
                    txn_data.get("payment_type", "EFT"),
                    txn_data.get("current_state", "CREATED"),
                    txn_data.get("risk_classification", "domestic"),
                    txn_data.get("created_at", datetime.now(timezone.utc).isoformat()),
                    json.dumps(txn_data.get("compliance_result")),
                    json.dumps(txn_data.get("route")),
                    json.dumps(txn_data.get("escrow")),
                    json.dumps(txn_data.get("settlement")),
                    json.dumps(txn_data.get("reconciliation")),
                    txn_data.get("paypack_path"),
                    json.dumps(txn_data.get("visibility_broadcast")),
                    json.dumps(txn_data.get("metadata", {})),
                    json.dumps(txn_data),
                ),
            )

            # Save state history — delete + re-insert for consistency
            cur.execute(
                "DELETE FROM state_history WHERE kore_id = %s", (kore_id,)
            )
            for sh in txn_data.get("state_history", []):
                cur.execute(
                    """
                    INSERT INTO state_history (
                        id, kore_id, from_state, to_state,
                        reason, transitioned_at
                    ) VALUES (%s, %s, %s, %s, %s, %s)
                    """,
                    (
                        str(uuid.uuid4()),
                        kore_id,
                        sh.get("from_state", ""),
                        sh.get("to_state", ""),
                        sh.get("reason", ""),
                        sh.get("transitioned_at", ""),
                    ),
                )

            # Save bank slip
            slip = txn_data.get("bank_slip")
            if slip:
                cur.execute(
                    """
                    INSERT INTO bank_slips (
                        slip_id, kore_id, uetr, slip_type,
                        captured_at, artifact_path, artifact_hash
                    ) VALUES (%s, %s, %s, %s, %s, %s, %s)
                    ON CONFLICT (slip_id) DO NOTHING
                    """,
                    (
                        slip["slip_id"],
                        kore_id,
                        uetr,
                        slip["slip_type"],
                        slip["captured_at"],
                        slip.get("artifact_path"),
                        slip.get("artifact_hash"),
                    ),
                )

            # Save ledger records to Fabric DB (cross-module)
            for lr in txn_data.get("ledger_records", []):
                cur.execute(
                    """
                    INSERT INTO ledger_records (
                        record_id, kore_id, uetr, entry_type, amount,
                        currency, account, posted_at, ledger_name, status
                    ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                    ON CONFLICT (record_id) DO NOTHING
                    """,
                    (
                        lr["record_id"], kore_id, uetr,
                        lr["entry_type"], lr["amount"], lr["currency"],
                        lr["account"], lr["posted_at"], lr["ledger_name"],
                        lr.get("status", "POSTED"),
                    ),
                )

        return kore_id

    def get_transaction(self, kore_id: str) -> Optional[Dict[str, Any]]:
        """Get a transaction by Kore ID."""
        with self._connect() as conn:
            cur = conn.cursor()
            cur.execute(
                "SELECT full_data FROM transactions WHERE kore_id = %s",
                (kore_id,),
            )
            row = cur.fetchone()
            if row:
                return json.loads(row[0])
        return None

    def get_transaction_by_uetr(self, uetr: str) -> Optional[Dict[str, Any]]:
        """Get a transaction by UETR."""
        with self._connect() as conn:
            cur = conn.cursor()
            cur.execute(
                "SELECT full_data FROM transactions WHERE uetr = %s",
                (uetr,),
            )
            row = cur.fetchone()
            if row:
                return json.loads(row[0])
        return None

    def list_transactions(
        self,
        limit: int = 50,
        offset: int = 0,
        state: Optional[str] = None,
        currency: Optional[str] = None,
        sender_bic: Optional[str] = None,
        beneficiary_country: Optional[str] = None,
    ) -> Dict[str, Any]:
        """List transactions with optional filtering."""
        conditions = []
        params: List[Any] = []

        if state:
            conditions.append("current_state = %s")
            params.append(state)
        if currency:
            conditions.append("currency = %s")
            params.append(currency)
        if sender_bic:
            conditions.append("sender_bic = %s")
            params.append(sender_bic)
        if beneficiary_country:
            conditions.append("beneficiary_country = %s")
            params.append(beneficiary_country)

        where = ""
        if conditions:
            where = "WHERE " + " AND ".join(conditions)

        with self._connect() as conn:
            cur = conn.cursor()
            cur.execute(
                f"SELECT COUNT(*) FROM transactions {where}", params
            )
            total = cur.fetchone()[0]

            cur.execute(
                f"""
                SELECT kore_id, uetr, amount, currency, sender_bic, receiver_bic,
                       sender_name, beneficiary_name, current_state,
                       risk_classification, created_at
                FROM transactions {where}
                ORDER BY created_at DESC
                LIMIT %s OFFSET %s
                """,
                params + [limit, offset],
            )
            columns = [desc[0] for desc in cur.description]
            rows = [dict(zip(columns, row)) for row in cur.fetchall()]

        return {
            "total": total,
            "limit": limit,
            "offset": offset,
            "transactions": rows,
        }

    def search_transactions(self, query: str, limit: int = 20) -> List[Dict[str, Any]]:
        """Search transactions by Kore ID, UETR, sender/beneficiary name."""
        pattern = f"%{query}%"
        with self._connect() as conn:
            cur = conn.cursor()
            cur.execute(
                """
                SELECT kore_id, uetr, amount, currency, sender_name,
                       beneficiary_name, current_state, created_at
                FROM transactions
                WHERE kore_id LIKE %s OR uetr LIKE %s
                   OR sender_name LIKE %s OR beneficiary_name LIKE %s
                ORDER BY created_at DESC
                LIMIT %s
                """,
                (pattern, pattern, pattern, pattern, limit),
            )
            columns = [desc[0] for desc in cur.description]
            return [dict(zip(columns, row)) for row in cur.fetchall()]

    def get_bank_slip(self, kore_id: str) -> Optional[Dict[str, Any]]:
        """Get bank slip for a transaction."""
        with self._connect() as conn:
            cur = conn.cursor()
            cur.execute(
                "SELECT * FROM bank_slips WHERE kore_id = %s", (kore_id,)
            )
            row = cur.fetchone()
            if row:
                columns = [desc[0] for desc in cur.description]
                return dict(zip(columns, row))
        return None

    def save_dispatch(self, dispatch_data: Dict[str, Any]) -> str:
        """Save a rail dispatch record."""
        dispatch_id = dispatch_data.get("dispatch_id", str(uuid.uuid4()))
        with self._connect() as conn:
            cur = conn.cursor()
            cur.execute(
                """
                INSERT INTO dispatch_history (
                    dispatch_id, kore_id, uetr, sender_bic,
                    beneficiary_bic, amount, currency, rail_type,
                    rail_payment_id, status, dispatched_at
                ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                ON CONFLICT (dispatch_id) DO NOTHING
                """,
                (
                    dispatch_id,
                    dispatch_data.get("kore_id", ""),
                    dispatch_data.get("uetr", ""),
                    dispatch_data.get("sender_bic", ""),
                    dispatch_data.get("beneficiary_bic", ""),
                    dispatch_data.get("amount", 0.0),
                    dispatch_data.get("currency", "ZAR"),
                    dispatch_data.get("rail_type", ""),
                    dispatch_data.get("rail_payment_id", ""),
                    dispatch_data.get("status", ""),
                    dispatch_data.get("dispatched_at", datetime.now(timezone.utc).isoformat()),
                ),
            )
        return dispatch_id

    def save_bic_validation(self, result: Dict[str, Any]) -> None:
        """Save a BIC validation result."""
        with self._connect() as conn:
            cur = conn.cursor()
            cur.execute(
                """
                INSERT INTO bic_validations (
                    id, bic, valid, bank_code, country_code,
                    error_message, validated_at
                ) VALUES (%s, %s, %s, %s, %s, %s, %s)
                """,
                (
                    str(uuid.uuid4()),
                    result.get("bic", ""),
                    result.get("valid", False),
                    result.get("bank_code", ""),
                    result.get("country_code", ""),
                    result.get("error_message", ""),
                    result.get("validated_at", datetime.now(timezone.utc).isoformat()),
                ),
            )

    # ── Onboarding DB ─────────────────────────────────────────────

    def save_onboarding(self, record: Dict[str, Any]) -> str:
        """Save a bank onboarding record."""
        onboarding_id = record.get("onboarding_id", str(uuid.uuid4()))
        with self._connect() as conn:
            cur = conn.cursor()
            cur.execute(
                """
                INSERT INTO bank_onboarding (
                    onboarding_id, bank_name, bic, country_code,
                    status, phase, contact_name, contact_email,
                    rail_types, integration_notes, metadata,
                    started_at, completed_at
                ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                ON CONFLICT (onboarding_id) DO UPDATE SET
                    status = EXCLUDED.status,
                    phase = EXCLUDED.phase,
                    integration_notes = EXCLUDED.integration_notes,
                    metadata = EXCLUDED.metadata,
                    completed_at = EXCLUDED.completed_at,
                    updated_at = NOW()
                """,
                (
                    onboarding_id,
                    record.get("bank_name", ""),
                    record.get("bic", ""),
                    record.get("country_code", "ZA"),
                    record.get("status", "INITIATED"),
                    record.get("phase", "ASSESSMENT"),
                    record.get("contact_name", ""),
                    record.get("contact_email", ""),
                    json.dumps(record.get("rail_types", [])),
                    record.get("integration_notes", ""),
                    json.dumps(record.get("metadata", {})),
                    record.get("started_at", datetime.now(timezone.utc).isoformat()),
                    record.get("completed_at"),
                ),
            )
        return onboarding_id

    def list_onboarding(
        self, status: Optional[str] = None, country_code: Optional[str] = None,
        limit: int = 100,
    ) -> List[Dict[str, Any]]:
        """List onboarding records."""
        conditions = []
        params: List[Any] = []
        if status:
            conditions.append("status = %s")
            params.append(status)
        if country_code:
            conditions.append("country_code = %s")
            params.append(country_code)

        where = ""
        if conditions:
            where = "WHERE " + " AND ".join(conditions)

        with self._connect() as conn:
            cur = conn.cursor()
            cur.execute(
                f"SELECT * FROM bank_onboarding {where} ORDER BY started_at DESC LIMIT %s",
                params + [limit],
            )
            columns = [desc[0] for desc in cur.description]
            return [dict(zip(columns, row)) for row in cur.fetchall()]

    # ── Topology DB ───────────────────────────────────────────────

    def save_corridor(self, corridor: Dict[str, Any]) -> str:
        """Save a payment corridor."""
        corridor_id = corridor.get("corridor_id", str(uuid.uuid4()))
        with self._connect() as conn:
            cur = conn.cursor()
            cur.execute(
                """
                INSERT INTO corridors (
                    corridor_id, name, source_country, destination_country,
                    source_region, destination_region, status,
                    supported_rails, settlement_currencies,
                    regulatory_requirements, created_at, activated_at
                ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                ON CONFLICT (corridor_id) DO UPDATE SET
                    status = EXCLUDED.status,
                    activated_at = EXCLUDED.activated_at,
                    supported_rails = EXCLUDED.supported_rails,
                    updated_at = NOW()
                """,
                (
                    corridor_id,
                    corridor.get("name", ""),
                    corridor.get("source_country", ""),
                    corridor.get("destination_country", ""),
                    corridor.get("source_region", ""),
                    corridor.get("destination_region", ""),
                    corridor.get("status", "PLANNED"),
                    json.dumps(corridor.get("supported_rails", [])),
                    json.dumps(corridor.get("settlement_currencies", [])),
                    json.dumps(corridor.get("regulatory_requirements", [])),
                    corridor.get("created_at", datetime.now(timezone.utc).isoformat()),
                    corridor.get("activated_at"),
                ),
            )
        return corridor_id

    def list_corridors(
        self, status: Optional[str] = None, region: Optional[str] = None,
        limit: int = 100,
    ) -> List[Dict[str, Any]]:
        """List payment corridors."""
        conditions = []
        params: List[Any] = []
        if status:
            conditions.append("status = %s")
            params.append(status)
        if region:
            conditions.append("destination_region = %s")
            params.append(region)

        where = ""
        if conditions:
            where = "WHERE " + " AND ".join(conditions)

        with self._connect() as conn:
            cur = conn.cursor()
            cur.execute(
                f"SELECT * FROM corridors {where} ORDER BY created_at DESC LIMIT %s",
                params + [limit],
            )
            columns = [desc[0] for desc in cur.description]
            return [dict(zip(columns, row)) for row in cur.fetchall()]

    # ── SWIFT DB ──────────────────────────────────────────────────

    def save_swift_message(self, message: Dict[str, Any]) -> str:
        """Save a SWIFT message."""
        message_id = message.get("message_id", str(uuid.uuid4()))
        with self._connect() as conn:
            cur = conn.cursor()
            cur.execute(
                """
                INSERT INTO swift_messages (
                    message_id, message_type, uetr, sender_bic,
                    receiver_bic, content_hash, created_at
                ) VALUES (%s, %s, %s, %s, %s, %s, %s)
                ON CONFLICT (message_id) DO NOTHING
                """,
                (
                    message_id,
                    message.get("message_type", ""),
                    message.get("uetr", ""),
                    message.get("sender_bic", ""),
                    message.get("receiver_bic", ""),
                    message.get("content_hash", ""),
                    message.get("created_at", datetime.now(timezone.utc).isoformat()),
                ),
            )
        return message_id

    def save_gpi_tracker(self, tracker: Dict[str, Any]) -> str:
        """Save a SWIFT gpi tracker."""
        uetr = tracker.get("uetr", str(uuid.uuid4()))
        with self._connect() as conn:
            cur = conn.cursor()
            cur.execute(
                """
                INSERT INTO gpi_trackers (
                    uetr, status, originator_bic, beneficiary_bic,
                    amount, currency, charges_amount,
                    correspondent_chain, tracking_events,
                    settlement_date, completion_time, last_update
                ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                ON CONFLICT (uetr) DO UPDATE SET
                    status = EXCLUDED.status,
                    charges_amount = EXCLUDED.charges_amount,
                    correspondent_chain = EXCLUDED.correspondent_chain,
                    tracking_events = EXCLUDED.tracking_events,
                    settlement_date = EXCLUDED.settlement_date,
                    completion_time = EXCLUDED.completion_time,
                    last_update = EXCLUDED.last_update
                """,
                (
                    uetr,
                    tracker.get("status", "PDNG"),
                    tracker.get("originator_bic", ""),
                    tracker.get("beneficiary_bic", ""),
                    tracker.get("amount", 0.0),
                    tracker.get("currency", "USD"),
                    tracker.get("charges_amount", 0.0),
                    json.dumps(tracker.get("correspondent_chain", [])),
                    json.dumps(tracker.get("tracking_events", [])),
                    tracker.get("settlement_date"),
                    tracker.get("completion_time"),
                    tracker.get("last_update", datetime.now(timezone.utc).isoformat()),
                ),
            )
        return uetr

    def list_gpi_trackers(
        self, status: Optional[str] = None, limit: int = 100,
    ) -> List[Dict[str, Any]]:
        """List gpi trackers."""
        conditions = []
        params: List[Any] = []
        if status:
            conditions.append("status = %s")
            params.append(status)

        where = ""
        if conditions:
            where = "WHERE " + " AND ".join(conditions)

        with self._connect() as conn:
            cur = conn.cursor()
            cur.execute(
                f"SELECT * FROM gpi_trackers {where} ORDER BY last_update DESC LIMIT %s",
                params + [limit],
            )
            columns = [desc[0] for desc in cur.description]
            rows = []
            for row in cur.fetchall():
                d = dict(zip(columns, row))
                for json_field in ("correspondent_chain", "tracking_events"):
                    if isinstance(d.get(json_field), str):
                        d[json_field] = json.loads(d[json_field])
                rows.append(d)
            return rows

    # ── Statistics ────────────────────────────────────────────────

    def get_statistics(self) -> Dict[str, Any]:
        """Get database statistics across all module databases."""
        stats: Dict[str, Any] = {
            "backend": self.backend,
            "schema_version": self.SCHEMA_VERSION,
        }

        try:
            with self._connect() as conn:
                cur = conn.cursor()

                for table, key in [
                    ("transactions", "total_transactions"),
                    ("ledger_records", "total_ledger_records"),
                    ("bank_slips", "total_bank_slips"),
                    ("dispatch_history", "total_dispatches"),
                    ("audit_trail", "total_audit_entries"),
                ]:
                    try:
                        cur.execute(f"SELECT COUNT(*) FROM {table}")
                        stats[key] = cur.fetchone()[0]
                    except Exception:
                        conn.rollback()
                        stats[key] = 0

                # State distribution
                try:
                    cur.execute(
                        "SELECT current_state, COUNT(*) FROM transactions GROUP BY current_state"
                    )
                    stats["state_distribution"] = {
                        row[0]: row[1] for row in cur.fetchall()
                    }
                except Exception:
                    conn.rollback()
                    stats["state_distribution"] = {}

        except Exception as exc:
            stats["error"] = str(exc)

        return stats

    def close(self) -> None:
        """No persistent connection to close."""
        pass


# ── Unified database factory ─────────────────────────────────────────

def get_database(
    module: str = "fabric",
    connection_string: str = "",
    sqlite_fallback_path: str = "",
) -> Any:
    """
    Get the appropriate database instance for a module.

    When PostgreSQL is available (psycopg2 installed + connection string set),
    returns a KoreNetPGDatabase targeting the module's database.

    Otherwise falls back to KoreNetDatabase (SQLite).

    Args:
        module: One of 'fabric', 'persistence', 'onboarding', 'topology', 'swift'
        connection_string: Override PostgreSQL connection string
        sqlite_fallback_path: SQLite path for fallback mode

    Returns:
        KoreNetPGDatabase (PostgreSQL) or KoreNetDatabase (SQLite)
    """
    conn_str = connection_string or PG_CONNECTION_STRING

    if _pg_available() and conn_str:
        db_name_map = {
            "fabric": DB_FABRIC,
            "persistence": DB_PERSISTENCE,
            "onboarding": DB_ONBOARDING,
            "topology": DB_TOPOLOGY,
            "swift": DB_SWIFT,
        }
        db_name = db_name_map.get(module, DB_FABRIC)
        return KoreNetPGDatabase(connection_string=conn_str, database=db_name)

    # SQLite fallback
    from .database import KoreNetDatabase
    path = sqlite_fallback_path or os.environ.get("KORENET_DB_PATH", "korenet.db")
    return KoreNetDatabase(db_path=path)


# ── PostgreSQL Schema Definitions ────────────────────────────────────

_METADATA_TABLE = """
CREATE TABLE IF NOT EXISTS metadata (
    key TEXT PRIMARY KEY,
    value TEXT NOT NULL
);
"""

_FABRIC_SCHEMA = _METADATA_TABLE + """
CREATE TABLE IF NOT EXISTS audit_trail (
    id TEXT PRIMARY KEY,
    action TEXT NOT NULL,
    entity_id TEXT NOT NULL,
    details TEXT DEFAULT '',
    module TEXT DEFAULT '',
    timestamp TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_audit_entity ON audit_trail(entity_id);
CREATE INDEX IF NOT EXISTS idx_audit_timestamp ON audit_trail(timestamp);
CREATE INDEX IF NOT EXISTS idx_audit_module ON audit_trail(module);

CREATE TABLE IF NOT EXISTS ledger_records (
    record_id TEXT PRIMARY KEY,
    kore_id TEXT NOT NULL,
    uetr TEXT NOT NULL,
    entry_type TEXT NOT NULL,
    amount REAL NOT NULL,
    currency TEXT NOT NULL,
    account TEXT NOT NULL,
    posted_at TEXT NOT NULL,
    ledger_name TEXT NOT NULL,
    status TEXT DEFAULT 'POSTED'
);
CREATE INDEX IF NOT EXISTS idx_ledger_kore_id ON ledger_records(kore_id);
"""

_PERSISTENCE_SCHEMA = _METADATA_TABLE + """
CREATE TABLE IF NOT EXISTS transactions (
    kore_id TEXT PRIMARY KEY,
    uetr TEXT NOT NULL,
    amount REAL NOT NULL DEFAULT 0.0,
    currency TEXT NOT NULL DEFAULT 'ZAR',
    sender_bic TEXT DEFAULT '',
    receiver_bic TEXT DEFAULT '',
    sender_name TEXT DEFAULT '',
    beneficiary_name TEXT DEFAULT '',
    beneficiary_account TEXT DEFAULT '',
    beneficiary_country TEXT DEFAULT 'ZA',
    payment_type TEXT DEFAULT 'EFT',
    current_state TEXT NOT NULL DEFAULT 'CREATED',
    risk_classification TEXT DEFAULT 'domestic',
    created_at TEXT NOT NULL,
    compliance_result TEXT,
    route TEXT,
    escrow TEXT,
    settlement TEXT,
    reconciliation TEXT,
    paypack_path TEXT,
    visibility_broadcast TEXT,
    metadata TEXT DEFAULT '{}',
    full_data TEXT NOT NULL,
    updated_at TIMESTAMP DEFAULT NOW()
);
CREATE INDEX IF NOT EXISTS idx_transactions_uetr ON transactions(uetr);
CREATE INDEX IF NOT EXISTS idx_transactions_state ON transactions(current_state);
CREATE INDEX IF NOT EXISTS idx_transactions_sender_bic ON transactions(sender_bic);
CREATE INDEX IF NOT EXISTS idx_transactions_country ON transactions(beneficiary_country);
CREATE INDEX IF NOT EXISTS idx_transactions_created ON transactions(created_at);

CREATE TABLE IF NOT EXISTS state_history (
    id TEXT PRIMARY KEY,
    kore_id TEXT NOT NULL,
    from_state TEXT NOT NULL,
    to_state TEXT NOT NULL,
    reason TEXT DEFAULT '',
    transitioned_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_state_history_kore_id ON state_history(kore_id);

CREATE TABLE IF NOT EXISTS bank_slips (
    slip_id TEXT PRIMARY KEY,
    kore_id TEXT NOT NULL,
    uetr TEXT NOT NULL,
    slip_type TEXT NOT NULL,
    captured_at TEXT NOT NULL,
    artifact_path TEXT,
    artifact_hash TEXT
);

CREATE TABLE IF NOT EXISTS dispatch_history (
    dispatch_id TEXT PRIMARY KEY,
    kore_id TEXT NOT NULL,
    uetr TEXT NOT NULL,
    sender_bic TEXT NOT NULL,
    beneficiary_bic TEXT DEFAULT '',
    amount REAL NOT NULL,
    currency TEXT NOT NULL,
    rail_type TEXT NOT NULL,
    rail_payment_id TEXT DEFAULT '',
    status TEXT NOT NULL,
    dispatched_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS bic_validations (
    id TEXT PRIMARY KEY,
    bic TEXT NOT NULL,
    valid BOOLEAN NOT NULL,
    bank_code TEXT DEFAULT '',
    country_code TEXT DEFAULT '',
    error_message TEXT DEFAULT '',
    validated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS ledger_records (
    record_id TEXT PRIMARY KEY,
    kore_id TEXT NOT NULL,
    uetr TEXT NOT NULL,
    entry_type TEXT NOT NULL,
    amount REAL NOT NULL,
    currency TEXT NOT NULL,
    account TEXT NOT NULL,
    posted_at TEXT NOT NULL,
    ledger_name TEXT NOT NULL,
    status TEXT DEFAULT 'POSTED'
);
CREATE INDEX IF NOT EXISTS idx_ledger_kore_id ON ledger_records(kore_id);
"""

_ONBOARDING_SCHEMA = _METADATA_TABLE + """
CREATE TABLE IF NOT EXISTS bank_onboarding (
    onboarding_id TEXT PRIMARY KEY,
    bank_name TEXT NOT NULL,
    bic TEXT NOT NULL,
    country_code TEXT NOT NULL DEFAULT 'ZA',
    status TEXT NOT NULL DEFAULT 'INITIATED',
    phase TEXT NOT NULL DEFAULT 'ASSESSMENT',
    contact_name TEXT DEFAULT '',
    contact_email TEXT DEFAULT '',
    rail_types TEXT DEFAULT '[]',
    integration_notes TEXT DEFAULT '',
    metadata TEXT DEFAULT '{}',
    started_at TEXT NOT NULL,
    completed_at TEXT,
    updated_at TIMESTAMP DEFAULT NOW()
);
CREATE INDEX IF NOT EXISTS idx_onboarding_bic ON bank_onboarding(bic);
CREATE INDEX IF NOT EXISTS idx_onboarding_status ON bank_onboarding(status);

CREATE TABLE IF NOT EXISTS onboarding_checklists (
    id TEXT PRIMARY KEY,
    onboarding_id TEXT NOT NULL,
    phase TEXT NOT NULL,
    requirement TEXT NOT NULL,
    satisfied BOOLEAN DEFAULT FALSE,
    verified_by TEXT DEFAULT '',
    satisfied_at TEXT,
    notes TEXT DEFAULT ''
);
CREATE INDEX IF NOT EXISTS idx_checklist_onboarding ON onboarding_checklists(onboarding_id);
"""

_TOPOLOGY_SCHEMA = _METADATA_TABLE + """
CREATE TABLE IF NOT EXISTS corridors (
    corridor_id TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    source_country TEXT NOT NULL,
    destination_country TEXT NOT NULL,
    source_region TEXT DEFAULT '',
    destination_region TEXT DEFAULT '',
    status TEXT NOT NULL DEFAULT 'PLANNED',
    supported_rails TEXT DEFAULT '[]',
    settlement_currencies TEXT DEFAULT '[]',
    regulatory_requirements TEXT DEFAULT '[]',
    created_at TEXT NOT NULL,
    activated_at TEXT,
    updated_at TIMESTAMP DEFAULT NOW()
);
CREATE INDEX IF NOT EXISTS idx_corridor_status ON corridors(status);
CREATE INDEX IF NOT EXISTS idx_corridor_source ON corridors(source_country);
CREATE INDEX IF NOT EXISTS idx_corridor_dest ON corridors(destination_country);
CREATE INDEX IF NOT EXISTS idx_corridor_region ON corridors(destination_region);
"""

_SWIFT_SCHEMA = _METADATA_TABLE + """
CREATE TABLE IF NOT EXISTS swift_messages (
    message_id TEXT PRIMARY KEY,
    message_type TEXT NOT NULL,
    uetr TEXT NOT NULL,
    sender_bic TEXT NOT NULL,
    receiver_bic TEXT NOT NULL,
    content_hash TEXT DEFAULT '',
    created_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_swift_msg_uetr ON swift_messages(uetr);

CREATE TABLE IF NOT EXISTS gpi_trackers (
    uetr TEXT PRIMARY KEY,
    status TEXT NOT NULL DEFAULT 'PDNG',
    originator_bic TEXT NOT NULL,
    beneficiary_bic TEXT NOT NULL,
    amount REAL NOT NULL DEFAULT 0.0,
    currency TEXT NOT NULL DEFAULT 'USD',
    charges_amount REAL DEFAULT 0.0,
    correspondent_chain TEXT DEFAULT '[]',
    tracking_events TEXT DEFAULT '[]',
    settlement_date TEXT,
    completion_time TEXT,
    last_update TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_gpi_status ON gpi_trackers(status);
"""
