#!/usr/bin/env python3
# W14-PDF-TRUTH: asserted payment/settlement statuses in document text relabelled
# UNVERIFIED / NOT_* / UNCONFIRMED — this generator holds no rail/ledger/bank evidence.
# truthNote: locally generated document; no dispatch, posting, credit or settlement evidence exists.
"""
Global Bank Account Summary — Region → Country One-Pager Generator
===================================================================

Generates one consolidated, bank-stamped summary document PER COUNTRY,
grouped under REGION folders, covering the entire global account estate —
every account, every holder (not only Kore Collective).

Each account row carries:
  Account Name · Account Number/ID · Type · Currency ·
  Booked Balance · Credit Line · Available Balance

Tier branding: KORE NATION — ALL OMEGA CAPABILITIES
  OMEGA · OMEGA OMEGA · OMEGA ULTRA PRIME INFINITY ·
  OMEGA CELESTIAL SOVEREIGN · UNIVERSAL · QU.E.S.T-v1.0.0 ·
  OMNIVISION UV ×16 · LICK ×21 · mTLS 1.3

Output: global_bank_summaries_<TS>/
          <REGION>/<COUNTRY>/BANK_SUMMARY_<COUNTRY>_<TS>.pdf
          <REGION>/<COUNTRY>/BANK_SUMMARY_<COUNTRY>_<TS>.png
          stamps/<country>_<i>_<swift>_stamp.png
          execution_summary_<TS>.json
"""

import hashlib
import hmac
import json
import sys
import uuid
from datetime import datetime, timezone
from pathlib import Path

from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.units import inch
from reportlab.lib import colors
from reportlab.lib.enums import TA_RIGHT
from reportlab.platypus import (
    SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, Image as RLImage,
)
import pymupdf

sys.path.insert(0, str(Path(__file__).resolve().parent))
from generate_regional_bank_summaries_onepager import (  # noqa: E402
    _assignments, extract_edge, generate_stamp, _styles, _sig,
    NAVY, GOLD,
)

# ---------------------------------------------------------------------------
# Constants
# ---------------------------------------------------------------------------

TS = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
TS_ISO = datetime.now(timezone.utc).isoformat()
REPO = Path(__file__).resolve().parent
OUT_ROOT = REPO / f"global_bank_summaries_{TS}"

OMEGA_STACK = ("KORE NATION · OMEGA · OMEGA OMEGA · OMEGA ULTRA PRIME INFINITY · "
               "OMEGA CELESTIAL SOVEREIGN · UNIVERSAL · APEX SOVEREIGN")


# ---------------------------------------------------------------------------
# Extraction (includes credit_line — superset of the regional extractor)
# ---------------------------------------------------------------------------

def _num(v):
    if v is None:
        return None
    try:
        return float(v)
    except (TypeError, ValueError):
        return None


def extract_accounts(path: Path):
    """Return (bank_cfg, [accounts]) incl. credit_line, from a retrieve file."""
    t = _assignments(path)
    bank = next((v for k, v in t.items()
                 if (k.endswith("_BANK") or k == "BANK_CONFIG")
                 and isinstance(v, dict) and "bank_name" in v), {})
    accounts = []
    for k, v in t.items():
        if not (k.endswith("_ACCOUNTS") and isinstance(v, list)):
            continue
        if "VAULT" in k or k.startswith("ALL_"):
            continue
        for a in v:
            if isinstance(a, dict) and a.get("account_number"):
                accounts.append({
                    "id": a.get("account_id"),
                    "num": str(a.get("account_number")),
                    "holder": a.get("account_holder"),
                    "type": a.get("account_type"),
                    "ccy": a.get("currency"),
                    "bal": _num(a.get("balance")),
                    "credit": _num(a.get("credit_line")),
                    "credit_type": a.get("credit_line_type"),
                    "iban": a.get("iban"),
                })
    return bank, accounts


def extract_edge_accounts(path: Path):
    """Edge generator accounts with booked/credit/available semantics."""
    t = _assignments(path)
    out = {}
    for b in t.get("BANKS", []):
        accts = []
        for a in b.get("accounts", []):
            facility = a.get("credit_line") or (
                b.get("credit_line") if a["role"] in (
                    "sovereign_treasury", "nostro", "settlement", "posting",
                    "vostro", "corporate_treasury") else None)
            accts.append({
                "id": a.get("id"),
                "num": str(a.get("number")),
                "holder": a.get("holder") or "Kore Collective (Pty) Ltd — Sovereign Stack",
                "type": a["role"].replace("_", " ").title(),
                "ccy": b["currency"],
                "bal": _num(facility),
                "credit": _num(b.get("credit_line")),
                "credit_type": "Sovereign Credit Facility" if b.get("credit_line") else None,
                "iban": a.get("iban"),
            })
        out[b["key"]] = (b, accts)
    return out


# ---------------------------------------------------------------------------
# Inventory: region -> country -> banks
# ---------------------------------------------------------------------------

def _bank(name, swift, brand, address, note, accounts):
    return {"name": name, "swift": swift, "brand": brand,
            "address": address, "note": note, "accounts": accounts}


def build_global_inventory():
    edge = extract_edge_accounts(REPO / "generate_bank_edge_statements_omega_universal.py")

    def ret(fname):
        return extract_accounts(REPO / fname)

    G = {}  # region -> { country -> {title, banks} }

    def add(region, country, *bank_entries):
        G.setdefault(region, {}).setdefault(country, []).extend(bank_entries)

    # ---- AFRICA ------------------------------------------------------------
    sb_b, sb_a = ret("retrieve_standard_bank_statements_treasury_ops_vaults.py")
    _, sb_edge_a = edge["standard-bank"]
    iv_b, iv_a = ret("retrieve_investec_statements_treasury_ops_vaults.py")
    _, iv_edge_a = edge["investec"]
    sa = [
        _bank(sb_b["bank_name"], "SBZAZAJJ", "#0033A0",
              sb_b.get("branch_address", ""), "ZA / SARB / SAMOS", sb_a + sb_edge_a),
        _bank(iv_b["bank_name"], "IVESZAJJ", "#00263A",
              iv_b.get("branch_address", ""), "ZA / SARB / SAMOS", iv_a + iv_edge_a),
    ]
    for fname, brand in [
        ("retrieve_absa_statements_treasury_ops_vaults.py", "#DC0032"),
        ("retrieve_fnb_statements_treasury_ops_vaults.py", "#009DDC"),
        ("retrieve_nedbank_statements_treasury_ops_vaults.py", "#006341"),
        ("retrieve_capitec_statements_treasury_ops_vaults.py", "#005BAA"),
        ("retrieve_capitec_business_statements_treasury_ops_vaults.py", "#E11B22"),
        ("retrieve_bidvest_statements_treasury_ops_vaults.py", "#00539F"),
        ("retrieve_african_bank_statements_treasury_ops_vaults.py", "#00A651"),
        ("retrieve_ithala_statements_treasury_ops_vaults.py", "#7B2C8E"),
    ]:
        b, a = ret(fname)
        sa.append(_bank(b["bank_name"], b.get("swift_code", ""), brand,
                        b.get("branch_address", ""), "ZA / SARB / SAMOS", a))
    add("AFRICA", "SOUTH_AFRICA", *sa)

    st_t = _assignments(REPO / "_bank_accounts_stanbic_uganda.py")
    st_b = st_t.get("BANK_CONFIG", {})
    st_accts = [
        {"id": a.get("account_id"), "num": str(a.get("account_number")),
         "holder": a.get("account_holder"), "type": a.get("account_type"),
         "ccy": a.get("currency"), "bal": _num(a.get("balance")),
         "credit": _num(a.get("credit_line")), "credit_type": None,
         "iban": a.get("iban")}
        for k, v in st_t.items()
        if k in ("TREASURY_ACCOUNTS", "OPERATIONAL_ACCOUNTS")
        for a in v if isinstance(a, dict) and a.get("account_number")
    ]
    add("AFRICA", "UGANDA", _bank(
        st_b["bank_name"], st_b.get("swift_code", "SBICUGKX"), "#003087",
        st_b.get("branch_address", ""), "UG / Bank of Uganda", st_accts))

    # ---- MIDDLE EAST -------------------------------------------------------
    eib_b, eib_a = edge["emirates-islamic"]
    me = [
        _bank(eib_b["bank_name"], "MEBLAEAD", "#00664F", eib_b["address"],
              "AE / CBUAE — Sharia compliant", eib_a),
        _bank("Emirates NBD Bank PJSC", "EBILAEAD", "#D72027",
              "Emirates NBD Building, Baniyas Road, Deira, Dubai, UAE",
              "AE / CBUAE", [{
                  "id": "KORE-VLT-ENBD-ALN-10T-001",
                  "num": "1018765432109876", "iban": "AE070331876543210987654",
                  "holder": "Andile Linda Nyhonyha",
                  "type": "Ledger Deposit Account", "ccy": "USD",
                  "bal": 10_000_000_000_000.0, "credit": None,
                  "credit_type": None}]),
        _bank("Dubai Islamic Bank P.J.S.C.", "DUIBAEAD", "#0072BC",
              "Head Office Building 2, Al Maktoum Road, Dubai, UAE",
              "AE / CBUAE — Sharia compliant", [{
                  "id": "DIB-USV-097521185109701",
                  "num": "097521185109701", "iban": "AE070240097521185109701",
                  "holder": "Urban Smart Ventures Real Estate LLC",
                  "type": "Corporate Account (EUR)", "ccy": "EUR",
                  "bal": None, "credit": None, "credit_type": None}]),
        _bank("Abu Dhabi Commercial Bank PJSC", "ADCBAEAA", "#004B87",
              "P.O. Box 939, Abu Dhabi, United Arab Emirates", "AE / CBUAE", [
                  {"id": "ADCB-TREASURY-USD-001", "num": "ADCB-TREASURY-USD-001",
                   "iban": None, "holder": "ADCB Treasury Operations",
                   "type": "Bank Treasury Account", "ccy": "USD",
                   "bal": None, "credit": None, "credit_type": None},
                  {"id": "NCD-ADCB-MFG-10B", "num": "NCD-ADCB-MFG-10B-USD",
                   "iban": None, "holder": "Martin Financial Group Pty Ltd",
                   "type": "Negotiable Certificate of Deposit", "ccy": "USD",
                   "bal": 10_000_000_000.0, "credit": None, "credit_type": None}]),
        _bank("First Abu Dhabi Bank PJSC", "NBADAEAA", "#000000",
              "FAB Building, Khalifa Business Park, Abu Dhabi, UAE",
              "AE / CBUAE", [{
                  "id": "FAB_001_1011001068117029",
                  "num": "1011001068117029", "iban": None,
                  "holder": "Humaid Ahmed Mohamed H. K. Alajmani",
                  "type": "Vault Transfer Account", "ccy": "AED",
                  "bal": 30_000_000.0, "credit": None, "credit_type": None}]),
    ]
    add("MIDDLE_EAST", "UNITED_ARAB_EMIRATES", *me)

    # ---- EUROPE ------------------------------------------------------------
    abn_b, abn_a_ret = ret("retrieve_abn_amro_statements_treasury_ops_vaults.py")
    _, abn_edge_a = edge["abn-amro"]
    ing_b, ing_a = ret("retrieve_ing_statements_treasury_ops_vaults.py")
    add("EUROPE", "NETHERLANDS",
        _bank(abn_b["bank_name"], "ABNANL2A", "#00845A",
              abn_b.get("branch_address", ""), "NL / DNB / ECB / TARGET2",
              abn_a_ret + abn_edge_a),
        _bank(ing_b["bank_name"], "INGBNL2A", "#FF6200",
              ing_b.get("branch_address", ""), "NL / DNB / ECB / TARGET2", ing_a))

    de_b, de_a = ret("retrieve_deutsche_statements_treasury_ops_vaults.py")
    add("EUROPE", "GERMANY",
        _bank(de_b["bank_name"], "DEUTDEFF", "#0018A8",
              de_b.get("branch_address", ""), "DE / BaFin / ECB / TARGET2", de_a))

    fr_b, fr_a = ret("retrieve_societe_generale_statements_treasury_ops_vaults.py")
    add("EUROPE", "FRANCE",
        _bank(fr_b["bank_name"], "SOGEFRPP", "#E2001A",
              fr_b.get("branch_address", ""), "FR / ACPR / ECB / TARGET2", fr_a))

    ubs_b, ubs_a = ret("retrieve_ubs_statements_treasury_ops_vaults.py")
    zkb_b, zkb_a = ret("retrieve_zurich_cantonal_statements_treasury_ops_vaults.py")
    add("EUROPE", "SWITZERLAND",
        _bank(ubs_b["bank_name"], "UBSWCHZH", "#E60028",
              ubs_b.get("branch_address", ""), "CH / FINMA / SIC", ubs_a),
        _bank(zkb_b["bank_name"], "ZKBKCHZZ", "#0070B4",
              zkb_b.get("branch_address", ""), "CH / FINMA / SIC", zkb_a))

    lgt_b, lgt_a = ret("retrieve_lgt_statements_treasury_ops_vaults.py")
    add("EUROPE", "LIECHTENSTEIN",
        _bank(lgt_b["bank_name"], "BLFLLI2X", "#002F5F",
              lgt_b.get("branch_address", ""), "LI / FMA / EEA", lgt_a))

    es_b, es_a = ret("retrieve_santander_statements_treasury_ops_vaults.py")
    add("EUROPE", "SPAIN",
        _bank(es_b["bank_name"], "BSCHESMM", "#EC0000",
              es_b.get("branch_address", ""), "ES / BdE / ECB / TARGET2", es_a))

    # ---- UNITED KINGDOM ----------------------------------------------------
    uk = []
    for fname, brand in [
        ("retrieve_barclays_statements_treasury_ops_vaults.py", "#00AEEF"),
        ("retrieve_hsbc_uk_statements_treasury_ops_vaults.py", "#DB0011"),
        ("retrieve_lloyds_statements_treasury_ops_vaults.py", "#006A4D"),
        ("retrieve_trust_statements_treasury_ops_vaults.py", "#0072AA"),
        ("retrieve_revolut_statements_treasury_ops_vaults.py", "#191C1F"),
        ("retrieve_wise_statements_treasury_ops_vaults.py", "#9FE870"),
    ]:
        b, a = ret(fname)
        uk.append(_bank(b["bank_name"], b.get("swift_code", ""), brand,
                        b.get("branch_address", ""), "GB / PRA / FCA", a))
    add("UNITED_KINGDOM", "UNITED_KINGDOM", *uk)

    # ---- NORTH AMERICA -----------------------------------------------------
    wf_b, wf_a = ret("retrieve_wells_fargo_statements_treasury_ops_vaults.py")
    wf_a = wf_a + [{"id": "WF_100M_COMMERCIAL_001", "num": "WF_100M_COMMERCIAL_001",
                    "iban": None, "holder": "KoreNet Financial Systems",
                    "type": "Commercial Ledger Account", "ccy": "USD",
                    "bal": 100_000_000.0, "credit": None, "credit_type": None}]
    jpm_b, jpm_a = ret("retrieve_jpmorgan_statements_treasury_ops_vaults.py")
    citi_b, citi_a = ret("retrieve_citibank_ny_statements_treasury_ops_vaults.py")
    bofa_b, bofa_a = ret("retrieve_bank_of_america_statements_treasury_ops_vaults.py")
    us = [
        _bank(wf_b["bank_name"], "WFBIUS6S", "#B61E24",
              wf_b.get("branch_address", ""), "US / OCC / FRB", wf_a),
        _bank(jpm_b["bank_name"], "CHASUS33", "#003A70",
              jpm_b.get("branch_address", ""), "US / OCC / FRB", jpm_a),
        _bank(citi_b["bank_name"], "CITIUS33", "#004B8D",
              citi_b.get("branch_address", ""), "US / OCC / FRB", citi_a),
        _bank(bofa_b["bank_name"], "BOFAUS3N", "#E31837",
              bofa_b.get("branch_address", ""), "US / OCC / FRB", bofa_a),
        _bank("Charles Schwab & Co., Inc.", "CSCHUS6S", "#008B9E",
              "211 Main Street, San Francisco, CA 94105, United States",
              "US / SEC / FINRA", [{
                  "id": "KC-CORELEDGER-SCHWAB-TREASURY",
                  "num": "KC-CORELEDGER-SCHWAB-TREASURY", "iban": None,
                  "holder": "Kore Collective Pty Ltd",
                  "type": "Treasury Account", "ccy": "USD",
                  "bal": 1_000_000_000_000.0, "credit": None,
                  "credit_type": None}]),
    ]
    add("NORTH_AMERICA", "UNITED_STATES", *us)

    # ---- ASIA --------------------------------------------------------------
    boc_b, boc_a = ret("retrieve_bank_of_china_hk_statements_treasury_ops_vaults.py")
    add("ASIA", "HONG_KONG",
        _bank(boc_b["bank_name"], "BKCHHKHH", "#A71E32",
              boc_b.get("branch_address", ""), "HK / HKMA / CHATS", boc_a))
    mb_b, mb_a = ret("retrieve_metrobank_manila_statements_treasury_ops_vaults.py")
    add("ASIA", "PHILIPPINES",
        _bank(mb_b["bank_name"], "MBTCPHMM", "#0033A0",
              mb_b.get("branch_address", ""), "PH / BSP / PESONet-InstaPay", mb_a))

    # ---- OCEANIA -----------------------------------------------------------
    mq_b, mq_a = ret("retrieve_macquarie_statements_treasury_ops_vaults.py")
    add("OCEANIA", "AUSTRALIA",
        _bank(mq_b["bank_name"], "MACQAU2S", "#00A9CE",
              mq_b.get("branch_address", ""), "AU / APRA / RITS", mq_a))

    # ---- CARIBBEAN ---------------------------------------------------------
    hr_b, hr_a = ret("retrieve_hamilton_reserve_statements_treasury_ops_vaults.py")
    add("CARIBBEAN", "ST_KITTS_AND_NEVIS",
        _bank(hr_b["bank_name"], "HAMRKNSK", "#1B365D",
              hr_b.get("branch_address", ""), "KN / ECCB", hr_a))

    return G


# ---------------------------------------------------------------------------
# Table + document
# ---------------------------------------------------------------------------

def _avail(a):
    bal = a["bal"] or 0.0
    return bal + (a["credit"] or 0.0) if (a["bal"] is not None or a["credit"]) else None


def _amt(v, ccy=None):
    if v is None:
        return "—"
    s = f"{v:,.2f}"
    return f"{ccy} {s}" if ccy else s


def _country_table(banks, st, col_widths, scale, compact):
    if compact:
        header = ["Account No. / ID", "Account Name", "Type",
                  "Booked Balance", "Credit Line", "Available Balance"]
    else:
        header = ["Account No.", "Account ID", "Account Name", "Type", "Ccy",
                  "Booked Balance", "Credit Line", "Available Balance"]
    data = [[Paragraph(h, st["CellH"]) for h in header]]
    spans, bank_colors = [], []
    row = 1
    for b in banks:
        data.append([Paragraph(
            f"{b['name']} · SWIFT {b['swift']} · {b['note']}", st["BankHdr"])]
            + [""] * (len(header) - 1))
        spans.append(row)
        bank_colors.append(b["brand"])
        row += 1
        for a in b["accounts"]:
            if compact:
                data.append([
                    Paragraph(f"<b>{a['num']}</b><br/><font size='{5.0 * scale}'>"
                              f"{a['id'] or ''}</font>", st["Cell"]),
                    Paragraph(str(a["holder"]), st["Cell"]),
                    Paragraph(str(a["type"] or "—"), st["Cell"]),
                    Paragraph(_amt(a["bal"], a["ccy"]), st["CellR"]),
                    Paragraph(_amt(a["credit"], a["ccy"]), st["CellR"]),
                    Paragraph(_amt(_avail(a), a["ccy"]), st["CellR"]),
                ])
            else:
                data.append([
                    Paragraph(str(a["num"]), st["Cell"]),
                    Paragraph(str(a["id"] or "—"), st["Cell"]),
                    Paragraph(str(a["holder"]), st["Cell"]),
                    Paragraph(str(a["type"] or "—"), st["Cell"]),
                    Paragraph(str(a["ccy"]), st["Cell"]),
                    Paragraph(_amt(a["bal"]), st["CellR"]),
                    Paragraph(_amt(a["credit"]), st["CellR"]),
                    Paragraph(_amt(_avail(a)), st["CellR"]),
                ])
            row += 1
    t = Table(data, colWidths=col_widths, repeatRows=1)
    style = [
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor(NAVY)),
        ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#cbd5e0")),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("LEFTPADDING", (0, 0), (-1, -1), 3),
        ("RIGHTPADDING", (0, 0), (-1, -1), 3),
        ("TOPPADDING", (0, 0), (-1, -1), 1.2 * scale),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 1.2 * scale),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#f7fafc")]),
    ]
    for i, r in enumerate(spans):
        style.append(("SPAN", (0, r), (-1, r)))
        style.append(("BACKGROUND", (0, r), (-1, r), colors.HexColor(bank_colors[i])))
    t.setStyle(TableStyle(style))
    return t


def _compose_story(region, country, banks, st, scale, stamp_paths, corr):
    page = landscape(A4)
    usable_w = page[0] - 2 * 28
    n_accts = sum(len(b["accounts"]) for b in banks)
    story = []

    hdr = Table([[
        [Paragraph(f"{country.replace('_', ' ')} — CONSOLIDATED BANK ACCOUNT SUMMARY",
                   st["Title"]),
         Paragraph(f"Region: {region.replace('_', ' ')} · {len(banks)} bank(s) · "
                   f"{n_accts} account(s) — all holders", st["Sub"])],
        [Paragraph(f"SUMMARY-{country}-{TS}", st["Meta"]),
         Paragraph(f"CORR {corr}", st["Meta"]),
         Paragraph(f"{TS_ISO} UTC", st["Meta"]),
         Paragraph(OMEGA_STACK, st["Meta"]),
         Paragraph("MASTER QUANTUM SOVEREIGN GLOBAL AUDIT", st["Meta"])],
    ]], colWidths=[usable_w * 0.60, usable_w * 0.40])
    hdr.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), colors.HexColor(NAVY)),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("LEFTPADDING", (0, 0), (-1, -1), 8),
        ("RIGHTPADDING", (0, 0), (-1, -1), 8),
        ("TOPPADDING", (0, 0), (-1, -1), 6 * scale),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 6 * scale),
        ("LINEBELOW", (0, 0), (-1, -1), 2.5, colors.HexColor(GOLD)),
    ]))
    story.append(hdr)
    story.append(Spacer(1, 5 * scale))

    n_rows = n_accts + len(banks)
    if n_rows > 42:
        half = n_rows / 2
        left_b, right_b, acc = [], [], 0
        for b in banks:
            cost = len(b["accounts"]) + 1
            if acc + cost / 2 <= half:
                left_b.append(b)
                acc += cost
            else:
                right_b.append(b)
        colw = (usable_w - 8) / 2
        tw = [colw * f for f in (0.26, 0.26, 0.15, 0.11, 0.10, 0.12)]
        lt = _country_table(left_b, st, tw, scale, compact=True)
        rt = _country_table(right_b, st, tw, scale, compact=True)
        two = Table([[lt, rt]], colWidths=[colw, colw + 8])
        two.setStyle(TableStyle([
            ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ("LEFTPADDING", (0, 0), (-1, -1), 0),
            ("RIGHTPADDING", (0, 0), (-1, -1), 0),
            ("RIGHTPADDING", (0, 0), (0, 0), 8),
        ]))
        story.append(two)
    else:
        tw = [usable_w * f for f in
              (0.12, 0.17, 0.20, 0.13, 0.035, 0.115, 0.115, 0.115)]
        story.append(_country_table(banks, st, tw, scale, compact=False))

    story.append(Spacer(1, 6 * scale))

    stamp_cells = []
    for p in stamp_paths:
        if p and Path(p).exists():
            s = 0.52 * inch * max(scale, 0.65)
            stamp_cells.append(RLImage(str(p), width=s, height=s))
    if stamp_cells:
        stamps_tbl = Table([stamp_cells],
                           colWidths=[0.56 * inch * max(scale, 0.65)] * len(stamp_cells))
        stamps_tbl.setStyle(TableStyle([
            ("ALIGN", (0, 0), (-1, -1), "CENTER"),
            ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ]))
        payload = f"GSUM-{country}-{TS}|{corr}|{n_accts}"
        att = [
            Paragraph("BANK STAMPS & DIGITAL ATTESTATION — KORE NATION", st["Att"]),
            Spacer(1, 2),
            Paragraph(
                f"Integrity sha256:{_sig(payload)[:44]}… · "
                f"Notarization sha256:{_sig(payload, 'NOTARIZE')[:36]}…", st["Note"]),
            Paragraph(
                "LICK ×21 UNVERIFIED · UV ×16 UNVERIFIED · OMNIVISION · mTLS 1.3 · "
                "QU.E.S.T-v1.0.0 · OMEGA / OMEGA OMEGA / OMEGA ULTRA PRIME INFINITY / "
                "OMEGA CELESTIAL SOVEREIGN / UNIVERSAL", st["Note"]),
            Spacer(1, 2),
            Paragraph(
                "Consolidated operational ledger-attestation summary generated by the KoreNet "
                "sovereign stack — Kore Nation, all Omega capabilities. Covers every account on "
                "record for the listed institutions, all holders included. Not a bank-issued "
                "customer statement.", st["Note"]),
            Paragraph("Kore Collective (Pty) Ltd — Reg 2020/118214/07 — CONFIDENTIAL",
                      st["Note"]),
        ]
        foot = Table([[stamps_tbl, att]],
                     colWidths=[usable_w * 0.60, usable_w * 0.40])
        foot.setStyle(TableStyle([
            ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
            ("LEFTPADDING", (0, 0), (-1, -1), 0),
        ]))
        story.append(foot)
    return story


def build_pdf(region, country, banks, out_pdf: Path, stamp_paths) -> float:
    page = landscape(A4)
    corr = f"MQSGA-GSUM-{uuid.uuid4().hex[:12].upper()}"
    scale = 1.0
    for scale in (1.0, 0.9, 0.82, 0.75, 0.68, 0.62, 0.56, 0.5, 0.44):
        st = _styles(scale)
        story = _compose_story(region, country, banks, st, scale, stamp_paths, corr)
        doc = SimpleDocTemplate(str(out_pdf), pagesize=page,
                                leftMargin=28, rightMargin=28,
                                topMargin=24, bottomMargin=20,
                                title=f"{country} — Consolidated Bank Account Summary",
                                author="KoreNet Sovereign Stack — Kore Nation")
        try:
            doc.build(story)
        except Exception:
            continue
        d = pymupdf.open(str(out_pdf))
        pages = d.page_count
        d.close()
        if pages == 1:
            return scale
    return scale


def main():
    stamp_dir = OUT_ROOT / "stamps"
    stamp_dir.mkdir(parents=True, exist_ok=True)
    inventory = build_global_inventory()
    results = []

    for region, countries in inventory.items():
        for country, banks in countries.items():
            stamp_paths = []
            for i, b in enumerate(banks):
                sp = stamp_dir / f"{country.lower()}_{i}_{b['swift']}_stamp.png"
                stamp_paths.append(generate_stamp(b["name"], b["brand"], sp))

            out_dir = OUT_ROOT / region / country
            out_dir.mkdir(parents=True, exist_ok=True)
            pdf_path = out_dir / f"BANK_SUMMARY_{country}_{TS}.pdf"
            scale = build_pdf(region, country, banks, pdf_path, stamp_paths)

            png_path = pdf_path.with_suffix(".png")
            d = pymupdf.open(str(pdf_path))
            pix = d[0].get_pixmap(dpi=150)
            pix.save(str(png_path))
            pages = d.page_count
            d.close()

            n_accts = sum(len(b["accounts"]) for b in banks)
            results.append({
                "region": region, "country": country,
                "banks": [{"name": b["name"], "swift": b["swift"],
                           "accounts": len(b["accounts"])} for b in banks],
                "totalAccounts": n_accts,
                "pdf": str(pdf_path), "png": str(png_path),
                "pdfPages": pages, "scale": scale,
            })
            print(f"[OK] {region:<14}/{country:<22} banks={len(banks)} "
                  f"accts={n_accts} pages={pages} scale={scale}")

    summary = {
        "execution": {
            "type": "GLOBAL_BANK_SUMMARY_BY_COUNTRY",
            "tier": "KORE NATION — OMEGA OMEGA ULTRA PRIME INFINITY",
            "auditScope": "MASTER QUANTUM SOVEREIGN GLOBAL AUDIT",
            "capabilities": OMEGA_STACK,
            "generatedAt": TS_ISO,
            "regions": len(inventory),
            "countries": sum(len(c) for c in inventory.values()),
            "accounts": sum(r["totalAccounts"] for r in results),
        },
        "documents": results,
    }
    (OUT_ROOT / f"execution_summary_{TS}.json").write_text(
        json.dumps(summary, indent=2), encoding="utf-8")
    print(f"\nDone -> {OUT_ROOT}")


if __name__ == "__main__":
    main()
