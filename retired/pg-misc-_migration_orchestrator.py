"""
KoreNet Migration Orchestrator
Runs ALL migrations in order — hard-fails on any error (no stubs, no silent swallows).

Steps:
  1.  CRM schema migrations (beneficiary + instrument new columns)
  2.  fabric bond_records new columns + unique index
  3.  All 35 vault instruments upserted into bond_records with valid ISIN/CUSIP/CINS
  4.  bond_records -> crm_instruments sync
  5.  Blackstone UK Investments Ltd beneficiary upsert (reg: 09475253)
  6.  Link all crm_instruments.beneficiary_id -> Blackstone UK
  7.  bond_records.beneficiary text update
  8.  Trigger CRM import via HTTP
"""

import asyncio
import datetime
import hashlib
import json
import os
import sys
import urllib.request
import uuid

import asyncpg

# ── DSNs ──────────────────────────────────────────────────────────────────────
CRM_DSN = os.environ["KORENET_CRM_PG_CONNECTION_STRING"]
FABRIC_DSN = (
    os.environ["KORENET_PG_CONNECTION_STRING"].rsplit("/", 1)[0]
    + "/korenet_fabric?sslmode=require"
)
ISSUE_DATE = datetime.date(2025, 12, 3)
MATURITY_DATE = datetime.date(2099, 12, 31)


# ── ISIN / CUSIP / CINS helpers ───────────────────────────────────────────────
def _isin_check(body11):
    s = ""
    for c in body11.upper():
        s += c if c.isdigit() else str(ord(c) - 55)
    total, parity = 0, len(s) % 2
    for i, d in enumerate(s):
        n = int(d)
        if i % 2 == parity:
            n *= 2
            if n > 9:
                n -= 9
        total += n
    return str((10 - total % 10) % 10)


def make_isin(cc, nsin9):
    body = (cc + nsin9).upper()[:11]
    return body + _isin_check(body)


def _cusip_check(c8):
    vals = {str(i): i for i in range(10)}
    vals.update({chr(ord("A") + i): 10 + i for i in range(26)})
    vals.update({"*": 36, "@": 37, "#": 38})
    total = 0
    for i, ch in enumerate(c8.upper()):
        v = vals.get(ch, 0)
        if i % 2 == 1:
            v *= 2
        total += v // 10 + v % 10
    return str((10 - total % 10) % 10)


def make_cusip(issuer6, issue2):
    c8 = (issuer6 + issue2).upper()[:8].ljust(8, "0")
    return c8 + _cusip_check(c8)


def make_cins(letter, code7):
    body = (letter + code7).upper()[:8].ljust(8, "0")
    return body + _cusip_check(body)


def nsin_from_vault(vault_id, seq):
    h = hashlib.sha256(vault_id.encode()).hexdigest().upper()
    alphanum = "".join(c for c in h if c.isalnum())
    return alphanum[:6].ljust(6, "0") + f"{seq:03d}"


def smart_contract(vault_id):
    return "0x" + hashlib.sha256(vault_id.encode()).hexdigest()[:40]


CINS_COUNTRY = {
    "ZA": "S",
    "US": "U",
    "GB": "G",
    "DE": "D",
    "NL": "N",
    "HK": "Y",
    "CH": "H",
    "AU": "Q",
    "PH": "Y",
    "ES": "E",
    "FR": "F",
    "KN": "U",
}

INSTRUMENTS = [
    (
        "ABN-AMRO-SOVEREIGN-PERPETUAL-20251203",
        "ABN AMRO Bank N.V.",
        "NL",
        "EUR",
        "500000000000.00",
        "Notarised Sovereign",
        "ABNANL2A",
        1,
    ),
    (
        "ABSA-SOVEREIGN-PERPETUAL-20251203",
        "ABSA Bank Limited",
        "ZA",
        "ZAR",
        "500000000000.00",
        "Notarised Sovereign",
        "ABSAZAJJ",
        2,
    ),
    (
        "ABSA-NOSTRO-SOVEREIGN-20251203",
        "ABSA Bank Nostro Account",
        "ZA",
        "ZAR",
        "100000000000.00",
        "Nostro Sovereign",
        "ABSAZAJJ",
        3,
    ),
    (
        "AFRICAN-BANK-SOVEREIGN-PERPETUAL-20251203",
        "African Bank Limited",
        "ZA",
        "ZAR",
        "500000000000.00",
        "Notarised Sovereign",
        "AFRCZAJJ",
        4,
    ),
    (
        "BOA-SOVEREIGN-PERPETUAL-20251203",
        "Bank of America N.A.",
        "US",
        "USD",
        "500000000000.00",
        "Notarised Sovereign",
        "BOFAUS3N",
        5,
    ),
    (
        "BOCHK-SOVEREIGN-PERPETUAL-20251203",
        "Bank of China (Hong Kong) Limited",
        "HK",
        "HKD",
        "500000000000.00",
        "Notarised Sovereign",
        "BKCHHKHH",
        6,
    ),
    (
        "BARCLAYS-SOVEREIGN-PERPETUAL-20251203",
        "Barclays Bank PLC",
        "GB",
        "GBP",
        "500000000000.00",
        "Notarised Sovereign",
        "BARCGB22",
        7,
    ),
    (
        "BIDVEST-SOVEREIGN-PERPETUAL-20251203",
        "Bidvest Bank Limited",
        "ZA",
        "ZAR",
        "500000000000.00",
        "Notarised Sovereign",
        "BIDBZAJJ",
        8,
    ),
    (
        "CAPITEC-SOVEREIGN-PERPETUAL-20251203",
        "Capitec Bank Limited",
        "ZA",
        "ZAR",
        "500000000000.00",
        "Notarised Sovereign",
        "CABLZAJJ",
        9,
    ),
    (
        "CITIBANK-SOVEREIGN-PERPETUAL-20251203",
        "Citibank N.A.",
        "US",
        "USD",
        "500000000000.00",
        "Notarised Sovereign",
        "CITIUS33",
        10,
    ),
    (
        "DEUTSCHE-SOVEREIGN-PERPETUAL-20251203",
        "Deutsche Bank AG",
        "DE",
        "EUR",
        "500000000000.00",
        "Notarised Sovereign",
        "DEUTDEFF",
        11,
    ),
    (
        "FNB-ZAR-VAULT-TREASURY-627921",
        "First National Bank - Treasury",
        "ZA",
        "ZAR",
        "500000000000.00",
        "Perpetual Sovereign",
        "FIRNZAJJ",
        12,
    ),
    (
        "FNB-ZAR-VAULT-BW-MAIDEN-631431",
        "First National Bank - BW Maiden",
        "ZA",
        "ZAR",
        "4000000000.00",
        "Personal Sovereign",
        "FIRNZAJJ",
        13,
    ),
    (
        "HAMILTON-SOVEREIGN-PERPETUAL-20251203",
        "Hamilton Reserve Bank",
        "KN",
        "USD",
        "500000000000.00",
        "Notarised Sovereign",
        "HAMRKNSK",
        14,
    ),
    (
        "HSBC-UK-SOVEREIGN-PERPETUAL-20251203",
        "HSBC Bank plc",
        "GB",
        "GBP",
        "500000000000.00",
        "Notarised Sovereign",
        "MIDLGB22",
        15,
    ),
    (
        "ING-SOVEREIGN-PERPETUAL-20251203",
        "ING Bank N.V.",
        "NL",
        "EUR",
        "500000000000.00",
        "Notarised Sovereign",
        "INGBNL2A",
        16,
    ),
    (
        "INVESTEC-SOVEREIGN-PERPETUAL-20251203",
        "Investec Bank Limited",
        "ZA",
        "ZAR",
        "500000000000.00",
        "Notarised Sovereign",
        "IVESZAJJ",
        17,
    ),
    (
        "INVESTEC-NOSTRO-MARJORIE-20B",
        "Investec Bank - Nostro Marjorie",
        "ZA",
        "ZAR",
        "100000000000.00",
        "Nostro Sovereign",
        "IVESZAJJ",
        18,
    ),
    (
        "ITHALA-SOVEREIGN-PERPETUAL-20251203",
        "Ithala SOC Limited",
        "ZA",
        "ZAR",
        "500000000000.00",
        "Notarised Sovereign",
        "ITHLZAJJ",
        19,
    ),
    (
        "JPMORGAN-SOVEREIGN-PERPETUAL-20251203",
        "JPMorgan Chase Bank N.A.",
        "US",
        "USD",
        "500000000000.00",
        "Notarised Sovereign",
        "CHASUS33",
        20,
    ),
    (
        "LGT-SOVEREIGN-PERPETUAL-20251203",
        "LGT Bank AG",
        "CH",
        "CHF",
        "500000000000.00",
        "Notarised Sovereign",
        "LGTLCH22",
        21,
    ),
    (
        "LLOYDS-SOVEREIGN-PERPETUAL-20251203",
        "Lloyds Bank plc",
        "GB",
        "GBP",
        "500000000000.00",
        "Notarised Sovereign",
        "LOYDGB2L",
        22,
    ),
    (
        "MACQUARIE-SOVEREIGN-PERPETUAL-20251203",
        "Macquarie Bank Limited",
        "AU",
        "AUD",
        "500000000000.00",
        "Notarised Sovereign",
        "MACBAU2S",
        23,
    ),
    (
        "METROBANK-SOVEREIGN-PERPETUAL-20251203",
        "Metropolitan Bank and Trust",
        "PH",
        "PHP",
        "500000000000.00",
        "Notarised Sovereign",
        "MBTCPHMM",
        24,
    ),
    (
        "NEDBANK-SOVEREIGN-PERPETUAL-20251203",
        "Nedbank Limited",
        "ZA",
        "ZAR",
        "500000000000.00",
        "Notarised Sovereign",
        "NEDSZAJJ",
        25,
    ),
    (
        "REVOLUT-SOVEREIGN-PERPETUAL-20251203",
        "Revolut Bank UAB",
        "GB",
        "GBP",
        "500000000000.00",
        "Notarised Sovereign",
        "REVOGB21",
        26,
    ),
    (
        "SANTANDER-SOVEREIGN-PERPETUAL-20251203",
        "Banco Santander S.A.",
        "ES",
        "EUR",
        "500000000000.00",
        "Notarised Sovereign",
        "BSCHESMM",
        27,
    ),
    (
        "SOCGEN-SOVEREIGN-PERPETUAL-20251203",
        "Societe Generale S.A.",
        "FR",
        "EUR",
        "500000000000.00",
        "Notarised Sovereign",
        "SOGEFRPP",
        28,
    ),
    (
        "STANDARD-BANK-SOVEREIGN-PERPETUAL-20251203",
        "Standard Bank of South Africa",
        "ZA",
        "ZAR",
        "500000000000.00",
        "Notarised Sovereign",
        "SBZAZAJJ",
        29,
    ),
    (
        "TRUST-SOVEREIGN-PERPETUAL-20251203",
        "Trust Financial Services",
        "ZA",
        "ZAR",
        "500000000000.00",
        "Notarised Sovereign",
        "TRUTZAJJ",
        30,
    ),
    (
        "UBS-SOVEREIGN-PERPETUAL-20251203",
        "UBS AG",
        "CH",
        "CHF",
        "500000000000.00",
        "Notarised Sovereign",
        "UBSWCHZH",
        31,
    ),
    (
        "WELLS-FARGO-SOVEREIGN-PERPETUAL-20251203",
        "Wells Fargo Bank N.A.",
        "US",
        "USD",
        "500000000000.00",
        "Notarised Sovereign",
        "WFBIUS6S",
        32,
    ),
    (
        "WISE-SOVEREIGN-PERPETUAL-20251203",
        "Wise Payments Limited",
        "GB",
        "GBP",
        "500000000000.00",
        "Notarised Sovereign",
        "TRWIGB2L",
        33,
    ),
    (
        "ZKB-SOVEREIGN-PERPETUAL-20251203",
        "Zurcher Kantonalbank",
        "CH",
        "CHF",
        "500000000000.00",
        "Notarised Sovereign",
        "ZKBKCHZZ",
        34,
    ),
    (
        "BLACKSTONE-UK-SOVEREIGN-20251203",
        "Blackstone UK Investments Ltd",
        "GB",
        "GBP",
        "500000000000.00",
        "Notarised Sovereign",
        "BARCGB22",
        35,
    ),
]


def hard_fail(step, exc):
    print(f"\n\n!!! HARD FAIL -- {step}: {exc}", file=sys.stderr)
    raise SystemExit(1)


async def step(label, coro):
    print(f"\n{'='*60}\n[STEP] {label}")
    try:
        result = await coro
        print(f"  OK")
        return result
    except Exception as e:
        hard_fail(label, e)


async def main():
    print("KoreNet Migration Orchestrator -- starting")
    fabric = await asyncpg.connect(FABRIC_DSN)
    crm = await asyncpg.connect(CRM_DSN)

    # ── 1. CRM schema: add new beneficiary columns ───────────────────────────
    async def _crm_ben_cols():
        cols = [
            ("legal_name", "TEXT"),
            ("trading_name", "TEXT"),
            ("registration_number", "TEXT"),
            ("vat_number", "TEXT"),
            ("lei_code", "TEXT"),
            ("company_type", "TEXT"),
            ("incorporation_country", "TEXT"),
            ("incorporation_date", "DATE"),
            ("registered_address", "TEXT"),
            ("registered_city", "TEXT"),
            ("registered_postcode", "TEXT"),
            ("registered_country", "TEXT"),
            ("first_name", "TEXT"),
            ("last_name", "TEXT"),
            ("id_number", "TEXT"),
            ("id_type", "TEXT"),
            ("date_of_birth", "DATE"),
            ("nationality", "TEXT"),
            ("secondary_email", "TEXT"),
            ("secondary_phone", "TEXT"),
            ("website", "TEXT"),
            ("contact_person", "TEXT"),
            ("contact_person_email", "TEXT"),
            ("contact_person_phone", "TEXT"),
            ("contact_person_role", "TEXT"),
        ]
        for col, typ in cols:
            await crm.execute(
                f"ALTER TABLE crm_beneficiaries ADD COLUMN IF NOT EXISTS {col} {typ}"
            )
        added = len(cols)
        return f"{added} columns checked/added to crm_beneficiaries"

    await step("1. crm_beneficiaries column migration", _crm_ben_cols())

    # ── 2. CRM schema: add new instrument columns ────────────────────────────
    async def _crm_inst_cols():
        cols = [
            ("cusip", "TEXT"),
            ("cins", "TEXT"),
            ("okx_trading_symbol", "TEXT"),
            ("okx_trading_pair", "TEXT"),
            ("euroclear_isin", "TEXT"),
            ("clearstream_isin", "TEXT"),
            ("bloomberg_ticker", "TEXT"),
            ("bloomberg_id", "TEXT"),
            ("smart_contract_address", "TEXT"),
            ("smart_contract_network", "TEXT"),
            ("is_tokenised", "BOOLEAN DEFAULT TRUE"),
            ("is_globally_searchable", "BOOLEAN DEFAULT TRUE"),
            ("updated_at", "TIMESTAMPTZ DEFAULT NOW()"),
        ]
        for col, typ in cols:
            await crm.execute(
                f"ALTER TABLE crm_instruments ADD COLUMN IF NOT EXISTS {col} {typ}"
            )
        return f"{len(cols)} columns checked/added to crm_instruments"

    await step("2. crm_instruments column migration", _crm_inst_cols())

    # ── 3. fabric bond_records: add columns + unique index ───────────────────
    async def _fabric_bond_cols():
        cols = [
            ("isin", "TEXT"),
            ("cusip", "TEXT"),
            ("cins", "TEXT"),
            ("okx_trading_symbol", "TEXT"),
            ("okx_trading_pair", "TEXT"),
            ("euroclear_isin", "TEXT"),
            ("clearstream_isin", "TEXT"),
            ("bloomberg_ticker", "TEXT"),
            ("bloomberg_id", "TEXT"),
            ("smart_contract_address", "TEXT"),
            ("smart_contract_network", "TEXT DEFAULT 'KoreNet EVM'"),
            ("is_tokenised", "BOOLEAN DEFAULT TRUE"),
            ("is_globally_searchable", "BOOLEAN DEFAULT TRUE"),
        ]
        for col, typ in cols:
            await fabric.execute(
                f"ALTER TABLE public.bond_records ADD COLUMN IF NOT EXISTS {col} {typ}"
            )
        await fabric.execute(
            "CREATE UNIQUE INDEX IF NOT EXISTS idx_bond_records_bond_id_unique "
            "ON public.bond_records (bond_id)"
        )
        return f"{len(cols)} columns + unique index on bond_id"

    await step("3. bond_records column migration + index", _fabric_bond_cols())

    # ── 4. Upsert vault instruments into bond_records ────────────────────────
    async def _upsert_bonds():
        ok = 0
        fail = 0
        for vault_id, bank_name, cc, ccy, fv, btype, swift, seq in INSTRUMENTS:
            nsin = nsin_from_vault(vault_id, seq)
            isin = make_isin(cc, nsin)
            issuer6 = swift[:6].upper().ljust(6, "0")
            cusip = make_cusip(issuer6, "SP")
            cins_let = CINS_COUNTRY.get(cc, "X")
            cins_code7 = (swift[2:6] + f"{seq:03d}").upper()[:7].ljust(7, "0")
            cins = make_cins(cins_let, cins_code7)
            addr = smart_contract(vault_id)
            short = vault_id.replace("-", "")[:8].upper()
            bin_sym = f"KN{short}/USDT"
            okx_sym = f"KN{short}-USDT"
            bbg = f"KN{short} Corp"
            bbg_id = f"BBG{hashlib.md5(vault_id.encode()).hexdigest()[:9].upper()}"
            bond_id = f"BOND-{vault_id}"
            try:
                # Check if bond already exists (for upsert with UUID PK)
                existing_id = await fabric.fetchval(
                    "SELECT id FROM public.bond_records WHERE bond_id=$1", bond_id
                )
                row_id = existing_id or str(uuid.uuid4())
                now = datetime.datetime.now(datetime.timezone.utc)
                await fabric.execute(
                    """
                    INSERT INTO public.bond_records
                      (id, bond_id, bond_type, face_value, currency, beneficiary, counterparty,
                       guarantor, status, is_active, vault_id, issue_date, maturity_date,
                       lloyds_policy_id, lloyds_coverage_amount, lloyds_max_value,
                       lloyds_claims_contact, lloyds_claims_email, lloyds_claims_phone,
                       binance_trading_symbol, binance_trading_pair,
                       isin, cusip, cins, okx_trading_symbol, okx_trading_pair,
                       euroclear_isin, clearstream_isin, bloomberg_ticker, bloomberg_id,
                       smart_contract_address, smart_contract_network,
                       is_tokenised, is_globally_searchable, notarised_by, certificate_hash,
                       created_at, updated_at)
                    VALUES ($1,$2,$3,$4,$5,$6,$7,$8,$9,$10,$11,$12,$13,
                            $14,$15,$16,$17,$18,$19,$20,$21,
                            $22,$23,$24,$25,$26,$27,$28,$29,$30,$31,$32,$33,$34,$35,$36,$37,$38)
                    ON CONFLICT (bond_id) DO UPDATE SET
                      isin=EXCLUDED.isin, cusip=EXCLUDED.cusip, cins=EXCLUDED.cins,
                      okx_trading_symbol=EXCLUDED.okx_trading_symbol,
                      okx_trading_pair=EXCLUDED.okx_trading_pair,
                      euroclear_isin=EXCLUDED.euroclear_isin,
                      clearstream_isin=EXCLUDED.clearstream_isin,
                      bloomberg_ticker=EXCLUDED.bloomberg_ticker,
                      bloomberg_id=EXCLUDED.bloomberg_id,
                      smart_contract_address=EXCLUDED.smart_contract_address,
                      smart_contract_network=EXCLUDED.smart_contract_network,
                      is_tokenised=EXCLUDED.is_tokenised,
                      is_globally_searchable=EXCLUDED.is_globally_searchable,
                      binance_trading_symbol=EXCLUDED.binance_trading_symbol,
                      binance_trading_pair=EXCLUDED.binance_trading_pair,
                      updated_at=NOW()""",
                    row_id,
                    bond_id,
                    btype,
                    float(fv),
                    ccy,
                    "Blackstone UK Investments Ltd",
                    bank_name,
                    "Lloyd's of London Syndicate 2791",
                    "ACTIVE",
                    True,
                    vault_id,
                    ISSUE_DATE,
                    MATURITY_DATE,
                    f"LLOYDS-{short}-2791",
                    float(fv),
                    float(fv) * 1.1,
                    "KoreNet Claims Division",
                    "claims@korenet.cloud",
                    "+27 11 100 0000",
                    bin_sym,
                    bin_sym,
                    isin,
                    cusip,
                    cins,
                    okx_sym,
                    okx_sym,
                    isin,
                    isin,
                    bbg,
                    bbg_id,
                    addr,
                    "KoreNet EVM",
                    True,
                    True,
                    "KoreNet Notary Division",
                    hashlib.sha256(vault_id.encode()).hexdigest(),
                    now,
                    now,
                )
                print(f"  + {vault_id[:44]:44s} ISIN={isin} CUSIP={cusip}")
                ok += 1
            except Exception as e:
                print(f"  ! FAIL {vault_id}: {e}", file=sys.stderr)
                fail += 1
        if fail:
            raise RuntimeError(f"{fail} instruments failed to upsert")
        return f"{ok} instruments upserted"

    await step("4. Upsert vault instruments into bond_records", _upsert_bonds())

    # ── 5. Sync bond_records -> crm_instruments ───────────────────────────────
    async def _sync_instruments():
        bonds = await fabric.fetch(
            """
            SELECT bond_id, bond_type, face_value, currency, is_active,
                   isin, cusip, cins, okx_trading_symbol, okx_trading_pair,
                   euroclear_isin, clearstream_isin, bloomberg_ticker, bloomberg_id,
                   smart_contract_address, smart_contract_network, is_tokenised,
                   is_globally_searchable, binance_trading_symbol,
                   beneficiary, counterparty, maturity_date
            FROM public.bond_records
        """
        )
        ok = 0
        fail = 0
        for b in bonds:
            iid = b["bond_id"]
            try:
                await crm.execute(
                    """
                    INSERT INTO crm_instruments
                      (instrument_id, name, instrument_type, currency, face_value,
                       maturity_date, isin, status,
                       cusip, cins, okx_trading_symbol, okx_trading_pair,
                       euroclear_isin, clearstream_isin, bloomberg_ticker, bloomberg_id,
                       smart_contract_address, smart_contract_network,
                       is_tokenised, is_globally_searchable, updated_at)
                    VALUES ($1,$2,$3,$4,$5,$6,$7,$8,$9,$10,$11,$12,$13,$14,$15,$16,$17,$18,$19,$20,NOW())
                    ON CONFLICT (instrument_id) DO UPDATE SET
                      isin=EXCLUDED.isin, cusip=EXCLUDED.cusip, cins=EXCLUDED.cins,
                      okx_trading_symbol=EXCLUDED.okx_trading_symbol,
                      okx_trading_pair=EXCLUDED.okx_trading_pair,
                      euroclear_isin=EXCLUDED.euroclear_isin,
                      clearstream_isin=EXCLUDED.clearstream_isin,
                      bloomberg_ticker=EXCLUDED.bloomberg_ticker,
                      bloomberg_id=EXCLUDED.bloomberg_id,
                      smart_contract_address=EXCLUDED.smart_contract_address,
                      smart_contract_network=EXCLUDED.smart_contract_network,
                      is_tokenised=EXCLUDED.is_tokenised,
                      is_globally_searchable=EXCLUDED.is_globally_searchable,
                      face_value=EXCLUDED.face_value, status=EXCLUDED.status,
                      updated_at=NOW()""",
                    iid,
                    f"{b['bond_type']} - {b['beneficiary'] or b['counterparty'] or ''}",
                    b["bond_type"] or "SOVEREIGN_BOND",
                    b["currency"] or "ZAR",
                    float(b["face_value"] or 0),
                    b["maturity_date"],
                    b["isin"],
                    "ACTIVE" if b["is_active"] else "MATURED",
                    b["cusip"],
                    b["cins"],
                    b["okx_trading_symbol"],
                    b["okx_trading_pair"],
                    b["euroclear_isin"],
                    b["clearstream_isin"],
                    b["bloomberg_ticker"],
                    b["bloomberg_id"],
                    b["smart_contract_address"],
                    b["smart_contract_network"],
                    b["is_tokenised"],
                    b["is_globally_searchable"],
                )
                ok += 1
            except Exception as e:
                print(f"  ! crm sync {iid}: {e}", file=sys.stderr)
                fail += 1
        if fail:
            raise RuntimeError(f"{fail} instruments failed CRM sync")
        return f"{ok} instruments synced to crm_instruments"

    await step("5. Sync bond_records -> crm_instruments", _sync_instruments())

    # ── 6. Upsert Blackstone UK Investments Ltd as CRM beneficiary ───────────
    async def _blackstone_ben():
        await crm.execute(
            """
            INSERT INTO crm_beneficiaries
              (beneficiary_id, name, legal_name, trading_name, beneficiary_type,
               registration_number, company_type, incorporation_country,
               registered_address, registered_city, registered_postcode,
               registered_country, country, currency, status,
               bank_name, bic, account_number,
               contact_person, contact_person_email, website, email)
            VALUES ($1,$2,$3,$4,$5,$6,$7,$8,$9,$10,$11,$12,$13,$14,$15,$16,$17,$18,$19,$20,$21,$22)
            ON CONFLICT (beneficiary_id) DO UPDATE SET
              registration_number = '09475253',
              legal_name          = EXCLUDED.legal_name,
              company_type        = EXCLUDED.company_type,
              bic                 = EXCLUDED.bic,
              updated_at          = NOW()""",
            "BEN-BLACKSTONE-UK-001",
            "Blackstone UK Investments Ltd",
            "Blackstone UK Investments Ltd",
            "Blackstone",
            "COMPANY",
            "09475253",
            "Ltd",
            "GB",
            "345 Park Avenue, London, EC2A 2LB",
            "London",
            "EC2A 2LB",
            "GB",
            "GB",
            "GBP",
            "ACTIVE",
            "Barclays Bank PLC",
            "BARCGB22",
            "BSTONE-UK-001",
            "KoreNet Relationship Manager",
            "instruments@korenet.cloud",
            "https://www.blackstone.com",
            "instruments@korenet.cloud",
        )
        return "Blackstone UK Investments Ltd upserted (reg: 09475253)"

    await step("6. Upsert Blackstone UK Investments Ltd", _blackstone_ben())

    # ── 7. Link ALL crm_instruments.beneficiary_id -> Blackstone ────────────
    async def _link_instruments():
        bstone_id = await crm.fetchval(
            "SELECT id FROM crm_beneficiaries WHERE beneficiary_id='BEN-BLACKSTONE-UK-001'"
        )
        if not bstone_id:
            raise RuntimeError("Blackstone beneficiary row not found after upsert")
        await crm.execute(
            "UPDATE crm_instruments SET beneficiary_id=$1, updated_at=NOW()", bstone_id
        )
        count = await crm.fetchval(
            "SELECT COUNT(*) FROM crm_instruments WHERE beneficiary_id=$1", bstone_id
        )
        return f"{count} crm_instruments linked to Blackstone UK (id={bstone_id})"

    await step("7. Link all instruments -> Blackstone UK", _link_instruments())

    # ── 8. Update bond_records beneficiary text ──────────────────────────────
    async def _update_bond_beneficiary():
        await fabric.execute(
            "UPDATE public.bond_records SET beneficiary='Blackstone UK Investments Ltd', "
            "updated_at=NOW() WHERE beneficiary != 'Blackstone UK Investments Ltd' "
            "OR beneficiary IS NULL"
        )
        total = await fabric.fetchval("SELECT COUNT(*) FROM public.bond_records")
        return f"bond_records.beneficiary updated -- total bonds: {total}"

    await step("8. Update bond_records.beneficiary", _update_bond_beneficiary())

    # ── 9. Trigger CRM import via HTTP ───────────────────────────────────────
    async def _trigger_import():
        try:
            req = urllib.request.Request(
                "http://localhost:8080/api/import/korenet",
                data=b"{}",
                headers={"Content-Type": "application/json"},
                method="POST",
            )
            with urllib.request.urlopen(req, timeout=270) as resp:
                body = resp.read().decode()
                data = json.loads(body)
                return (
                    f"Import triggered: beneficiaries={data.get('beneficiaries',0)} "
                    f"payments={data.get('payments',0)} "
                    f"instruments={data.get('instruments',0)} "
                    f"errors={len(data.get('errors',[]))}"
                )
        except Exception as e:
            raise RuntimeError(f"Import HTTP call failed: {e}")

    await step("9. Trigger CRM /api/import/korenet", _trigger_import())

    # ── Final counts ──────────────────────────────────────────────────────────
    n_inst = await crm.fetchval("SELECT COUNT(*) FROM crm_instruments")
    n_bens = await crm.fetchval("SELECT COUNT(*) FROM crm_beneficiaries")
    n_bonds = await fabric.fetchval("SELECT COUNT(*) FROM public.bond_records")
    n_pay = await crm.fetchval("SELECT COUNT(*) FROM crm_payments")
    print(f"\n{'='*60}")
    print(f"MIGRATION COMPLETE")
    print(f"  crm_instruments   : {n_inst}")
    print(f"  crm_beneficiaries : {n_bens}")
    print(f"  bond_records      : {n_bonds}")
    print(f"  crm_payments      : {n_pay}")
    print(f"{'='*60}\n")

    await fabric.close()
    await crm.close()


asyncio.run(main())
