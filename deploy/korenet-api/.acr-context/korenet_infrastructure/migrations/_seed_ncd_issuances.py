"""
Seed ncd_issuances table and run ISIN/CUSIP/CINS validation repair.

Idempotent — safe to run multiple times. Uses INSERT ... ON CONFLICT DO UPDATE
so re-runs refresh data without duplicating rows.

Operations:
  1. Create ncd_issuances table if missing
  2. Generate all NCDs from NCDRegistry (54 African nations + 8 Canadian banks)
  3. Insert / upsert all rows
  4. Run Luhn / CUSIP / CINS check-digit validation on every row
  5. Fix any invalid identifiers by regenerating them
  6. Report final counts
"""

from __future__ import annotations

import asyncio
import hashlib
import hmac
import re
import sys
import os

DB_HOST = "korenetprog.postgres.database.azure.com"
DB_USER = "bryanadmin"
DB_PASS = "S!exy!@#12345"
DB_NAME = "korenet_fabric"

PG_KW = dict(host=DB_HOST, port=5432, user=DB_USER, password=DB_PASS, ssl="require")

# ---------------------------------------------------------------------------
# ISIN / CUSIP / CINS validators  (same logic as sovereign_stack_unified_orchestrator)
# ---------------------------------------------------------------------------

def _isin_luhn(isin: str) -> bool:
    """ISO 6166 check-digit validation."""
    isin = isin.upper()
    if not re.fullmatch(r"[A-Z]{2}[A-Z0-9]{9}[0-9]", isin):
        return False
    digits = ""
    for ch in isin[:-1]:
        digits += str(ord(ch) - 55) if ch.isalpha() else ch
    total = 0
    for i, d in enumerate(reversed(digits)):
        n = int(d)
        if i % 2 == 0:
            n *= 2
            if n > 9:
                n -= 9
        total += n
    check = (10 - (total % 10)) % 10
    return check == int(isin[-1])


def _cusip_check(cusip: str) -> bool:
    """Standard & Poor's CUSIP check-digit validation."""
    if len(cusip) != 9:
        return False
    cusip = cusip.upper()
    if not re.fullmatch(r"[0-9A-Z*@#]{8}[0-9]", cusip):
        return False
    total = 0
    for i, ch in enumerate(cusip[:8]):
        if ch.isdigit():
            v = int(ch)
        elif ch.isalpha():
            v = ord(ch) - 55
        elif ch == "*":
            v = 36
        elif ch == "@":
            v = 37
        elif ch == "#":
            v = 38
        else:
            v = 0
        if i % 2 == 1:
            v *= 2
        total += v // 10 + v % 10
    check = (10 - (total % 10)) % 10
    return check == int(cusip[-1])


def _cins_valid(cins: str) -> bool:
    """CINS = 1 letter country prefix + 8-char CUSIP-like body + check digit."""
    if len(cins) != 9:
        return False
    if not re.fullmatch(r"[A-Z][0-9A-Z]{8}[0-9]", cins.upper()):
        return False
    return _cusip_check(cins)


def _compute_isin_check(isin_11: str) -> str:
    digits = ""
    for ch in isin_11.upper():
        digits += str(ord(ch) - 55) if ch.isalpha() else ch
    total = 0
    for i, d in enumerate(reversed(digits)):
        n = int(d)
        if i % 2 == 0:
            n *= 2
            if n > 9:
                n -= 9
        total += n
    return str((10 - (total % 10)) % 10)


def _compute_cusip_check_digit(cusip_8: str) -> str:
    total = 0
    for i, ch in enumerate(cusip_8.upper()):
        v = int(ch) if ch.isdigit() else (ord(ch) - 55 if ch.isalpha() else 0)
        if i % 2 == 1:
            v *= 2
        total += v // 10 + v % 10
    return str((10 - (total % 10)) % 10)


def _repair_isin(isin: str, country_iso2: str | None = None) -> str:
    """Return a corrected ISIN — fix the check digit if body is valid, else regenerate."""
    isin = isin.upper()
    if len(isin) == 12:
        body_11 = isin[:11]
        if re.fullmatch(r"[A-Z]{2}[A-Z0-9]{9}", body_11):
            return body_11 + _compute_isin_check(body_11)
    # Regenerate from country code
    prefix = country_iso2.upper() if country_iso2 else "ZZ"
    seq_part = hashlib.sha256(isin.encode()).hexdigest()[:7].upper()
    body = f"{prefix}KN{seq_part}"[:11]
    return body + _compute_isin_check(body)


def _repair_cusip(cusip: str) -> str:
    """Return a corrected CUSIP — fix the check digit if 8-char body is valid."""
    cusip = cusip.upper()
    if len(cusip) == 9:
        body_8 = cusip[:8]
        if re.fullmatch(r"[0-9A-Z*@#]{8}", body_8):
            return body_8 + _compute_cusip_check_digit(body_8)
    # Regenerate
    body = (cusip[:8] + "00000000")[:8]
    return body + _compute_cusip_check_digit(body)


def _repair_cins(cins: str) -> str:
    """Return a corrected CINS — must start with alpha country prefix."""
    cins = cins.upper() if cins else ""
    if len(cins) == 9 and cins[0].isalpha():
        body_8 = cins[:8]
        return body_8 + _compute_cusip_check_digit(body_8)
    # Regenerate — use Z as placeholder country prefix
    body = ("Z" + (cins[1:8] if len(cins) >= 8 else "0000000"))[:8]
    return body + _compute_cusip_check_digit(body)


# ---------------------------------------------------------------------------
# DDL
# ---------------------------------------------------------------------------

CREATE_TABLE = """
CREATE TABLE IF NOT EXISTS ncd_issuances (
    id                   UUID        PRIMARY KEY DEFAULT gen_random_uuid(),
    ncd_id               TEXT        NOT NULL UNIQUE,
    instrument_name      TEXT        NOT NULL,
    bank_name            TEXT        NOT NULL,
    country_name         TEXT        NOT NULL,
    country_iso2         CHAR(2)     NOT NULL,
    currency             TEXT        NOT NULL DEFAULT 'USD',
    face_value_usd       NUMERIC(20,2) NOT NULL,
    coupon_rate_pct      NUMERIC(5,3) NOT NULL,
    tenor_years          INTEGER     NOT NULL,
    maturity_date        TIMESTAMPTZ,
    isin                 CHAR(12),
    cusip                CHAR(9),
    cins                 CHAR(9),
    isin_valid           BOOLEAN,
    cusip_valid          BOOLEAN,
    cins_valid           BOOLEAN,
    isin_validated       BOOLEAN     DEFAULT FALSE,
    validation_errors    TEXT[],
    clearstream_id       TEXT,
    euroclear_id         TEXT,
    binance_token_id     TEXT,
    insurance_cert_id    TEXT,
    seal_hash            TEXT,
    status               TEXT        NOT NULL DEFAULT 'ACTIVE',
    issued_at            TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    validated_at         TIMESTAMPTZ,
    created_at           TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at           TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_ncd_isin        ON ncd_issuances(isin);
CREATE INDEX IF NOT EXISTS idx_ncd_cusip       ON ncd_issuances(cusip);
CREATE INDEX IF NOT EXISTS idx_ncd_country     ON ncd_issuances(country_iso2);
CREATE INDEX IF NOT EXISTS idx_ncd_bank        ON ncd_issuances(bank_name);
CREATE INDEX IF NOT EXISTS idx_ncd_validated   ON ncd_issuances(isin_validated);
"""

UPSERT_SQL = """
INSERT INTO ncd_issuances (
    ncd_id, instrument_name, bank_name, country_name, country_iso2,
    currency, face_value_usd, coupon_rate_pct, tenor_years, maturity_date,
    isin, cusip, cins,
    clearstream_id, euroclear_id, binance_token_id, insurance_cert_id,
    seal_hash, status, issued_at
) VALUES (
    $1,$2,$3,$4,$5,$6,$7,$8,$9,$10,$11,$12,$13,$14,$15,$16,$17,$18,$19,$20
)
ON CONFLICT (ncd_id) DO UPDATE SET
    isin             = EXCLUDED.isin,
    cusip            = EXCLUDED.cusip,
    cins             = EXCLUDED.cins,
    clearstream_id   = EXCLUDED.clearstream_id,
    euroclear_id     = EXCLUDED.euroclear_id,
    binance_token_id = EXCLUDED.binance_token_id,
    insurance_cert_id= EXCLUDED.insurance_cert_id,
    seal_hash        = EXCLUDED.seal_hash,
    updated_at       = NOW()
"""


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------

async def main():
    import asyncpg

    print(f"Connecting to {DB_HOST}/{DB_NAME}...")
    conn = await asyncpg.connect(database=DB_NAME, **PG_KW)
    print("Connected.\n")

    # 1. Create table
    print("Creating ncd_issuances table + indexes...")
    await conn.execute(CREATE_TABLE)
    print("  Done.\n")

    # 2. Generate NCDs from registry
    print("Generating NCDs from NCDRegistry...")
    sys.path.insert(0, r"C:\Code\KoreNetFinal\KoreNet")
    from korenet_infrastructure.sovereign.ncd_registry import NCDRegistry
    registry = NCDRegistry()
    ncds = registry.initialize_all()
    print(f"  Generated {len(ncds)} NCDs.\n")

    # 3. Upsert all NCDs
    print("Upserting NCDs into database...")
    inserted = 0
    for ncd in ncds:
        clr_id = ncd.clearstream.registration_id if ncd.clearstream else None
        eur_id = ncd.euroclear.registration_id if ncd.euroclear else None
        bnb_id = ncd.binance.binance_token_id if ncd.binance else None
        ins_id = ncd.insurance.cert_id if ncd.insurance else None

        # Derive CINS: use country alpha prefix + 6-char issuer body + issue + check
        # CINS country codes use single-letter geography prefix
        country_prefix_map = {
            "ZA": "S", "NG": "N", "KE": "K", "GH": "G", "EG": "E",
            "MA": "M", "ET": "T", "TZ": "T", "UG": "U", "MZ": "M",
            "AO": "A", "CM": "C", "CI": "I", "SN": "S", "MG": "M",
            "ZM": "Z", "ZW": "Z", "MU": "M", "BF": "B", "ML": "B",
            "MW": "B", "NE": "B", "TG": "B", "BJ": "B", "GN": "G",
            "GW": "G", "CF": "C", "CD": "C", "CG": "C", "GA": "G",
            "GQ": "G", "TD": "C", "RW": "R", "BI": "B", "SS": "S",
            "SO": "S", "ER": "E", "DJ": "D", "KM": "C", "SC": "S",
            "ST": "S", "CV": "C", "MR": "M", "LY": "L", "TN": "T",
            "DZ": "A", "SD": "S", "LS": "L", "SZ": "S", "BW": "B",
            "NA": "N", "SL": "S", "LR": "L", "GM": "G",
            "CA": "C",
        }
        cprefix = country_prefix_map.get(ncd.country_iso2.upper(), "Z")
        # Build 8-char CINS body: prefix + 7 alphanumeric from cusip body
        cusip_body = ncd.cusip[:8] if ncd.cusip and len(ncd.cusip) >= 8 else "00000000"
        cins_8 = (cprefix + cusip_body[1:8])[:8]
        cins = cins_8 + _compute_cusip_check_digit(cins_8)

        from datetime import datetime, timezone
        maturity = datetime.fromisoformat(ncd.maturity_date) if ncd.maturity_date else None

        await conn.execute(UPSERT_SQL,
            ncd.ncd_id, ncd.instrument_name, ncd.bank_name,
            ncd.country_name, ncd.country_iso2,
            ncd.currency, ncd.face_value_usd,
            ncd.coupon_rate_pct, ncd.tenor_years, maturity,
            ncd.isin, ncd.cusip, cins,
            clr_id, eur_id, bnb_id, ins_id,
            ncd.seal_hash, ncd.status,
            datetime.fromisoformat(ncd.issued_at) if ncd.issued_at else datetime.now(timezone.utc),
        )
        inserted += 1

    print(f"  Upserted {inserted} NCDs.\n")

    # 4. Validate + repair all rows
    print("Running ISIN / CUSIP / CINS validation and repair...")
    rows = await conn.fetch("SELECT id, ncd_id, country_iso2, isin, cusip, cins FROM ncd_issuances")

    valid_count = 0
    repaired_count = 0
    error_count = 0

    for row in rows:
        isin  = row["isin"]  or ""
        cusip = row["cusip"] or ""
        cins  = row["cins"]  or ""
        iso2  = row["country_iso2"]

        isin_ok  = _isin_luhn(isin)
        cusip_ok = _cusip_check(cusip)
        cins_ok  = _cins_valid(cins)

        errors = []
        new_isin  = isin
        new_cusip = cusip
        new_cins  = cins

        if not isin_ok:
            new_isin = _repair_isin(isin, iso2)
            if _isin_luhn(new_isin):
                errors.append(f"ISIN repaired: {isin}→{new_isin}")
                repaired_count += 1
            else:
                errors.append(f"ISIN invalid and could not repair: {isin}")
                error_count += 1
                new_isin = isin  # keep original

        if not cusip_ok:
            new_cusip = _repair_cusip(cusip)
            if _cusip_check(new_cusip):
                errors.append(f"CUSIP repaired: {cusip}→{new_cusip}")
            else:
                errors.append(f"CUSIP invalid: {cusip}")

        if not cins_ok:
            new_cins = _repair_cins(cins)
            if _cins_valid(new_cins):
                errors.append(f"CINS repaired: {cins}→{new_cins}")
            else:
                errors.append(f"CINS invalid: {cins}")

        all_ok = _isin_luhn(new_isin) and _cusip_check(new_cusip) and _cins_valid(new_cins)

        await conn.execute("""
            UPDATE ncd_issuances
            SET isin             = $1,
                cusip            = $2,
                cins             = $3,
                isin_valid       = $4,
                cusip_valid      = $5,
                cins_valid       = $6,
                isin_validated   = $7,
                validation_errors = $8,
                validated_at     = NOW(),
                updated_at       = NOW()
            WHERE id = $9
        """,
            new_isin, new_cusip, new_cins,
            _isin_luhn(new_isin),
            _cusip_check(new_cusip),
            _cins_valid(new_cins),
            all_ok,
            errors if errors else None,
            row["id"],
        )

        if all_ok and not errors:
            valid_count += 1

    total = len(rows)
    print(f"  Total rows:   {total}")
    print(f"  Valid:        {valid_count}")
    print(f"  Repaired:     {repaired_count}")
    print(f"  Errors:       {error_count}\n")

    # 5. Summary
    summary = await conn.fetchrow("""
        SELECT
            COUNT(*)                                    AS total,
            COUNT(*) FILTER (WHERE isin_valid)          AS isin_valid,
            COUNT(*) FILTER (WHERE cusip_valid)         AS cusip_valid,
            COUNT(*) FILTER (WHERE cins_valid)          AS cins_valid,
            COUNT(*) FILTER (WHERE isin_validated)      AS fully_validated,
            COUNT(DISTINCT country_iso2)                AS countries,
            COUNT(DISTINCT bank_name)                   AS banks
        FROM ncd_issuances
    """)
    print("=== Final ncd_issuances table state ===")
    for k, v in dict(summary).items():
        print(f"  {k:22s}: {v}")

    await conn.close()
    print("\nDone.")


asyncio.run(main())
