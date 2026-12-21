#!/usr/bin/env python3
"""Generate sovereign liquidity support letters for a named set of countries.

One branded PDF letter per country, on the same KoreNation format as the
country grant proposal cover letters (Netherlands / China and the rest of the
registry), plus a per-country manifest.json and a collection manifest.

HONESTY / GOVERNANCE (deliberate, non-negotiable):
- These letters declare a CONDITIONAL liquidity support intention only.
  They contain NO payment instruction, NO bank instruction, NO proof of
  funds, NO account confirmation, NO UETR/ledger record, and NO claim that
  any sum is committed, available, or disbursed.
- The "proposed liquidity ceiling" is the registry's indicative figure —
  indicative only, subject to due diligence, executed agreements, and
  availability. It must never be presented to any bank, ministry, or third
  party as evidence of funds.
- Facts (name, capital, central bank, currency, region, FX rate) come
  straight from global_nations_registry.py. Nothing else is invented.

Usage:
    python Scripts/generate_liquidity_letters.py [--as-of-date YYYY-MM-DD]
"""

from __future__ import annotations

import argparse
import hashlib
import json
import zipfile
from datetime import date
from decimal import Decimal
from pathlib import Path
from typing import Any

import generate_country_grant_proposal_packs as packs

REPO_ROOT = Path(__file__).resolve().parents[1]

# The owner's requested jurisdiction list. Values are registry nation names;
# "label" overrides only the addressee/display name (e.g. Abu Dhabi is an
# emirate of the UAE and reuses the UAE registry record).
TARGETS: list[dict[str, str]] = [
    {"key": "Portugal"},
    {"key": "Spain"},
    {"key": "Qatar"},
    {"key": "United Arab Emirates"},
    {"key": "United Arab Emirates", "label": "Abu Dhabi", "slug": "abu-dhabi"},
    {"key": "Oman"},
    {"key": "Bangladesh"},
    {"key": "Sri Lanka"},
    {"key": "Vietnam"},
    {"key": "India"},
    {"key": "Canada"},
    {"key": "Mexico"},
    {"key": "Brazil"},
    {"key": "Argentina"},
    {"key": "Germany"},
    {"key": "Switzerland"},
    {"key": "Belgium"},
    {"key": "Antigua and Barbuda"},
    {"key": "Luxembourg"},
    {"key": "Liechtenstein"},
    {"key": "Turkey"},
    {"key": "Egypt"},
    {"key": "Congo (Kinshasa)", "label": "Democratic Republic of the Congo"},
    {"key": "Mozambique"},
    {"key": "Angola"},
    {"key": "Zimbabwe"},
    {"key": "South Sudan"},
    {"key": "Botswana"},
    {"key": "Zambia"},
    {"key": "Madagascar"},
    {"key": "Mauritius"},
    {"key": "Maldives"},
    {"key": "Seychelles"},
    {"key": "Nigeria"},
    {"key": "Congo (Brazzaville)", "label": "Republic of the Congo"},
    {"key": "Central African Republic"},
    {"key": "Uganda"},
    {"key": "Sierra Leone"},
    {"key": "Ghana"},
    {"key": "Togo"},
    {"key": "Sao Tome and Principe"},
    {"key": "Australia"},
    {"key": "Philippines"},
    {"key": "Thailand"},
    {"key": "Malaysia"},
    {"key": "Netherlands"},
]

LETTER_FILENAME = "LIQUIDITY_SUPPORT_LETTER.pdf"
LETTER_TITLE = "Sovereign Liquidity Support Letter"
LIQUIDITY_STATUS = "CONDITIONAL LIQUIDITY LETTER - NO FUNDS COMMITTED OR DISBURSED"


def liquidity_letter(nation: dict[str, Any], registry_sha256: str) -> list[Any]:
    story: list[Any] = []
    packs.add_section(
        story,
        "Addressees",
        [
            f"To: The Head of State and Government of {nation['name']}",
            f"Cc: The Governor, {nation['central_bank']}",
            f"Location: {nation['capital']}, {nation['name']}",
        ],
    )
    packs.add_section(
        story,
        "Purpose",
        [
            f"KoreNation records a conditional sovereign liquidity support intention in respect of {nation['name']}, presented for review, due diligence, and structured engagement.",
            f"The proposed liquidity ceiling is {packs.money(nation['grant_usd_decimal'], 'USD')}, with a registry-calculated local equivalent of {packs.money(nation['grant_local_decimal'], nation['currency'])} at the configured rate of {nation['fx_rate_decimal']} {nation['currency']} per USD.",
            "This letter is not a payment instruction, bank instruction, funding commitment, account confirmation, proof of funds, or evidence of disbursement or availability of funds.",
        ],
    )
    packs.add_section(
        story,
        "Conditions precedent",
        [
            "Authorized-party identity and authority verification; legal and regulatory review; sanctions, AML, anti-bribery, tax, and data-protection due diligence; verified banking arrangements; signed agreements; agreed reporting; and independent human approvals.",
            "No liquidity can be activated by an AI agent. Any future operational action remains subject to registered runbooks, an exact human confirmation phrase, PNR preflight, kill-switch clearance, and complete audit evidence.",
        ],
    )
    packs.add_section(
        story,
        "Requested next step",
        [
            "Nominate authorized government, central-bank, legal, compliance, and technical representatives for a controlled discovery and due-diligence process.",
            "No credentials, production access, financial instruction, or value movement is requested through this letter.",
        ],
    )
    packs.add_facts(story, packs.common_facts(nation, registry_sha256))
    return story


def build_letter(
    nation: dict[str, Any],
    output_dir: Path,
    as_of_date: date,
    registry_sha256: str,
) -> dict[str, Any]:
    validated = packs.validate_nation(nation)
    path = output_dir / LETTER_FILENAME
    packs.build_pdf(
        path, LETTER_TITLE, validated, registry_sha256, as_of_date, liquidity_letter
    )
    manifest = {
        "schema": "korenet.liquidity-letter/v1",
        "generatedDate": as_of_date.isoformat(),
        "legalStatus": LIQUIDITY_STATUS,
        "country": validated["name"],
        "iso2": validated["iso2"],
        "iso3": validated["iso3"],
        "region": validated["region"],
        "capital": validated["capital"],
        "centralBank": validated["central_bank"],
        "currency": validated["currency"],
        "configuredFxRate": str(validated["fx_rate_decimal"]),
        "proposedLiquidityUsd": packs.decimal_amount(validated["grant_usd_decimal"]),
        "calculatedLocalEquivalent": packs.decimal_amount(
            validated["grant_local_decimal"]
        ),
        "registryPath": str(packs.REGISTRY_PATH.relative_to(REPO_ROOT)).replace(
            "\\", "/"
        ),
        "registrySha256": registry_sha256,
        "fundsCommitted": False,
        "fundsDisbursed": False,
        "credentialsIssued": False,
        "bankInstructionCreated": False,
        "documents": [
            {
                "filename": LETTER_FILENAME,
                "title": LETTER_TITLE,
                "sha256": packs.file_sha256(path),
                "sizeBytes": path.stat().st_size,
            }
        ],
    }
    (output_dir / "manifest.json").write_text(
        json.dumps(manifest, indent=2) + "\n", encoding="utf-8"
    )
    return manifest


def generate_all(output_root: Path, as_of_date: date) -> dict[str, Any]:
    # The shared pack machinery reads PROPOSAL_STATUS for the status line and
    # PDF metadata; scope it to the liquidity status for this document family.
    packs.PROPOSAL_STATUS = LIQUIDITY_STATUS

    registry_sha256 = packs.file_sha256(packs.REGISTRY_PATH)
    nations = {n["name"]: packs.validate_nation(n) for n in packs.load_registry()}

    results = []
    missing = []
    for target in TARGETS:
        nation = nations.get(target["key"])
        if nation is None:
            missing.append(target["key"])
            continue
        if target.get("label"):
            nation = dict(nation, name=target["label"])
        slug = target.get("slug") or packs.slugify(nation["name"])
        country_dir = output_root / "countries" / slug
        manifest = build_letter(nation, country_dir, as_of_date, registry_sha256)
        archive_path = (
            output_root
            / "archives"
            / f"{slug}-liquidity-letter-{as_of_date.isoformat()}.zip"
        )
        archive_path.parent.mkdir(parents=True, exist_ok=True)
        with zipfile.ZipFile(
            archive_path, "w", compression=zipfile.ZIP_DEFLATED
        ) as archive:
            archive.write(country_dir / LETTER_FILENAME, arcname=LETTER_FILENAME)
            archive.write(country_dir / "manifest.json", arcname="manifest.json")
        archive_hash = packs.file_sha256(archive_path)
        archive_path.with_suffix(archive_path.suffix + ".sha256").write_text(
            f"{archive_hash}  {archive_path.name}\n", encoding="ascii"
        )
        results.append(
            {
                "country": manifest["country"],
                "iso3": manifest["iso3"],
                "slug": slug,
                "proposedLiquidityUsd": manifest["proposedLiquidityUsd"],
                "archive": str(archive_path.relative_to(output_root)).replace(
                    "\\", "/"
                ),
                "archiveSha256": archive_hash,
            }
        )

    if missing:
        raise SystemExit(
            "registry is missing target jurisdictions: " + ", ".join(missing)
        )

    aggregate = {
        "schema": "korenet.liquidity-letter-collection/v1",
        "generatedDate": as_of_date.isoformat(),
        "legalStatus": LIQUIDITY_STATUS,
        "registryPath": str(packs.REGISTRY_PATH.relative_to(REPO_ROOT)).replace(
            "\\", "/"
        ),
        "registrySha256": registry_sha256,
        "letterCount": len(results),
        "fundsCommitted": False,
        "fundsDisbursed": False,
        "totalProposedLiquidityUsd": packs.decimal_amount(
            sum(Decimal(r["proposedLiquidityUsd"]) for r in results)
        ),
        "letters": results,
    }
    (output_root / "collection-manifest.json").write_text(
        json.dumps(aggregate, indent=2) + "\n", encoding="utf-8"
    )
    return aggregate


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=REPO_ROOT
        / "deliverables"
        / "liquidity-letters"
        / date.today().isoformat(),
    )
    parser.add_argument("--as-of-date", type=date.fromisoformat, default=date.today())
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    result = generate_all(args.output_dir.resolve(), args.as_of_date)
    print(
        json.dumps(
            {
                "outputDirectory": str(args.output_dir.resolve()),
                "letterCount": result["letterCount"],
                "totalProposedLiquidityUsd": result["totalProposedLiquidityUsd"],
                "legalStatus": result["legalStatus"],
            },
            indent=2,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
