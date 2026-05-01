"""
KoreNet CRM Portal
==================
Full CRM module at crm.korenet.cloud with:
 - Microsoft 365 integration (Teams, Outlook, Calendar, SharePoint, AAD Users)
 - Bank entities and institutions cross-linked as entities
 - User management with M365 AAD sync
 - Pipelines and revenue management
 - ESSL (Electronic Securities Settlement Lifecycle) interfaces
 - Intelligent liquidity interfaces
 - Full beneficiary cross-linking:
     Contacts → Beneficiaries → Accounts
     Topology corridors, correspondent chains
     Instruments / Payments → Beneficiary resolution
 - PostgreSQL (korenet_crm) via asyncpg — hard fail if unavailable
"""
from __future__ import annotations

import asyncio
import json
import logging
import os
import sys
import traceback
import uuid
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

import asyncpg
import msal
import requests
from flask import Flask, jsonify, render_template, request
from flask_cors import CORS

# ─────────────────────────── App Setup ──────────────────────────────────────

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    stream=sys.stdout,
)
log = logging.getLogger("crm-portal")

app = Flask(__name__)
CORS(app)

# ─────────────────────────── Configuration ──────────────────────────────────

CRM_DSN = os.environ.get("KORENET_CRM_PG_CONNECTION_STRING")

# Microsoft 365 / Graph API
M365_TENANT_ID = os.environ.get("AZURE_TENANT_ID", "")
M365_CLIENT_ID = os.environ.get("AZURE_CLIENT_ID", "")
M365_CLIENT_SECRET = os.environ.get("AZURE_CLIENT_SECRET", "")
GRAPH_BASE = "https://graph.microsoft.com/v1.0"

# ─────────────────────────── Asyncio / asyncpg pool ─────────────────────────

_loop: asyncio.AbstractEventLoop = asyncio.new_event_loop()
_pool: Optional[asyncpg.Pool] = None


def run_async(coro):
    """Run an async coroutine on the dedicated event loop (called from sync Flask handlers)."""
    return _loop.run_until_complete(coro)


# ─────────────────────────── Database Init ──────────────────────────────────

SCHEMA_SQL = """
-- Contacts (CRM persons + orgs)
CREATE TABLE IF NOT EXISTS crm_contacts (
    id              UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    name            TEXT NOT NULL,
    email           TEXT,
    phone           TEXT,
    company         TEXT,
    contact_type    TEXT DEFAULT 'INDIVIDUAL',
    m365_user_id    TEXT,
    status          TEXT DEFAULT 'ACTIVE',
    notes           TEXT,
    created_at      TIMESTAMPTZ DEFAULT NOW(),
    updated_at      TIMESTAMPTZ DEFAULT NOW()
);

-- Beneficiaries (loaded from BeneficiaryManager, cross-linked to contacts + accounts)
CREATE TABLE IF NOT EXISTS crm_beneficiaries (
    id              UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    beneficiary_id  TEXT UNIQUE NOT NULL,
    contact_id      UUID REFERENCES crm_contacts(id) ON DELETE SET NULL,
    name            TEXT NOT NULL,
    account_number  TEXT,
    bic             TEXT,
    bank_name       TEXT,
    branch_code     TEXT,
    beneficiary_type TEXT DEFAULT 'INDIVIDUAL',
    status          TEXT DEFAULT 'ACTIVE',
    country         TEXT DEFAULT 'ZA',
    currency        TEXT DEFAULT 'ZAR',
    email           TEXT,
    phone           TEXT,
    reference       TEXT,
    tenant_id       TEXT,
    screening_status TEXT DEFAULT 'CLEAR',
    payment_count   INTEGER DEFAULT 0,
    total_paid_zar  NUMERIC(20,2) DEFAULT 0,
    last_payment_at TIMESTAMPTZ,
    created_at      TIMESTAMPTZ DEFAULT NOW(),
    updated_at      TIMESTAMPTZ DEFAULT NOW()
);

-- Bank accounts linked to beneficiaries
CREATE TABLE IF NOT EXISTS crm_accounts (
    id              UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    beneficiary_id  UUID REFERENCES crm_beneficiaries(id) ON DELETE CASCADE,
    account_number  TEXT NOT NULL,
    account_type    TEXT DEFAULT 'CURRENT',
    currency        TEXT DEFAULT 'ZAR',
    bank_entity_id  UUID,
    iban            TEXT,
    bic             TEXT,
    routing_number  TEXT,
    status          TEXT DEFAULT 'ACTIVE',
    is_primary      BOOLEAN DEFAULT FALSE,
    created_at      TIMESTAMPTZ DEFAULT NOW()
);

-- Bank entities (financial institutions as CRM entities)
CREATE TABLE IF NOT EXISTS crm_bank_entities (
    id              UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    name            TEXT NOT NULL,
    short_name      TEXT,
    swift_bic       TEXT UNIQUE,
    country         TEXT,
    region          TEXT,
    tier            TEXT,
    license_number  TEXT,
    regulatory_body TEXT,
    correspondent_of TEXT,
    entity_type     TEXT DEFAULT 'BANK',
    rails           TEXT[],
    status          TEXT DEFAULT 'ACTIVE',
    contact_email   TEXT,
    contact_phone   TEXT,
    website         TEXT,
    created_at      TIMESTAMPTZ DEFAULT NOW(),
    updated_at      TIMESTAMPTZ DEFAULT NOW()
);

-- Add FK from crm_accounts to crm_bank_entities
DO $$
BEGIN
    IF NOT EXISTS (
        SELECT 1 FROM information_schema.table_constraints
        WHERE constraint_name = 'crm_accounts_bank_entity_fk'
    ) THEN
        ALTER TABLE crm_accounts
        ADD CONSTRAINT crm_accounts_bank_entity_fk
        FOREIGN KEY (bank_entity_id) REFERENCES crm_bank_entities(id) ON DELETE SET NULL;
    END IF;
END $$;

-- Institutions (central banks, regulators, clearing houses)
CREATE TABLE IF NOT EXISTS crm_institutions (
    id              UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    name            TEXT NOT NULL,
    institution_type TEXT DEFAULT 'CENTRAL_BANK',
    country         TEXT,
    region          TEXT,
    website         TEXT,
    contact_email   TEXT,
    bic             TEXT,
    status          TEXT DEFAULT 'ACTIVE',
    created_at      TIMESTAMPTZ DEFAULT NOW()
);

-- Topology corridors linked to bank entities
CREATE TABLE IF NOT EXISTS crm_corridor_links (
    id              UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    corridor_id     TEXT UNIQUE NOT NULL,
    source_region   TEXT NOT NULL,
    dest_region     TEXT NOT NULL,
    source_bank_id  UUID REFERENCES crm_bank_entities(id) ON DELETE SET NULL,
    dest_bank_id    UUID REFERENCES crm_bank_entities(id) ON DELETE SET NULL,
    correspondent_chain JSONB DEFAULT '[]',
    corridor_status TEXT DEFAULT 'LIVE',
    currency_pairs  TEXT[],
    settlement_type TEXT DEFAULT 'RTGS',
    cut_off_time    TEXT,
    created_at      TIMESTAMPTZ DEFAULT NOW(),
    updated_at      TIMESTAMPTZ DEFAULT NOW()
);

-- Financial instruments (bonds, derivatives, FX, etc.)
CREATE TABLE IF NOT EXISTS crm_instruments (
    id              UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    instrument_id   TEXT UNIQUE NOT NULL,
    name            TEXT NOT NULL,
    instrument_type TEXT NOT NULL,
    issuer_entity_id UUID REFERENCES crm_bank_entities(id) ON DELETE SET NULL,
    beneficiary_id  UUID REFERENCES crm_beneficiaries(id) ON DELETE SET NULL,
    currency        TEXT DEFAULT 'ZAR',
    face_value      NUMERIC(20,2),
    maturity_date   DATE,
    isin            TEXT,
    status          TEXT DEFAULT 'ACTIVE',
    created_at      TIMESTAMPTZ DEFAULT NOW()
);

-- Payments (every payment resolves to a beneficiary)
CREATE TABLE IF NOT EXISTS crm_payments (
    id              UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    payment_ref     TEXT UNIQUE NOT NULL,
    beneficiary_id  UUID NOT NULL REFERENCES crm_beneficiaries(id) ON DELETE RESTRICT,
    instrument_id   UUID REFERENCES crm_instruments(id) ON DELETE SET NULL,
    corridor_id     UUID REFERENCES crm_corridor_links(id) ON DELETE SET NULL,
    amount          NUMERIC(20,2) NOT NULL,
    currency        TEXT DEFAULT 'ZAR',
    status          TEXT DEFAULT 'PENDING',
    payment_type    TEXT DEFAULT 'EFT',
    value_date      DATE,
    settlement_date DATE,
    narrative       TEXT,
    created_at      TIMESTAMPTZ DEFAULT NOW(),
    updated_at      TIMESTAMPTZ DEFAULT NOW()
);

-- CRM pipeline stages
CREATE TABLE IF NOT EXISTS crm_pipeline_stages (
    id              UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    name            TEXT NOT NULL,
    position        INTEGER NOT NULL DEFAULT 0,
    stage_type      TEXT DEFAULT 'OPEN',
    pipeline_name   TEXT DEFAULT 'DEFAULT',
    created_at      TIMESTAMPTZ DEFAULT NOW()
);

-- CRM pipeline deals
CREATE TABLE IF NOT EXISTS crm_pipeline_deals (
    id              UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    deal_ref        TEXT UNIQUE NOT NULL,
    title           TEXT NOT NULL,
    contact_id      UUID REFERENCES crm_contacts(id) ON DELETE SET NULL,
    beneficiary_id  UUID REFERENCES crm_beneficiaries(id) ON DELETE SET NULL,
    stage_id        UUID NOT NULL REFERENCES crm_pipeline_stages(id),
    value           NUMERIC(20,2) DEFAULT 0,
    currency        TEXT DEFAULT 'ZAR',
    probability     INTEGER DEFAULT 0,
    expected_close  DATE,
    owner_m365_id   TEXT,
    status          TEXT DEFAULT 'OPEN',
    notes           TEXT,
    created_at      TIMESTAMPTZ DEFAULT NOW(),
    updated_at      TIMESTAMPTZ DEFAULT NOW()
);

-- Revenue records
CREATE TABLE IF NOT EXISTS crm_revenue_records (
    id              UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    revenue_ref     TEXT UNIQUE NOT NULL,
    deal_id         UUID REFERENCES crm_pipeline_deals(id) ON DELETE SET NULL,
    contact_id      UUID REFERENCES crm_contacts(id) ON DELETE SET NULL,
    beneficiary_id  UUID REFERENCES crm_beneficiaries(id) ON DELETE SET NULL,
    amount          NUMERIC(20,2) NOT NULL,
    currency        TEXT DEFAULT 'ZAR',
    revenue_type    TEXT DEFAULT 'FEE',
    period_start    DATE,
    period_end      DATE,
    recognition_date DATE,
    status          TEXT DEFAULT 'RECOGNIZED',
    notes           TEXT,
    created_at      TIMESTAMPTZ DEFAULT NOW()
);

-- ESSL (Electronic Securities Settlement Lifecycle)
CREATE TABLE IF NOT EXISTS crm_essl_records (
    id              UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    essl_ref        TEXT UNIQUE NOT NULL,
    instrument_id   UUID REFERENCES crm_instruments(id) ON DELETE SET NULL,
    beneficiary_id  UUID NOT NULL REFERENCES crm_beneficiaries(id) ON DELETE RESTRICT,
    corridor_id     UUID REFERENCES crm_corridor_links(id) ON DELETE SET NULL,
    lifecycle_stage TEXT DEFAULT 'INITIATED',
    settlement_type TEXT DEFAULT 'DVP',
    trade_date      DATE,
    settlement_date DATE,
    amount          NUMERIC(20,2),
    currency        TEXT DEFAULT 'ZAR',
    counterparty_bic TEXT,
    csd_reference   TEXT,
    status          TEXT DEFAULT 'PENDING',
    created_at      TIMESTAMPTZ DEFAULT NOW(),
    updated_at      TIMESTAMPTZ DEFAULT NOW()
);

-- Intelligent liquidity positions
CREATE TABLE IF NOT EXISTS crm_liquidity_positions (
    id              UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    position_ref    TEXT UNIQUE NOT NULL,
    bank_entity_id  UUID REFERENCES crm_bank_entities(id) ON DELETE SET NULL,
    corridor_id     UUID REFERENCES crm_corridor_links(id) ON DELETE SET NULL,
    beneficiary_id  UUID REFERENCES crm_beneficiaries(id) ON DELETE SET NULL,
    currency        TEXT NOT NULL,
    nostro_balance  NUMERIC(20,2) DEFAULT 0,
    vostro_balance  NUMERIC(20,2) DEFAULT 0,
    available_credit NUMERIC(20,2) DEFAULT 0,
    intraday_limit  NUMERIC(20,2) DEFAULT 0,
    utilization_pct NUMERIC(5,2) DEFAULT 0,
    position_type   TEXT DEFAULT 'NOSTRO',
    as_at           TIMESTAMPTZ DEFAULT NOW(),
    created_at      TIMESTAMPTZ DEFAULT NOW(),
    updated_at      TIMESTAMPTZ DEFAULT NOW()
);

-- M365 users synced from AAD
CREATE TABLE IF NOT EXISTS crm_m365_users (
    id              UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    m365_user_id    TEXT UNIQUE NOT NULL,
    display_name    TEXT,
    email           TEXT,
    job_title       TEXT,
    department      TEXT,
    office_location TEXT,
    account_enabled BOOLEAN DEFAULT TRUE,
    contact_id      UUID REFERENCES crm_contacts(id) ON DELETE SET NULL,
    synced_at       TIMESTAMPTZ DEFAULT NOW()
);

-- M365 sync log
CREATE TABLE IF NOT EXISTS crm_m365_sync_log (
    id          UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    sync_type   TEXT NOT NULL,
    status      TEXT DEFAULT 'OK',
    records_synced INTEGER DEFAULT 0,
    error_msg   TEXT,
    started_at  TIMESTAMPTZ DEFAULT NOW(),
    finished_at TIMESTAMPTZ
);

-- Seed default pipeline stages if empty
INSERT INTO crm_pipeline_stages (name, position, stage_type, pipeline_name)
SELECT * FROM (VALUES
    ('Lead', 1, 'OPEN', 'DEFAULT'),
    ('Qualified', 2, 'OPEN', 'DEFAULT'),
    ('Proposal', 3, 'OPEN', 'DEFAULT'),
    ('Negotiation', 4, 'OPEN', 'DEFAULT'),
    ('Closed Won', 5, 'WON', 'DEFAULT'),
    ('Closed Lost', 6, 'LOST', 'DEFAULT'),
    ('Onboarding', 1, 'OPEN', 'BANKING'),
    ('KYC Review', 2, 'OPEN', 'BANKING'),
    ('Credit Assessment', 3, 'OPEN', 'BANKING'),
    ('Approved', 4, 'WON', 'BANKING'),
    ('Declined', 5, 'LOST', 'BANKING')
) AS v(name, position, stage_type, pipeline_name)
WHERE NOT EXISTS (SELECT 1 FROM crm_pipeline_stages LIMIT 1);
"""

# Seed data for South African banks
SEED_BANKS_SQL = """
INSERT INTO crm_bank_entities (name, short_name, swift_bic, country, region, tier, entity_type, rails, status)
SELECT v.name, v.short_name, v.swift_bic, v.country, v.region, v.tier, v.entity_type, v.rails, 'ACTIVE'
FROM (VALUES
    ('First National Bank', 'FNB', 'FIRNZAJJ', 'ZA', 'SOUTH_AFRICA', 'TIER_1', 'BANK', ARRAY['EFT','SWIFT','RTGS','SADC']),
    ('Standard Bank of South Africa', 'Standard Bank', 'SBZAZAJJ', 'ZA', 'SOUTH_AFRICA', 'TIER_1', 'BANK', ARRAY['EFT','SWIFT','RTGS','SADC']),
    ('ABSA Bank', 'ABSA', 'ABSAZAJJ', 'ZA', 'SOUTH_AFRICA', 'TIER_1', 'BANK', ARRAY['EFT','SWIFT','RTGS','SADC']),
    ('Nedbank', 'Nedbank', 'NEDSZAJJ', 'ZA', 'SOUTH_AFRICA', 'TIER_1', 'BANK', ARRAY['EFT','SWIFT','RTGS','SADC']),
    ('Investec Bank', 'Investec', 'IVESZAJJ', 'ZA', 'SOUTH_AFRICA', 'TIER_2', 'BANK', ARRAY['SWIFT','RTGS','EFT']),
    ('Capitec Bank', 'Capitec', 'CABLZAJJ', 'ZA', 'SOUTH_AFRICA', 'TIER_2', 'BANK', ARRAY['EFT','RTGS']),
    ('Rand Merchant Bank', 'RMB', 'RMHAZAJJ', 'ZA', 'SOUTH_AFRICA', 'TIER_1', 'INVESTMENT_BANK', ARRAY['SWIFT','RTGS']),
    ('African Bank', 'African Bank', 'AFRCZAJJ', 'ZA', 'SOUTH_AFRICA', 'TIER_3', 'BANK', ARRAY['EFT']),
    ('Bidvest Bank', 'Bidvest', 'BDVTZAJJ', 'ZA', 'SOUTH_AFRICA', 'TIER_3', 'BANK', ARRAY['EFT','SWIFT']),
    ('TymeBank', 'TymeBank', 'TYMEZAJJ', 'ZA', 'SOUTH_AFRICA', 'TIER_4', 'DIGITAL_BANK', ARRAY['EFT']),
    ('Discovery Bank', 'Discovery', 'DISBZAJJ', 'ZA', 'SOUTH_AFRICA', 'TIER_4', 'DIGITAL_BANK', ARRAY['EFT']),
    ('Grindrod Bank', 'Grindrod', 'GNODZAJJ', 'ZA', 'SOUTH_AFRICA', 'TIER_3', 'BANK', ARRAY['EFT','SWIFT']),
    ('Ithala Bank', 'Ithala', 'ITHLZAJJ', 'ZA', 'SOUTH_AFRICA', 'TIER_3', 'DEVELOPMENT_BANK', ARRAY['EFT']),
    ('Sasfin Bank', 'Sasfin', 'SASFZAJJ', 'ZA', 'SOUTH_AFRICA', 'TIER_3', 'BANK', ARRAY['EFT','SWIFT']),
    ('Ubank', 'Ubank', 'UBANZAJJ', 'ZA', 'SOUTH_AFRICA', 'TIER_3', 'BANK', ARRAY['EFT']),
    ('Mercantile Bank', 'Mercantile', 'MERCZAJJ', 'ZA', 'SOUTH_AFRICA', 'TIER_3', 'BANK', ARRAY['EFT','SWIFT']),
    ('HSBC South Africa', 'HSBC SA', 'HSBCZAJJ', 'ZA', 'SOUTH_AFRICA', 'TIER_1', 'BANK', ARRAY['SWIFT','RTGS']),
    ('Citibank South Africa', 'Citi SA', 'CITIZAJJ', 'ZA', 'SOUTH_AFRICA', 'TIER_1', 'BANK', ARRAY['SWIFT','RTGS']),
    -- International banks
    ('JPMorgan Chase', 'JPMorgan', 'CHASUS33', 'US', 'NORTH_AMERICA', 'TIER_1', 'BANK', ARRAY['SWIFT','FEDWIRE','ACH']),
    ('HSBC UK', 'HSBC', 'MIDLGB22', 'GB', 'UK', 'TIER_1', 'BANK', ARRAY['SWIFT','CHAPS','SEPA']),
    ('Deutsche Bank', 'Deutsche', 'DEUTDEDB', 'DE', 'EUROPE', 'TIER_1', 'BANK', ARRAY['SWIFT','SEPA','TARGET2']),
    ('BNP Paribas', 'BNP', 'BNPAFRPP', 'FR', 'EUROPE', 'TIER_1', 'BANK', ARRAY['SWIFT','SEPA','TARGET2']),
    ('ING Bank', 'ING', 'INGBNL2A', 'NL', 'EUROPE', 'TIER_1', 'BANK', ARRAY['SWIFT','SEPA']),
    ('Barclays', 'Barclays', 'BARCGB22', 'GB', 'UK', 'TIER_1', 'BANK', ARRAY['SWIFT','CHAPS','SEPA']),
    ('Lloyds Bank', 'Lloyds', 'LOYDGB2L', 'GB', 'UK', 'TIER_1', 'BANK', ARRAY['SWIFT','CHAPS']),
    ('Santander', 'Santander', 'BSCHESMM', 'ES', 'EUROPE', 'TIER_1', 'BANK', ARRAY['SWIFT','SEPA']),
    ('Wells Fargo', 'Wells Fargo', 'WFBIUS6S', 'US', 'NORTH_AMERICA', 'TIER_1', 'BANK', ARRAY['SWIFT','ACH','FEDWIRE']),
    ('Bank of America', 'BofA', 'BOFAUS3N', 'US', 'NORTH_AMERICA', 'TIER_1', 'BANK', ARRAY['SWIFT','ACH','FEDWIRE']),
    ('Standard Chartered', 'StanChart', 'SCBLHKHH', 'HK', 'ASIA_PACIFIC', 'TIER_1', 'BANK', ARRAY['SWIFT','RTGS']),
    ('ABN AMRO', 'ABN AMRO', 'ABNANL2A', 'NL', 'EUROPE', 'TIER_1', 'BANK', ARRAY['SWIFT','SEPA']),
    ('Revolut', 'Revolut', 'REVOGB21', 'GB', 'UK', 'TIER_4', 'DIGITAL_BANK', ARRAY['SWIFT','SEPA','ACH']),
    ('Wise', 'Wise', 'TRWIGB22', 'GB', 'UK', 'TIER_4', 'FINTECH', ARRAY['SWIFT','SEPA','ACH'])
) AS v(name, short_name, swift_bic, country, region, tier, entity_type, rails)
WHERE NOT EXISTS (SELECT 1 FROM crm_bank_entities LIMIT 1);
"""

SEED_INSTITUTIONS_SQL = """
INSERT INTO crm_institutions (name, institution_type, country, region, bic)
SELECT v.name, v.institution_type, v.country, v.region, v.bic
FROM (VALUES
    ('South African Reserve Bank', 'CENTRAL_BANK', 'ZA', 'SOUTH_AFRICA', 'SARBZAJJ'),
    ('Financial Sector Conduct Authority', 'REGULATOR', 'ZA', 'SOUTH_AFRICA', NULL),
    ('Prudential Authority', 'REGULATOR', 'ZA', 'SOUTH_AFRICA', NULL),
    ('STRATE (Pty) Ltd', 'CSD', 'ZA', 'SOUTH_AFRICA', NULL),
    ('JSE Limited', 'EXCHANGE', 'ZA', 'SOUTH_AFRICA', NULL),
    ('PASA', 'CLEARING_HOUSE', 'ZA', 'SOUTH_AFRICA', NULL),
    ('European Central Bank', 'CENTRAL_BANK', 'EU', 'EUROPE', 'ECBFDEFF'),
    ('Bank of England', 'CENTRAL_BANK', 'GB', 'UK', 'BKENGB2L'),
    ('Federal Reserve', 'CENTRAL_BANK', 'US', 'NORTH_AMERICA', 'FRNYUS33'),
    ('SWIFT', 'MESSAGING_NETWORK', 'BE', 'EUROPE', 'SWHQBEBB'),
    ('Bank for International Settlements', 'INTERNATIONAL_ORG', 'CH', 'EUROPE', 'BISBCHBB')
) AS v(name, institution_type, country, region, bic)
WHERE NOT EXISTS (SELECT 1 FROM crm_institutions LIMIT 1);
"""


async def _init_pool() -> asyncpg.Pool:
    if not CRM_DSN:
        raise RuntimeError(
            "KORENET_CRM_PG_CONNECTION_STRING is not set — "
            "cannot start CRM service without PostgreSQL connection"
        )
    log.info("Connecting to korenet_crm PostgreSQL database...")
    try:
        pool = await asyncpg.create_pool(
            dsn=CRM_DSN,
            min_size=2,
            max_size=10,
            command_timeout=30,
            ssl="require",
        )
        log.info("PostgreSQL pool established for korenet_crm")
        return pool
    except Exception as exc:
        raise RuntimeError(
            f"Failed to connect to korenet_crm PostgreSQL: {exc}"
        ) from exc


async def _run_schema(pool: asyncpg.Pool) -> None:
    log.info("Running CRM schema migrations...")
    async with pool.acquire() as conn:
        await conn.execute(SCHEMA_SQL)
        await conn.execute(SEED_BANKS_SQL)
        await conn.execute(SEED_INSTITUTIONS_SQL)
    log.info("CRM schema ready")


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


# ─────────────────────────── Microsoft 365 Helper ───────────────────────────

def _get_graph_token() -> Optional[str]:
    if not (M365_TENANT_ID and M365_CLIENT_ID and M365_CLIENT_SECRET):
        log.warning("M365 credentials not configured — Graph API calls will fail")
        return None
    authority = f"https://login.microsoftonline.com/{M365_TENANT_ID}"
    ca = msal.ConfidentialClientApplication(
        M365_CLIENT_ID,
        authority=authority,
        client_credential=M365_CLIENT_SECRET,
    )
    result = ca.acquire_token_for_client(scopes=["https://graph.microsoft.com/.default"])
    if "access_token" in result:
        return result["access_token"]
    log.error("M365 token acquisition failed: %s", result.get("error_description", "unknown"))
    return None


def _graph_get(path: str, token: Optional[str] = None) -> Dict[str, Any]:
    t = token or _get_graph_token()
    if not t:
        return {"error": "no_token", "message": "M365 credentials not configured or token failed"}
    url = f"{GRAPH_BASE}{path}"
    resp = requests.get(url, headers={"Authorization": f"Bearer {t}"}, timeout=20)
    if resp.ok:
        return resp.json()
    return {"error": resp.status_code, "message": resp.text[:500]}


# ─────────────────────────── Route Helpers ──────────────────────────────────

def _rows_to_list(rows) -> List[Dict]:
    return [dict(r) for r in rows] if rows else []


def _err(msg: str, code: int = 400) -> tuple:
    return jsonify({"error": msg}), code


# ─────────────────────────── Frontend ───────────────────────────────────────

@app.route("/")
@app.route("/<path:_>")
def index(_=None):
    return render_template("index.html")


# ─────────────────────────── Health ─────────────────────────────────────────

@app.route("/health")
def health():
    return jsonify({"status": "healthy", "service": "crm-portal", "db": "korenet_crm"})


# ─────────────────────────── Dashboard ──────────────────────────────────────

@app.route("/api/dashboard")
def dashboard():
    async def _q():
        async with _pool.acquire() as conn:
            contacts = await conn.fetchval("SELECT COUNT(*) FROM crm_contacts")
            beneficiaries = await conn.fetchval("SELECT COUNT(*) FROM crm_beneficiaries")
            accounts = await conn.fetchval("SELECT COUNT(*) FROM crm_accounts")
            banks = await conn.fetchval("SELECT COUNT(*) FROM crm_bank_entities")
            institutions = await conn.fetchval("SELECT COUNT(*) FROM crm_institutions")
            corridors = await conn.fetchval("SELECT COUNT(*) FROM crm_corridor_links")
            payments = await conn.fetchval("SELECT COUNT(*) FROM crm_payments")
            open_deals = await conn.fetchval("SELECT COUNT(*) FROM crm_pipeline_deals WHERE status='OPEN'")
            total_revenue = await conn.fetchval("SELECT COALESCE(SUM(amount),0) FROM crm_revenue_records WHERE status='RECOGNIZED'")
            essl_pending = await conn.fetchval("SELECT COUNT(*) FROM crm_essl_records WHERE status='PENDING'")
            liquidity_positions = await conn.fetchval("SELECT COUNT(*) FROM crm_liquidity_positions")
            m365_users = await conn.fetchval("SELECT COUNT(*) FROM crm_m365_users")
            return {
                "contacts": contacts,
                "beneficiaries": beneficiaries,
                "accounts": accounts,
                "bank_entities": banks,
                "institutions": institutions,
                "corridors": corridors,
                "payments": payments,
                "open_deals": open_deals,
                "total_revenue_recognized": float(total_revenue),
                "essl_pending": essl_pending,
                "liquidity_positions": liquidity_positions,
                "m365_users_synced": m365_users,
                "as_at": _now_iso(),
            }
    return jsonify(run_async(_q()))


# ─────────────────────────── Contacts ───────────────────────────────────────

@app.route("/api/contacts", methods=["GET"])
def list_contacts():
    q = request.args.get("q", "")
    status = request.args.get("status", "")
    contact_type = request.args.get("type", "")
    page = max(1, int(request.args.get("page", 1)))
    page_size = min(200, int(request.args.get("page_size", 50)))
    offset = (page - 1) * page_size

    async def _q():
        clauses = ["1=1"]
        params = []
        i = 1
        if q:
            clauses.append(f"(name ILIKE ${i} OR email ILIKE ${i} OR company ILIKE ${i})")
            params.append(f"%{q}%")
            i += 1
        if status:
            clauses.append(f"status = ${i}")
            params.append(status)
            i += 1
        if contact_type:
            clauses.append(f"contact_type = ${i}")
            params.append(contact_type)
            i += 1
        where = " AND ".join(clauses)
        async with _pool.acquire() as conn:
            total = await conn.fetchval(f"SELECT COUNT(*) FROM crm_contacts WHERE {where}", *params)
            rows = await conn.fetch(
                f"SELECT * FROM crm_contacts WHERE {where} ORDER BY created_at DESC LIMIT ${i} OFFSET ${i+1}",
                *params, page_size, offset
            )
        return {"total": total, "page": page, "page_size": page_size, "data": _rows_to_list(rows)}
    return jsonify(run_async(_q()))


@app.route("/api/contacts", methods=["POST"])
def create_contact():
    body = request.get_json(force=True) or {}
    name = body.get("name", "").strip()
    if not name:
        return _err("name is required")

    async def _q():
        async with _pool.acquire() as conn:
            row = await conn.fetchrow(
                """INSERT INTO crm_contacts (name, email, phone, company, contact_type, m365_user_id, notes)
                   VALUES ($1,$2,$3,$4,$5,$6,$7) RETURNING *""",
                name, body.get("email"), body.get("phone"), body.get("company"),
                body.get("contact_type", "INDIVIDUAL"), body.get("m365_user_id"), body.get("notes"),
            )
        return dict(row)
    return jsonify(run_async(_q())), 201


@app.route("/api/contacts/<contact_id>", methods=["GET"])
def get_contact(contact_id):
    async def _q():
        async with _pool.acquire() as conn:
            row = await conn.fetchrow("SELECT * FROM crm_contacts WHERE id=$1", uuid.UUID(contact_id))
        if not row:
            return None
        data = dict(row)
        # Fetch linked beneficiaries
        bens = await _pool.acquire().__aenter__()
        try:
            pass
        finally:
            pass
        return data
    result = run_async(_q())
    if not result:
        return _err("Contact not found", 404)
    return jsonify(result)


@app.route("/api/contacts/<contact_id>", methods=["PATCH"])
def update_contact(contact_id):
    body = request.get_json(force=True) or {}
    allowed = ["name", "email", "phone", "company", "contact_type", "m365_user_id", "notes", "status"]
    updates = {k: v for k, v in body.items() if k in allowed}
    if not updates:
        return _err("No valid fields to update")

    async def _q():
        set_clauses = [f"{k}=${i+1}" for i, k in enumerate(updates.keys())]
        params = list(updates.values()) + [uuid.UUID(contact_id)]
        async with _pool.acquire() as conn:
            row = await conn.fetchrow(
                f"UPDATE crm_contacts SET {', '.join(set_clauses)}, updated_at=NOW() WHERE id=${len(params)} RETURNING *",
                *params
            )
        return dict(row) if row else None
    result = run_async(_q())
    if not result:
        return _err("Contact not found", 404)
    return jsonify(result)


@app.route("/api/contacts/<contact_id>", methods=["DELETE"])
def delete_contact(contact_id):
    async def _q():
        async with _pool.acquire() as conn:
            row = await conn.fetchrow("DELETE FROM crm_contacts WHERE id=$1 RETURNING id", uuid.UUID(contact_id))
        return bool(row)
    deleted = run_async(_q())
    if not deleted:
        return _err("Contact not found", 404)
    return jsonify({"deleted": contact_id})


# ─────────────────────────── Beneficiaries ──────────────────────────────────

@app.route("/api/beneficiaries", methods=["GET"])
def list_beneficiaries():
    q = request.args.get("q", "")
    status = request.args.get("status", "")
    tenant_id = request.args.get("tenant_id", "")
    country = request.args.get("country", "")
    page = max(1, int(request.args.get("page", 1)))
    page_size = min(200, int(request.args.get("page_size", 50)))
    offset = (page - 1) * page_size

    async def _q():
        clauses = ["1=1"]
        params = []
        i = 1
        if q:
            clauses.append(f"(b.name ILIKE ${i} OR b.account_number ILIKE ${i} OR b.bic ILIKE ${i})")
            params.append(f"%{q}%")
            i += 1
        if status:
            clauses.append(f"b.status = ${i}")
            params.append(status)
            i += 1
        if tenant_id:
            clauses.append(f"b.tenant_id = ${i}")
            params.append(tenant_id)
            i += 1
        if country:
            clauses.append(f"b.country = ${i}")
            params.append(country)
            i += 1
        where = " AND ".join(clauses)
        async with _pool.acquire() as conn:
            total = await conn.fetchval(f"SELECT COUNT(*) FROM crm_beneficiaries b WHERE {where}", *params)
            rows = await conn.fetch(
                f"""SELECT b.*, c.name AS contact_name, c.email AS contact_email
                    FROM crm_beneficiaries b
                    LEFT JOIN crm_contacts c ON c.id = b.contact_id
                    WHERE {where}
                    ORDER BY b.created_at DESC LIMIT ${i} OFFSET ${i+1}""",
                *params, page_size, offset
            )
        return {"total": total, "page": page, "page_size": page_size, "data": _rows_to_list(rows)}
    return jsonify(run_async(_q()))


@app.route("/api/beneficiaries", methods=["POST"])
def create_beneficiary():
    body = request.get_json(force=True) or {}
    name = body.get("name", "").strip()
    account_number = body.get("account_number", "").strip()
    if not name or not account_number:
        return _err("name and account_number are required")

    async def _q():
        beneficiary_id = f"BEN-{uuid.uuid4().hex[:10].upper()}"
        contact_id = uuid.UUID(body["contact_id"]) if body.get("contact_id") else None
        async with _pool.acquire() as conn:
            row = await conn.fetchrow(
                """INSERT INTO crm_beneficiaries
                   (beneficiary_id, contact_id, name, account_number, bic, bank_name,
                    branch_code, beneficiary_type, status, country, currency,
                    email, phone, reference, tenant_id, screening_status)
                   VALUES ($1,$2,$3,$4,$5,$6,$7,$8,$9,$10,$11,$12,$13,$14,$15,$16)
                   RETURNING *""",
                beneficiary_id, contact_id, name, account_number,
                body.get("bic", ""), body.get("bank_name", ""), body.get("branch_code", ""),
                body.get("beneficiary_type", "INDIVIDUAL"),
                body.get("status", "ACTIVE"),
                body.get("country", "ZA"), body.get("currency", "ZAR"),
                body.get("email"), body.get("phone"), body.get("reference"),
                body.get("tenant_id", ""), body.get("screening_status", "CLEAR"),
            )
        return dict(row)
    return jsonify(run_async(_q())), 201


@app.route("/api/beneficiaries/<ben_id>", methods=["GET"])
def get_beneficiary(ben_id):
    async def _q():
        async with _pool.acquire() as conn:
            row = await conn.fetchrow(
                """SELECT b.*, c.name AS contact_name, c.email AS contact_email
                   FROM crm_beneficiaries b
                   LEFT JOIN crm_contacts c ON c.id = b.contact_id
                   WHERE b.id=$1 OR b.beneficiary_id=$2""",
                _try_uuid(ben_id), ben_id
            )
            if not row:
                return None
            data = dict(row)
            # Linked accounts
            accounts = await conn.fetch(
                """SELECT a.*, be.name AS bank_name, be.swift_bic
                   FROM crm_accounts a
                   LEFT JOIN crm_bank_entities be ON be.id = a.bank_entity_id
                   WHERE a.beneficiary_id=$1""",
                data["id"]
            )
            data["accounts"] = _rows_to_list(accounts)
            # Recent payments
            payments = await conn.fetch(
                "SELECT * FROM crm_payments WHERE beneficiary_id=$1 ORDER BY created_at DESC LIMIT 10",
                data["id"]
            )
            data["recent_payments"] = _rows_to_list(payments)
        return data
    result = run_async(_q())
    if not result:
        return _err("Beneficiary not found", 404)
    return jsonify(result)


@app.route("/api/beneficiaries/resolve", methods=["POST"])
def resolve_beneficiary():
    """Resolve a payment or instrument to a beneficiary entity."""
    body = request.get_json(force=True) or {}
    account_number = body.get("account_number", "")
    bic = body.get("bic", "")
    name = body.get("name", "")
    if not account_number and not name:
        return _err("Provide account_number or name for resolution")

    async def _q():
        async with _pool.acquire() as conn:
            # Try exact account + BIC match first
            if account_number and bic:
                row = await conn.fetchrow(
                    "SELECT * FROM crm_beneficiaries WHERE account_number=$1 AND bic=$2 AND status='ACTIVE'",
                    account_number, bic
                )
                if row:
                    return {"resolved": True, "match": "EXACT_ACCOUNT_BIC", "beneficiary": dict(row)}
            # Try account_number only
            if account_number:
                row = await conn.fetchrow(
                    "SELECT * FROM crm_beneficiaries WHERE account_number=$1 AND status='ACTIVE'",
                    account_number
                )
                if row:
                    return {"resolved": True, "match": "ACCOUNT_NUMBER", "beneficiary": dict(row)}
            # Try name fuzzy
            if name:
                rows = await conn.fetch(
                    "SELECT * FROM crm_beneficiaries WHERE name ILIKE $1 AND status='ACTIVE' LIMIT 5",
                    f"%{name}%"
                )
                if rows:
                    return {"resolved": True, "match": "NAME_FUZZY", "candidates": _rows_to_list(rows)}
        return {"resolved": False, "match": None, "beneficiary": None}
    return jsonify(run_async(_q()))


# ─────────────────────────── Accounts ───────────────────────────────────────

@app.route("/api/accounts", methods=["GET"])
def list_accounts():
    beneficiary_id = request.args.get("beneficiary_id", "")
    bank_entity_id = request.args.get("bank_entity_id", "")
    page = max(1, int(request.args.get("page", 1)))
    page_size = min(200, int(request.args.get("page_size", 50)))
    offset = (page - 1) * page_size

    async def _q():
        clauses = ["1=1"]
        params = []
        i = 1
        if beneficiary_id:
            clauses.append(f"a.beneficiary_id=${i}")
            params.append(_try_uuid(beneficiary_id))
            i += 1
        if bank_entity_id:
            clauses.append(f"a.bank_entity_id=${i}")
            params.append(_try_uuid(bank_entity_id))
            i += 1
        where = " AND ".join(clauses)
        async with _pool.acquire() as conn:
            total = await conn.fetchval(f"SELECT COUNT(*) FROM crm_accounts a WHERE {where}", *params)
            rows = await conn.fetch(
                f"""SELECT a.*, b.name AS beneficiary_name, be.name AS bank_name, be.swift_bic
                    FROM crm_accounts a
                    LEFT JOIN crm_beneficiaries b ON b.id=a.beneficiary_id
                    LEFT JOIN crm_bank_entities be ON be.id=a.bank_entity_id
                    WHERE {where}
                    ORDER BY a.created_at DESC LIMIT ${i} OFFSET ${i+1}""",
                *params, page_size, offset
            )
        return {"total": total, "page": page, "page_size": page_size, "data": _rows_to_list(rows)}
    return jsonify(run_async(_q()))


@app.route("/api/accounts", methods=["POST"])
def create_account():
    body = request.get_json(force=True) or {}
    beneficiary_id = body.get("beneficiary_id", "")
    account_number = body.get("account_number", "").strip()
    if not beneficiary_id or not account_number:
        return _err("beneficiary_id and account_number are required")

    async def _q():
        async with _pool.acquire() as conn:
            row = await conn.fetchrow(
                """INSERT INTO crm_accounts
                   (beneficiary_id, account_number, account_type, currency, bank_entity_id,
                    iban, bic, routing_number, is_primary)
                   VALUES ($1,$2,$3,$4,$5,$6,$7,$8,$9) RETURNING *""",
                _try_uuid(beneficiary_id), account_number,
                body.get("account_type", "CURRENT"),
                body.get("currency", "ZAR"),
                _try_uuid(body.get("bank_entity_id")) if body.get("bank_entity_id") else None,
                body.get("iban"), body.get("bic"), body.get("routing_number"),
                body.get("is_primary", False),
            )
        return dict(row)
    return jsonify(run_async(_q())), 201


# ─────────────────────────── Bank Entities ──────────────────────────────────

@app.route("/api/banks", methods=["GET"])
def list_banks():
    q = request.args.get("q", "")
    country = request.args.get("country", "")
    region = request.args.get("region", "")
    tier = request.args.get("tier", "")
    page = max(1, int(request.args.get("page", 1)))
    page_size = min(500, int(request.args.get("page_size", 100)))
    offset = (page - 1) * page_size

    async def _q():
        clauses = ["1=1"]
        params = []
        i = 1
        if q:
            clauses.append(f"(name ILIKE ${i} OR swift_bic ILIKE ${i} OR short_name ILIKE ${i})")
            params.append(f"%{q}%")
            i += 1
        if country:
            clauses.append(f"country = ${i}")
            params.append(country)
            i += 1
        if region:
            clauses.append(f"region = ${i}")
            params.append(region)
            i += 1
        if tier:
            clauses.append(f"tier = ${i}")
            params.append(tier)
            i += 1
        where = " AND ".join(clauses)
        async with _pool.acquire() as conn:
            total = await conn.fetchval(f"SELECT COUNT(*) FROM crm_bank_entities WHERE {where}", *params)
            rows = await conn.fetch(
                f"SELECT * FROM crm_bank_entities WHERE {where} ORDER BY name ASC LIMIT ${i} OFFSET ${i+1}",
                *params, page_size, offset
            )
        return {"total": total, "page": page, "page_size": page_size, "data": _rows_to_list(rows)}
    return jsonify(run_async(_q()))


@app.route("/api/banks/<bank_id>", methods=["GET"])
def get_bank(bank_id):
    async def _q():
        async with _pool.acquire() as conn:
            row = await conn.fetchrow(
                "SELECT * FROM crm_bank_entities WHERE id=$1 OR swift_bic=$2",
                _try_uuid(bank_id), bank_id
            )
            if not row:
                return None
            data = dict(row)
            # Linked beneficiaries count
            data["beneficiary_count"] = await conn.fetchval(
                """SELECT COUNT(*) FROM crm_beneficiaries WHERE bic=$1""", data.get("swift_bic", "")
            )
            # Linked corridors
            corridors = await conn.fetch(
                """SELECT * FROM crm_corridor_links
                   WHERE source_bank_id=$1 OR dest_bank_id=$1
                   ORDER BY created_at DESC LIMIT 20""",
                data["id"]
            )
            data["corridors"] = _rows_to_list(corridors)
        return data
    result = run_async(_q())
    if not result:
        return _err("Bank entity not found", 404)
    return jsonify(result)


@app.route("/api/banks", methods=["POST"])
def create_bank():
    body = request.get_json(force=True) or {}
    name = body.get("name", "").strip()
    if not name:
        return _err("name is required")

    async def _q():
        async with _pool.acquire() as conn:
            row = await conn.fetchrow(
                """INSERT INTO crm_bank_entities
                   (name, short_name, swift_bic, country, region, tier, license_number,
                    regulatory_body, entity_type, rails, contact_email, contact_phone, website)
                   VALUES ($1,$2,$3,$4,$5,$6,$7,$8,$9,$10,$11,$12,$13) RETURNING *""",
                name, body.get("short_name"), body.get("swift_bic"),
                body.get("country"), body.get("region"), body.get("tier"),
                body.get("license_number"), body.get("regulatory_body"),
                body.get("entity_type", "BANK"),
                body.get("rails", []),
                body.get("contact_email"), body.get("contact_phone"), body.get("website"),
            )
        return dict(row)
    return jsonify(run_async(_q())), 201


# ─────────────────────────── Institutions ───────────────────────────────────

@app.route("/api/institutions", methods=["GET"])
def list_institutions():
    q = request.args.get("q", "")
    country = request.args.get("country", "")
    inst_type = request.args.get("type", "")

    async def _q():
        clauses = ["1=1"]
        params = []
        i = 1
        if q:
            clauses.append(f"(name ILIKE ${i} OR bic ILIKE ${i})")
            params.append(f"%{q}%")
            i += 1
        if country:
            clauses.append(f"country=${i}")
            params.append(country)
            i += 1
        if inst_type:
            clauses.append(f"institution_type=${i}")
            params.append(inst_type)
            i += 1
        where = " AND ".join(clauses)
        async with _pool.acquire() as conn:
            rows = await conn.fetch(f"SELECT * FROM crm_institutions WHERE {where} ORDER BY name ASC", *params)
        return _rows_to_list(rows)
    return jsonify(run_async(_q()))


@app.route("/api/institutions", methods=["POST"])
def create_institution():
    body = request.get_json(force=True) or {}
    name = body.get("name", "").strip()
    if not name:
        return _err("name is required")

    async def _q():
        async with _pool.acquire() as conn:
            row = await conn.fetchrow(
                """INSERT INTO crm_institutions (name, institution_type, country, region, website, contact_email, bic)
                   VALUES ($1,$2,$3,$4,$5,$6,$7) RETURNING *""",
                name, body.get("institution_type", "CENTRAL_BANK"),
                body.get("country"), body.get("region"),
                body.get("website"), body.get("contact_email"), body.get("bic"),
            )
        return dict(row)
    return jsonify(run_async(_q())), 201


# ─────────────────────────── Topology Corridors ─────────────────────────────

@app.route("/api/corridors", methods=["GET"])
def list_corridors():
    source_region = request.args.get("source_region", "")
    dest_region = request.args.get("dest_region", "")
    status = request.args.get("status", "")
    page = max(1, int(request.args.get("page", 1)))
    page_size = min(200, int(request.args.get("page_size", 50)))
    offset = (page - 1) * page_size

    async def _q():
        clauses = ["1=1"]
        params = []
        i = 1
        if source_region:
            clauses.append(f"source_region=${i}")
            params.append(source_region)
            i += 1
        if dest_region:
            clauses.append(f"dest_region=${i}")
            params.append(dest_region)
            i += 1
        if status:
            clauses.append(f"corridor_status=${i}")
            params.append(status)
            i += 1
        where = " AND ".join(clauses)
        async with _pool.acquire() as conn:
            total = await conn.fetchval(f"SELECT COUNT(*) FROM crm_corridor_links WHERE {where}", *params)
            rows = await conn.fetch(
                f"""SELECT cl.*, sb.name AS source_bank_name, sb.swift_bic AS source_bic,
                           db.name AS dest_bank_name, db.swift_bic AS dest_bic
                    FROM crm_corridor_links cl
                    LEFT JOIN crm_bank_entities sb ON sb.id=cl.source_bank_id
                    LEFT JOIN crm_bank_entities db ON db.id=cl.dest_bank_id
                    WHERE {where}
                    ORDER BY cl.created_at DESC LIMIT ${i} OFFSET ${i+1}""",
                *params, page_size, offset
            )
        return {"total": total, "page": page, "page_size": page_size, "data": _rows_to_list(rows)}
    return jsonify(run_async(_q()))


@app.route("/api/corridors", methods=["POST"])
def create_corridor():
    body = request.get_json(force=True) or {}
    source_region = body.get("source_region", "").strip()
    dest_region = body.get("dest_region", "").strip()
    if not source_region or not dest_region:
        return _err("source_region and dest_region are required")

    async def _q():
        corridor_id = f"CRR-{uuid.uuid4().hex[:8].upper()}"
        async with _pool.acquire() as conn:
            row = await conn.fetchrow(
                """INSERT INTO crm_corridor_links
                   (corridor_id, source_region, dest_region, source_bank_id, dest_bank_id,
                    correspondent_chain, corridor_status, currency_pairs, settlement_type, cut_off_time)
                   VALUES ($1,$2,$3,$4,$5,$6,$7,$8,$9,$10) RETURNING *""",
                corridor_id, source_region, dest_region,
                _try_uuid(body.get("source_bank_id")) if body.get("source_bank_id") else None,
                _try_uuid(body.get("dest_bank_id")) if body.get("dest_bank_id") else None,
                json.dumps(body.get("correspondent_chain", [])),
                body.get("corridor_status", "LIVE"),
                body.get("currency_pairs", []),
                body.get("settlement_type", "RTGS"),
                body.get("cut_off_time"),
            )
        return dict(row)
    return jsonify(run_async(_q())), 201


# ─────────────────────────── Instruments ────────────────────────────────────

@app.route("/api/instruments", methods=["GET"])
def list_instruments():
    instrument_type = request.args.get("type", "")
    beneficiary_id = request.args.get("beneficiary_id", "")
    status = request.args.get("status", "")
    page = max(1, int(request.args.get("page", 1)))
    page_size = min(200, int(request.args.get("page_size", 50)))
    offset = (page - 1) * page_size

    async def _q():
        clauses = ["1=1"]
        params = []
        i = 1
        if instrument_type:
            clauses.append(f"i.instrument_type=${i}")
            params.append(instrument_type)
            i += 1
        if beneficiary_id:
            clauses.append(f"i.beneficiary_id=${i}")
            params.append(_try_uuid(beneficiary_id))
            i += 1
        if status:
            clauses.append(f"i.status=${i}")
            params.append(status)
            i += 1
        where = " AND ".join(clauses)
        async with _pool.acquire() as conn:
            total = await conn.fetchval(f"SELECT COUNT(*) FROM crm_instruments i WHERE {where}", *params)
            rows = await conn.fetch(
                f"""SELECT i.*, be.name AS issuer_name, b.name AS beneficiary_name
                    FROM crm_instruments i
                    LEFT JOIN crm_bank_entities be ON be.id=i.issuer_entity_id
                    LEFT JOIN crm_beneficiaries b ON b.id=i.beneficiary_id
                    WHERE {where}
                    ORDER BY i.created_at DESC LIMIT ${i} OFFSET ${i+1}""",
                *params, page_size, offset
            )
        return {"total": total, "page": page, "page_size": page_size, "data": _rows_to_list(rows)}
    return jsonify(run_async(_q()))


@app.route("/api/instruments", methods=["POST"])
def create_instrument():
    body = request.get_json(force=True) or {}
    name = body.get("name", "").strip()
    instrument_type = body.get("instrument_type", "").strip()
    beneficiary_id = body.get("beneficiary_id", "").strip()
    if not name or not instrument_type or not beneficiary_id:
        return _err("name, instrument_type, and beneficiary_id are required")

    async def _q():
        instrument_id = f"INS-{uuid.uuid4().hex[:8].upper()}"
        async with _pool.acquire() as conn:
            row = await conn.fetchrow(
                """INSERT INTO crm_instruments
                   (instrument_id, name, instrument_type, issuer_entity_id, beneficiary_id,
                    currency, face_value, maturity_date, isin, status)
                   VALUES ($1,$2,$3,$4,$5,$6,$7,$8,$9,$10) RETURNING *""",
                instrument_id, name, instrument_type,
                _try_uuid(body.get("issuer_entity_id")) if body.get("issuer_entity_id") else None,
                _try_uuid(beneficiary_id),
                body.get("currency", "ZAR"), body.get("face_value"),
                body.get("maturity_date"), body.get("isin"),
                body.get("status", "ACTIVE"),
            )
        return dict(row)
    return jsonify(run_async(_q())), 201


# ─────────────────────────── Payments ───────────────────────────────────────

@app.route("/api/payments", methods=["GET"])
def list_payments():
    beneficiary_id = request.args.get("beneficiary_id", "")
    status = request.args.get("status", "")
    payment_type = request.args.get("type", "")
    page = max(1, int(request.args.get("page", 1)))
    page_size = min(200, int(request.args.get("page_size", 50)))
    offset = (page - 1) * page_size

    async def _q():
        clauses = ["1=1"]
        params = []
        i = 1
        if beneficiary_id:
            clauses.append(f"p.beneficiary_id=${i}")
            params.append(_try_uuid(beneficiary_id))
            i += 1
        if status:
            clauses.append(f"p.status=${i}")
            params.append(status)
            i += 1
        if payment_type:
            clauses.append(f"p.payment_type=${i}")
            params.append(payment_type)
            i += 1
        where = " AND ".join(clauses)
        async with _pool.acquire() as conn:
            total = await conn.fetchval(f"SELECT COUNT(*) FROM crm_payments p WHERE {where}", *params)
            rows = await conn.fetch(
                f"""SELECT p.*, b.name AS beneficiary_name, b.account_number
                    FROM crm_payments p
                    LEFT JOIN crm_beneficiaries b ON b.id=p.beneficiary_id
                    WHERE {where}
                    ORDER BY p.created_at DESC LIMIT ${i} OFFSET ${i+1}""",
                *params, page_size, offset
            )
        return {"total": total, "page": page, "page_size": page_size, "data": _rows_to_list(rows)}
    return jsonify(run_async(_q()))


@app.route("/api/payments", methods=["POST"])
def create_payment():
    """Create a payment — every payment MUST resolve to a beneficiary."""
    body = request.get_json(force=True) or {}
    beneficiary_id = body.get("beneficiary_id", "").strip()
    amount = body.get("amount")
    if not beneficiary_id:
        return _err("beneficiary_id is required — every payment must resolve to a beneficiary")
    if amount is None:
        return _err("amount is required")
    try:
        amount = float(amount)
    except (ValueError, TypeError):
        return _err("amount must be numeric")
    if amount <= 0:
        return _err("amount must be positive")

    async def _q():
        payment_ref = f"PAY-{uuid.uuid4().hex[:10].upper()}"
        async with _pool.acquire() as conn:
            # Verify beneficiary exists
            ben = await conn.fetchrow("SELECT id FROM crm_beneficiaries WHERE id=$1", _try_uuid(beneficiary_id))
            if not ben:
                raise ValueError(f"Beneficiary {beneficiary_id} not found")
            row = await conn.fetchrow(
                """INSERT INTO crm_payments
                   (payment_ref, beneficiary_id, instrument_id, corridor_id, amount, currency,
                    status, payment_type, value_date, settlement_date, narrative)
                   VALUES ($1,$2,$3,$4,$5,$6,$7,$8,$9,$10,$11) RETURNING *""",
                payment_ref, _try_uuid(beneficiary_id),
                _try_uuid(body.get("instrument_id")) if body.get("instrument_id") else None,
                _try_uuid(body.get("corridor_id")) if body.get("corridor_id") else None,
                amount, body.get("currency", "ZAR"),
                body.get("status", "PENDING"),
                body.get("payment_type", "EFT"),
                body.get("value_date"), body.get("settlement_date"),
                body.get("narrative"),
            )
            # Update beneficiary stats
            await conn.execute(
                """UPDATE crm_beneficiaries
                   SET payment_count = payment_count + 1,
                       total_paid_zar = total_paid_zar + $1,
                       last_payment_at = NOW(), updated_at = NOW()
                   WHERE id = $2""",
                amount, _try_uuid(beneficiary_id)
            )
        return dict(row)
    try:
        result = run_async(_q())
        return jsonify(result), 201
    except ValueError as e:
        return _err(str(e), 404)


# ─────────────────────────── Pipelines ──────────────────────────────────────

@app.route("/api/pipelines/stages", methods=["GET"])
def list_pipeline_stages():
    pipeline_name = request.args.get("pipeline", "DEFAULT")

    async def _q():
        async with _pool.acquire() as conn:
            rows = await conn.fetch(
                "SELECT * FROM crm_pipeline_stages WHERE pipeline_name=$1 ORDER BY position ASC",
                pipeline_name
            )
        return _rows_to_list(rows)
    return jsonify(run_async(_q()))


@app.route("/api/pipelines/deals", methods=["GET"])
def list_deals():
    stage_id = request.args.get("stage_id", "")
    status = request.args.get("status", "")
    owner = request.args.get("owner", "")
    page = max(1, int(request.args.get("page", 1)))
    page_size = min(200, int(request.args.get("page_size", 50)))
    offset = (page - 1) * page_size

    async def _q():
        clauses = ["1=1"]
        params = []
        i = 1
        if stage_id:
            clauses.append(f"d.stage_id=${i}")
            params.append(_try_uuid(stage_id))
            i += 1
        if status:
            clauses.append(f"d.status=${i}")
            params.append(status)
            i += 1
        if owner:
            clauses.append(f"d.owner_m365_id=${i}")
            params.append(owner)
            i += 1
        where = " AND ".join(clauses)
        async with _pool.acquire() as conn:
            total = await conn.fetchval(f"SELECT COUNT(*) FROM crm_pipeline_deals d WHERE {where}", *params)
            rows = await conn.fetch(
                f"""SELECT d.*, s.name AS stage_name, s.stage_type,
                           c.name AS contact_name, b.name AS beneficiary_name
                    FROM crm_pipeline_deals d
                    JOIN crm_pipeline_stages s ON s.id=d.stage_id
                    LEFT JOIN crm_contacts c ON c.id=d.contact_id
                    LEFT JOIN crm_beneficiaries b ON b.id=d.beneficiary_id
                    WHERE {where}
                    ORDER BY d.updated_at DESC LIMIT ${i} OFFSET ${i+1}""",
                *params, page_size, offset
            )
        return {"total": total, "page": page, "page_size": page_size, "data": _rows_to_list(rows)}
    return jsonify(run_async(_q()))


@app.route("/api/pipelines/deals", methods=["POST"])
def create_deal():
    body = request.get_json(force=True) or {}
    title = body.get("title", "").strip()
    stage_id = body.get("stage_id", "").strip()
    if not title or not stage_id:
        return _err("title and stage_id are required")

    async def _q():
        deal_ref = f"DEAL-{uuid.uuid4().hex[:8].upper()}"
        async with _pool.acquire() as conn:
            row = await conn.fetchrow(
                """INSERT INTO crm_pipeline_deals
                   (deal_ref, title, contact_id, beneficiary_id, stage_id, value, currency,
                    probability, expected_close, owner_m365_id, status, notes)
                   VALUES ($1,$2,$3,$4,$5,$6,$7,$8,$9,$10,$11,$12) RETURNING *""",
                deal_ref, title,
                _try_uuid(body.get("contact_id")) if body.get("contact_id") else None,
                _try_uuid(body.get("beneficiary_id")) if body.get("beneficiary_id") else None,
                _try_uuid(stage_id),
                body.get("value", 0), body.get("currency", "ZAR"),
                body.get("probability", 0), body.get("expected_close"),
                body.get("owner_m365_id"), body.get("status", "OPEN"), body.get("notes"),
            )
        return dict(row)
    return jsonify(run_async(_q())), 201


@app.route("/api/pipelines/deals/<deal_id>", methods=["PATCH"])
def update_deal(deal_id):
    body = request.get_json(force=True) or {}
    allowed = ["title", "stage_id", "value", "probability", "expected_close", "status", "notes", "owner_m365_id"]
    updates = {k: v for k, v in body.items() if k in allowed}
    if not updates:
        return _err("No valid fields to update")

    async def _q():
        set_clauses = [f"{k}=${i+1}" for i, k in enumerate(updates.keys())]
        params = list(updates.values()) + [_try_uuid(deal_id)]
        async with _pool.acquire() as conn:
            row = await conn.fetchrow(
                f"UPDATE crm_pipeline_deals SET {', '.join(set_clauses)}, updated_at=NOW() WHERE id=${len(params)} RETURNING *",
                *params
            )
        return dict(row) if row else None
    result = run_async(_q())
    if not result:
        return _err("Deal not found", 404)
    return jsonify(result)


# ─────────────────────────── Revenue ────────────────────────────────────────

@app.route("/api/revenue", methods=["GET"])
def list_revenue():
    revenue_type = request.args.get("type", "")
    status = request.args.get("status", "")
    page = max(1, int(request.args.get("page", 1)))
    page_size = min(200, int(request.args.get("page_size", 50)))
    offset = (page - 1) * page_size

    async def _q():
        clauses = ["1=1"]
        params = []
        i = 1
        if revenue_type:
            clauses.append(f"r.revenue_type=${i}")
            params.append(revenue_type)
            i += 1
        if status:
            clauses.append(f"r.status=${i}")
            params.append(status)
            i += 1
        where = " AND ".join(clauses)
        async with _pool.acquire() as conn:
            total = await conn.fetchval(f"SELECT COUNT(*) FROM crm_revenue_records r WHERE {where}", *params)
            rows = await conn.fetch(
                f"""SELECT r.*, b.name AS beneficiary_name, d.title AS deal_title
                    FROM crm_revenue_records r
                    LEFT JOIN crm_beneficiaries b ON b.id=r.beneficiary_id
                    LEFT JOIN crm_pipeline_deals d ON d.id=r.deal_id
                    WHERE {where}
                    ORDER BY r.created_at DESC LIMIT ${i} OFFSET ${i+1}""",
                *params, page_size, offset
            )
        return {"total": total, "page": page, "page_size": page_size, "data": _rows_to_list(rows)}
    return jsonify(run_async(_q()))


@app.route("/api/revenue", methods=["POST"])
def create_revenue():
    body = request.get_json(force=True) or {}
    amount = body.get("amount")
    beneficiary_id = body.get("beneficiary_id", "").strip()
    if amount is None or not beneficiary_id:
        return _err("amount and beneficiary_id are required")

    async def _q():
        revenue_ref = f"REV-{uuid.uuid4().hex[:8].upper()}"
        async with _pool.acquire() as conn:
            row = await conn.fetchrow(
                """INSERT INTO crm_revenue_records
                   (revenue_ref, deal_id, contact_id, beneficiary_id, amount, currency,
                    revenue_type, period_start, period_end, recognition_date, status, notes)
                   VALUES ($1,$2,$3,$4,$5,$6,$7,$8,$9,$10,$11,$12) RETURNING *""",
                revenue_ref,
                _try_uuid(body.get("deal_id")) if body.get("deal_id") else None,
                _try_uuid(body.get("contact_id")) if body.get("contact_id") else None,
                _try_uuid(beneficiary_id),
                float(amount), body.get("currency", "ZAR"),
                body.get("revenue_type", "FEE"),
                body.get("period_start"), body.get("period_end"),
                body.get("recognition_date"), body.get("status", "RECOGNIZED"),
                body.get("notes"),
            )
        return dict(row)
    return jsonify(run_async(_q())), 201


@app.route("/api/revenue/summary", methods=["GET"])
def revenue_summary():
    async def _q():
        async with _pool.acquire() as conn:
            rows = await conn.fetch(
                """SELECT revenue_type, currency, status,
                          COUNT(*) AS record_count, SUM(amount) AS total_amount
                   FROM crm_revenue_records
                   GROUP BY revenue_type, currency, status
                   ORDER BY total_amount DESC"""
            )
        return _rows_to_list(rows)
    return jsonify(run_async(_q()))


# ─────────────────────────── ESSL ───────────────────────────────────────────

@app.route("/api/essl", methods=["GET"])
def list_essl():
    lifecycle_stage = request.args.get("lifecycle_stage", "")
    status = request.args.get("status", "")
    beneficiary_id = request.args.get("beneficiary_id", "")
    page = max(1, int(request.args.get("page", 1)))
    page_size = min(200, int(request.args.get("page_size", 50)))
    offset = (page - 1) * page_size

    async def _q():
        clauses = ["1=1"]
        params = []
        i = 1
        if lifecycle_stage:
            clauses.append(f"e.lifecycle_stage=${i}")
            params.append(lifecycle_stage)
            i += 1
        if status:
            clauses.append(f"e.status=${i}")
            params.append(status)
            i += 1
        if beneficiary_id:
            clauses.append(f"e.beneficiary_id=${i}")
            params.append(_try_uuid(beneficiary_id))
            i += 1
        where = " AND ".join(clauses)
        async with _pool.acquire() as conn:
            total = await conn.fetchval(f"SELECT COUNT(*) FROM crm_essl_records e WHERE {where}", *params)
            rows = await conn.fetch(
                f"""SELECT e.*, b.name AS beneficiary_name, ins.name AS instrument_name
                    FROM crm_essl_records e
                    LEFT JOIN crm_beneficiaries b ON b.id=e.beneficiary_id
                    LEFT JOIN crm_instruments ins ON ins.id=e.instrument_id
                    WHERE {where}
                    ORDER BY e.created_at DESC LIMIT ${i} OFFSET ${i+1}""",
                *params, page_size, offset
            )
        return {"total": total, "page": page, "page_size": page_size, "data": _rows_to_list(rows)}
    return jsonify(run_async(_q()))


@app.route("/api/essl", methods=["POST"])
def create_essl():
    body = request.get_json(force=True) or {}
    beneficiary_id = body.get("beneficiary_id", "").strip()
    settlement_type = body.get("settlement_type", "DVP").strip()
    if not beneficiary_id:
        return _err("beneficiary_id is required — ESSL records must resolve to a beneficiary")

    async def _q():
        essl_ref = f"ESSL-{uuid.uuid4().hex[:8].upper()}"
        async with _pool.acquire() as conn:
            ben = await conn.fetchrow("SELECT id FROM crm_beneficiaries WHERE id=$1", _try_uuid(beneficiary_id))
            if not ben:
                raise ValueError(f"Beneficiary {beneficiary_id} not found")
            row = await conn.fetchrow(
                """INSERT INTO crm_essl_records
                   (essl_ref, instrument_id, beneficiary_id, corridor_id, lifecycle_stage,
                    settlement_type, trade_date, settlement_date, amount, currency,
                    counterparty_bic, csd_reference, status)
                   VALUES ($1,$2,$3,$4,$5,$6,$7,$8,$9,$10,$11,$12,$13) RETURNING *""",
                essl_ref,
                _try_uuid(body.get("instrument_id")) if body.get("instrument_id") else None,
                _try_uuid(beneficiary_id),
                _try_uuid(body.get("corridor_id")) if body.get("corridor_id") else None,
                body.get("lifecycle_stage", "INITIATED"),
                settlement_type,
                body.get("trade_date"), body.get("settlement_date"),
                body.get("amount"), body.get("currency", "ZAR"),
                body.get("counterparty_bic"), body.get("csd_reference"),
                body.get("status", "PENDING"),
            )
        return dict(row)
    try:
        return jsonify(run_async(_q())), 201
    except ValueError as e:
        return _err(str(e), 404)


@app.route("/api/essl/<essl_id>", methods=["PATCH"])
def update_essl(essl_id):
    body = request.get_json(force=True) or {}
    allowed = ["lifecycle_stage", "status", "settlement_date", "csd_reference"]
    updates = {k: v for k, v in body.items() if k in allowed}
    if not updates:
        return _err("No valid fields to update")

    async def _q():
        set_clauses = [f"{k}=${i+1}" for i, k in enumerate(updates.keys())]
        params = list(updates.values()) + [_try_uuid(essl_id)]
        async with _pool.acquire() as conn:
            row = await conn.fetchrow(
                f"UPDATE crm_essl_records SET {', '.join(set_clauses)}, updated_at=NOW() WHERE id=${len(params)} RETURNING *",
                *params
            )
        return dict(row) if row else None
    result = run_async(_q())
    if not result:
        return _err("ESSL record not found", 404)
    return jsonify(result)


# ─────────────────────────── Liquidity Positions ────────────────────────────

@app.route("/api/liquidity", methods=["GET"])
def list_liquidity():
    bank_entity_id = request.args.get("bank_entity_id", "")
    corridor_id = request.args.get("corridor_id", "")
    currency = request.args.get("currency", "")
    position_type = request.args.get("type", "")
    page = max(1, int(request.args.get("page", 1)))
    page_size = min(200, int(request.args.get("page_size", 50)))
    offset = (page - 1) * page_size

    async def _q():
        clauses = ["1=1"]
        params = []
        i = 1
        if bank_entity_id:
            clauses.append(f"lp.bank_entity_id=${i}")
            params.append(_try_uuid(bank_entity_id))
            i += 1
        if corridor_id:
            clauses.append(f"lp.corridor_id=${i}")
            params.append(_try_uuid(corridor_id))
            i += 1
        if currency:
            clauses.append(f"lp.currency=${i}")
            params.append(currency)
            i += 1
        if position_type:
            clauses.append(f"lp.position_type=${i}")
            params.append(position_type)
            i += 1
        where = " AND ".join(clauses)
        async with _pool.acquire() as conn:
            total = await conn.fetchval(f"SELECT COUNT(*) FROM crm_liquidity_positions lp WHERE {where}", *params)
            rows = await conn.fetch(
                f"""SELECT lp.*, be.name AS bank_name, be.swift_bic,
                           b.name AS beneficiary_name
                    FROM crm_liquidity_positions lp
                    LEFT JOIN crm_bank_entities be ON be.id=lp.bank_entity_id
                    LEFT JOIN crm_beneficiaries b ON b.id=lp.beneficiary_id
                    WHERE {where}
                    ORDER BY lp.as_at DESC LIMIT ${i} OFFSET ${i+1}""",
                *params, page_size, offset
            )
        return {"total": total, "page": page, "page_size": page_size, "data": _rows_to_list(rows)}
    return jsonify(run_async(_q()))


@app.route("/api/liquidity", methods=["POST"])
def create_liquidity_position():
    body = request.get_json(force=True) or {}
    currency = body.get("currency", "").strip()
    if not currency:
        return _err("currency is required")

    async def _q():
        position_ref = f"LIQ-{uuid.uuid4().hex[:8].upper()}"
        async with _pool.acquire() as conn:
            row = await conn.fetchrow(
                """INSERT INTO crm_liquidity_positions
                   (position_ref, bank_entity_id, corridor_id, beneficiary_id, currency,
                    nostro_balance, vostro_balance, available_credit, intraday_limit,
                    utilization_pct, position_type)
                   VALUES ($1,$2,$3,$4,$5,$6,$7,$8,$9,$10,$11) RETURNING *""",
                position_ref,
                _try_uuid(body.get("bank_entity_id")) if body.get("bank_entity_id") else None,
                _try_uuid(body.get("corridor_id")) if body.get("corridor_id") else None,
                _try_uuid(body.get("beneficiary_id")) if body.get("beneficiary_id") else None,
                currency,
                body.get("nostro_balance", 0), body.get("vostro_balance", 0),
                body.get("available_credit", 0), body.get("intraday_limit", 0),
                body.get("utilization_pct", 0), body.get("position_type", "NOSTRO"),
            )
        return dict(row)
    return jsonify(run_async(_q())), 201


@app.route("/api/liquidity/summary", methods=["GET"])
def liquidity_summary():
    async def _q():
        async with _pool.acquire() as conn:
            rows = await conn.fetch(
                """SELECT currency, position_type,
                          COUNT(*) AS positions,
                          SUM(nostro_balance) AS total_nostro,
                          SUM(vostro_balance) AS total_vostro,
                          SUM(available_credit) AS total_available,
                          AVG(utilization_pct) AS avg_utilization
                   FROM crm_liquidity_positions
                   GROUP BY currency, position_type
                   ORDER BY currency, position_type"""
            )
        return _rows_to_list(rows)
    return jsonify(run_async(_q()))


# ─────────────────────────── Users ──────────────────────────────────────────

@app.route("/api/users", methods=["GET"])
def list_crm_users():
    q = request.args.get("q", "")
    page = max(1, int(request.args.get("page", 1)))
    page_size = min(200, int(request.args.get("page_size", 50)))
    offset = (page - 1) * page_size

    async def _q():
        clauses = ["1=1"]
        params = []
        i = 1
        if q:
            clauses.append(f"(display_name ILIKE ${i} OR email ILIKE ${i} OR job_title ILIKE ${i})")
            params.append(f"%{q}%")
            i += 1
        where = " AND ".join(clauses)
        async with _pool.acquire() as conn:
            total = await conn.fetchval(f"SELECT COUNT(*) FROM crm_m365_users WHERE {where}", *params)
            rows = await conn.fetch(
                f"""SELECT u.*, c.name AS contact_name
                    FROM crm_m365_users u
                    LEFT JOIN crm_contacts c ON c.id=u.contact_id
                    WHERE {where}
                    ORDER BY u.display_name ASC LIMIT ${i} OFFSET ${i+1}""",
                *params, page_size, offset
            )
        return {"total": total, "page": page, "page_size": page_size, "data": _rows_to_list(rows)}
    return jsonify(run_async(_q()))


@app.route("/api/users/sync-m365", methods=["POST"])
def sync_m365_users():
    """Sync users from Microsoft 365 AAD into the CRM."""
    started_at = _now_iso()

    async def _q(m365_users_list):
        synced = 0
        async with _pool.acquire() as conn:
            for u in m365_users_list:
                m365_id = u.get("id", "")
                if not m365_id:
                    continue
                await conn.execute(
                    """INSERT INTO crm_m365_users
                       (m365_user_id, display_name, email, job_title, department, office_location, account_enabled, synced_at)
                       VALUES ($1,$2,$3,$4,$5,$6,$7,NOW())
                       ON CONFLICT (m365_user_id) DO UPDATE
                       SET display_name=EXCLUDED.display_name,
                           email=EXCLUDED.email,
                           job_title=EXCLUDED.job_title,
                           department=EXCLUDED.department,
                           office_location=EXCLUDED.office_location,
                           account_enabled=EXCLUDED.account_enabled,
                           synced_at=NOW()""",
                    m365_id, u.get("displayName"), u.get("mail") or u.get("userPrincipalName"),
                    u.get("jobTitle"), u.get("department"), u.get("officeLocation"),
                    u.get("accountEnabled", True),
                )
                synced += 1
            await conn.execute(
                """INSERT INTO crm_m365_sync_log (sync_type, status, records_synced, started_at, finished_at)
                   VALUES ('USERS', 'OK', $1, $2, NOW())""",
                synced, started_at
            )
        return synced

    token = _get_graph_token()
    graph_result = _graph_get("/users?$select=id,displayName,mail,userPrincipalName,jobTitle,department,officeLocation,accountEnabled&$top=999", token)
    if "error" in graph_result:
        return jsonify({"status": "error", "message": graph_result.get("message", "Graph API failed")}), 502
    users = graph_result.get("value", [])
    synced_count = run_async(_q(users))
    return jsonify({"status": "ok", "synced": synced_count, "as_at": _now_iso()})


# ─────────────────────────── Microsoft 365 ──────────────────────────────────

@app.route("/api/m365/users", methods=["GET"])
def m365_users():
    token = _get_graph_token()
    top = min(999, int(request.args.get("top", 100)))
    data = _graph_get(f"/users?$select=id,displayName,mail,userPrincipalName,jobTitle,department&$top={top}", token)
    return jsonify(data)


@app.route("/api/m365/users/<user_id>", methods=["GET"])
def m365_user_detail(user_id):
    token = _get_graph_token()
    return jsonify(_graph_get(f"/users/{user_id}", token))


@app.route("/api/m365/teams", methods=["GET"])
def m365_teams():
    token = _get_graph_token()
    return jsonify(_graph_get("/teams?$top=50", token))


@app.route("/api/m365/teams/<team_id>/channels", methods=["GET"])
def m365_team_channels(team_id):
    token = _get_graph_token()
    return jsonify(_graph_get(f"/teams/{team_id}/channels", token))


@app.route("/api/m365/me/calendar", methods=["GET"])
def m365_calendar():
    token = _get_graph_token()
    return jsonify(_graph_get("/users?$select=id,displayName,mail&$top=1", token))  # Calendar via delegated; app uses shared mailbox


@app.route("/api/m365/calendar/<user_id>/events", methods=["GET"])
def m365_user_calendar(user_id):
    token = _get_graph_token()
    top = min(50, int(request.args.get("top", 20)))
    return jsonify(_graph_get(f"/users/{user_id}/events?$top={top}&$select=id,subject,start,end,organizer,attendees", token))


@app.route("/api/m365/mail/<user_id>/messages", methods=["GET"])
def m365_mail(user_id):
    token = _get_graph_token()
    top = min(50, int(request.args.get("top", 20)))
    return jsonify(_graph_get(f"/users/{user_id}/messages?$top={top}&$select=id,subject,from,receivedDateTime,isRead", token))


@app.route("/api/m365/sharepoint/sites", methods=["GET"])
def m365_sharepoint_sites():
    token = _get_graph_token()
    return jsonify(_graph_get("/sites?search=&$top=50", token))


@app.route("/api/m365/groups", methods=["GET"])
def m365_groups():
    token = _get_graph_token()
    return jsonify(_graph_get("/groups?$select=id,displayName,description,mail,groupTypes&$top=100", token))


# ─────────────────────────── Utility helpers ────────────────────────────────

def _try_uuid(val: Any) -> Optional[uuid.UUID]:
    """Safely convert a value to UUID, returning None if invalid."""
    if val is None:
        return None
    if isinstance(val, uuid.UUID):
        return val
    try:
        return uuid.UUID(str(val))
    except (ValueError, AttributeError):
        return None


@app.errorhandler(Exception)
def handle_exception(e):
    log.exception("Unhandled error: %s", e)
    return jsonify({"error": "internal_error", "message": str(e)}), 500


# ─────────────────────────── Startup ────────────────────────────────────────

def _startup():
    global _pool
    log.info("CRM Portal starting — connecting to korenet_crm PostgreSQL...")
    try:
        _pool = run_async(_init_pool())
    except RuntimeError as exc:
        log.critical("STARTUP FAILURE — PostgreSQL unavailable: %s", exc)
        sys.exit(1)

    try:
        run_async(_run_schema(_pool))
    except Exception as exc:
        log.critical("STARTUP FAILURE — Schema migration failed: %s", exc)
        traceback.print_exc()
        sys.exit(1)

    log.info("CRM Portal ready. korenet_crm database connected and schema initialised.")


_startup()

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=8080, debug=False)
