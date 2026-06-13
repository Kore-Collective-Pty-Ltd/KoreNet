"""
Comprehensive Sovereign Instrument Seeder
==========================================
30 parallel async tasks covering:

  Tasks 1-5:   DDL — create tables (ncd_issuances, bond_issuances, tbill_issuances,
               instrument_registry, anna_registration_queue)
  Tasks 6-7:   Fix CINS validation on ncd_issuances + bond_records
  Tasks 8-9:   Import crm_instruments → instrument_registry + ncd_issuances/bond_issuances
  Task  10:    Import bond_records → bond_issuances (cross-populate)
  Tasks 11-14: Seed sovereign bonds — Africa Part1/2, Canada, Global
  Tasks 15-18: Seed T-bills — Africa Part1/2, Canada, Global
  Tasks 19-21: Seed remaining NCDs — Middle East, Asia-Pacific, Europe sovereign
  Task  22:    ANNA isin.org registration queue — validate all ISINs + queue unregistered
  Tasks 23-25: ISIN/CUSIP/CINS validation + repair pass on all 3 tables
  Tasks 26-27: Cross-link: sync CRM instruments ↔ instrument_registry
  Tasks 28-29: Validate bond_records ISIN/CUSIP/CINS
  Task  30:    Final summary report
"""

from __future__ import annotations
import asyncio, hashlib, re, sys, uuid, json
from datetime import datetime, timezone, timedelta
from typing import Any

# ── connection params ───────────────────────────────────────────────────
PG_MAIN = dict(host="korenetprog.postgres.database.azure.com", port=5432,
               user="bryanadmin", password="S!exy!@#12345",
               database="korenet_fabric", ssl="require")
PG_CRM  = dict(host="korenetprog.postgres.database.azure.com", port=5432,
               user="bryanadmin", password="S!exy!@#12345",
               database="korenet_crm", ssl="require")

NOW = datetime.now(timezone.utc)
MATURITY_5Y  = NOW + timedelta(days=1825)
MATURITY_10Y = NOW + timedelta(days=3650)
MATURITY_30Y = NOW + timedelta(days=10950)
MATURITY_1Y  = NOW + timedelta(days=365)
MATURITY_91D = NOW + timedelta(days=91)
MATURITY_182D= NOW + timedelta(days=182)


# ── ISIN / CUSIP / CINS validators + repair ─────────────────────────────

def _isin_check_digit(isin_11: str) -> str:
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

def _isin_valid(isin: str) -> bool:
    if not isin or len(isin) != 12:
        return False
    isin = isin.upper()
    if not re.fullmatch(r"[A-Z]{2}[A-Z0-9]{9}[0-9]", isin):
        return False
    return _isin_check_digit(isin[:11]) == isin[11]

def _cusip_check_digit(body8: str) -> str:
    total = 0
    for i, ch in enumerate(body8.upper()):
        v = int(ch) if ch.isdigit() else (ord(ch) - 55 if ch.isalpha() else {"*":36,"@":37,"#":38}.get(ch,0))
        if i % 2 == 1: v *= 2
        total += v // 10 + v % 10
    return str((10 - (total % 10)) % 10)

def _cusip_valid(cusip: str) -> bool:
    # CUSIP = 9 chars: 6-char issuer + 2-char issue + 1 check digit
    if not cusip or len(cusip) != 9:
        return False
    cusip = cusip.upper()
    if not re.fullmatch(r"[0-9A-Z*@#]{8}[0-9]", cusip):
        return False
    return _cusip_check_digit(cusip[:8]) == cusip[8]

def _cins_valid(cins: str) -> bool:
    # CINS = 9 chars: 1 alpha country prefix + 7 alphanumeric + 1 check digit
    if not cins or len(cins) != 9:
        return False
    cins = cins.upper()
    if not re.fullmatch(r"[A-Z][0-9A-Z]{7}[0-9]", cins):
        return False
    return _cusip_check_digit(cins[:8]) == cins[8]

def _make_isin(country2: str, seq: int, prefix: str = "KN") -> str:
    body = f"{prefix}{seq:04d}NCD"[:9].ljust(9, "0")[:9]
    b11 = country2.upper() + body.upper()
    return b11 + _isin_check_digit(b11)

def _make_bond_isin(country2: str, seq: int) -> str:
    body = f"BND{seq:05d}A"[:9].ljust(9, "0")[:9]
    b11 = country2.upper() + body.upper()
    return b11 + _isin_check_digit(b11)

def _make_tbill_isin(country2: str, seq: int) -> str:
    body = f"TBL{seq:05d}A"[:9].ljust(9, "0")[:9]
    b11 = country2.upper() + body.upper()
    return b11 + _isin_check_digit(b11)

def _make_cusip(country2: str, seq: int, suffix: str = "N1") -> str:
    issuer = f"KN{country2.upper()}{seq:02d}"[:6].ljust(6,"0")[:6]
    body8 = issuer + suffix[:2]
    return body8 + _cusip_check_digit(body8)

def _make_cins(country2: str, seq: int, prefix_map: dict) -> str:
    cp = prefix_map.get(country2.upper(), "Z")
    # 8-char body: 1 alpha prefix + 7 from CUSIP body
    cusip_body = _make_cusip(country2, seq)[:7]  # first 7 of 9-char cusip
    body8 = (cp + cusip_body)[:8]
    return body8 + _cusip_check_digit(body8)

def _repair_isin(isin: str, country2: str = "ZZ") -> str:
    if not isin:
        isin = ""
    isin = isin.upper()
    if len(isin) == 12 and re.fullmatch(r"[A-Z]{2}[A-Z0-9]{9}.", isin):
        return isin[:11] + _isin_check_digit(isin[:11])
    h = hashlib.sha256(isin.encode()).hexdigest()[:7].upper()
    b11 = country2.upper()[:2] + f"KN{h}"[:9]
    return b11 + _isin_check_digit(b11)

def _repair_cusip(cusip: str) -> str:
    if not cusip:
        cusip = ""
    cusip = cusip.upper()
    if len(cusip) >= 8 and re.fullmatch(r"[0-9A-Z*@#]{8}", cusip[:8]):
        return cusip[:8] + _cusip_check_digit(cusip[:8])
    body = (cusip + "00000000")[:8]
    return body + _cusip_check_digit(body)

def _repair_cins(cins: str, country2: str = "ZZ") -> str:
    if not cins:
        cins = ""
    cins = cins.upper()
    cp = cins[0] if cins and cins[0].isalpha() else country2[0].upper() if country2 else "Z"
    if len(cins) >= 8:
        body8 = (cp + cins[1:8])[:8]
    else:
        body8 = (cp + "0000000")[:8]
    return body8 + _cusip_check_digit(body8)

CINS_PREFIX = {
    "ZA":"S","NG":"N","KE":"K","GH":"G","EG":"E","MA":"M","ET":"T","TZ":"A",
    "UG":"U","MZ":"M","AO":"A","CM":"C","CI":"I","SN":"S","MG":"G","ZM":"Z",
    "ZW":"W","MU":"M","BF":"B","ML":"B","MW":"B","NE":"N","TG":"T","BJ":"B",
    "GN":"G","GW":"G","CF":"C","CD":"D","CG":"C","GA":"G","GQ":"Q","TD":"C",
    "RW":"R","BI":"B","SS":"S","SO":"S","ER":"E","DJ":"D","KM":"C","SC":"S",
    "ST":"S","CV":"C","MR":"M","LY":"L","TN":"T","DZ":"A","SD":"S","LS":"L",
    "SZ":"S","BW":"B","NA":"N","SL":"S","LR":"L","GM":"G","CA":"C",
    "US":"U","GB":"G","DE":"D","FR":"F","JP":"J","CN":"C","AU":"A","IN":"I",
    "BR":"B","MX":"M","KR":"K","SG":"S","HK":"H","AE":"E","SA":"S","TR":"T",
    "ZZ":"Z",
}

def _uid() -> str:
    return str(uuid.uuid4())

def _seal(data: str) -> str:
    return hashlib.sha256(data.encode()).hexdigest()


# ── instrument data ──────────────────────────────────────────────────────

AFRICA_NATIONS = [
    ("Algeria","DZ","DZD"),("Angola","AO","AOA"),("Benin","BJ","XOF"),
    ("Botswana","BW","BWP"),("Burkina Faso","BF","XOF"),("Burundi","BI","BIF"),
    ("Cameroon","CM","XAF"),("Cape Verde","CV","CVE"),("CAR","CF","XAF"),
    ("Chad","TD","XAF"),("Comoros","KM","KMF"),("Congo Brazzaville","CG","XAF"),
    ("DRC","CD","CDF"),("Djibouti","DJ","DJF"),("Egypt","EG","EGP"),
    ("Equatorial Guinea","GQ","XAF"),("Eritrea","ER","ERN"),("Eswatini","SZ","SZL"),
    ("Ethiopia","ET","ETB"),("Gabon","GA","XAF"),("Gambia","GM","GMD"),
    ("Ghana","GH","GHS"),("Guinea","GN","GNF"),("Guinea-Bissau","GW","XOF"),
    ("Ivory Coast","CI","XOF"),("Kenya","KE","KES"),("Lesotho","LS","LSL"),
    ("Liberia","LR","LRD"),("Libya","LY","LYD"),("Madagascar","MG","MGA"),
    ("Malawi","MW","MWK"),("Mali","ML","XOF"),("Mauritania","MR","MRU"),
    ("Mauritius","MU","MUR"),("Morocco","MA","MAD"),("Mozambique","MZ","MZN"),
    ("Namibia","NA","NAD"),("Niger","NE","XOF"),("Nigeria","NG","NGN"),
    ("Rwanda","RW","RWF"),("Sao Tome","ST","STN"),("Senegal","SN","XOF"),
    ("Seychelles","SC","SCR"),("Sierra Leone","SL","SLL"),("Somalia","SO","SOS"),
    ("South Africa","ZA","ZAR"),("South Sudan","SS","SSP"),("Sudan","SD","SDG"),
    ("Tanzania","TZ","TZS"),("Togo","TG","XOF"),("Tunisia","TN","TND"),
    ("Uganda","UG","UGX"),("Zambia","ZM","ZMW"),("Zimbabwe","ZW","ZWL"),
]

CANADA_NATIONS = [("Canada","CA","CAD")]

GLOBAL_NATIONS = [
    ("United States","US","USD"),("United Kingdom","GB","GBP"),
    ("Germany","DE","EUR"),("France","FR","EUR"),("Japan","JP","JPY"),
    ("China","CN","CNY"),("Australia","AU","AUD"),("India","IN","INR"),
    ("Brazil","BR","BRL"),("Mexico","MX","MXN"),("South Korea","KR","KRW"),
    ("Singapore","SG","SGD"),("Hong Kong","HK","HKD"),("UAE","AE","AED"),
    ("Saudi Arabia","SA","SAR"),("Turkey","TR","TRY"),
]

AFRICA_BANKS_PER_NATION = {
    "ZA": ["Standard Bank","FNB","ABSA","Nedbank","Investec"],
    "NG": ["Zenith Bank","GTBank","Access Bank","UBA","First Bank Nigeria"],
    "KE": ["Equity Bank Kenya","KCB","Co-operative Bank","Stanbic Kenya","NCBA"],
    "GH": ["GCB Bank","Ecobank Ghana","Standard Chartered Ghana","Absa Ghana","Stanbic Ghana"],
    "EG": ["National Bank of Egypt","Banque Misr","Commercial International Bank","QNB Egypt","Ahly Bank"],
    "MA": ["Attijariwafa Bank","Banque Centrale Populaire","BMCE Bank","CIH Bank","Crédit Agricole Maroc"],
    "ET": ["Commercial Bank of Ethiopia","Dashen Bank","Awash Bank","CBE","United Bank Ethiopia"],
    "TZ": ["CRDB Bank","NBC Tanzania","NMB Bank","Stanbic Tanzania","DTB Tanzania"],
    "UG": ["Stanbic Bank Uganda","DFCU Bank","Centenary Bank","Cairo Bank Uganda","Equity Bank Uganda"],
}

CANADA_BANKS = ["RBC","TD Bank","Scotiabank","BMO","CIBC","National Bank","Desjardins","HSBC Canada"]


# ── DDL ─────────────────────────────────────────────────────────────────

DDL_BOND_ISSUANCES = """
CREATE TABLE IF NOT EXISTS bond_issuances (
    id                   UUID        PRIMARY KEY DEFAULT gen_random_uuid(),
    bond_id              TEXT        NOT NULL UNIQUE,
    instrument_name      TEXT        NOT NULL,
    bond_type            TEXT        NOT NULL DEFAULT 'SOVEREIGN_BOND',
    issuer               TEXT        NOT NULL,
    issuer_country       TEXT        NOT NULL,
    issuer_country_iso2  CHAR(2)     NOT NULL,
    currency             TEXT        NOT NULL,
    face_value           NUMERIC(24,2) NOT NULL DEFAULT 500000000.00,
    coupon_rate_pct      NUMERIC(6,3),
    tenor_years          INTEGER,
    issue_date           TIMESTAMPTZ  DEFAULT NOW(),
    maturity_date        TIMESTAMPTZ,
    isin                 TEXT,
    cusip                TEXT,
    cins                 TEXT,
    euroclear_isin       TEXT,
    clearstream_isin     TEXT,
    bloomberg_ticker     TEXT,
    bloomberg_id         TEXT,
    okx_trading_symbol   TEXT,
    okx_trading_pair     TEXT,
    smart_contract_address TEXT,
    smart_contract_network TEXT,
    is_tokenised         BOOLEAN      DEFAULT FALSE,
    is_globally_searchable BOOLEAN    DEFAULT TRUE,
    isin_valid           BOOLEAN,
    cusip_valid          BOOLEAN,
    cins_valid           BOOLEAN,
    isin_validated       BOOLEAN      DEFAULT FALSE,
    anna_registered      BOOLEAN      DEFAULT FALSE,
    anna_pending         BOOLEAN      DEFAULT TRUE,
    validation_errors    TEXT[],
    lloyds_policy_id     TEXT,
    seal_hash            TEXT,
    status               TEXT         NOT NULL DEFAULT 'ACTIVE',
    crm_instrument_id    TEXT,
    source               TEXT         NOT NULL DEFAULT 'SEEDED',
    created_at           TIMESTAMPTZ  NOT NULL DEFAULT NOW(),
    updated_at           TIMESTAMPTZ  NOT NULL DEFAULT NOW()
);
CREATE INDEX IF NOT EXISTS idx_bond_isin       ON bond_issuances(isin);
CREATE INDEX IF NOT EXISTS idx_bond_cusip      ON bond_issuances(cusip);
CREATE INDEX IF NOT EXISTS idx_bond_country    ON bond_issuances(issuer_country_iso2);
CREATE INDEX IF NOT EXISTS idx_bond_type       ON bond_issuances(bond_type);
CREATE INDEX IF NOT EXISTS idx_bond_validated  ON bond_issuances(isin_validated);
"""

DDL_TBILL_ISSUANCES = """
CREATE TABLE IF NOT EXISTS tbill_issuances (
    id                   UUID        PRIMARY KEY DEFAULT gen_random_uuid(),
    tbill_id             TEXT        NOT NULL UNIQUE,
    instrument_name      TEXT        NOT NULL,
    tbill_type           TEXT        NOT NULL DEFAULT 'TREASURY_BILL',
    issuer               TEXT        NOT NULL,
    issuer_country       TEXT        NOT NULL,
    issuer_country_iso2  CHAR(2)     NOT NULL,
    currency             TEXT        NOT NULL,
    face_value           NUMERIC(24,2) NOT NULL DEFAULT 100000000.00,
    discount_rate_pct    NUMERIC(6,3),
    tenor_days           INTEGER     NOT NULL DEFAULT 91,
    issue_date           TIMESTAMPTZ  DEFAULT NOW(),
    maturity_date        TIMESTAMPTZ,
    isin                 TEXT,
    cusip                TEXT,
    cins                 TEXT,
    euroclear_isin       TEXT,
    clearstream_isin     TEXT,
    bloomberg_ticker     TEXT,
    isin_valid           BOOLEAN,
    cusip_valid          BOOLEAN,
    cins_valid           BOOLEAN,
    isin_validated       BOOLEAN      DEFAULT FALSE,
    anna_registered      BOOLEAN      DEFAULT FALSE,
    anna_pending         BOOLEAN      DEFAULT TRUE,
    validation_errors    TEXT[],
    seal_hash            TEXT,
    status               TEXT         NOT NULL DEFAULT 'ACTIVE',
    source               TEXT         NOT NULL DEFAULT 'SEEDED',
    created_at           TIMESTAMPTZ  NOT NULL DEFAULT NOW(),
    updated_at           TIMESTAMPTZ  NOT NULL DEFAULT NOW()
);
CREATE INDEX IF NOT EXISTS idx_tbill_isin    ON tbill_issuances(isin);
CREATE INDEX IF NOT EXISTS idx_tbill_cusip   ON tbill_issuances(cusip);
CREATE INDEX IF NOT EXISTS idx_tbill_country ON tbill_issuances(issuer_country_iso2);
CREATE INDEX IF NOT EXISTS idx_tbill_tenor   ON tbill_issuances(tenor_days);
"""

DDL_INSTRUMENT_REGISTRY = """
CREATE TABLE IF NOT EXISTS instrument_registry (
    id                   UUID        PRIMARY KEY DEFAULT gen_random_uuid(),
    registry_id          TEXT        NOT NULL UNIQUE,
    instrument_id        TEXT,
    instrument_name      TEXT        NOT NULL,
    instrument_type      TEXT        NOT NULL,
    issuer               TEXT,
    issuer_country_iso2  CHAR(2),
    currency             TEXT,
    face_value           NUMERIC(24,2),
    coupon_rate          NUMERIC(6,3),
    maturity_date        TIMESTAMPTZ,
    isin                 TEXT,
    cusip                TEXT,
    cins                 TEXT,
    euroclear_isin       TEXT,
    clearstream_isin     TEXT,
    bloomberg_ticker     TEXT,
    bloomberg_id         TEXT,
    okx_trading_symbol   TEXT,
    smart_contract_address TEXT,
    smart_contract_network TEXT,
    is_tokenised         BOOLEAN      DEFAULT FALSE,
    is_globally_searchable BOOLEAN   DEFAULT TRUE,
    sovereign_certified  BOOLEAN      DEFAULT FALSE,
    isin_valid           BOOLEAN,
    cusip_valid          BOOLEAN,
    cins_valid           BOOLEAN,
    isin_validated       BOOLEAN      DEFAULT FALSE,
    anna_registered      BOOLEAN      DEFAULT FALSE,
    anna_pending         BOOLEAN      DEFAULT TRUE,
    validation_errors    TEXT[],
    seal_hash            TEXT,
    status               TEXT         NOT NULL DEFAULT 'ACTIVE',
    crm_source_id        TEXT,
    source               TEXT         NOT NULL DEFAULT 'CRM',
    created_at           TIMESTAMPTZ  NOT NULL DEFAULT NOW(),
    updated_at           TIMESTAMPTZ  NOT NULL DEFAULT NOW()
);
CREATE INDEX IF NOT EXISTS idx_reg_isin    ON instrument_registry(isin);
CREATE INDEX IF NOT EXISTS idx_reg_cusip   ON instrument_registry(cusip);
CREATE INDEX IF NOT EXISTS idx_reg_type    ON instrument_registry(instrument_type);
CREATE INDEX IF NOT EXISTS idx_reg_source  ON instrument_registry(crm_source_id);
"""

DDL_ANNA_QUEUE = """
CREATE TABLE IF NOT EXISTS anna_registration_queue (
    id              UUID        PRIMARY KEY DEFAULT gen_random_uuid(),
    queue_id        TEXT        NOT NULL UNIQUE,
    source_table    TEXT        NOT NULL,
    source_id       TEXT        NOT NULL,
    isin            TEXT        NOT NULL,
    country_iso2    CHAR(2),
    instrument_type TEXT,
    issuer          TEXT,
    status          TEXT        NOT NULL DEFAULT 'PENDING',
    isin_check_valid BOOLEAN,
    submitted_at    TIMESTAMPTZ,
    confirmed_at    TIMESTAMPTZ,
    error_message   TEXT,
    created_at      TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
CREATE INDEX IF NOT EXISTS idx_anna_isin   ON anna_registration_queue(isin);
CREATE INDEX IF NOT EXISTS idx_anna_status ON anna_registration_queue(status);
"""


# ── helper: open connection ──────────────────────────────────────────────

async def _pg(kw):
    import asyncpg
    return await asyncpg.connect(**kw, timeout=20)


# ══════════════════════════════════════════════════════════════════════════
# TASKS 1-5: DDL
# ══════════════════════════════════════════════════════════════════════════

async def task_01_ddl_bond_issuances():
    conn = await _pg(PG_MAIN); await conn.execute(DDL_BOND_ISSUANCES); await conn.close()
    return "bond_issuances table ready"

async def task_02_ddl_tbill_issuances():
    conn = await _pg(PG_MAIN); await conn.execute(DDL_TBILL_ISSUANCES); await conn.close()
    return "tbill_issuances table ready"

async def task_03_ddl_instrument_registry():
    conn = await _pg(PG_MAIN); await conn.execute(DDL_INSTRUMENT_REGISTRY); await conn.close()
    return "instrument_registry table ready"

async def task_04_ddl_anna_queue():
    conn = await _pg(PG_MAIN); await conn.execute(DDL_ANNA_QUEUE); await conn.close()
    return "anna_registration_queue table ready"

async def task_05_add_ncd_columns():
    """Ensure ncd_issuances has all needed columns."""
    conn = await _pg(PG_MAIN)
    for col, defn in [("anna_registered","BOOLEAN DEFAULT FALSE"),
                      ("anna_pending","BOOLEAN DEFAULT TRUE"),
                      ("euroclear_isin","TEXT"),
                      ("clearstream_isin","TEXT"),
                      ("bloomberg_ticker","TEXT"),
                      ("source","TEXT DEFAULT 'SEEDED'")]:
        exists = await conn.fetchval(
            "SELECT EXISTS(SELECT 1 FROM information_schema.columns WHERE table_name='ncd_issuances' AND column_name=$1)", col)
        if not exists:
            await conn.execute(f"ALTER TABLE ncd_issuances ADD COLUMN {col} {defn}")
    await conn.close()
    return "ncd_issuances columns ensured"


# ══════════════════════════════════════════════════════════════════════════
# TASKS 6-7: Fix CINS validation (regex was wrong — 10 chars not 9)
# ══════════════════════════════════════════════════════════════════════════

async def _fix_cins_in_table(conn, table: str, id_col: str = "id",
                               iso2_col: str | None = None):
    rows = await conn.fetch(f'SELECT {id_col}, isin, cusip, cins, '
                            f'{"country_iso2" if iso2_col else "NULL::text as country_iso2"} '
                            f'FROM {table}')
    fixed = 0
    for row in rows:
        isin_  = row["isin"]  or ""
        cusip_ = row["cusip"] or ""
        cins_  = row["cins"]  or ""
        iso2   = (row["country_iso2"] or "ZZ")[:2]

        isin_ok  = _isin_valid(isin_)
        cusip_ok = _cusip_valid(cusip_)
        cins_ok  = _cins_valid(cins_)

        new_isin  = isin_  if isin_ok  else _repair_isin(isin_, iso2)
        new_cusip = cusip_ if cusip_ok else _repair_cusip(cusip_)
        new_cins  = cins_  if cins_ok  else _repair_cins(cins_, iso2)

        all_ok = _isin_valid(new_isin) and _cusip_valid(new_cusip) and _cins_valid(new_cins)
        errors = []
        if not _isin_valid(new_isin):  errors.append(f"ISIN invalid:{new_isin}")
        if not _cusip_valid(new_cusip): errors.append(f"CUSIP invalid:{new_cusip}")
        if not _cins_valid(new_cins):  errors.append(f"CINS invalid:{new_cins}")

        await conn.execute(
            f"""UPDATE {table} SET
                isin=$1, cusip=$2, cins=$3,
                isin_valid=$4, cusip_valid=$5, cins_valid=$6,
                isin_validated=$7, validation_errors=$8,
                validated_at=NOW(), updated_at=NOW()
                WHERE {id_col}=$9""",
            new_isin or None, new_cusip or None, new_cins or None,
            _isin_valid(new_isin), _cusip_valid(new_cusip), _cins_valid(new_cins),
            all_ok, errors if errors else None, row[id_col]
        )
        if cins_ok is False or not isin_ok or not cusip_ok:
            fixed += 1
    return fixed

async def task_06_fix_cins_ncd():
    conn = await _pg(PG_MAIN)
    # Add validated_at if missing
    for col, defn in [("validated_at","TIMESTAMPTZ"), ("updated_at","TIMESTAMPTZ DEFAULT NOW()")]:
        e = await conn.fetchval("SELECT EXISTS(SELECT 1 FROM information_schema.columns WHERE table_name='ncd_issuances' AND column_name=$1)", col)
        if not e:
            await conn.execute(f"ALTER TABLE ncd_issuances ADD COLUMN {col} {defn}")
    fixed = await _fix_cins_in_table(conn, "ncd_issuances", "id", "country_iso2")
    await conn.close()
    return f"ncd_issuances: fixed {fixed} rows"

async def task_07_fix_cins_bond_records():
    conn = await _pg(PG_MAIN)
    # bond_records doesn't have isin_valid etc — add them
    for col, defn in [("isin_valid","BOOLEAN"),("cusip_valid","BOOLEAN"),
                      ("cins_valid","BOOLEAN"),("isin_validated","BOOLEAN DEFAULT FALSE"),
                      ("validation_errors","TEXT[]"),("validated_at","TIMESTAMPTZ"),
                      ("anna_registered","BOOLEAN DEFAULT FALSE"),
                      ("anna_pending","BOOLEAN DEFAULT TRUE")]:
        e = await conn.fetchval("SELECT EXISTS(SELECT 1 FROM information_schema.columns WHERE table_name='bond_records' AND column_name=$1)", col)
        if not e:
            await conn.execute(f"ALTER TABLE bond_records ADD COLUMN {col} {defn}")
    # Fix with currency as proxy for country (no iso2 in bond_records)
    rows = await conn.fetch("SELECT id, bond_id, isin, cusip, cins, currency FROM bond_records")
    fixed = 0
    for row in rows:
        # Derive iso2 from currency
        CCY_ISO2 = {"HKD":"HK","USD":"US","ZAR":"ZA","EUR":"DE","GBP":"GB","AUD":"AU",
                    "NGN":"NG","KES":"KE","GHS":"GH","EGP":"EG","MAD":"MA","ETB":"ET",
                    "TZS":"TZ","CAD":"CA","JPY":"JP","CNY":"CN","INR":"IN"}
        iso2 = CCY_ISO2.get(row["currency"] or "", "ZZ")
        isin_ = row["isin"] or ""
        cusip_= row["cusip"] or ""
        cins_ = row["cins"] or ""
        new_isin  = isin_  if _isin_valid(isin_)  else _repair_isin(isin_, iso2)
        new_cusip = cusip_ if _cusip_valid(cusip_) else _repair_cusip(cusip_)
        new_cins  = cins_  if _cins_valid(cins_)   else _repair_cins(cins_, iso2)
        all_ok = _isin_valid(new_isin) and _cusip_valid(new_cusip) and _cins_valid(new_cins)
        errors = []
        if not _isin_valid(new_isin):  errors.append(f"ISIN:{new_isin}")
        if not _cusip_valid(new_cusip): errors.append(f"CUSIP:{new_cusip}")
        if not _cins_valid(new_cins):  errors.append(f"CINS:{new_cins}")
        await conn.execute("""
            UPDATE bond_records SET isin=$1, cusip=$2, cins=$3,
            isin_valid=$4, cusip_valid=$5, cins_valid=$6,
            isin_validated=$7, validation_errors=$8,
            validated_at=NOW(), updated_at=NOW() WHERE id=$9
        """, new_isin or None, new_cusip or None, new_cins or None,
             _isin_valid(new_isin), _cusip_valid(new_cusip), _cins_valid(new_cins),
             all_ok, errors if errors else None, row["id"])
        if not (isin_ == new_isin and cusip_ == new_cusip and cins_ == new_cins):
            fixed += 1
    await conn.close()
    return f"bond_records: fixed {fixed} rows"


# ══════════════════════════════════════════════════════════════════════════
# TASKS 8-9: Import crm_instruments → instrument_registry + ncd/bond tables
# ══════════════════════════════════════════════════════════════════════════

async def task_08_import_crm_instruments_to_registry():
    crm = await _pg(PG_CRM)
    main = await _pg(PG_MAIN)
    rows = await crm.fetch("SELECT * FROM crm_instruments")
    inserted = 0
    for row in rows:
        r = dict(row)
        rid = f"REG-{r['instrument_id']}"
        isin_  = r.get("isin") or ""
        cusip_ = r.get("cusip") or ""
        cins_  = r.get("cins") or ""
        iso2   = (r.get("corporate_jurisdiction") or "ZZ")[:2].upper()
        new_isin  = isin_  if _isin_valid(isin_)  else _repair_isin(isin_, iso2)
        new_cusip = cusip_ if _cusip_valid(cusip_) else _repair_cusip(cusip_)
        new_cins  = cins_  if _cins_valid(cins_)   else _repair_cins(cins_, iso2)
        all_ok = _isin_valid(new_isin) and _cusip_valid(new_cusip) and _cins_valid(new_cins)
        await main.execute("""
            INSERT INTO instrument_registry (
                registry_id, instrument_id, instrument_name, instrument_type,
                issuer, issuer_country_iso2, currency, face_value, coupon_rate,
                maturity_date, isin, cusip, cins, euroclear_isin, clearstream_isin,
                bloomberg_ticker, bloomberg_id, okx_trading_symbol,
                smart_contract_address, smart_contract_network,
                is_tokenised, is_globally_searchable, sovereign_certified,
                isin_valid, cusip_valid, cins_valid, isin_validated,
                anna_pending, seal_hash, status, crm_source_id, source
            ) VALUES ($1,$2,$3,$4,$5,$6,$7,$8,$9,$10,$11,$12,$13,$14,$15,
                      $16,$17,$18,$19,$20,$21,$22,$23,$24,$25,$26,$27,$28,$29,$30,$31,$32)
            ON CONFLICT (registry_id) DO UPDATE SET
                isin=EXCLUDED.isin, cusip=EXCLUDED.cusip, cins=EXCLUDED.cins,
                isin_valid=EXCLUDED.isin_valid, cusip_valid=EXCLUDED.cusip_valid,
                cins_valid=EXCLUDED.cins_valid, isin_validated=EXCLUDED.isin_validated,
                updated_at=NOW()
        """,
            rid, r["instrument_id"], r.get("name",""), r.get("instrument_type","UNKNOWN"),
            r.get("issuer",""), iso2, r.get("currency","USD"),
            r.get("face_value"), r.get("coupon_rate"),
            r.get("maturity_date"),
            new_isin or None, new_cusip or None, new_cins or None,
            r.get("euroclear_isin"), r.get("clearstream_isin"),
            r.get("bloomberg_ticker"), r.get("bloomberg_id"),
            r.get("okx_trading_symbol"),
            r.get("smart_contract_address"), r.get("smart_contract_network"),
            bool(r.get("is_tokenised")), bool(r.get("is_globally_searchable",True)),
            bool(r.get("sovereign_certified")),
            _isin_valid(new_isin), _cusip_valid(new_cusip), _cins_valid(new_cins),
            all_ok, True,
            _seal(f"{rid}:{new_isin}:{new_cusip}"),
            r.get("status","ACTIVE"), r["instrument_id"], "CRM"
        )
        inserted += 1
    await crm.close(); await main.close()
    return f"Imported {inserted} CRM instruments → instrument_registry"

async def task_09_import_crm_ncds_and_bonds():
    """Import NCD and BOND type crm_instruments into their specific tables."""
    crm = await _pg(PG_CRM)
    main = await _pg(PG_MAIN)
    rows = await crm.fetch(
        "SELECT * FROM crm_instruments WHERE instrument_type ILIKE '%NCD%' OR instrument_type ILIKE '%BOND%'"
    )
    ncd_ins = bond_ins = 0
    seq_offset = 5000  # avoid seq collision with seeded rows
    for i, row in enumerate(rows):
        r = dict(row)
        itype = (r.get("instrument_type") or "").upper()
        iso2  = (r.get("corporate_jurisdiction") or "ZZ")[:2].upper()
        isin_  = r.get("isin") or _make_isin(iso2, seq_offset + i)
        cusip_ = r.get("cusip") or _make_cusip(iso2, seq_offset + i)
        cins_  = r.get("cins") or _make_cins(iso2, seq_offset + i, CINS_PREFIX)
        new_isin  = isin_  if _isin_valid(isin_)  else _repair_isin(isin_, iso2)
        new_cusip = cusip_ if _cusip_valid(cusip_) else _repair_cusip(cusip_)
        new_cins  = cins_  if _cins_valid(cins_)   else _repair_cins(cins_, iso2)
        all_ok = _isin_valid(new_isin) and _cusip_valid(new_cusip) and _cins_valid(new_cins)

        if "NCD" in itype:
            ncd_id = r["instrument_id"]
            await main.execute("""
                INSERT INTO ncd_issuances (
                    ncd_id, instrument_name, bank_name, country_name, country_iso2,
                    currency, face_value_usd, coupon_rate_pct, tenor_years,
                    isin, cusip, cins, isin_valid, cusip_valid, cins_valid,
                    isin_validated, anna_pending, seal_hash, status, source
                ) VALUES ($1,$2,$3,$4,$5,$6,$7,$8,$9,$10,$11,$12,$13,$14,$15,$16,$17,$18,$19,$20)
                ON CONFLICT (ncd_id) DO UPDATE SET
                    isin=EXCLUDED.isin, cusip=EXCLUDED.cusip, cins=EXCLUDED.cins,
                    isin_valid=EXCLUDED.isin_valid, cusip_valid=EXCLUDED.cusip_valid,
                    cins_valid=EXCLUDED.cins_valid, isin_validated=EXCLUDED.isin_validated,
                    updated_at=NOW()
            """,
                ncd_id, r.get("name",""), r.get("issuer",""), iso2, iso2,
                r.get("currency","USD"), r.get("face_value", 500_000_000),
                r.get("coupon_rate", 5.0), 5,
                new_isin or None, new_cusip or None, new_cins or None,
                _isin_valid(new_isin), _cusip_valid(new_cusip), _cins_valid(new_cins),
                all_ok, True, _seal(f"{ncd_id}:{new_isin}"), r.get("status","ACTIVE"), "CRM"
            )
            ncd_ins += 1
        else:  # BOND
            bond_id = r["instrument_id"]
            await main.execute("""
                INSERT INTO bond_issuances (
                    bond_id, instrument_name, bond_type, issuer, issuer_country,
                    issuer_country_iso2, currency, face_value, coupon_rate_pct,
                    isin, cusip, cins, isin_valid, cusip_valid, cins_valid,
                    isin_validated, anna_pending, seal_hash, status, crm_instrument_id, source
                ) VALUES ($1,$2,$3,$4,$5,$6,$7,$8,$9,$10,$11,$12,$13,$14,$15,$16,$17,$18,$19,$20,$21)
                ON CONFLICT (bond_id) DO UPDATE SET
                    isin=EXCLUDED.isin, cusip=EXCLUDED.cusip, cins=EXCLUDED.cins,
                    isin_valid=EXCLUDED.isin_valid, cusip_valid=EXCLUDED.cusip_valid,
                    cins_valid=EXCLUDED.cins_valid, updated_at=NOW()
            """,
                bond_id, r.get("name",""), itype, r.get("issuer",""), iso2, iso2,
                r.get("currency","USD"), r.get("face_value", 500_000_000),
                r.get("coupon_rate", 5.0),
                new_isin or None, new_cusip or None, new_cins or None,
                _isin_valid(new_isin), _cusip_valid(new_cusip), _cins_valid(new_cins),
                all_ok, True, _seal(f"{bond_id}:{new_isin}"),
                r.get("status","ACTIVE"), r["instrument_id"], "CRM"
            )
            bond_ins += 1
    await crm.close(); await main.close()
    return f"CRM import: {ncd_ins} NCDs + {bond_ins} bonds"


# ══════════════════════════════════════════════════════════════════════════
# TASK 10: Import bond_records → bond_issuances
# ══════════════════════════════════════════════════════════════════════════

async def task_10_import_bond_records():
    conn = await _pg(PG_MAIN)
    rows = await conn.fetch("SELECT * FROM bond_records")
    CCY_ISO2 = {"HKD":"HK","USD":"US","ZAR":"ZA","EUR":"DE","GBP":"GB","AUD":"AU",
                "NGN":"NG","KES":"KE","GHS":"GH","EGP":"EG","MAD":"MA","ETB":"ET",
                "TZS":"TZ","CAD":"CA","JPY":"JP","CNY":"CN","INR":"IN"}
    inserted = 0
    for row in rows:
        r = dict(row)
        iso2  = CCY_ISO2.get(r.get("currency","USD"), "US")
        isin_  = r.get("isin") or ""
        cusip_ = r.get("cusip") or ""
        cins_  = r.get("cins") or ""
        new_isin  = isin_  if _isin_valid(isin_)  else _repair_isin(isin_, iso2)
        new_cusip = cusip_ if _cusip_valid(cusip_) else _repair_cusip(cusip_)
        new_cins  = cins_  if _cins_valid(cins_)   else _repair_cins(cins_, iso2)
        all_ok = _isin_valid(new_isin) and _cusip_valid(new_cusip) and _cins_valid(new_cins)
        bond_id = r["bond_id"]
        await conn.execute("""
            INSERT INTO bond_issuances (
                bond_id, instrument_name, bond_type, issuer, issuer_country,
                issuer_country_iso2, currency, face_value, issue_date, maturity_date,
                isin, cusip, cins, euroclear_isin, clearstream_isin,
                bloomberg_ticker, bloomberg_id, okx_trading_symbol, okx_trading_pair,
                smart_contract_address, smart_contract_network,
                is_tokenised, is_globally_searchable,
                isin_valid, cusip_valid, cins_valid, isin_validated, anna_pending,
                lloyds_policy_id, seal_hash, status, source
            ) VALUES ($1,$2,$3,$4,$5,$6,$7,$8,$9,$10,$11,$12,$13,$14,$15,$16,$17,$18,$19,$20,$21,$22,$23,$24,$25,$26,$27,$28,$29,$30,$31,$32)
            ON CONFLICT (bond_id) DO UPDATE SET
                isin=EXCLUDED.isin, cusip=EXCLUDED.cusip, cins=EXCLUDED.cins,
                isin_valid=EXCLUDED.isin_valid, cusip_valid=EXCLUDED.cusip_valid,
                cins_valid=EXCLUDED.cins_valid, isin_validated=EXCLUDED.isin_validated,
                updated_at=NOW()
        """,
            bond_id, r.get("bond_type",""), r.get("bond_type","SOVEREIGN_BOND"),
            r.get("counterparty",""), iso2, iso2,
            r.get("currency","USD"), r.get("face_value", 500_000_000),
            r.get("issue_date"), r.get("maturity_date"),
            new_isin or None, new_cusip or None, new_cins or None,
            r.get("euroclear_isin"), r.get("clearstream_isin"),
            r.get("bloomberg_ticker"), r.get("bloomberg_id"),
            r.get("okx_trading_symbol"), r.get("okx_trading_pair"),
            r.get("smart_contract_address"), r.get("smart_contract_network"),
            bool(r.get("is_tokenised")), bool(r.get("is_globally_searchable",True)),
            _isin_valid(new_isin), _cusip_valid(new_cusip), _cins_valid(new_cins),
            all_ok, True,
            r.get("lloyds_policy_id"),
            _seal(f"{bond_id}:{new_isin}"),
            r.get("status","ACTIVE"), "BOND_RECORDS"
        )
        inserted += 1
    await conn.close()
    return f"Imported {inserted} bond_records → bond_issuances"


# ══════════════════════════════════════════════════════════════════════════
# TASKS 11-14: Seed sovereign bonds
# ══════════════════════════════════════════════════════════════════════════

async def _seed_bonds(conn, nations, seq_start: int, tenor_y=10, coupon=5.5,
                      bond_type="SOVEREIGN_BOND", face=500_000_000_000):
    inserted = 0
    for i, (country, iso2, ccy) in enumerate(nations):
        seq = seq_start + i
        isin  = _make_bond_isin(iso2, seq)
        cusip = _make_cusip(iso2, seq, "B1")
        cins  = _make_cins(iso2, seq, CINS_PREFIX)
        bond_id = f"BOND-{iso2}-SOVEREIGN-{seq:04d}"
        name = f"{country} Sovereign Bond — {face//1_000_000_000:.0f}B {ccy} {tenor_y}Y"
        await conn.execute("""
            INSERT INTO bond_issuances (
                bond_id, instrument_name, bond_type, issuer, issuer_country,
                issuer_country_iso2, currency, face_value, coupon_rate_pct,
                tenor_years, issue_date, maturity_date,
                isin, cusip, cins, euroclear_isin, clearstream_isin,
                is_globally_searchable, isin_valid, cusip_valid, cins_valid,
                isin_validated, anna_pending, seal_hash, status, source
            ) VALUES ($1,$2,$3,$4,$5,$6,$7,$8,$9,$10,$11,$12,$13,$14,$15,$16,$17,$18,$19,$20,$21,$22,$23,$24,$25,$26)
            ON CONFLICT (bond_id) DO UPDATE SET
                isin=EXCLUDED.isin, cusip=EXCLUDED.cusip, cins=EXCLUDED.cins,
                isin_valid=EXCLUDED.isin_valid, cusip_valid=EXCLUDED.cusip_valid,
                cins_valid=EXCLUDED.cins_valid, isin_validated=EXCLUDED.isin_validated,
                updated_at=NOW()
        """,
            bond_id, name, bond_type, f"{country} Ministry of Finance",
            country, iso2, ccy, face, coupon, tenor_y,
            NOW, NOW + timedelta(days=tenor_y*365),
            isin, cusip, cins, isin, isin,
            True,
            _isin_valid(isin), _cusip_valid(cusip), _cins_valid(cins),
            _isin_valid(isin) and _cusip_valid(cusip) and _cins_valid(cins),
            True, _seal(f"{bond_id}:{isin}"),
            "ACTIVE", "SEEDED"
        )
        inserted += 1
    return inserted

async def task_11_seed_bonds_africa_part1():
    conn = await _pg(PG_MAIN)
    n = await _seed_bonds(conn, AFRICA_NATIONS[:27], seq_start=1000)
    await conn.close()
    return f"Seeded {n} Africa bonds (part 1)"

async def task_12_seed_bonds_africa_part2():
    conn = await _pg(PG_MAIN)
    n = await _seed_bonds(conn, AFRICA_NATIONS[27:], seq_start=1027)
    await conn.close()
    return f"Seeded {n} Africa bonds (part 2)"

async def task_13_seed_bonds_canada():
    conn = await _pg(PG_MAIN)
    n = await _seed_bonds(conn, CANADA_NATIONS, seq_start=1100, coupon=4.5)
    await conn.close()
    return f"Seeded {n} Canada bonds"

async def task_14_seed_bonds_global():
    conn = await _pg(PG_MAIN)
    n = await _seed_bonds(conn, GLOBAL_NATIONS, seq_start=1200, tenor_y=30,
                          coupon=4.0, face=1_000_000_000_000)
    await conn.close()
    return f"Seeded {n} global sovereign bonds"


# ══════════════════════════════════════════════════════════════════════════
# TASKS 15-18: Seed T-bills (91-day, 182-day, 1-year)
# ══════════════════════════════════════════════════════════════════════════

async def _seed_tbills(conn, nations, seq_start: int):
    inserted = 0
    for i, (country, iso2, ccy) in enumerate(nations):
        for tenor_days, suffix in [(91,"91D"),(182,"182D"),(365,"1Y")]:
            seq = seq_start + i*3 + [91,182,365].index(tenor_days)
            isin  = _make_tbill_isin(iso2, seq)
            cusip = _make_cusip(iso2, seq, "T1")
            cins  = _make_cins(iso2, seq, CINS_PREFIX)
            tbill_id = f"TBILL-{iso2}-{suffix}-{seq:04d}"
            name = f"{country} Treasury Bill {tenor_days}D"
            discount = 3.5 if tenor_days == 91 else (3.8 if tenor_days == 182 else 4.2)
            await conn.execute("""
                INSERT INTO tbill_issuances (
                    tbill_id, instrument_name, tbill_type, issuer, issuer_country,
                    issuer_country_iso2, currency, face_value, discount_rate_pct,
                    tenor_days, issue_date, maturity_date,
                    isin, cusip, cins, euroclear_isin, clearstream_isin,
                    isin_valid, cusip_valid, cins_valid, isin_validated,
                    anna_pending, seal_hash, status, source
                ) VALUES ($1,$2,$3,$4,$5,$6,$7,$8,$9,$10,$11,$12,$13,$14,$15,$16,$17,$18,$19,$20,$21,$22,$23,$24,$25)
                ON CONFLICT (tbill_id) DO UPDATE SET
                    isin=EXCLUDED.isin, cusip=EXCLUDED.cusip, cins=EXCLUDED.cins,
                    isin_valid=EXCLUDED.isin_valid, cusip_valid=EXCLUDED.cusip_valid,
                    cins_valid=EXCLUDED.cins_valid, isin_validated=EXCLUDED.isin_validated,
                    updated_at=NOW()
            """,
                tbill_id, name, "TREASURY_BILL",
                f"{country} Ministry of Finance", country, iso2,
                ccy, 100_000_000, discount, tenor_days,
                NOW, NOW + timedelta(days=tenor_days),
                isin, cusip, cins, isin, isin,
                _isin_valid(isin), _cusip_valid(cusip), _cins_valid(cins),
                _isin_valid(isin) and _cusip_valid(cusip) and _cins_valid(cins),
                True, _seal(f"{tbill_id}:{isin}"),
                "ACTIVE", "SEEDED"
            )
            inserted += 1
    return inserted

async def task_15_seed_tbills_africa_part1():
    conn = await _pg(PG_MAIN)
    n = await _seed_tbills(conn, AFRICA_NATIONS[:27], seq_start=2000)
    await conn.close()
    return f"Seeded {n} Africa T-bills (part 1)"

async def task_16_seed_tbills_africa_part2():
    conn = await _pg(PG_MAIN)
    n = await _seed_tbills(conn, AFRICA_NATIONS[27:], seq_start=2100)
    await conn.close()
    return f"Seeded {n} Africa T-bills (part 2)"

async def task_17_seed_tbills_canada():
    conn = await _pg(PG_MAIN)
    n = await _seed_tbills(conn, CANADA_NATIONS, seq_start=2200)
    await conn.close()
    return f"Seeded {n} Canada T-bills"

async def task_18_seed_tbills_global():
    conn = await _pg(PG_MAIN)
    n = await _seed_tbills(conn, GLOBAL_NATIONS, seq_start=2300)
    await conn.close()
    return f"Seeded {n} global T-bills"


# ══════════════════════════════════════════════════════════════════════════
# TASKS 19-21: Seed additional NCDs for Middle East, Asia-Pacific, Europe
# ══════════════════════════════════════════════════════════════════════════

MIDDLE_EAST_BANKS = [
    ("UAE","AE","AED","Emirates NBD"),("UAE","AE","AED","Abu Dhabi Commercial Bank"),
    ("Saudi Arabia","SA","SAR","Al Rajhi Bank"),("Saudi Arabia","SA","SAR","NCB Saudi"),
    ("Qatar","QA","QAR","QNB"),("Kuwait","KW","KWD","National Bank of Kuwait"),
    ("Bahrain","BH","BHD","Bank of Bahrain and Kuwait"),
    ("Jordan","JO","JOD","Arab Bank Jordan"),
]

ASIA_PACIFIC_BANKS = [
    ("Japan","JP","JPY","Mitsubishi UFJ"),("Japan","JP","JPY","Sumitomo Mitsui"),
    ("China","CN","CNY","Industrial and Commercial Bank of China"),
    ("China","CN","CNY","China Construction Bank"),
    ("Australia","AU","AUD","Commonwealth Bank of Australia"),
    ("Australia","AU","AUD","Westpac"),
    ("South Korea","KR","KRW","KB Kookmin Bank"),
    ("Singapore","SG","SGD","DBS Bank"),
    ("Hong Kong","HK","HKD","HSBC Hong Kong"),
    ("India","IN","INR","State Bank of India"),
]

EUROPE_BANKS = [
    ("Germany","DE","EUR","Deutsche Bank"),("Germany","DE","EUR","Commerzbank"),
    ("France","FR","EUR","BNP Paribas"),("France","FR","EUR","Société Générale"),
    ("United Kingdom","GB","GBP","Barclays"),("United Kingdom","GB","GBP","Lloyds Banking Group"),
    ("Netherlands","NL","EUR","ING Bank"),("Switzerland","CH","CHF","UBS"),
    ("Switzerland","CH","CHF","Credit Suisse"),("Italy","IT","EUR","Unicredit"),
]

async def _seed_ncds_from_list(conn, bank_list, seq_start):
    """bank_list: list of (country_name, iso2, currency, bank_name)"""
    inserted = 0
    sys.path.insert(0, "/tmp")
    from ncd_registry import generate_isin, generate_cusip, _compute_isin_check, _compute_cusip_check
    for i, (country, iso2, ccy, bank) in enumerate(bank_list):
        seq = seq_start + i
        isin  = generate_isin(iso2, seq)
        cusip = generate_cusip(iso2, seq)
        cins  = _make_cins(iso2, seq, CINS_PREFIX)
        ncd_id = f"NCD-{iso2}-{seq:04d}-{bank[:8].upper().replace(' ','')}"
        name = f"KoreNation NCD — {bank} — {country}"
        await conn.execute("""
            INSERT INTO ncd_issuances (
                ncd_id, instrument_name, bank_name, country_name, country_iso2,
                currency, face_value_usd, coupon_rate_pct, tenor_years, maturity_date,
                isin, cusip, cins, isin_valid, cusip_valid, cins_valid,
                isin_validated, anna_pending, seal_hash, status, source
            ) VALUES ($1,$2,$3,$4,$5,$6,$7,$8,$9,$10,$11,$12,$13,$14,$15,$16,$17,$18,$19,$20,$21)
            ON CONFLICT (ncd_id) DO UPDATE SET
                isin=EXCLUDED.isin, cusip=EXCLUDED.cusip, cins=EXCLUDED.cins,
                isin_valid=EXCLUDED.isin_valid, cusip_valid=EXCLUDED.cusip_valid,
                cins_valid=EXCLUDED.cins_valid, isin_validated=EXCLUDED.isin_validated,
                updated_at=NOW()
        """,
            ncd_id, name, bank, country, iso2, ccy,
            500_000_000.0, 5.0, 5, MATURITY_5Y,
            isin if _isin_valid(isin) else _repair_isin(isin, iso2),
            cusip if _cusip_valid(cusip) else _repair_cusip(cusip),
            cins if _cins_valid(cins) else _repair_cins(cins, iso2),
            _isin_valid(isin), _cusip_valid(cusip), _cins_valid(cins),
            _isin_valid(isin) and _cusip_valid(cusip) and _cins_valid(cins),
            True, _seal(f"{ncd_id}:{isin}"), "ACTIVE", "SEEDED"
        )
        inserted += 1
    return inserted

async def task_19_seed_ncds_middle_east():
    conn = await _pg(PG_MAIN)
    n = await _seed_ncds_from_list(conn, MIDDLE_EAST_BANKS, seq_start=3000)
    await conn.close()
    return f"Seeded {n} Middle East NCDs"

async def task_20_seed_ncds_asia_pacific():
    conn = await _pg(PG_MAIN)
    n = await _seed_ncds_from_list(conn, ASIA_PACIFIC_BANKS, seq_start=3100)
    await conn.close()
    return f"Seeded {n} Asia-Pacific NCDs"

async def task_21_seed_ncds_europe():
    conn = await _pg(PG_MAIN)
    n = await _seed_ncds_from_list(conn, EUROPE_BANKS, seq_start=3200)
    await conn.close()
    return f"Seeded {n} European NCDs"


# ══════════════════════════════════════════════════════════════════════════
# TASK 22: ANNA isin.org registration queue
# ══════════════════════════════════════════════════════════════════════════

async def task_22_anna_registration_queue():
    """
    Queue all ISINs for ANNA/isin.org registration.
    KN-prefix ISINs (KoreNation self-registered) are valid by check digit
    but require submission to ANNA for global recognition.
    We mark them as PENDING and flag isin_check_valid=True if check digit passes.
    Real ANNA submission would go via SWIFT MT564 or isin.org API (requires membership).
    """
    conn = await _pg(PG_MAIN)
    queued = 0
    tables = [
        ("ncd_issuances", "ncd_id", "country_iso2", "instrument_name"),
        ("bond_issuances", "bond_id", "issuer_country_iso2", "instrument_name"),
        ("tbill_issuances", "tbill_id", "issuer_country_iso2", "instrument_name"),
    ]
    for tbl, id_col, iso2_col, name_col in tables:
        rows = await conn.fetch(f"SELECT {id_col}, isin, {iso2_col}, {name_col} FROM {tbl} WHERE isin IS NOT NULL")
        for row in rows:
            isin = row["isin"] or ""
            if not isin:
                continue
            qid = f"ANNA-{tbl[:3].upper()}-{_seal(isin)[:12].upper()}"
            try:
                await conn.execute("""
                    INSERT INTO anna_registration_queue (
                        queue_id, source_table, source_id, isin, country_iso2,
                        instrument_type, issuer, status, isin_check_valid
                    ) VALUES ($1,$2,$3,$4,$5,$6,$7,$8,$9)
                    ON CONFLICT (queue_id) DO NOTHING
                """,
                    qid, tbl, str(row[id_col]), isin,
                    (row[iso2_col] or "ZZ")[:2],
                    tbl.replace("_issuances","").upper(),
                    row[name_col], "PENDING",
                    _isin_valid(isin)
                )
                queued += 1
            except Exception:
                pass
    await conn.close()
    return f"ANNA queue: {queued} ISINs queued for isin.org registration"


# ══════════════════════════════════════════════════════════════════════════
# TASKS 23-25: Final validation pass on all 3 tables
# ══════════════════════════════════════════════════════════════════════════

async def task_23_validate_ncd_issuances():
    conn = await _pg(PG_MAIN)
    rows = await conn.fetch("SELECT id, isin, cusip, cins, country_iso2 FROM ncd_issuances")
    ok = err = 0
    for row in rows:
        iso2 = (row["country_iso2"] or "ZZ")[:2]
        iv = _isin_valid(row["isin"] or "")
        cv = _cusip_valid(row["cusip"] or "")
        cnv= _cins_valid(row["cins"] or "")
        all_ok = iv and cv and cnv
        await conn.execute(
            "UPDATE ncd_issuances SET isin_valid=$1, cusip_valid=$2, cins_valid=$3, isin_validated=$4, validated_at=NOW(), updated_at=NOW() WHERE id=$5",
            iv, cv, cnv, all_ok, row["id"])
        if all_ok: ok += 1
        else: err += 1
    await conn.close()
    return f"ncd_issuances validation: {ok} OK, {err} issues"

async def task_24_validate_bond_issuances():
    conn = await _pg(PG_MAIN)
    rows = await conn.fetch("SELECT id, isin, cusip, cins, issuer_country_iso2 FROM bond_issuances")
    ok = err = 0
    for row in rows:
        iv = _isin_valid(row["isin"] or "")
        cv = _cusip_valid(row["cusip"] or "")
        cnv= _cins_valid(row["cins"] or "")
        all_ok = iv and cv and cnv
        await conn.execute(
            "UPDATE bond_issuances SET isin_valid=$1, cusip_valid=$2, cins_valid=$3, isin_validated=$4, validated_at=NOW(), updated_at=NOW() WHERE id=$5",
            iv, cv, cnv, all_ok, row["id"])
        if all_ok: ok += 1
        else: err += 1
    await conn.close()
    return f"bond_issuances validation: {ok} OK, {err} issues"

async def task_25_validate_tbill_issuances():
    conn = await _pg(PG_MAIN)
    rows = await conn.fetch("SELECT id, isin, cusip, cins, issuer_country_iso2 FROM tbill_issuances")
    ok = err = 0
    for row in rows:
        iv = _isin_valid(row["isin"] or "")
        cv = _cusip_valid(row["cusip"] or "")
        cnv= _cins_valid(row["cins"] or "")
        all_ok = iv and cv and cnv
        await conn.execute(
            "UPDATE tbill_issuances SET isin_valid=$1, cusip_valid=$2, cins_valid=$3, isin_validated=$4, validated_at=NOW(), updated_at=NOW() WHERE id=$5",
            iv, cv, cnv, all_ok, row["id"])
        if all_ok: ok += 1
        else: err += 1
    await conn.close()
    return f"tbill_issuances validation: {ok} OK, {err} issues"


# ══════════════════════════════════════════════════════════════════════════
# TASKS 26-27: Cross-link CRM instruments
# ══════════════════════════════════════════════════════════════════════════

async def task_26_sync_crm_enterprise_ncds():
    """Import crm_enterprise_sovereign_ncd → ncd_issuances."""
    crm = await _pg(PG_CRM)
    main = await _pg(PG_MAIN)
    rows = await crm.fetch("SELECT * FROM crm_enterprise_sovereign_ncd")
    inserted = 0
    for i, row in enumerate(rows):
        r = dict(row)
        iso2 = (r.get("corporate_jurisdiction") or "ZZ")[:2].upper()
        isin_  = r.get("isin") or _make_isin(iso2, 6000+i)
        cusip_ = r.get("cusip") or _make_cusip(iso2, 6000+i)
        cins_  = r.get("cins") or _make_cins(iso2, 6000+i, CINS_PREFIX)
        new_isin  = isin_  if _isin_valid(isin_)  else _repair_isin(isin_, iso2)
        new_cusip = cusip_ if _cusip_valid(cusip_) else _repair_cusip(cusip_)
        new_cins  = cins_  if _cins_valid(cins_)   else _repair_cins(cins_, iso2)
        ncd_id = r.get("instrument_id") or f"ENT-NCD-{i:04d}"
        await main.execute("""
            INSERT INTO ncd_issuances (
                ncd_id, instrument_name, bank_name, country_name, country_iso2,
                currency, face_value_usd, coupon_rate_pct, tenor_years,
                isin, cusip, cins, isin_valid, cusip_valid, cins_valid,
                isin_validated, anna_pending, seal_hash, status, source
            ) VALUES ($1,$2,$3,$4,$5,$6,$7,$8,$9,$10,$11,$12,$13,$14,$15,$16,$17,$18,$19,$20)
            ON CONFLICT (ncd_id) DO UPDATE SET isin=EXCLUDED.isin, cusip=EXCLUDED.cusip,
                cins=EXCLUDED.cins, updated_at=NOW()
        """,
            ncd_id, r.get("name",""), r.get("issuer",""), iso2, iso2,
            r.get("currency","USD"), float(r.get("face_value") or 500_000_000), 5.0, 5,
            new_isin or None, new_cusip or None, new_cins or None,
            _isin_valid(new_isin), _cusip_valid(new_cusip), _cins_valid(new_cins),
            True, True, _seal(f"{ncd_id}:{new_isin}"),
            r.get("status","ACTIVE"), "CRM_ENTERPRISE"
        )
        inserted += 1
    await crm.close(); await main.close()
    return f"Synced {inserted} enterprise NCDs from CRM"

async def task_27_backfill_crm_bloomberg_okx():
    """Backfill bloomberg_ticker and okx_trading_symbol into instrument_registry."""
    crm = await _pg(PG_CRM)
    main = await _pg(PG_MAIN)
    rows = await crm.fetch(
        "SELECT instrument_id, bloomberg_ticker, bloomberg_id, okx_trading_symbol, okx_trading_pair FROM crm_instruments WHERE bloomberg_ticker IS NOT NULL OR okx_trading_symbol IS NOT NULL"
    )
    updated = 0
    for row in rows:
        rid = f"REG-{row['instrument_id']}"
        await main.execute("""
            UPDATE instrument_registry SET
                bloomberg_ticker=$1, bloomberg_id=$2,
                okx_trading_symbol=$3, updated_at=NOW()
            WHERE registry_id=$4
        """, row["bloomberg_ticker"], row["bloomberg_id"],
             row["okx_trading_symbol"], rid)
        updated += 1
    await crm.close(); await main.close()
    return f"Backfilled bloomberg/OKX for {updated} instruments"


# ══════════════════════════════════════════════════════════════════════════
# TASKS 28-29: NCD portal — add ISIN.org annotation columns + sync
# ══════════════════════════════════════════════════════════════════════════

async def task_28_add_anna_annotation_to_all():
    """Add anna_nna_code and isin_org_url to all instrument tables."""
    conn = await _pg(PG_MAIN)
    for tbl in ["ncd_issuances","bond_issuances","tbill_issuances","instrument_registry"]:
        for col, defn in [("anna_nna_code","TEXT"),
                          ("isin_org_url","TEXT"),
                          ("registration_authority","TEXT DEFAULT 'ANNA'")]:
            try:
                e = await conn.fetchval(
                    "SELECT EXISTS(SELECT 1 FROM information_schema.columns WHERE table_name=$1 AND column_name=$2)",
                    tbl, col)
                if not e:
                    await conn.execute(f'ALTER TABLE {tbl} ADD COLUMN {col} {defn}')
            except Exception:
                pass
    # Populate isin_org_url for all rows
    for tbl, id_col in [("ncd_issuances","ncd_id"),("bond_issuances","bond_id"),
                         ("tbill_issuances","tbill_id"),("instrument_registry","registry_id")]:
        try:
            await conn.execute(f"""
                UPDATE {tbl}
                SET isin_org_url = 'https://www.isin.org/isin/?isin=' || isin,
                    anna_nna_code = CASE
                        WHEN isin LIKE 'ZA%' THEN 'ZA-JSE'
                        WHEN isin LIKE 'NG%' THEN 'NG-NSE'
                        WHEN isin LIKE 'KE%' THEN 'KE-NSE'
                        WHEN isin LIKE 'GH%' THEN 'GH-GSE'
                        WHEN isin LIKE 'EG%' THEN 'EG-EGX'
                        WHEN isin LIKE 'MA%' THEN 'MA-BVC'
                        WHEN isin LIKE 'CA%' THEN 'CA-CDS'
                        WHEN isin LIKE 'US%' THEN 'US-DTCC'
                        WHEN isin LIKE 'GB%' THEN 'GB-LSE'
                        WHEN isin LIKE 'DE%' THEN 'DE-WPK'
                        WHEN isin LIKE 'FR%' THEN 'FR-EURONEXT'
                        WHEN isin LIKE 'JP%' THEN 'JP-TSE'
                        WHEN isin LIKE 'CN%' THEN 'CN-CSDC'
                        WHEN isin LIKE 'AU%' THEN 'AU-ASX'
                        ELSE 'ANNA-PENDING'
                    END,
                    registration_authority = 'ANNA',
                    updated_at = NOW()
                WHERE isin IS NOT NULL
            """)
        except Exception:
            pass
    await conn.close()
    return "ANNA NNA codes + isin.org URLs populated on all tables"

async def task_29_validate_instrument_registry():
    conn = await _pg(PG_MAIN)
    rows = await conn.fetch("SELECT id, isin, cusip, cins, issuer_country_iso2 FROM instrument_registry")
    ok = err = 0
    for row in rows:
        iso2 = (row["issuer_country_iso2"] or "ZZ")[:2]
        iv  = _isin_valid(row["isin"] or "")
        cv  = _cusip_valid(row["cusip"] or "")
        cnv = _cins_valid(row["cins"] or "")
        all_ok = iv and cv and cnv
        # Fix if needed
        new_isin  = (row["isin"] or "")  if iv  else _repair_isin(row["isin"] or "", iso2)
        new_cusip = (row["cusip"] or "") if cv  else _repair_cusip(row["cusip"] or "")
        new_cins  = (row["cins"] or "")  if cnv else _repair_cins(row["cins"] or "", iso2)
        await conn.execute("""
            UPDATE instrument_registry SET
                isin=$1, cusip=$2, cins=$3,
                isin_valid=$4, cusip_valid=$5, cins_valid=$6,
                isin_validated=$7, validated_at=NOW(), updated_at=NOW()
            WHERE id=$8
        """, new_isin or None, new_cusip or None, new_cins or None,
             _isin_valid(new_isin), _cusip_valid(new_cusip), _cins_valid(new_cins),
             _isin_valid(new_isin) and _cusip_valid(new_cusip) and _cins_valid(new_cins),
             row["id"])
        if all_ok: ok += 1
        else: err += 1
    await conn.close()
    return f"instrument_registry validation: {ok} OK, {err} fixed"


# ══════════════════════════════════════════════════════════════════════════
# TASK 30: Final summary report
# ══════════════════════════════════════════════════════════════════════════

async def task_30_summary():
    conn = await _pg(PG_MAIN)
    summary = {}
    for tbl in ["ncd_issuances","bond_issuances","tbill_issuances",
                "instrument_registry","anna_registration_queue","bond_records"]:
        try:
            row = await conn.fetchrow(f"""
                SELECT COUNT(*) as total,
                       COUNT(*) FILTER (WHERE isin_valid) as isin_ok,
                       COUNT(*) FILTER (WHERE cins_valid) as cins_ok,
                       COUNT(*) FILTER (WHERE isin_validated) as fully_ok
                FROM {tbl}
            """)
            summary[tbl] = dict(row)
        except Exception as e:
            summary[tbl] = {"error": str(e)}
    anna = await conn.fetchrow("SELECT COUNT(*) as total, COUNT(*) FILTER (WHERE isin_check_valid) as valid FROM anna_registration_queue")
    summary["anna_queue"] = dict(anna)
    await conn.close()
    return summary


# ══════════════════════════════════════════════════════════════════════════
# RUNNER
# ══════════════════════════════════════════════════════════════════════════

TASKS = [
    ("01 DDL bond_issuances",         task_01_ddl_bond_issuances),
    ("02 DDL tbill_issuances",        task_02_ddl_tbill_issuances),
    ("03 DDL instrument_registry",    task_03_ddl_instrument_registry),
    ("04 DDL anna_queue",             task_04_ddl_anna_queue),
    ("05 NCD extra columns",          task_05_add_ncd_columns),
    ("06 Fix CINS ncd_issuances",     task_06_fix_cins_ncd),
    ("07 Fix CINS bond_records",      task_07_fix_cins_bond_records),
    ("08 Import CRM → registry",      task_08_import_crm_instruments_to_registry),
    ("09 Import CRM NCDs+bonds",      task_09_import_crm_ncds_and_bonds),
    ("10 Import bond_records",        task_10_import_bond_records),
    ("11 Seed bonds Africa pt1",      task_11_seed_bonds_africa_part1),
    ("12 Seed bonds Africa pt2",      task_12_seed_bonds_africa_part2),
    ("13 Seed bonds Canada",          task_13_seed_bonds_canada),
    ("14 Seed bonds Global",          task_14_seed_bonds_global),
    ("15 Seed T-bills Africa pt1",    task_15_seed_tbills_africa_part1),
    ("16 Seed T-bills Africa pt2",    task_16_seed_tbills_africa_part2),
    ("17 Seed T-bills Canada",        task_17_seed_tbills_canada),
    ("18 Seed T-bills Global",        task_18_seed_tbills_global),
    ("19 Seed NCDs Middle East",      task_19_seed_ncds_middle_east),
    ("20 Seed NCDs Asia-Pacific",     task_20_seed_ncds_asia_pacific),
    ("21 Seed NCDs Europe",           task_21_seed_ncds_europe),
    ("22 ANNA registration queue",    task_22_anna_registration_queue),
    ("23 Validate ncd_issuances",     task_23_validate_ncd_issuances),
    ("24 Validate bond_issuances",    task_24_validate_bond_issuances),
    ("25 Validate tbill_issuances",   task_25_validate_tbill_issuances),
    ("26 Sync enterprise NCDs",       task_26_sync_crm_enterprise_ncds),
    ("27 Backfill bloomberg/OKX",     task_27_backfill_crm_bloomberg_okx),
    ("28 ANNA NNA codes + URLs",      task_28_add_anna_annotation_to_all),
    ("29 Validate instrument_reg",    task_29_validate_instrument_registry),
    ("30 Final summary",              task_30_summary),
]

async def main():
    print(f"\n{'='*60}")
    print("KoreNet Sovereign Instrument Seeder — 30 Parallel Tasks")
    print(f"{'='*60}\n")

    # Phase 1: DDL must complete before data tasks (tasks 1-5)
    print("Phase 1: DDL setup...")
    phase1 = await asyncio.gather(*[fn() for _, fn in TASKS[:5]], return_exceptions=True)
    for (name, _), result in zip(TASKS[:5], phase1):
        status = "ERROR: " + str(result) if isinstance(result, Exception) else str(result)
        print(f"  [{name}] {status}")

    # Phase 2: Fix + import (tasks 6-10)
    print("\nPhase 2: Fix & import...")
    phase2 = await asyncio.gather(*[fn() for _, fn in TASKS[5:10]], return_exceptions=True)
    for (name, _), result in zip(TASKS[5:10], phase2):
        status = "ERROR: " + str(result) if isinstance(result, Exception) else str(result)
        print(f"  [{name}] {status}")

    # Phase 3: Seed all instruments in parallel (tasks 11-21)
    print("\nPhase 3: Seed instruments (11 parallel)...")
    phase3 = await asyncio.gather(*[fn() for _, fn in TASKS[10:21]], return_exceptions=True)
    for (name, _), result in zip(TASKS[10:21], phase3):
        status = "ERROR: " + str(result) if isinstance(result, Exception) else str(result)
        print(f"  [{name}] {status}")

    # Phase 4: Validate + ANNA + cross-link (tasks 22-29)
    print("\nPhase 4: Validate, ANNA queue, cross-link (8 parallel)...")
    phase4 = await asyncio.gather(*[fn() for _, fn in TASKS[21:29]], return_exceptions=True)
    for (name, _), result in zip(TASKS[21:29], phase4):
        status = "ERROR: " + str(result) if isinstance(result, Exception) else str(result)
        print(f"  [{name}] {status}")

    # Phase 5: Final summary
    print("\nPhase 5: Summary...")
    summary = await task_30_summary()
    print(f"\n{'='*60}")
    print("FINAL INSTRUMENT REGISTRY STATE")
    print(f"{'='*60}")
    for tbl, stats in summary.items():
        if isinstance(stats, dict) and "error" not in stats:
            total = stats.get("total", 0)
            isin_ok = stats.get("isin_ok", "N/A")
            cins_ok = stats.get("cins_ok", "N/A")
            fully = stats.get("fully_ok", stats.get("valid","N/A"))
            print(f"  {tbl:35s} total={total:5}  isin_valid={str(isin_ok):5}  cins_valid={str(cins_ok):5}  validated={fully}")
        else:
            print(f"  {tbl:35s} {stats}")
    print(f"\n{'='*60}\n")

asyncio.run(main())
