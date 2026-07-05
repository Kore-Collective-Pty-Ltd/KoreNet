"""Searchable identifier persistence (UETR UUIDv4, ISIN, CUSIP, CINS) in korenet_persistence."""

from __future__ import annotations

import os
import re
from typing import Any, Callable

from korenet_infrastructure.persistence.sync_ledger_schema import (
    psycopg2_connect,
    sync_ledger_database_name,
)
from korenet_infrastructure.uetr import canonical_uetr, is_canonical_uetr

IDENTIFIER_SYNC_MIGRATION_ID = "20260527_identifier_sync_searchable"

_ISIN_RE = re.compile(r"^[A-Z]{2}[A-Z0-9]{9}[0-9]$")
INVALID_ISIN_COUNTRY_PREFIXES = frozenset({"SP", "XX", "ZZ"})
_CUSIP_RE = re.compile(r"^[A-Z0-9*@#]{9}$")
_CINS_RE = re.compile(r"^[A-Z][A-Z0-9]{8}$")

NCD_PORTAL_SERVICE = "ncd-portal"

IDENTIFIER_SYNC_DDL = """
CREATE TABLE IF NOT EXISTS identifier_sync_ledger (
    id BIGSERIAL PRIMARY KEY,
    service_name TEXT NOT NULL,
    id_type TEXT NOT NULL
        CHECK (id_type IN ('UETR', 'ISIN', 'CUSIP', 'CINS')),
    identifier_value TEXT NOT NULL,
    format_valid BOOLEAN NOT NULL DEFAULT TRUE,
    searchable BOOLEAN NOT NULL DEFAULT TRUE,
    sync_status TEXT NOT NULL DEFAULT 'SYNCED'
        CHECK (sync_status IN ('SYNCED', 'PENDING', 'FAILED')),
    ncd_id TEXT,
    instrument_kore_id TEXT,
    correlation_id TEXT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    UNIQUE (service_name, id_type, identifier_value)
);

CREATE INDEX IF NOT EXISTS idx_identifier_sync_type_value
    ON identifier_sync_ledger (id_type, identifier_value);
CREATE INDEX IF NOT EXISTS idx_identifier_sync_ncd
    ON identifier_sync_ledger (ncd_id);
CREATE INDEX IF NOT EXISTS idx_identifier_sync_kore_id
    ON identifier_sync_ledger (instrument_kore_id);

CREATE INDEX IF NOT EXISTS idx_txn_uetr ON transactions (uetr);
"""

IDENTIFIER_SYNC_UPGRADE = """
ALTER TABLE IF EXISTS transactions ADD COLUMN IF NOT EXISTS uetr TEXT;
ALTER TABLE IF EXISTS identifier_sync_ledger ADD COLUMN IF NOT EXISTS ncd_id TEXT;
ALTER TABLE IF EXISTS identifier_sync_ledger ADD COLUMN IF NOT EXISTS instrument_kore_id TEXT;
ALTER TABLE IF EXISTS identifier_sync_ledger ADD COLUMN IF NOT EXISTS correlation_id TEXT;
"""

IDENTIFIER_SYNC_FULL_DDL = IDENTIFIER_SYNC_DDL + IDENTIFIER_SYNC_UPGRADE


def _clean(value: Any) -> str:
    if value is None:
        return ""
    return str(value).strip().upper()


def _isin_luhn_valid(isin: str) -> bool:
    """ISO 6166 mod-10 (Luhn) check on the full 12-character ISIN."""
    isin_clean = _clean(isin)
    if len(isin_clean) != 12:
        return False
    digits = ""
    for ch in isin_clean:
        digits += ch if ch.isdigit() else str(ord(ch) - 55)
    total = 0
    for i, d in enumerate(reversed(digits)):
        n = int(d)
        if i % 2 == 1:  # double every second digit from right, NOT the check digit
            n *= 2
            if n > 9:
                n -= 9
        total += n
    # `digits` is the FULL 12-char ISIN expanded (check digit included), so a
    # valid ISIN's Luhn sum is congruent to 0 mod 10 (ISO 6166). Do NOT re-derive
    # the check digit here — that conflates validation with computation and
    # wrongly rejects valid ISINs (e.g. US0378331005).
    return total % 10 == 0


def isin_validation_error(isin: str) -> str | None:
    """Return a human-readable validation error, or None when the ISIN is valid."""
    isin_clean = _clean(isin)
    if not isin_clean:
        return "ISIN is empty"
    if len(isin_clean) != 12:
        return f"ISIN must be 12 characters (got {len(isin_clean)})"
    if not _ISIN_RE.match(isin_clean):
        return "ISIN must match AA + 9 alphanumerics + check digit"
    prefix = isin_clean[:2]
    if prefix in INVALID_ISIN_COUNTRY_PREFIXES:
        return (
            f"Invalid ISIN country prefix '{prefix}' — not valid for ANNA/isin.org "
            "(SP-prefixed ISINs are invalid)"
        )
    if not prefix.isalpha():
        return "ISIN country prefix must be two letters"
    if not _isin_luhn_valid(isin_clean):
        return "ISIN check digit failed Luhn validation"
    return None


def validate_isin_format(isin: str) -> bool:
    """Full ISIN validation: structure, banned prefixes (e.g. SP), and Luhn check digit."""
    return isin_validation_error(isin) is None


def validate_cusip_format(cusip: str) -> bool:
    return bool(_CUSIP_RE.match(_clean(cusip)))


def validate_cins_format(cins: str) -> bool:
    return bool(_CINS_RE.match(_clean(cins)))


def validate_uetr_canonical(uetr: str) -> bool:
    return is_canonical_uetr(uetr)


def normalize_uetr(uetr: str) -> str:
    return canonical_uetr(uetr)


def format_validator(id_type: str) -> Callable[[str], bool]:
    validators = {
        "UETR": validate_uetr_canonical,
        "ISIN": validate_isin_format,
        "CUSIP": validate_cusip_format,
        "CINS": validate_cins_format,
    }
    return validators[id_type.upper()]


def upsert_identifier_sql(
    *,
    service_name: str,
    id_type: str,
    identifier_value: str,
    format_valid: bool,
    ncd_id: str = "",
    instrument_kore_id: str = "",
    correlation_id: str = "",
    searchable: bool = True,
    sync_status: str = "SYNCED",
) -> tuple[str, tuple]:
    id_type = id_type.upper()
    value = identifier_value.strip()
    if id_type == "UETR":
        value = value.lower()
    else:
        value = value.upper()
    return (
        """INSERT INTO identifier_sync_ledger
           (service_name, id_type, identifier_value, format_valid, searchable,
            sync_status, ncd_id, instrument_kore_id, correlation_id, updated_at)
           VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, NOW())
           ON CONFLICT (service_name, id_type, identifier_value) DO UPDATE SET
             format_valid = EXCLUDED.format_valid,
             searchable = EXCLUDED.searchable,
             sync_status = EXCLUDED.sync_status,
             ncd_id = COALESCE(NULLIF(EXCLUDED.ncd_id, ''), identifier_sync_ledger.ncd_id),
             instrument_kore_id = COALESCE(
                 NULLIF(EXCLUDED.instrument_kore_id, ''), identifier_sync_ledger.instrument_kore_id
             ),
             correlation_id = COALESCE(
                 NULLIF(EXCLUDED.correlation_id, ''), identifier_sync_ledger.correlation_id
             ),
             updated_at = NOW()""",
        (
            service_name,
            id_type,
            value,
            format_valid,
            searchable,
            sync_status,
            ncd_id or None,
            instrument_kore_id or None,
            correlation_id or None,
        ),
    )


def upsert_instrument_identifiers(
    instrument: dict,
    *,
    service_name: str = NCD_PORTAL_SERVICE,
    correlation_id: str = "",
    conn_str: str | None = None,
) -> dict[str, Any]:
    """Persist UETR/ISIN/CUSIP/CINS for one NCD instrument row (best-effort sync ledger)."""
    conn_str = (conn_str or os.environ.get("KORENET_PG_CONNECTION_STRING", "")).strip()
    if not conn_str:
        return {"persisted": False, "reason": "KORENET_PG_CONNECTION_STRING missing"}

    ncd_id = (instrument.get("ncd_id") or "").strip()
    kore_id = (instrument.get("instrument_kore_id") or "").strip()
    cid = correlation_id or f"NCD-{ncd_id or kore_id or 'unknown'}"

    pairs: list[tuple[str, str]] = []
    uetr = (instrument.get("uetr") or "").strip()
    if uetr:
        try:
            pairs.append(("UETR", normalize_uetr(uetr)))
        except ValueError:
            pairs.append(("UETR", uetr.lower()))
    for field, id_type in (("isin", "ISIN"), ("cusip", "CUSIP"), ("cins", "CINS")):
        val = _clean(instrument.get(field))
        if val:
            pairs.append((id_type, val))

    if not pairs:
        return {"persisted": False, "reason": "no identifiers on instrument"}

    conn = psycopg2_connect(conn_str, database=sync_ledger_database_name())
    conn.autocommit = True
    cur = conn.cursor()
    cur.execute(IDENTIFIER_SYNC_FULL_DDL)
    written: list[dict[str, Any]] = []
    for id_type, value in pairs:
        valid = format_validator(id_type)(value)
        sql, args = upsert_identifier_sql(
            service_name=service_name,
            id_type=id_type,
            identifier_value=value,
            format_valid=valid,
            ncd_id=ncd_id,
            instrument_kore_id=kore_id,
            correlation_id=cid,
            searchable=valid,
            sync_status="SYNCED" if valid else "FAILED",
        )
        cur.execute(sql, args)
        written.append({"idType": id_type, "value": value, "formatValid": valid})
    cur.close()
    conn.close()
    return {"persisted": True, "ncdId": ncd_id, "identifiers": written}
