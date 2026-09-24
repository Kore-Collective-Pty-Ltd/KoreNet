#!/usr/bin/env python3
"""Deterministic five-year investor model for the KoreNation USD 250m raise.

Every projection input is declared in ``ASSUMPTIONS`` and is an ILLUSTRATIVE
planning assumption requiring founder validation -- not a verified forecast.
The only measured inputs are ``AZURE_ACTUALS``, taken from Azure Cost
Management for subscription 5ebb02ce-71f3-409b-91d3-e33bd7352b03.

Emits JSON + CSV + a markdown fragment so the business plan and deck quote
computed figures rather than hand-written ones.
"""

from __future__ import annotations

import argparse
import csv
import json
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_OUT = REPO_ROOT / "deliverables" / "investor" / "2026-09-03"

RAISE_USD = 250_000_000

# Measured: Azure Cost Management, ActualCost, subscription-scoped.
AZURE_ACTUALS = {
    "2026-06": 0.0,
    "2026-07": 0.0,
    "2026-08": 1_545_469.96,
    "2026-09 (1-3 Sep, partial)": 114_254.28,
    "_note": (
        "Microsoft Azure Sponsorship subscription. Figures are list-rate "
        "consumption and may be offset by sponsorship credit; invoiced cash "
        "cost must be confirmed. Zero months are not credible as usage and "
        "require explanation."
    ),
}

USE_OF_FUNDS = [
    ("Bank acquisitions (equity consideration)", 120_000_000),
    ("Regulatory capital injection into acquired banks", 45_000_000),
    ("Platform remediation, rebuild and integration", 20_000_000),
    ("Security assurance, certification and licensing", 12_000_000),
    ("Commercial build-out (sales, solutions, marketing)", 18_000_000),
    ("Working capital and 24-month runway", 25_000_000),
    ("Transaction, legal and diligence costs", 10_000_000),
]

ASSUMPTIONS: dict[str, Any] = {
    "years": [2027, 2028, 2029, 2030, 2031],
    # Banking segment -- acquired licensed institutions.
    "deposits_acquired_usd": [400_000_000, 500_000_000, 0, 0, 0],
    "deposit_organic_growth": 0.25,
    "net_interest_margin": 0.030,
    "bank_fee_income_rate_on_deposits": 0.005,
    "bank_cost_income_ratio": 0.55,
    # Corridor settlement volume -- the primary scaling driver, earned across
    # both the acquired banks and third-party platform institutions.
    "corridor_volume_usd": [
        2_000_000_000,
        8_000_000_000,
        20_000_000_000,
        38_000_000_000,
        60_000_000_000,
    ],
    "corridor_take_rate": 0.0022,
    # Platform segment -- KoreNation licensed to third-party institutions.
    "institutions_live": [2, 6, 15, 28, 45],
    "arr_per_institution_usd": 450_000,
    "implementation_fee_usd": 150_000,
    # Cost base. Infrastructure falls in 2028 on the FinOps programme, then
    # grows with scale; see infrastructure risk note.
    "infra_cost_usd": [15_000_000, 8_000_000, 9_000_000, 10_500_000, 12_000_000],
    "headcount": [85, 120, 155, 185, 210],
    "loaded_cost_per_fte_usd": 125_000,
    "gna_and_compliance_usd": [
        6_000_000,
        9_000_000,
        12_000_000,
        15_000_000,
        18_000_000,
    ],
    "sales_marketing_usd": [4_000_000, 7_000_000, 10_000_000, 13_000_000, 15_000_000],
}


def _round(value: float) -> int:
    return int(round(value))


def build_model() -> dict[str, Any]:
    a = ASSUMPTIONS
    years = a["years"]
    n = len(years)

    deposits: list[float] = []
    running = 0.0
    for i in range(n):
        running = running * (1 + a["deposit_organic_growth"]) + a["deposits_acquired_usd"][i]
        deposits.append(running)

    rows = []
    for i in range(n):
        inst = a["institutions_live"][i]
        new_inst = inst - (a["institutions_live"][i - 1] if i else 0)

        nii = deposits[i] * a["net_interest_margin"]
        bank_fees = deposits[i] * a["bank_fee_income_rate_on_deposits"]
        bank_revenue = nii + bank_fees
        bank_opex = bank_revenue * a["bank_cost_income_ratio"]

        saas = inst * a["arr_per_institution_usd"]
        implementation = max(new_inst, 0) * a["implementation_fee_usd"]
        platform_revenue = saas + implementation
        corridor_revenue = a["corridor_volume_usd"][i] * a["corridor_take_rate"]

        revenue = bank_revenue + platform_revenue + corridor_revenue
        people = a["headcount"][i] * a["loaded_cost_per_fte_usd"]
        opex = (
            bank_opex
            + people
            + a["infra_cost_usd"][i]
            + a["gna_and_compliance_usd"][i]
            + a["sales_marketing_usd"][i]
        )
        ebitda = revenue - opex

        rows.append(
            {
                "year": years[i],
                "deposits": _round(deposits[i]),
                "institutions_live": inst,
                "net_interest_income": _round(nii),
                "bank_fee_income": _round(bank_fees),
                "corridor_volume": a["corridor_volume_usd"][i],
                "corridor_revenue": _round(corridor_revenue),
                "platform_revenue": _round(platform_revenue),
                "total_revenue": _round(revenue),
                "bank_opex": _round(bank_opex),
                "people_cost": _round(people),
                "infrastructure_cost": a["infra_cost_usd"][i],
                "other_opex": _round(
                    a["gna_and_compliance_usd"][i] + a["sales_marketing_usd"][i]
                ),
                "total_opex": _round(opex),
                "ebitda": _round(ebitda),
                "ebitda_margin": round(ebitda / revenue, 4) if revenue else 0.0,
            }
        )

    allocated = sum(v for _, v in USE_OF_FUNDS)
    return {
        "basis": "ILLUSTRATIVE -- planning assumptions requiring founder validation",
        "raise_usd": RAISE_USD,
        "use_of_funds": [{"category": k, "usd": v} for k, v in USE_OF_FUNDS],
        "use_of_funds_total": allocated,
        "use_of_funds_balanced": allocated == RAISE_USD,
        "azure_actuals": AZURE_ACTUALS,
        "assumptions": ASSUMPTIONS,
        "projection": rows,
        "excluded": (
            "ACE Global B.V. in-ground concession and copper/nickel portfolios are "
            "EXCLUDED pending independent verification; see risk register."
        ),
    }


def _musd(value: float) -> str:
    return f"{value / 1_000_000:,.1f}"


def to_markdown(model: dict[str, Any]) -> str:
    lines: list[str] = []
    lines.append("| Use of funds | USD |")
    lines.append("|---|---:|")
    for item in model["use_of_funds"]:
        lines.append(f"| {item['category']} | {item['usd']:,} |")
    lines.append(f"| **Total** | **{model['use_of_funds_total']:,}** |")
    lines.append("")
    lines.append("| USD millions | " + " | ".join(str(r["year"]) for r in model["projection"]) + " |")
    lines.append("|---" * (len(model["projection"]) + 1) + "|")

    def row(label: str, key: str) -> str:
        return f"| {label} | " + " | ".join(_musd(r[key]) for r in model["projection"]) + " |"

    lines.append(
        "| Institutions live | "
        + " | ".join(str(r["institutions_live"]) for r in model["projection"])
        + " |"
    )
    lines.append(row("Deposits (acquired banks)", "deposits"))
    lines.append(row("Corridor volume settled", "corridor_volume"))
    lines.append(row("Net interest income", "net_interest_income"))
    lines.append(row("Bank fee income", "bank_fee_income"))
    lines.append(row("Corridor revenue", "corridor_revenue"))
    lines.append(row("Platform revenue", "platform_revenue"))
    lines.append(row("**Total revenue**", "total_revenue"))
    lines.append(row("Total operating cost", "total_opex"))
    lines.append(row("**EBITDA**", "ebitda"))
    lines.append(
        "| EBITDA margin | "
        + " | ".join(f"{r['ebitda_margin'] * 100:,.0f}%" for r in model["projection"])
        + " |"
    )
    return "\n".join(lines)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, default=DEFAULT_OUT)
    args = parser.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)

    model = build_model()
    if not model["use_of_funds_balanced"]:
        raise SystemExit(
            f"Use of funds {model['use_of_funds_total']:,} != raise {RAISE_USD:,}"
        )

    (args.out / "financial_model.json").write_text(
        json.dumps(model, indent=2), encoding="utf-8"
    )
    with (args.out / "financial_model.csv").open("w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(fh, fieldnames=list(model["projection"][0]))
        writer.writeheader()
        writer.writerows(model["projection"])
    (args.out / "financial_model.md").write_text(to_markdown(model), encoding="utf-8")

    print(to_markdown(model))
    print(f"\nWrote model artefacts to {args.out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
