"""Overdraft persistence layer — real PostgreSQL, CRM-schema compatible.

Connects to the SAME PostgreSQL database as the KoreNet CRM (crm_* tables) so
overdraft facilities can reference real CRM beneficiaries / accounts / bank
entities via foreign keys. All money is stored as NUMERIC and returned as exact
decimal strings (never float) per KoreNet exact-arithmetic policy.

This is a SYSTEM OF RECORD + reporting layer for the overdraft dashboard. It does
NOT execute payments or move money — it records facility/limit/drawdown/release
metadata and drives the dashboard views. Writes are audited.

Fail-safe: if no database is configured or reachable, every accessor returns a
structured {"db": False, ...} result so the UI shows an honest "no live data
source" state instead of fabricating figures.
"""

from __future__ import annotations

import json
import logging
import os
import re
import threading
import uuid
from datetime import datetime, timezone
from decimal import Decimal
from typing import Any, Dict, List, Optional

logger = logging.getLogger("overdraft.data")

try:  # psycopg2 is optional at import time; absence => honest no-DB state
    import psycopg2
    import psycopg2.extras
    import psycopg2.pool

    _PSYCOPG2 = True
except Exception:  # pragma: no cover
    _PSYCOPG2 = False

_POOL: Optional["psycopg2.pool.ThreadedConnectionPool"] = None
_POOL_LOCK = threading.Lock()
_BOOTSTRAPPED = False
_DB_LAST_ERROR: Optional[str] = None

# Env var names checked in order for the connection string.
_DSN_ENV_KEYS = (
    "KORENET_OVERDRAFT_PG_CONNECTION_STRING",
    "KORENET_CRM_PG_CONNECTION_STRING",
    "KORENET_PG_CONNECTION_STRING",
    "DATABASE_URL",
)


# ─────────────────────────── connection-string parsing ────────────────────
def _parse_ado(raw: str) -> Dict[str, str]:
    """Parse an ADO-style connection string (Server=..;Database=..;User Id=..)."""
    parts: Dict[str, str] = {}
    for seg in raw.split(";"):
        seg = seg.strip()
        if not seg or "=" not in seg:
            continue
        k, v = seg.split("=", 1)
        parts[k.strip().lower()] = v.strip()
    return parts


def _dsn_kwargs(database: Optional[str] = None) -> Optional[Dict[str, str]]:
    """Resolve a psycopg2 connect() kwargs dict from env, or None if unset."""
    raw = ""
    for key in _DSN_ENV_KEYS:
        val = os.getenv(key, "").strip()
        if val:
            raw = val
            break
    if not raw:
        return None

    # libpq URI form -> hand straight to psycopg2 via dsn
    if raw.startswith("postgres://") or raw.startswith("postgresql://"):
        return {"dsn": raw}

    # ADO-style -> keyword dict
    ado = _parse_ado(raw)
    if not ado:
        return None
    host = ado.get("server") or ado.get("host") or ado.get("data source", "")
    host = re.sub(r"^tcp:", "", host).split(",")[0].strip()
    kw: Dict[str, str] = {}
    if host:
        kw["host"] = host
    port = ado.get("port")
    if port:
        kw["port"] = port
    dbname = database or ado.get("database") or ado.get("initial catalog")
    if dbname:
        kw["dbname"] = dbname
    user = (
        ado.get("user id") or ado.get("uid") or ado.get("username") or ado.get("user")
    )
    if user:
        kw["user"] = user
    pwd = ado.get("password") or ado.get("pwd")
    if pwd:
        kw["password"] = pwd
    sslmode = ado.get("ssl mode") or ado.get("sslmode") or "require"
    kw["sslmode"] = (
        "require"
        if str(sslmode).lower() in ("require", "true", "required")
        else sslmode
    )
    kw["connect_timeout"] = "8"
    return kw


# ───────────────────────────── pool lifecycle ─────────────────────────────
def _get_pool() -> Optional["psycopg2.pool.ThreadedConnectionPool"]:
    global _POOL, _DB_LAST_ERROR
    if not _PSYCOPG2:
        _DB_LAST_ERROR = "psycopg2 not installed"
        return None
    if _POOL is not None:
        return _POOL
    with _POOL_LOCK:
        if _POOL is not None:
            return _POOL
        kw = _dsn_kwargs()
        if not kw:
            _DB_LAST_ERROR = "no connection string configured"
            return None
        try:
            _POOL = psycopg2.pool.ThreadedConnectionPool(1, 6, **kw)
            _DB_LAST_ERROR = None
            logger.info("overdraft.data: postgres pool established")
        except Exception as exc:  # pragma: no cover
            _DB_LAST_ERROR = f"{type(exc).__name__}: {exc}"
            logger.error("overdraft.data: pool init failed: %s", _DB_LAST_ERROR)
            _POOL = None
    return _POOL


class _Conn:
    """Context manager yielding a pooled connection (auto commit/rollback)."""

    def __enter__(self):
        self.pool = _get_pool()
        if self.pool is None:
            raise RuntimeError(_DB_LAST_ERROR or "database unavailable")
        self.conn = self.pool.getconn()
        return self.conn

    def __exit__(self, exc_type, exc, tb):
        try:
            if exc_type is None:
                self.conn.commit()
            else:
                self.conn.rollback()
        finally:
            self.pool.putconn(self.conn)


def db_available() -> bool:
    return _get_pool() is not None


def db_error() -> Optional[str]:
    return _DB_LAST_ERROR


# ───────────────────────────── schema bootstrap ───────────────────────────
_SCHEMA = """
CREATE TABLE IF NOT EXISTS overdraft_facilities (
    id UUID PRIMARY KEY,
    facility_ref TEXT UNIQUE NOT NULL,
    beneficiary_id UUID,
    account_id UUID,
    bank_entity_id UUID,
    client_name TEXT NOT NULL,
    bank_name TEXT,
    currency TEXT NOT NULL DEFAULT 'ZAR',
    limit_amount NUMERIC(20,2) NOT NULL DEFAULT 0,
    drawn_amount NUMERIC(20,2) NOT NULL DEFAULT 0,
    interest_rate NUMERIC(9,4),
    risk_rating TEXT,
    provision_amount NUMERIC(20,2) NOT NULL DEFAULT 0,
    lick_variant TEXT,
    status TEXT NOT NULL DEFAULT 'ACTIVE',
    opened_date DATE,
    expiry_date DATE,
    tenant_id TEXT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE TABLE IF NOT EXISTS overdraft_drawdowns (
    id UUID PRIMARY KEY,
    drawdown_ref TEXT UNIQUE NOT NULL,
    facility_id UUID NOT NULL REFERENCES overdraft_facilities(id) ON DELETE CASCADE,
    amount NUMERIC(20,2) NOT NULL,
    currency TEXT NOT NULL DEFAULT 'ZAR',
    purpose TEXT,
    status TEXT NOT NULL DEFAULT 'REQUESTED',
    governor_status TEXT,
    requested_by TEXT,
    requested_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE TABLE IF NOT EXISTS overdraft_releases (
    id UUID PRIMARY KEY,
    release_ref TEXT UNIQUE NOT NULL,
    facility_id UUID REFERENCES overdraft_facilities(id) ON DELETE CASCADE,
    drawdown_id UUID REFERENCES overdraft_drawdowns(id) ON DELETE SET NULL,
    amount NUMERIC(20,2) NOT NULL,
    auth_level TEXT,
    lick_signature TEXT,
    status TEXT NOT NULL DEFAULT 'PENDING',
    released_at TIMESTAMPTZ,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE TABLE IF NOT EXISTS overdraft_extensions (
    id UUID PRIMARY KEY,
    extension_ref TEXT UNIQUE NOT NULL,
    facility_id UUID NOT NULL REFERENCES overdraft_facilities(id) ON DELETE CASCADE,
    old_expiry DATE,
    new_expiry DATE,
    old_limit NUMERIC(20,2),
    new_limit NUMERIC(20,2),
    reason TEXT,
    status TEXT NOT NULL DEFAULT 'REQUESTED',
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE TABLE IF NOT EXISTS overdraft_courtesy_deposits (
    id UUID PRIMARY KEY,
    deposit_ref TEXT UNIQUE NOT NULL,
    facility_id UUID REFERENCES overdraft_facilities(id) ON DELETE CASCADE,
    amount NUMERIC(20,2) NOT NULL,
    currency TEXT NOT NULL DEFAULT 'ZAR',
    purpose TEXT,
    status TEXT NOT NULL DEFAULT 'APPLIED',
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE TABLE IF NOT EXISTS overdraft_audit_log (
    id UUID PRIMARY KEY,
    entity_type TEXT NOT NULL,
    entity_ref TEXT,
    action TEXT NOT NULL,
    actor TEXT,
    detail JSONB,
    correlation_id TEXT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS ix_od_drawdowns_facility ON overdraft_drawdowns(facility_id);
CREATE INDEX IF NOT EXISTS ix_od_releases_facility ON overdraft_releases(facility_id);
CREATE INDEX IF NOT EXISTS ix_od_extensions_facility ON overdraft_extensions(facility_id);
CREATE INDEX IF NOT EXISTS ix_od_audit_created ON overdraft_audit_log(created_at DESC);
"""

# Conditional foreign keys to CRM tables — added only when the CRM tables exist,
# making overdraft fully CRM-compatible without hard-failing if CRM is absent.
_CRM_FK = """
DO $$
BEGIN
    IF EXISTS (SELECT 1 FROM information_schema.tables WHERE table_name='crm_beneficiaries') THEN
        IF NOT EXISTS (SELECT 1 FROM information_schema.table_constraints
                       WHERE constraint_name='fk_odf_crm_beneficiary') THEN
            ALTER TABLE overdraft_facilities
                ADD CONSTRAINT fk_odf_crm_beneficiary
                FOREIGN KEY (beneficiary_id) REFERENCES crm_beneficiaries(id) ON DELETE SET NULL;
        END IF;
    END IF;
    IF EXISTS (SELECT 1 FROM information_schema.tables WHERE table_name='crm_accounts') THEN
        IF NOT EXISTS (SELECT 1 FROM information_schema.table_constraints
                       WHERE constraint_name='fk_odf_crm_account') THEN
            ALTER TABLE overdraft_facilities
                ADD CONSTRAINT fk_odf_crm_account
                FOREIGN KEY (account_id) REFERENCES crm_accounts(id) ON DELETE SET NULL;
        END IF;
    END IF;
    IF EXISTS (SELECT 1 FROM information_schema.tables WHERE table_name='crm_bank_entities') THEN
        IF NOT EXISTS (SELECT 1 FROM information_schema.table_constraints
                       WHERE constraint_name='fk_odf_crm_bank_entity') THEN
            ALTER TABLE overdraft_facilities
                ADD CONSTRAINT fk_odf_crm_bank_entity
                FOREIGN KEY (bank_entity_id) REFERENCES crm_bank_entities(id) ON DELETE SET NULL;
        END IF;
    END IF;
END $$;
"""


def bootstrap() -> bool:
    """Create the overdraft schema (idempotent). Returns True on success."""
    global _BOOTSTRAPPED, _DB_LAST_ERROR
    if _BOOTSTRAPPED:
        return True
    if not db_available():
        return False
    try:
        with _Conn() as conn:
            with conn.cursor() as cur:
                cur.execute(_SCHEMA)
                try:
                    cur.execute(_CRM_FK)
                except Exception as exc:  # FK is best-effort, never fatal
                    conn.rollback()
                    logger.warning("overdraft.data: CRM FK link skipped: %s", exc)
        _BOOTSTRAPPED = True
        logger.info("overdraft.data: schema bootstrapped")
        return True
    except Exception as exc:
        _DB_LAST_ERROR = f"bootstrap failed: {type(exc).__name__}: {exc}"
        logger.error(_DB_LAST_ERROR)
        return False


# ───────────────────────────── serialization ──────────────────────────────
def _jsonify(v: Any) -> Any:
    if isinstance(v, Decimal):
        return format(v, "f")  # exact decimal string, no float rounding
    if isinstance(v, (datetime,)):
        return v.astimezone(timezone.utc).isoformat()
    if hasattr(v, "isoformat"):
        return v.isoformat()
    if isinstance(v, uuid.UUID):
        return str(v)
    return v


def _rows(cur) -> List[Dict[str, Any]]:
    cols = [c.name for c in cur.description]
    return [{c: _jsonify(val) for c, val in zip(cols, r)} for r in cur.fetchall()]


def _one(cur) -> Optional[Dict[str, Any]]:
    row = cur.fetchone()
    if row is None:
        return None
    cols = [c.name for c in cur.description]
    return {c: _jsonify(val) for c, val in zip(cols, row)}


def _new_ref(prefix: str) -> str:
    return f"{prefix}-{uuid.uuid4().hex[:8].upper()}"


def _audit(
    cur,
    entity_type: str,
    entity_ref: str,
    action: str,
    actor: Optional[str],
    detail: Dict[str, Any],
    correlation_id: Optional[str],
) -> None:
    cur.execute(
        """INSERT INTO overdraft_audit_log
           (id, entity_type, entity_ref, action, actor, detail, correlation_id)
           VALUES (%s,%s,%s,%s,%s,%s,%s)""",
        (
            str(uuid.uuid4()),
            entity_type,
            entity_ref,
            action,
            actor,
            json.dumps(detail, default=str),
            correlation_id,
        ),
    )


# ─────────────────────────────── reads ────────────────────────────────────
def overview() -> Dict[str, Any]:
    if not bootstrap():
        return {"db": False, "reason": db_error() or "unavailable"}
    with _Conn() as conn:
        with conn.cursor() as cur:
            cur.execute("""SELECT
                     COUNT(*)                                             AS total_facilities,
                     COUNT(*) FILTER (WHERE status='ACTIVE')              AS active_facilities,
                     COALESCE(SUM(limit_amount),0)                        AS total_limit,
                     COALESCE(SUM(drawn_amount),0)                        AS total_drawn,
                     COALESCE(SUM(limit_amount - drawn_amount),0)         AS total_available,
                     COALESCE(SUM(provision_amount),0)                    AS total_provisions
                   FROM overdraft_facilities""")
            f = _one(cur) or {}
            cur.execute(
                "SELECT COUNT(*) AS c FROM overdraft_drawdowns WHERE status IN ('REQUESTED','PENDING_GOV')"
            )
            pending = (_one(cur) or {}).get("c", 0)
            cur.execute(
                "SELECT COUNT(*) AS c FROM overdraft_releases WHERE status IN ('PENDING','AWAITING')"
            )
            holds = (_one(cur) or {}).get("c", 0)
    limit = Decimal(str(f.get("total_limit", "0") or "0"))
    drawn = Decimal(str(f.get("total_drawn", "0") or "0"))
    util = (drawn / limit * 100) if limit > 0 else Decimal("0")
    return {
        "db": True,
        "totalFacilities": int(f.get("total_facilities", 0) or 0),
        "activeFacilities": int(f.get("active_facilities", 0) or 0),
        "totalExposure": format(limit, "f"),
        "drawnAmount": format(drawn, "f"),
        "availableAmount": format(
            Decimal(str(f.get("total_available", "0") or "0")), "f"
        ),
        "utilizationPct": format(util.quantize(Decimal("0.01")), "f"),
        "pendingDrawdowns": int(pending or 0),
        "governorHolds": int(holds or 0),
        "provisions": format(Decimal(str(f.get("total_provisions", "0") or "0")), "f"),
    }


def list_facilities(limit: int = 200) -> Dict[str, Any]:
    if not bootstrap():
        return {"db": False, "reason": db_error() or "unavailable", "facilities": []}
    with _Conn() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """SELECT id, facility_ref, client_name, bank_name, currency,
                          limit_amount, drawn_amount,
                          (limit_amount - drawn_amount) AS available_amount,
                          CASE WHEN limit_amount>0
                               THEN round(drawn_amount/limit_amount*100,2) ELSE 0 END AS utilization_pct,
                          interest_rate, risk_rating, provision_amount, lick_variant,
                          status, opened_date, expiry_date, beneficiary_id, account_id,
                          bank_entity_id, created_at
                   FROM overdraft_facilities
                   ORDER BY created_at DESC LIMIT %s""",
                (limit,),
            )
            return {"db": True, "facilities": _rows(cur)}


def list_drawdowns(limit: int = 200) -> Dict[str, Any]:
    if not bootstrap():
        return {"db": False, "reason": db_error() or "unavailable", "drawdowns": []}
    with _Conn() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """SELECT d.id, d.drawdown_ref, d.amount, d.currency, d.purpose, d.status,
                          d.governor_status, d.requested_by, d.requested_at,
                          f.facility_ref, f.client_name
                   FROM overdraft_drawdowns d
                   JOIN overdraft_facilities f ON f.id = d.facility_id
                   ORDER BY d.requested_at DESC LIMIT %s""",
                (limit,),
            )
            return {"db": True, "drawdowns": _rows(cur)}


def list_releases(limit: int = 200) -> Dict[str, Any]:
    if not bootstrap():
        return {"db": False, "reason": db_error() or "unavailable", "releases": []}
    with _Conn() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """SELECT r.id, r.release_ref, r.amount, r.auth_level, r.lick_signature,
                          r.status, r.released_at, f.facility_ref, d.drawdown_ref
                   FROM overdraft_releases r
                   LEFT JOIN overdraft_facilities f ON f.id = r.facility_id
                   LEFT JOIN overdraft_drawdowns d ON d.id = r.drawdown_id
                   ORDER BY r.created_at DESC LIMIT %s""",
                (limit,),
            )
            return {"db": True, "releases": _rows(cur)}


def list_extensions(limit: int = 200) -> Dict[str, Any]:
    if not bootstrap():
        return {"db": False, "reason": db_error() or "unavailable", "extensions": []}
    with _Conn() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """SELECT e.id, e.extension_ref, e.old_expiry, e.new_expiry,
                          e.old_limit, e.new_limit, e.reason, e.status, e.created_at,
                          f.facility_ref, f.client_name
                   FROM overdraft_extensions e
                   JOIN overdraft_facilities f ON f.id = e.facility_id
                   ORDER BY e.created_at DESC LIMIT %s""",
                (limit,),
            )
            return {"db": True, "extensions": _rows(cur)}


def list_courtesy(limit: int = 200) -> Dict[str, Any]:
    if not bootstrap():
        return {"db": False, "reason": db_error() or "unavailable", "deposits": []}
    with _Conn() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """SELECT c.id, c.deposit_ref, c.amount, c.currency, c.purpose, c.status,
                          c.created_at, f.facility_ref, f.client_name
                   FROM overdraft_courtesy_deposits c
                   LEFT JOIN overdraft_facilities f ON f.id = c.facility_id
                   ORDER BY c.created_at DESC LIMIT %s""",
                (limit,),
            )
            return {"db": True, "deposits": _rows(cur)}


def limits() -> Dict[str, Any]:
    """Per-facility limit/utilization controls (derived from facilities)."""
    if not bootstrap():
        return {"db": False, "reason": db_error() or "unavailable", "limits": []}
    with _Conn() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """SELECT facility_ref, client_name, currency, limit_amount, drawn_amount,
                          (limit_amount - drawn_amount) AS headroom,
                          CASE WHEN limit_amount>0
                               THEN round(drawn_amount/limit_amount*100,2) ELSE 0 END AS utilization_pct,
                          status
                   FROM overdraft_facilities ORDER BY utilization_pct DESC"""
            )
            return {"db": True, "limits": _rows(cur)}


def utilization() -> Dict[str, Any]:
    """Utilization buckets + per-facility utilization."""
    if not bootstrap():
        return {
            "db": False,
            "reason": db_error() or "unavailable",
            "buckets": [],
            "facilities": [],
        }
    with _Conn() as conn:
        with conn.cursor() as cur:
            cur.execute("""SELECT
                     COUNT(*) FILTER (WHERE limit_amount>0 AND drawn_amount/limit_amount>=0.9) AS critical,
                     COUNT(*) FILTER (WHERE limit_amount>0 AND drawn_amount/limit_amount>=0.7
                                      AND drawn_amount/limit_amount<0.9) AS warning,
                     COUNT(*) FILTER (WHERE limit_amount>0 AND drawn_amount/limit_amount<0.7) AS healthy,
                     COUNT(*) FILTER (WHERE limit_amount=0 OR limit_amount IS NULL) AS undrawn
                   FROM overdraft_facilities""")
            buckets = _one(cur) or {}
            cur.execute("""SELECT facility_ref, client_name,
                          CASE WHEN limit_amount>0
                               THEN round(drawn_amount/limit_amount*100,2) ELSE 0 END AS utilization_pct
                   FROM overdraft_facilities ORDER BY utilization_pct DESC LIMIT 100""")
            return {"db": True, "buckets": buckets, "facilities": _rows(cur)}


def credit_risk() -> Dict[str, Any]:
    """Portfolio credit-risk aggregates (derived, exact)."""
    if not bootstrap():
        return {
            "db": False,
            "reason": db_error() or "unavailable",
            "ratings": [],
            "portfolio": {},
        }
    with _Conn() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """SELECT COALESCE(risk_rating,'UNRATED') AS risk_rating,
                          COUNT(*) AS facilities,
                          COALESCE(SUM(limit_amount),0) AS exposure,
                          COALESCE(SUM(provision_amount),0) AS provisions
                   FROM overdraft_facilities GROUP BY risk_rating ORDER BY risk_rating"""
            )
            ratings = _rows(cur)
            cur.execute("""SELECT COALESCE(SUM(limit_amount),0) AS exposure,
                          COALESCE(SUM(provision_amount),0) AS provisions,
                          COUNT(*) FILTER (WHERE status IN ('CRITICAL','WARNING')) AS at_risk,
                          COUNT(*) FILTER (WHERE limit_amount>0 AND drawn_amount/limit_amount>=0.9) AS impaired
                   FROM overdraft_facilities""")
            portfolio = _one(cur) or {}
    exposure = Decimal(str(portfolio.get("exposure", "0") or "0"))
    provisions = Decimal(str(portfolio.get("provisions", "0") or "0"))
    cov = (provisions / exposure * 100) if exposure > 0 else Decimal("0")
    portfolio["provisionCoveragePct"] = format(cov.quantize(Decimal("0.01")), "f")
    return {"db": True, "ratings": ratings, "portfolio": portfolio}


def provisions() -> Dict[str, Any]:
    if not bootstrap():
        return {"db": False, "reason": db_error() or "unavailable", "provisions": []}
    with _Conn() as conn:
        with conn.cursor() as cur:
            cur.execute("""SELECT facility_ref, client_name, currency, limit_amount,
                          drawn_amount, provision_amount, risk_rating, status
                   FROM overdraft_facilities
                   WHERE provision_amount > 0 OR risk_rating IS NOT NULL
                   ORDER BY provision_amount DESC""")
            return {"db": True, "provisions": _rows(cur)}


def audit_log(limit: int = 200) -> Dict[str, Any]:
    if not bootstrap():
        return {"db": False, "reason": db_error() or "unavailable", "events": []}
    with _Conn() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """SELECT id, entity_type, entity_ref, action, actor, detail,
                          correlation_id, created_at
                   FROM overdraft_audit_log ORDER BY created_at DESC LIMIT %s""",
                (limit,),
            )
            return {"db": True, "events": _rows(cur)}


# ─────────────────────────────── writes ───────────────────────────────────
def create_facility(
    body: Dict[str, Any], actor: Optional[str], correlation_id: Optional[str]
) -> Dict[str, Any]:
    if not bootstrap():
        return {"db": False, "reason": db_error() or "unavailable"}
    ref = str(body.get("facility_ref") or _new_ref("ODF"))
    fid = str(uuid.uuid4())
    with _Conn() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """INSERT INTO overdraft_facilities
                   (id, facility_ref, beneficiary_id, account_id, bank_entity_id,
                    client_name, bank_name, currency, limit_amount, drawn_amount,
                    interest_rate, risk_rating, provision_amount, lick_variant,
                    status, opened_date, expiry_date, tenant_id)
                   VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)
                   RETURNING id, facility_ref""",
                (
                    fid,
                    ref,
                    body.get("beneficiary_id") or None,
                    body.get("account_id") or None,
                    body.get("bank_entity_id") or None,
                    body.get("client_name") or "UNSPECIFIED",
                    body.get("bank_name"),
                    (body.get("currency") or "ZAR").upper(),
                    Decimal(str(body.get("limit_amount", "0") or "0")),
                    Decimal(str(body.get("drawn_amount", "0") or "0")),
                    body.get("interest_rate"),
                    body.get("risk_rating"),
                    Decimal(str(body.get("provision_amount", "0") or "0")),
                    body.get("lick_variant"),
                    (body.get("status") or "ACTIVE").upper(),
                    body.get("opened_date"),
                    body.get("expiry_date"),
                    body.get("tenant_id"),
                ),
            )
            out = _one(cur)
            _audit(
                cur,
                "facility",
                ref,
                "CREATE",
                actor,
                {
                    "client_name": body.get("client_name"),
                    "limit_amount": str(body.get("limit_amount")),
                },
                correlation_id,
            )
    return {"db": True, "created": out}


def _facility_id(cur, facility_ref: str) -> Optional[str]:
    cur.execute(
        "SELECT id FROM overdraft_facilities WHERE facility_ref=%s", (facility_ref,)
    )
    row = cur.fetchone()
    return str(row[0]) if row else None


def create_drawdown(
    body: Dict[str, Any], actor: Optional[str], correlation_id: Optional[str]
) -> Dict[str, Any]:
    if not bootstrap():
        return {"db": False, "reason": db_error() or "unavailable"}
    facility_ref = body.get("facility_ref")
    if not facility_ref:
        return {"db": True, "error": "facility_ref required"}
    ref = str(body.get("drawdown_ref") or _new_ref("DDR"))
    did = str(uuid.uuid4())
    with _Conn() as conn:
        with conn.cursor() as cur:
            fid = _facility_id(cur, facility_ref)
            if not fid:
                return {"db": True, "error": f"unknown facility_ref {facility_ref}"}
            cur.execute(
                """INSERT INTO overdraft_drawdowns
                   (id, drawdown_ref, facility_id, amount, currency, purpose,
                    status, governor_status, requested_by)
                   VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s)
                   RETURNING id, drawdown_ref, status""",
                (
                    did,
                    ref,
                    fid,
                    Decimal(str(body.get("amount", "0") or "0")),
                    (body.get("currency") or "ZAR").upper(),
                    body.get("purpose"),
                    (body.get("status") or "REQUESTED").upper(),
                    body.get("governor_status") or "PENDING",
                    actor or body.get("requested_by"),
                ),
            )
            out = _one(cur)
            _audit(
                cur,
                "drawdown",
                ref,
                "CREATE",
                actor,
                {"facility_ref": facility_ref, "amount": str(body.get("amount"))},
                correlation_id,
            )
    return {"db": True, "created": out}


def create_extension(
    body: Dict[str, Any], actor: Optional[str], correlation_id: Optional[str]
) -> Dict[str, Any]:
    if not bootstrap():
        return {"db": False, "reason": db_error() or "unavailable"}
    facility_ref = body.get("facility_ref")
    if not facility_ref:
        return {"db": True, "error": "facility_ref required"}
    ref = str(body.get("extension_ref") or _new_ref("EXT"))
    eid = str(uuid.uuid4())
    with _Conn() as conn:
        with conn.cursor() as cur:
            fid = _facility_id(cur, facility_ref)
            if not fid:
                return {"db": True, "error": f"unknown facility_ref {facility_ref}"}
            cur.execute(
                """INSERT INTO overdraft_extensions
                   (id, extension_ref, facility_id, old_expiry, new_expiry,
                    old_limit, new_limit, reason, status)
                   VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s)
                   RETURNING id, extension_ref""",
                (
                    eid,
                    ref,
                    fid,
                    body.get("old_expiry"),
                    body.get("new_expiry"),
                    _num_or_none(body.get("old_limit")),
                    _num_or_none(body.get("new_limit")),
                    body.get("reason"),
                    (body.get("status") or "REQUESTED").upper(),
                ),
            )
            out = _one(cur)
            _audit(
                cur,
                "extension",
                ref,
                "CREATE",
                actor,
                {"facility_ref": facility_ref},
                correlation_id,
            )
    return {"db": True, "created": out}


def create_courtesy(
    body: Dict[str, Any], actor: Optional[str], correlation_id: Optional[str]
) -> Dict[str, Any]:
    if not bootstrap():
        return {"db": False, "reason": db_error() or "unavailable"}
    ref = str(body.get("deposit_ref") or _new_ref("CDP"))
    cid = str(uuid.uuid4())
    facility_ref = body.get("facility_ref")
    with _Conn() as conn:
        with conn.cursor() as cur:
            fid = _facility_id(cur, facility_ref) if facility_ref else None
            cur.execute(
                """INSERT INTO overdraft_courtesy_deposits
                   (id, deposit_ref, facility_id, amount, currency, purpose, status)
                   VALUES (%s,%s,%s,%s,%s,%s,%s)
                   RETURNING id, deposit_ref""",
                (
                    cid,
                    ref,
                    fid,
                    Decimal(str(body.get("amount", "0") or "0")),
                    (body.get("currency") or "ZAR").upper(),
                    body.get("purpose"),
                    (body.get("status") or "APPLIED").upper(),
                ),
            )
            out = _one(cur)
            _audit(
                cur,
                "courtesy_deposit",
                ref,
                "CREATE",
                actor,
                {"facility_ref": facility_ref, "amount": str(body.get("amount"))},
                correlation_id,
            )
    return {"db": True, "created": out}


def _num_or_none(v: Any) -> Optional[Decimal]:
    if v is None or v == "":
        return None
    try:
        return Decimal(str(v))
    except Exception:
        return None
