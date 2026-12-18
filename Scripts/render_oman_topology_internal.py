#!/usr/bin/env python3
# W17-TRUTH: asserted payment/settlement statuses in operator/report
# output relabelled UNVERIFIED / NOT_* / UNCONFIRMED / NOT_POSTED — this
# surface holds no rail/ledger/bank evidence. truthNote: read/report
# surface; status fields emitted here are claims, not evidence, unless
# explicitly evidenced upstream.
"""Render the internal Oman / Sohar topology.

INTERNAL ONLY. Written to deliverables/oman/2026-09-23/internal/ rather than the
pack's diagrams/ folder, because render_oman_pack_pdfs.py substitutes every SVG in
diagrams/ into Annex 04 - and this artefact shows generated identifiers that must
never reach the Ministry or the Bank.

Every figure below was measured on 2026-09-23; provenance is on the face of the
diagram so a reader cannot mistake a generated label for a bank-issued account.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from render_oman_pack_diagrams import GOLD, GREEN, INK, MUTED, NAVY, RED, Canvas  # noqa: E402

REPO_ROOT = Path(__file__).resolve().parent.parent
OUT_DIR = REPO_ROOT / "deliverables" / "oman" / "2026-09-23" / "internal"


def topology() -> Canvas:
    c = Canvas(
        "Oman / Sohar topology - INTERNAL",
        "measured 2026-09-23 - not for issue",
        footer_right="INTERNAL WORKING PAPER \u00b7 NOT PART OF THE MINISTRY PACK",
    )

    c.caption(24, 78, "Legend:", colour=INK, size=12, italic=False)
    for x, col, label in (
        (95, GREEN, "bank-issued evidence"),
        (300, GOLD, "internal record only"),
        (520, RED, "generated - no runtime existence"),
    ):
        c.parts.append(
            f"<rect x='{x}' y='68' width='14' height='12' rx='2' fill='{col}'/>"
        )
        c.caption(x + 20, 78, label, colour=MUTED, size=11, italic=False)

    # ---- tier 1: bank-issued -------------------------------------------
    c.caption(24, 118, "TIER 1  -  BANK-ISSUED", colour=GREEN, size=13, italic=False)
    c.box(500, 156, 950, 46,
          ["NOTHING. No statement, no MT940, no camt.053, no account confirmation "
           "from any Omani institution."], "stop", 12)

    # ---- tier 2: database ----------------------------------------------
    c.caption(24, 214, "TIER 2  -  LIVE DATABASE (korenet_fabric)", colour=NAVY, size=13, italic=False)

    c.box(180, 268, 310, 74,
          ['Vaults  -  822 rows', '4 are OMR', 'Sohar rows: 0'], "gate", 12)
    c.box(500, 268, 290, 74,
          ['nostro_accounts  -  408 rows', '12 currencies', 'OMR accounts: 0'], "stop", 12)
    c.box(820, 268, 290, 74,
          ['correspondent_relationships', '0 rows', 'config never loaded'], "stop", 12)

    c.box(500, 372, 950, 64,
          ["The four OMR vaults: Bank Muscat x2, National Bank Oman, Ahli Bank Oman  -  "
           "each exactly OMR 1,000,000,000.00,",
           "written in two batches 2025-12-06/07, no owner, no account number, no IBAN.  "
           "None is Sohar."], "gate", 12)

    # ---- tier 3: config-only -------------------------------------------
    c.caption(24, 442, "TIER 3  -  CONFIG ONLY (no database row, no bank knowledge)",
              colour=RED, size=13, italic=False)

    # Sohar
    c.box(250, 492, 420, 42, ["SOHAR INTERNATIONAL BANK S.A.O.G  -  BSHROMRU"], "note", 12)
    c.box(250, 566, 420, 76,
          ["7 account labels, all generated:", "BSHROMRU-{TREASURY|SETTLEMENT|NOSTRO|VOSTRO",
           "|SUSPENSE|ESCROW|FEE}-OMR"], "stop", 11)
    c.arrow(250, 514, 250, 526)
    c.box(250, 664, 420, 76,
          ["Vault records - JSON file only, no DB row:",
           "oman_sohar_islamic_banking   OMR 12,000,000,000",
           "SOHAR-BANK-BTC-RESERVE   50 BTC / USD 2.25bn"], "gate", 11)
    c.arrow(250, 605, 250, 624)

    # CBO
    c.box(750, 492, 420, 42, ["CENTRAL BANK OF OMAN  -  CBOMOMRU"], "note", 12)
    c.box(750, 566, 420, 76,
          ["7 account labels, all generated:",
           "CBOMOMRU-{...}-OMR", "No vault. No nostro. No relationship row."], "stop", 11)
    c.arrow(750, 514, 750, 526)
    c.box(750, 664, 420, 76,
          ["compliance state, both institutions:",
           "kycStatus PENDING  /  amlStatus PENDING",
           "sanctionsScreening PENDING"], "gate", 11)
    c.arrow(750, 605, 750, 624)

    # ---- the provenance finding ----------------------------------------
    c.box(500, 786, 950, 92,
          ["PROVENANCE TEST  -  35,401 of 35,401 nostro identifiers are exactly "
           "'<BIC>-NOSTRO-<CCY>'.",
           "Source header: generatedFrom = 'BIC Directory (ISO 9362)', a public directory.",
           "These are a naming convention applied to every bank in the directory. "
           "They are not accounts,",
           "and the named institutions have no knowledge of them."], "stop", 12)

    c.caption(24, c.bottom + 34,
              "Consequence: Gate 0 (Annex 02 Form F-6) is the only way to learn whether an "
              "account exists. Nothing on our side can answer it.")
    c.caption(24, c.bottom + 20,
              "Do NOT cite any '-NOSTRO-OMR' identifier to Sohar or the Central Bank. It would "
              "not be recognised and would damage the application.",
              colour=RED, italic=False)
    return c


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--out-dir", type=Path, default=OUT_DIR)
    args = ap.parse_args()
    args.out_dir.mkdir(parents=True, exist_ok=True)

    svg = args.out_dir / "OMAN_SOHAR_TOPOLOGY_INTERNAL_20260923.svg"
    svg.write_text(topology().render(), encoding="utf-8")
    print(f"  OK  {svg.name:52} {svg.stat().st_size / 1024:6.1f} KB")

    from render_oman_pack_pdfs import render_svg

    pdf = svg.with_suffix(".pdf")
    render_svg(
        svg,
        pdf,
        "INTERNAL - Oman / Sohar topology - not for issue",
        footer="INTERNAL WORKING PAPER - NOT PART OF THE MINISTRY PACK - DO NOT ISSUE",
    )
    print(f"  OK  {pdf.name:52} {pdf.stat().st_size / 1024:6.1f} KB")
    print(f"\n  internal artefacts -> {args.out_dir}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
