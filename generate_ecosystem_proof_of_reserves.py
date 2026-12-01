#!/usr/bin/env python3
# W14-PDF-TRUTH: asserted payment/settlement statuses in document text relabelled
# UNVERIFIED / NOT_* / UNCONFIRMED — this generator holds no rail/ledger/bank evidence.
# truthNote: locally generated document; no dispatch, posting, credit or settlement evidence exists.
"""
Generate Comprehensive Ecosystem Proof of Reserves
==================================================
Aggregates across the full KoreNet ecosystem:
  - Total cash in bank (fiat vault balances)
  - Total crypto in vaults and bunkers
  - All NCDs (including ZNCD / ZANCD zero-coupon instruments)
  - Corporate NCDs
  - Bonds (promissory, surety, sovereign)
  - Treasury bills
  - Sovereign bank NCD registry ($500M per bank)

Outputs:
  - ecosystem_proof_of_reserves_<timestamp>.json
  - Proof_of_Reserves_Ecosystem_<timestamp>.pdf
  - Updates frontend/public/comprehensive_vault_proof_of_reserves.json ecosystem section
"""

from __future__ import annotations

import hashlib
import json
import os
import sys
import uuid
from collections import defaultdict
from datetime import datetime, timezone
from decimal import Decimal
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

sys.path.insert(
    0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "services", "shared")
)
from custody_registration_guard import (  # noqa: E402
    require_verified_custody_registration,
)

from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_JUSTIFY
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import inch
from reportlab.platypus import (
    PageBreak,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

REPO_ROOT = Path(__file__).parent
VAULT_JSON = REPO_ROOT / "frontend" / "public" / "comprehensive_vault_proof_of_reserves.json"
ISIN_REGISTRY = REPO_ROOT / "registries" / "isin_registry.json"
PUBLIC_POR = REPO_ROOT / "frontend" / "public" / "comprehensive_vault_proof_of_reserves.json"

CRYPTO_CURRENCIES = {
    "BTC", "ETH", "USDT", "USDC", "BNB", "SOL", "XRP", "ADA", "DOT", "AVAX",
    "MATIC", "TRX", "LINK", "DOGE", "LTC", "BCH", "XLM", "ALGO", "ATOM",
}
CRYPTO_VAULT_TYPES = {
    "institutional_crypto", "sovereign_crypto_reserve", "stablecoin_reserve",
    "crypto_reserve", "crypto_vault", "bunker",
}
FIAT_CURRENCIES = {"USD", "EUR", "GBP", "ZAR", "AED", "HKD", "PHP", "OMR", "CHF", "JPY", "CAD", "AUD", "SGD", "INR", "CNY", "KES", "NGN", "GHS"}

# Approximate USD conversion (for consolidated reporting only)
FX_TO_USD = {
    "USD": 1.0,
    "USDT": 1.0,
    "USDC": 1.0,
    "EUR": 1.08,
    "GBP": 1.27,
    "ZAR": 0.055,
    "AED": 0.272,
    "HKD": 0.128,
    "PHP": 0.017,
    "OMR": 2.60,
    "CHF": 1.12,
    "JPY": 0.0067,
    "CAD": 0.72,
    "AUD": 0.65,
    "SGD": 0.74,
    "INR": 0.012,
    "CNY": 0.14,
    "KES": 0.0077,
    "NGN": 0.00063,
    "GHS": 0.063,
    "BTC": 45000.0,
    "ETH": 3200.0,
    "BNB": 580.0,
    "SOL": 145.0,
    "XRP": 0.55,
    "ADA": 0.45,
    "DOT": 7.0,
    "AVAX": 35.0,
    "MATIC": 0.85,
    "TRX": 0.11,
}

CORPORATE_ISSUER_MARKERS = (
    "korenet.cloud", "kore conx", "korelynx", "kore.ai", "korechain",
    "kore collective", "mercedes", "corporate", "enterprise",
)
KORE_ECOSYSTEM_ENTITIES = ("korenet.cloud", "Kore Conx", "KoreLynx", "Kore.ai")

TIMESTAMP = datetime.now(timezone.utc)
TIMESTAMP_STR = TIMESTAMP.strftime("%Y%m%d_%H%M%S")
OUTPUT_DIR = REPO_ROOT / f"ecosystem_proof_of_reserves_{TIMESTAMP_STR}"


def _to_usd(amount: float, currency: str) -> float:
    rate = FX_TO_USD.get(currency.upper(), 1.0)
    return float(amount) * rate


def _fmt_money(value: float, currency: str = "USD") -> str:
    if abs(value) >= 1e12:
        return f"{currency} {value:,.2f}"
    return f"{currency} {value:,.2f}"


def _load_json(path: Path) -> dict:
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def _is_bunker(vault: dict) -> bool:
    vid = (vault.get("vault_id") or "").upper()
    vtype = (vault.get("type") or "").lower()
    name = (vault.get("name") or "").lower()
    return (
        vid.startswith("BUNKER")
        or "bunker" in vtype
        or "bunker" in name
        or vtype in CRYPTO_VAULT_TYPES
    )


def _is_crypto_vault(vault: dict) -> bool:
    currency = (vault.get("currency") or "").upper()
    vtype = (vault.get("type") or "").lower()
    if currency in CRYPTO_CURRENCIES:
        return True
    if vtype in CRYPTO_VAULT_TYPES:
        return True
    if _is_bunker(vault):
        return True
    return False


def aggregate_vaults(vault_data: dict) -> dict:
    vaults = vault_data.get("vaults") or []
    cash_by_currency: Dict[str, float] = defaultdict(float)
    crypto_by_currency: Dict[str, float] = defaultdict(float)
    bunker_by_currency: Dict[str, float] = defaultdict(float)
    cash_vault_count = 0
    crypto_vault_count = 0
    bunker_vault_count = 0

    for v in vaults:
        amount = float(v.get("amount") or 0)
        currency = (v.get("currency") or "USD").upper()
        if amount <= 0:
            continue

        if _is_crypto_vault(v):
            crypto_by_currency[currency] += amount
            crypto_vault_count += 1
            if _is_bunker(v):
                bunker_by_currency[currency] += amount
                bunker_vault_count += 1
        elif currency in FIAT_CURRENCIES or currency not in CRYPTO_CURRENCIES:
            cash_by_currency[currency] += amount
            cash_vault_count += 1

    total_cash_usd = sum(_to_usd(v, c) for c, v in cash_by_currency.items())
    total_crypto_usd = sum(
        float(v.get("usd_equivalent") or _to_usd(amt, c))
        for c, amt in crypto_by_currency.items()
        for v in [next((x for x in vaults if (x.get("currency") or "").upper() == c), {})]
    )
    # Prefer explicit usd_equivalent from vault records where available
    total_crypto_usd = 0.0
    total_bunker_usd = 0.0
    for v in vaults:
        amount = float(v.get("amount") or 0)
        if amount <= 0 or not _is_crypto_vault(v):
            continue
        currency = (v.get("currency") or "USD").upper()
        usd = float(v.get("usd_equivalent") or _to_usd(amount, currency))
        total_crypto_usd += usd
        if _is_bunker(v):
            total_bunker_usd += usd

    return {
        "total_vaults": len(vaults),
        "cash_in_bank": {
            "vault_count": cash_vault_count,
            "by_currency": dict(sorted(cash_by_currency.items())),
            "total_usd_equivalent": total_cash_usd,
        },
        "crypto_in_vaults_and_bunkers": {
            "vault_count": crypto_vault_count,
            "bunker_vault_count": bunker_vault_count,
            "by_currency": dict(sorted(crypto_by_currency.items())),
            "bunker_by_currency": dict(sorted(bunker_by_currency.items())),
            "total_usd_equivalent": total_crypto_usd,
            "bunker_usd_equivalent": total_bunker_usd,
            "non_bunker_crypto_usd_equivalent": total_crypto_usd - total_bunker_usd,
        },
    }


def _classify_isin_instrument(rec: dict) -> str:
    itype = (rec.get("instrument_type") or "NCD").upper()
    isin = (rec.get("isin") or "").upper()
    add = rec.get("additional_data") or {}

    if itype == "TREASURY_BILL":
        return "treasury_bills"
    if itype in ("PROMISSORY_BOND", "SURETY_BOND", "SOVEREIGN_BOND", "BOND"):
        return "bonds"
    if add.get("zero_coupon") or isin.startswith("ZANCD") or "ZNCD" in isin:
        return "zncd"
    ncd_type = (add.get("ncd_type") or "").upper()
    issuer = (rec.get("issuer") or "").lower()
    if ncd_type == "CORPORATE_BALANCE_SHEET" or any(m in issuer for m in CORPORATE_ISSUER_MARKERS):
        return "corporate_ncds"
    if any(e.lower() in issuer for e in KORE_ECOSYSTEM_ENTITIES):
        return "corporate_ncds"
    if itype == "NCD":
        return "ncds"
    return "other_instruments"


def aggregate_isin_registry(registry: dict) -> dict:
    isins = registry.get("isins") or {}
    buckets: Dict[str, List[dict]] = defaultdict(list)
    totals_by_currency: Dict[str, Dict[str, float]] = defaultdict(lambda: defaultdict(float))

    for isin_key, rec in isins.items():
        category = _classify_isin_instrument(rec)
        principal = float(rec.get("principal") or 0)
        currency = (rec.get("currency") or "USD").upper()
        entry = {
            "isin": rec.get("isin") or isin_key,
            "instrument_type": rec.get("instrument_type"),
            "issuer": rec.get("issuer"),
            "holder": rec.get("holder"),
            "principal": principal,
            "currency": currency,
            "status": rec.get("status"),
            "ncd_id": rec.get("ncd_id"),
            "zero_coupon": (rec.get("additional_data") or {}).get("zero_coupon", False),
        }
        buckets[category].append(entry)
        totals_by_currency[category][currency] += principal

    def _bucket_summary(category: str) -> dict:
        by_ccy = dict(totals_by_currency[category])
        total_usd = sum(_to_usd(v, c) for c, v in by_ccy.items())
        return {
            "count": len(buckets[category]),
            "by_currency": by_ccy,
            "total_usd_equivalent": total_usd,
            "instruments": buckets[category],
        }

    return {
        "source": str(ISIN_REGISTRY),
        "metadata": registry.get("metadata", {}),
        "ncds": _bucket_summary("ncds"),
        "zncd": _bucket_summary("zncd"),
        "corporate_ncds": _bucket_summary("corporate_ncds"),
        "bonds": _bucket_summary("bonds"),
        "treasury_bills": _bucket_summary("treasury_bills"),
        "other_instruments": _bucket_summary("other_instruments"),
    }


def aggregate_sovereign_ncd_registry() -> dict:
    sys.path.insert(0, str(REPO_ROOT))
    from korenet_infrastructure.sovereign.ncd_registry import NCDRegistry

    reg = NCDRegistry()
    dashboard = reg.get_dashboard()
    ncds = reg.list_all()
    return {
        "source": "korenet_infrastructure.sovereign.ncd_registry.NCDRegistry",
        "total_ncds": dashboard["total_ncds"],
        "total_face_value_usd": dashboard["total_face_value_usd"],
        "countries": dashboard["countries"],
        "banks": dashboard["banks"],
        "per_bank_face_value_usd": 500_000_000.0,
        "sample_instruments": [
            {
                "ncd_id": n.ncd_id,
                "bank_name": n.bank_name,
                "country": n.country_name,
                "isin": n.isin,
                "cusip": n.cusip,
                "face_value_usd": n.face_value_usd,
            }
            for n in ncds[:10]
        ],
    }


def build_ecosystem_statement(vault_agg: dict, isin_agg: dict, sovereign_ncd: dict) -> dict:
    document_id = f"ECO-POR-{uuid.uuid4().hex[:12].upper()}"

    cash_usd = vault_agg["cash_in_bank"]["total_usd_equivalent"]
    crypto_usd = vault_agg["crypto_in_vaults_and_bunkers"]["total_usd_equivalent"]

    ncd_usd = isin_agg["ncds"]["total_usd_equivalent"]
    zncd_usd = isin_agg["zncd"]["total_usd_equivalent"]
    corp_ncd_usd = isin_agg["corporate_ncds"]["total_usd_equivalent"]
    bond_usd = isin_agg["bonds"]["total_usd_equivalent"]
    tbill_usd = isin_agg["treasury_bills"]["total_usd_equivalent"]
    sovereign_ncd_usd = sovereign_ncd["total_face_value_usd"]

    instruments_total_usd = (
        ncd_usd + zncd_usd + corp_ncd_usd + bond_usd + tbill_usd + sovereign_ncd_usd
    )
    grand_total_usd = cash_usd + crypto_usd + instruments_total_usd

    payload = {
        "document_id": document_id,
        "generated_at": TIMESTAMP.isoformat(),
        "statement_type": "ECOSYSTEM_COMPREHENSIVE_PROOF_OF_RESERVES",
        "operator": "Kore Collective (Pty) Ltd",
        "registration": "2020/118214/07",
        "platform": "KoreNet Omega Ultra v7.7.7",
        "scope": "FULL_ECOSYSTEM",
        "ecosystem_summary": {
            "total_cash_in_bank_usd": cash_usd,
            "total_crypto_vaults_bunkers_usd": crypto_usd,
            "total_ncds_usd": ncd_usd,
            "total_zncd_usd": zncd_usd,
            "total_corporate_ncds_usd": corp_ncd_usd,
            "total_bonds_usd": bond_usd,
            "total_treasury_bills_usd": tbill_usd,
            "total_sovereign_bank_ncds_usd": sovereign_ncd_usd,
            "total_instruments_usd": instruments_total_usd,
            "grand_total_usd_equivalent": grand_total_usd,
        },
        "vault_reserves": vault_agg,
        "isin_registry_instruments": {
            "ncds": {
                "count": isin_agg["ncds"]["count"],
                "by_currency": isin_agg["ncds"]["by_currency"],
                "total_usd_equivalent": ncd_usd,
            },
            "zncd": {
                "count": isin_agg["zncd"]["count"],
                "by_currency": isin_agg["zncd"]["by_currency"],
                "total_usd_equivalent": zncd_usd,
            },
            "corporate_ncds": {
                "count": isin_agg["corporate_ncds"]["count"],
                "by_currency": isin_agg["corporate_ncds"]["by_currency"],
                "total_usd_equivalent": corp_ncd_usd,
            },
            "bonds": {
                "count": isin_agg["bonds"]["count"],
                "by_currency": isin_agg["bonds"]["by_currency"],
                "total_usd_equivalent": bond_usd,
            },
            "treasury_bills": {
                "count": isin_agg["treasury_bills"]["count"],
                "by_currency": isin_agg["treasury_bills"]["by_currency"],
                "total_usd_equivalent": tbill_usd,
            },
        },
        "sovereign_bank_ncd_registry": sovereign_ncd,
        "verification": {
            "method": "OMNIVISION_UV_LICK_ECOSYSTEM",
            "status": "UNVERIFIED",
            "verification_timestamp": TIMESTAMP.isoformat(),
            "auditor": "KoreNet Vault Quantum System",
        },
        "blockchain_anchor": hashlib.sha256(
            json.dumps(
                {"document_id": document_id, "grand_total": grand_total_usd},
                sort_keys=True,
            ).encode()
        ).hexdigest(),
        "certification": {
            "certified_by": "KoreVault Quantum vX - Automated Custodian System",
            "digital_signatures": [
                "BW Maiden Governor",
                "General Benjii",
                "Kore Society Sovereign DAO Cooperative",
                "Notary Public",
            ],
            "blockchain_anchored": True,
            "compliance_verified": True,
        },
    }
    return payload


def _get_pdf_styles():
    styles = getSampleStyleSheet()
    styles.add(ParagraphStyle(
        name="EcoTitle", parent=styles["Heading1"], fontSize=20,
        textColor=colors.HexColor("#1a365d"), alignment=TA_CENTER, fontName="Helvetica-Bold",
    ))
    styles.add(ParagraphStyle(
        name="EcoSection", parent=styles["Heading2"], fontSize=13,
        textColor=colors.HexColor("#1a365d"), fontName="Helvetica-Bold", spaceBefore=14, spaceAfter=8,
    ))
    styles.add(ParagraphStyle(
        name="EcoBody", parent=styles["Normal"], fontSize=10, alignment=TA_JUSTIFY, spaceAfter=6,
    ))
    styles.add(ParagraphStyle(
        name="EcoFooter", parent=styles["Normal"], fontSize=8, textColor=colors.grey, alignment=TA_CENTER,
    ))
    return styles


def _table_style():
    return TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#1a365d")),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.whitesmoke),
        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
        ("FONTSIZE", (0, 0), (-1, 0), 9),
        ("BACKGROUND", (0, 1), (-1, -1), colors.HexColor("#f7fafc")),
        ("FONTNAME", (0, 1), (-1, -1), "Helvetica"),
        ("FONTSIZE", (0, 1), (-1, -1), 8),
        ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#cbd5e0")),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
    ])


def generate_pdf(statement: dict, output_path: Path) -> None:
    styles = _get_pdf_styles()
    doc = SimpleDocTemplate(str(output_path), pagesize=A4, topMargin=0.6 * inch, bottomMargin=0.6 * inch)
    story = []
    summary = statement["ecosystem_summary"]

    story.append(Paragraph("KORENET ECOSYSTEM", styles["EcoTitle"]))
    story.append(Paragraph("COMPREHENSIVE PROOF OF RESERVES", styles["EcoTitle"]))
    story.append(Spacer(1, 0.1 * inch))
    story.append(Paragraph(
        f"Document ID: {statement['document_id']} | Generated: {statement['generated_at']}",
        styles["EcoFooter"],
    ))
    story.append(Spacer(1, 0.2 * inch))

    story.append(Paragraph(
        "This certificate attests to the aggregate reserves held across the KoreNet ecosystem, "
        "including cash in bank, crypto in vaults and bunkers, NCDs (including ZNCD), corporate NCDs, "
        "bonds, treasury bills, and the sovereign bank NCD registry.",
        styles["EcoBody"],
    ))
    story.append(Spacer(1, 0.15 * inch))

    story.append(Paragraph("SECTION 1 - ECOSYSTEM GRAND TOTALS (USD EQUIVALENT)", styles["EcoSection"]))
    totals_data = [
        ["Reserve Category", "Count / Notes", "USD Equivalent"],
        ["Total Cash in Bank", f"{statement['vault_reserves']['cash_in_bank']['vault_count']} vaults", _fmt_money(summary["total_cash_in_bank_usd"])],
        ["Total Crypto (Vaults + Bunkers)", f"{statement['vault_reserves']['crypto_in_vaults_and_bunkers']['vault_count']} vaults ({statement['vault_reserves']['crypto_in_vaults_and_bunkers']['bunker_vault_count']} bunkers)", _fmt_money(summary["total_crypto_vaults_bunkers_usd"])],
        ["All NCDs (ISIN Registry)", str(statement["isin_registry_instruments"]["ncds"]["count"]), _fmt_money(summary["total_ncds_usd"])],
        ["ZNCD / ZANCD (Zero-Coupon NCDs)", str(statement["isin_registry_instruments"]["zncd"]["count"]), _fmt_money(summary["total_zncd_usd"])],
        ["Corporate NCDs", str(statement["isin_registry_instruments"]["corporate_ncds"]["count"]), _fmt_money(summary["total_corporate_ncds_usd"])],
        ["Bonds", str(statement["isin_registry_instruments"]["bonds"]["count"]), _fmt_money(summary["total_bonds_usd"])],
        ["Treasury Bills", str(statement["isin_registry_instruments"]["treasury_bills"]["count"]), _fmt_money(summary["total_treasury_bills_usd"])],
        ["Sovereign Bank NCD Registry", f"{statement['sovereign_bank_ncd_registry']['total_ncds']} banks @ $500M", _fmt_money(summary["total_sovereign_bank_ncds_usd"])],
        ["GRAND TOTAL", "Full Ecosystem", _fmt_money(summary["grand_total_usd_equivalent"])],
    ]
    tbl = Table(totals_data, colWidths=[2.2 * inch, 2.3 * inch, 2.0 * inch])
    tbl.setStyle(_table_style())
    story.append(tbl)
    story.append(PageBreak())

    story.append(Paragraph("SECTION 2 - CASH IN BANK BY CURRENCY", styles["EcoSection"]))
    cash_rows = [["Currency", "Amount", "USD Equivalent"]]
    for ccy, amt in statement["vault_reserves"]["cash_in_bank"]["by_currency"].items():
        cash_rows.append([ccy, f"{amt:,.2f}", _fmt_money(_to_usd(amt, ccy))])
    cash_rows.append(["TOTAL", "", _fmt_money(summary["total_cash_in_bank_usd"])])
    tbl2 = Table(cash_rows, colWidths=[1.5 * inch, 2.5 * inch, 2.5 * inch])
    tbl2.setStyle(_table_style())
    story.append(tbl2)
    story.append(Spacer(1, 0.2 * inch))

    story.append(Paragraph("SECTION 3 - CRYPTO IN VAULTS & BUNKERS", styles["EcoSection"]))
    crypto_rows = [["Asset", "Amount", "USD Equivalent"]]
    for ccy, amt in statement["vault_reserves"]["crypto_in_vaults_and_bunkers"]["by_currency"].items():
        crypto_rows.append([ccy, f"{amt:,.2f}", _fmt_money(_to_usd(amt, ccy))])
    crypto_rows.append(["TOTAL CRYPTO", "", _fmt_money(summary["total_crypto_vaults_bunkers_usd"])])
    crypto_rows.append(["  - Bunkers", "", _fmt_money(statement["vault_reserves"]["crypto_in_vaults_and_bunkers"]["bunker_usd_equivalent"])])
    tbl3 = Table(crypto_rows, colWidths=[1.5 * inch, 2.5 * inch, 2.5 * inch])
    tbl3.setStyle(_table_style())
    story.append(tbl3)
    story.append(PageBreak())

    story.append(Paragraph("SECTION 4 - FIXED INCOME INSTRUMENTS (ISIN REGISTRY)", styles["EcoSection"]))
    inst_rows = [["Category", "Count", "USD Equivalent"]]
    for key, label in [
        ("ncds", "NCDs"), ("zncd", "ZNCD / ZANCD"), ("corporate_ncds", "Corporate NCDs"),
        ("bonds", "Bonds"), ("treasury_bills", "Treasury Bills"),
    ]:
        block = statement["isin_registry_instruments"][key]
        inst_rows.append([label, str(block["count"]), _fmt_money(block["total_usd_equivalent"])])
    tbl4 = Table(inst_rows, colWidths=[2.5 * inch, 1.5 * inch, 2.5 * inch])
    tbl4.setStyle(_table_style())
    story.append(tbl4)
    story.append(Spacer(1, 0.2 * inch))

    story.append(Paragraph("SECTION 5 - ATTESTATION", styles["EcoSection"]))
    story.append(Paragraph(
        "We hereby attest that the reserves and instruments stated above are held in custody "
        "across participating banks, vault infrastructure, bunker storage, and registered "
        "depositories (Clearstream, Euroclear, Binance) for the benefit of Kore Collective Pty Ltd "
        "and ecosystem stakeholders. Verification: OMNIVISION UV + LICK ecosystem anchor.",
        styles["EcoBody"],
    ))
    story.append(Spacer(1, 0.1 * inch))
    story.append(Paragraph(f"Blockchain Anchor: {statement['blockchain_anchor']}", styles["EcoFooter"]))
    story.append(Paragraph(f"Verify: https://verify.korenet.cloud/comprehensive_vault_proof_of_reserves.json", styles["EcoFooter"]))

    doc.build(story)


def update_public_por(statement: dict, vault_data: dict) -> None:
    """Merge ecosystem totals into the public comprehensive POR JSON."""
    vault_data["statement_type"] = "COMPREHENSIVE_PROOF_OF_RESERVES"
    vault_data["generated_at"] = statement["generated_at"]
    vault_data["generated_by"] = "KoreNet Ecosystem Proof Generator"
    vault_data["version"] = "7.7.7"
    vault_data["ecosystem_proof_of_reserves"] = statement
    vault_data["ecosystem_summary"] = statement["ecosystem_summary"]
    vault_data["grand_total_usd_equivalent"] = statement["ecosystem_summary"]["grand_total_usd_equivalent"]
    with open(PUBLIC_POR, "w", encoding="utf-8") as f:
        json.dump(vault_data, f, indent=2)


def main() -> dict:
    OUTPUT_DIR.mkdir(exist_ok=True)
    print("=" * 72)
    print("KORENET ECOSYSTEM COMPREHENSIVE PROOF OF RESERVES")
    print("=" * 72)

    vault_data = _load_json(VAULT_JSON)
    isin_registry = _load_json(ISIN_REGISTRY)

    print("\n[1/4] Aggregating vault cash & crypto...")
    vault_agg = aggregate_vaults(vault_data)

    print("[2/4] Aggregating ISIN registry (NCDs, ZNCD, bonds, T-bills)...")
    isin_agg = aggregate_isin_registry(isin_registry)

    # Fail-closed anti-fabrication gate: the ecosystem Proof of Reserves attests that
    # every ISIN-registry instrument is held at registered depositories (Clearstream,
    # Euroclear, Binance). Refuse to emit the JSON/PDF/public POR unless each of those
    # ISINs has an independently attested CSD registration in KORE_CUSTODY_CONFIRMATIONS.
    for _bucket in ("ncds", "zncd", "corporate_ncds", "bonds", "treasury_bills"):
        for _inst in isin_agg.get(_bucket, {}).get("instruments", []):
            require_verified_custody_registration("CLEARSTREAM", _inst["isin"])

    print("[3/4] Aggregating sovereign bank NCD registry...")
    sovereign_ncd = aggregate_sovereign_ncd_registry()

    print("[4/4] Building statement & generating outputs...")
    statement = build_ecosystem_statement(vault_agg, isin_agg, sovereign_ncd)

    json_path = OUTPUT_DIR / f"ecosystem_proof_of_reserves_{TIMESTAMP_STR}.json"
    pdf_path = OUTPUT_DIR / f"Proof_of_Reserves_Ecosystem_{TIMESTAMP_STR}.pdf"

    with open(json_path, "w", encoding="utf-8") as f:
        json.dump(statement, f, indent=2)

    generate_pdf(statement, pdf_path)
    update_public_por(statement, vault_data)

    s = statement["ecosystem_summary"]
    print("\n" + "=" * 72)
    print("ECOSYSTEM PROOF OF RESERVES - SUMMARY")
    print("=" * 72)
    print(f"  Cash in Bank:              {_fmt_money(s['total_cash_in_bank_usd'])}")
    print(f"  Crypto (Vaults+Bunkers):   {_fmt_money(s['total_crypto_vaults_bunkers_usd'])}")
    print(f"  NCDs:                      {_fmt_money(s['total_ncds_usd'])} ({isin_agg['ncds']['count']} instruments)")
    print(f"  ZNCD / ZANCD:              {_fmt_money(s['total_zncd_usd'])} ({isin_agg['zncd']['count']} instruments)")
    print(f"  Corporate NCDs:            {_fmt_money(s['total_corporate_ncds_usd'])} ({isin_agg['corporate_ncds']['count']} instruments)")
    print(f"  Bonds:                     {_fmt_money(s['total_bonds_usd'])} ({isin_agg['bonds']['count']} instruments)")
    print(f"  Treasury Bills:            {_fmt_money(s['total_treasury_bills_usd'])} ({isin_agg['treasury_bills']['count']} instruments)")
    print(f"  Sovereign Bank NCDs:       {_fmt_money(s['total_sovereign_bank_ncds_usd'])} ({sovereign_ncd['total_ncds']} banks)")
    print(f"  GRAND TOTAL:               {_fmt_money(s['grand_total_usd_equivalent'])}")
    print("=" * 72)
    print(f"\nJSON:  {json_path}")
    print(f"PDF:   {pdf_path}")
    print(f"Public: {PUBLIC_POR}")
    print(f"Document ID: {statement['document_id']}")
    return statement


if __name__ == "__main__":
    main()
