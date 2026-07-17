#!/usr/bin/env python3
"""
Generate one "KoreNet Vault Location Guide" PDF per partner bank.

Each PDF is a bank-employee-facing handout that explains how to locate the
KoreNet corridor vault established with their institution, how to search by
the Kore Collective company registration number (2020/118214/07) or by KoreId,
and which internal bank departments / roles can assist most easily.

Output: deployments/bank_vault_guides/<slug>_KoreNet_Vault_Location_Guide.pdf

Usage:
    python Scripts/generate_bank_vault_location_guides.py
    python Scripts/generate_bank_vault_location_guides.py --only us-bank wells-fargo
"""

from __future__ import annotations

import argparse
import datetime
import glob
import importlib.util
import os
import re
import sys
from pathlib import Path
from typing import Dict, List, Optional

import yaml
from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_LEFT
from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import inch
from reportlab.platypus import (
    HRFlowable,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

REPO_ROOT = Path(__file__).resolve().parent.parent
OUTPUT_DIR = REPO_ROOT / "deployments" / "bank_vault_guides"

# Kore Collective sovereign identity
KORE_ENTITY = "Kore Collective Pty Ltd"
KORE_REG_NO = "2020/118214/07"
KORE_API_BASE = "https://api.korenet.cloud"

# Account classes present in every KoreNet vault
VAULT_CLASSES = [
    "TREASURY",
    "SETTLEMENT",
    "NOSTRO",
    "VOSTRO",
    "SUSPENSE",
    "ESCROW",
    "FEE",
]


# ---------------------------------------------------------------------------
# Curated correspondent-only banks NOT present as config/accounts/*.yaml
# profiles (these carry corridor/edge metadata worth preserving).
# ---------------------------------------------------------------------------
EXTRA_BANKS: List[Dict[str, Optional[str]]] = [
    {"slug": "citibank-na", "name": "Citibank, N.A.", "bic": "CITIUS33", "ccy": "USD", "corridor": "CITIUS33_CORRIDOR", "edge": "edge-citibank-ny-eastus"},
    {"slug": "jpmorgan-private", "name": "J.P. Morgan Private Bank", "bic": "CHASUS33", "ccy": "USD", "corridor": "CHASUS33_CORRIDOR", "edge": "edge-jpmorgan-eastus"},
    {"slug": "us-bank", "name": "U.S. Bank National Association", "bic": "USBKUS44", "ccy": "USD", "corridor": None, "edge": None},
    {"slug": "regions-bank", "name": "Regions Bank", "bic": "UPNBUS44", "ccy": "USD", "corridor": None, "edge": None},
    {"slug": "bmo", "name": "BMO Bank N.A.", "bic": "HATRUS44", "ccy": "USD", "corridor": None, "edge": None},
    {"slug": "cibc", "name": "Canadian Imperial Bank of Commerce (CIBC Bank USA)", "bic": "PVTBUS44", "ccy": "USD", "corridor": None, "edge": None},
    {"slug": "revolut", "name": "Revolut Ltd", "bic": "REVOGB21", "ccy": "GBP", "corridor": None, "edge": None},
    {"slug": "fidelity", "name": "Fidelity Bank, National Association", "bic": "FDLTUS44", "ccy": "USD", "corridor": None, "edge": None},
    {"slug": "hamilton-reserve", "name": "Hamilton Reserve Bank Ltd.", "bic": "NIBTKNNE", "ccy": "XCD", "corridor": None, "edge": None},
    {"slug": "bank-of-nova-scotia", "name": "The Bank of Nova Scotia (Scotiabank)", "bic": "NOSCUS33", "ccy": "USD", "corridor": None, "edge": None},
    {"slug": "fifth-third-bank", "name": "Fifth Third Bank, National Association", "bic": "FTBCUS3C", "ccy": "USD", "corridor": None, "edge": None},
    {"slug": "charles-schwab", "name": "Charles Schwab & Co., Inc.", "bic": "CSCHUS6S", "ccy": "USD", "corridor": None, "edge": None},
    {"slug": "metro-bank", "name": "Metro Bank PLC", "bic": "MYMBGB2L", "ccy": "GBP", "corridor": None, "edge": None},
    {"slug": "central-one-credit-union", "name": "Central 1 Credit Union", "bic": "CEOUCA6L", "ccy": "CAD", "corridor": None, "edge": None},
    {"slug": "lgt-bank", "name": "LGT Bank AG", "bic": "BLFLLI2X", "ccy": "CHF", "corridor": None, "edge": None},
]

# Known corridor/edge enrichment for config-loaded banks (keyed by slug).
CORRIDOR_ENRICH: Dict[str, Dict[str, str]] = {
    "wells-fargo": {"corridor": "WFBIUS6S_CORRIDOR", "edge": "edge-wells-fargo-eastus"},
    "jpmorgan": {"corridor": "CHASUS33_CORRIDOR", "edge": "edge-jpmorgan-eastus"},
    "truist": {"corridor": "TRUSUS33_CORRIDOR", "edge": "edge-truist-eastus"},
    "bank-of-america": {"corridor": "BOFAUS3N_CORRIDOR", "edge": "edge-bank-of-america-eastus"},
    "bny-mellon": {"corridor": "IRVTUS3N_CORRIDOR", "edge": "edge-bny-mellon-eastus"},
    "abn-amro": {"corridor": "ABNANL2A_CORRIDOR", "edge": "edge-abn-amro-westeurope"},
    "ing": {"corridor": "INGBNL2A_CORRIDOR", "edge": "edge-ing-westeurope"},
    "rabobank": {"corridor": "RABONL2U_CORRIDOR", "edge": "edge-rabobank-westeurope"},
    "deutsche-bank": {"corridor": "DEUTDEFF_CORRIDOR", "edge": "edge-deutsche-bank-westeurope"},
    "citibank": {"corridor": "CITIUS33_CORRIDOR", "edge": "edge-citibank-ny-eastus"},
}


def load_config_accounts() -> List[Dict[str, Optional[str]]]:
    """Auto-discover every config/accounts/*.yaml bank profile."""
    out: List[Dict[str, Optional[str]]] = []
    acct_dir = REPO_ROOT / "config" / "accounts"
    for f in sorted(glob.glob(str(acct_dir / "*.yaml"))):
        base = os.path.basename(f)
        if base.startswith("_"):
            continue
        try:
            y = yaml.safe_load(open(f, encoding="utf-8")) or {}
        except Exception:
            continue
        bic = y.get("swiftCode") or y.get("swiftBic")
        name = y.get("bankName")
        ccy = y.get("baseCurrency") or "USD"
        if not bic or not name:
            continue
        slug = base.replace(".yaml", "")
        enrich = CORRIDOR_ENRICH.get(slug, {})
        out.append({
            "slug": slug,
            "name": name,
            "bic": bic,
            "ccy": ccy,
            "corridor": enrich.get("corridor"),
            "edge": enrich.get("edge"),
        })
    return out


def load_uganda_banks() -> List[Dict[str, Optional[str]]]:
    """Load the 28 Uganda banks from the sovereign topology module."""
    out: List[Dict[str, Optional[str]]] = []
    topo_path = REPO_ROOT / "korenet_infrastructure" / "sovereign" / "uganda_bank_topology.py"
    if not topo_path.exists():
        return out
    try:
        spec = importlib.util.spec_from_file_location("ug_bank_topology_iso", str(topo_path))
        mod = importlib.util.module_from_spec(spec)
        sys.modules["ug_bank_topology_iso"] = mod
        spec.loader.exec_module(mod)
    except Exception:
        return out
    ccy = getattr(mod, "UG_CURRENCY", "UGX")
    for b in getattr(mod, "UG_BANKS_28", []):
        key = getattr(b, "key", None) or (b.get("key") if isinstance(b, dict) else None)
        bic = getattr(b, "bic", None) or (b.get("bic") if isinstance(b, dict) else None)
        name = getattr(b, "name", None) or (b.get("name") if isinstance(b, dict) else None)
        if not bic or not name:
            continue
        out.append({
            "slug": "uganda-" + re.sub(r"[^a-z0-9]+", "-", (key or name).lower()).strip("-"),
            "name": name,
            "bic": bic,
            "ccy": ccy,
            "corridor": None,
            "edge": None,
        })
    return out


def build_roster() -> List[Dict[str, Optional[str]]]:
    """Merge config-account banks + Uganda banks + curated correspondent-only banks (dedup by slug)."""
    roster: Dict[str, Dict[str, Optional[str]]] = {}
    for b in load_config_accounts():
        roster[b["slug"]] = b
    for b in load_uganda_banks():
        roster.setdefault(b["slug"], b)
    for b in EXTRA_BANKS:  # curated entries win (carry corridor/edge)
        roster[b["slug"]] = b
    return [roster[k] for k in sorted(roster)]


BANKS: List[Dict[str, Optional[str]]] = build_roster()


def kore_id(bic: str, klass: str, ccy: str) -> str:
    return f"KORE-{bic}-{klass}-{ccy}-001"


def account_id(bic: str, klass: str, ccy: str) -> str:
    return f"{bic}-{klass}-{ccy}"


def build_styles():
    styles = getSampleStyleSheet()
    styles.add(ParagraphStyle(name="KTitle", fontName="Helvetica-Bold", fontSize=18, leading=22, spaceAfter=4, textColor=colors.HexColor("#0A2540")))
    styles.add(ParagraphStyle(name="KSub", fontName="Helvetica", fontSize=10, leading=13, textColor=colors.HexColor("#5A6B7B"), spaceAfter=10))
    styles.add(ParagraphStyle(name="KH2", fontName="Helvetica-Bold", fontSize=12, leading=15, spaceBefore=12, spaceAfter=5, textColor=colors.HexColor("#0A2540")))
    styles.add(ParagraphStyle(name="KBody", fontName="Helvetica", fontSize=9.5, leading=13, spaceAfter=4))
    styles.add(ParagraphStyle(name="KMono", fontName="Courier", fontSize=8.5, leading=11, textColor=colors.HexColor("#1A1A1A")))
    styles.add(ParagraphStyle(name="KNote", fontName="Helvetica-Oblique", fontSize=8.5, leading=11, textColor=colors.HexColor("#5A6B7B"), spaceBefore=6))
    return styles


def make_pdf(bank: Dict[str, Optional[str]], styles, generated: str) -> Path:
    bic = bank["bic"]
    ccy = bank["ccy"]
    name = bank["name"]
    slug = bank["slug"]

    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    out_path = OUTPUT_DIR / f"{slug}_KoreNet_Vault_Location_Guide.pdf"

    doc = SimpleDocTemplate(
        str(out_path),
        pagesize=letter,
        leftMargin=0.7 * inch,
        rightMargin=0.7 * inch,
        topMargin=0.7 * inch,
        bottomMargin=0.7 * inch,
        title=f"KoreNet Vault Location Guide — {name}",
        author=KORE_ENTITY,
    )

    story = build_story(bank, styles, generated)
    doc.build(story)
    return out_path


def build_story(bank: Dict[str, Optional[str]], styles, generated: str) -> list:
    """Return the flowables for one bank's guide (reused for single + combined PDFs)."""
    bic = bank["bic"]
    ccy = bank["ccy"]
    name = bank["name"]

    story = []

    story.append(Paragraph("KoreNet Vault Location Guide", styles["KTitle"]))
    story.append(Paragraph(
        f"For correspondent-banking / treasury operations staff at <b>{name}</b><br/>"
        f"Counterparty of record: <b>{KORE_ENTITY}</b> (Reg. No. {KORE_REG_NO})<br/>"
        f"Generated {generated} UTC",
        styles["KSub"],
    ))
    story.append(HRFlowable(width="100%", color=colors.HexColor("#0A2540"), thickness=1.2, spaceAfter=8))

    # Section: what a vault is
    story.append(Paragraph("1. What a KoreNet vault is", styles["KH2"]))
    story.append(Paragraph(
        "A KoreNet vault is the mirrored ledger record of the correspondent / nostro relationship "
        f"between {name} and {KORE_ENTITY}. It is <b>not</b> a physical safe — it is a set of seven "
        "sub-accounts keyed to your institution's SWIFT BIC. Each sub-account reconciles one-to-one "
        "against the account your bank already holds or operates for the Kore Collective relationship.",
        styles["KBody"],
    ))

    # Section: your identifiers
    story.append(Paragraph("2. Your institution's KoreNet identifiers", styles["KH2"]))
    ident_rows = [["Field", "Value"]]
    ident_rows.append(["Bank name", name])
    ident_rows.append(["SWIFT BIC", bic])
    ident_rows.append(["Base currency", ccy])
    if bank.get("corridor"):
        ident_rows.append(["Corridor vault ID", bank["corridor"]])
    if bank.get("edge"):
        ident_rows.append(["Edge node", bank["edge"]])
    ident_rows.append(["Counterparty entity", KORE_ENTITY])
    ident_rows.append(["Counterparty reg. no.", KORE_REG_NO])

    t = Table(ident_rows, colWidths=[1.9 * inch, 4.6 * inch])
    t.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#0A2540")),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
        ("FONTSIZE", (0, 0), (-1, -1), 9),
        ("FONTNAME", (1, 1), (1, -1), "Courier"),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#F2F5F8")]),
        ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#C8D2DC")),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("TOPPADDING", (0, 0), (-1, -1), 3),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
    ]))
    story.append(t)

    # Section: sub-account map
    story.append(Paragraph("3. Your seven vault sub-accounts", styles["KH2"]))
    sub_rows = [["Class", "Account ID", "KoreId"]]
    for klass in VAULT_CLASSES:
        sub_rows.append([klass, account_id(bic, klass, ccy), kore_id(bic, klass, ccy)])
    t2 = Table(sub_rows, colWidths=[1.1 * inch, 2.3 * inch, 3.1 * inch])
    t2.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#0A2540")),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
        ("FONTSIZE", (0, 0), (-1, -1), 8),
        ("FONTNAME", (1, 1), (-1, -1), "Courier"),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#F2F5F8")]),
        ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#C8D2DC")),
        ("TOPPADDING", (0, 0), (-1, -1), 2.5),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 2.5),
    ]))
    story.append(t2)

    # Section: how to search
    story.append(Paragraph("4. How to locate the vault in your bank system", styles["KH2"]))
    story.append(Paragraph(
        "Search your core banking / treasury / payments platform using any of the following keys. "
        "Any one of them will resolve the relationship:",
        styles["KBody"],
    ))
    story.append(Paragraph(
        f"<b>a) By counterparty registration number</b> — search account / customer records for "
        f"<font face='Courier'>{KORE_REG_NO}</font> (the {KORE_ENTITY} company registration number "
        "recorded on the account-opening / KYC file).",
        styles["KBody"],
    ))
    story.append(Paragraph(
        "<b>b) By KoreId</b> — search remittance / reference fields for the KoreId of the relevant "
        f"sub-account, e.g. <font face='Courier'>{kore_id(bic, 'TREASURY', ccy)}</font>. The KoreId "
        "appears in field 70/72 of inbound MT103/MT202 wires and in the <i>RmtInf</i> block of "
        "pacs.008 ISO 20022 messages.",
        styles["KBody"],
    ))
    story.append(Paragraph(
        f"<b>c) By SWIFT BIC</b> — search for your own BIC <font face='Courier'>{bic}</font>; all "
        "seven vault sub-accounts share this prefix.",
        styles["KBody"],
    ))
    story.append(Paragraph(
        "<b>d) By UETR</b> — for a specific transaction, search your SWIFT gpi tracker by the "
        "Unique End-to-end Transaction Reference quoted on the payment.",
        styles["KBody"],
    ))

    # Section: who can help
    story.append(Paragraph("5. Which departments / roles can assist most easily", styles["KH2"]))
    help_rows = [
        ["Department / Role", "How they help"],
        ["Correspondent Banking / FI Relationships", "Owns the Kore Collective relationship record; fastest lookup by registration number / KYC file."],
        ["Treasury Operations / Nostro Reconciliation", "Maps the KoreNet NOSTRO/TREASURY sub-accounts to your nostro statements (MT940/MT950)."],
        ["SWIFT / Payments Operations", "Locates inbound MT103/MT202/pacs.008 by UETR and reads the KoreId from field 70/72 / RmtInf."],
        ["KYC / Client Onboarding (CDD team)", "Holds the account-opening file carrying the 2020/118214/07 registration number."],
        ["Cash / Liquidity Management", "Confirms intraday settlement queue balances against the KoreNet SETTLEMENT sub-account."],
        ["Relationship Manager (named on the account)", "Single point of contact to coordinate the above teams."],
    ]
    t3 = Table(help_rows, colWidths=[2.4 * inch, 4.1 * inch])
    t3.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#0A2540")),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
        ("FONTSIZE", (0, 0), (-1, -1), 8.5),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#F2F5F8")]),
        ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#C8D2DC")),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("TOPPADDING", (0, 0), (-1, -1), 3),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
    ]))
    story.append(t3)

    # Section: confirm via API
    story.append(Paragraph("6. Confirm against KoreNet (read-only)", styles["KH2"]))
    story.append(Paragraph(
        "Your operations team can confirm vault state via the KoreNet partner API using the API key "
        "issued to your institution (kept in your own secret store — never shared in the clear):",
        styles["KBody"],
    ))
    story.append(Paragraph(
        f"GET {KORE_API_BASE}/api/v1/vault/list<br/>"
        "Authorization: Bearer &lt;your-partner-JWT&gt;",
        styles["KMono"],
    ))
    story.append(Paragraph(
        f"Filter the response by your BIC prefix (<font face='Courier'>{bic}</font>), by KoreId, or by "
        f"the counterparty registration number <font face='Courier'>{KORE_REG_NO}</font>.",
        styles["KBody"],
    ))

    story.append(Paragraph(
        "Note: KoreNet vaults are read / mirror only on the partner side. No value moves through this "
        "guide. All settlement happens through your existing SWIFT / Fedwire / CHIPS / SEPA rails under "
        "your own dual-authorization controls.",
        styles["KNote"],
    ))

    return story


# ---------------------------------------------------------------------------
# Region classification (by BIC country code, positions 5-6) + overrides
# ---------------------------------------------------------------------------
REGION_OVERRIDES: Dict[str, str] = {
    # slug -> region bundle key
}

REGION_LABELS = {
    "south-africa": "South Africa",
    "uganda": "Uganda",
    "united-states": "United States",
    "canada": "Canada",
    "europe": "Europe",
    "uk": "United Kingdom",
    "middle-east": "Middle East",
    "asia-pacific": "Asia Pacific",
    "caribbean": "Caribbean",
    "other": "Other",
}

_CC_TO_REGION = {
    "ZA": "south-africa",
    "UG": "uganda",
    "US": "united-states",
    "CA": "canada",
    "GB": "uk",
    "DE": "europe", "FR": "europe", "NL": "europe", "CH": "europe",
    "ES": "europe", "IT": "europe",
    "AE": "middle-east", "QA": "middle-east", "KW": "middle-east",
    "CN": "asia-pacific", "JP": "asia-pacific", "SG": "asia-pacific",
    "AU": "asia-pacific",
    "KN": "caribbean",
}


def region_of(bank: Dict[str, Optional[str]]) -> str:
    if bank["slug"] in REGION_OVERRIDES:
        return REGION_OVERRIDES[bank["slug"]]
    if bank["slug"].startswith("uganda-"):
        return "uganda"
    bic = (bank.get("bic") or "").upper()
    cc = bic[4:6] if len(bic) >= 6 else ""
    return _CC_TO_REGION.get(cc, "other")


def make_combined_pdf(banks: List[Dict[str, Optional[str]]], styles, generated: str,
                      filename: str, title: str) -> Path:
    """Build a single combined PDF containing every bank guide, page-broken."""
    from reportlab.platypus import PageBreak

    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    out_path = OUTPUT_DIR / filename
    doc = SimpleDocTemplate(
        str(out_path),
        pagesize=letter,
        leftMargin=0.7 * inch,
        rightMargin=0.7 * inch,
        topMargin=0.7 * inch,
        bottomMargin=0.7 * inch,
        title=title,
        author=KORE_ENTITY,
    )

    story = []
    # Cover
    story.append(Spacer(1, 1.5 * inch))
    story.append(Paragraph(title, styles["KTitle"]))
    story.append(Paragraph(
        f"{KORE_ENTITY} (Reg. No. {KORE_REG_NO})<br/>"
        f"{len(banks)} institution(s) — generated {generated} UTC",
        styles["KSub"],
    ))
    story.append(HRFlowable(width="100%", color=colors.HexColor("#0A2540"), thickness=1.2, spaceAfter=8))
    # Index
    story.append(Paragraph("Institutions included", styles["KH2"]))
    idx_rows = [["#", "Bank", "BIC", "CCY"]]
    for i, b in enumerate(banks, 1):
        idx_rows.append([str(i), b["name"], b["bic"], b["ccy"]])
    idx = Table(idx_rows, colWidths=[0.4 * inch, 3.9 * inch, 1.3 * inch, 0.8 * inch])
    idx.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#0A2540")),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
        ("FONTSIZE", (0, 0), (-1, -1), 7.5),
        ("FONTNAME", (2, 1), (2, -1), "Courier"),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#F2F5F8")]),
        ("GRID", (0, 0), (-1, -1), 0.3, colors.HexColor("#C8D2DC")),
        ("TOPPADDING", (0, 0), (-1, -1), 1.8),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 1.8),
    ]))
    story.append(idx)
    story.append(PageBreak())

    for i, b in enumerate(banks):
        story.extend(build_story(b, styles, generated))
        if i < len(banks) - 1:
            story.append(PageBreak())

    doc.build(story)
    return out_path


def main() -> int:
    parser = argparse.ArgumentParser(description="Generate per-bank KoreNet vault location guide PDFs.")
    parser.add_argument("--only", nargs="+", help="Restrict to specific bank slugs.")
    parser.add_argument("--no-individual", action="store_true", help="Skip per-bank PDFs.")
    parser.add_argument("--no-master", action="store_true", help="Skip the combined master PDF.")
    parser.add_argument("--no-regions", action="store_true", help="Skip per-region bundle PDFs.")
    args = parser.parse_args()

    styles = build_styles()
    generated = datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%d %H:%M:%S")

    selected = BANKS
    if args.only:
        wanted = {s.lower() for s in args.only}
        selected = [b for b in BANKS if b["slug"] in wanted]
        if not selected:
            print(f"No matching bank slugs for: {args.only}")
            return 1

    # 1. Per-bank individual PDFs
    if not args.no_individual:
        print(f"Generating {len(selected)} individual guide(s) -> {OUTPUT_DIR}")
        for bank in selected:
            path = make_pdf(bank, styles, generated)
            print(f"  [ok] {bank['name']:<48} {path.name}")

    # 2. Per-region bundles
    if not args.no_regions:
        by_region: Dict[str, List[Dict[str, Optional[str]]]] = {}
        for b in selected:
            by_region.setdefault(region_of(b), []).append(b)
        print(f"\nGenerating {len(by_region)} region bundle(s):")
        for region in sorted(by_region):
            banks = sorted(by_region[region], key=lambda x: x["name"])
            label = REGION_LABELS.get(region, region.title())
            fname = f"_BUNDLE_{region}_KoreNet_Vault_Location_Guides.pdf"
            path = make_combined_pdf(
                banks, styles, generated, fname,
                f"KoreNet Vault Location Guides — {label}",
            )
            print(f"  [ok] {label:<20} ({len(banks):>2} banks) {path.name}")

    # 3. Combined master PDF
    if not args.no_master:
        master = sorted(selected, key=lambda x: x["name"])
        path = make_combined_pdf(
            master, styles, generated,
            "_MASTER_KoreNet_Vault_Location_Guides_ALL.pdf",
            "KoreNet Vault Location Guides — All Institutions",
        )
        print(f"\nMaster PDF: {path.name} ({len(master)} banks)")

    print(f"\nDone. Output in {OUTPUT_DIR}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
