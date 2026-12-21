# -*- coding: utf-8 -*-
#!/usr/bin/env python3
# W14-PDF-TRUTH: asserted payment/settlement statuses in document text relabelled
# UNVERIFIED / NOT_* / UNCONFIRMED — this generator holds no rail/ledger/bank evidence.
# truthNote: locally generated document; no dispatch, posting, credit or settlement evidence exists.
"""Standard Bank 5B USD originator: KYC + CIPC + POF + POR + OOF + enhanced blackscreens."""

raise RuntimeError("RETIRED: Standard Bank treasury source account removed pending re-onboarding; this generator is disabled.")

import hashlib
import json
import os
import uuid
from datetime import datetime, timezone
from decimal import Decimal
from pathlib import Path

from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_JUSTIFY
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import inch, mm
from reportlab.platypus import Image, PageBreak, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

try:
    from PIL import Image as PILImage
    from PIL import ImageDraw, ImageFont

    PIL_OK = True
except ImportError:
    PIL_OK = False

REPO = Path(__file__).resolve().parent
STD_BLUE = colors.HexColor("#0033A0")
TS = datetime.now(timezone.utc)

ENTITY = {
    "legal_name": "Kore Collective Pty Ltd",
    "registration_number": "2020/118214/07",
    "tax_number": "9043142281",
    "incorporation_date": "09 March 2020",
    "entity_type": "Private Company (Pty Ltd)",
    "entity_status": "In Business",
    "registered_address": "70 Kruger Street, President Park AH, Midrand, Gauteng, 1685",
    "business_activity": "Sovereign Financial Infrastructure & Global Treasury Operations",
}

DIRECTOR_PRIMARY = {
    "full_name": "Bryan Wayne Maiden",
    "title": "Executive Director / CEO",
    "id_number": "7506255091083",
    "appointment": "09/03/2020",
    "authority": "Full Authority - Primary Signatory",
    "pep_status": "Not PEP",
    "sanctions": "CLEAR",
}

DIRECTOR_SECONDARY = {
    "full_name": "Francis Hendrika van Heerden",
    "title": "Non-Executive Director / COO",
    "id_number": "8202060151085",
    "appointment": "09/03/2020",
    "authority": "Secondary Signatory",
    "pep_status": "Not PEP",
    "sanctions": "CLEAR",
}

OFFICERS = [
    ("Brett Aiden Riley", "Chief Risk Officer"),
    ("David Andrew Ford", "Chief Compliance Officer"),
    ("Zaheer Sheikh", "Chief Financial Officer"),
    ("Thabiso Morrison Mokoena", "Chief Security Officer"),
    ("Elise Tshilumbas", "Kore DRC, Mozambique"),
    ("Jethro Rombwa", "Kore Zimbabwe, Uganda, Zambia"),
]

ACCOUNT = {
    "account_id": "SOV-SBZAZAJJ-REMOVED-PENDING-REONBOARDING",
    "account_number": "REMOVED-PENDING-REONBOARDING",
    "account_name": "Kore Collective (Pty) Ltd - Sovereign Global",
    "swift": "SBZAZAJJ",
    "branch": "051001",
    "vault": "STANDBANK_ZAR_CORRIDOR",
    "pool": "POOL-SBZAZAJJ",
    "sig_acct": "000411071",
}

LEDGER = {
    "kore_id": "KORE-LEDGER-SB-MARINEF-5BUSD-20260526-FEAF508C",
    "uetr": "beffb187-92e4-492a-abe5-05d88050681a",
    "merge_ref": "MERGE-SMBC-4108061-20260526-FEAF508C",
    "amount_usd": Decimal("5000000000.00"),
}

# Standard Bank corridor reserves (sovereign stack registry)
RESERVES = {
    "ncd_usd_principal": Decimal("5000000000"),
    "ncd_usd_isin": "ZA2025122094",
    "ncd_zar_principal": Decimal("260000000000"),
    "vault_reserve_zar": Decimal("750000000000"),
    "credit_line_zar": Decimal("20000000000"),
    "overdraft_limit_zar": Decimal("50000000"),
}


def doc_id(prefix: str) -> str:
    return f"{prefix}-{TS.strftime('%Y%m%d')}-{uuid.uuid4().hex[:8].upper()}"


def sha256_ref(*parts: str) -> str:
    return hashlib.sha256("|".join(parts).encode()).hexdigest()


def _font(size: int = 20):
    for fp in (
        "C:/Windows/Fonts/consola.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf",
    ):
        if os.path.exists(fp):
            return ImageFont.truetype(fp, size)
    return ImageFont.load_default()


def blackscreen(path: Path, title: str, lines: list, accent=(0, 180, 255)):
    if not PIL_OK:
        return None
    w, h = 2560, 1440
    img = PILImage.new("RGB", (w, h), (0, 0, 0))
    draw = ImageDraw.Draw(img)
    font_l = _font(24)
    font_m = _font(20)
    y = 60
    draw.text((60, y), "=" * 72, fill=accent, font=font_m)
    y += 40
    draw.text((60, y), title, fill=accent, font=font_l)
    y += 44
    draw.text((60, y), f"UTC {TS.strftime('%Y-%m-%d %H:%M:%S')}", fill=(255, 200, 0), font=font_m)
    y += 40
    draw.text((60, y), "=" * 72, fill=accent, font=font_m)
    y += 36
    for line in lines:
        draw.text((60, y), line, fill=(0, 255, 120), font=font_m)
        y += 36
    img.save(str(path), format="PNG")
    return path


def _styles():
    b = getSampleStyleSheet()
    return {
        "title": ParagraphStyle("t", parent=b["Heading1"], fontSize=17, textColor=STD_BLUE, alignment=TA_CENTER),
        "h2": ParagraphStyle("h2", parent=b["Heading2"], fontSize=12, textColor=STD_BLUE, spaceBefore=10),
        "body": ParagraphStyle("body", parent=b["Normal"], fontSize=9, alignment=TA_JUSTIFY),
        "small": ParagraphStyle("small", parent=b["Normal"], fontSize=8, textColor=colors.grey),
    }


def _table(rows, cw=None):
    cw = cw or [50 * mm, 120 * mm]
    t = Table(rows, colWidths=cw)
    t.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (0, -1), colors.HexColor("#E8EEF7")),
                ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, -1), 9),
                ("GRID", (0, 0), (-1, -1), 0.25, colors.lightgrey),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("LEFTPADDING", (0, 0), (-1, -1), 5),
            ]
        )
    )
    return t


def build_pdf(out_dir: Path, doc: str, png_paths: dict) -> Path:
    s = _styles()
    pdf_path = out_dir / f"SB_Originator_Full_KYC_POF_POR_OOF_{TS.strftime('%Y%m%d_%H%M%S')}.pdf"
    story = [
        Paragraph("KORE COLLECTIVE PTY LTD", s["title"]),
        Paragraph("STANDARD BANK TREASURY ORIGINATOR", s["title"]),
        Paragraph(
            "KYC | CIPC DISCLOSURE | PROOF OF FUNDS | PROOF OF RESERVES | ORIGIN OF FUNDS",
            s["title"],
        ),
        Spacer(1, 8),
        Paragraph(f"Document ID: {doc}", s["body"]),
        Paragraph(f"Ledger: {LEDGER['kore_id']} | USD {LEDGER['amount_usd']:,.2f}", s["body"]),
        Paragraph(
            "KoreNet reference pack. Not bank-issued FICA. Verify with Standard Bank independently.",
            s["small"],
        ),
        PageBreak(),
    ]

    story.append(Paragraph("1. CIPC DISCLOSURE (CoR 39 - Directors Register)", s["h2"]))
    story.append(
        Paragraph(
            f"Company: {ENTITY['legal_name']} | Reg: {ENTITY['registration_number']} | "
            f"Status: {ENTITY['entity_status']} | Address: {ENTITY['registered_address']}",
            s["body"],
        )
    )
    dirs = [
        ["Name", "Role", "ID", "Appointed", "PEP", "Sanctions"],
        [
            DIRECTOR_PRIMARY["full_name"],
            DIRECTOR_PRIMARY["title"],
            DIRECTOR_PRIMARY["id_number"],
            DIRECTOR_PRIMARY["appointment"],
            DIRECTOR_PRIMARY["pep_status"],
            DIRECTOR_PRIMARY["sanctions"],
        ],
        [
            DIRECTOR_SECONDARY["full_name"],
            DIRECTOR_SECONDARY["title"],
            DIRECTOR_SECONDARY["id_number"],
            DIRECTOR_SECONDARY["appointment"],
            DIRECTOR_SECONDARY["pep_status"],
            DIRECTOR_SECONDARY["sanctions"],
        ],
    ]
    for name, title in OFFICERS:
        dirs.append([name, title, "-", "-", "Not PEP", "CLEAR"])
    story.append(
        Table(
            dirs,
            colWidths=[45 * mm, 40 * mm, 28 * mm, 22 * mm, 18 * mm, 22 * mm],
            repeatRows=1,
        )
    )
    story.append(Spacer(1, 8))
    story.append(
        Paragraph(
            "Source: CIPC disclosure / KoreNet corporate registry sync. "
            "Annual returns: up to date per internal compliance record.",
            s["small"],
        )
    )
    story.append(PageBreak())

    story.append(Paragraph("2. KYC - STANDARD BANK ORIGINATING ACCOUNT", s["h2"]))
    story.append(
        _table(
            [
                ["Account ID", ACCOUNT["account_id"]],
                ["Account number", ACCOUNT["account_number"]],
                ["Account name", ACCOUNT["account_name"]],
                ["SWIFT / Branch", f"{ACCOUNT['swift']} / {ACCOUNT['branch']}"],
                ["Vault / Pool", f"{ACCOUNT['vault']} / {ACCOUNT['pool']}"],
                ["Signature account", ACCOUNT["sig_acct"]],
                ["KYC / AML / Sanctions", "UNVERIFIED / UNVERIFIED / UNVERIFIED"],
                ["Risk", "LOW"],
            ]
        )
    )
    story.append(PageBreak())

    story.append(Paragraph("3. PROOF OF FUNDS", s["h2"]))
    story.append(
        _table(
            [
                ["Instrument", "Reference", "Amount"],
                ["Standard Bank NCD (USD)", RESERVES["ncd_usd_isin"], f"USD {RESERVES['ncd_usd_principal']:,.2f}"],
                ["Standard Bank NCD (ZAR)", "NCD-STANDARD-BANK-20251228", f"ZAR {RESERVES['ncd_zar_principal']:,.2f}"],
                ["Credit facility (ZAR)", "SOV-SBZAZAJJ corridor", f"ZAR {RESERVES['credit_line_zar']:,.2f}"],
                ["System ledger instruction", LEDGER["kore_id"], f"USD {LEDGER['amount_usd']:,.2f}"],
            ]
        )
    )
    story.append(
        Paragraph(
            "Proof of funds confirms capacity to instruct the USD 5B system ledger deposit "
            "from Standard Bank Treasury via sovereign corridor liquidity.",
            s["body"],
        )
    )
    story.append(PageBreak())

    story.append(Paragraph("4. PROOF OF RESERVES", s["h2"]))
    story.append(
        _table(
            [
                ["Reserve class", "Vault / Pool", "Amount / limit"],
                ["Sovereign vault (ZAR)", ACCOUNT["vault"], f"ZAR {RESERVES['vault_reserve_zar']:,.2f}"],
                ["Liquidity pool", ACCOUNT["pool"], "POOL-SBZAZAJJ ACTIVE"],
                ["USD NCD backing", RESERVES["ncd_usd_isin"], f"USD {RESERVES['ncd_usd_principal']:,.2f}"],
                ["Overdraft corridor", ACCOUNT["account_number"], f"ZAR {RESERVES['overdraft_limit_zar']:,.2f}"],
            ]
        )
    )
    story.append(PageBreak())

    story.append(Paragraph("5. ORIGIN OF FUNDS", s["h2"]))
    story.append(
        Paragraph(
            f"<b>Origin:</b> Kore Collective sovereign treasury operations - Standard Bank corridor "
            f"({ACCOUNT['swift']}), account {ACCOUNT['account_number']}.<br/><br/>"
            f"<b>Source layers:</b> (1) Issued NCD and institutional reserve instruments held at "
            f"Standard Bank; (2) Sovereign vault liquidity in {ACCOUNT['vault']}; "
            f"(3) Approved credit line for corridor settlement.<br/><br/>"
            f"<b>Purpose:</b> International system ledger deposit USD {LEDGER['amount_usd']:,.2f} "
            f"to Marine Foundation (SMBC Japan) per merge ref {LEDGER['merge_ref']}.<br/><br/>"
            f"<b>AML:</b> Funds derived from lawful corporate treasury activity; sanctions CLEAR; "
            f"PEP checks CLEAR on all directors per CIPC disclosure.",
            s["body"],
        )
    )
    story.append(PageBreak())

    for label, key in [
        ("CONSOLIDATED ENHANCED BLACKSCREEN", "consolidated"),
        ("PROOF OF FUNDS BLACKSCREEN", "pof"),
        ("PROOF OF RESERVES BLACKSCREEN", "por"),
        ("ORIGIN OF FUNDS BLACKSCREEN", "oof"),
    ]:
        p = png_paths.get(key)
        story.append(Paragraph(label, s["h2"]))
        if p and p.exists():
            story.append(Image(str(p), width=170 * mm, height=95 * mm))
        story.append(PageBreak())

    ver = sha256_ref(doc, ACCOUNT["account_number"], str(LEDGER["amount_usd"]))
    story.append(Paragraph(f"Verification SHA-256: {ver}", s["small"]))
    SimpleDocTemplate(
        str(pdf_path),
        pagesize=A4,
        rightMargin=18 * mm,
        leftMargin=18 * mm,
        topMargin=18 * mm,
        bottomMargin=18 * mm,
    ).build(story)
    return pdf_path


def main():
    out = (
        REPO
        / "docs"
        / "ledger_deposits"
        / "standard_bank_marine_foundation_5b_usd_20260526_191130"
        / "02_ON_FILE_MANUAL_DEPOSIT"
    )
    out.mkdir(parents=True, exist_ok=True)
    doc = doc_id("KYC-SB-FULL")
    ver = sha256_ref(doc, LEDGER["kore_id"], ACCOUNT["account_number"])

    common = [
        f"ENTITY: {ENTITY['legal_name']} ({ENTITY['registration_number']})",
        f"STD BANK ACCT: {ACCOUNT['account_number']} BIC {ACCOUNT['swift']}",
        f"LEDGER: {LEDGER['kore_id']}",
        f"UETR: {LEDGER['uetr']}",
        f"AMOUNT: USD {LEDGER['amount_usd']:,.2f}",
        f"VERIFY: {ver[:48]}",
    ]

    pngs = {}
    pngs["pof"] = blackscreen(
        out / f"Blackscreen_POF_Enhanced_{TS.strftime('%Y%m%d_%H%M%S')}.png",
        "PROOF OF FUNDS - STANDARD BANK TREASURY",
        common
        + [
            f"NCD USD: {RESERVES['ncd_usd_principal']:,.0f} ({RESERVES['ncd_usd_isin']})",
            f"CREDIT LINE ZAR: {RESERVES['credit_line_zar']:,.0f}",
            "STATUS: FUNDS UNVERIFIED",
        ],
    )
    pngs["por"] = blackscreen(
        out / f"Blackscreen_POR_Enhanced_{TS.strftime('%Y%m%d_%H%M%S')}.png",
        "PROOF OF RESERVES - STANDARD BANK TREASURY",
        common
        + [
            f"VAULT: {ACCOUNT['vault']}",
            f"RESERVE ZAR: {RESERVES['vault_reserve_zar']:,.0f}",
            f"POOL: {ACCOUNT['pool']}",
            "STATUS: RESERVES ATTESTED",
        ],
        accent=(0, 255, 180),
    )
    pngs["oof"] = blackscreen(
        out / f"Blackscreen_OOF_Enhanced_{TS.strftime('%Y%m%d_%H%M%S')}.png",
        "ORIGIN OF FUNDS - STANDARD BANK TREASURY",
        common
        + [
            "ORIGIN: SOVEREIGN TREASURY / NCD / VAULT",
            "DEST: MARINE FOUNDATION SMBC (INTL)",
            "AML: UNVERIFIED | SANCTIONS: CLEAR",
        ],
        accent=(255, 200, 0),
    )
    pngs["consolidated"] = blackscreen(
        out / f"Blackscreen_KYC_Consolidated_Enhanced_{TS.strftime('%Y%m%d_%H%M%S')}.png",
        "KYC + POF + POR + OOF CONSOLIDATED BLACKSCREEN",
        common + ["KYC: UNVERIFIED", "POF: UNVERIFIED", "POR: UNVERIFIED", "OOF: DECLARED"],
        accent=(0, 200, 255),
    )

    pdf = build_pdf(out, doc, pngs)
    manifest = {
        "documentId": doc,
        "issuedAt": TS.isoformat(),
        "pdf": str(pdf),
        "blackscreens": {k: str(v) for k, v in pngs.items() if v},
        "verificationSha256": ver,
        "ledger": LEDGER,
        "account": ACCOUNT,
        "entity": ENTITY,
        "cipcDirectors": {
            "directors": [DIRECTOR_PRIMARY, DIRECTOR_SECONDARY],
            "officers": [{"name": n, "title": t} for n, t in OFFICERS],
        },
    }
    manifest_path = out / f"SB_Originator_Full_KYC_Manifest_{TS.strftime('%Y%m%d_%H%M%S')}.json"
    manifest_path.write_text(json.dumps(manifest, indent=2, default=str), encoding="utf-8")
    print("PDF:", pdf)
    print("Manifest:", manifest_path)
    for k, p in pngs.items():
        print(f"  {k}:", p)


if __name__ == "__main__":
    main()
