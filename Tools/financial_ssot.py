#!/usr/bin/env python3
"""
KoreNet Financial SSOT - PostgreSQL single source of truth.

All value-linked transactional records (NCDs, corporate NCDs, bonds, T-bills,
vaults, payments, transfers, overdrafts, courtesy deposits) are read from
financial_ssot in korenet_crm from 2026-05-24 onward.

Set KORENET_CRM_PG_CONNECTION_STRING (or KORENET_PG_CONNECTION_STRING) before use.
"""

from __future__ import annotations

import json
import os
import uuid
from contextlib import contextmanager
from datetime import date
from pathlib import Path
from typing import Any, Dict, Generator, Iterable, List, Optional
from urllib.parse import urlparse, urlunparse

REPO_ROOT = Path(__file__).resolve().parent.parent
SCHEMA_SQL = REPO_ROOT / "db" / "migrations" / "20260524_financial_ssot.sql"

<<<<<<< HEAD
import sys

if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

=======
>>>>>>> 989f7404b28e7ebc0364227178245b80884a3295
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


def _connection_string() -> str:
    """Resolve CRM Postgres DSN. Raises if unavailable (no JSON fallbacks)."""
    resolved = _resolve_connection_string()
    if not resolved:
        raise RuntimeError(
            "PostgreSQL SSOT required. Set KORENET_CRM_PG_CONNECTION_STRING or ensure "
            "kubectl access to korenet-secrets (KORENET_CRM_PG_CONNECTION_STRING / "
            "ConnectionStrings__FabricDb with Database=korenet_crm)."
        )
    return resolved


def _resolve_connection_string() -> str:
    for key in (
        "KORENET_CRM_PG_CONNECTION_STRING",
        "KORENET_PG_CONNECTION_STRING",
        "POSTGRES_CONNECTION_STRING",
    ):
        val = os.environ.get(key, "").strip()
        if val:
            return _ensure_crm_database(val)

    fabric = os.environ.get("ConnectionStrings__FabricDb", "").strip() or os.environ.get(
        "FABRIC_DB_CONNECTION_STRING", ""
    ).strip()
    if fabric:
        return _ensure_crm_database(fabric)

    return _load_connection_from_k8s_secret()


def _ensure_crm_database(conn_str: str) -> str:
<<<<<<< HEAD
    from korenet_infrastructure.persistence.sync_ledger_schema import (
        normalize_pg_connection_string,
    )

=======
>>>>>>> 989f7404b28e7ebc0364227178245b80884a3295
    conn_str = conn_str.strip()
    if conn_str.startswith("postgresql://") or conn_str.startswith("postgres://"):
        base = conn_str.split(";")[0]
        parsed = urlparse(base)
<<<<<<< HEAD
        out = urlunparse((parsed.scheme, parsed.netloc, "/korenet_crm", "", "", ""))
    else:
        parts = [p.strip() for p in conn_str.split(";") if p.strip()]
        out_parts: List[str] = []
        replaced = False
        for part in parts:
            lower = part.lower()
            if lower.startswith("database=") or lower.startswith("dbname="):
                out_parts.append("Database=korenet_crm")
                replaced = True
            else:
                out_parts.append(part)
        if not replaced:
            out_parts.append("Database=korenet_crm")
        out = ";".join(out_parts)
    return normalize_pg_connection_string(out)
=======
        return urlunparse((parsed.scheme, parsed.netloc, "/korenet_crm", "", "", ""))

    parts = [p.strip() for p in conn_str.split(";") if p.strip()]
    out: List[str] = []
    replaced = False
    for part in parts:
        lower = part.lower()
        if lower.startswith("database=") or lower.startswith("dbname="):
            out.append("Database=korenet_crm")
            replaced = True
        else:
            out.append(part)
    if not replaced:
        out.append("Database=korenet_crm")
    return ";".join(out)
>>>>>>> 989f7404b28e7ebc0364227178245b80884a3295


def _parse_dsn(dsn: str) -> Dict[str, Any]:
    dsn = dsn.strip()
    if dsn.startswith("postgresql://") or dsn.startswith("postgres://"):
        base = dsn.split(";")[0]
        if "sslmode=" not in base:
            base = f"{base}?sslmode=require" if "?" not in base else f"{base}&sslmode=require"
        return {"dsn": base}

    params: Dict[str, Any] = {}
    if ";" in dsn and "=" in dsn:
        for part in dsn.split(";"):
            part = part.strip()
            if not part or "=" not in part:
                continue
            k, v = part.split("=", 1)
            k = k.strip().lower()
            v = v.strip()
            if k in ("host", "server"):
                params["host"] = v
            elif k in ("database", "dbname"):
                params["dbname"] = v
            elif k in ("username", "user", "uid"):
                params["user"] = v
            elif k in ("password", "pwd"):
                params["password"] = v
            elif k == "port":
                params["port"] = v
            elif k in ("sslmode", "ssl mode"):
                params["sslmode"] = v.lower()
    else:
        params["dsn"] = dsn
    return params


def _load_connection_from_k8s_secret() -> str:
    import base64
    import json
    import subprocess

    secret_keys = (
        "KORENET_CRM_PG_CONNECTION_STRING",
        "KORENET_PG_CONNECTION_STRING",
        "POSTGRES_CONNECTION_STRING",
        "ConnectionStrings__FabricDb",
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
                return _ensure_crm_database(raw)
    return ""


def is_configured() -> bool:
    try:
        return bool(_resolve_connection_string())
    except Exception:
        return False


def require_postgres() -> str:
    return _connection_string()


@contextmanager
def connect(database: str = "korenet_crm") -> Generator[Any, None, None]:
    import psycopg2

    dsn = require_postgres()
    params = _parse_dsn(dsn)

    if "dsn" in params:
        conn = psycopg2.connect(params["dsn"])
    else:
        if database:
            params["dbname"] = database
        if "sslmode" not in params:
            params["sslmode"] = "require"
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


def ensure_schema() -> None:
    sql = SCHEMA_SQL.read_text(encoding="utf-8")
    with connect() as conn:
        with conn.cursor() as cur:
            cur.execute(sql)


def _parse_date(raw: Any) -> Optional[date]:
    if not raw:
        return None
    try:
        return date.fromisoformat(str(raw)[:10])
    except ValueError:
        return None


_UPSERT_SQL = """
INSERT INTO financial_ssot (
    record_id, record_type, category, name, issuer, holder,
    currency, amount, face_value, isin, cusip, instrument_kore_id,
    uetr, status, issue_date, maturity_date, sector, country,
    source_system, source_path, metadata, updated_at
) VALUES (
    %(record_id)s, %(record_type)s, %(category)s, %(name)s,
    %(issuer)s, %(holder)s, %(currency)s, %(amount)s,
    %(face_value)s, %(isin)s, %(cusip)s, %(instrument_kore_id)s,
    %(uetr)s, %(status)s, %(issue_date)s, %(maturity_date)s,
    %(sector)s, %(country)s, %(source_system)s, %(source_path)s,
    %(metadata)s::jsonb, NOW()
)
ON CONFLICT (record_id, source_system) DO UPDATE SET
    record_type = EXCLUDED.record_type,
    category = EXCLUDED.category,
    name = EXCLUDED.name,
    issuer = EXCLUDED.issuer,
    holder = EXCLUDED.holder,
    currency = EXCLUDED.currency,
    amount = EXCLUDED.amount,
    face_value = EXCLUDED.face_value,
    isin = EXCLUDED.isin,
    cusip = EXCLUDED.cusip,
    instrument_kore_id = EXCLUDED.instrument_kore_id,
    uetr = EXCLUDED.uetr,
    status = EXCLUDED.status,
    issue_date = EXCLUDED.issue_date,
    maturity_date = EXCLUDED.maturity_date,
    sector = EXCLUDED.sector,
    country = EXCLUDED.country,
    source_path = EXCLUDED.source_path,
    metadata = EXCLUDED.metadata,
    updated_at = NOW()
"""


def upsert_record(record: Dict[str, Any], *, dry_run: bool = False) -> str:
    record_id = record["record_id"]
    if dry_run:
        return record_id
    with connect() as conn:
        with conn.cursor() as cur:
            cur.execute(
                _UPSERT_SQL,
                {**record, "metadata": json.dumps(record.get("metadata") or {})},
            )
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
                cur.execute(
                    _UPSERT_SQL,
                    {**rec, "metadata": json.dumps(rec.get("metadata") or {})},
                )
    return len(batch)


def list_records(
    *,
    record_types: Optional[List[str]] = None,
    exclude_kore_issuer: bool = False,
) -> List[Dict[str, Any]]:
    import psycopg2.extras

    clauses = ["1=1"]
    params: List[Any] = []
    if record_types:
        clauses.append("record_type = ANY(%s)")
        params.append(record_types)
    if exclude_kore_issuer:
        clauses.append("(issuer IS NULL OR issuer NOT ILIKE %s)")
        params.append("%kore%")

    sql = f"""
        SELECT record_id, record_type, category, name, issuer, holder, currency,
               amount, face_value, isin, cusip, instrument_kore_id, uetr,
               status, issue_date, maturity_date, sector, country,
               source_system, source_path, metadata, imported_at, updated_at
        FROM financial_ssot
        WHERE {' AND '.join(clauses)}
        ORDER BY face_value DESC NULLS LAST, issuer, record_id
    """
    with connect() as conn:
        with conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor) as cur:
            cur.execute(sql, params)
            rows = cur.fetchall()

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
                "SELECT record_type, COUNT(*) FROM financial_ssot "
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
