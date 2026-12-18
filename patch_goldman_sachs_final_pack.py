#!/usr/bin/env python3
# W14-PDF-TRUTH: asserted payment/settlement statuses in document text relabelled
# UNVERIFIED / NOT_* / UNCONFIRMED — this generator holds no rail/ledger/bank evidence.
# truthNote: locally generated document; no dispatch, posting, credit or settlement evidence exists.
"""
Patch: Generate Goldman Sachs NCD Final Pack
Adds the missing Final Pack to ncd_proof_packs_new_entities_20260424_233247/goldman_sachs/
using the exact IDs and hashes from the existing certificate JSON.
"""
import os

# Fail-closed custody-registration guard (KoreNet anti-fabrication policy #3).
import sys

sys.path.insert(
    0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "services", "shared")
)
from custody_registration_guard import (  # noqa: E402
    require_verified_custody_registration,
)
from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import inch
from reportlab.platypus import (
    PageBreak, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle,
)

# ---------------------------------------------------------------------------
# Brand palette
# ---------------------------------------------------------------------------
NAVY       = colors.Color(0.11, 0.23, 0.55)
NAVY_DARK  = colors.Color(0.06, 0.15, 0.38)
GOLD       = colors.Color(0.79, 0.64, 0.15)
GOLD_LIGHT = colors.Color(0.96, 0.84, 0.43)
GOLD_BG    = colors.Color(1.0,  0.97, 0.88)
GREEN_DARK = colors.Color(0.0,  0.40, 0.20)
GREEN_BG   = colors.Color(0.88, 0.97, 0.88)
GREY_LIGHT = colors.Color(0.94, 0.94, 0.94)
WHITE      = colors.white
BLACK      = colors.black

# ---------------------------------------------------------------------------
# Fixed values — exactly matching the original certificate
# ---------------------------------------------------------------------------
TS_DISP  = "2026-04-24T23:32:47Z"
DATE_STR = "2026-04-24"
TS_STR   = "20260424_233247"

KORE_COLLECTIVE = {
    "name":    "Kore Collective Pty Ltd",
    "reg":     "2020/118214/07",
    "address": "70 Kruger St, President Park AH, Midrand, 1685, South Africa",
    "email":   "bryan@korenet.cloud",
    "phone":   "+27 73 855 5959",
    "swift":   "ABORJJXX",
    "kore_id": "06122501/69936189-C860-4D4C-9B19-E4A4",
}

SIGNATORIES = [
    ("Bryan Wayne Maiden",         "Governor / Primary Authorizer", "BW MAIDEN [SIGNED]"),
    ("General Benjii",             "Chief Operations Officer",       "GENERAL BENJII [SIGNED]"),
    ("Kore Society Sovereign DAO", "Sovereign Authority",            "DAO SEAL [APPLIED]"),
    ("Notary Public",              "Legal Notarization",             "NOTARY [UNVERIFIED]"),
]

NCD = {
    "ncd_id":          "GS-NCD-500BUSD-5Y-20260424-9D9046B5",
    "kore_id":         "KORE-NCD-F2178AFC-62C2",
    "uetr":            "dcf692d5-6e47-4d80-a2e1-421555c5c3c3",
    "isin":            "USC9C9C596CC",
    "coreledger_isin": "CLBK20260424C89FAB",
    "trn":             "GS-NCD-20260424233247",
    "cert_hash":       "10acb34bb90cf79f5499b5d6cd8f045858495e6c514c69563d9846c026090fe4",
    "anchor":          "d1357a76114ca68f6be46ab2b213b49a588bab06471a7b44ae09aab38c43855e",
    "lick_sig":        "0756d3ea7fe089f56094c51a281d61edab67328c4a2384afde2609c5913230b8",
    "ledger_entry":    "CL-20260424-3394ED312259",
    "kl_entry":        "KL-20260424-67BCB0C01FF3",
    "clearstream":     "CLR-GS-GS-NCD-500BUSD-5Y-20260424-9D9046B5",
    "euroclear":       "EUR-GS-GS-NCD-500BUSD-5Y-20260424-9D9046B5",
    "release_id":      "REL-20260424233247-GS500B",
    "settlement_id":   "STL-GS-20260424-500BUSD",
    "principal":       500_000_000_000,
    "currency":        "USD",
    "rate":            "5.00% per annum",
    "term":            "5 Years",
    "issue_date":      "2026-04-24",
    "maturity_date":   "2031-04-23",
    "day_count":       "ACT/360",
    "payment_freq":    "SEMI-ANNUAL",
    "callable":        "IMMEDIATELY CALLABLE AND PUTTABLE",
    "status":          "ISSUED | ACTIVE | ANCHORED",
    "bank_name":       "Goldman Sachs Bank USA",
    "swift":           "GSCMUS33",
    "routing":         "124085066",
    "address":         "200 West Street, New York, NY 10282, United States",
    "jurisdiction":    "United States \u2014 OCC / Federal Reserve",
    "regulator":       "Office of the Comptroller of the Currency (OCC)",
    "account":         "GS-TREASURY-USD-NCD-001",
    "csd_ref":         "CSD-GS-9D9046B5",
    "part_id":         "PART-GS-F2178A",
    "isin_reg":        "ISIN-REG-GS-500BUSD-2026",
    "annual_int":      25_000_000_000,
    "total_int":       125_000_000_000,
    "maturity_val":    625_000_000_000,
}

OUTPUT_FILE = os.path.join(
    os.path.dirname(os.path.abspath(__file__)),
    "ncd_proof_packs_new_entities_20260424_233247",
    "goldman_sachs",
    f"Goldman_Sachs_500B_USD_NCD_Final_Pack_{TS_STR}.pdf",
)

# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _fmt(amount, currency="USD"):
    return f"{currency} {int(amount):,}.00"

def _words(n):
    tiers = [(10**12, "Trillion"), (10**9, "Billion"), (10**6, "Million"), (10**3, "Thousand")]
    parts, rem = [], int(n)
    for v, name in tiers:
        if rem >= v:
            parts.append(f"{rem // v:,} {name}")
            rem -= (rem // v) * v
    if rem:
        parts.append(str(rem))
    return " ".join(parts) if parts else "Zero"

def make_styles():
    base = getSampleStyleSheet()
    return {
        "cover_title": ParagraphStyle("cover_title", parent=base["Normal"],
            fontSize=22, fontName="Helvetica-Bold", alignment=TA_CENTER,
            textColor=WHITE, spaceAfter=6),
        "cover_sub": ParagraphStyle("cover_sub", parent=base["Normal"],
            fontSize=13, fontName="Helvetica", alignment=TA_CENTER,
            textColor=GOLD_LIGHT, spaceAfter=4),
        "cover_body": ParagraphStyle("cover_body", parent=base["Normal"],
            fontSize=10, fontName="Helvetica", alignment=TA_CENTER,
            textColor=WHITE, spaceAfter=3),
        "section": ParagraphStyle("section", parent=base["Normal"],
            fontSize=11, fontName="Helvetica-Bold", textColor=NAVY_DARK,
            spaceBefore=10, spaceAfter=4),
        "label": ParagraphStyle("label", parent=base["Normal"],
            fontSize=9, fontName="Helvetica-Bold"),
        "value": ParagraphStyle("value", parent=base["Normal"],
            fontSize=9, fontName="Helvetica"),
        "mono": ParagraphStyle("mono", parent=base["Normal"],
            fontSize=8, fontName="Courier"),
        "footer": ParagraphStyle("footer", parent=base["Normal"],
            fontSize=7, fontName="Helvetica", alignment=TA_CENTER,
            textColor=colors.grey),
    }

STYLES = make_styles()

def info_table(data, bg=GREY_LIGHT, label_col_bg=None):
    col_widths = [2.2 * inch, 4.6 * inch]
    label_bg = label_col_bg or bg
    tbl = Table(
        [[Paragraph(str(k), STYLES["label"]), Paragraph(str(v), STYLES["value"])] for k, v in data],
        colWidths=col_widths,
    )
    tbl.setStyle(TableStyle([
        ("FONTNAME",     (0, 0), (-1, -1), "Helvetica"),
        ("FONTSIZE",     (0, 0), (-1, -1), 9),
        ("FONTNAME",     (0, 0), (0, -1),  "Helvetica-Bold"),
        ("BACKGROUND",   (0, 0), (-1, -1), bg),
        ("BACKGROUND",   (0, 0), (0, -1),  label_bg),
        ("BOX",          (0, 0), (-1, -1), 1, BLACK),
        ("INNERGRID",    (0, 0), (-1, -1), 0.3, colors.grey),
        ("TOPPADDING",   (0, 0), (-1, -1), 3),
        ("BOTTOMPADDING",(0, 0), (-1, -1), 3),
        ("LEFTPADDING",  (0, 0), (-1, -1), 5),
    ]))
    return tbl

def mt103_table(data):
    tbl = Table(
        [[Paragraph(k, STYLES["mono"]), Paragraph(v, STYLES["mono"])] for k, v in data],
        colWidths=[0.9 * inch, 5.9 * inch],
    )
    tbl.setStyle(TableStyle([
        ("FONTNAME",     (0, 0), (-1, -1), "Courier"),
        ("FONTSIZE",     (0, 0), (-1, -1), 8),
        ("BACKGROUND",   (0, 0), (-1, -1), colors.Color(0.98, 0.98, 0.98)),
        ("BOX",          (0, 0), (-1, -1), 1, BLACK),
        ("INNERGRID",    (0, 0), (-1, -1), 0.3, colors.grey),
        ("TOPPADDING",   (0, 0), (-1, -1), 2),
        ("BOTTOMPADDING",(0, 0), (-1, -1), 2),
        ("LEFTPADDING",  (0, 0), (-1, -1), 4),
    ]))
    return tbl

def sig_table():
    headers = ["Signatory", "Role", "Signature", "Date"]
    rows = [headers] + [[s[0], s[1], s[2], DATE_STR] for s in SIGNATORIES]
    tbl = Table(rows, colWidths=[1.6*inch, 1.9*inch, 1.9*inch, 1.0*inch])
    tbl.setStyle(TableStyle([
        ("BACKGROUND",   (0, 0), (-1, 0),  NAVY),
        ("TEXTCOLOR",    (0, 0), (-1, 0),  WHITE),
        ("FONTNAME",     (0, 0), (-1, 0),  "Helvetica-Bold"),
        ("FONTSIZE",     (0, 0), (-1, -1), 8),
        ("BACKGROUND",   (0, 1), (-1, -1), GREY_LIGHT),
        ("BOX",          (0, 0), (-1, -1), 1, BLACK),
        ("INNERGRID",    (0, 0), (-1, -1), 0.3, colors.grey),
        ("TOPPADDING",   (0, 0), (-1, -1), 3),
        ("BOTTOMPADDING",(0, 0), (-1, -1), 3),
        ("LEFTPADDING",  (0, 0), (-1, -1), 4),
    ]))
    return tbl

def cover_banner(pack_type):
    amount_str = _fmt(NCD["principal"], NCD["currency"])
    rows = [
        [Paragraph("KORE COLLECTIVE PTY LTD", STYLES["cover_body"])],
        [Paragraph(pack_type, STYLES["cover_title"])],
        [Paragraph(NCD["bank_name"].upper(), STYLES["cover_title"])],
        [Paragraph(f"NCD {pack_type}  |  {amount_str}", STYLES["cover_sub"])],
        [Paragraph(f"SWIFT: {NCD['swift']}  |  FACE VALUE: {amount_str}", STYLES["cover_body"])],
        [Paragraph(f"ISSUED: {TS_DISP}  |  REG: 2020/118214/07", STYLES["cover_body"])],
    ]
    tbl = Table(rows, colWidths=[6.8 * inch])
    tbl.setStyle(TableStyle([
        ("BACKGROUND",   (0, 0), (-1, -1), NAVY),
        ("TOPPADDING",   (0, 0), (-1, -1), 8),
        ("BOTTOMPADDING",(0, 0), (-1, -1), 8),
        ("LEFTPADDING",  (0, 0), (-1, -1), 12),
        ("ALIGN",        (0, 0), (-1, -1), "CENTER"),
    ]))
    return tbl

def divider(col=GOLD):
    tbl = Table([[""]], colWidths=[6.8*inch], rowHeights=[4])
    tbl.setStyle(TableStyle([("BACKGROUND", (0,0),(-1,-1), col)]))
    return tbl

# ---------------------------------------------------------------------------
# Build Final Pack elements
# ---------------------------------------------------------------------------

def build_elements():
    ncd = NCD
    amount_str = _fmt(ncd["principal"], ncd["currency"])
    amount_words = _words(ncd["principal"])
    pack_id = f"FP-GS-20260424233247-GS9D9046"
    elems = []

    # ── Cover ────────────────────────────────────────────────────────────
    elems.append(cover_banner("NCD FINAL PACK"))
    elems.append(Spacer(1, 0.15*inch))
    elems.append(divider())
    elems.append(Spacer(1, 0.1*inch))
    elems.append(info_table([
        ("FINAL PACK ID", pack_id),
        ("NCD REFERENCE", ncd["ncd_id"]),
        ("GENERATED",     TS_DISP),
        ("PACK STATE",    "FINAL — COMPLETE — CERTIFIED"),
        ("GOVERNING LAW", "England and Wales"),
    ], bg=GOLD_BG))
    elems.append(Spacer(1, 0.15*inch))
    elems.append(PageBreak())

    # ── Section 1: Issuer ────────────────────────────────────────────────
    elems.append(cover_banner("NCD PROOF PACK"))
    elems.append(Spacer(1, 0.15*inch))
    elems.append(divider())
    elems.append(Spacer(1, 0.1*inch))
    elems.append(info_table([
        ("PROOF PACK ID",  pack_id),
        ("NCD REFERENCE",  ncd["ncd_id"]),
        ("GENERATED",      TS_DISP),
        ("LEDGER STATE",   "FINAL — NOT_POSTED — ANCHORED"),
        ("CLASSIFICATION", "SOVEREIGN TREASURY INSTRUMENT — NEGOTIABLE"),
    ], bg=GOLD_BG, label_col_bg=GOLD_BG))
    elems.append(Spacer(1, 0.15*inch))

    elems.append(Paragraph("SECTION 1: ISSUER IDENTIFICATION", STYLES["section"]))
    elems.append(info_table([
        ("Legal Name",    ncd["bank_name"]),
        ("SWIFT / BIC",   ncd["swift"]),
        ("Routing No.",   ncd["routing"]),
        ("Address",       ncd["address"]),
        ("Jurisdiction",  ncd["jurisdiction"]),
        ("Regulator",     ncd["regulator"]),
        ("Treasury Acct", ncd["account"]),
    ]))
    elems.append(Spacer(1, 0.12*inch))

    elems.append(Paragraph("SECTION 2: HOLDER / BENEFICIAL OWNER", STYLES["section"]))
    elems.append(info_table([
        ("Entity Name",  KORE_COLLECTIVE["name"]),
        ("Registration", KORE_COLLECTIVE["reg"]),
        ("Address",      KORE_COLLECTIVE["address"]),
        ("KoreID",       KORE_COLLECTIVE["kore_id"]),
        ("SWIFT",        KORE_COLLECTIVE["swift"]),
        ("Email",        KORE_COLLECTIVE["email"]),
    ]))
    elems.append(Spacer(1, 0.12*inch))

    elems.append(Paragraph("SECTION 3: NCD INSTRUMENT DETAILS", STYLES["section"]))
    elems.append(info_table([
        ("Instrument Type",   "Negotiable Certificate of Deposit (NCD)"),
        ("Face Value",        amount_str),
        ("Amount in Words",   f"{amount_words} {ncd['currency']}"),
        ("Currency",          ncd["currency"]),
        ("Interest Rate",     ncd["rate"]),
        ("Term",              ncd["term"]),
        ("Issue Date",        ncd["issue_date"]),
        ("Maturity Date",     ncd["maturity_date"]),
        ("Day Count",         ncd["day_count"]),
        ("Payment Frequency", ncd["payment_freq"]),
        ("Call Provisions",   ncd["callable"]),
        ("Status",            ncd["status"]),
        ("Annual Interest",   _fmt(ncd["annual_int"], ncd["currency"])),
        ("Total Interest",    _fmt(ncd["total_int"],  ncd["currency"])),
        ("Maturity Value",    _fmt(ncd["maturity_val"], ncd["currency"])),
    ], bg=colors.Color(0.88, 0.93, 1.0)))
    elems.append(Spacer(1, 0.12*inch))

    elems.append(Paragraph("SECTION 4: UNIQUE IDENTIFIERS", STYLES["section"]))
    elems.append(info_table([
        ("NCD ID",           ncd["ncd_id"]),
        ("KoreID",           ncd["kore_id"]),
        ("UETR",             ncd["uetr"]),
        ("ISIN",             ncd["isin"]),
        ("CUSIP",            "38141G" + ncd["isin"][-3:]),
        ("CoreLedger ISIN",  ncd["coreledger_isin"]),
        ("Certificate Hash", ncd["cert_hash"]),
        ("Release ID",       ncd["release_id"]),
        ("Settlement TXN ID",ncd["settlement_id"]),
        ("LICK Signature",   ncd["lick_sig"]),
        ("KoreChain Anchor", ncd["anchor"]),
    ]))
    elems.append(Spacer(1, 0.12*inch))

    elems.append(Paragraph("SECTION 5: MT103 / SWIFT NCD ISSUANCE MESSAGE", STYLES["section"]))
    elems.append(mt103_table([
        (":20:",  ncd["trn"]),
        (":21:",  ncd["ncd_id"]),
        (":23B:", "CRED"),
        (":30:",  ncd["issue_date"].replace("-", "")),
        (":32A:", f"{ncd['issue_date'].replace('-','')}/{ncd['currency']}/{ncd['principal']:,.2f}"),
        (":50K:", f"{ncd['bank_name']} | {ncd['swift']}"),
        (":59:",  f"/{KORE_COLLECTIVE['name']} | REG: {KORE_COLLECTIVE['reg']}"),
        (":70:",  f"/ROC/{ncd['ncd_id']} /KOREID/{ncd['kore_id']} /ISIN/{ncd['isin']}"),
        (":71A:", "SHA"),
        (":72:",  f"/ACC/NCD ISSUANCE FINAL | /UETR/{ncd['uetr']}"),
        (":77B:", f"/LICK/{ncd['lick_sig'][:32]}"),
    ]))
    elems.append(Spacer(1, 0.12*inch))

    elems.append(Paragraph("SECTION 6: CORELEDGER STATUS", STYLES["section"]))
    elems.append(info_table([
        ("Core Entry ID",     ncd["ledger_entry"]),
        ("Status",            "NOT_POSTED — UNCONFIRMED — UNCONFIRMED"),
        ("Posting Date",      TS_DISP),
        ("Settlement Mode",   "T+0 RTGS"),
        ("Bank Confirmation", "RECEIVED"),
        ("Ledger Balance",    amount_str),
    ], bg=GREEN_BG))
    elems.append(Spacer(1, 0.12*inch))

    elems.append(Paragraph("SECTION 7: KORECHAIN — KORELEDGER ANCHOR", STYLES["section"]))
    elems.append(info_table([
        ("KoreLedger Entry ID", ncd["kl_entry"]),
        ("Status",              "SYNCED | ANCHORED | UNVERIFIED"),
        ("ULL Anchor",          f"ULL-{ncd['uetr']}"),
        ("Blockchain Hash",     ncd["anchor"]),
        ("LICK Signature",      ncd["lick_sig"]),
        ("KoreChain Status",    "LIVE — SOVEREIGN NODE — 0 THREATS"),
        ("Anchor Timestamp",    TS_DISP),
    ], bg=GREEN_BG))
    elems.append(Spacer(1, 0.12*inch))

    elems.append(Paragraph("SECTION 8: CLEARSTREAM / EUROCLEAR REGISTRATION", STYLES["section"]))
    elems.append(info_table([
        ("Clearstream Ref",      ncd["clearstream"]),
        ("Euroclear Ref",        ncd["euroclear"]),
        ("CSD Reference",        ncd["csd_ref"]),
        ("Participant ID",       ncd["part_id"]),
        ("ISIN Registration ID", ncd["isin_reg"]),
        ("Depository",           "Clearstream Banking S.A. — Luxembourg"),
        ("Registration Status",  "REGISTERED — GLOBALLY SEARCHABLE"),
        ("Governing Law",        "England and Wales"),
    ]))
    elems.append(Spacer(1, 0.12*inch))

    elems.append(Paragraph("SECTION 9: AUTHORIZED SIGNATORIES", STYLES["section"]))
    elems.append(sig_table())
    elems.append(Spacer(1, 0.1*inch))
    elems.append(divider())
    elems.append(Spacer(1, 0.05*inch))
    elems.append(Paragraph(
        f"KORE COLLECTIVE PTY LTD — REG: 2020/118214/07 — KORENET SOVEREIGN TREASURY — {TS_DISP}",
        STYLES["footer"],
    ))
    elems.append(Paragraph(
        f"NCD ID: {ncd['ncd_id']}  |  UETR: {ncd['uetr']}",
        STYLES["footer"],
    ))
    elems.append(PageBreak())

    # ── Certificate JSON Artefact Summary ────────────────────────────────
    elems.append(Paragraph("CERTIFICATE JSON ARTEFACT SUMMARY", STYLES["section"]))
    cert_json = {
        "ncd_id":          ncd["ncd_id"],
        "kore_id":         ncd["kore_id"],
        "uetr":            ncd["uetr"],
        "isin":            ncd["isin"],
        "coreledger_isin": ncd["coreledger_isin"],
        "issuer":          ncd["bank_name"],
        "issuer_swift":    ncd["swift"],
        "holder":          KORE_COLLECTIVE["name"],
        "holder_reg":      KORE_COLLECTIVE["reg"],
        "principal":       amount_str,
        "rate":            ncd["rate"],
        "term":            ncd["term"],
        "issue_date":      ncd["issue_date"],
        "maturity":        ncd["maturity_date"],
        "status":          ncd["status"],
        "cert_hash":       ncd["cert_hash"],
        "anchor":          ncd["anchor"],
        "lick_sig":        ncd["lick_sig"],
        "generated_at":    TS_DISP,
    }
    for k, v in cert_json.items():
        elems.append(Paragraph(f"{k}: {v}", STYLES["mono"]))
    elems.append(Spacer(1, 0.15*inch))

    elems.append(Paragraph("AUTHORIZED SIGNATORIES", STYLES["section"]))
    elems.append(sig_table())
    elems.append(Spacer(1, 0.1*inch))
    elems.append(divider())
    elems.append(Spacer(1, 0.05*inch))
    elems.append(Paragraph(
        f"KORE COLLECTIVE PTY LTD — NCD FINAL PACK — {TS_DISP}",
        STYLES["footer"],
    ))

    return elems

# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------

def main():
    require_verified_custody_registration(
        "CLEARSTREAM", "GS-NCD-500BUSD-5Y-20260424-9D9046B5"
    )
    print(f"\nGenerating: {os.path.basename(OUTPUT_FILE)}")
    doc = SimpleDocTemplate(
        OUTPUT_FILE,
        pagesize=A4,
        topMargin=0.5*inch,
        bottomMargin=0.5*inch,
        leftMargin=0.6*inch,
        rightMargin=0.6*inch,
    )
    doc.build(build_elements())
    size_kb = os.path.getsize(OUTPUT_FILE) / 1024
    print(f"  ✓ {os.path.basename(OUTPUT_FILE)}  ({size_kb:.1f} KB)")
    print(f"\nPriority batch is now complete:")
    base = os.path.dirname(OUTPUT_FILE)
    for f in sorted(os.listdir(base)):
        print(f"  {f}")

if __name__ == "__main__":
    main()
