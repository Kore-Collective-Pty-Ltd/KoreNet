"""Global correspondent and sovereign institution definitions for tenant welcome packs."""
from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path
from typing import Iterator, List, Optional

import yaml

REPO_ROOT = Path(__file__).resolve().parents[2]
ACCOUNTS_DIR = REPO_ROOT / "config" / "accounts"
BANKS_DIR = REPO_ROOT / "config" / "banks"


@dataclass(frozen=True)
class InstitutionSpec:
    slug: str
    name: str
    swift: str
    currency: str
    country: str
    city: str
    jurisdiction: str
    vault_id: str
    institution_type: str = "Commercial Bank"
    branch_code: str = "000001"
    weekly_limit: str = "500000000.00"
    sentinel_tier: str = "B"
    signatories: int = 2


# Slugs map to config/accounts/{slug}.yaml when present.
GLOBAL_SLUGS: List[str] = [
    "eib",
    "jpmorgan",
    "citibank",
    "wells-fargo",
    "bank-of-america",
    "bny-mellon",
    "barclays",
    "hsbc-uk",
    "lloyds",
    "hsbc-hong-kong",
    "ubs",
    "deutsche-bank",
    "abn-amro",
    "rabobank",
    "ing",
    "de-nederlandsche-bank",
    "revolut",
    "wise",
    "bnp-paribas",
]

# Curated overrides when no accounts yaml exists or fields need correction.
CURATED: dict[str, dict] = {
    "eib": {
        "name": "European Investment Bank",
        "swift": "EIBLBE22",
        "currency": "EUR",
        "country": "LU",
        "city": "Luxembourg",
        "jurisdiction": "EU",
        "vault_id": "EIBLBE22_CORRIDOR",
        "institution_type": "Multilateral Development Bank",
    },
    "hsbc-hong-kong": {
        "name": "HSBC Hong Kong",
        "swift": "HSBCHKHH",
        "currency": "HKD",
        "country": "HK",
        "city": "Hong Kong",
        "jurisdiction": "HKMA",
        "vault_id": "HSBCHKHH_HKD_CORRIDOR",
    },
    "de-nederlandsche-bank": {
        "name": "De Nederlandsche Bank N.V.",
        "swift": "DNBNL2G",
        "currency": "EUR",
        "country": "NL",
        "city": "Amsterdam",
        "jurisdiction": "DNB",
        "vault_id": "DNBNL2G_CORRIDOR",
        "institution_type": "Central Bank",
        "sentinel_tier": "A",
        "signatories": 4,
    },
    "revolut": {
        "name": "Revolut Ltd",
        "swift": "REVOGB21",
        "currency": "GBP",
        "country": "GB",
        "city": "London",
        "jurisdiction": "FCA",
        "vault_id": "REVOGB21_CORRIDOR",
        "institution_type": "EMEA Fintech",
    },
    "barclays": {
        "country": "GB",
        "city": "London",
        "jurisdiction": "FCA",
        "currency": "GBP",
    },
    "hsbc-uk": {
        "country": "GB",
        "city": "London",
        "jurisdiction": "FCA",
        "currency": "GBP",
    },
    "lloyds": {
        "country": "GB",
        "city": "London",
        "jurisdiction": "FCA",
        "currency": "GBP",
    },
    "deutsche-bank": {
        "country": "DE",
        "city": "Frankfurt",
        "jurisdiction": "GLOBAL",
        "currency": "EUR",
    },
    "abn-amro": {
        "country": "NL",
        "city": "Amsterdam",
        "jurisdiction": "DNB",
        "currency": "EUR",
    },
    "rabobank": {
        "country": "NL",
        "city": "Utrecht",
        "jurisdiction": "DNB",
        "currency": "EUR",
    },
    "ing": {
        "country": "NL",
        "city": "Amsterdam",
        "jurisdiction": "DNB",
        "currency": "EUR",
    },
    "ubs": {
        "country": "CH",
        "city": "Zurich",
        "jurisdiction": "GLOBAL",
        "currency": "CHF",
    },
    "bnp-paribas": {
        "country": "FR",
        "city": "Paris",
        "jurisdiction": "GLOBAL",
        "currency": "EUR",
    },
    "wise": {
        "country": "GB",
        "city": "London",
        "jurisdiction": "FCA",
        "currency": "GBP",
    },
}


def _slugify(key: str) -> str:
    return re.sub(r"_+", "-", key.lower().replace("_", "-"))


def _load_yaml_account(slug: str) -> Optional[dict]:
    path = ACCOUNTS_DIR / f"{slug}.yaml"
    if not path.is_file():
        path = BANKS_DIR / f"{slug}.yaml"
    if not path.is_file():
        return None
    try:
        return yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    except OSError:
        return None


def institution_from_slug(slug: str) -> InstitutionSpec:
    curated = CURATED.get(slug, {})
    y = _load_yaml_account(slug) or {}
    name = curated.get("name") or y.get("bankName") or slug.replace("-", " ").title()
    swift = curated.get("swift") or y.get("swiftCode") or y.get("swift") or "KOREXX00"
    currency = curated.get("currency") or y.get("baseCurrency") or "USD"
    vault = curated.get("vault_id") or f"{swift}_CORRIDOR"
    return InstitutionSpec(
        slug=slug,
        name=str(name),
        swift=str(swift),
        currency=str(currency),
        country=str(curated.get("country") or "US"),
        city=str(curated.get("city") or "New York"),
        jurisdiction=str(curated.get("jurisdiction") or "GLOBAL"),
        vault_id=str(vault),
        institution_type=str(curated.get("institution_type") or "Commercial Bank"),
        branch_code=str(curated.get("branch_code") or "000001"),
        weekly_limit=str(curated.get("weekly_limit") or "500000000.00"),
        sentinel_tier=str(curated.get("sentinel_tier") or "B"),
        signatories=int(curated.get("signatories") or 2),
    )


def global_institutions() -> List[InstitutionSpec]:
    return [institution_from_slug(s) for s in GLOBAL_SLUGS]


def _institutions_from_topology(
    module_file: str,
    const_name: str,
    *,
    currency: str,
    country: str,
    jurisdiction: str,
) -> List[InstitutionSpec]:
    import importlib.util
    import sys as _sys

    topo_path = REPO_ROOT / "korenet_infrastructure" / "sovereign" / module_file
    mod_name = module_file.replace(".py", "")
    spec = importlib.util.spec_from_file_location(mod_name, topo_path)
    mod = importlib.util.module_from_spec(spec)
    _sys.modules[mod_name] = mod
    assert spec.loader is not None
    spec.loader.exec_module(mod)
    banks = getattr(mod, const_name)
    out: List[InstitutionSpec] = []
    for b in banks:
        key = b["key"]
        slug = _slugify(key)
        tier = b.get("tier", "TIER_1")
        inst_type = "Central Bank" if tier == "CENTRAL_BANK" else "Commercial Bank"
        out.append(
            InstitutionSpec(
                slug=slug,
                name=b["name"],
                swift=b["bic"],
                currency=currency,
                country=country,
                city=b.get("city", ""),
                jurisdiction=jurisdiction,
                vault_id=f"{b['bic']}_CORRIDOR",
                institution_type=inst_type,
                branch_code=b.get("branch", "000001"),
                sentinel_tier="A" if tier == "CENTRAL_BANK" else "B",
                signatories=4 if tier == "CENTRAL_BANK" else 2,
            )
        )
    return out


def uganda_institutions() -> List[InstitutionSpec]:
    import importlib.util
    import sys as _sys

    topo_path = REPO_ROOT / "korenet_infrastructure" / "sovereign" / "uganda_bank_topology.py"
    spec = importlib.util.spec_from_file_location("uganda_bank_topology", topo_path)
    mod = importlib.util.module_from_spec(spec)
    _sys.modules["uganda_bank_topology"] = mod
    assert spec.loader is not None
    spec.loader.exec_module(mod)
    ug_banks = mod.UG_BANKS_28
    out: List[InstitutionSpec] = []
    for b in ug_banks:
        key = b["key"]
        slug = _slugify(key)
        tier = b.get("tier", "TIER_1")
        inst_type = "Central Bank" if tier == "CENTRAL_BANK" else "Commercial Bank"
        out.append(
            InstitutionSpec(
                slug=slug,
                name=b["name"],
                swift=b["bic"],
                currency="UGX",
                country="UG",
                city=b.get("city", "Kampala"),
                jurisdiction="BOU",
                vault_id=f"{b['bic']}_CORRIDOR",
                institution_type=inst_type,
                branch_code=b.get("branch", "000001"),
                sentinel_tier="A" if tier == "CENTRAL_BANK" else "B",
                signatories=4 if tier == "CENTRAL_BANK" else 2,
            )
        )
    return out


def namibia_institutions() -> List[InstitutionSpec]:
    return _institutions_from_topology(
        "namibia_bank_topology.py",
        "NA_BANKS",
        currency="NAD",
        country="NA",
        jurisdiction="BON",
    )


def botswana_institutions() -> List[InstitutionSpec]:
    return _institutions_from_topology(
        "botswana_bank_topology.py",
        "BW_BANKS",
        currency="BWP",
        country="BW",
        jurisdiction="BOB",
    )


def kenya_institutions() -> List[InstitutionSpec]:
    return _institutions_from_topology(
        "kenya_bank_topology.py",
        "KE_BANKS",
        currency="KES",
        country="KE",
        jurisdiction="CBK",
    )


def drc_institutions() -> List[InstitutionSpec]:
    return _institutions_from_topology(
        "drc_bank_topology.py",
        "CD_BANKS",
        currency="CDF",
        country="CD",
        jurisdiction="BCC",
    )


def all_extended_institutions() -> Iterator[InstitutionSpec]:
    for spec in global_institutions():
        yield spec
    for spec in uganda_institutions():
        yield spec
    for spec in namibia_institutions():
        yield spec
    for spec in botswana_institutions():
        yield spec
    for spec in kenya_institutions():
        yield spec
    for spec in drc_institutions():
        yield spec
