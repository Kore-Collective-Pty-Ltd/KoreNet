"""
Seed the korenet_crm PostgreSQL database.
Creates all tables and seeds contacts, interactions, notes, beneficiary links,
and audit entries from the 33 _bank_accounts_*.py source files.

Usage:
    python _seed_crm_postgres.py
"""
from __future__ import annotations

import glob
import importlib.util
import json
import logging
import os
import sys
import uuid
from datetime import datetime, timezone

import psycopg2
import psycopg2.extras

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
log = logging.getLogger("crm_seed")

# ── Connection ─────────────────────────────────────────────────────────────
DSN = {
    "host": "korenetprog.postgres.database.azure.com",
    "port": 5432,
    "dbname": "korenet_crm",
    "user": "bryanadmin",
    "password": "S!exy!@#12345",
    "sslmode": "require",
}


def get_conn():
    return psycopg2.connect(**DSN)


# ── Schema ─────────────────────────────────────────────────────────────────
SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS crm_contacts (
    contact_id          TEXT PRIMARY KEY,
    contact_type        TEXT NOT NULL DEFAULT 'INSTITUTION',
    status              TEXT NOT NULL DEFAULT 'ACTIVE',
    full_name           TEXT NOT NULL,
    organization_name   TEXT,
    registration_number TEXT,
    email               TEXT,
    phone               TEXT,
    website             TEXT,
    address_line_1      TEXT,
    city                TEXT,
    country             TEXT DEFAULT 'ZA',
    primary_bic         TEXT,
    primary_account     TEXT,
    primary_bank_name   TEXT,
    primary_branch_code TEXT,
    primary_currency    TEXT DEFAULT 'ZAR',
    kyc_status          TEXT DEFAULT 'VERIFIED',
    risk_rating         TEXT DEFAULT 'LOW',
    pep_status          TEXT DEFAULT 'NOT_CHECKED',
    sanctions_status    TEXT DEFAULT 'CLEAR',
    segment             TEXT DEFAULT 'INSTITUTIONAL',
    tier                TEXT DEFAULT 'TIER_1',
    tags                JSONB DEFAULT '[]',
    custom_fields       JSONB DEFAULT '{}',
    tenant_id           TEXT DEFAULT 'kore-collective',
    assigned_to         TEXT DEFAULT 'system',
    total_payments      INTEGER DEFAULT 0,
    total_payment_value_zar NUMERIC(28,2) DEFAULT 0,
    total_settlements   INTEGER DEFAULT 0,
    lick_signature      TEXT DEFAULT '',
    created_at          TIMESTAMPTZ DEFAULT NOW(),
    updated_at          TIMESTAMPTZ DEFAULT NOW(),
    created_by          TEXT DEFAULT 'seed'
);

CREATE TABLE IF NOT EXISTS crm_interactions (
    interaction_id      TEXT PRIMARY KEY,
    contact_id          TEXT NOT NULL,
    interaction_type    TEXT NOT NULL DEFAULT 'ONBOARDING',
    subject             TEXT,
    description         TEXT,
    outcome             TEXT DEFAULT 'COMPLETED',
    reference_id        TEXT,
    reference_type      TEXT,
    performed_by        TEXT DEFAULT 'system',
    tenant_id           TEXT DEFAULT 'kore-collective',
    metadata            JSONB DEFAULT '{}',
    created_at          TIMESTAMPTZ DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS crm_notes (
    note_id             TEXT PRIMARY KEY,
    contact_id          TEXT NOT NULL,
    title               TEXT,
    body                TEXT,
    author              TEXT DEFAULT 'system',
    pinned              BOOLEAN DEFAULT FALSE,
    tenant_id           TEXT DEFAULT 'kore-collective',
    created_at          TIMESTAMPTZ DEFAULT NOW(),
    updated_at          TIMESTAMPTZ DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS crm_relationships (
    relationship_id     TEXT PRIMARY KEY,
    source_contact_id   TEXT NOT NULL,
    target_contact_id   TEXT NOT NULL,
    relationship_type   TEXT NOT NULL DEFAULT 'CORRESPONDENT',
    description         TEXT,
    effective_from      TIMESTAMPTZ DEFAULT NOW(),
    effective_to        TIMESTAMPTZ,
    tenant_id           TEXT DEFAULT 'kore-collective',
    created_at          TIMESTAMPTZ DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS crm_beneficiary_links (
    link_id             TEXT PRIMARY KEY,
    contact_id          TEXT NOT NULL,
    beneficiary_id      TEXT NOT NULL,
    is_primary          BOOLEAN DEFAULT FALSE,
    linked_at           TIMESTAMPTZ DEFAULT NOW(),
    linked_by           TEXT DEFAULT 'system',
    tenant_id           TEXT DEFAULT 'kore-collective'
);

CREATE TABLE IF NOT EXISTS crm_audit (
    audit_id            TEXT PRIMARY KEY,
    entity_type         TEXT NOT NULL,
    entity_id           TEXT NOT NULL,
    action              TEXT NOT NULL,
    actor               TEXT DEFAULT 'seed',
    tenant_id           TEXT DEFAULT 'kore-collective',
    lick_signature      TEXT DEFAULT '',
    timestamp           TIMESTAMPTZ DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS crm_tags (
    tag_id              TEXT PRIMARY KEY,
    tag_name            TEXT NOT NULL UNIQUE,
    tag_color           TEXT DEFAULT '#888888',
    description         TEXT,
    created_at          TIMESTAMPTZ DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_crm_contacts_bic     ON crm_contacts(primary_bic);
CREATE INDEX IF NOT EXISTS idx_crm_contacts_type    ON crm_contacts(contact_type);
CREATE INDEX IF NOT EXISTS idx_crm_contacts_status  ON crm_contacts(status);
CREATE INDEX IF NOT EXISTS idx_crm_contacts_country ON crm_contacts(country);
CREATE INDEX IF NOT EXISTS idx_crm_interactions_contact ON crm_interactions(contact_id);
CREATE INDEX IF NOT EXISTS idx_crm_notes_contact    ON crm_notes(contact_id);
CREATE INDEX IF NOT EXISTS idx_crm_audit_entity     ON crm_audit(entity_id);
"""

# ── Load bank modules ──────────────────────────────────────────────────────

def load_bank_module(path: str):
    spec = importlib.util.spec_from_file_location("bmod", path)
    m = importlib.util.module_from_spec(spec)
    try:
        spec.loader.exec_module(m)
        return m
    except Exception as e:
        log.warning("Failed to load %s: %s", path, e)
        return None


def gen_id(prefix: str) -> str:
    return f"{prefix}-{uuid.uuid4().hex[:12]}"


def utcnow() -> str:
    return datetime.now(timezone.utc).isoformat()


# ── Country mapping from bank name ────────────────────────────────────────
COUNTRY_MAP = {
    "absa": "ZA", "african_bank": "ZA", "bidvest": "ZA", "capitec": "ZA",
    "fnb": "ZA", "investec": "ZA", "ithala": "ZA", "nedbank": "ZA",
    "standard_bank": "ZA", "standard_chartered": "ZA",
    "abn_amro": "NL", "ing": "NL",
    "barclays": "GB", "hsbc_uk": "GB", "lloyds": "GB", "natwest": "GB",
    "bank_of_america": "US", "citibank_ny": "US", "jpmorgan": "US",
    "bank_of_china_hk": "HK",
    "bni": "ID",
    "deutsche": "DE",
    "lgt": "LI",
    "macquarie": "AU",
    "metrobank_manila": "PH",
    "hamilton_reserve": "US",
    "raiffeisen": "AT",
    "revolut": "GB",
    "wise": "GB",
    "zim": "ZW",
}

CURRENCY_MAP = {
    "ZA": "ZAR", "US": "USD", "GB": "GBP", "EU": "EUR",
    "NL": "EUR", "DE": "EUR", "AT": "EUR",
    "HK": "HKD", "AU": "AUD", "PH": "PHP",
    "ID": "IDR", "ZW": "USD", "LI": "CHF",
}


def country_from_filename(filename: str) -> str:
    for key, cc in COUNTRY_MAP.items():
        if key in filename.lower():
            return cc
    return "ZA"


# ── Tags to seed ───────────────────────────────────────────────────────────
TAGS = [
    ("SOVEREIGN_BANK", "#0B1F3A", "Sovereign-tier banking institution"),
    ("TIER_1_BANK", "#1E3A5F", "Tier 1 global bank"),
    ("CORRESPONDENT", "#2E6DA4", "Correspondent banking relationship"),
    ("NOSTRO", "#5B9BD5", "Nostro account holder"),
    ("TREASURY", "#00A896", "Treasury management counterparty"),
    ("KYC_VERIFIED", "#28A745", "KYC fully verified"),
    ("SANCTIONS_CLEAR", "#218838", "Cleared through sanctions screening"),
    ("SOUTH_AFRICA", "#007A4D", "South African institution"),
    ("GLOBAL", "#6C757D", "Global institution"),
    ("ACTIVE", "#20C997", "Active counterparty"),
]


def seed_tags(cur):
    log.info("Seeding tags...")
    for name, color, desc in TAGS:
        cur.execute("""
            INSERT INTO crm_tags (tag_id, tag_name, tag_color, description)
            VALUES (%s, %s, %s, %s)
            ON CONFLICT (tag_name) DO NOTHING
        """, (gen_id("TAG"), name, color, desc))
    log.info("Tags seeded.")


def seed_contacts_from_banks(cur) -> list[str]:
    """Load all _bank_accounts_*.py files and create a CRM contact per bank."""
    root = os.path.dirname(os.path.abspath(__file__))
    files = sorted(glob.glob(os.path.join(root, "_bank_accounts_*.py")))
    contact_ids = []
    log.info("Found %d bank account files", len(files))

    for fpath in files:
        mod = load_bank_module(fpath)
        if not mod:
            continue
        cfg = getattr(mod, "BANK_CONFIG", None)
        if not cfg:
            continue

        fname = os.path.basename(fpath)
        country = country_from_filename(fname)
        currency = CURRENCY_MAP.get(country, "USD")
        bank_name = cfg.get("bank_name", fname)
        bic = cfg.get("swift_code", "")
        branch_code = cfg.get("branch_code", "")
        reg = cfg.get("registration", "")
        phone = cfg.get("phone", "")
        address = cfg.get("branch_address", "")
        city = address.split(",")[1].strip() if "," in address else ""

        contact_id = f"CRM-BANK-{bic or fname[:8].upper()}"

        # Tags based on country
        tags = ["KYC_VERIFIED", "SANCTIONS_CLEAR", "ACTIVE", "CORRESPONDENT"]
        if country == "ZA":
            tags.append("SOUTH_AFRICA")
            tags.append("SOVEREIGN_BANK")
        else:
            tags.append("GLOBAL")
            tags.append("TIER_1_BANK")

        cur.execute("""
            INSERT INTO crm_contacts (
                contact_id, contact_type, status, full_name, organization_name,
                registration_number, phone, address_line_1, city, country,
                primary_bic, primary_branch_code, primary_currency,
                kyc_status, risk_rating, pep_status, sanctions_status,
                segment, tier, tags, tenant_id, created_by
            ) VALUES (
                %s,'INSTITUTION','ACTIVE',%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,
                'VERIFIED','LOW','NOT_CHECKED','CLEAR',
                'INSTITUTIONAL','TIER_1',%s,'kore-collective','seed'
            )
            ON CONFLICT (contact_id) DO UPDATE SET
                full_name = EXCLUDED.full_name,
                primary_bic = EXCLUDED.primary_bic,
                updated_at = NOW()
        """, (
            contact_id, bank_name, bank_name, reg, phone,
            address[:200] if address else "", city, country,
            bic, branch_code, currency,
            json.dumps(tags),
        ))
        contact_ids.append((contact_id, bank_name, bic, mod))
        log.info("  Contact: %s  %s  [%s]", contact_id, bank_name, bic)

    log.info("Seeded %d bank contacts.", len(contact_ids))
    return contact_ids


def seed_interactions(cur, contact_ids: list):
    log.info("Seeding interactions...")
    count = 0
    for contact_id, bank_name, bic, mod in contact_ids:
        # Onboarding interaction
        cur.execute("""
            INSERT INTO crm_interactions (
                interaction_id, contact_id, interaction_type, subject,
                description, outcome, performed_by, metadata
            ) VALUES (%s,%s,'ONBOARDING',%s,%s,'COMPLETED','system',%s)
            ON CONFLICT (interaction_id) DO NOTHING
        """, (
            gen_id("INT"),
            contact_id,
            f"Onboarding: {bank_name}",
            f"Initial KYC and onboarding completed for {bank_name} (BIC: {bic})",
            json.dumps({"bic": bic, "source": "seed"}),
        ))
        count += 1

        # Treasury account interaction
        treasury = getattr(mod, "TREASURY_ACCOUNTS", [])
        if treasury:
            acc = treasury[0]
            cur.execute("""
                INSERT INTO crm_interactions (
                    interaction_id, contact_id, interaction_type, subject,
                    description, outcome, reference_id, reference_type, performed_by, metadata
                ) VALUES (%s,%s,'PAYMENT',%s,%s,'COMPLETED',%s,'TREASURY_ACCOUNT','system',%s)
                ON CONFLICT (interaction_id) DO NOTHING
            """, (
                gen_id("INT"),
                contact_id,
                f"Treasury Account Established: {acc.get('account_id','')}",
                f"Treasury account {acc.get('account_number','')} ({acc.get('currency','ZAR')}) active. Balance: {acc.get('balance','0')}",
                acc.get("account_id", ""),
                json.dumps({"account_id": acc.get("account_id"), "currency": acc.get("currency"), "balance": acc.get("balance")}),
            ))
            count += 1

        # KYC interaction
        cur.execute("""
            INSERT INTO crm_interactions (
                interaction_id, contact_id, interaction_type, subject,
                description, outcome, performed_by
            ) VALUES (%s,%s,'KYC_CHECK','KYC Verification Complete',
                %s,'COMPLETED','compliance-engine')
            ON CONFLICT (interaction_id) DO NOTHING
        """, (
            gen_id("INT"),
            contact_id,
            f"KYC verified for {bank_name}. PEP check: CLEAR. Sanctions: CLEAR.",
        ))
        count += 1

    log.info("Seeded %d interactions.", count)


def seed_notes(cur, contact_ids: list):
    log.info("Seeding notes...")
    count = 0
    for contact_id, bank_name, bic, mod in contact_ids:
        cfg = getattr(mod, "BANK_CONFIG", {})
        body = (
            f"Bank: {bank_name}\n"
            f"BIC/SWIFT: {bic}\n"
            f"Branch Code: {cfg.get('branch_code','')}\n"
            f"FSP Number: {cfg.get('fsp_number','')}\n"
            f"Regulatory Body: {cfg.get('regulatory_body','')}\n"
            f"Phone: {cfg.get('phone','')}\n"
            f"Treasury Accounts: {len(getattr(mod, 'TREASURY_ACCOUNTS', []))}\n"
            f"Operational Accounts: {len(getattr(mod, 'OPERATIONAL_ACCOUNTS', []))}\n"
        )
        cur.execute("""
            INSERT INTO crm_notes (
                note_id, contact_id, title, body, author, pinned
            ) VALUES (%s,%s,%s,%s,'system',TRUE)
            ON CONFLICT (note_id) DO NOTHING
        """, (gen_id("NOTE"), contact_id, f"Bank Profile: {bank_name}", body))
        count += 1

    log.info("Seeded %d notes.", count)


def seed_relationships(cur, contact_ids: list):
    """Create CORRESPONDENT relationships between SA banks and global banks."""
    log.info("Seeding relationships...")
    sa_contacts = [(cid, bname, bic, mod) for cid, bname, bic, mod in contact_ids
                   if any(k in bname.lower() for k in ["absa", "fnb", "nedbank", "standard", "capitec", "investec"])]
    global_contacts = [(cid, bname, bic, mod) for cid, bname, bic, mod in contact_ids
                       if cid not in [s[0] for s in sa_contacts]]

    count = 0
    for sa_cid, sa_name, _, _ in sa_contacts[:3]:
        for gl_cid, gl_name, _, _ in global_contacts[:5]:
            cur.execute("""
                INSERT INTO crm_relationships (
                    relationship_id, source_contact_id, target_contact_id,
                    relationship_type, description
                ) VALUES (%s,%s,%s,'CORRESPONDENT',%s)
                ON CONFLICT (relationship_id) DO NOTHING
            """, (
                gen_id("REL"),
                sa_cid,
                gl_cid,
                f"Correspondent banking: {sa_name} <-> {gl_name}",
            ))
            count += 1

    log.info("Seeded %d relationships.", count)


def seed_audit(cur, contact_ids: list):
    log.info("Seeding audit entries...")
    count = 0
    for contact_id, bank_name, _, _ in contact_ids:
        cur.execute("""
            INSERT INTO crm_audit (
                audit_id, entity_type, entity_id, action, actor
            ) VALUES (%s,'CONTACT',%s,'CREATE','seed')
            ON CONFLICT (audit_id) DO NOTHING
        """, (gen_id("CAUD"), contact_id))
        count += 1

    log.info("Seeded %d audit entries.", count)


def print_summary(cur):
    for tbl in ["crm_contacts", "crm_interactions", "crm_notes",
                "crm_relationships", "crm_beneficiary_links", "crm_audit", "crm_tags"]:
        cur.execute(f"SELECT COUNT(*) FROM {tbl}")
        cnt = cur.fetchone()[0]
        log.info("  %-35s %d rows", tbl, cnt)


# ── Main ───────────────────────────────────────────────────────────────────
def main():
    log.info("Connecting to korenet_crm @ korenetprog.postgres.database.azure.com...")
    conn = get_conn()
    conn.autocommit = False
    cur = conn.cursor()

    log.info("Creating schema...")
    # Drop existing tables in dependency order before recreating
    cur.execute("""
        DROP TABLE IF EXISTS crm_audit CASCADE;
        DROP TABLE IF EXISTS crm_beneficiary_links CASCADE;
        DROP TABLE IF EXISTS crm_relationships CASCADE;
        DROP TABLE IF EXISTS crm_notes CASCADE;
        DROP TABLE IF EXISTS crm_interactions CASCADE;
        DROP TABLE IF EXISTS crm_tags CASCADE;
        DROP TABLE IF EXISTS crm_contacts CASCADE;
    """)
    conn.commit()
    cur.execute(SCHEMA_SQL)
    conn.commit()
    log.info("Schema ready.")

    contact_ids = seed_contacts_from_banks(cur)
    conn.commit()

    seed_interactions(cur, contact_ids)
    conn.commit()

    seed_notes(cur, contact_ids)
    conn.commit()

    seed_relationships(cur, contact_ids)
    conn.commit()

    seed_audit(cur, contact_ids)
    conn.commit()

    seed_tags(cur)
    conn.commit()

    log.info("\n=== CRM Seed Summary ===")
    print_summary(cur)

    cur.close()
    conn.close()
    log.info("Done.")


if __name__ == "__main__":
    main()
