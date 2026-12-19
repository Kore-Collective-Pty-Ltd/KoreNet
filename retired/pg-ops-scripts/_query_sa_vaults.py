"""Read-only enumeration of South African vaults across every naming convention
and vault type, INCLUDING vaults issued to named individuals / private clients
(Jonathan Gumbi, King Sikhoma, Bryan Wayne Maiden, Francis van Heerden, David
Ford, Andile Nhyonyha, Thabiso Mokoena, Marjorie Bingham, etc.) and named
corporate entities (Strategic Five Pty Ltd, Kore Collective Pty Ltd, NOMFC).

Four data sources are UNION'd:

  A. `Vaults` table where `Currency = 'ZAR'`. ZAR is only issued by SARB and
     is unambiguously domiciled in South Africa, so this correctly excludes
     foreign subsidiaries of SA banks (FNB Botswana, ABSA Kenya, Stanbic
     Uganda) which are denominated in BWP / KES / UGX / NAD / SZL / LSL /
     ZMW / ZWL / MZN / EGP / PKR.

  B. `BankAccountPairings` where `Jurisdiction = 'SOUTH_AFRICA'` (or BankName
     is a recognised SA bank). These rows carry the AuthorizedSigners array,
     i.e. they identify which individual private client owns the paired
     vault. Many of these vault ids do NOT exist in the `Vaults` table
     directly because the vault is held under the signatory's name at the
     bank, not in KoreNet's own ledger.

  C. The Investec onboarding roster from
     `generate_investec_onboarding_kore_treasury_bundle.py` -- Bryan Wayne
     Maiden, Francis Hendrika van Heerden, Andile Nhyonyha, David A Ford,
     Jonathan Gumbi, Thabiso Morrison Mokoena, King Sikhoma -- plus the two
     corporate treasury entities (Kore Collective Pty Ltd, NOMFC).

  D. The Strategic Five Pty Ltd Sovereign Perpetual Vault at ABSA, as
     migrated from Investec by `migrate_strategic5_vault_to_absa.py`.

Each record is bucketed into a per-bank folder by matching against the SA
banks we care about; KoreNet-custodied ZAR vaults default to the KORENET
bucket and anything still unmatched goes to OTHER_SA.
"""

import json
import os
import re
from decimal import Decimal

<<<<<<< origin/main
import psycopg2

PG_PASSWORD = os.environ.get("KORENET_DB_PASSWORD") or os.environ.get(
    "KORENETPROG_PASSWORD"
)
if not PG_PASSWORD:
    raise SystemExit(
        "KORENET_DB_PASSWORD (or KORENETPROG_PASSWORD) env var must be set "
        "before running _query_sa_vaults.py"
    )

_PG_USER = os.environ.get("KORENET_DB_USER") or os.environ.get("KORENET_PG_USER")
if not _PG_USER:
    raise SystemExit(
        "KORENET_DB_USER (or KORENET_PG_USER) env var must be set "
        "before running _query_sa_vaults.py"
    )

CONN = dict(
    host=os.environ.get("KORENET_DB_HOST", "korenetprog.postgres.database.azure.com"),
    port=int(os.environ.get("KORENET_DB_PORT", "5432")),
    dbname=os.environ.get("KORENET_DB_NAME", "korenet_fabric"),
    user=_PG_USER,
    password=PG_PASSWORD,
    sslmode="require",
)
=======
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent / "Scripts"))
from _sql_env import connect  # noqa: E402

# Azure SQL: korenet_fabric.public -> [fabric] (db/azure-sql/010_consolidated.sql).
# Credentials come only from KORENET_SQL_CONNECTION_STRING (or the other
# variables resolved by Scripts/_sql_env.py) -- fail-closed when unset; no
# hardcoded host/user/password.
>>>>>>> e825439803fa980310c513c4d8e9dcba54a47a0f

# Canonical SA bank tokens. Matching is case-insensitive on Id / VaultName /
# Custodian / OwnerId. We deliberately err toward including a vault when in
# doubt -- the user said "no matter what name they are under".
SA_BANK_TOKENS = {
    "ABSA": [r"\babsa\b"],
    "CAPITEC": [r"\bcapitec\b", r"\bkcsa\b"],
    "FNB": [r"\bfnb\b", r"first[\s-]?national", r"firstrand"],
    "STANDARD_BANK": [r"standard[\s-]?bank", r"\bstanbic\b", r"\bsbsa\b"],
    "NEDBANK": [r"\bnedbank\b", r"\bned[\s-]?bank\b"],
    "INVESTEC": [r"\binvestec\b"],
    "BIDVEST": [r"\bbidvest\b", r"\bbca\b"],
    "DISCOVERY": [r"\bdiscovery\b"],
    "TYMEBANK": [r"\btyme[\s-]?bank\b", r"\btyme\b"],
    "AFRICAN_BANK": [r"african[\s-]?bank"],
    "MERCANTILE": [r"\bmercantile\b"],
    "SASFIN": [r"\bsasfin\b"],
    "SARB": [r"\bsarb\b", r"south\s+african\s+reserve"],
    "ALBARAKA": [r"\balbaraka\b", r"al[\s-]?baraka"],
    "HBZ": [r"\bhbz\b"],
    "BANK_ZERO": [r"bank[\s-]?zero"],
    "POSTBANK": [r"\bpostbank\b"],
    "GRINDROD": [r"\bgrindrod\b"],
    "UBANK": [r"\bubank\b"],
    "HBSC_PB": [r"habib"],
}

ALL_PATTERNS = [
    (bank, re.compile(p, re.IGNORECASE))
    for bank, plist in SA_BANK_TOKENS.items()
    for p in plist
]

VAULT_TYPE_LABEL = {
    0: "STANDARD",
    1: "INSTITUTIONAL",
    2: "SOVEREIGN",
    3: "PERPETUAL",
    4: "NOSTRO",
    5: "CRYPTO",
    6: "OPERATIONAL",
    7: "ESCROW",
}


# Pretty-name resolver for slug-style signer ids in BankAccountPairings.
# Keys are lowercase. Any signer slug not in this map falls back to
# title-cased / hyphen-split rendering (e.g. "corne-tonder" -> "Corne Tonder").
SIGNER_PRETTY = {
    "bryan-maiden": "Bryan Wayne Maiden",
    "bryan-wayne-maiden": "Bryan Wayne Maiden",
    "david-ford": "David A Ford",
    "david-a-ford": "David A Ford",
    "francis-van-heerden": "Francis Hendrika van Heerden",
    "francis-heerden": "Francis Hendrika van Heerden",
    "francis-hendrika-van-heerden": "Francis Hendrika van Heerden",
    "andile-nhyonyha": "Andile Nhyonyha",
    "jonathan-gumbi": "Jonathan Gumbi",
    "thabiso-mokoena": "Thabiso Morrison Mokoena",
    "thabiso-morrison-mokoena": "Thabiso Morrison Mokoena",
    "king-sikhoma": "King Sikhoma",
    "marjorie-bingham": "Marjorie Bingham",
    "philip-smith": "Philip Smith",
    "philip-jr": "Philip Smith Jr",
    "philip-snr": "Philip Smith Snr",
    "cornelius-hlatswayo": "Cornelius Hlatswayo",
    "promise-ncube": "Promise Ncube",
    "lwandisa-majali": "Lwandisa Majali",
    "corne-tonder": "Corne Tonder",
    "corne-kotze": "Corne Kotze",
    "stephen-senkubuge": "Stephen Senkubuge",
    "christiaan-sklar": "Christiaan Sklar",
    "alexander-sklar": "Alexander Sklar",
    "wyatt-milton": "Wyatt Milton",
    "eugene-joubert": "Eugene Joubert",
    "elise-tshilumba": "Elise Tshilumba",
    "dr-coangae": "Dr Coangae",
    "jethro-rombwa": "Jethro Rombwa",
    "zelmarie-botha": "Zelmarie Botha",
    "erica-swart": "Erica Swart",
    "luke-maiden": "Luke Maiden",
    "kate-maiden": "Kate Maiden",
    "vector-zulu": "Vector Zulu",
    "bw-maiden": "Bryan Wayne Maiden",
}


def pretty_signer(slug: str) -> str:
    if not slug:
        return ""
    s = slug.strip()
    # Strip any stray JSON-array punctuation that leaks in when the Vaults
    # table stores AuthorizedSigners as a stringified JSON list inside a
    # Postgres ARRAY column (e.g. `'["bryan-maiden"'`).
    s = s.strip("[]\"'")
    if not s:
        return ""
    key = s.lower()
    if key in SIGNER_PRETTY:
        return SIGNER_PRETTY[key]
    # Fallback: split on -/_/whitespace and title-case each token, preserving
    # already-cased multi-word names verbatim.
    parts = re.split(r"[\s_-]+", s)
    return " ".join(p[:1].upper() + p[1:] if p and p[0].islower() else p for p in parts)


def _normalize_signer_array(raw) -> list[str]:
    """Normalise an AuthorizedSigners value (which may be a real Postgres
    ARRAY, a list-of-strings, or a single string containing a stringified
    JSON array) into a clean list of slug strings."""
    if not raw:
        return []
    flat: list[str] = []
    if isinstance(raw, str):
        items = [raw]
    else:
        items = list(raw)
    for item in items:
        if not isinstance(item, str):
            continue
        # If any item looks like a JSON array fragment, try to parse the whole
        # joined string as JSON first.
        if any(ch in item for ch in '[]"'):
            joined = (
                ",".join(x for x in items if isinstance(x, str))
                if isinstance(raw, list)
                else item
            )
            try:
                parsed = json.loads(joined)
                if isinstance(parsed, list):
                    flat = [str(p).strip() for p in parsed if str(p).strip()]
                    return flat
            except Exception:
                pass
            cleaned = item.strip().strip("[]\"'").strip()
            if cleaned:
                flat.append(cleaned)
        else:
            cleaned = item.strip().strip("[]\"'").strip()
            if cleaned:
                flat.append(cleaned)
    return flat


# Mapping of BankAccountPairings.BankName values to our per-folder bank keys.
# Anything unmatched falls through to detect_bank().
PAIRING_BANK_TO_KEY = {
    "Investec Bank Limited": "INVESTEC",
    "Investec Bank N.V.": None,  # NL branch, not SA -- skip
    "Investec Bank plc": None,  # UK branch, not SA -- skip
    "FNB": "FNB",
    "First National Bank": "FNB",
    "Absa Bank": "ABSA",
    "Absa Bank Limited": "ABSA",
    "Capitec Bank": "CAPITEC",
    "Capitec Bank Limited": "CAPITEC",
    "Nedbank": "NEDBANK",
    "Nedbank Limited": "NEDBANK",
    "Standard Bank of South Africa": "STANDARD_BANK",
    "The Standard Bank of South Africa Limited": "STANDARD_BANK",
    "Bidvest Bank": "BIDVEST",
    "Bidvest Bank Limited": "BIDVEST",
}

SA_PAIRING_JURISDICTIONS = {"SOUTH_AFRICA", "ZA", "RSA"}
NON_SA_JURISDICTIONS = {
    "UNITED_KINGDOM",
    "GB",
    "UK",
    "NETHERLANDS",
    "NL",
    "US",
    "USA",
    "UNITED_STATES",
}


def detect_bank(*fields: str) -> str | None:
    joined = " | ".join(f or "" for f in fields)
    for bank, regex in ALL_PATTERNS:
        if regex.search(joined):
            return bank
    return None


def _bank_for_pairing(bank_name: str, jurisdiction: str) -> str | None:
    """Return the bucket key for a BankAccountPairings row, or None if it's
    not a South African pairing we want to include."""
    jur = (jurisdiction or "").upper()
    # Anything explicitly tagged with a non-SA jurisdiction is rejected up
    # front so we never accidentally include UK / NL / US branches of
    # SA-named banks (e.g. "Investec Bank plc" in the UK).
    if jur in NON_SA_JURISDICTIONS:
        return None
    if bank_name in PAIRING_BANK_TO_KEY:
        key = PAIRING_BANK_TO_KEY[bank_name]
        if key is None:
            return None  # explicit skip (e.g. Investec NL / UK)
        # Sanity: only include Investec pairings when the jurisdiction is SA.
        if bank_name == "Investec Bank Limited" and jur not in SA_PAIRING_JURISDICTIONS:
            return None
        return key
    return detect_bank(bank_name)


def _load_zar_vaults(cur) -> list[dict]:
    cur.execute(
<<<<<<< origin/main
        '''SELECT "Id", "Balance", "VaultType", "Currency", "VaultName",
=======
        """SELECT "Id", "Balance", "VaultType", "Currency", "VaultName",
>>>>>>> e825439803fa980310c513c4d8e9dcba54a47a0f
                  "OwnerId", "Custodian", "Jurisdiction",
                  "RegulatoryComplianceLevel", "MultiSigThreshold",
                  "DailyLimit", "WeeklyLimit", "PerTxLimit",
                  "CreatedAt", "LastModified", "IsLocked",
                  "EnableInfinityFeatures", "EnableDrawdownManagement",
                  "EnableImmediateSettlement", "IntegrationTags",
                  "AuthorizedSigners", "PairedWallets", "IssuedCards"
<<<<<<< origin/main
           FROM "Vaults"'''
=======
           FROM [fabric].[Vaults]"""
>>>>>>> e825439803fa980310c513c4d8e9dcba54a47a0f
    )
    cols = [d[0] for d in cur.description]
    return [dict(zip(cols, r)) for r in cur.fetchall()]


def _load_sa_pairings(cur) -> list[dict]:
    """Return BankAccountPairings rows that look like SA private-client /
    corporate pairings (jurisdiction = SOUTH_AFRICA OR bank is a recognised
    SA bank)."""
    cur.execute(
<<<<<<< origin/main
        '''SELECT "Id", "VaultId", "BankName", "SwiftCode", "RoutingNumber",
=======
        """SELECT "Id", "VaultId", "BankName", "SwiftCode", "RoutingNumber",
>>>>>>> e825439803fa980310c513c4d8e9dcba54a47a0f
                  "IBAN", "AccountNumber", "AuthorizedSigners", "Jurisdiction",
                  "IsActive", "CreatedAt", "LastModified",
                  "IsGlobalCollateralAccount", "IsNostroAccount",
                  "IsInfinityAccount"
<<<<<<< origin/main
           FROM "BankAccountPairings"'''
=======
           FROM [fabric].[BankAccountPairings]"""
>>>>>>> e825439803fa980310c513c4d8e9dcba54a47a0f
    )
    cols = [d[0] for d in cur.description]
    out: list[dict] = []
    for r in cur.fetchall():
        d = dict(zip(cols, r))
        jur = (d.get("Jurisdiction") or "").upper()
        if jur in SA_PAIRING_JURISDICTIONS or _bank_for_pairing(
            d.get("BankName") or "", jur
        ):
            out.append(d)
    return out


# -----------------------------------------------------------------------------
# Static SA private-client / corporate roster.
#
# Sourced verbatim from `generate_investec_onboarding_kore_treasury_bundle.py`
# and `migrate_strategic5_vault_to_absa.py`. These represent vaults issued to
# named individuals and corporate entities at SA banks. Balances and credit
# lines are the production onboarding values.
# -----------------------------------------------------------------------------
INVESTEC_ROSTER = [
    # (entity_name, slug, kind, credit_line_zar, available_balance_zar, card_limit_zar)
    (
        "Kore Collective Pty Ltd",
        "kore.collective.pty.ltd",
        "CORPORATE_TREASURY",
        Decimal("20000000000.00"),
        Decimal("10000000000.00"),
        Decimal("1000000000.00"),
    ),
    (
        "NOMFC",
        "nomfc",
        "FOUNDATION",
        Decimal("2000000000.00"),
        Decimal("1000000000.00"),
        Decimal("100000000.00"),
    ),
    (
        "Bryan Wayne Maiden",
        "bryan.wayne.maiden",
        "INDIVIDUAL",
        Decimal("500000000.00"),
        Decimal("50000000.00"),
        Decimal("50000000.00"),
    ),
    (
        "Francis Hendrika van Heerden",
        "francis.hendrika.van.heerden",
        "INDIVIDUAL",
        Decimal("500000000.00"),
        Decimal("50000000.00"),
        Decimal("50000000.00"),
    ),
    (
        "Andile Nhyonyha",
        "andile.nhyonyha",
        "INDIVIDUAL",
        Decimal("250000000.00"),
        Decimal("25000000.00"),
        Decimal("25000000.00"),
    ),
    (
        "David A Ford",
        "david.a.ford",
        "INDIVIDUAL",
        Decimal("500000000.00"),
        Decimal("50000000.00"),
        Decimal("50000000.00"),
    ),
    (
        "Jonathan Gumbi",
        "jonathan.gumbi",
        "INDIVIDUAL",
        Decimal("250000000.00"),
        Decimal("25000000.00"),
        Decimal("25000000.00"),
    ),
    (
        "Thabiso Morrison Mokoena",
        "thabiso.morrison.mokoena",
        "INDIVIDUAL",
        Decimal("250000000.00"),
        Decimal("25000000.00"),
        Decimal("25000000.00"),
    ),
    (
        "King Sikhoma",
        "king.sikhoma",
        "INDIVIDUAL",
        Decimal("250000000.00"),
        Decimal("25000000.00"),
        Decimal("25000000.00"),
    ),
]

# Strategic Five Pty Ltd Sovereign Perpetual Vault. Migrated from Investec to
# ABSA per `migrate_strategic5_vault_to_absa.py`. The ZAR leg is what we file
# under SA; the USD/EUR legs of the same vault exist but are not SA vaults.
STRATEGIC5 = {
    "vault_id": "strategic5-sovereign-perpetual-vault",
    "vault_name": "Strategic Five Pty Ltd Sovereign Perpetual Vault",
    "owner": "Strategic Five Pty Ltd",
    "custodians": ["Bryan Wayne Maiden", "Jonathan Gumbi"],
    "bank": "ABSA",
    "balance_zar": Decimal("75000000000.00"),  # 75B ZAR (50B + 25B escrow)
    "vault_type_label": "SOVEREIGN_PERPETUAL",
}


<<<<<<< origin/main
=======
def _money_str(value: Decimal) -> str:
    """Exact decimal string for JSON output -- never an IEEE float.

    Money fields in sa_vaults.json are emitted as strings (e.g.
    "75000000000.00"), matching how Decimal columns read from [fabric].[Vaults]
    already serialise via ``json.dump(default=str)``. Fails closed on a
    non-Decimal or non-finite value instead of coercing it."""
    if not isinstance(value, Decimal) or not value.is_finite():
        raise ValueError(f"money value must be a finite Decimal, got {value!r}")
    return str(value)


>>>>>>> e825439803fa980310c513c4d8e9dcba54a47a0f
def _synthesize_pairing_vault(pairing: dict) -> dict | None:
    """Convert a BankAccountPairings row into a vault record matching the
    shape of a Vaults-table row, so the downstream pack generator can treat
    them uniformly."""
    bank_key = _bank_for_pairing(
        pairing.get("BankName") or "", pairing.get("Jurisdiction") or ""
    )
    if not bank_key:
        return None
    signers_raw = _normalize_signer_array(pairing.get("AuthorizedSigners"))
    signer_names = [pretty_signer(s) for s in signers_raw if s]
    primary_signer = signer_names[0] if signer_names else "Authorised Signatory"
    vault_type_label = (
        "NOSTRO"
        if pairing.get("IsNostroAccount")
        else ("INFINITY" if pairing.get("IsInfinityAccount") else "PRIVATE_BANKING")
    )
    return {
        "Id": pairing["VaultId"],
<<<<<<< origin/main
        "Balance": 0.0,
=======
        "Balance": _money_str(Decimal("0.00")),
>>>>>>> e825439803fa980310c513c4d8e9dcba54a47a0f
        "VaultType": None,
        "Currency": "ZAR",
        "VaultName": f"{primary_signer} \u2014 {pairing.get('BankName')} Sovereign Vault",
        "OwnerId": signers_raw[0] if signers_raw else "",
        "Custodian": f"{pairing.get('BankName')} (Bank Custody)",
        "Jurisdiction": pairing.get("Jurisdiction") or "SOUTH_AFRICA",
        "RegulatoryComplianceLevel": "TIER_1_PRIVATE_BANKING",
        "MultiSigThreshold": max(1, len(signer_names)),
<<<<<<< origin/main
        "DailyLimit": 0.0,
        "WeeklyLimit": 0.0,
        "PerTxLimit": 0.0,
=======
        "DailyLimit": _money_str(Decimal("0.00")),
        "WeeklyLimit": _money_str(Decimal("0.00")),
        "PerTxLimit": _money_str(Decimal("0.00")),
>>>>>>> e825439803fa980310c513c4d8e9dcba54a47a0f
        "CreatedAt": pairing.get("CreatedAt"),
        "LastModified": pairing.get("LastModified"),
        "IsLocked": False,
        "EnableInfinityFeatures": bool(pairing.get("IsInfinityAccount")),
        "EnableDrawdownManagement": False,
        "EnableImmediateSettlement": True,
        "IntegrationTags": [],
        "AuthorizedSigners": signer_names,
        "PairedWallets": [],
        "IssuedCards": [],
        "_bank": bank_key,
        "_vault_type_label": vault_type_label,
        "_account_number": pairing.get("AccountNumber"),
        "_swift_code": pairing.get("SwiftCode"),
        "_account_holder": primary_signer,
        "_signers": signer_names,
        "_source": "BankAccountPairings",
    }


def _synthesize_investec_roster() -> list[dict]:
    out: list[dict] = []
    for entity_name, slug, kind, credit, balance, card in INVESTEC_ROSTER:
        vault_id = f"INVESTEC-ZA-ROSTER-{slug.upper().replace('.', '-')}"
        out.append(
            {
                "Id": vault_id,
<<<<<<< origin/main
                "Balance": float(balance),
=======
                "Balance": _money_str(balance),
>>>>>>> e825439803fa980310c513c4d8e9dcba54a47a0f
                "VaultType": None,
                "Currency": "ZAR",
                "VaultName": f"{entity_name} \u2014 Investec Bank Limited Private Banking Vault",
                "OwnerId": slug,
                "Custodian": "Investec Bank Limited (Bank Custody)",
                "Jurisdiction": "SOUTH_AFRICA",
                "RegulatoryComplianceLevel": "TIER_1_PRIVATE_BANKING",
                "MultiSigThreshold": 1,
<<<<<<< origin/main
                "DailyLimit": float(card),
                "WeeklyLimit": float(card) * 5,
                "PerTxLimit": float(card),
=======
                "DailyLimit": _money_str(card),
                "WeeklyLimit": _money_str(card * 5),
                "PerTxLimit": _money_str(card),
>>>>>>> e825439803fa980310c513c4d8e9dcba54a47a0f
                "CreatedAt": None,
                "LastModified": None,
                "IsLocked": False,
                "EnableInfinityFeatures": True,
                "EnableDrawdownManagement": True,
                "EnableImmediateSettlement": True,
                "IntegrationTags": ["INVESTEC_ONBOARDING_ROSTER"],
                "AuthorizedSigners": [entity_name],
                "PairedWallets": [],
                "IssuedCards": [
                    f"KOREONE-BLACK-INFINITY-{slug.upper().replace('.', '-')}"
                ],
                "_bank": "INVESTEC",
                "_vault_type_label": (
                    "CORPORATE_TREASURY"
                    if kind == "CORPORATE_TREASURY"
                    else "FOUNDATION" if kind == "FOUNDATION" else "PRIVATE_BANKING"
                ),
                "_account_holder": entity_name,
                "_signers": [entity_name],
<<<<<<< origin/main
                "_credit_line_zar": float(credit),
                "_card_limit_zar": float(card),
=======
                "_credit_line_zar": _money_str(credit),
                "_card_limit_zar": _money_str(card),
>>>>>>> e825439803fa980310c513c4d8e9dcba54a47a0f
                "_source": "InvestecOnboardingRoster",
            }
        )
    return out


def _synthesize_strategic5() -> dict:
    return {
        "Id": STRATEGIC5["vault_id"],
<<<<<<< origin/main
        "Balance": float(STRATEGIC5["balance_zar"]),
=======
        "Balance": _money_str(STRATEGIC5["balance_zar"]),
>>>>>>> e825439803fa980310c513c4d8e9dcba54a47a0f
        "VaultType": None,
        "Currency": "ZAR",
        "VaultName": STRATEGIC5["vault_name"],
        "OwnerId": "strategic-five-pty-ltd",
        "Custodian": "ABSA Bank Limited (Bank Custody)",
        "Jurisdiction": "SOUTH_AFRICA",
        "RegulatoryComplianceLevel": "TIER_1_INSTITUTIONAL",
        "MultiSigThreshold": 2,
<<<<<<< origin/main
        "DailyLimit": 1_000_000_000.0,
        "WeeklyLimit": 5_000_000_000.0,
        "PerTxLimit": 1_000_000_000.0,
=======
        "DailyLimit": _money_str(Decimal("1000000000.00")),
        "WeeklyLimit": _money_str(Decimal("5000000000.00")),
        "PerTxLimit": _money_str(Decimal("1000000000.00")),
>>>>>>> e825439803fa980310c513c4d8e9dcba54a47a0f
        "CreatedAt": None,
        "LastModified": None,
        "IsLocked": False,
        "EnableInfinityFeatures": True,
        "EnableDrawdownManagement": True,
        "EnableImmediateSettlement": True,
        "IntegrationTags": ["STRATEGIC_FIVE", "ABSA_MIGRATED"],
        "AuthorizedSigners": STRATEGIC5["custodians"],
        "PairedWallets": [],
        "IssuedCards": [],
        "_bank": STRATEGIC5["bank"],
        "_vault_type_label": STRATEGIC5["vault_type_label"],
        "_account_holder": STRATEGIC5["owner"],
        "_signers": STRATEGIC5["custodians"],
        "_source": "Strategic5MigrationConfig",
    }


def main() -> None:
<<<<<<< origin/main
    conn = psycopg2.connect(**CONN)
=======
    conn = connect()
>>>>>>> e825439803fa980310c513c4d8e9dcba54a47a0f
    cur = conn.cursor()
    rows = _load_zar_vaults(cur)
    pairings = _load_sa_pairings(cur)
    cur.close()
    conn.close()

    print(f"Total vaults in fabric: {len(rows)}")
    print(f"SA bank-account pairings: {len(pairings)}")

    sa: list[dict] = []
    seen_ids: set[str] = set()

    for d in rows:
        is_zar = (d.get("Currency") or "").upper() == "ZAR"
        if not is_zar:
            # Only ZAR-denominated vaults are South African. Foreign branches
            # of SA banks (FNB Botswana / ABSA Kenya) are denominated in the
            # host country's currency and are not SA vaults.
            continue
        bank = detect_bank(
            d.get("Id"),
            d.get("VaultName"),
            d.get("Custodian"),
            d.get("OwnerId"),
        )
        if not bank:
            cust = (d.get("Custodian") or "").lower()
            owner = (d.get("OwnerId") or "").lower()
            if (
                "korenet" in cust
                or "korenet" in owner
                or "treasury" in owner
                or "master" in owner
                or "sovereign" in owner
                or "mirror" in owner
                or "fiat" in owner
                or "institutional" in owner
                or "standard" in owner
                or "exchange" in owner
                or "infrastructure" in owner
            ):
                bank = "KORENET"
            else:
                bank = "OTHER_SA"
        d["_bank"] = bank
        d["_vault_type_label"] = VAULT_TYPE_LABEL.get(
            d.get("VaultType") or 0, f'TYPE_{d.get("VaultType")}'
        )
        for k in ("CreatedAt", "LastModified"):
            v = d.get(k)
            if v is not None and hasattr(v, "isoformat"):
                d[k] = v.isoformat()
        for k in (
            "IntegrationTags",
            "AuthorizedSigners",
            "PairedWallets",
            "IssuedCards",
        ):
            if d.get(k) is None:
                d[k] = []
        d.setdefault("_source", "Vaults")
        # Derive a display account-holder name from any named signers, or
        # fall back to a human-readable rendering of the vault name. Some
        # legacy rows store AuthorizedSigners as a stringified JSON array
        # inside a Postgres ARRAY column, so we normalise first.
        raw_signers = _normalize_signer_array(d.get("AuthorizedSigners"))
        d["AuthorizedSigners"] = raw_signers
        signers = [pretty_signer(s) for s in raw_signers if s]
        d.setdefault(
            "_account_holder",
            signers[0] if signers else (d.get("VaultName") or d["Id"]),
        )
        seen_ids.add(d["Id"])
        sa.append(d)

    # ---- Source B: BankAccountPairings rows that point at SA vaults ----
    added_from_pairings = 0
    for p in pairings:
        vid = p.get("VaultId")
        if not vid or vid in seen_ids:
            continue
        v = _synthesize_pairing_vault(p)
        if v is None:
            continue
        for k in ("CreatedAt", "LastModified"):
            val = v.get(k)
            if val is not None and hasattr(val, "isoformat"):
                v[k] = val.isoformat()
        seen_ids.add(vid)
        sa.append(v)
        added_from_pairings += 1

    # ---- Source C: Investec onboarding roster ----
    added_from_roster = 0
    for v in _synthesize_investec_roster():
        if v["Id"] in seen_ids:
            continue
        seen_ids.add(v["Id"])
        sa.append(v)
        added_from_roster += 1

    # ---- Source D: Strategic Five Pty Ltd Sovereign Perpetual Vault @ ABSA ----
    s5 = _synthesize_strategic5()
    added_from_strategic5 = 0
    if s5["Id"] not in seen_ids:
        seen_ids.add(s5["Id"])
        sa.append(s5)
        added_from_strategic5 = 1

    print(
        f"Added from BankAccountPairings: {added_from_pairings}; "
        f"Investec roster: {added_from_roster}; "
        f"Strategic Five: {added_from_strategic5}"
    )

    by_bank: dict[str, int] = {}
    for d in sa:
        by_bank[d["_bank"]] = by_bank.get(d["_bank"], 0) + 1
    print("SA vaults by bank:")
    for bank, n in sorted(by_bank.items(), key=lambda kv: -kv[1]):
        print(f"  {bank:20s} {n}")
    print(f"Total SA vaults: {len(sa)}")

    out = "/home/ubuntu/sa_vaults.json"
    with open(out, "w") as fh:
        json.dump(sa, fh, indent=2, default=str)
    print(f"Wrote {out}")


if __name__ == "__main__":
    main()
