"""Searchable identifier persistence (UETR UUIDv4, ISIN, CUSIP, CINS) on Azure SQL."""

from __future__ import annotations

import os
import re
import threading
import time
from typing import Any, Callable

from korenet_infrastructure.persistence.sync_ledger_schema import (
    pyodbc_connect,
    resolve_sql_connection_string,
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
IF OBJECT_ID(N'identifier_sync_ledger', N'U') IS NULL
CREATE TABLE identifier_sync_ledger (
    id BIGINT IDENTITY(1,1) PRIMARY KEY,
    service_name NVARCHAR(256) NOT NULL,
    id_type NVARCHAR(8) NOT NULL
        CHECK (id_type IN ('UETR', 'ISIN', 'CUSIP', 'CINS')),
    identifier_value NVARCHAR(256) NOT NULL,
    format_valid BIT NOT NULL DEFAULT 1,
    searchable BIT NOT NULL DEFAULT 1,
    sync_status NVARCHAR(16) NOT NULL DEFAULT 'SYNCED'
        CHECK (sync_status IN ('SYNCED', 'PENDING', 'FAILED')),
    ncd_id NVARCHAR(256),
    instrument_kore_id NVARCHAR(256),
    correlation_id NVARCHAR(256),
    created_at DATETIME2 NOT NULL DEFAULT SYSUTCDATETIME(),
    updated_at DATETIME2 NOT NULL DEFAULT SYSUTCDATETIME(),
    UNIQUE (service_name, id_type, identifier_value)
);

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'idx_identifier_sync_type_value' AND object_id = OBJECT_ID(N'identifier_sync_ledger'))
    CREATE INDEX idx_identifier_sync_type_value
        ON identifier_sync_ledger (id_type, identifier_value);
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'idx_identifier_sync_ncd' AND object_id = OBJECT_ID(N'identifier_sync_ledger'))
    CREATE INDEX idx_identifier_sync_ncd
        ON identifier_sync_ledger (ncd_id);
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'idx_identifier_sync_kore_id' AND object_id = OBJECT_ID(N'identifier_sync_ledger'))
    CREATE INDEX idx_identifier_sync_kore_id
        ON identifier_sync_ledger (instrument_kore_id);

IF OBJECT_ID(N'transactions', N'U') IS NOT NULL AND NOT EXISTS (
    SELECT 1 FROM sys.indexes WHERE name = N'idx_txn_uetr' AND object_id = OBJECT_ID(N'transactions')
)
    CREATE INDEX idx_txn_uetr ON transactions (uetr);
"""

IDENTIFIER_SYNC_UPGRADE = """
IF OBJECT_ID(N'transactions', N'U') IS NOT NULL AND COL_LENGTH('transactions', 'uetr') IS NULL
    ALTER TABLE transactions ADD uetr NVARCHAR(256);
IF OBJECT_ID(N'identifier_sync_ledger', N'U') IS NOT NULL AND COL_LENGTH('identifier_sync_ledger', 'ncd_id') IS NULL
    ALTER TABLE identifier_sync_ledger ADD ncd_id NVARCHAR(256);
IF OBJECT_ID(N'identifier_sync_ledger', N'U') IS NOT NULL AND COL_LENGTH('identifier_sync_ledger', 'instrument_kore_id') IS NULL
    ALTER TABLE identifier_sync_ledger ADD instrument_kore_id NVARCHAR(256);
IF OBJECT_ID(N'identifier_sync_ledger', N'U') IS NOT NULL AND COL_LENGTH('identifier_sync_ledger', 'correlation_id') IS NULL
    ALTER TABLE identifier_sync_ledger ADD correlation_id NVARCHAR(256);
"""

IDENTIFIER_SYNC_FULL_DDL = IDENTIFIER_SYNC_DDL + IDENTIFIER_SYNC_UPGRADE

# Running the schema DDL above on every upsert is what caused the production
# deadlock (error 1205): the batch grabs schema-modification locks on
# `transactions` (ALTER TABLE ADD / CREATE INDEX) and locks on
# `identifier_sync_ledger` inside a single implicit transaction, so two
# concurrent NCD saves acquire the two relations in opposite order and
# deadlock. The DDL is idempotent and only needs to run once per process, not
# on the hot save path.
_SCHEMA_LOCK = threading.Lock()
_SCHEMA_READY = False

# Retryable SQL Server errors: deadlock victim (1205) / serialization failure
# (ODBC SQLSTATE 40001 surfaces for both on Azure SQL).
_RETRYABLE_SQLSTATES = frozenset({"40001", "1205"})
_MAX_DEADLOCK_RETRIES = 4


def _ensure_identifier_schema(cur) -> None:
    """Run the sync-ledger DDL at most once per process (idempotent, off the hot path)."""
    global _SCHEMA_READY
    if _SCHEMA_READY:
        return
    with _SCHEMA_LOCK:
        if _SCHEMA_READY:
            return
        cur.execute(IDENTIFIER_SYNC_FULL_DDL)
        _SCHEMA_READY = True


def _is_retryable_db_error(exc: Exception) -> bool:
    # pyodbc surfaces the ODBC SQLSTATE in exc.args[0] (e.g. '40001') and the
    # native error number (e.g. 1205) in the message text. Treat both signals.
    sqlstate = str(exc.args[0]) if getattr(exc, "args", None) else ""
    if sqlstate in _RETRYABLE_SQLSTATES:
        return True
    return "deadlock" in str(exc).lower() or "1205" in str(exc)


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


def _cusip_check_digit(first_eight: str) -> str | None:
    value = _clean(first_eight)
    if len(value) != 8:
        return None
    total = 0
    special_values = {"*": 36, "@": 37, "#": 38}
    for index, char in enumerate(value):
        if char.isdigit():
            numeric = int(char)
        elif "A" <= char <= "Z":
            numeric = ord(char) - 55
        elif char in special_values:
            numeric = special_values[char]
        else:
            return None
        if index % 2 == 1:
            numeric *= 2
        total += numeric // 10 + numeric % 10
    return str((10 - total % 10) % 10)


def _cusip_checksum_valid(code: str) -> bool:
    value = _clean(code)
    return (
        len(value) == 9
        and value[8].isdigit()
        and _cusip_check_digit(value[:8]) == value[8]
    )


def validate_cusip_format(cusip: str) -> bool:
    value = _clean(cusip)
    return bool(_CUSIP_RE.match(value)) and _cusip_checksum_valid(value)


def validate_cins_format(cins: str) -> bool:
    value = _clean(cins)
    return bool(_CINS_RE.match(value)) and _cusip_checksum_valid(value)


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
        """MERGE identifier_sync_ledger WITH (HOLDLOCK) AS target
           USING (SELECT ? AS service_name, ? AS id_type, ? AS identifier_value)
               AS source
              ON target.service_name = source.service_name
             AND target.id_type = source.id_type
             AND target.identifier_value = source.identifier_value
           WHEN MATCHED THEN UPDATE SET
             format_valid = ?,
             searchable = ?,
             sync_status = ?,
             ncd_id = COALESCE(NULLIF(?, ''), target.ncd_id),
             instrument_kore_id = COALESCE(
                 NULLIF(?, ''), target.instrument_kore_id
             ),
             correlation_id = COALESCE(
                 NULLIF(?, ''), target.correlation_id
             ),
             updated_at = SYSUTCDATETIME()
           WHEN NOT MATCHED THEN INSERT
             (service_name, id_type, identifier_value, format_valid, searchable,
              sync_status, ncd_id, instrument_kore_id, correlation_id, updated_at)
             VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, SYSUTCDATETIME());""",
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


class IdentifierSearchabilityError(RuntimeError):
    """Raised in strict mode when an identifier cannot be made valid + searchable."""


def upsert_instrument_identifiers(
    instrument: dict,
    *,
    service_name: str = NCD_PORTAL_SERVICE,
    correlation_id: str = "",
    conn_str: str | None = None,
    strict: bool = False,
) -> dict[str, Any]:
    """Persist UETR/ISIN/CUSIP/CINS for one NCD instrument row into the searchable ledger.

    ``strict=True`` is the fail-gated mode used at the single-instrument write
    boundary (issue / update / reissue): it refuses to write a stub row for a
    malformed identifier, requires a database connection, and verifies the rows
    actually landed as searchable. Any gap raises ``IdentifierSearchabilityError``
    / ``ValueError`` instead of silently returning. Non-strict mode stays
    best-effort for the bulk registry fan-out.
    """
    conn_str = (conn_str or resolve_sql_connection_string()).strip()
    if not conn_str:
        if strict:
            raise IdentifierSearchabilityError(
                "Searchable-identifier persistence unavailable: "
                "no SQL connection string is configured"
            )
        return {"persisted": False, "reason": "SQL connection string missing"}

    ncd_id = (instrument.get("ncd_id") or "").strip()
    kore_id = (instrument.get("instrument_kore_id") or "").strip()
    cid = correlation_id or f"NCD-{ncd_id or kore_id or 'unknown'}"

    pairs: list[tuple[str, str]] = []
    uetr = (instrument.get("uetr") or "").strip()
    if uetr:
        try:
            pairs.append(("UETR", normalize_uetr(uetr)))
        except ValueError:
            if strict:
                raise ValueError(f"Invalid UETR (UUIDv4 required): {uetr!r}")
            pairs.append(("UETR", uetr.lower()))
    for field, id_type in (("isin", "ISIN"), ("cusip", "CUSIP"), ("cins", "CINS")):
        val = _clean(instrument.get(field))
        if val:
            pairs.append((id_type, val))

    if not pairs:
        if strict:
            raise ValueError(
                f"No searchable identifiers (UETR/ISIN/CUSIP/CINS) present on "
                f"instrument {ncd_id or kore_id or '?'}"
            )
        return {"persisted": False, "reason": "no identifiers on instrument"}

    # Fail-gate: in strict mode, never persist a malformed identifier as an
    # unsearchable FAILED stub — reject the whole write with a precise reason.
    if strict:
        invalid = [
            f"{id_type} {value!r}"
            for id_type, value in pairs
            if not format_validator(id_type)(value)
        ]
        if invalid:
            raise ValueError(
                "Invalid identifier format(s) blocking searchability: "
                + ", ".join(invalid)
            )

    last_exc: Exception | None = None
    for attempt in range(_MAX_DEADLOCK_RETRIES):
        conn = pyodbc_connect(conn_str, database=sync_ledger_database_name())
        try:
            conn.autocommit = True
            cur = conn.cursor()
            # Ensure schema once per process — NOT on every save (deadlock source).
            _ensure_identifier_schema(cur)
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

            if strict:
                # Verify every identifier actually landed as searchable — no stubs.
                for id_type, value in pairs:
                    norm = value.lower() if id_type == "UETR" else value.upper()
                    cur.execute(
                        "SELECT searchable FROM identifier_sync_ledger "
                        "WHERE service_name = ? AND id_type = ? "
                        "AND identifier_value = ?",
                        (service_name, id_type, norm),
                    )
                    row = cur.fetchone()
                    if not row or not row[0]:
                        raise IdentifierSearchabilityError(
                            f"{id_type} {value!r} did not persist as searchable in "
                            f"identifier_sync_ledger for {ncd_id or kore_id or '?'}"
                        )

            cur.close()
            return {
                "persisted": True,
                "ncdId": ncd_id,
                "identifiers": written,
                "attempts": attempt + 1,
            }
        except Exception as exc:  # noqa: BLE001 - classify then re-raise
            last_exc = exc
            if _is_retryable_db_error(exc) and attempt < _MAX_DEADLOCK_RETRIES - 1:
                # Exponential backoff with jitter so contending savers desync.
                time.sleep(0.05 * (2 ** attempt) + (os.getpid() % 13) / 1000.0)
                continue
            raise
        finally:
            try:
                conn.close()
            except Exception:  # noqa: BLE001 - best-effort close
                pass
    if last_exc is not None:
        raise last_exc
    return {"persisted": False, "reason": "unknown"}
