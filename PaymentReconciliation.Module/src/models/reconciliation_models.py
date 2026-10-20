"""
Universal Payment Reconciliation Database Models
Supports all 14 banks via provider field
Azure SQL / SQL Server (KoreNetProd) — PostgreSQL retired.
"""

import enum
import os

from sqlalchemy import (
    Boolean,
    Column,
    DateTime,
    Enum,
    Float,
    ForeignKey,
    Integer,
    String,
    Text,
    create_engine,
)
from sqlalchemy.orm import declarative_base, relationship, sessionmaker
from sqlalchemy.sql import func

DATABASE_URL = os.getenv("DATABASE_URL", "")


def _engine_url():
    if not DATABASE_URL:
        raise RuntimeError(
            "DATABASE_URL is required (mssql+pyodbc:// URL or ADO "
            "Server=...; connection string) — PostgreSQL is retired"
        )
    if DATABASE_URL.lower().startswith(("postgres://", "postgresql://")):
        raise ValueError("PostgreSQL DSN rejected — Azure SQL/SQL Server only")
    if DATABASE_URL.startswith("mssql"):
        return DATABASE_URL
    # ADO-style Server=tcp:host,1433;Database=...;User Id=...;Password=...
    from sqlalchemy.engine import URL

    kv = {}
    for part in DATABASE_URL.split(";"):
        if "=" in part:
            k, _, v = part.partition("=")
            kv[k.strip().lower()] = v.strip()
    odbc_parts = {
        "Driver": "{ODBC Driver 18 for SQL Server}",
        "SERVER": kv.get("server") or kv.get("data source") or kv.get("host", ""),
        "DATABASE": kv.get("database") or kv.get("initial catalog", "KoreNetProd"),
        "UID": kv.get("user id") or kv.get("uid") or kv.get("username", ""),
        "PWD": kv.get("password") or kv.get("pwd", ""),
        "Encrypt": "yes",
        "TrustServerCertificate": "no",
    }
    odbc = ";".join(f"{k}={v}" for k, v in odbc_parts.items() if v != "")
    return URL.create("mssql+pyodbc", query={"odbc_connect": odbc})


engine = create_engine(_engine_url(), echo=False, pool_pre_ping=True)
Session = sessionmaker(bind=engine)
Base = declarative_base()


class LedgerStatus(enum.Enum):
    PENDING = "PENDING"
    SETTLED = "SETTLED"
    PARTIAL = "PARTIAL"
    FAILED = "FAILED"


class Balance(Base):
    """Multi-provider balance tracking"""

    __tablename__ = "payment_balances"

    id = Column(Integer, primary_key=True, autoincrement=True)
    provider = Column(String, index=True, nullable=False)
    account_number = Column(String, index=True, nullable=False)
    available_balance = Column(Float, default=0.0)
    currency = Column(String, default="ZAR")
    last_updated = Column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )

    def __repr__(self):
        return f"<Balance(provider={self.provider}, account={self.account_number}, balance={self.available_balance} {self.currency})>"


class LedgerEntry(Base):
    """Expected payment ledger entries (invoices, bills, etc.)"""

    __tablename__ = "payment_ledger_entries"

    id = Column(Integer, primary_key=True, autoincrement=True)
    customer_ref = Column(String, index=True, nullable=False)
    account_number = Column(String, index=True, nullable=False)
    provider = Column(String, index=True, nullable=False)
    amount = Column(Float, nullable=False)
    currency = Column(String, default="ZAR")
    status = Column(Enum(LedgerStatus), default=LedgerStatus.PENDING)
    settled_amount = Column(Float, default=0.0)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())

    settlements = relationship("Settlement", back_populates="ledger_entry")

    def __repr__(self):
        return f"<LedgerEntry(id={self.id}, provider={self.provider}, status={self.status.value}, amount={self.amount})>"


class Settlement(Base):
    """Actual settlements received from providers via PACS webhook"""

    __tablename__ = "payment_settlements"

    id = Column(Integer, primary_key=True, autoincrement=True)
    provider = Column(String, index=True, nullable=False)
    provider_transaction_id = Column(String, unique=True, index=True, nullable=False)
    ledger_entry_id = Column(
        Integer, ForeignKey("payment_ledger_entries.id"), nullable=True
    )
    account_number = Column(String, index=True, nullable=False)
    amount = Column(Float, nullable=False)
    currency = Column(String, default="ZAR")
    status = Column(String, nullable=False)
    matched = Column(Boolean, default=False)
    pacs_message_id = Column(String, nullable=True)
    swift_reference = Column(String, nullable=True)
    uetr = Column(String, nullable=True)
    trn = Column(String, nullable=True)
    webhook_data = Column(Text, nullable=True)
    received_at = Column(DateTime(timezone=True), server_default=func.now())

    ledger_entry = relationship("LedgerEntry", back_populates="settlements")

    def __repr__(self):
        return f"<Settlement(id={self.id}, provider={self.provider}, txn={self.provider_transaction_id}, matched={self.matched})>"


class ReconciliationLog(Base):
    """Audit log for reconciliation runs"""

    __tablename__ = "reconciliation_logs"

    id = Column(Integer, primary_key=True, autoincrement=True)
    provider = Column(String, nullable=True)
    run_at = Column(DateTime(timezone=True), server_default=func.now())
    note = Column(String)
    success = Column(Boolean, nullable=False)
    settlements_processed = Column(Integer, default=0)
    ledgers_matched = Column(Integer, default=0)

    def __repr__(self):
        return f"<ReconciliationLog(id={self.id}, provider={self.provider}, success={self.success})>"


def init_db():
    """Initialize database tables"""
    Base.metadata.create_all(engine)


def get_session():
    """Get new database session"""
    return Session()
