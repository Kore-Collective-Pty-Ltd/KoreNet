#!/usr/bin/env python3
"""Generate welcome-pack YAMLs for every BIC in the bank directory.

Reads CardManagementPortal.Module/wwwroot/data/bic-database.json (the local
snapshot of the global SWIFT BIC directory, ~32,439 entries) and creates one
welcome-packs/<slug>/config/bank-config.yaml per BIC entry, where slug is the
lowercased BIC code.

Country-specific payment rails / currency are derived from
KORS.GoLive.Module/Services/BicDirectoryRegistry.cs (the authoritative country
directory used by the C# BIC generator). Regulators and jurisdiction are
mapped per-country from a curated table below.

The generator skips slugs that already exist as welcome-packs (the
human-curated welcome-packs are the authoritative source for those banks; we
do not overwrite them).
"""

from __future__ import annotations

import json
import re
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
BIC_DB = (
    REPO_ROOT / "CardManagementPortal.Module" / "wwwroot" / "data" / "bic-database.json"
)
REGISTRY_CS = REPO_ROOT / "KORS.GoLive.Module" / "Services" / "BicDirectoryRegistry.cs"
WELCOME_PACKS = REPO_ROOT / "welcome-packs"

ABOR_PLACEHOLDER = "ABOR"

COUNTRY_TUPLE_RE = re.compile(
    r'\("([A-Z]{2})",\s*"[A-Z]{2}",\s*"([A-Z]{3})",\s*new\[\]\s*\{\s*((?:"[^"]+"\s*,?\s*)+)\s*\},\s*\d+\)'
)

COUNTRY_REGULATORS: dict[str, tuple[str, list[str]]] = {
    "US": ("FED", ["OCC", "FDIC", "FED", "SEC"]),
    "CA": ("OSFI", ["OSFI", "BOC", "FINTRAC"]),
    "MX": ("CNBV", ["CNBV", "BANXICO", "CONDUSEF"]),
    "BR": ("BCB", ["BCB", "CVM", "COAF"]),
    "AR": ("BCRA", ["BCRA", "CNV", "UIF"]),
    "CL": ("CMF", ["CMF", "BCCh"]),
    "CO": ("SFC", ["SFC", "BANREP"]),
    "PE": ("SBS", ["SBS", "BCRP"]),
    "VE": ("SUDEBAN", ["SUDEBAN", "BCV"]),
    "UY": ("BCU", ["BCU"]),
    "PY": ("BCP", ["BCP"]),
    "BO": ("ASFI", ["ASFI", "BCB"]),
    "EC": ("SB", ["SB", "BCE"]),
    "PA": ("SBP", ["SBP"]),
    "CR": ("SUGEF", ["SUGEF", "BCCR"]),
    "GT": ("SIB", ["SIB", "BANGUAT"]),
    "HN": ("CNBS", ["CNBS", "BCH"]),
    "SV": ("SSF", ["SSF", "BCR"]),
    "NI": ("SIBOIF", ["SIBOIF", "BCN"]),
    "DO": ("SB", ["SB", "BCRD"]),
    "JM": ("BOJ", ["BOJ", "FSC"]),
    "TT": ("CBTT", ["CBTT", "TTSEC"]),
    "BB": ("CBB", ["CBB", "FSC"]),
    "BS": ("CBOB", ["CBOB", "SCB"]),
    "BM": ("BMA", ["BMA"]),
    "KY": ("CIMA", ["CIMA"]),
    "VG": ("FSC-BVI", ["FSC-BVI"]),
    "PR": ("OCFI", ["OCFI", "FED", "FDIC"]),
    "HT": ("BRH", ["BRH"]),
    "CU": ("BCC", ["BCC"]),
    "SR": ("CBVS", ["CBVS"]),
    "GY": ("BoG", ["BoG"]),
    "BZ": ("CBB", ["CBB"]),
    "GB": ("PRA", ["PRA", "FCA", "BoE"]),
    "DE": ("BaFin", ["BaFin", "BBk", "ECB"]),
    "FR": ("ACPR", ["ACPR", "BdF", "ECB"]),
    "IT": ("BdI", ["BdI", "Consob", "ECB"]),
    "ES": ("BdE", ["BdE", "CNMV", "ECB"]),
    "NL": ("DNB", ["DNB", "AFM", "ECB"]),
    "BE": ("NBB", ["NBB", "FSMA", "ECB"]),
    "AT": ("OeNB", ["OeNB", "FMA", "ECB"]),
    "CH": ("FINMA", ["FINMA", "SNB"]),
    "SE": ("FI", ["FI", "Riksbank"]),
    "NO": ("Finanstilsynet", ["Finanstilsynet", "Norges-Bank"]),
    "DK": ("DFSA", ["DFSA", "Nationalbanken"]),
    "FI": ("FIN-FSA", ["FIN-FSA", "BoF", "ECB"]),
    "IE": ("CBI", ["CBI", "ECB"]),
    "PT": ("BdP", ["BdP", "CMVM", "ECB"]),
    "GR": ("BoG-GR", ["BoG-GR", "HCMC", "ECB"]),
    "PL": ("KNF", ["KNF", "NBP"]),
    "CZ": ("CNB", ["CNB"]),
    "SK": ("NBS", ["NBS", "ECB"]),
    "HU": ("MNB", ["MNB"]),
    "RO": ("BNR", ["BNR", "ASF"]),
    "BG": ("BNB", ["BNB", "FSC"]),
    "HR": ("HNB", ["HNB", "ECB"]),
    "SI": ("BS", ["BS", "ECB"]),
    "EE": ("EFSA", ["EFSA", "Eesti-Pank", "ECB"]),
    "LV": ("Latvijas-Banka", ["Latvijas-Banka", "ECB"]),
    "LT": ("LB", ["LB", "ECB"]),
    "CY": ("CBC", ["CBC", "CySEC", "ECB"]),
    "MT": ("MFSA", ["MFSA", "CBM", "ECB"]),
    "LU": ("CSSF", ["CSSF", "BCL", "ECB"]),
    "IS": ("FSA-IS", ["FSA-IS", "CBI-IS"]),
    "LI": ("FMA-LI", ["FMA-LI"]),
    "MC": ("ACPR", ["ACPR"]),
    "AD": ("AFA", ["AFA"]),
    "SM": ("BCSM", ["BCSM"]),
    "RS": ("NBS-RS", ["NBS-RS"]),
    "BA": ("CBBH", ["CBBH"]),
    "AL": ("BoA", ["BoA"]),
    "MK": ("NBRM", ["NBRM"]),
    "ME": ("CBCG", ["CBCG"]),
    "UA": ("NBU", ["NBU"]),
    "MD": ("NBM", ["NBM"]),
    "GE": ("NBG", ["NBG"]),
    "AM": ("CBA-AM", ["CBA-AM"]),
    "AZ": ("CBA-AZ", ["CBA-AZ"]),
    "RU": ("CBR", ["CBR"]),
    "TR": ("BDDK", ["BDDK", "CBRT", "SPK"]),
    "BY": ("NBRB", ["NBRB"]),
    "ZA": ("PA", ["PA", "FSCA", "SARB"]),
    "NG": ("CBN", ["CBN", "NDIC"]),
    "KE": ("CBK", ["CBK"]),
    "GH": ("BoG-GH", ["BoG-GH"]),
    "EG": ("CBE", ["CBE", "FRA"]),
    "MA": ("BKAM", ["BKAM"]),
    "TZ": ("BoT", ["BoT"]),
    "UG": ("BoU", ["BoU"]),
    "ET": ("NBE", ["NBE"]),
    "MU": ("BoM", ["BoM", "FSC-MU"]),
    "BW": ("BoB", ["BoB"]),
    "ZM": ("BoZ", ["BoZ"]),
    "RW": ("BNR-RW", ["BNR-RW"]),
    "SN": ("BCEAO", ["BCEAO"]),
    "CI": ("BCEAO", ["BCEAO"]),
    "CM": ("BEAC", ["BEAC", "COBAC"]),
    "AO": ("BNA", ["BNA"]),
    "MZ": ("BdM", ["BdM"]),
    "TN": ("BCT", ["BCT"]),
    "DZ": ("BoA-DZ", ["BoA-DZ"]),
    "LY": ("CBL", ["CBL"]),
    "ZW": ("RBZ", ["RBZ"]),
    "MW": ("RBM", ["RBM"]),
    "NA": ("BoN", ["BoN"]),
    "LS": ("CBL-LS", ["CBL-LS"]),
    "SZ": ("CBE-SZ", ["CBE-SZ"]),
    "MG": ("BFM", ["BFM"]),
    "SC": ("CBS", ["CBS"]),
    "ML": ("BCEAO", ["BCEAO"]),
    "BF": ("BCEAO", ["BCEAO"]),
    "NE": ("BCEAO", ["BCEAO"]),
    "TG": ("BCEAO", ["BCEAO"]),
    "BJ": ("BCEAO", ["BCEAO"]),
    "GA": ("BEAC", ["BEAC", "COBAC"]),
    "CG": ("BEAC", ["BEAC", "COBAC"]),
    "CD": ("BCC-CD", ["BCC-CD"]),
    "SD": ("CBoS", ["CBoS"]),
    "SO": ("CBS-SO", ["CBS-SO"]),
    "ER": ("BoE-ER", ["BoE-ER"]),
    "DJ": ("BCD", ["BCD"]),
    "JP": ("FSA-JP", ["FSA-JP", "BoJ"]),
    "CN": ("PBoC", ["PBoC", "CBIRC", "CSRC"]),
    "HK": ("HKMA", ["HKMA", "SFC-HK"]),
    "SG": ("MAS", ["MAS"]),
    "AU": ("APRA", ["APRA", "RBA", "ASIC"]),
    "NZ": ("RBNZ", ["RBNZ", "FMA-NZ"]),
    "IN": ("RBI", ["RBI", "SEBI"]),
    "KR": ("FSS", ["FSS", "BoK"]),
    "TW": ("FSC-TW", ["FSC-TW", "CBC"]),
    "TH": ("BoT-TH", ["BoT-TH", "SEC-TH"]),
    "MY": ("BNM", ["BNM", "SC-MY"]),
    "ID": ("OJK", ["OJK", "BI"]),
    "PH": ("BSP", ["BSP", "SEC-PH"]),
    "VN": ("SBV", ["SBV"]),
    "BD": ("BB", ["BB"]),
    "PK": ("SBP-PK", ["SBP-PK", "SECP"]),
    "LK": ("CBSL", ["CBSL"]),
    "MM": ("CBM", ["CBM"]),
    "KH": ("NBC", ["NBC"]),
    "LA": ("BoL", ["BoL"]),
    "BN": ("AMBD", ["AMBD"]),
    "MN": ("BoM-MN", ["BoM-MN"]),
    "AE": ("CBUAE", ["CBUAE", "SCA"]),
    "SA": ("SAMA", ["SAMA", "CMA"]),
    "QA": ("QCB", ["QCB"]),
    "KW": ("CBK-KW", ["CBK-KW"]),
    "BH": ("CBB-BH", ["CBB-BH"]),
    "OM": ("CBO", ["CBO"]),
    "JO": ("CBJ", ["CBJ"]),
    "LB": ("BdL", ["BdL"]),
    "IL": ("BoI", ["BoI", "ISA"]),
    "IR": ("CBI-IR", ["CBI-IR"]),
    "IQ": ("CBI-IQ", ["CBI-IQ"]),
    "SY": ("CBoS-SY", ["CBoS-SY"]),
    "YE": ("CBoY", ["CBoY"]),
    "AF": ("DAB", ["DAB"]),
    "PS": ("PMA", ["PMA"]),
    "FJ": ("RBF", ["RBF"]),
    "PG": ("BPNG", ["BPNG"]),
    "SB": ("CBSI", ["CBSI"]),
    "VU": ("RBV", ["RBV"]),
    "WS": ("CBS-WS", ["CBS-WS"]),
    "TO": ("NRBT", ["NRBT"]),
    "TV": ("NBT", ["NBT"]),
    "NU": ("RBNZ", ["RBNZ"]),
    "AG": ("ECCB", ["ECCB"]),
    "DM": ("ECCB", ["ECCB"]),
    "GD": ("ECCB", ["ECCB"]),
    "KN": ("ECCB", ["ECCB"]),
    "LC": ("ECCB", ["ECCB"]),
    "VC": ("ECCB", ["ECCB"]),
    "CW": ("CBCS", ["CBCS"]),
    "XF": ("MULTI", ["MULTI"]),
}


def parse_country_directory() -> dict[str, tuple[str, list[str]]]:
    src = REGISTRY_CS.read_text()
    out: dict[str, tuple[str, list[str]]] = {}
    for m in COUNTRY_TUPLE_RE.finditer(src):
        cc, ccy, rails_raw = m.group(1), m.group(2), m.group(3)
        rails = [r.strip().strip('"') for r in rails_raw.split(",") if r.strip()]
        if cc not in out:
            out[cc] = (ccy, rails)
    return out


def fallback_country_defaults(cc: str) -> tuple[str, list[str]]:
    """Reasonable defaults for countries not in BicDirectoryRegistry."""
    eu_eur = {"AX", "FO", "GI", "IM", "JE", "GG"}
    xcd = {"AI", "MS"}
    if cc in eu_eur:
        return ("EUR", ["SWIFT", "TARGET2", "SEPA"])
    if cc in xcd:
        return ("XCD", ["SWIFT"])
    pacific = {
        "AS",
        "CK",
        "FM",
        "GU",
        "KI",
        "MH",
        "MP",
        "NR",
        "NF",
        "PF",
        "PW",
        "TK",
        "WF",
        "NC",
        "NU",
    }
    if cc in pacific:
        return ("USD", ["SWIFT"])
    fallback_currency = {
        "BI": "BIF",
        "BQ": "USD",
        "CF": "XAF",
        "CK": "NZD",
        "CV": "CVE",
        "FK": "FKP",
        "GF": "EUR",
        "GL": "DKK",
        "GM": "GMD",
        "GN": "GNF",
        "GP": "EUR",
        "GQ": "XAF",
        "GW": "XOF",
        "KM": "KMF",
        "KP": "KPW",
        "LR": "LRD",
        "MO": "MOP",
        "MQ": "EUR",
        "MR": "MRU",
        "MS": "XCD",
        "NC": "XPF",
        "PF": "XPF",
        "RE": "EUR",
        "SH": "SHP",
        "SS": "SSP",
        "ST": "STN",
        "TC": "USD",
        "TD": "XAF",
        "TF": "EUR",
        "TJ": "TJS",
        "TM": "TMT",
        "UZ": "UZS",
        "VA": "EUR",
        "VI": "USD",
        "YT": "EUR",
    }
    return (fallback_currency.get(cc, "USD"), ["SWIFT"])


def fallback_regulators(cc: str) -> tuple[str, list[str]]:
    return ("LOCAL-REGULATOR", ["LOCAL-REGULATOR"])


def country_to_currency_rails(
    cc: str, registry: dict[str, tuple[str, list[str]]]
) -> tuple[str, list[str]]:
    if cc in registry:
        return registry[cc]
    return fallback_country_defaults(cc)


def country_to_regulators(cc: str) -> tuple[str, list[str]]:
    if cc in COUNTRY_REGULATORS:
        return COUNTRY_REGULATORS[cc]
    return fallback_regulators(cc)


COLOR_PALETTE = [
    ("#003F87", "#FFD700"),
    ("#00754A", "#FFFFFF"),
    ("#EC111A", "#FFFFFF"),
    ("#54B948", "#000000"),
    ("#003B5C", "#E03C31"),
    ("#1D3557", "#E63946"),
    ("#264653", "#E76F51"),
    ("#2A9D8F", "#F4A261"),
    ("#6A0572", "#FFB400"),
    ("#011627", "#FDFFFC"),
]


def palette_for(bic: str) -> tuple[str, str]:
    idx = sum(ord(c) for c in bic) % len(COLOR_PALETTE)
    return COLOR_PALETTE[idx]


def slugify(bic: str) -> str:
    return bic.lower()


def is_valid_bic_for_certificate(bic: str) -> bool:
    if not bic:
        return False
    if ABOR_PLACEHOLDER in bic.upper():
        return False
    if len(bic) not in (8, 11):
        return False
    return True


def write_yaml(path: Path, content: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content)


def render_welcome_pack(
    *,
    name: str,
    bic: str,
    country: str,
    currency: str,
    rails: list[str],
    jurisdiction: str,
    regulators: list[str],
    primary: str,
    secondary: str,
) -> str:
    rail_lines = "\n".join(f'  - type: "{r}"\n    enabled: true' for r in rails)
    reg_lines = "\n".join(f'  - "{r}"' for r in regulators)
    safe_name = name.replace('"', '\\"')
    return (
        "bank:\n"
        f'  name: "{safe_name}"\n'
        f'  swiftCode: "{bic}"\n'
        '  branchCode: "000000000"\n'
        f'  country: "{country}"\n'
        f'  currency: "{currency}"\n'
        f'  jurisdiction: "{jurisdiction}"\n'
        '  riskClass: "MEDIUM"\n'
        "  slaPostingMaxHours: 24\n"
        "  earlyEscalationEnabled: false\n"
        "\n"
        "integration:\n"
        '  apiEndpoint: "https://api.korenet.cloud"\n'
        '  vaultType: "INSTITUTIONAL"\n'
        '  complianceLevel: "TIER_2_DIRECTORY"\n'
        "  weeklyLimit: 100000000.00\n"
        "  dailyLimit: 25000000.00\n"
        "  singleTransactionLimit: 10000000.00\n"
        "  multiSigThreshold: 2\n"
        "\n"
        "paymentRails:\n"
        f"{rail_lines}\n"
        "\n"
        "regulators:\n"
        f"{reg_lines}\n"
        "\n"
        "branding:\n"
        f'  primaryColorHex: "{primary}"\n'
        f'  secondaryColorHex: "{secondary}"\n'
    )


def load_curated_bics(existing_slugs: set[str]) -> set[str]:
    """Return BICs from human-curated welcome-packs (slug != bic-lower) so we
    don't generate duplicate auto-gen welcome-packs for them."""
    import yaml  # type: ignore[import-untyped]

    curated: set[str] = set()
    for slug in existing_slugs:
        cfg = WELCOME_PACKS / slug / "config" / "bank-config.yaml"
        if not cfg.exists():
            continue
        try:
            data = yaml.safe_load(cfg.read_text()) or {}
        except Exception:
            continue
        bic = str(((data.get("bank") or {}).get("swiftCode") or "")).upper()
        if bic and slug != bic.lower():
            curated.add(bic)
    return curated


def main() -> int:
    bic_db = json.loads(BIC_DB.read_text())
    registry = parse_country_directory()
    existing = {p.name for p in WELCOME_PACKS.iterdir() if p.is_dir()}
    curated_bics = load_curated_bics(existing)

    written = 0
    skipped_existing = 0
    skipped_invalid = 0
    skipped_curated = 0
    seen_slugs: set[str] = set()
    for rec in bic_db:
        bic = (rec.get("b") or "").strip().upper()
        name = (rec.get("n") or "").strip()
        cc = (rec.get("c") or "").strip().upper()
        if not is_valid_bic_for_certificate(bic) or not name or not cc:
            skipped_invalid += 1
            continue
        if bic in curated_bics:
            skipped_curated += 1
            continue
        slug = slugify(bic)
        if slug in existing or slug in seen_slugs:
            skipped_existing += 1
            continue
        seen_slugs.add(slug)

        currency, rails = country_to_currency_rails(cc, registry)
        jurisdiction, regulators = country_to_regulators(cc)
        primary, secondary = palette_for(bic)
        yaml = render_welcome_pack(
            name=name,
            bic=bic,
            country=cc,
            currency=currency,
            rails=rails,
            jurisdiction=jurisdiction,
            regulators=regulators,
            primary=primary,
            secondary=secondary,
        )
        write_yaml(WELCOME_PACKS / slug / "config" / "bank-config.yaml", yaml)
        written += 1

    print(f"Wrote {written} welcome-packs")
    print(f"Skipped (curated BIC already present): {skipped_curated}")
    print(f"Skipped (existing/duplicate slug): {skipped_existing}")
    print(f"Skipped (invalid BIC/missing fields): {skipped_invalid}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
