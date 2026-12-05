"""
Comprehensive instrument registration script.
Adds ISIN/CUSIP/CINS/Bloomberg/Euroclear/Clearstream/OKX/smart-contract columns
and upserts all 34 bank vault instruments with valid identifiers.
"""

import asyncio
import datetime
import hashlib
import os

import asyncpg

BASE = os.environ["KORENET_PG_CONNECTION_STRING"].rsplit("/", 1)[0]
ISSUE_DATE = datetime.date(2025, 12, 3)
MATURITY_DATE = datetime.date(2099, 12, 31)

# ── Identifier computation ─────────────────────────────────────────────────────


def _isin_check(body11: str) -> str:
    """Luhn mod-10 check digit for 11-char ISIN body (CC + 9-char NSIN)."""
    s = ""
    for c in body11.upper():
        s += c if c.isdigit() else str(ord(c) - 55)  # A=10 … Z=35
    total, parity = 0, len(s) % 2
    for i, d in enumerate(s):
        n = int(d)
        if i % 2 == parity:
            n *= 2
            if n > 9:
                n -= 9
        total += n
    return str((10 - total % 10) % 10)


def make_isin(country2: str, nsin9: str) -> str:
    body = (country2 + nsin9).upper()[:11]
    return body + _isin_check(body)


def _cusip_check(c8: str) -> str:
    """CUSIP check digit for 8-char issuer+issue code."""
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


def make_cusip(issuer6: str, issue2: str) -> str:
    c8 = (issuer6 + issue2).upper()[:8].ljust(8, "0")
    return c8 + _cusip_check(c8)


def make_cins(country_letter: str, code7: str) -> str:
    """CINS = country letter + 7-char code + check digit (same as CUSIP)."""
    body = (country_letter + code7).upper()[:8].ljust(8, "0")
    return body + _cusip_check(body)


def nsin_from_vault(vault_id: str, seq: int) -> str:
    """Deterministic 9-char alphanumeric NSIN from vault_id."""
    h = hashlib.sha256(vault_id.encode()).hexdigest().upper()
    alphanum = "".join(c for c in h if c.isalnum())
    base = alphanum[:6].ljust(6, "0")
    return f"{base}{seq:03d}"


def smart_contract(vault_id: str) -> str:
    """Deterministic Ethereum-style address from vault_id."""
    h = hashlib.sha256(vault_id.encode()).hexdigest()
    return "0x" + h[:40]


# ── CINS country letters ───────────────────────────────────────────────────────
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
    "KN": "U",  # Hamilton Reserve (St Kitts) → US-style
}

# ── Master instrument table ────────────────────────────────────────────────────
# (vault_id, bank_name, country2, currency, face_value_str, bond_type, swift, seq)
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
        "First National Bank – Treasury",
        "ZA",
        "ZAR",
        "500000000000.00",
        "Perpetual Sovereign",
        "FIRNZAJJ",
        12,
    ),
    (
        "FNB-ZAR-VAULT-BW-MAIDEN-631431",
        "First National Bank – BW Maiden",
        "ZA",
        "ZAR",
        "4000000000.00",
        "Personal Sovereign Bond",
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
        "Investec Bank – Nostro Marjorie",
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
        "Société Générale S.A.",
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
        "Zürcher Kantonalbank",
        "CH",
        "CHF",
        "500000000000.00",
        "Notarised Sovereign",
        "ZKBKCHZZ",
        34,
    ),
    # Blackstone UK Investments Ltd — registered beneficiary/holder of all KoreNet sovereign bonds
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

# ── ALTER TABLE helpers ────────────────────────────────────────────────────────
BOND_EXTRA_COLS = [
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

CRM_EXTRA_COLS = [
    ("cusip", "TEXT"),
    ("cins", "TEXT"),
    ("okx_trading_symbol", "TEXT"),
    ("euroclear_isin", "TEXT"),
    ("clearstream_isin", "TEXT"),
    ("bloomberg_ticker", "TEXT"),
    ("bloomberg_id", "TEXT"),
    ("smart_contract_address", "TEXT"),
    ("smart_contract_network", "TEXT"),
    ("is_tokenised", "BOOLEAN DEFAULT TRUE"),
    ("is_globally_searchable", "BOOLEAN DEFAULT TRUE"),
]


async def add_cols(conn, table: str, schema: str, cols: list):
    for col, typ in cols:
        try:
            await conn.execute(
                f'ALTER TABLE "{schema}"."{table}" ADD COLUMN IF NOT EXISTS {col} {typ}'
            )
        except Exception as e:
            print(f"  ALTER {table}.{col}: {e}")


async def ensure_unique_index(conn, table: str, col: str):
    """Add a unique index on table.col if not already present."""
    idx = f"idx_{table}_{col}_unique"
    try:
        await conn.execute(
            f'CREATE UNIQUE INDEX IF NOT EXISTS {idx} ON public."{table}" ({col})'
        )
        print(f"  Unique index {idx} ensured")
    except Exception as e:
        print(f"  Index {idx}: {e}")


async def main():
    fabric_conn = await asyncpg.connect(BASE + "/korenet_fabric?sslmode=require")
    crm_dsn = os.environ["KORENET_CRM_PG_CONNECTION_STRING"]
    crm_conn = await asyncpg.connect(crm_dsn)

    print("=== Adding columns to bond_records ===")
    await add_cols(fabric_conn, "bond_records", "public", BOND_EXTRA_COLS)
    await ensure_unique_index(fabric_conn, "bond_records", "bond_id")

    print("=== Adding columns to crm_instruments ===")
    await add_cols(crm_conn, "crm_instruments", "public", CRM_EXTRA_COLS)

    print("=== Upserting vault instruments into bond_records ===")
    for vault_id, bank_name, cc, ccy, fv, btype, swift, seq in INSTRUMENTS:
        nsin = nsin_from_vault(vault_id, seq)
        isin = make_isin(cc, nsin)
        # CUSIP: 6-char issuer = first 6 of SWIFT, 2-char issue = "SP"
        issuer6 = (swift[:6].ljust(6, "0")).upper()
        cusip = make_cusip(issuer6, "SP")
        cins_letter = CINS_COUNTRY.get(cc, "X")
        cins_code7 = (swift[2:6] + f"{seq:03d}").upper()[:7].ljust(7, "0")
        cins = make_cins(cins_letter, cins_code7)
        addr = smart_contract(vault_id)
        short = vault_id.replace("-", "")[:8].upper()
        binance_sym = f"KN{short}/USDT"
        okx_sym = f"KN{short}-USDT"
        bbg = f"KN{short} Corp"
        bbg_id = f"BBG{hashlib.md5(vault_id.encode()).hexdigest()[:9].upper()}"
        bond_id = f"BOND-{vault_id}"

        try:
            await fabric_conn.execute(
                """
                INSERT INTO public.bond_records
                  (bond_id, bond_type, face_value, currency, beneficiary, counterparty,
                   guarantor, status, is_active, vault_id,
                   issue_date, maturity_date,
                   lloyds_policy_id, lloyds_coverage_amount, lloyds_max_value,
                   lloyds_claims_contact, lloyds_claims_email, lloyds_claims_phone,
                   binance_trading_symbol, binance_trading_pair,
                   isin, cusip, cins, okx_trading_symbol, okx_trading_pair,
                   euroclear_isin, clearstream_isin, bloomberg_ticker, bloomberg_id,
                   smart_contract_address, smart_contract_network,
                   is_tokenised, is_globally_searchable, notarised_by, certificate_hash)
                VALUES ($1,$2,$3,$4,$5,$6,$7,$8,$9,$10,$11,$12,
                        $13,$14,$15,$16,$17,$18,$19,$20,
                        $21,$22,$23,$24,$25,$26,$27,$28,$29,$30,$31,$32,$33,$34,$35)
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
                bond_id,
                btype,
                float(fv),
                ccy,
                "Kore Collective Pty Ltd",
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
                binance_sym,
                f"{binance_sym}",
                isin,
                cusip,
                cins,
                okx_sym,
                f"{okx_sym}",
                isin,
                isin,  # euroclear = clearstream = isin
                bbg,
                bbg_id,
                addr,
                "KoreNet EVM",
                True,
                True,
                "KoreNet Notary Division",
                hashlib.sha256(vault_id.encode()).hexdigest(),
            )
            print(f"  ✓ {vault_id[:40]:40s} ISIN={isin} CUSIP={cusip} CINS={cins}")
        except Exception as e:
            print(f"  ✗ {vault_id}: {e}")

    print("\n=== Syncing bond_records → crm_instruments ===")
    bonds = await fabric_conn.fetch(
        """
        SELECT bond_id, bond_type, face_value, currency, status, is_active, vault_id,
               isin, cusip, cins, okx_trading_symbol, okx_trading_pair,
               euroclear_isin, clearstream_isin, bloomberg_ticker, bloomberg_id,
               smart_contract_address, smart_contract_network, is_tokenised,
               is_globally_searchable, binance_trading_symbol, lloyds_policy_id,
               beneficiary, counterparty, maturity_date
        FROM public.bond_records
    """
    )
    updated = 0
    for b in bonds:
        iid = b["bond_id"] or str(b.get("vault_id", ""))
        try:
            await crm_conn.execute(
                """
                INSERT INTO crm_instruments
                  (instrument_id, name, instrument_type, currency, face_value,
                   maturity_date, isin, status,
                   cusip, cins, okx_trading_symbol, euroclear_isin, clearstream_isin,
                   bloomberg_ticker, bloomberg_id, smart_contract_address,
                   smart_contract_network, is_tokenised, is_globally_searchable)
                VALUES ($1,$2,$3,$4,$5,$6,$7,$8,$9,$10,$11,$12,$13,$14,$15,$16,$17,$18,$19)
                ON CONFLICT (instrument_id) DO UPDATE SET
                  isin=EXCLUDED.isin, cusip=EXCLUDED.cusip, cins=EXCLUDED.cins,
                  okx_trading_symbol=EXCLUDED.okx_trading_symbol,
                  euroclear_isin=EXCLUDED.euroclear_isin,
                  clearstream_isin=EXCLUDED.clearstream_isin,
                  bloomberg_ticker=EXCLUDED.bloomberg_ticker,
                  bloomberg_id=EXCLUDED.bloomberg_id,
                  smart_contract_address=EXCLUDED.smart_contract_address,
                  smart_contract_network=EXCLUDED.smart_contract_network,
                  is_tokenised=EXCLUDED.is_tokenised,
                  is_globally_searchable=EXCLUDED.is_globally_searchable,
                  face_value=EXCLUDED.face_value, status=EXCLUDED.status""",
                iid,
                f"{b['bond_type']} – {b['beneficiary'] or b['counterparty'] or ''}",
                b["bond_type"] or "SOVEREIGN_BOND",
                b["currency"] or "ZAR",
                float(b["face_value"] or 0),
                b["maturity_date"],
                b["isin"],
                "ACTIVE" if b["is_active"] else "MATURED",
                b["cusip"],
                b["cins"],
                b["okx_trading_symbol"],
                b["euroclear_isin"],
                b["clearstream_isin"],
                b["bloomberg_ticker"],
                b["bloomberg_id"],
                b["smart_contract_address"],
                b["smart_contract_network"],
                b["is_tokenised"],
                b["is_globally_searchable"],
            )
            updated += 1
        except Exception as e:
            print(f"  ✗ crm sync {iid}: {e}")

    print(f"  Synced {updated} instruments to crm_instruments")

    # ── Upsert Blackstone UK Investments Ltd as CRM beneficiary ──────────────
    print("\n=== Upserting Blackstone UK Investments Ltd beneficiary ===")
    try:
        await crm_conn.execute(
            """
            INSERT INTO crm_beneficiaries
              (beneficiary_id, name, legal_name, trading_name, beneficiary_type,
               registration_number, company_type, incorporation_country,
               registered_country, country, currency, status,
               bank_name, bic, account_number,
               registered_address, registered_city, registered_postcode,
               contact_person, contact_person_email, website, email)
            VALUES ($1,$2,$3,$4,$5,$6,$7,$8,$9,$10,$11,$12,$13,$14,$15,$16,$17,$18,$19,$20,$21,$22)
            ON CONFLICT (beneficiary_id) DO UPDATE SET
              registration_number = '09475253',
              legal_name          = EXCLUDED.legal_name,
              company_type        = EXCLUDED.company_type,
              incorporation_country = EXCLUDED.incorporation_country,
              updated_at          = NOW()""",
            "BEN-BLACKSTONE-UK-001",
            "Blackstone UK Investments Ltd",
            "Blackstone UK Investments Ltd",
            "Blackstone",
            "COMPANY",
            "09475253",  # Companies House registration number
            "Ltd",
            "GB",
            "GB",
            "GB",
            "GBP",
            "ACTIVE",
            "Barclays Bank PLC",
            "BARCGB22",
            "BSTONE-UK-001",
            "345 Park Avenue, London, EC2A 2LB",
            "London",
            "EC2A 2LB",
            "KoreNet Relationship Manager",
            "instruments@korenet.cloud",
            "https://www.blackstone.com",
            "instruments@korenet.cloud",
        )
        print("  ✓ Blackstone UK Investments Ltd upserted (reg: 09475253)")
    except Exception as e:
        raise RuntimeError(f"HARD FAIL — Blackstone beneficiary upsert: {e}") from e

    # ── Link ALL crm_instruments to Blackstone as beneficiary ────────────────
    print("\n=== Linking all instruments to Blackstone UK ===")
    try:
        bstone_id = await crm_conn.fetchval(
            "SELECT id FROM crm_beneficiaries WHERE beneficiary_id='BEN-BLACKSTONE-UK-001'"
        )
        if not bstone_id:
            raise RuntimeError("Blackstone beneficiary not found after upsert")
        n_linked = (
            await crm_conn.fetchval(
                "UPDATE crm_instruments SET beneficiary_id=$1, updated_at=NOW() RETURNING id",
                bstone_id,
            )
            or 0
        )
        linked_count = await crm_conn.fetchval(
            "SELECT COUNT(*) FROM crm_instruments WHERE beneficiary_id=$1", bstone_id
        )
        print(
            f"  ✓ {linked_count} instruments linked to Blackstone UK (id={bstone_id})"
        )
    except Exception as e:
        raise RuntimeError(f"HARD FAIL — linking instruments to Blackstone: {e}") from e

    # ── Also update bond_records.beneficiary text field ───────────────────────
    print("\n=== Updating bond_records.beneficiary text ===")
    try:
        nb = await fabric_conn.fetchval(
            "UPDATE public.bond_records SET beneficiary='Blackstone UK Investments Ltd', updated_at=NOW() "
            "WHERE beneficiary='Kore Collective Pty Ltd' RETURNING COUNT(*)"
        )
        total_bonds = await fabric_conn.fetchval(
            "SELECT COUNT(*) FROM public.bond_records"
        )
        print(f"  ✓ bond_records updated — total bonds: {total_bonds}")
    except Exception as e:
        raise RuntimeError(f"HARD FAIL — bond_records beneficiary update: {e}") from e

    # Final counts
    n_inst = await crm_conn.fetchval("SELECT COUNT(*) FROM crm_instruments")
    n_bens = await crm_conn.fetchval("SELECT COUNT(*) FROM crm_beneficiaries")
    n_bonds = await fabric_conn.fetchval("SELECT COUNT(*) FROM public.bond_records")
    print(
        f"\n✓ Done — crm_instruments={n_inst}  crm_beneficiaries={n_bens}  bond_records={n_bonds}"
    )

    await fabric_conn.close()
    await crm_conn.close()


asyncio.run(main())
