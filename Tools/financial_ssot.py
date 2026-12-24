#!/usr/bin/env python3
"""
KoreNet Financial SSOT - Azure SQL (KoreNetProd) single source of truth.

All value-linked transactional records (NCDs, corporate NCDs, bonds, T-bills,
vaults, payments, transfers, overdrafts, courtesy deposits) are read from
crm.financial_ssot in KoreNetProd.

Set KORENET_SQL_CONNECTION_STRING (or SQL_CONNECTION_STRING /
ConnectionStrings__FabricSqlDb) before use.
"""

from __future__ import annotations

import json
import os
import uuid
from contextlib import contextmanager
from datetime import date
from pathlib import Path
from typing import Any, Dict, Generator, Iterable, List, Optional

REPO_ROOT = Path(__file__).resolve().parent.parent

import sys

if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))
if str(REPO_ROOT / "Scripts") not in sys.path:
    sys.path.insert(0, str(REPO_ROOT / "Scripts"))

try:
    from dotenv import load_dotenv

    load_dotenv(REPO_ROOT / ".env")
except ImportError:
    pass

_BUCKET_TO_RECORD_TYPE = {
    "ncds": "NCD",
    "zncd": "ZNCD",
    "corporate_ncds": "CORPORATE_NCD",
    "bonds": "BOND",
    "treasury_bills": "TREASURY_BILL",
    "other_instruments": "OTHER",
}

SSOT_TABLE = "crm.financial_ssot"


def _connection_string() -> str:
    """Resolve the SQL Server DSN. Raises if unavailable (no JSON fallbacks)."""
    resolved = _resolve_connection_string()
    if not resolved:
        raise RuntimeError(
            "Azure SQL SSOT required. Set KORENET_SQL_CONNECTION_STRING or ensure "
            "kubectl access to korenet-secrets "
            "(database-connection-string / sql-connection-string)."
        )
    return _ensure_prod_database(resolved)


def _resolve_connection_string() -> str:
    from _sql_env import try_sql_connection_string

    resolved = try_sql_connection_string()
    if resolved:
        return resolved
    for key in (
        "KORENET_CRM_SQL_CONNECTION_STRING",
        "ConnectionStrings__FabricDb",
        "FABRIC_DB_CONNECTION_STRING",
        "DATABASE_CONNECTION_STRING",
    ):
        val = os.environ.get(key, "").strip()
        if val:
            return val
    return _load_connection_from_k8s_secret()


def _ensure_prod_database(conn_str: str) -> str:
    """Repoint the connstring's Database at KoreNetProd (consolidated SSOT)."""
    import re

    conn_str = conn_str.strip()
    if re.search(r"(?i)(^|;)\s*database\s*=", conn_str):
        return re.sub(
            r"(?i)(^|;)\s*database\s*=[^;]*", r"\1Database=KoreNetProd", conn_str
        )
    return conn_str + ";Database=KoreNetProd"


def _load_connection_from_k8s_secret() -> str:
    import base64
    import subprocess

    secret_keys = (
        "KORENET_SQL_CONNECTION_STRING",
        "SQL_CONNECTION_STRING",
        "database-connection-string",
        "sql-connection-string",
        "ConnectionStrings__FabricSqlDb",
    )
    for ns in ("default", "korenet"):
        proc = subprocess.run(
            ["kubectl", "get", "secret", "korenet-secrets", "-n", ns, "-o", "json"],
            capture_output=True,
            text=True,
        )
        if proc.returncode != 0:
            continue
        data = json.loads(proc.stdout).get("data") or {}
        for key in secret_keys:
            if key not in data:
                continue
            raw = base64.b64decode(data[key]).decode("utf-8").strip()
            if raw:
                return raw
    return ""


def is_configured() -> bool:
    try:
        return bool(_resolve_connection_string())
    except Exception:
        return False


def require_sql() -> str:
    return _connection_string()


# Compat alias — kept so existing importers do not break; returns a SQL connstring.
def require_postgres() -> str:  # noqa: D401 - retired name, SQL-backed now
    return _connection_string()


@contextmanager
def connect(database: str = "KoreNetProd") -> Generator[Any, None, None]:
    from _sql_env import connect as sql_connect

    conn = sql_connect(require_sql(), database=database or None)
    conn.autocommit = False
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


_SCHEMA_DDL = """
IF NOT EXISTS (SELECT 1 FROM sys.schemas WHERE name = N'crm')
    EXEC (N'CREATE SCHEMA crm');
IF OBJECT_ID(N'crm.financial_ssot', 'U') IS NULL
CREATE TABLE crm.financial_ssot (
    id                  uniqueidentifier NOT NULL CONSTRAINT DF_financial_ssot_id DEFAULT newid() PRIMARY KEY,
    record_id           nvarchar(200) NOT NULL,
    record_type         nvarchar(50)  NOT NULL,
    category            nvarchar(50)  NOT NULL CONSTRAINT DF_financial_ssot_cat DEFAULT 'instrument',
    name                nvarchar(400),
    issuer              nvarchar(400),
    holder              nvarchar(400),
    currency            char(3)       CONSTRAINT DF_financial_ssot_ccy DEFAULT 'USD',
    amount              numeric(24, 4),
    face_value          numeric(24, 4),
    isin                nvarchar(20),
    cusip               nvarchar(20),
    instrument_kore_id  nvarchar(100),
    uetr                nvarchar(36),
    status              nvarchar(30)  CONSTRAINT DF_financial_ssot_status DEFAULT 'ACTIVE',
    issue_date          date,
    maturity_date       date,
    sector              nvarchar(100),
    country             nvarchar(100),
    source_system       nvarchar(100) NOT NULL,
    source_path         nvarchar(500),
    metadata            nvarchar(max) CONSTRAINT DF_financial_ssot_meta DEFAULT '{}'
                        CHECK (ISJSON(metadata) = 1),
    ssot_effective_from date NOT NULL CONSTRAINT DF_financial_ssot_eff DEFAULT CAST(getdate() AS date),
    imported_at         datetimeoffset CONSTRAINT DF_financial_ssot_imp DEFAULT sysdatetimeoffset(),
    updated_at          datetimeoffset CONSTRAINT DF_financial_ssot_upd DEFAULT sysdatetimeoffset(),
    CONSTRAINT financial_ssot_uq UNIQUE (record_id, source_system)
);
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'financial_ssot_record_type_idx'
    AND object_id = OBJECT_ID(N'crm.financial_ssot'))
    CREATE INDEX financial_ssot_record_type_idx ON crm.financial_ssot (record_type);
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'financial_ssot_isin_idx'
    AND object_id = OBJECT_ID(N'crm.financial_ssot'))
    CREATE INDEX financial_ssot_isin_idx ON crm.financial_ssot (isin) WHERE isin IS NOT NULL;
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'financial_ssot_category_idx'
    AND object_id = OBJECT_ID(N'crm.financial_ssot'))
    CREATE INDEX financial_ssot_category_idx ON crm.financial_ssot (category);
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'financial_ssot_source_idx'
    AND object_id = OBJECT_ID(N'crm.financial_ssot'))
    CREATE INDEX financial_ssot_source_idx ON crm.financial_ssot (source_system);
"""


def ensure_schema() -> None:
    with connect() as conn:
        with conn.cursor() as cur:
            cur.execute(_SCHEMA_DDL)


def _parse_date(raw: Any) -> Optional[date]:
    if not raw:
        return None
    try:
        return date.fromisoformat(str(raw)[:10])
    except ValueError:
        return None


def _update_params(record: Dict[str, Any]) -> tuple:
    return (
        record["record_type"], record["category"], record.get("name"),
        record.get("issuer"), record.get("holder"), record.get("currency"),
        record.get("amount"), record.get("face_value"), record.get("isin"),
        record.get("cusip"), record.get("instrument_kore_id"), record.get("uetr"),
        record.get("status"), record.get("issue_date"), record.get("maturity_date"),
        record.get("sector"), record.get("country"), record.get("source_path"),
        json.dumps(record.get("metadata") or {}),
        record["record_id"], record["source_system"],
    )


def _insert_params(record: Dict[str, Any]) -> tuple:
    return (
        record["record_id"], record["record_type"], record["category"],
        record.get("name"), record.get("issuer"), record.get("holder"),
        record.get("currency"), record.get("amount"), record.get("face_value"),
        record.get("isin"), record.get("cusip"), record.get("instrument_kore_id"),
        record.get("uetr"), record.get("status"), record.get("issue_date"),
        record.get("maturity_date"), record.get("sector"), record.get("country"),
        record["source_system"], record.get("source_path"),
        json.dumps(record.get("metadata") or {}),
    )


_UPSERT_SQL = f"""
UPDATE {SSOT_TABLE} SET
    record_type = ?, category = ?, name = ?, issuer = ?, holder = ?,
    currency = ?, amount = ?, face_value = ?, isin = ?, cusip = ?,
    instrument_kore_id = ?, uetr = ?, status = ?, issue_date = ?,
    maturity_date = ?, sector = ?, country = ?, source_path = ?,
    metadata = ?, updated_at = sysdatetimeoffset()
WHERE record_id = ? AND source_system = ?;
IF @@ROWCOUNT = 0
INSERT INTO {SSOT_TABLE} (
    record_id, record_type, category, name, issuer, holder,
    currency, amount, face_value, isin, cusip, instrument_kore_id,
    uetr, status, issue_date, maturity_date, sector, country,
    source_system, source_path, metadata
) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?);
"""


def upsert_record(record: Dict[str, Any], *, dry_run: bool = False) -> str:
    record_id = record["record_id"]
    if dry_run:
        return record_id
    with connect() as conn:
        with conn.cursor() as cur:
            cur.execute(_UPSERT_SQL, _update_params(record) + _insert_params(record))
    return record_id


def upsert_many(records: Iterable[Dict[str, Any]], *, dry_run: bool = False) -> int:
    batch = list(records)
    if dry_run:
        return len(batch)
    if not batch:
        return 0
    with connect() as conn:
        with conn.cursor() as cur:
            for rec in batch:
                cur.execute(_UPSERT_SQL, _update_params(rec) + _insert_params(rec))
    return len(batch)


def list_records(
    *,
    record_types: Optional[List[str]] = None,
    exclude_kore_issuer: bool = False,
) -> List[Dict[str, Any]]:
    clauses = ["1=1"]
    params: List[Any] = []
    if record_types:
        clauses.append("record_type IN (SELECT CAST(value AS nvarchar(50)) FROM STRING_SPLIT(?, ','))")
        params.append(",".join(record_types))
    if exclude_kore_issuer:
        clauses.append("(issuer IS NULL OR issuer NOT LIKE ?)")
        params.append("%kore%")

    sql = f"""
        SELECT record_id, record_type, category, name, issuer, holder, currency,
               amount, face_value, isin, cusip, instrument_kore_id, uetr,
               status, issue_date, maturity_date, sector, country,
               source_system, source_path, metadata, imported_at, updated_at
        FROM {SSOT_TABLE}
        WHERE {' AND '.join(clauses)}
        ORDER BY CASE WHEN face_value IS NULL THEN 1 ELSE 0 END,
                 face_value DESC, issuer, record_id
    """
    with connect() as conn:
        cur = conn.dict_cursor()
        try:
            cur.execute(sql, tuple(params))
            rows = cur.fetchall()
        finally:
            cur.close()

    out = []
    for row in rows:
        d = dict(row)
        if isinstance(d.get("metadata"), str):
            d["metadata"] = json.loads(d["metadata"])
        for k in ("issue_date", "maturity_date"):
            if d.get(k) and hasattr(d[k], "isoformat"):
                d[k] = d[k].isoformat()
        out.append(d)
    return out


def count_by_type() -> Dict[str, int]:
    with connect() as conn:
        with conn.cursor() as cur:
            cur.execute(
                f"SELECT record_type, COUNT(*) FROM {SSOT_TABLE} "
                "GROUP BY record_type ORDER BY record_type"
            )
            return {r[0]: r[1] for r in cur.fetchall()}


def record_from_isin_registry(isin: str, rec: dict, *, source_path: str) -> dict:
    from generate_ecosystem_proof_of_reserves import _classify_isin_instrument

    bucket = _classify_isin_instrument(rec)
    record_type = _BUCKET_TO_RECORD_TYPE.get(bucket, "OTHER")
    add = rec.get("additional_data") or {}
    si = rec.get("searchable_identifiers") or {}
    principal = float(rec.get("principal") or add.get("face_value") or 0)
    issuer = rec.get("issuer") or add.get("issuer") or ""
    holder = rec.get("holder") or add.get("holder") or ""
    itype = (rec.get("instrument_type") or "NCD").upper()

    if add.get("deposit_type") == "COURTESY_DEPOSIT":
        record_type = "COURTESY_DEPOSIT"

    if itype == "VAULT":
        record_type = "VAULT"
        category = "position"
    elif record_type in ("PAYMENT", "TRANSFER", "OVERDRAFT"):
        category = "movement"
    else:
        category = "instrument"

    record_id = rec.get("ncd_id") or rec.get("registration_id") or isin
    return {
        "record_id": record_id,
        "record_type": record_type,
        "category": category,
        "name": f"{itype} - {issuer}" + (f" ({holder})" if holder else ""),
        "issuer": issuer,
        "holder": holder,
        "currency": (rec.get("currency") or "USD").upper(),
        "amount": principal,
        "face_value": principal,
        "isin": rec.get("isin") or isin,
        "cusip": si.get("cusip") or rec.get("cusip") or "",
        "instrument_kore_id": rec.get("instrument_kore_id") or add.get("instrument_kore_id") or "",
        "uetr": rec.get("uetr") or add.get("uetr") or "",
        "status": rec.get("status") or "REGISTERED",
        "issue_date": _parse_date(rec.get("issue_date") or add.get("issue_date")),
        "maturity_date": _parse_date(rec.get("maturity_date") or add.get("maturity_date")),
        "sector": add.get("sector") or "",
        "country": (rec.get("isin") or isin)[:2] if (rec.get("isin") or isin) else "",
        "source_system": "isin_registry",
        "source_path": source_path,
        "metadata": {"instrument_type": itype, "ncd_type": add.get("ncd_type"), "bucket": bucket},
    }


def records_from_corporate_ncds(manifest_path: Path, corporate_dir: Path) -> List[dict]:
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    rows = []
    for entry in manifest.get("ncds") or []:
        detail: dict = {}
        fn = entry.get("filename") or ""
        fp = corporate_dir / fn
        if fp.exists():
            detail = json.loads(fp.read_text(encoding="utf-8"))
        issuer_obj = detail.get("issuer") or {}
        issuer = issuer_obj.get("legal_name") if isinstance(issuer_obj, dict) else entry.get("issuer")
        principal = float((detail.get("principal") or {}).get("amount") or entry.get("amount") or 0)
        dates = detail.get("dates") or {}
        isin = entry.get("isin") or detail.get("isin") or ""
        holder_obj = detail.get("holder")
        holder = holder_obj.get("name") if isinstance(holder_obj, dict) else "Kore Collective Pty Ltd"
        rows.append({
            "record_id": detail.get("ncd_id") or f"CORP-NCD-{isin}",
            "record_type": "CORPORATE_NCD",
            "category": "instrument",
            "name": f"Corporate NCD - {issuer}",
            "issuer": issuer,
            "holder": holder,
            "currency": (entry.get("currency") or "USD").upper(),
            "amount": principal,
            "face_value": principal,
            "isin": isin,
            "cusip": "",
            "instrument_kore_id": "",
            "uetr": "",
            "status": detail.get("status") or "ISSUED",
            "issue_date": _parse_date(dates.get("issue_date")),
            "maturity_date": _parse_date(dates.get("maturity_date")),
            "sector": entry.get("sector") or (issuer_obj.get("sector") if isinstance(issuer_obj, dict) else "") or "",
            "country": entry.get("country") or (issuer_obj.get("country") if isinstance(issuer_obj, dict) else "") or "",
            "source_system": "corporate_ncds",
            "source_path": str(fp if fp.exists() else manifest_path),
            "metadata": {"filename": fn, "manifest_id": manifest.get("manifest_id")},
        })
    return rows


def records_from_vault_por(por_path: Path) -> List[dict]:
    data = json.loads(por_path.read_text(encoding="utf-8"))
    rows = []
    for v in data.get("vaults") or []:
        vid = v.get("vault_id") or str(uuid.uuid4())
        amount = float(v.get("amount") or 0)
        rows.append({
            "record_id": vid,
            "record_type": "VAULT",
            "category": "position",
            "name": v.get("name") or vid,
            "issuer": v.get("custodian") or v.get("beneficial_owner") or "",
            "holder": v.get("beneficial_owner") or v.get("custodian") or "",
            "currency": (v.get("currency") or "USD").upper(),
            "amount": amount,
            "face_value": amount,
            "isin": "",
            "cusip": "",
            "instrument_kore_id": v.get("kore_id") or "",
            "uetr": "",
            "status": v.get("status") or "ACTIVE",
            "issue_date": None,
            "maturity_date": None,
            "sector": "",
            "country": "",
            "source_system": "vault_por",
            "source_path": str(por_path),
            "metadata": {"vault_type": v.get("type"), "source": v.get("source")},
        })
    return rows


def records_from_ncd_portal_snapshot(snapshot_path: Path) -> List[dict]:
    if not snapshot_path.exists():
        return []
    data = json.loads(snapshot_path.read_text(encoding="utf-8"))
    items = data if isinstance(data, list) else data.get("instruments") or []
    rows = []
    for item in items:
        ncd_id = item.get("ncd_id") or item.get("isin") or str(uuid.uuid4())
        amount = float(item.get("amount") or 0)
        rows.append({
            "record_id": ncd_id,
            "record_type": "NCD",
            "category": "instrument",
            "name": f"NCD - {item.get('bank_name', '')}",
            "issuer": item.get("bank_name") or "",
            "holder": item.get("beneficiary_name") or "",
            "currency": (item.get("currency") or "USD").upper(),
            "amount": amount,
            "face_value": amount,
            "isin": item.get("isin") or "",
            "cusip": item.get("cusip") or "",
            "instrument_kore_id": item.get("instrument_kore_id") or "",
            "uetr": item.get("uetr") or "",
            "status": item.get("status") or "ACTIVE",
            "issue_date": _parse_date(item.get("issue_date")),
            "maturity_date": _parse_date(item.get("maturity_date")),
            "sector": "",
            "country": item.get("bank_jurisdiction") or "",
            "source_system": "ncd_portal",
            "source_path": str(snapshot_path),
            "metadata": {"instrument_type_label": item.get("instrument_type_label")},
        })
    return rows
