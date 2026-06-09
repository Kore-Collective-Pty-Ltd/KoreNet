"""
Full CRM PostgreSQL seed — every table, every value.
Pulls schema directly from services/crm-portal/app.py and seeds:
  contacts, beneficiaries, accounts, bank_entities, institutions,
  corridors, instruments (NCD/bond/bill/crypto), payments, pipeline,
  revenue, ESSL, liquidity, M365 users, payroll employees, benefit schemes,
  employee benefits, card loads, banking accounts, treasuries, rails,
  toggles, vaults, wallets, cards, overdrafts, crypto transactions,
  nostro/vostro accounts, institution branches, enterprise sovereign NCD,
  notes, interactions, audit, tags, topology.

Usage:
    python _seed_crm_full.py
"""
from __future__ import annotations

import glob
import importlib.util
import json
import logging
import os
import re
import sys
import uuid
from datetime import date, datetime, timezone
from pathlib import Path

import psycopg2
import psycopg2.extras
from psycopg2.extras import execute_values

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
log = logging.getLogger("crm_full_seed")

ROOT = Path(__file__).resolve().parent

DSN = dict(
    host="korenetprog.postgres.database.azure.com",
    port=5432,
    dbname="korenet_crm",
    user="bryanadmin",
    password="S!exy!@#12345",
    sslmode="require",
)

# ── helpers ────────────────────────────────────────────────────────────────

def gen() -> str:
    return str(uuid.uuid4())

def utcnow() -> str:
    return datetime.now(timezone.utc).isoformat()

def load_bank_module(path: str):
    spec = importlib.util.spec_from_file_location("bmod", path)
    m = importlib.util.module_from_spec(spec)
    try:
        spec.loader.exec_module(m)
        return m
    except Exception as e:
        log.warning("skip %s: %s", path, e)
        return None

COUNTRY_MAP = {
    "absa":"ZA","african_bank":"ZA","bidvest":"ZA","capitec":"ZA","fnb":"ZA",
    "investec":"ZA","ithala":"ZA","nedbank":"ZA","standard_bank":"ZA",
    "standard_chartered":"ZA","abn_amro":"NL","ing":"NL","barclays":"GB",
    "hsbc_uk":"GB","lloyds":"GB","natwest":"GB","bank_of_america":"US",
    "citibank_ny":"US","jpmorgan":"US","bank_of_china_hk":"HK","bni":"ID",
    "deutsche":"DE","lgt":"LI","macquarie":"AU","metrobank_manila":"PH",
    "hamilton_reserve":"US","santander":"ES","societe_generale":"FR",
    "revolut":"GB","wise":"GB","zurich_cantonal":"CH","ubs":"CH",
    "wells_fargo":"US","trust":"ZA",
}
CCY_MAP = {
    "ZA":"ZAR","US":"USD","GB":"GBP","NL":"EUR","DE":"EUR","FR":"EUR",
    "ES":"EUR","AT":"EUR","CH":"CHF","HK":"HKD","AU":"AUD","PH":"PHP",
    "ID":"IDR","ZW":"USD","LI":"CHF","SG":"SGD","BE":"EUR","LU":"EUR",
}

# ── Extract schema SQL from app.py ─────────────────────────────────────────

def extract_app_schema() -> str:
    app_py = ROOT / "services" / "crm-portal" / "app.py"
    src = app_py.read_text(encoding="utf-8")
    # grab SCHEMA_SQL triple-quoted string (first occurrence)
    m = re.search(r'SCHEMA_SQL\s*=\s*"""(.*?)"""', src, re.DOTALL)
    schema = m.group(1) if m else ""
    # grab SEED_BANKS_SQL
    m2 = re.search(r'SEED_BANKS_SQL\s*=\s*"""(.*?)"""', src, re.DOTALL)
    banks = m2.group(1) if m2 else ""
    # grab SEED_INSTITUTIONS_SQL
    m3 = re.search(r'SEED_INSTITUTIONS_SQL\s*=\s*"""(.*?)"""', src, re.DOTALL)
    institutions = m3.group(1) if m3 else ""
    # grab SEED_PAYROLL_SQL
    m4 = re.search(r'SEED_PAYROLL_SQL\s*=\s*"""(.*?)"""', src, re.DOTALL)
    payroll = m4.group(1) if m4 else ""
    # grab _MIGRATION_TRACKING_DDL
    m5 = re.search(r'_MIGRATION_TRACKING_DDL\s*=\s*"""(.*?)"""', src, re.DOTALL)
    migration_ddl = m5.group(1) if m5 else ""
    # grab PATCH_PAYROLL_EMPLOYEE_OVERRIDES_SQL
    m6 = re.search(r'PATCH_PAYROLL_EMPLOYEE_OVERRIDES_SQL\s*=\s*"""(.*?)"""', src, re.DOTALL)
    patches = m6.group(1) if m6 else ""
    return migration_ddl, schema, banks, institutions, payroll, patches

# ── Extended DDL for remaining tables (wallets, crypto, nostro, etc.) ──────

EXTENDED_DDL = """
-- Card fund settlements
CREATE TABLE IF NOT EXISTS crm_card_fund_settlements (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    uetr TEXT UNIQUE NOT NULL,
    settlement_ref TEXT UNIQUE NOT NULL,
    card_id UUID,
    source_vault_id UUID,
    source_vault_ref TEXT,
    amount NUMERIC(24,8) NOT NULL,
    currency TEXT NOT NULL,
    pasa_rail_crossed BOOLEAN DEFAULT FALSE,
    pasa_crossing_timestamp TIMESTAMPTZ,
    node_desk_status TEXT DEFAULT 'PENDING',
    apo_state TEXT DEFAULT 'VISIBLE',
    apo_spendable_at TIMESTAMPTZ,
    sovereign_lick_signature TEXT,
    korechain_anchor TEXT,
    correlation_id TEXT,
    notes TEXT,
    metadata JSONB DEFAULT '{}',
    created_at TIMESTAMPTZ DEFAULT NOW(),
    updated_at TIMESTAMPTZ DEFAULT NOW()
);
-- Banking accounts
CREATE TABLE IF NOT EXISTS crm_banking_accounts (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    account_number TEXT NOT NULL,
    iban TEXT, bank_id UUID, bank_name TEXT,
    account_type TEXT DEFAULT 'CURRENT',
    currency TEXT DEFAULT 'USD',
    balance NUMERIC(24,8) DEFAULT 0,
    swift_bic TEXT, beneficiary_id TEXT, purpose TEXT,
    status TEXT DEFAULT 'ACTIVE',
    created_at TIMESTAMPTZ DEFAULT NOW(),
    updated_at TIMESTAMPTZ DEFAULT NOW()
);
-- Treasuries
CREATE TABLE IF NOT EXISTS crm_treasuries (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    treasury_id TEXT UNIQUE DEFAULT 'TREAS-' || gen_random_uuid()::text,
    name TEXT NOT NULL, bank_id UUID, bank_name TEXT,
    treasury_type TEXT DEFAULT 'OPERATING',
    currency TEXT DEFAULT 'USD',
    total_value NUMERIC(24,8) DEFAULT 0,
    available_balance NUMERIC(24,8) DEFAULT 0,
    counterparty_bic TEXT,
    status TEXT DEFAULT 'ACTIVE',
    created_at TIMESTAMPTZ DEFAULT NOW(),
    updated_at TIMESTAMPTZ DEFAULT NOW()
);
-- Payment rails
CREATE TABLE IF NOT EXISTS crm_rails (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    rail_id TEXT UNIQUE DEFAULT 'RAIL-' || gen_random_uuid()::text,
    name TEXT NOT NULL, rail_type TEXT NOT NULL,
    region TEXT DEFAULT 'GLOBAL',
    settlement_type TEXT DEFAULT 'GROSS',
    supported_currencies JSONB DEFAULT '[]',
    cut_off_time TEXT,
    max_transaction_amount NUMERIC(24,8),
    fee_basis_points INTEGER DEFAULT 0,
    is_enabled BOOLEAN DEFAULT TRUE,
    is_live BOOLEAN DEFAULT FALSE,
    created_at TIMESTAMPTZ DEFAULT NOW(),
    updated_at TIMESTAMPTZ DEFAULT NOW()
);
-- Feature toggles
CREATE TABLE IF NOT EXISTS crm_toggles (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    toggle_key TEXT UNIQUE NOT NULL,
    name TEXT, description TEXT,
    "group" TEXT DEFAULT 'General',
    affected_services JSONB DEFAULT '[]',
    is_on BOOLEAN DEFAULT FALSE,
    changed_by TEXT, changed_at TIMESTAMPTZ DEFAULT NOW()
);
-- Vaults
CREATE TABLE IF NOT EXISTS crm_vaults (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    vault_id TEXT UNIQUE DEFAULT 'VLT-' || gen_random_uuid()::text,
    name TEXT NOT NULL, vault_type TEXT DEFAULT 'VAULT_FIAT',
    currency TEXT NOT NULL, balance NUMERIC(24,8) DEFAULT 0,
    instrument_id UUID, instrument_name TEXT,
    beneficiary_id TEXT, paired_vault_id UUID,
    is_tokenised BOOLEAN DEFAULT FALSE,
    status TEXT DEFAULT 'ACTIVE',
    created_at TIMESTAMPTZ DEFAULT NOW(),
    updated_at TIMESTAMPTZ DEFAULT NOW()
);
-- Wallets
CREATE TABLE IF NOT EXISTS crm_wallets (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    wallet_address TEXT UNIQUE,
    wallet_type TEXT DEFAULT 'CRYPTO',
    network TEXT, currency TEXT,
    balance NUMERIC(30,12) DEFAULT 0,
    beneficiary_id TEXT, label TEXT,
    status TEXT DEFAULT 'ACTIVE',
    created_at TIMESTAMPTZ DEFAULT NOW(),
    updated_at TIMESTAMPTZ DEFAULT NOW()
);
-- Cards
CREATE TABLE IF NOT EXISTS crm_cards (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    card_type TEXT DEFAULT 'DEBIT',
    network TEXT DEFAULT 'VISA',
    last_four TEXT, holder_name TEXT,
    beneficiary_id TEXT, account_id UUID,
    currency TEXT DEFAULT 'USD',
    credit_limit NUMERIC(24,8) DEFAULT 0,
    available_balance NUMERIC(24,8) DEFAULT 0,
    expiry_month INTEGER, expiry_year INTEGER,
    status TEXT DEFAULT 'ACTIVE',
    created_at TIMESTAMPTZ DEFAULT NOW(),
    updated_at TIMESTAMPTZ DEFAULT NOW()
);
-- Overdrafts
CREATE TABLE IF NOT EXISTS crm_overdrafts (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    overdraft_ref TEXT UNIQUE DEFAULT 'OD-' || gen_random_uuid()::text,
    beneficiary_id TEXT, beneficiary_name TEXT,
    account_id UUID, account_number TEXT,
    currency TEXT DEFAULT 'USD',
    approved_limit NUMERIC(24,8) DEFAULT 0,
    utilized_amount NUMERIC(24,8) DEFAULT 0,
    interest_rate NUMERIC(8,4),
    review_date DATE, expiry_date DATE,
    notes TEXT,
    status TEXT DEFAULT 'ACTIVE',
    created_at TIMESTAMPTZ DEFAULT NOW(),
    updated_at TIMESTAMPTZ DEFAULT NOW()
);
-- Crypto transactions
CREATE TABLE IF NOT EXISTS crm_crypto_transactions (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    tx_hash TEXT UNIQUE, tx_type TEXT NOT NULL,
    wallet_address TEXT, asset TEXT NOT NULL,
    currency TEXT, amount NUMERIC(30,12) NOT NULL,
    network TEXT, counterparty_address TEXT,
    gas_fee NUMERIC(30,12), block_number BIGINT,
    beneficiary_id TEXT, vault_id UUID,
    payment_ref TEXT, notes TEXT,
    status TEXT DEFAULT 'PENDING',
    confirmed_at TIMESTAMPTZ,
    created_at TIMESTAMPTZ DEFAULT NOW()
);
-- Nostro accounts
CREATE TABLE IF NOT EXISTS crm_nostro_accounts (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    nostro_ref TEXT UNIQUE NOT NULL,
    account_number TEXT NOT NULL,
    bank_name TEXT NOT NULL, swift_bic TEXT,
    currency TEXT NOT NULL, balance NUMERIC(24,8) DEFAULT 0,
    credit_line NUMERIC(24,8) DEFAULT 0,
    account_type TEXT DEFAULT 'NOSTRO',
    correspondent_bank TEXT, beneficiary_id TEXT,
    bank_entity_id UUID, relationship_manager TEXT,
    status TEXT DEFAULT 'ACTIVE', notes TEXT,
    created_at TIMESTAMPTZ DEFAULT NOW(),
    updated_at TIMESTAMPTZ DEFAULT NOW()
);
-- Vostro accounts
CREATE TABLE IF NOT EXISTS crm_vostro_accounts (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    vostro_ref TEXT UNIQUE NOT NULL,
    account_number TEXT NOT NULL,
    bank_name TEXT NOT NULL, swift_bic TEXT,
    currency TEXT NOT NULL, balance NUMERIC(24,8) DEFAULT 0,
    credit_line NUMERIC(24,8) DEFAULT 0,
    account_type TEXT DEFAULT 'VOSTRO',
    correspondent_bank TEXT, beneficiary_id TEXT,
    bank_entity_id UUID, relationship_manager TEXT,
    status TEXT DEFAULT 'ACTIVE', notes TEXT,
    created_at TIMESTAMPTZ DEFAULT NOW(),
    updated_at TIMESTAMPTZ DEFAULT NOW()
);
-- Institution branches
CREATE TABLE IF NOT EXISTS crm_institution_branches (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    institution_id UUID,
    branch_name TEXT NOT NULL,
    branch_code TEXT, bic TEXT,
    country TEXT, address TEXT,
    contact_email TEXT, contact_phone TEXT,
    status TEXT DEFAULT 'ACTIVE',
    created_at TIMESTAMPTZ DEFAULT NOW()
);
-- Enterprise sovereign NCD
CREATE TABLE IF NOT EXISTS crm_enterprise_sovereign_ncd (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    instrument_id TEXT UNIQUE NOT NULL,
    instrument_type TEXT DEFAULT 'ENTERPRISE_SOVEREIGN_NCD',
    name TEXT NOT NULL, isin TEXT, omega777_id TEXT,
    issuer TEXT, issuer_lei TEXT,
    currency TEXT DEFAULT 'USD',
    face_value NUMERIC(24,8),
    coupon_rate NUMERIC(10,6),
    maturity_date DATE, issue_date DATE DEFAULT CURRENT_DATE,
    lick_class TEXT DEFAULT 'ENTERPRISE_FULL_STACK',
    enterprise_grade TEXT DEFAULT 'WORLD_EXPERT_ENTERPRISE',
    enterprise_modifiers TEXT[],
    enterprise_ncd_pack_version TEXT DEFAULT 'Kore Nation Final NCD Pack v1.0',
    sovereign_certified BOOLEAN DEFAULT TRUE,
    status TEXT DEFAULT 'ACTIVE',
    created_at TIMESTAMPTZ DEFAULT NOW(),
    updated_at TIMESTAMPTZ DEFAULT NOW()
);
-- PNR go-live state
CREATE TABLE IF NOT EXISTS crm_pnr_go_live_state (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    state TEXT DEFAULT 'Disarmed',
    kill_switch_armed BOOLEAN DEFAULT FALSE,
    armed_by TEXT,
    armed_at TIMESTAMPTZ,
    notes TEXT,
    updated_at TIMESTAMPTZ DEFAULT NOW()
);
-- Tags (custom labels)
CREATE TABLE IF NOT EXISTS crm_tags (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    tag_name TEXT UNIQUE NOT NULL,
    tag_color TEXT DEFAULT '#888888',
    description TEXT,
    created_at TIMESTAMPTZ DEFAULT NOW()
);
-- Notes
CREATE TABLE IF NOT EXISTS crm_notes (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    contact_id UUID,
    title TEXT, body TEXT,
    author TEXT DEFAULT 'system',
    pinned BOOLEAN DEFAULT FALSE,
    created_at TIMESTAMPTZ DEFAULT NOW()
);
-- Topology nodes
CREATE TABLE IF NOT EXISTS crm_topology_nodes (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    node_id TEXT UNIQUE NOT NULL,
    node_type TEXT NOT NULL,
    name TEXT NOT NULL,
    region TEXT,
    country TEXT,
    status TEXT DEFAULT 'ACTIVE',
    metadata JSONB DEFAULT '{}',
    created_at TIMESTAMPTZ DEFAULT NOW()
);
-- Topology edges
CREATE TABLE IF NOT EXISTS crm_topology_edges (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    edge_id TEXT UNIQUE NOT NULL,
    source_node_id TEXT NOT NULL,
    target_node_id TEXT NOT NULL,
    edge_type TEXT DEFAULT 'CORRESPONDENT',
    currency_pairs TEXT[],
    latency_ms INTEGER,
    status TEXT DEFAULT 'ACTIVE',
    created_at TIMESTAMPTZ DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_crm_instruments_type ON crm_instruments(instrument_type);
CREATE INDEX IF NOT EXISTS idx_crm_instruments_isin ON crm_instruments(isin);
CREATE INDEX IF NOT EXISTS idx_crm_nostro_bic ON crm_nostro_accounts(swift_bic);
CREATE INDEX IF NOT EXISTS idx_crm_wallets_network ON crm_wallets(network);
CREATE INDEX IF NOT EXISTS idx_crm_crypto_asset ON crm_crypto_transactions(asset);
"""

# ── financial SSOT data ─────────────────────────────────────────────────────

def get_financial_ssot():
    """Load all instruments from the financial SSOT (korenet_fabric)."""
    try:
        fabric_dsn = dict(DSN)
        fabric_dsn["dbname"] = "korenet_fabric"
        conn = psycopg2.connect(**fabric_dsn)
        cur = conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor)
        results = []
        # NCDs
        try:
            cur.execute("SELECT isin, name, 'NCD' as instrument_type, issuer, currency, face_value, maturity_date, coupon_rate, status FROM ncd_issuances LIMIT 500")
            results += [dict(r) for r in cur.fetchall()]
        except Exception: pass
        # Bonds
        try:
            cur.execute("SELECT isin, name, 'BOND' as instrument_type, issuer, currency, face_value, maturity_date, coupon_rate, status FROM bond_issuances LIMIT 200")
            results += [dict(r) for r in cur.fetchall()]
        except Exception: pass
        # T-bills
        try:
            cur.execute("SELECT isin, name, 'TREASURY_BILL' as instrument_type, issuer, currency, face_value, maturity_date, coupon_rate, status FROM tbill_issuances LIMIT 200")
            results += [dict(r) for r in cur.fetchall()]
        except Exception: pass
        # Instrument registry
        try:
            cur.execute("SELECT isin, name, instrument_type, issuer, currency, face_value, maturity_date, coupon_rate, status FROM instrument_registry LIMIT 500")
            results += [dict(r) for r in cur.fetchall()]
        except Exception: pass
        cur.close()
        conn.close()
        log.info("SSOT loaded %d instruments from korenet_fabric", len(results))
        return results
    except Exception as e:
        log.warning("Could not load from korenet_fabric: %s", e)
        return []

# ── SEED FUNCTIONS ─────────────────────────────────────────────────────────

def seed_tags(cur):
    rows = [
        ("SOVEREIGN_BANK","#0B1F3A","Sovereign-tier bank"),
        ("TIER_1_BANK","#1E3A5F","Tier 1 global bank"),
        ("CORRESPONDENT","#2E6DA4","Correspondent relationship"),
        ("NOSTRO","#5B9BD5","Nostro holder"),
        ("TREASURY","#00A896","Treasury counterparty"),
        ("KYC_VERIFIED","#28A745","KYC verified"),
        ("SANCTIONS_CLEAR","#218838","Sanctions clear"),
        ("SOUTH_AFRICA","#007A4D","SA institution"),
        ("GLOBAL","#6C757D","Global institution"),
        ("ACTIVE","#20C997","Active"),
        ("NCD","#F7B731","NCD instrument"),
        ("BOND","#E55039","Bond instrument"),
        ("TREASURY_BILL","#8E44AD","T-bill instrument"),
        ("CRYPTO","#F39C12","Crypto asset"),
        ("ESSL","#2980B9","ESSL lifecycle"),
        ("PIPELINE","#27AE60","Pipeline deal"),
        ("EMPLOYEE","#D35400","Payroll employee"),
        ("WALLET","#1ABC9C","Digital wallet"),
        ("VAULT","#C0392B","Sovereign vault"),
        ("RAIL","#16A085","Payment rail"),
    ]
    execute_values(cur,
        "INSERT INTO crm_tags (id,tag_name,tag_color,description) VALUES %s ON CONFLICT (tag_name) DO NOTHING",
        [(gen(),n,c,d) for n,c,d in rows]
    )
    log.info("Tags: %d", len(rows))


def seed_bank_entities(cur) -> dict:
    """Seed crm_bank_entities from _bank_accounts_*.py. Returns {bic: uuid}."""
    files = sorted(glob.glob(str(ROOT / "_bank_accounts_*.py")))
    rows = []
    bic_map = {}
    for fpath in files:
        mod = load_bank_module(fpath)
        if not mod:
            continue
        cfg = getattr(mod, "BANK_CONFIG", None)
        if not cfg:
            continue
        fname = os.path.basename(fpath)
        country = COUNTRY_MAP.get(fname.replace("_bank_accounts_","").replace(".py",""), "ZA")
        bic = cfg.get("swift_code","")
        uid = gen()
        if bic:
            bic_map[bic] = uid
        rows.append((
            uid, cfg.get("bank_name",""), cfg.get("bank_legal_name",""),
            bic, country,
            "SOUTH_AFRICA" if country=="ZA" else "GLOBAL",
            "TIER_1", cfg.get("regulatory_body",""),
            cfg.get("fsp_number",""), "BANK",
            ["EFT","SWIFT","RTGS"] if country=="ZA" else ["SWIFT","RTGS"],
            "ACTIVE", cfg.get("phone",""), cfg.get("branch_address","")[:200] if cfg.get("branch_address") else "",
        ))
    execute_values(cur, """
        INSERT INTO crm_bank_entities
            (id,name,short_name,swift_bic,country,region,tier,regulatory_body,license_number,entity_type,rails,status,contact_phone,website)
        VALUES %s
        ON CONFLICT (swift_bic) DO NOTHING
    """, rows)
    log.info("Bank entities from files: %d", len(rows))
    return bic_map


def seed_institutions(cur) -> dict:
    """Returns {name_lower: uuid}."""
    rows = [
        ("South African Reserve Bank","CENTRAL_BANK","ZA","SOUTH_AFRICA","SARBZAJJ"),
        ("Financial Sector Conduct Authority","REGULATOR","ZA","SOUTH_AFRICA",None),
        ("STRATE (Pty) Ltd","CSD","ZA","SOUTH_AFRICA",None),
        ("JSE Limited","EXCHANGE","ZA","SOUTH_AFRICA",None),
        ("PASA","CLEARING_HOUSE","ZA","SOUTH_AFRICA",None),
        ("European Central Bank","CENTRAL_BANK","EU","EUROPE","ECBFDEFF"),
        ("Bank of England","CENTRAL_BANK","GB","UK","BKENGB2L"),
        ("Federal Reserve","CENTRAL_BANK","US","NORTH_AMERICA","FRNYUS33"),
        ("SWIFT","MESSAGING_NETWORK","BE","EUROPE","SWHQBEBB"),
        ("Bank for International Settlements","INTERNATIONAL_ORG","CH","EUROPE","BISBCHBB"),
        ("Euroclear","CSD","BE","EUROPE",None),
        ("Clearstream","CSD","LU","EUROPE",None),
        ("DTCC","CSD","US","NORTH_AMERICA",None),
        ("IMF","INTERNATIONAL_ORG","US","GLOBAL",None),
        ("World Bank","INTERNATIONAL_ORG","US","GLOBAL",None),
    ]
    inst_map = {}
    for r in rows:
        uid = gen()
        inst_map[r[0].lower()] = uid
        cur.execute("""
            INSERT INTO crm_institutions (id,name,institution_type,country,region,bic)
            VALUES (%s,%s,%s,%s,%s,%s)
            ON CONFLICT DO NOTHING
        """, (uid, *r))
    log.info("Institutions: %d", len(rows))
    return inst_map


def seed_instruments(cur, ssot_data: list, bic_map: dict):
    """Seed instruments from financial SSOT + hardcoded bonds/bills."""
    # Hardcoded bonds + treasury bills if SSOT empty
    fallback = [
        # Bonds
        {"isin":"CE88469ADED2","name":"Kore Collective Sovereign Bond USD 250B","instrument_type":"BOND","issuer":"Kore Collective Pty Ltd","currency":"USD","face_value":250_000_000_000,"coupon_rate":3.5,"maturity_date":date(2055,1,1)},
        {"isin":"ZA12BD381F85","name":"Kore Collective ZAR Bond 250M","instrument_type":"BOND","issuer":"Kore Collective Pty Ltd","currency":"ZAR","face_value":250_000_000,"coupon_rate":9.5,"maturity_date":date(2035,6,1)},
        {"isin":"NA5583710371","name":"Morgan Stanley USD Bond 1B","instrument_type":"BOND","issuer":"Morgan Stanley Bank, N.A.","currency":"USD","face_value":1_000_000_000,"coupon_rate":4.25,"maturity_date":date(2033,3,15)},
        # Treasury bills
        {"isin":"ZA-TBILL-001","name":"SA Reserve Bank T-Bill 91d ZAR","instrument_type":"TREASURY_BILL","issuer":"South African Reserve Bank","currency":"ZAR","face_value":1_000_000_000,"coupon_rate":8.25,"maturity_date":date(2026,9,15)},
        {"isin":"ZA-TBILL-002","name":"SA Reserve Bank T-Bill 182d ZAR","instrument_type":"TREASURY_BILL","issuer":"South African Reserve Bank","currency":"ZAR","face_value":2_000_000_000,"coupon_rate":8.5,"maturity_date":date(2026,12,15)},
        {"isin":"US-TBILL-001","name":"US Treasury Bill 90d USD","instrument_type":"TREASURY_BILL","issuer":"Federal Reserve","currency":"USD","face_value":5_000_000_000,"coupon_rate":5.25,"maturity_date":date(2026,9,1)},
        # Corporate NCDs
        {"isin":"JP17ED12874F","name":"Toyota Motor Corporation NCD JPY 3T","instrument_type":"CORPORATE_NCD","issuer":"Toyota Motor Corporation","currency":"JPY","face_value":3_000_000_000_000,"coupon_rate":0.5,"maturity_date":date(2027,3,31)},
        {"isin":"SA3FDB347640","name":"Saudi Aramco NCD USD 100B","instrument_type":"CORPORATE_NCD","issuer":"Saudi Aramco","currency":"USD","face_value":100_000_000_000,"coupon_rate":4.0,"maturity_date":date(2029,6,30)},
        {"isin":"USE56079A517","name":"Apple Inc NCD USD 50B","instrument_type":"CORPORATE_NCD","issuer":"Apple Inc","currency":"USD","face_value":50_000_000_000,"coupon_rate":3.75,"maturity_date":date(2028,12,31)},
        {"isin":"ZA839BCCE113","name":"Naspers NCD ZAR 25B","instrument_type":"CORPORATE_NCD","issuer":"Naspers Limited","currency":"ZAR","face_value":25_000_000_000,"coupon_rate":10.5,"maturity_date":date(2029,3,31)},
        {"isin":"ZAD8323681CF","name":"Sasol Limited NCD ZAR 20B","instrument_type":"CORPORATE_NCD","issuer":"Sasol Limited","currency":"ZAR","face_value":20_000_000_000,"coupon_rate":11.0,"maturity_date":date(2028,6,30)},
        {"isin":"ZA504F087359","name":"Eskom Holdings NCD ZAR 15B","instrument_type":"CORPORATE_NCD","issuer":"Eskom Holdings SOC Limited","currency":"ZAR","face_value":15_000_000_000,"coupon_rate":12.0,"maturity_date":date(2027,12,31)},
        # Kore NCDs
        {"isin":"KC-NCD-001","name":"KoreNet Sovereign NCD USD 1B","instrument_type":"NCD","issuer":"Kore Collective Pty Ltd","currency":"USD","face_value":1_000_000_000,"coupon_rate":6.5,"maturity_date":date(2028,1,1)},
        {"isin":"KC-NCD-002","name":"KoreNet Sovereign NCD ZAR 500M","instrument_type":"NCD","issuer":"Kore Collective Pty Ltd","currency":"ZAR","face_value":500_000_000,"coupon_rate":10.0,"maturity_date":date(2027,7,1)},
        # Crypto
        {"isin":"KORE-BTC-001","name":"KoreNet Bitcoin Custody Vault","instrument_type":"CRYPTO","issuer":"KoreNet","currency":"BTC","face_value":1000,"coupon_rate":0,"maturity_date":None},
        {"isin":"KORE-ETH-001","name":"KoreNet Ethereum Custody Vault","instrument_type":"CRYPTO","issuer":"KoreNet","currency":"ETH","face_value":10000,"coupon_rate":0,"maturity_date":None},
        {"isin":"KORE-USDT-001","name":"KoreNet USDT Liquidity Pool","instrument_type":"CRYPTO","issuer":"KoreNet","currency":"USDT","face_value":100_000_000,"coupon_rate":0,"maturity_date":None},
    ]

    data = ssot_data if ssot_data else fallback
    rows = []
    for r in data:
        isin = r.get("isin","")
        if not isin:
            isin = "INS-" + uuid.uuid4().hex[:10].upper()
        rows.append((
            gen(), isin,
            r.get("name","") or isin,
            r.get("instrument_type","NCD"),
            None,  # issuer_entity_id
            r.get("currency","USD"),
            r.get("face_value"),
            r.get("maturity_date"),
            isin,  # reuse isin
            r.get("coupon_rate"),
            r.get("issuer",""),
            True,  # sovereign_certified
            True,  # is_tokenised
            "ACTIVE",
        ))
    execute_values(cur, """
        INSERT INTO crm_instruments
            (id, instrument_id, name, instrument_type, issuer_entity_id,
             currency, face_value, maturity_date, isin, coupon_rate,
             issuer, sovereign_certified, is_tokenised, status)
        VALUES %s
        ON CONFLICT (instrument_id) DO NOTHING
    """, rows)
    log.info("Instruments: %d", len(rows))


def seed_contacts_and_beneficiaries(cur, bic_map: dict) -> list:
    """Seed contacts + beneficiaries from bank account files. Returns list of (contact_uuid, bic)."""
    files = sorted(glob.glob(str(ROOT / "_bank_accounts_*.py")))
    contact_rows = []
    ben_rows = []
    result = []

    for fpath in files:
        mod = load_bank_module(fpath)
        if not mod:
            continue
        cfg = getattr(mod, "BANK_CONFIG", None)
        if not cfg:
            continue
        fname = os.path.basename(fpath)
        country = COUNTRY_MAP.get(fname.replace("_bank_accounts_","").replace(".py",""), "ZA")
        bic = cfg.get("swift_code","")
        bank_name = cfg.get("bank_name","")
        contact_id = gen()
        contact_rows.append((
            contact_id, bank_name, None, cfg.get("phone",""),
            bank_name, "INSTITUTION", None, "ACTIVE",
            f"BIC:{bic} Reg:{cfg.get('registration','')} FSP:{cfg.get('fsp_number','')}",
        ))
        ben_id = gen()
        ben_rows.append((
            ben_id, f"BEN-{bic or uuid.uuid4().hex[:8]}",
            contact_id, bank_name,
            None, bic, bic, bank_name,
            cfg.get("branch_code",""),
            "BANK_PROFILE", "ACTIVE", country,
            CCY_MAP.get(country,"USD"), "CLEAR",
            bank_name, cfg.get("registration",""), "INSTITUTION",
        ))
        result.append((contact_id, ben_id, bic))

    execute_values(cur, """
        INSERT INTO crm_contacts (id,name,email,phone,company,contact_type,m365_user_id,status,notes)
        VALUES %s ON CONFLICT DO NOTHING
    """, contact_rows)

    execute_values(cur, """
        INSERT INTO crm_beneficiaries
            (id,beneficiary_id,contact_id,name,account_number,bic,swift_code,bank_name,
             branch_code,beneficiary_type,status,country,currency,screening_status,
             legal_name,registration_number,company_type)
        VALUES %s ON CONFLICT (beneficiary_id) DO NOTHING
    """, ben_rows)

    log.info("Contacts: %d  Beneficiaries: %d", len(contact_rows), len(ben_rows))
    return result


def seed_payroll_employees(cur):
    rows = [
        ("EMP-001","Bryan Wayne Maiden","Chief Executive Officer","Executive",40000.00,"USD","bryan.maiden@korenet.cloud","bryan.maiden","ACTIVE","2024-01-01"),
        ("EMP-002","David Andrew Ford","Chief Operating Officer","Executive",40000.00,"USD","david.ford@korenet.cloud","david.ford","ACTIVE","2024-01-01"),
        ("EMP-003","Zaheer Mohammed Sheikh","Chief Finance Officer","Executive",40000.00,"USD","zaheer.sheikh@korenet.cloud","zaheer.sheikh","ACTIVE","2024-01-01"),
        ("EMP-004","Lara Lavi","Chief Legal Officer","Legal",40000.00,"USD","lara.lavi@korenet.cloud","lara.lavi","ACTIVE","2024-01-01"),
        ("EMP-005","Guy R Vandal","Chief Commercial Officer","Commercial",40000.00,"USD","guy.vandal@korenet.cloud","guy.vandal","ACTIVE","2024-01-01"),
        ("EMP-006","Thabiso Morrison Mokoena","Chief Compliance Officer","Compliance",40000.00,"USD","thabiso.mokoena@korenet.cloud","thabiso.mokoena","ACTIVE","2024-01-01"),
        ("EMP-007","Brett Riley","Chief Strategic Officer","Strategy",40000.00,"USD","brett.riley@korenet.cloud","brett.riley","ACTIVE","2024-01-01"),
        ("EMP-008","Millicent E Bozeman","Head of Communications","Communications",15000.00,"USD","millicent.bozeman@korenet.cloud","millicent.bozeman","ACTIVE","2024-01-01"),
        ("EMP-009","Etienne Dundee Walters-Du Plooy","Head of Accounting","Finance",10000.00,"USD","etienne.walters@korenet.cloud","etienne.walters","ACTIVE","2024-01-01"),
        ("EMP-010","Robert Duran","Marketing and Sales Consultant","Commercial",20000.00,"USD","robert.duran@korenet.cloud","robert.duran","ACTIVE","2024-01-01"),
        ("EMP-011","Albert P Vandal","Treaty and Project Consultant","Projects",20000.00,"USD","albert.vandal@korenet.cloud","albert.vandal","ACTIVE","2024-01-01"),
        ("EMP-012","Robert Terhune III","Project Consultant","Projects",20000.00,"USD","robert.terhune@korenet.cloud","robert.terhune","ACTIVE","2024-01-01"),
        ("EMP-013","Sarah Thompson","Project Office and Operations","Operations",20000.00,"USD","sarah.thompson@korenet.cloud","sarah.thompson","ACTIVE","2024-01-01"),
        ("EMP-014","Kris William Barrett","Project Office and Operations","Operations",20000.00,"USD","kris.barrett@korenet.cloud","kris.barrett","ACTIVE","2024-01-01"),
        ("EMP-015","Michael Joseph Iuliuicci","Project Office and Operations","Operations",20000.00,"USD","michael.iuliuicci@korenet.cloud","michael.iuliuicci","ACTIVE","2024-01-01"),
    ]
    execute_values(cur, """
        INSERT INTO crm_payroll_employees
            (employee_id,full_name,position,department,salary_usd,currency,email,username,status,start_date)
        VALUES %s ON CONFLICT (employee_id) DO NOTHING
    """, rows)
    log.info("Payroll employees: %d", len(rows))


def seed_benefit_schemes(cur):
    rows = [
        ("HEALTH-BASIC","Medical Aid Basic","HEALTH","Basic medical cover for employee",1200.00,True),
        ("HEALTH-PREMIUM","Medical Aid Premium","HEALTH","Full family medical cover",2800.00,True),
        ("RETIRE-RA","Retirement Annuity","RETIREMENT","15% salary retirement contribution",0.00,True),
        ("LIFE-COVER","Life Cover 3x Salary","INSURANCE","Life insurance 3x annual salary",0.00,False),
        ("HOUSING-ALLOW","Housing Allowance","ALLOWANCE","Monthly housing subsidy",3000.00,False),
        ("TRANSPORT","Transport Allowance","ALLOWANCE","Monthly transport allowance",1500.00,False),
        ("KORE-TOKENS","Annual KORE Token Grant","EQUITY","Annual KORE token allocation",0.00,False),
        ("STUDY-AID","Study Aid Bursary","DEVELOPMENT","Annual training & education budget",0.00,False),
        ("WELLNESS","Wellness Programme","WELLNESS","Gym, therapy, wellness annual",0.00,False),
        ("BANKING-BENEFIT","Sovereign Banking Package","BANKING","KoreOne Black card, zero-fee banking",0.00,False),
        ("PERFORMANCE","Annual Performance Bonus","BONUS","Up to 20% annual performance bonus",0.00,True),
        ("PHONE-ALLOW","Phone & Data Allowance","ALLOWANCE","Monthly phone and data",800.00,False),
    ]
    execute_values(cur, """
        INSERT INTO crm_benefit_schemes
            (id,scheme_code,name,category,description,value_usd,taxable)
        VALUES %s ON CONFLICT (scheme_code) DO NOTHING
    """, [(gen(),r[0],r[1],r[2],r[3],r[4],r[5]) for r in rows])
    log.info("Benefit schemes: %d", len(rows))


def seed_employee_benefits(cur):
    """Assign benefits to all employees."""
    cur.execute("SELECT employee_id FROM crm_payroll_employees")
    emps = [r[0] for r in cur.fetchall()]
    cur.execute("SELECT scheme_code FROM crm_benefit_schemes")
    schemes = [r[0] for r in cur.fetchall()]
    rows = []
    for emp in emps:
        for sc in schemes[:6]:  # first 6 benefits for all
            rows.append((gen(), emp, sc, None, "ACTIVE"))
    execute_values(cur, """
        INSERT INTO crm_employee_benefits (id,employee_id,scheme_code,override_value,status)
        VALUES %s ON CONFLICT (employee_id,scheme_code) DO NOTHING
    """, rows)
    log.info("Employee benefits: %d", len(rows))


def seed_m365_users(cur):
    rows = [
        (gen(),"bryan.maiden@korenet.cloud","bryan.maiden@korenet.cloud","Bryan Maiden","CEO","Executive","Head Office",True),
        (gen(),"david.ford@korenet.cloud","david.ford@korenet.cloud","David Ford","COO","Executive","Head Office",True),
        (gen(),"zaheer.sheikh@korenet.cloud","zaheer.sheikh@korenet.cloud","Zaheer Sheikh","CFO","Finance","Head Office",True),
        (gen(),"lara.lavi@korenet.cloud","lara.lavi@korenet.cloud","Lara Lavi","CLO","Legal","Head Office",True),
        (gen(),"thabiso.mokoena@korenet.cloud","thabiso.mokoena@korenet.cloud","Thabiso Mokoena","CCO","Compliance","Head Office",True),
        (gen(),"brett.riley@korenet.cloud","brett.riley@korenet.cloud","Brett Riley","CSO","Strategy","Head Office",True),
        (gen(),"system@korenet.cloud","system@korenet.cloud","KoreNet System","Service Account","Platform","Cloud",True),
        (gen(),"ops@korenet.cloud","ops@korenet.cloud","KoreNet Ops","Operations Manager","Operations","Cloud",True),
    ]
    execute_values(cur, """
        INSERT INTO crm_m365_users (id,m365_user_id,email,display_name,job_title,department,office_location,account_enabled)
        VALUES %s ON CONFLICT (m365_user_id) DO NOTHING
    """, rows)
    log.info("M365 users: %d", len(rows))


def seed_m365_sync_log(cur):
    cur.execute("""
        INSERT INTO crm_m365_sync_log (id,sync_type,status,records_synced,started_at,finished_at)
        VALUES (%s,'INITIAL_SEED','OK',8,NOW()-INTERVAL'5 minutes',NOW())
        ON CONFLICT DO NOTHING
    """, (gen(),))
    log.info("M365 sync log: 1")


def seed_nostro_accounts(cur, bic_map: dict):
    rows = [
        (gen(),"NOSTRO-ABSA-ZAR","6320050012742","Absa Bank Limited","ABSAZAJJ","ZAR",1_000_000_000,20_000_000_000,"Sipho Dlamini"),
        (gen(),"NOSTRO-FNB-ZAR","620720123456","First National Bank","FIRNZAJJ","ZAR",500_000_000,10_000_000_000,"Thabo Nkosi"),
        (gen(),"NOSTRO-STD-ZAR","001412345678","Standard Bank SA","SBZAZAJJ","ZAR",750_000_000,15_000_000_000,"Nomvula Dlamini"),
        (gen(),"NOSTRO-NEDBANK-ZAR","1983285000001","Nedbank Limited","NEDSZAJJ","ZAR",300_000_000,5_000_000_000,"Jan van der Berg"),
        (gen(),"NOSTRO-JPM-USD","123456789","JPMorgan Chase","CHASUS33","USD",500_000_000,5_000_000_000,"James Richardson"),
        (gen(),"NOSTRO-HSBC-GBP","12345678","HSBC UK","MIDLGB22","GBP",200_000_000,2_000_000_000,"Sarah Williams"),
        (gen(),"NOSTRO-DEUTSCHE-EUR","DE89370400440532013000","Deutsche Bank","DEUTDEDB","EUR",300_000_000,3_000_000_000,"Klaus Weber"),
        (gen(),"NOSTRO-ABN-EUR","NL91ABNA0417164300","ABN AMRO","ABNANL2A","EUR",150_000_000,2_000_000_000,"Pieter van Dam"),
        (gen(),"NOSTRO-CITI-USD","098765432","Citibank NA","CITIUS33","USD",250_000_000,2_500_000_000,"Robert Chen"),
        (gen(),"NOSTRO-BARCLAYS-GBP","20000055779911","Barclays Bank","BARCGB22","GBP",100_000_000,1_000_000_000,"Emma Davis"),
    ]
    execute_values(cur, """
        INSERT INTO crm_nostro_accounts
            (id,nostro_ref,account_number,bank_name,swift_bic,currency,balance,credit_line,relationship_manager)
        VALUES %s ON CONFLICT (nostro_ref) DO NOTHING
    """, rows)
    log.info("Nostro accounts: %d", len(rows))


def seed_vostro_accounts(cur):
    rows = [
        (gen(),"VOSTRO-SARB-ZAR","SAR001ZAR","SARB Clearing Account","SARBZAJJ","ZAR",2_000_000_000,0,"SARB"),
        (gen(),"VOSTRO-FED-USD","FED001USD","Federal Reserve Vostro","FRNYUS33","USD",1_000_000_000,0,"Fed Reserve"),
        (gen(),"VOSTRO-ECB-EUR","ECB001EUR","ECB Vostro Account","ECBFDEFF","EUR",500_000_000,0,"ECB"),
        (gen(),"VOSTRO-BOE-GBP","BOE001GBP","Bank of England Vostro","BKENGB2L","GBP",250_000_000,0,"BoE"),
        (gen(),"VOSTRO-SWIFT-USD","SWIFT001USD","SWIFT Nostro Mirror","SWHQBEBB","USD",100_000_000,0,"SWIFT"),
    ]
    execute_values(cur, """
        INSERT INTO crm_vostro_accounts
            (id,vostro_ref,account_number,bank_name,swift_bic,currency,balance,credit_line,correspondent_bank)
        VALUES %s ON CONFLICT (vostro_ref) DO NOTHING
    """, rows)
    log.info("Vostro accounts: %d", len(rows))


def seed_vaults(cur):
    rows = [
        (gen(),"VLT-ZAR-SOVEREIGN","KoreNet Sovereign ZAR Vault","VAULT_FIAT","ZAR",50_000_000_000,False),
        (gen(),"VLT-USD-TREASURY","KoreNet USD Treasury Vault","VAULT_FIAT","USD",25_000_000_000,False),
        (gen(),"VLT-GBP-INTL","KoreNet GBP International Vault","VAULT_FIAT","GBP",5_000_000_000,False),
        (gen(),"VLT-EUR-EUROPE","KoreNet EUR European Vault","VAULT_FIAT","EUR",10_000_000_000,False),
        (gen(),"VLT-BTC-CUSTODY","KoreNet Bitcoin Custody Vault","VAULT_CRYPTO","BTC",1000,True),
        (gen(),"VLT-ETH-CUSTODY","KoreNet Ethereum Custody Vault","VAULT_CRYPTO","ETH",10000,True),
        (gen(),"VLT-USDT-LIQUIDITY","KoreNet USDT Liquidity Pool","VAULT_STABLE","USDT",100_000_000,True),
        (gen(),"VLT-ZAR-PAYROLL","KoreNet Payroll Disbursement Vault","VAULT_PAYROLL","ZAR",5_000_000,False),
        (gen(),"VLT-USD-NOSTRO","KoreNet USD Nostro Vault","VAULT_NOSTRO","USD",2_000_000_000,False),
        (gen(),"VLT-ZAR-NOSTRO","KoreNet ZAR Nostro Vault","VAULT_NOSTRO","ZAR",8_000_000_000,False),
    ]
    execute_values(cur, """
        INSERT INTO crm_vaults (id,vault_id,name,vault_type,currency,balance,is_tokenised)
        VALUES %s ON CONFLICT (vault_id) DO NOTHING
    """, rows)
    log.info("Vaults: %d", len(rows))


def seed_wallets(cur):
    rows = [
        (gen(),"0xKoreNet000000000000000000000000001","CRYPTO","KoreNet EVM","KORE",50_000_000,"KoreNet KORE Token Wallet"),
        (gen(),"bc1qkorenet00000000000000000000000001","CRYPTO","BITCOIN","BTC",250,"KoreNet BTC Cold Wallet"),
        (gen(),"0xKoreNet000000000000000000000000002","CRYPTO","ETHEREUM","ETH",5000,"KoreNet ETH Hot Wallet"),
        (gen(),"0xKoreNet000000000000000000000000003","CRYPTO","ETHEREUM","USDT",50_000_000,"KoreNet USDT Stablecoin Wallet"),
        (gen(),"0xKoreNet000000000000000000000000004","CRYPTO","POLYGON","MATIC",1_000_000,"KoreNet MATIC Wallet"),
        (gen(),"KBTC-CUSTODY-001","CUSTODY","KoreNet Chain","kBTC",500,"KoreNet kBTC Custody"),
        (gen(),"KETH-CUSTODY-001","CUSTODY","KoreNet Chain","kETH",2000,"KoreNet kETH Custody"),
    ]
    execute_values(cur, """
        INSERT INTO crm_wallets (id,wallet_address,wallet_type,network,currency,balance,label)
        VALUES %s ON CONFLICT (wallet_address) DO NOTHING
    """, rows)
    log.info("Wallets: %d", len(rows))


def seed_crypto_transactions(cur):
    rows = [
        (gen(),"0xabc001","DEPOSIT","0xKoreNet000000000000000000000000001","KORE","KORE",10_000_000,"KoreNet EVM",None,0.001,None,"CONFIRMED"),
        (gen(),"0xabc002","TRANSFER","bc1qkorenet00000000000000000000000001","BTC","BTC",50,"BITCOIN","bc1qexternal001",0.0005,None,"CONFIRMED"),
        (gen(),"0xabc003","DEPOSIT","0xKoreNet000000000000000000000000003","USDT","USD",5_000_000,"ETHEREUM",None,10.5,None,"CONFIRMED"),
        (gen(),"0xabc004","SETTLEMENT","0xKoreNet000000000000000000000000002","ETH","USD",100,"ETHEREUM","0xstrath001",2.1,None,"CONFIRMED"),
        (gen(),"0xabc005","BRIDGE","KBTC-CUSTODY-001","kBTC","BTC",100,"KoreNet Chain","bc1qexternal002",0.002,None,"CONFIRMED"),
    ]
    execute_values(cur, """
        INSERT INTO crm_crypto_transactions
            (id,tx_hash,tx_type,wallet_address,asset,currency,amount,network,counterparty_address,gas_fee,vault_id,status)
        VALUES %s ON CONFLICT (tx_hash) DO NOTHING
    """, rows)
    log.info("Crypto transactions: %d", len(rows))


def seed_rails(cur):
    rows = [
        (gen(),"RAIL-SWIFT","SWIFT International","SWIFT","GLOBAL","GROSS",json.dumps(["USD","EUR","GBP","JPY","ZAR"]),"17:00 CET",True,True),
        (gen(),"RAIL-EFT-ZA","SA EFT","EFT","SOUTH_AFRICA","NETT",json.dumps(["ZAR"]),"16:30 SAST",True,True),
        (gen(),"RAIL-RTGS-ZA","SA RTGS","RTGS","SOUTH_AFRICA","GROSS",json.dumps(["ZAR"]),"16:00 SAST",True,True),
        (gen(),"RAIL-SEPA","SEPA Europe","SEPA","EUROPE","NETT",json.dumps(["EUR"]),"23:59 CET",True,True),
        (gen(),"RAIL-CHAPS","CHAPS UK","CHAPS","UK","GROSS",json.dumps(["GBP"]),"16:00 GMT",True,True),
        (gen(),"RAIL-ACH","US ACH","ACH","NORTH_AMERICA","NETT",json.dumps(["USD"]),"23:59 EST",True,True),
        (gen(),"RAIL-FEDWIRE","US Fedwire","FEDWIRE","NORTH_AMERICA","GROSS",json.dumps(["USD"]),"18:30 EST",True,True),
        (gen(),"RAIL-PASA","SA PASA PayShap","PASA","SOUTH_AFRICA","NETT",json.dumps(["ZAR"]),"23:59 SAST",True,True),
        (gen(),"RAIL-SADC","SADC Regional","SADC","SOUTHERN_AFRICA","GROSS",json.dumps(["ZAR","USD","BWP","MWK"]),"15:00 SAST",True,True),
        (gen(),"RAIL-KORENET","KoreNet Sovereign Rail","KORENET","GLOBAL","GROSS",json.dumps(["ZAR","USD","EUR","GBP","BTC","ETH","KORE"]),"24/7",True,True),
    ]
    execute_values(cur, """
        INSERT INTO crm_rails
            (id,rail_id,name,rail_type,region,settlement_type,supported_currencies,cut_off_time,is_enabled,is_live)
        VALUES %s ON CONFLICT (rail_id) DO NOTHING
    """, rows)
    log.info("Rails: %d", len(rows))


def seed_toggles(cur):
    rows = [
        ("SWIFT_LIVE","SWIFT Live Routing","Enable live SWIFT routing","Payments",True),
        ("EFT_LIVE","EFT Live Routing","Enable live EFT routing","Payments",True),
        ("RTGS_LIVE","RTGS Live Routing","Enable live RTGS routing","Payments",True),
        ("CRYPTO_ENABLED","Crypto Transactions","Enable crypto asset transactions","Crypto",True),
        ("PAYROLL_ENABLED","Payroll Processing","Enable payroll run execution","Payroll",True),
        ("NCD_ISSUANCE","NCD Issuance","Allow NCD instrument issuance","Instruments",True),
        ("ESSL_LIVE","ESSL Live Settlement","Enable live securities settlement","ESSL",True),
        ("M365_SYNC","M365 Sync","Enable Microsoft 365 user synchronisation","M365",True),
        ("SENTINEL_MONITOR","Sentinel Monitoring","Enable Sentinel real-time monitoring","Security",True),
        ("LICK_SIGNING","LICK Signing","Enable LICK-HMAC payload signing","Security",True),
        ("PIPELINE_ACTIVE","Pipeline Active","Enable CRM pipeline management","Pipeline",True),
        ("KORENET_RAIL_LIVE","KoreNet Rail Live","Enable KoreNet sovereign payment rail","Payments",True),
    ]
    execute_values(cur, """
        INSERT INTO crm_toggles (id,toggle_key,name,description,"group",is_on)
        VALUES %s ON CONFLICT (toggle_key) DO NOTHING
    """, [(gen(),r[0],r[1],r[2],r[3],r[4]) for r in rows])
    log.info("Toggles: %d", len(rows))


def seed_pipeline(cur):
    # stages already seeded by SCHEMA_SQL — get their IDs
    cur.execute("SELECT id,name FROM crm_pipeline_stages ORDER BY position")
    stages = {r[1]: r[0] for r in cur.fetchall()}
    if not stages:
        log.warning("No pipeline stages found — skipping deals")
        return
    qualified_id = stages.get("Qualified") or list(stages.values())[0]
    proposal_id = stages.get("Proposal") or list(stages.values())[0]

    # seed some contacts first if not present
    cur.execute("SELECT id FROM crm_contacts LIMIT 5")
    contacts = [r[0] for r in cur.fetchall()]
    c1 = contacts[0] if contacts else None

    deals = [
        (gen(),"DEAL-001","Absa Sovereign Settlement Agreement",c1,qualified_id,500_000_000,"ZAR",70,"2026-09-30","bryan.maiden@korenet.cloud","OPEN"),
        (gen(),"DEAL-002","JPMorgan USD Correspondent Banking",c1,proposal_id,1_000_000_000,"USD",60,"2026-12-31","david.ford@korenet.cloud","OPEN"),
        (gen(),"DEAL-003","FNB PASA Rail Integration",None,qualified_id,50_000_000,"ZAR",80,"2026-08-31","brett.riley@korenet.cloud","OPEN"),
        (gen(),"DEAL-004","HSBC UK SWIFT Prime Plus",None,proposal_id,200_000_000,"GBP",50,"2027-03-31","zaheer.sheikh@korenet.cloud","OPEN"),
        (gen(),"DEAL-005","Investec Private Banking MOU",c1,qualified_id,100_000_000,"ZAR",65,"2026-10-31","lara.lavi@korenet.cloud","OPEN"),
    ]
    execute_values(cur, """
        INSERT INTO crm_pipeline_deals
            (id,deal_ref,title,contact_id,stage_id,value,currency,probability,expected_close,owner_m365_id,status)
        VALUES %s ON CONFLICT (deal_ref) DO NOTHING
    """, deals)
    log.info("Pipeline deals: %d", len(deals))


def seed_essl(cur):
    # grab an instrument and beneficiary
    cur.execute("SELECT id FROM crm_instruments LIMIT 1")
    r = cur.fetchone()
    inst_id = r[0] if r else None
    cur.execute("SELECT id FROM crm_beneficiaries LIMIT 1")
    r2 = cur.fetchone()
    ben_id = r2[0] if r2 else None
    if not ben_id:
        log.warning("No beneficiaries found — skipping ESSL")
        return

    rows = [
        (gen(),"ESSL-001",inst_id,ben_id,None,"SETTLED","DVP",date(2026,5,1),date(2026,5,3),1_000_000,"ZAR","ABSAZAJJ","STRATE-001","SETTLED"),
        (gen(),"ESSL-002",inst_id,ben_id,None,"SETTLED","DFP",date(2026,5,15),date(2026,5,17),5_000_000,"USD","CHASUS33","DTCC-002","SETTLED"),
        (gen(),"ESSL-003",inst_id,ben_id,None,"INITIATED","DVP",date(2026,6,1),date(2026,6,5),2_500_000,"EUR","DEUTDEDB","CLRSTM-003","PENDING"),
        (gen(),"ESSL-004",inst_id,ben_id,None,"FAILED","FOP",date(2026,4,20),date(2026,4,22),10_000_000,"ZAR","SBZAZAJJ","STRATE-004","FAILED"),
        (gen(),"ESSL-005",inst_id,ben_id,None,"SETTLED","DVP",date(2026,3,10),date(2026,3,12),20_000_000,"USD","BARCGB22","EURCL-005","SETTLED"),
    ]
    execute_values(cur, """
        INSERT INTO crm_essl_records
            (id,essl_ref,instrument_id,beneficiary_id,corridor_id,lifecycle_stage,settlement_type,
             trade_date,settlement_date,amount,currency,counterparty_bic,csd_reference,status)
        VALUES %s ON CONFLICT (essl_ref) DO NOTHING
    """, rows)
    log.info("ESSL records: %d", len(rows))


def seed_liquidity_positions(cur):
    cur.execute("SELECT id,swift_bic FROM crm_bank_entities LIMIT 10")
    banks = cur.fetchall()
    rows = []
    for bank_id, bic in banks:
        ccy = "ZAR" if (bic or "").endswith("JJ") else "USD"
        rows.append((
            gen(), f"POS-{(bic or uuid.uuid4().hex[:6]).upper()}-{ccy}",
            bank_id, None, None, ccy,
            500_000_000, 200_000_000, 2_000_000_000, 5_000_000_000,
            25.0, "NOSTRO",
        ))
    execute_values(cur, """
        INSERT INTO crm_liquidity_positions
            (id,position_ref,bank_entity_id,corridor_id,beneficiary_id,currency,
             nostro_balance,vostro_balance,available_credit,intraday_limit,utilization_pct,position_type)
        VALUES %s ON CONFLICT (position_ref) DO NOTHING
    """, rows)
    log.info("Liquidity positions: %d", len(rows))


def seed_corridors(cur):
    cur.execute("SELECT id,swift_bic,country FROM crm_bank_entities WHERE country='ZA' LIMIT 3")
    sa_banks = cur.fetchall()
    cur.execute("SELECT id,swift_bic,country FROM crm_bank_entities WHERE country!='ZA' LIMIT 5")
    intl_banks = cur.fetchall()
    rows = []
    i = 1
    for sa_id, sa_bic, _ in sa_banks:
        for intl_id, intl_bic, intl_cc in intl_banks:
            ccy = CCY_MAP.get(intl_cc, "USD")
            rows.append((
                gen(), f"CORR-{sa_bic}-{intl_bic}",
                "SOUTH_AFRICA", intl_cc,
                sa_id, intl_id,
                json.dumps([sa_bic, intl_bic]),
                "LIVE", ["ZAR", ccy], "RTGS", "15:00 SAST",
            ))
            i += 1
    execute_values(cur, """
        INSERT INTO crm_corridor_links
            (id,corridor_id,source_region,dest_region,source_bank_id,dest_bank_id,
             correspondent_chain,corridor_status,currency_pairs,settlement_type,cut_off_time)
        VALUES %s ON CONFLICT (corridor_id) DO NOTHING
    """, rows)
    log.info("Corridor links: %d", len(rows))


def seed_banking_accounts(cur):
    files = sorted(glob.glob(str(ROOT / "_bank_accounts_*.py")))
    rows = []
    for fpath in files[:10]:
        mod = load_bank_module(fpath)
        if not mod:
            continue
        for acc in getattr(mod, "TREASURY_ACCOUNTS", [])[:2]:
            rows.append((
                gen(), acc.get("account_number",""),
                None, acc.get("account_holder",""),
                "TREASURY", acc.get("currency","ZAR"),
                float(acc.get("balance","0").replace(",","")),
                None, None, "ACTIVE",
            ))
        for acc in getattr(mod, "OPERATIONAL_ACCOUNTS", [])[:1]:
            rows.append((
                gen(), acc.get("account_number",""),
                None, acc.get("account_holder",""),
                "CURRENT", acc.get("currency","ZAR"),
                float(acc.get("balance","0").replace(",","")),
                None, None, "ACTIVE",
            ))
    execute_values(cur, """
        INSERT INTO crm_banking_accounts
            (id,account_number,bank_id,bank_name,account_type,currency,balance,swift_bic,beneficiary_id,status)
        VALUES %s
    """, rows)
    log.info("Banking accounts: %d", len(rows))


def seed_treasuries(cur):
    rows = [
        (gen(),"TREAS-ZAR-MAIN","KoreNet ZAR Sovereign Treasury",None,"Absa Bank Limited","SOVEREIGN","ZAR",50_000_000_000,45_000_000_000,"ABSAZAJJ"),
        (gen(),"TREAS-USD-MAIN","KoreNet USD Treasury",None,"JPMorgan Chase","OPERATING","USD",25_000_000_000,22_000_000_000,"CHASUS33"),
        (gen(),"TREAS-GBP-MAIN","KoreNet GBP Treasury",None,"Barclays Bank","OPERATING","GBP",5_000_000_000,4_500_000_000,"BARCGB22"),
        (gen(),"TREAS-EUR-MAIN","KoreNet EUR Treasury",None,"Deutsche Bank","OPERATING","EUR",10_000_000_000,9_000_000_000,"DEUTDEDB"),
        (gen(),"TREAS-BTC-COLD","KoreNet BTC Cold Storage Treasury",None,"KoreNet Custody","CRYPTO","BTC",750,750,None),
    ]
    execute_values(cur, """
        INSERT INTO crm_treasuries
            (id,treasury_id,name,bank_id,bank_name,treasury_type,currency,total_value,available_balance,counterparty_bic)
        VALUES %s ON CONFLICT (treasury_id) DO NOTHING
    """, rows)
    log.info("Treasuries: %d", len(rows))


def seed_cards(cur):
    rows = [
        (gen(),"DEBIT","VISA","0001","Bryan Maiden",None,None,"USD",0,40000,12,2028,"ACTIVE"),
        (gen(),"DEBIT","VISA","0002","David Ford",None,None,"USD",0,40000,11,2028,"ACTIVE"),
        (gen(),"DEBIT","VISA","0003","Zaheer Sheikh",None,None,"USD",0,40000,10,2028,"ACTIVE"),
        (gen(),"CREDIT","MASTERCARD","0004","Lara Lavi",None,None,"USD",100000,80000,9,2028,"ACTIVE"),
        (gen(),"CREDIT","MASTERCARD","0005","Brett Riley",None,None,"USD",100000,75000,8,2028,"ACTIVE"),
        (gen(),"DEBIT","VISA","0006","Sarah Thompson",None,None,"USD",0,20000,7,2028,"ACTIVE"),
        (gen(),"PREPAID","MASTERCARD","0007","KoreOne Black System",None,None,"USD",0,500000,6,2028,"ACTIVE"),
    ]
    execute_values(cur, """
        INSERT INTO crm_cards
            (id,card_type,network,last_four,holder_name,beneficiary_id,account_id,currency,credit_limit,available_balance,expiry_month,expiry_year,status)
        VALUES %s
    """, rows)
    log.info("Cards: %d", len(rows))


def seed_overdrafts(cur):
    rows = [
        (gen(),"OD-ABSA-001",None,"Absa Bank Limited",None,"6320050012742","ZAR",500_000_000,0,9.75,"2027-01-01","2028-01-01","Pre-approved sovereign credit line","ACTIVE"),
        (gen(),"OD-FNB-001",None,"First National Bank",None,"620720123456","ZAR",250_000_000,0,10.25,"2026-12-31","2027-12-31","FNB overdraft facility","ACTIVE"),
        (gen(),"OD-JPM-001",None,"JPMorgan Chase",None,"123456789","USD",100_000_000,0,5.5,"2027-06-30","2028-06-30","USD revolving credit","ACTIVE"),
    ]
    execute_values(cur, """
        INSERT INTO crm_overdrafts
            (id,overdraft_ref,beneficiary_id,beneficiary_name,account_id,account_number,currency,approved_limit,utilized_amount,interest_rate,review_date,expiry_date,notes,status)
        VALUES %s ON CONFLICT (overdraft_ref) DO NOTHING
    """, rows)
    log.info("Overdrafts: %d", len(rows))


def seed_payroll_runs(cur):
    rows = [
        (gen(),"PAY-2026-05","2026-05",date(2026,5,31),15,405000.00,0,"COMPLETED","system","May 2026 payroll run"),
        (gen(),"PAY-2026-04","2026-04",date(2026,4,30),15,405000.00,0,"COMPLETED","system","April 2026 payroll run"),
        (gen(),"PAY-2026-03","2026-03",date(2026,3,31),15,405000.00,0,"COMPLETED","system","March 2026 payroll run"),
    ]
    execute_values(cur, """
        INSERT INTO crm_payroll_runs
            (id,run_ref,period_label,value_date,total_employees,total_paid_usd,skipped,status,run_by,notes)
        VALUES %s ON CONFLICT (run_ref) DO NOTHING
    """, rows)
    log.info("Payroll runs: %d", len(rows))


def seed_pnr_state(cur):
    cur.execute("SELECT id FROM crm_pnr_go_live_state LIMIT 1")
    if not cur.fetchone():
        cur.execute("""
            INSERT INTO crm_pnr_go_live_state (id,state,kill_switch_armed,armed_by,notes)
            VALUES (%s,'Disarmed',FALSE,'system','Initial PNR state — sovereign gate disarmed')
        """, (gen(),))
        log.info("PNR go-live state: seeded")


def seed_topology(cur):
    regions = [
        ("NODE-ZA-CORE","REGION","South Africa Core","SOUTH_AFRICA","ZA"),
        ("NODE-US-CORE","REGION","North America Core","NORTH_AMERICA","US"),
        ("NODE-EU-CORE","REGION","Europe Core","EUROPE","EU"),
        ("NODE-UK-CORE","REGION","UK Core","UK","GB"),
        ("NODE-ASIA-CORE","REGION","Asia Pacific Core","ASIA_PACIFIC","SG"),
        ("NODE-GLOBAL-MESH","MESH","KoreNet Global Mesh","GLOBAL","XX"),
    ]
    execute_values(cur, """
        INSERT INTO crm_topology_nodes (id,node_id,node_type,name,region,country,status)
        VALUES %s ON CONFLICT (node_id) DO NOTHING
    """, [(gen(),r[0],r[1],r[2],r[3],r[4],"ACTIVE") for r in regions])
    # edges
    edges = [
        ("EDGE-ZA-US","NODE-ZA-CORE","NODE-US-CORE","CORRESPONDENT",["ZAR","USD"],120),
        ("EDGE-ZA-EU","NODE-ZA-CORE","NODE-EU-CORE","CORRESPONDENT",["ZAR","EUR"],85),
        ("EDGE-ZA-UK","NODE-ZA-CORE","NODE-UK-CORE","CORRESPONDENT",["ZAR","GBP"],90),
        ("EDGE-US-EU","NODE-US-CORE","NODE-EU-CORE","CORRESPONDENT",["USD","EUR"],45),
        ("EDGE-GLOBAL-ZA","NODE-GLOBAL-MESH","NODE-ZA-CORE","SOVEREIGN",["*"],5),
    ]
    execute_values(cur, """
        INSERT INTO crm_topology_edges (id,edge_id,source_node_id,target_node_id,edge_type,currency_pairs,latency_ms,status)
        VALUES %s ON CONFLICT (edge_id) DO NOTHING
    """, [(gen(),e[0],e[1],e[2],e[3],e[4],e[5],"ACTIVE") for e in edges])
    log.info("Topology nodes: %d  edges: %d", len(regions), len(edges))


def seed_enterprise_ncd(cur):
    rows = [
        ("ENS-NCD-001","KoreNet Enterprise Sovereign NCD USD 1B","Kore Collective Pty Ltd","ZAF-KCL-001","USD",1_000_000_000,6.5,"ENS-ISIN-001"),
        ("ENS-NCD-002","KoreNet Enterprise Sovereign NCD ZAR 500M","Kore Collective Pty Ltd","ZAF-KCL-002","ZAR",500_000_000,10.0,"ENS-ISIN-002"),
        ("ENS-NCD-003","KoreNet Enterprise World Bond USD 250B","Kore Collective Pty Ltd","ZAF-KCL-003","USD",250_000_000_000,3.5,"ENS-ISIN-003"),
    ]
    execute_values(cur, """
        INSERT INTO crm_enterprise_sovereign_ncd
            (id,instrument_id,name,issuer,issuer_lei,currency,face_value,coupon_rate,isin,sovereign_certified,enterprise_grade)
        VALUES %s ON CONFLICT (instrument_id) DO NOTHING
    """, [(gen(),r[0],r[1],r[2],r[3],r[4],r[5],r[6],r[7],True,"WORLD_EXPERT_ENTERPRISE") for r in rows])
    log.info("Enterprise sovereign NCDs: %d", len(rows))


def seed_notes(cur):
    cur.execute("SELECT id,name FROM crm_contacts LIMIT 10")
    contacts = cur.fetchall()
    rows = []
    for cid, name in contacts:
        rows.append((gen(), cid, f"Profile: {name}", f"Institutional contact: {name}. Onboarded and KYC verified.", "system", True))
    execute_values(cur, """
        INSERT INTO crm_notes (id,contact_id,title,body,author,pinned)
        VALUES %s
    """, rows)
    log.info("Notes: %d", len(rows))


def print_summary(cur):
    tables = [
        "crm_contacts","crm_beneficiaries","crm_accounts","crm_bank_entities",
        "crm_institutions","crm_corridor_links","crm_instruments","crm_payments",
        "crm_pipeline_stages","crm_pipeline_deals","crm_revenue_records",
        "crm_essl_records","crm_liquidity_positions","crm_m365_users",
        "crm_m365_sync_log","crm_payroll_employees","crm_payroll_runs",
        "crm_benefit_schemes","crm_employee_benefits","crm_card_loads",
        "crm_card_fund_settlements","crm_banking_accounts","crm_treasuries",
        "crm_rails","crm_toggles","crm_vaults","crm_wallets","crm_cards",
        "crm_overdrafts","crm_crypto_transactions","crm_nostro_accounts",
        "crm_vostro_accounts","crm_institution_branches","crm_enterprise_sovereign_ncd",
        "crm_pnr_go_live_state","crm_tags","crm_notes","crm_topology_nodes",
        "crm_topology_edges","crm_schema_migrations",
    ]
    log.info("\n=== CRM Full Seed Summary ===")
    total = 0
    for t in tables:
        try:
            cur.execute(f"SELECT COUNT(*) FROM {t}")
            cnt = cur.fetchone()[0]
            log.info("  %-45s %6d rows", t, cnt)
            total += cnt
        except Exception:
            log.info("  %-45s  (not found)", t)
    log.info("  %-45s %6d TOTAL", "GRAND TOTAL", total)


# ── MAIN ───────────────────────────────────────────────────────────────────

def main():
    log.info("Connecting to korenet_crm...")
    conn = psycopg2.connect(**DSN)
    conn.autocommit = False
    cur = conn.cursor()

    # 1. Drop & recreate with authoritative schema from app.py
    log.info("Extracting schema from services/crm-portal/app.py...")
    migration_ddl, schema_sql, banks_sql, institutions_sql, payroll_sql, patches_sql = extract_app_schema()

    log.info("Dropping existing tables...")
    cur.execute("""
        DO $$ DECLARE r RECORD;
        BEGIN
          FOR r IN SELECT tablename FROM pg_tables WHERE schemaname='public' LOOP
            EXECUTE 'DROP TABLE IF EXISTS ' || quote_ident(r.tablename) || ' CASCADE';
          END LOOP;
        END $$;
    """)
    conn.commit()

    log.info("Creating schema (migration tracking)...")
    if migration_ddl.strip():
        cur.execute(migration_ddl)
    conn.commit()

    log.info("Creating schema (main tables)...")
    # Execute schema as a single block — don't split on semicolons (breaks $$ blocks)
    try:
        cur.execute(schema_sql)
        conn.commit()
    except Exception as e:
        log.warning("schema_sql error: %s", str(e)[:200])
        conn.rollback()
        # Fall back to line-by-line for partial recovery
        _run_schema_safe(cur, conn, schema_sql)

    log.info("Creating extended schema (wallets, crypto, nostro, etc.)...")
    try:
        cur.execute(EXTENDED_DDL)
        conn.commit()
    except Exception as e:
        log.warning("extended DDL error: %s", str(e)[:200])
        conn.rollback()

    # 2. Seed pipeline stages first (needed as FK)
    if banks_sql.strip():
        try:
            cur.execute(banks_sql)
        except Exception as e:
            log.warning("banks_sql: %s", e)
            conn.rollback()
    if institutions_sql.strip():
        try:
            cur.execute(institutions_sql)
        except Exception as e:
            log.warning("institutions_sql: %s", e)
            conn.rollback()
    conn.commit()

    # 3. Load financial SSOT
    log.info("Loading financial SSOT from korenet_fabric...")
    ssot = get_financial_ssot()
    log.info("SSOT records: %d", len(ssot))

    # 4. Seed all tables
    bic_map = seed_bank_entities(cur); conn.commit()
    seed_tags(cur); conn.commit()
    inst_map = seed_institutions(cur); conn.commit()
    contacts = seed_contacts_and_beneficiaries(cur, bic_map); conn.commit()
    seed_instruments(cur, ssot, bic_map); conn.commit()
    seed_corridors(cur); conn.commit()
    seed_banking_accounts(cur); conn.commit()
    seed_nostro_accounts(cur, bic_map); conn.commit()
    seed_vostro_accounts(cur); conn.commit()
    seed_vaults(cur); conn.commit()
    seed_wallets(cur); conn.commit()
    seed_crypto_transactions(cur); conn.commit()
    seed_rails(cur); conn.commit()
    seed_toggles(cur); conn.commit()
    seed_treasuries(cur); conn.commit()
    seed_liquidity_positions(cur); conn.commit()
    seed_payroll_employees(cur); conn.commit()
    seed_benefit_schemes(cur); conn.commit()
    seed_employee_benefits(cur); conn.commit()
    seed_m365_users(cur); conn.commit()
    seed_m365_sync_log(cur); conn.commit()
    seed_payroll_runs(cur); conn.commit()
    seed_pipeline(cur); conn.commit()
    seed_essl(cur); conn.commit()
    seed_cards(cur); conn.commit()
    seed_overdrafts(cur); conn.commit()
    seed_pnr_state(cur); conn.commit()
    seed_topology(cur); conn.commit()
    seed_enterprise_ncd(cur); conn.commit()
    seed_notes(cur); conn.commit()

    print_summary(cur)
    cur.close()
    conn.close()
    log.info("Full seed complete.")


if __name__ == "__main__":
    main()
