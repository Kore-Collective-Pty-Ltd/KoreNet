# W17-TRUTH: asserted payment/settlement statuses in operator/report
# output relabelled UNVERIFIED / NOT_* / UNCONFIRMED / NOT_POSTED — this
# surface holds no rail/ledger/bank evidence. truthNote: read/report
# surface; status fields emitted here are claims, not evidence, unless
# explicitly evidenced upstream.
from __future__ import annotations
from datetime import datetime, timezone

import datetime as dt
from typing import Any, Dict, Optional, List

from sqlalchemy import (
    MetaData,
    Table,
    Column,
    String,
    Float,
    Boolean,
    DateTime,
    create_engine,
    insert,
    update,
)
from sqlalchemy.engine import Engine

_engine: Optional[Engine] = None
_metadata = MetaData()

transactions_table = Table(
    "transactions",
    _metadata,
    Column("id", String(128), primary_key=True),
    Column("currency", String(16), nullable=False),
    Column("amount", Float, nullable=False),
    Column("bank_account", String(256), nullable=True),
    Column("status", String(32), nullable=False),
    Column("bank_ack", Boolean, nullable=True),
    Column(
        "escrow_chain", String(4000), nullable=True
    ),  # JSON string of escrow contracts
    Column("final_state_hash", String(64), nullable=True),  # SHA-256 hash for audit
    Column("layer_progression", String(1000), nullable=True),  # Layer completion status
    Column(
        "master_escrow_address", String(42), nullable=True
    ),  # Master escrow contract address
    Column("created_at", DateTime, nullable=False, default=dt.datetime.utcnow),
)

ledger_table = Table(
    "ledger",
    _metadata,
    Column("id", String(128), primary_key=True),
    Column("currency", String(16), nullable=False),
    Column("amount", Float, nullable=False),
    Column("bank_account", String(256), nullable=True),
    Column("status", String(32), nullable=False),
    Column(
        "escrow_chain", String(4000), nullable=True
    ),  # JSON string of escrow contracts
    Column("final_state_hash", String(64), nullable=True),  # SHA-256 hash for audit
    Column("settlement_confirmation", String(64), nullable=True),  # Settlement hash
    Column(
        "reconciliation_proof", String(64), nullable=True
    ),  # Reconciliation proof hash
    Column("recorded_at", DateTime, nullable=False, default=dt.datetime.utcnow),
)

# New table for escrow contract tracking
escrow_contracts_table = Table(
    "escrow_contracts",
    _metadata,
    Column("contract_address", String(42), primary_key=True),
    Column("transaction_id", String(128), nullable=False),
    Column("escrow_type", String(64), nullable=False),
    Column("layer", String(16), nullable=False),  # Layer 0-5
    Column("status", String(32), nullable=False),
    Column("locked_amount", Float, nullable=True),
    Column("functions_available", String(1000), nullable=True),  # JSON array
    Column("state_hash", String(64), nullable=True),
    Column("created_at", DateTime, nullable=False, default=dt.datetime.utcnow),
    Column("updated_at", DateTime, nullable=False, default=dt.datetime.utcnow),
)


def init_db(db_url: str) -> Engine:
    global _engine
    _engine = create_engine(db_url, future=True)
    _metadata.create_all(_engine)
    return _engine


def get_engine() -> Engine:
    if _engine is None:
        # Default to SQLite file in the repo if not initialized
        return init_db("sqlite:///./.korenet.db")
    return _engine


def upsert_transaction(tx: Dict[str, Any]) -> None:
    import json

    engine = get_engine()
    values = {
        "id": tx["id"],
        "currency": tx["currency"],
        "amount": float(tx["amount"]),
        "bank_account": tx.get("bank_account"),
        "status": tx.get("status", "pending"),
        "bank_ack": (
            bool(tx.get("bank_ack")) if tx.get("bank_ack") is not None else None
        ),
        "escrow_chain": (
            json.dumps(tx.get("escrow_chain", [])) if tx.get("escrow_chain") else None
        ),
        "final_state_hash": tx.get("final_state_hash"),
        "layer_progression": tx.get("layer_progression"),
        "master_escrow_address": tx.get("master_escrow_address"),
        "created_at": dt.datetime.now(timezone.utc),
    }
    with engine.begin() as conn:
        # Try update, else insert
        res = conn.execute(
            update(transactions_table)
            .where(transactions_table.c.id == values["id"])
            .values(**values)
        )
        if res.rowcount == 0:
            conn.execute(insert(transactions_table).values(**values))


def upsert_ledger_entry(entry: Dict[str, Any]) -> None:
    import json

    engine = get_engine()
    values = {
        "id": entry["id"],
        "currency": entry["currency"],
        "amount": float(entry["amount"]),
        "bank_account": entry.get("bank_account"),
        "status": entry.get("status", "completed"),
        "escrow_chain": (
            json.dumps(entry.get("escrow_chain", []))
            if entry.get("escrow_chain")
            else None
        ),
        "final_state_hash": entry.get("final_state_hash"),
        "settlement_confirmation": entry.get("settlement_confirmation"),
        "reconciliation_proof": entry.get("reconciliation_proof"),
        "recorded_at": dt.datetime.now(timezone.utc),
    }
    with engine.begin() as conn:
        res = conn.execute(
            update(ledger_table)
            .where(ledger_table.c.id == values["id"])
            .values(**values)
        )
        if res.rowcount == 0:
            conn.execute(insert(ledger_table).values(**values))


def upsert_escrow_contract(escrow: Dict[str, Any]) -> None:
    """Insert or update escrow contract tracking"""
    import json

    engine = get_engine()
    values = {
        "contract_address": escrow["contract_address"],
        "transaction_id": escrow["transaction_id"],
        "escrow_type": escrow["escrow_type"],
        "layer": escrow.get("layer", "unknown"),
        "status": escrow.get("status", "initiated"),
        "locked_amount": (
            float(escrow["locked_amount"]) if escrow.get("locked_amount") else None
        ),
        "functions_available": json.dumps(escrow.get("functions", [])),
        "state_hash": escrow.get("state_hash"),
        "created_at": dt.datetime.now(timezone.utc),
        "updated_at": dt.datetime.now(timezone.utc),
    }
    with engine.begin() as conn:
        res = conn.execute(
            update(escrow_contracts_table)
            .where(
                escrow_contracts_table.c.contract_address == values["contract_address"]
            )
            .values(**values)
        )
        if res.rowcount == 0:
            conn.execute(insert(escrow_contracts_table).values(**values))


def get_escrow_contracts_for_transaction(transaction_id: str) -> List[Dict[str, Any]]:
    """Get all escrow contracts for a transaction"""
    engine = get_engine()
    with engine.begin() as conn:
        result = conn.execute(
            escrow_contracts_table.select()
            .where(escrow_contracts_table.c.transaction_id == transaction_id)
            .order_by(escrow_contracts_table.c.created_at)
        )
        return [dict(row) for row in result.fetchall()]


def update_escrow_status(
    contract_address: str, new_status: str, state_hash: Optional[str] = None
) -> None:
    """Update escrow contract status"""
    engine = get_engine()
    values = {
        "status": new_status,
        "updated_at": dt.datetime.now(timezone.utc),
    }
    if state_hash:
        values["state_hash"] = state_hash

    with engine.begin() as conn:
        conn.execute(
            update(escrow_contracts_table)
            .where(escrow_contracts_table.c.contract_address == contract_address)
            .values(**values)
        )
