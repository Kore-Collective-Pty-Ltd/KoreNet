"""Country folder layout for welcome-pack ZIPs grouped by jurisdiction."""
from __future__ import annotations

import re
from pathlib import Path
from typing import Optional

PACK_VERSION = "v7.7.12"

COUNTRY_LABELS: dict[str, str] = {
    "ZA": "South Africa",
    "UG": "Uganda",
    "NA": "Namibia",
    "BW": "Botswana",
    "KE": "Kenya",
    "CD": "Democratic Republic of the Congo",
    "US": "United States",
    "GB": "United Kingdom",
    "NL": "Netherlands",
    "DE": "Germany",
    "FR": "France",
    "CH": "Switzerland",
    "HK": "Hong Kong",
    "LU": "Luxembourg",
    "BE": "Belgium",
    "ZW": "Zimbabwe",
    "GH": "Ghana",
    "NG": "Nigeria",
    "TZ": "Tanzania",
    "ZM": "Zambia",
}

COUNTRY_FOLDERS: dict[str, str] = {
    "ZA": "south-africa",
    "UG": "uganda",
    "NA": "namibia",
    "BW": "botswana",
    "KE": "kenya",
    "CD": "drc",
    "US": "united-states",
    "GB": "united-kingdom",
    "NL": "netherlands",
    "DE": "germany",
    "FR": "france",
    "CH": "switzerland",
    "HK": "hong-kong",
    "LU": "luxembourg",
    "BE": "belgium",
    "ZW": "zimbabwe",
    "GH": "ghana",
    "NG": "nigeria",
    "TZ": "tanzania",
    "ZM": "zambia",
}

JURISDICTION_ISO: dict[str, str] = {
    "SARB": "ZA",
    "BOU": "UG",
    "BON": "NA",
    "BOB": "BW",
    "CBK": "KE",
    "BCC": "CD",
    "DNB": "NL",
    "FCA": "GB",
    "HKMA": "HK",
    "EU": "LU",
    "GLOBAL": "US",
}


def country_label(iso: str) -> str:
    code = iso.upper()
    return COUNTRY_LABELS.get(code, code)


def country_folder(iso: str) -> str:
    code = iso.upper()
    return COUNTRY_FOLDERS.get(code, code.lower())


def pack_zip_name(slug: str) -> str:
    return f"{slug}-welcome-pack-{PACK_VERSION}.zip"


def pack_zip_relpath(slug: str, country_iso: str) -> str:
    folder = country_folder(country_iso)
    return f"{folder}/{pack_zip_name(slug)}"


def _yaml_str(text: str, *path: str) -> Optional[str]:
    lines = text.splitlines()
    depth = 0
    for segment in path:
        prefix = "  " * depth + segment + ":"
        for i, line in enumerate(lines):
            if line.startswith(prefix):
                rest = line[len(prefix) :].strip()
                if rest:
                    return rest.strip(" \"'")
                lines = lines[i + 1 :]
                depth += 1
                break
        else:
            return None
    return None


def _subject_country_iso(cfg_text: str) -> Optional[str]:
    subject = _yaml_str(cfg_text, "mtls", "subject_dn") or ""
    m = re.match(r"^([A-Z]{2})\s*,", subject.strip())
    return m.group(1) if m else None


def _registry_country_for_slug(slug: str) -> Optional[str]:
    try:
        from korenet_infrastructure.sovereign import global_institution_registry as gir
        from korenet_infrastructure.sovereign.sa_bank_registry import SA_BANKS

        for getter in (
            gir.global_institutions,
            gir.uganda_institutions,
            gir.namibia_institutions,
            gir.botswana_institutions,
            gir.kenya_institutions,
            gir.drc_institutions,
        ):
            for inst in getter():
                if inst.slug == slug:
                    return inst.country.upper()
        for bank in SA_BANKS:
            if bank.slug == slug:
                return "ZA"
        if slug == "sarb":
            return "ZA"
    except Exception:
        return None
    return None


def resolve_country_iso(
    *,
    slug: str,
    cfg_text: str = "",
    jurisdiction: Optional[str] = None,
) -> str:
    registry = _registry_country_for_slug(slug)
    if registry:
        return registry
    explicit = _yaml_str(cfg_text, "tenant", "country")
    if explicit and len(explicit) == 2:
        return explicit.upper()
    from_subject = _subject_country_iso(cfg_text)
    if from_subject:
        return from_subject
    if jurisdiction:
        mapped = JURISDICTION_ISO.get(jurisdiction.upper())
        if mapped:
            return mapped
    return "ZA"


def resolve_pack_path(packs_dir: Path, slug: str, country_iso: str) -> Path:
    """Return on-disk pack path, preferring country subfolder with flat fallback."""
    rel = pack_zip_relpath(slug, country_iso)
    grouped = packs_dir / rel
    if grouped.is_file():
        return grouped
    flat = packs_dir / pack_zip_name(slug)
    if flat.is_file():
        return flat
    for path in packs_dir.glob(f"*/{pack_zip_name(slug)}"):
        if path.is_file():
            return path
    return grouped


def group_tenants_by_country(tenants: dict) -> list[tuple[str, list[tuple[str, object]]]]:
    buckets: dict[str, list[tuple[str, object]]] = {}
    for tid, tenant in tenants.items():
        label = getattr(tenant, "country_name", None) or country_label(
            getattr(tenant, "country_code", "ZA")
        )
        buckets.setdefault(label, []).append((tid, tenant))
    ordered_labels = sorted(buckets.keys(), key=str.casefold)
    return [
        (label, sorted(buckets[label], key=lambda x: x[1].display.casefold()))
        for label in ordered_labels
    ]
