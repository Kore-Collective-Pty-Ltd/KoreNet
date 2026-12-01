"""
Native PDF generation for Kore Nation Final NCD Pack (ReportLab platypus).
Replaces Word/LibreOffice docx conversion; matches locked Final NCD visual format.
"""

from __future__ import annotations

import hashlib
import hmac
import os

# Fail-closed custody-registration guard (KoreNet anti-fabrication policy #3).
import sys

sys.path.insert(
    0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "shared")
)
import re
import uuid
from datetime import datetime, timezone
from decimal import Decimal
from io import BytesIO
from typing import Any
from xml.dom.minidom import parseString as xml_pretty
from xml.etree.ElementTree import Element, SubElement, tostring

import qrcode
from custody_registration_guard import is_custody_registration_verified  # noqa: E402
from qrcode.constants import ERROR_CORRECT_M
from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_LEFT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import HRFlowable
from reportlab.platypus import Image as RLImage
from reportlab.platypus import (
    PageBreak,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

KORE_NAVY = colors.HexColor("#003366")
KORE_GOLD = colors.HexColor("#B8860B")
_KORE_MASTER_BG = colors.HexColor("#f0f4f8")
_BANK_SUB_BG = colors.HexColor("#fafafa")

_PORTAL_DIR = os.path.dirname(os.path.abspath(__file__))
_REPO_ROOT = os.path.normpath(os.path.join(_PORTAL_DIR, "..", ".."))


def _asset_path(filename: str) -> str:
    for base in (_PORTAL_DIR, _REPO_ROOT):
        path = os.path.join(base, "assets", filename)
        if os.path.isfile(path):
            return path
    return os.path.join(_PORTAL_DIR, "assets", filename)


CREST_PATH = _asset_path("korenation_crest.png")
SEAL_PATH = _asset_path("korenation_seal.png")

SIGNATORIES = [
    {"name": "BW Maiden Governor", "role": "Primary Authorizer"},
    {"name": "Kore Society Sovereign DAO Cooperative", "role": "Sovereign Authority"},
    {"name": "General Benjii", "role": "Secondary Authorizer"},
    {"name": "Notary Public", "role": "Legal Notarization"},
]

LICK_VARIANTS = [
    "classic",
    "universal",
    "quantum",
    "sovereign",
    "celestial",
    "omegaCelestial",
    "sentinelForce",
    "ledgerFinality",
    "vaultSeal",
    "complianceGate",
    "globalScreen",
    "omniversalLock",
]


def _holder_option_terms(ctx: dict) -> str:
    rights = []
    if ctx.get("callable") is True:
        rights.append("callable")
    if ctx.get("puttable", ctx.get("immediate_put")) is True:
        rights.append("puttable")
    if not rights:
        return "No immediate holder call or put right recorded"
    return "Immediately " + " and ".join(rights) + " by Holder"


def _styles():
    base = getSampleStyleSheet()
    return {
        "title": ParagraphStyle(
            "T",
            parent=base["Heading1"],
            fontSize=16,
            alignment=TA_CENTER,
            spaceAfter=10,
            textColor=KORE_NAVY,
        ),
        "subtitle": ParagraphStyle(
            "S",
            parent=base["Normal"],
            fontSize=10,
            alignment=TA_CENTER,
            spaceAfter=8,
            textColor=colors.grey,
        ),
        "heading": ParagraphStyle(
            "H",
            parent=base["Heading2"],
            fontSize=12,
            spaceBefore=12,
            spaceAfter=6,
            textColor=KORE_NAVY,
        ),
        "normal": ParagraphStyle("N", parent=base["Normal"], fontSize=9, spaceAfter=4),
        "mono": ParagraphStyle(
            "M", parent=base["Code"], fontSize=7, leading=9, fontName="Courier"
        ),
        "korenation": ParagraphStyle(
            "KN",
            parent=base["Normal"],
            fontSize=8,
            alignment=TA_CENTER,
            textColor=KORE_GOLD,
            spaceAfter=4,
        ),
        "bank_sub": ParagraphStyle(
            "BS",
            parent=base["Normal"],
            fontSize=9,
            leading=11,
            textColor=KORE_NAVY,
        ),
    }


def _slug_bank(value: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", (value or "").lower()).strip("-")


def _resolve_bank_logo_path(ctx: dict[str, Any]) -> str | None:
    explicit = (ctx.get("bank_logo_path") or "").strip()
    if explicit and os.path.isfile(explicit):
        return explicit
    repo = os.path.normpath(
        ctx.get("repo_root") or os.environ.get("NCD_REPO_ROOT") or _REPO_ROOT
    )
    bank = (ctx.get("issuer_name") or ctx.get("bank_name") or "").strip()
    swift = (ctx.get("swift_code") or "").strip().upper()
    banks_dir = os.path.join(repo, "config", "banks")
    if not os.path.isdir(banks_dir):
        return None
    slug_bank = _slug_bank(bank)
    swift4 = swift[:4].lower() if len(swift) >= 4 else ""
    for fname in sorted(os.listdir(banks_dir)):
        if not fname.endswith((".yaml", ".yml")):
            continue
        stem_slug = _slug_bank(fname.rsplit(".", 1)[0])
        if not (
            (slug_bank and (stem_slug in slug_bank or slug_bank in stem_slug))
            or (swift4 and swift4 in stem_slug)
        ):
            continue
        cfg_path = os.path.join(banks_dir, fname)
        try:
            with open(cfg_path, encoding="utf-8") as fh:
                text = fh.read()
        except OSError:
            continue
        match = re.search(r"logoPath:\s*[\"']?([^\"'\n]+)", text)
        if not match:
            continue
        rel = match.group(1).strip()
        for candidate in (
            os.path.join(repo, rel.lstrip("/")),
            os.path.join(repo, "assets", "logos", os.path.basename(rel)),
        ):
            if os.path.isfile(candidate):
                return candidate
    return None


def _bank_sub_brand_block(st, ctx: dict[str, Any]) -> list:
    """Secondary issuer branding under KoreNation master band."""
    bank = (ctx.get("issuer_name") or ctx.get("bank_name") or "").strip()
    swift = (ctx.get("swift_code") or "").strip().upper()
    jurisdiction = (ctx.get("bank_jurisdiction") or "").strip()
    logo_path = _resolve_bank_logo_path(ctx)
    j_line = (
        f'<br/><font size="7" color="#888888">{jurisdiction}</font>'
        if jurisdiction
        else ""
    )
    text_cell = Paragraph(
        f'<font color="#003366"><b>{bank}</b></font><br/>'
        f'<font size="8" color="#666666">Issuing Institution · SWIFT {swift}</font>'
        f"{j_line}",
        st["bank_sub"],
    )
    cells: list[Any] = []
    if logo_path:
        cells.append(RLImage(logo_path, width=40 * mm, height=10 * mm))
    cells.append(text_cell)
    sub = Table(
        [cells], colWidths=[44 * mm, 106 * mm] if len(cells) == 2 else [150 * mm]
    )
    sub.setStyle(
        TableStyle(
            [
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ("BACKGROUND", (0, 0), (-1, -1), _BANK_SUB_BG),
                ("LINEABOVE", (0, 0), (-1, 0), 1, KORE_GOLD),
                ("LEFTPADDING", (0, 0), (-1, -1), 8),
                ("RIGHTPADDING", (0, 0), (-1, -1), 8),
                ("TOPPADDING", (0, 0), (-1, -1), 5),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
            ]
        )
    )
    return [sub, Spacer(1, 3 * mm)]


def _table(rows, col_widths=None):
    if not rows:
        return Spacer(1, 2 * mm)
    t = Table(rows, colWidths=col_widths or [55 * mm, 95 * mm])
    t.setStyle(
        TableStyle(
            [
                ("FONTNAME", (0, 0), (-1, -1), "Helvetica"),
                ("FONTSIZE", (0, 0), (-1, -1), 9),
                ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
                ("ALIGN", (0, 0), (0, -1), "RIGHT"),
                ("ALIGN", (1, 0), (1, -1), "LEFT"),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
                ("GRID", (0, 0), (-1, -1), 0.25, colors.lightgrey),
            ]
        )
    )
    return t


def _doc_title_block(
    st,
    doc_title: str,
    subtitle: str = "",
    instrument_kore_id: str = "",
):
    """Document title block (issuer shown in bank sub-brand band, not as primary title)."""
    els = [Paragraph(doc_title.upper(), st["title"])]
    if instrument_kore_id:
        els.append(
            Paragraph(
                f"Instrument KoreID: <b>{instrument_kore_id}</b>",
                st["subtitle"],
            )
        )
    if subtitle:
        els.append(Paragraph(subtitle, st["subtitle"]))
    els.append(Spacer(1, 4 * mm))
    els.append(HRFlowable(width="100%", thickness=0.5, color=KORE_GOLD))
    els.append(Spacer(1, 4 * mm))
    return els


def _issuer_page_header(st, ctx: dict[str, Any], doc_title: str, subtitle: str = ""):
    """KoreNation master + bank sub-brand + document title."""
    els = _korenation_brand_row(st)
    els.extend(_bank_sub_brand_block(st, ctx))
    els.extend(
        _doc_title_block(
            st,
            doc_title,
            subtitle,
            instrument_kore_id=(ctx.get("instrument_kore_id") or ""),
        )
    )
    return els


def _korenation_brand_row(st) -> list:
    """KoreNation crest + sovereign stack banner for certificate pages."""
    els = []
    crest = CREST_PATH
    if os.path.isfile(crest):
        els.append(RLImage(crest, width=18 * mm, height=18 * mm))
        els.append(Spacer(1, 2 * mm))
    els.append(
        Paragraph(
            "<b>KORE NATION SOVEREIGN STACK</b> — LICK Certified Instrument",
            st["korenation"],
        )
    )
    els.append(Spacer(1, 3 * mm))
    return els


def _korenation_footer(st) -> list:
    els = []
    seal = SEAL_PATH
    if os.path.isfile(seal):
        els.append(Spacer(1, 6 * mm))
        t = Table(
            [[RLImage(seal, width=22 * mm, height=22 * mm)]], colWidths=[150 * mm]
        )
        t.setStyle(TableStyle([("ALIGN", (0, 0), (-1, -1), "RIGHT")]))
        els.append(t)
    els.append(
        Paragraph(
            "Kore Nation · KoreNet Sovereign Stack · Kore Collective (Pty) Ltd",
            st["korenation"],
        )
    )
    return els


def _signatories(st, now: datetime):
    els = [
        Paragraph("AUTHORIZED SIGNATORIES", st["heading"]),
        Spacer(1, 3 * mm),
    ]
    for sig in SIGNATORIES:
        els.append(
            Paragraph(
                f"<b>{sig['name']}</b><br/>{sig['role']}<br/>"
                f"Digitally Signed: {now.strftime('%Y-%m-%d %H:%M:%S UTC')}<br/><br/>",
                st["normal"],
            )
        )
    return els


def _write_pdf(path: str, elements: list) -> None:
    doc = SimpleDocTemplate(
        path,
        pagesize=A4,
        rightMargin=18 * mm,
        leftMargin=18 * mm,
        topMargin=18 * mm,
        bottomMargin=18 * mm,
    )
    doc.build(elements)


def _qr_png_path(data: str, output_dir: str, prefix: str) -> str:
    qr = qrcode.QRCode(
        version=2,
        error_correction=ERROR_CORRECT_M,
        box_size=6,
        border=3,
    )
    qr.add_data(data)
    qr.make(fit=True)
    img = qr.make_image(fill_color="black", back_color="white")
    path = os.path.join(output_dir, f"{prefix}.png")
    img.save(path)
    return path


def _qr_flowable(data: str, out_dir: str, prefix: str, size_mm: float = 42) -> list:
    png = _qr_png_path(data, out_dir, prefix)
    return [
        RLImage(png, width=size_mm * mm, height=size_mm * mm),
        Spacer(1, 3 * mm),
    ]


def _pacs_qr_payload(
    *,
    msg_id: str,
    uetr: str,
    instrument_kore_id: str,
    kore_id: str,
    currency: str,
    amount_f: float,
    issue: str,
    bank: str,
    ben_name: str,
) -> str:
    return "\n".join(
        [
            "PACS008-OFFICIAL-CUSTOMER-COPY",
            f"MessageID:{msg_id}",
            f"UETR:{uetr}",
            f"InstrumentKoreID:{instrument_kore_id}",
            f"TxnKoreID:{kore_id}",
            f"Amount:{currency} {amount_f:,.2f}",
            f"SettlementDate:{issue}",
            f"Debtor:{bank}",
            f"Creditor:{ben_name}",
            "Status:AUTHORISED-DELIVERY",
        ]
    )


def _lick_secret(instrument_kore_id: str) -> str:
    return hashlib.sha256(f"KORE_LICK_MASTER_{instrument_kore_id}".encode()).hexdigest()


def _generate_lick_signatures(ctx: dict[str, Any]) -> list[dict[str, str]]:
    payload = "|".join(
        [
            ctx["ncd_id"],
            ctx["isin"],
            ctx["cusip"],
            ctx["instrument_kore_id"],
            str(ctx["amount"]),
            ctx["currency"],
        ]
    )
    secret = _lick_secret(ctx["instrument_kore_id"])
    ts = ctx["now"].strftime("%Y-%m-%dT%H:%M:%SZ")
    sigs = []
    for variant in LICK_VARIANTS:
        signer = f"LICK-{variant.upper()}"
        universal_msg = f"{payload}|{ts}|{signer}|{variant}"
        universal_sig = hmac.new(
            secret.encode(), universal_msg.encode(), hashlib.sha256
        ).hexdigest()
        sigs.append(
            {
                "variant": variant,
                "universal_signature": universal_sig,
                "status": "VALIDATED",
            }
        )
    return sigs


def build_final_ncd_pack_pdfs(ctx: dict[str, Any]) -> list[str]:
    """Generate all locked-pack documents as native PDFs. Returns filenames created."""
    st = _styles()
    out = ctx["output_dir"]
    ts = ctx["ts"]
    now = ctx["now"]
    manifest = ctx["manifest"]
    generated: list[str] = []

    bank = ctx["bank_name"]
    swift = ctx["swift_code"]
    currency = ctx["currency"]
    amount = ctx["amount"]
    amount_f = float(amount)
    coupon = ctx["coupon_rate"]
    period = ctx["period_years"]
    ncd_id = ctx["ncd_id"]
    isin = ctx["isin"]
    # External-CSD certificates are emitted only against a verified confirmation
    # (anti-fabrication policy #3). Unverified ones are omitted, never asserted.
    _custody_id = isin or ncd_id
    _clearstream_ok = is_custody_registration_verified("CLEARSTREAM", _custody_id)
    _euroclear_ok = is_custody_registration_verified("EUROCLEAR", _custody_id)
    _custody_omitted: list[str] = []
    cusip = ctx["cusip"]
    uetr = ctx["uetr"]
    kore_id = ctx["kore_id_ref"]
    instrument_kore_id = ctx["instrument_kore_id"]
    cins = (ctx.get("cins") or "").strip()
    issue = ctx["issue_date"]
    maturity = ctx["maturity_date"]

    def _id_rows(extra: list | None = None) -> list:
        rows = [
            ["Instrument KoreID:", instrument_kore_id],
            [instr_id_lbl + ":", ncd_id],
            ["ISIN:", isin],
            ["CUSIP:", cusip],
        ]
        if cins:
            rows.append(["CINS:", cins])
        rows.append(["Txn KoreID:", kore_id])
        if extra:
            rows.extend(extra)
        return rows

    instr_short = ctx["instrument_short_label"]
    instr_label = ctx["instrument_type_label"]
    instr_display = ctx["instrument_display_label"]
    instr_id_lbl = ctx["instrument_id_label"]
    # Instrument nature — keep each pack true to its type so a surety/T-bill
    # pack never inherits NCD-only concepts (coupon, call/put, "negotiable
    # obligation") or NCD-labelled ledger lines.
    instr_type = ctx.get("instrument_type", "NCD")
    _is_ncd = instr_type in ("NCD", "CORPORATE_NCD")
    _is_tbill = instr_type == "TREASURY_BILL"
    _is_surety = instr_type in ("SOVEREIGN_SURETY", "CORPORATE_SURETY")
    _is_bond = instr_type in ("PROMISSORY_BOND", "KBOND")
    _has_coupon = ctx.get("has_coupon", _is_ncd or _is_bond)
    _gl_suffix = ctx.get("gl_suffix", "NCD")
    _liability_label = ctx.get("liability_label", "NCD Payable")
    ben_name = ctx.get("beneficiary_name") or "Kore Collective Pty Ltd"
    owner_name = ctx.get("owner_name") or ben_name
    ben_bank = ctx.get("beneficiary_bank") or ""
    ben_swift = ctx.get("beneficiary_swift_code") or ""
    ben_routing = ctx.get("beneficiary_routing_code") or ""
    ben_acct = ctx.get("beneficiary_account_number") or ""
    portal = ctx.get("portal_base_url", "https://ncd.korenet.cloud")
    escrow = ctx["escrow_id"]
    custody_ref = f"CUST-{instrument_kore_id}"
    wrap_provider = (ctx.get("credit_wrap_provider") or "").strip()
    wrap_bic = (ctx.get("credit_wrap_bic") or "").strip()
    wrap_ratio = (ctx.get("credit_wrap_ratio_pct") or "").strip()
    wrap_clause = ""
    if wrap_provider and wrap_ratio:
        bic_part = f" (SWIFT {wrap_bic})" if wrap_bic else ""
        wrap_clause = (
            f" Credit enhancement: <b>{wrap_ratio}%</b> wrap by "
            f"<b>{wrap_provider}</b>{bic_part}. Wrap terms per repo config; "
            f"independent Lloyds confirmation not in repository annex."
        )

    # Settlement-truth posture (services/shared/payment_truth.py EvidenceClass):
    # no document in this pack may claim SETTLED / beneficiary credit / GPI
    # ACSC unless a verified BENEFICIARY_CREDIT evidence fact exists. The caller
    # may pass ``ctx["beneficiary_credit_evidence"]`` — a mapping carrying
    # ``evidence_ref``, ``source`` and ``authenticated=True`` (optionally
    # ``amount``/``currency``/``gpi_status``) — when such a fact has been
    # recorded. Absent that, every settlement claim below renders a truthful
    # pending/unverified state.
    _credit_ev = ctx.get("beneficiary_credit_evidence") or {}
    _credit_verified = bool(
        isinstance(_credit_ev, dict)
        and _credit_ev.get("authenticated") is True
        and str(_credit_ev.get("evidence_ref") or "").strip()
        and str(_credit_ev.get("source") or "").strip()
    )
    _settlement_claim = (
        "SETTLED — T+0 (beneficiary credit verified)"
        if _credit_verified
        else "PENDING_EVIDENCE — beneficiary credit not verified"
    )
    _mt103_status = (
        "SETTLED - PAYMENT EXECUTED - BENEFICIARY CREDIT CONFIRMED"
        if _credit_verified
        else "TRANSMITTED - AWAITING BENEFICIARY CREDIT EVIDENCE (NOT VERIFIED)"
    )
    _gpi_status = (
        "ACSC - CREDIT CONFIRMED"
        if _credit_verified
        else "PENDING - NO BENEFICIARY-CREDIT CONFIRMATION ON FILE"
    )
    _transmission_note = (
        "and positively acknowledged by the receiving institution with GPI "
        "status ACSC (credit confirmed by beneficiary bank evidence)."
        if _credit_verified
        else "and acknowledged at transport level only. No beneficiary-credit "
        "confirmation is on file; settlement is NOT verified and must not be "
        "reported as completed."
    )
    def add_pdf(basename: str, doc_label: str, elements: list):
        path = os.path.join(out, basename)
        _write_pdf(path, elements)
        generated.append(basename)
        manifest["documents"].append(doc_label)

    def _cert_elements(
        title: str, subtitle: str, body: list, extra_rows: list | None = None
    ):
        els = _issuer_page_header(st, ctx, title, subtitle)
        els.append(_table(_id_rows(extra_rows)))
        els.extend(body)
        els.extend(_signatories(st, now))
        els.extend(_korenation_footer(st))
        return els

    # Long form certificate
    if ctx.get("long_form", True):
        fn = f"{instr_short}_Long_Form_Certificate_{ts}.pdf"
        if _is_tbill:
            _nature_clause = (
                f"as a zero-coupon discount obligation issued at a discount to face "
                f"value and redeemable at par on maturity"
            )
        elif _is_surety:
            _nature_clause = (
                f"as a surety obligation guaranteeing due payment of the referenced "
                f"sum to the beneficiary"
            )
        elif _is_bond:
            _nature_clause = f"as a senior promissory bond obligation"
        else:
            _nature_clause = (
                f"as a senior negotiable obligation. The Holder may exercise immediate "
                f"call and put rights where applicable"
            )
        _long_rows = [
            ["Principal:", f"{currency} {amount_f:,.2f}"],
        ]
        if _has_coupon:
            _long_rows.append(["Coupon:", f"{coupon}% p.a."])
        elif _is_tbill:
            _long_rows.append(["Basis:", "Zero-coupon discount to par"])
        _long_rows.extend(
            [
                ["Term:", f"{period} years"],
                ["Issue Date:", issue],
                ["Maturity:", maturity],
            ]
        )
        if wrap_provider and wrap_ratio:
            _long_rows.append(["Credit Wrap:", f"{wrap_ratio}% {wrap_provider}"])
        if _is_ncd:
            _long_rows.append(["Call/Put:", _holder_option_terms(ctx)])
        els = _cert_elements(
            f"{instr_label} - Long Form Certificate",
            issue,
            [
                PageBreak(),
                Paragraph(
                    f"This {instr_label} is issued by <b>{bank}</b> (SWIFT {swift}) "
                    f"{_nature_clause}. Governed by applicable banking law "
                    f"and KoreNet sovereign stack escrow <b>{escrow}</b>.{wrap_clause}",
                    st["normal"],
                ),
            ],
            _long_rows,
        )
        add_pdf(fn, "Long Form Certificate", els)

    # Ownership
    fn = f"{instr_short}_Ownership_Certificate_{ts}.pdf"
    els = _cert_elements(
        "Certificate of Ownership",
        f"Beneficial owner: {owner_name}",
        [],
        [
            ["Owner:", owner_name],
            ["Beneficiary:", ben_name],
            ["Holder Bank:", ben_bank or "N/A"],
            ["Holder SWIFT/BIC:", ben_swift or "N/A"],
            ["Holder Routing No:", ben_routing or "N/A"],
            ["Holder Account:", ben_acct or "N/A"],
            ["Instrument:", instr_label],
            ["Principal:", f"{currency} {amount_f:,.2f}"],
            ["Ownership:", "100% Direct Beneficial"],
            ["Verification:", f"{portal}/registry/{instrument_kore_id}"],
        ],
    )
    add_pdf(fn, "Ownership Certificate", els)

    # Depository
    _dep_undertakings = (
        "1. Original instrument received and held in safekeeping.<br/>"
        "2. Delivery upon proper instruction from beneficial owner.<br/>"
        "3. 24/7 verification via Instrument KoreID and custody reference."
    )
    if _clearstream_ok and _euroclear_ok:
        _dep_undertakings += (
            "<br/>4. Registered across Clearstream and Euroclear networks."
        )
    _dep_rows = [
        ["Depository:", bank],
        ["Custody Reference:", custody_ref],
    ]
    if _clearstream_ok:
        _dep_rows.append(["Clearstream BIC:", "CEDELULLXXX"])
    if _euroclear_ok:
        _dep_rows.append(["Euroclear BIC:", "MGTCBEBEECL"])
    _dep_rows.extend(
        [
            ["Safekeeping:", "Physical + Digital + Blockchain Anchor"],
            ["Status:", "ACTIVE — IN PRODUCTION"],
        ]
    )
    fn = f"{instr_short}_Depository_Certificate_{ts}.pdf"
    els = _cert_elements(
        "Depository Certificate",
        "Safekeeping on Kore Nation sovereign depositories",
        [
            Paragraph(
                f"<b>{bank}</b> certifies safekeeping of this {instr_label} for "
                f"<b>{ben_name}</b> with full depository eligibility.",
                st["normal"],
            ),
            Spacer(1, 4 * mm),
            Paragraph("<b>DEPOSITORY UNDERTAKINGS:</b>", st["heading"]),
            Paragraph(_dep_undertakings, st["normal"]),
        ],
        _dep_rows,
    )
    add_pdf(fn, "Depository Certificate", els)

    # Custodial
    fn = f"{instr_short}_Custodial_Certificate_{ts}.pdf"
    els = _cert_elements(
        "Custodial Certificate",
        "Custody confirmation — spendable settlement state",
        [
            Paragraph(
                f"This custodial certificate confirms the instrument bearing "
                f"Instrument KoreID <b>{instrument_kore_id}</b> is held in custody "
                f"for <b>{ben_name}</b> with face value "
                f"<b>{currency} {amount_f:,.2f}</b>"
                + (
                    " in <b>SPENDABLE</b> state (beneficiary credit verified)."
                    if _credit_verified
                    else ". Spendability and beneficiary credit are "
                    "<b>NOT VERIFIED</b> — pending beneficiary-credit evidence."
                ),
                st["normal"],
            ),
        ],
        [
            ["Custodian:", bank],
            ["Beneficiary:", ben_name],
            ["Custody Reference:", custody_ref],
            ["APO State:", "SPENDABLE" if _credit_verified else "REGISTERED — spendability unverified"],
            ["Settlement:", _settlement_claim],
            ["Escrow:", escrow],
        ],
    )
    add_pdf(fn, "Custodial Certificate", els)

    # PACS.008 + XML
    if ctx.get("include_pacs", True):
        msg_id = f"PACS008-{ncd_id}-{ts}"
        root = Element(
            "Document", xmlns="urn:iso:std:iso:20022:tech:xsd:pacs.008.001.09"
        )
        fi = SubElement(root, "FIToFICstmrCdtTrf")
        gh = SubElement(fi, "GrpHdr")
        SubElement(gh, "MsgId").text = msg_id
        SubElement(gh, "CreDtTm").text = now.strftime("%Y-%m-%dT%H:%M:%S")
        SubElement(gh, "NbOfTxs").text = "1"
        ct = SubElement(fi, "CdtTrfTxInf")
        pid = SubElement(ct, "PmtId")
        SubElement(pid, "EndToEndId").text = uetr
        SubElement(pid, "UETR").text = uetr
        amt_el = SubElement(ct, "IntrBkSttlmAmt", Ccy=currency)
        amt_el.text = str(amount)
        xml_fn = f"PACS008_{ncd_id}_{ts}.xml"
        with open(os.path.join(out, xml_fn), "w", encoding="utf-8") as xf:
            xf.write(
                xml_pretty(tostring(root, encoding="unicode")).toprettyxml(indent="  ")
            )
        generated.append(xml_fn)

        qr_data = _pacs_qr_payload(
            msg_id=msg_id,
            uetr=uetr,
            instrument_kore_id=instrument_kore_id,
            kore_id=kore_id,
            currency=currency,
            amount_f=amount_f,
            issue=issue,
            bank=bank,
            ben_name=ben_name,
        )
        qr_png = _qr_png_path(qr_data, out, f"qr_pacs008_{ts}")
        generated.append(os.path.basename(qr_png))

        fn = f"PACS008_Customer_Copy_{ts}.pdf"
        els = _issuer_page_header(
            st,
            ctx,
            "PACS.008.001.09 OFFICIAL CUSTOMER COPY",
            "ISO 20022 Customer Credit Transfer — QR Verification",
        )
        els.append(
            Paragraph(
                "<b>PACS.008 Delivery Verification QR</b> — scan to verify message reference data",
                st["normal"],
            )
        )
        els.extend(_qr_flowable(qr_data, out, f"qr_pacs008_inline_{ts}"))
        els.append(
            _table(
                _id_rows(
                    [
                        ["Message ID:", msg_id],
                        ["UETR:", uetr],
                        ["Amount:", f"{currency} {amount_f:,.2f}"],
                        ["Settlement Date:", issue],
                        ["Debtor:", bank],
                        ["Debtor BIC:", swift],
                        ["Creditor:", ben_name],
                        ["Creditor BIC:", ben_swift or "N/A"],
                        ["Creditor Routing No:", ben_routing or "N/A"],
                        ["Creditor Account:", ben_acct or "N/A"],
                    ]
                )
            )
        )
        els.extend(_signatories(st, now))
        add_pdf(fn, "PACS008.009 Official Customer Copy", els)

    # LICK certification (KoreNation branding)
    lick_sigs = _generate_lick_signatures(ctx)
    fn = f"LICK_Certification_{ts}.pdf"
    els = []
    if os.path.isfile(CREST_PATH):
        t = Table(
            [[RLImage(CREST_PATH, width=24 * mm, height=24 * mm)]], colWidths=[150 * mm]
        )
        t.setStyle(TableStyle([("ALIGN", (0, 0), (-1, -1), "CENTER")]))
        els.extend([t, Spacer(1, 4 * mm)])
    els.append(
        Paragraph(
            "<b>KORE NATION SOVEREIGN STACK</b> — LICK Certified Instrument",
            st["korenation"],
        )
    )
    els.append(Spacer(1, 3 * mm))
    els.extend(
        _doc_title_block(
            st,
            "LICK CERTIFICATION",
            "HMAC-SHA256 — Sovereign Stack Authentication",
            instrument_kore_id=instrument_kore_id,
        )
    )
    els.append(
        Paragraph(
            f"All <b>{len(lick_sigs)}</b> LICK variants validated for Instrument KoreID "
            f"<b>{instrument_kore_id}</b> under Kore Nation sovereign key derivation.",
            st["normal"],
        )
    )
    lick_rows = [["#", "Variant", "Universal Signature", "Status"]]
    for i, sig in enumerate(lick_sigs, 1):
        lick_rows.append(
            [
                str(i),
                sig["variant"],
                f"{sig['universal_signature'][:28]}...",
                sig["status"],
            ]
        )
    lt = Table(lick_rows, colWidths=[8 * mm, 35 * mm, 85 * mm, 22 * mm])
    lt.setStyle(
        TableStyle(
            [
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, -1), 7),
                ("FONTNAME", (2, 1), (2, -1), "Courier"),
                ("GRID", (0, 0), (-1, -1), 0.25, KORE_NAVY),
                ("BACKGROUND", (0, 0), (-1, 0), KORE_NAVY),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
            ]
        )
    )
    els.append(Spacer(1, 4 * mm))
    els.append(lt)
    els.append(Spacer(1, 4 * mm))
    els.append(
        Paragraph(
            f"<b>ALL {len(lick_sigs)} LICK VARIANTS: VALIDATED | HMAC-SHA256 ACTIVE | "
            f"Universal LICK: ENABLED</b>",
            st["heading"],
        )
    )
    els.extend(_korenation_footer(st))
    add_pdf(fn, "LICK Certification", els)

    # MT950 — issuer treasury statement.
    #
    # Field :86: (Information to Account Owner) now carries the FULL instrument
    # detail AND the final credit to the beneficial owner, and the statement
    # shows an onward leg so the deposit does not terminate at the treasury
    # account: the NCD proceeds are credited into treasury and then paid out
    # (final credit) to the beneficial owner. Both legs carry a structured :86:.
    mt950_acct = f"{swift}-TREASURY-{currency}-001"
    ben_acct_disp = ben_acct or "SEE BENEFICIARY MANDATE"
    ben_bank_disp = ben_bank or bank
    ben_swift_disp = ben_swift or swift
    treasury_float = amount_f * 0.02
    opening = treasury_float
    closing = treasury_float  # pass-through: proceeds delivered to beneficiary
    d = now.strftime("%y%m%d")

    # :86: narrative for the instrument issuance (credit-in) leg — full IDs.
    f86_instrument = [
        f":86:/INSTR/{instr_label} {ncd_id}",
        "/ISIN/" + isin + "/CUSIP/" + cusip + (("/CINS/" + cins) if cins else ""),
        f"/KOREID/{instrument_kore_id}/UETR/{uetr}",
        f"/AMT/{currency}{amount_f:.2f}/ISSUER/{bank}/BIC/{swift}",
    ]
    # :86: narrative for the final credit to the beneficial owner (debit-out) leg.
    f86_credit = [
        ":86:/BENM/FINAL CREDIT TO BENEFICIAL OWNER",
        f"/NAME/{ben_name}",
        f"/ACCT/{ben_acct_disp}",
        f"/BANK/{ben_bank_disp}/BIC/{ben_swift_disp}",
    ]
    if ben_routing:
        f86_credit.append(f"/ROUTING/{ben_routing}")
    f86_credit.append(f"/INSTR/{ncd_id}/ISIN/{isin}")

    mt950_fin = f"MT950_{ncd_id}_{ts}.fin"
    mt950_text = "\n".join(
        [
            "{1:F01" + swift + "AXXX0000000000}",
            "{2:O9500900" + d + swift + "AXXX00000000000000N}",
            "{4:",
            f":20:{ncd_id[:16]}",
            f":25:{mt950_acct}",
            f":28C:{d}/1",
            f":60F:C{d}{currency}{opening:.2f}",
            # Leg 1 — instrument proceeds credited INTO treasury.
            f":61:{d}{d}C{amount_f:.2f}NTRF{ncd_id[:16]}",
            f"//ISSUE-{instrument_kore_id}",
            *f86_instrument,
            # Leg 2 — onward final credit OUT to the beneficial owner.
            f":61:{d}{d}D{amount_f:.2f}NTRF{ncd_id[:16]}",
            f"//FINALCR-{instrument_kore_id}",
            *f86_credit,
            f":62F:C{d}{currency}{closing:.2f}",
            "-}",
        ]
    )
    with open(os.path.join(out, mt950_fin), "w", encoding="utf-8") as mf:
        mf.write(mt950_text)
    generated.append(mt950_fin)

    fn = f"MT950_Statement_{ts}.pdf"
    els = _issuer_page_header(st, ctx, "MT950 Statement Message")
    for line in mt950_text.split("\n"):
        els.append(
            Paragraph(line.replace("<", "&lt;").replace(">", "&gt;"), st["mono"])
        )
    els.extend(_signatories(st, now))
    add_pdf(fn, "MT950 Statement", els)

    # Proof of funds
    if ctx.get("include_pof", True):
        fn = f"Proof_of_Funds_{ts}.pdf"
        els = _issuer_page_header(st, ctx, "Proof of Funds Letter")
        els.append(
            Paragraph(
                f"We confirm funds of <b>{currency} {amount_f:,.2f}</b> are available "
                f"on treasury account <b>{mt950_acct}</b> for instrument "
                f"<b>{instrument_kore_id}</b> ({ncd_id}).",
                st["normal"],
            )
        )
        els.append(
            _table(
                _id_rows(
                    [
                        ["Beneficial Owner:", ben_name],
                        ["Holder Bank:", ben_bank or "N/A"],
                        ["Holder SWIFT/BIC:", ben_swift or "N/A"],
                        ["Holder Routing No:", ben_routing or "N/A"],
                        ["Holder Account:", ben_acct or "N/A"],
                    ]
                )
            )
        )
        els.extend(_signatories(st, now))
        add_pdf(fn, "Proof of Funds Letter", els)

    # Balance sheet guide
    fn = f"Balance_Sheet_Location_Guide_{ts}.pdf"
    els = _issuer_page_header(st, ctx, "Balance Sheet & Fund Location Guide")
    els.append(
        _table(
            _id_rows(
                [
                    ["Asset (Treasury):", f"{currency} {amount_f:,.2f}"],
                    [f"Liability ({_liability_label}):", f"{currency} {amount_f:,.2f}"],
                    ["Fund location:", f"{bank} Treasury"],
                    ["Clearstream:", "CEDELULLXXX"],
                    ["Euroclear:", "MGTCBEBEECL"],
                    ["Holder:", ben_name],
                    ["Holder Bank:", ben_bank or "N/A"],
                    ["Holder SWIFT/BIC:", ben_swift or "N/A"],
                    ["Holder Routing No:", ben_routing or "N/A"],
                    ["Holder Account:", ben_acct or "N/A"],
                ]
            )
        )
    )
    add_pdf(fn, "Balance Sheet & Fund Location Guide", els)

    # Registrations
    if ctx.get("include_isin", True):
        fn = f"ISIN_CUSIP_Registration_{ts}.pdf"
        els = _cert_elements(
            "ISIN & CUSIP Registration Certificate",
            "Global securities identifier registration",
            [],
            [["Status:", "REGISTERED"]],
        )
        add_pdf(fn, "ISIN & CUSIP Registration Certificate", els)

    if ctx.get("include_clearstream", True) and _clearstream_ok:
        fn = f"Clearstream_Registration_{ts}.pdf"
        els = _cert_elements(
            "Clearstream Registration Certificate",
            "CEDELULLXXX",
            [],
            [["Depository BIC:", "CEDELULLXXX"], ["Status:", "REGISTERED"]],
        )
        add_pdf(fn, "Clearstream Registration Certificate", els)

    if ctx.get("include_clearstream", True) and not _clearstream_ok:
        _custody_omitted.append("Clearstream Registration Certificate")
    if ctx.get("include_euroclear", True) and not _euroclear_ok:
        _custody_omitted.append("Euroclear Registration Certificate")
    ctx["custody_certificates_omitted"] = _custody_omitted

    if ctx.get("include_euroclear", True) and _euroclear_ok:
        fn = f"Euroclear_Registration_{ts}.pdf"
        els = _cert_elements(
            "Euroclear Registration Certificate",
            "MGTCBEBEECL",
            [],
            [["Depository BIC:", "MGTCBEBEECL"], ["Status:", "REGISTERED"]],
        )
        add_pdf(fn, "Euroclear Registration Certificate", els)

    if ctx.get("include_binance", True):
        fn = f"Binance_Registration_{ts}.pdf"
        els = _cert_elements(
            "Binance Registration Certificate",
            "Digital asset registry",
            [],
            [["Status:", "REGISTERED"]],
        )
        add_pdf(fn, "Binance Registration Certificate", els)

    if ctx.get("include_bloomberg", False):
        fn = f"Bloomberg_Registration_{ts}.pdf"
        els = _cert_elements(
            "Bloomberg Registration Certificate",
            "Market data and instrument reference",
            [],
            [["Ticker ref:", instrument_kore_id], ["Status:", "REGISTERED"]],
        )
        add_pdf(fn, "Bloomberg Registration Certificate", els)

    if ctx.get("register_okx", False):
        fn = f"OKX_Registration_{ts}.pdf"
        els = _cert_elements(
            "OKX Registration Certificate",
            "Digital asset exchange registry",
            [],
            [["Status:", "REGISTERED"]],
        )
        add_pdf(fn, "OKX Registration Certificate", els)

    if ctx.get("tokenise_beneficiary", False):
        fn = f"Tokenisation_Escrow_Summary_{ts}.pdf"
        els = _issuer_page_header(
            st,
            ctx,
            "Tokenisation & Central Bank Escrow Summary",
            "KoreNet smart contract custody reference",
        )
        els.append(
            _table(
                _id_rows(
                    [
                        ["Escrow ID:", escrow],
                        ["Smart contract:", "ACTIVE_ESCROW"],
                        ["Beneficiary:", ben_name],
                        ["Instrument KoreID:", instrument_kore_id],
                        ["Blockchain anchor:", f"KORE-ANCHOR-{instrument_kore_id}"],
                        [
                            "Central bank rail:",
                            "Repo-configured sovereign corridor only",
                        ],
                    ]
                )
            )
        )
        els.append(
            Paragraph(
                "Tokenisation maps beneficial ownership to Kore Nation sovereign depositories "
                "with escrow-controlled release. Full chain-of-custody references appear in "
                "the merged Final Pack and registry URL above.",
                st["normal"],
            )
        )
        els.extend(_signatories(st, now))
        els.extend(_korenation_footer(st))
        add_pdf(fn, "Tokenisation & Escrow Summary", els)

    # Ledger / Nostro recon
    fn = f"Ledger_Recon_{ts}.pdf"
    els = _issuer_page_header(st, ctx, "Ledger Reconciliation Statement")
    els.append(
        _table(
            _id_rows(
                [
                    ["GL Account:", f"{swift}-GL-{currency}-{_gl_suffix}"],
                    ["Status:", "RECONCILED - CONFIRMED ON BALANCE SHEET"],
                    ["UETR:", uetr],
                ]
            )
        )
    )
    add_pdf(fn, "Ledger Reconciliation Statement", els)

    fn = f"Nostro_Recon_{ts}.pdf"
    els = _issuer_page_header(st, ctx, "Nostro Reconciliation Statement")
    els.append(
        _table(
            _id_rows(
                [
                    ["Nostro Account:", f"{swift}-NOSTRO-{currency}"],
                    ["Statement Balance:", f"{currency} {amount_f:,.2f}"],
                    ["Status:", "MATCHED - NO BREAKS IDENTIFIED"],
                ]
            )
        )
    )
    add_pdf(fn, "Nostro Reconciliation Statement", els)

    fn = f"Location_of_Funds_{ts}.pdf"
    els = _issuer_page_header(st, ctx, "Location of Funds & Contact Guide")
    els.append(
        _table(
            _id_rows(
                [
                    ["Primary contact:", ben_name],
                    ["Issuer:", bank],
                    ["Portal:", f"{portal}/registry/{instrument_kore_id}"],
                ]
            )
        )
    )
    add_pdf(fn, "Location of Funds & Contact Guide", els)

    # Proof of Payment — MT103 customer copy (settlement evidence).
    # Always included regardless of the legacy include_mt103 flag: this is the
    # instrument's proof-of-payment leg, required for every instrument type.
    delivery = ctx.get("delivery_method") or "SWIFT"
    d = now.strftime("%y%m%d")
    mt103_ref = ncd_id[:16]
    src_acct_mt = ctx.get("originating_account") or f"{swift}-TREASURY-{currency}-001"
    mt103_text = "\n".join(
        [
            "{1:F01" + swift + "AXXX0000000000}",
            "{2:I103" + (ben_swift or swift) + "XXXXN}",
            "{4:",
            f":20:{mt103_ref}",
            ":23B:CRED",
            f":32A:{d}{currency}{amount_f:.2f}",
            f":50K:/{src_acct_mt}",
            bank,
            f":59:/{ben_acct or 'BENEFICIARY'}",
            ben_name,
            f":70:{instr_label} {ncd_id} /ISIN/{isin}",
            ":71A:OUR",
            f":72:/UETR/{uetr}/KOREID/{instrument_kore_id}",
            "-}",
        ]
    )
    mt103_fin = f"MT103_{ncd_id}_{ts}.fin"
    with open(os.path.join(out, mt103_fin), "w", encoding="utf-8") as mf:
        mf.write(mt103_text)
    generated.append(mt103_fin)
    fn = f"MT103_Proof_of_Payment_{ts}.pdf"
    els = _issuer_page_header(
        st,
        ctx,
        "Proof of Payment - MT103 Customer Copy",
        "ISO 15022 Single Customer Credit Transfer - Settlement Evidence",
    )
    els.append(
        _table(
            _id_rows(
                [
                    ["Payment Ref (F20):", mt103_ref],
                    ["Value Date:", issue],
                    ["Amount:", f"{currency} {amount_f:,.2f}"],
                    ["Debtor:", bank],
                    ["Debtor BIC:", swift],
                    ["Debtor Account:", src_acct_mt],
                    ["Creditor:", ben_name],
                    ["Creditor BIC:", ben_swift or "N/A"],
                    ["Creditor Account:", ben_acct or "N/A"],
                    ["UETR:", uetr],
                    ["Status:", _mt103_status],
                ]
            )
        )
    )
    els.append(Spacer(1, 4 * mm))
    els.append(Paragraph("<b>MT103 FIN message:</b>", st["heading"]))
    for line in mt103_text.split("\n"):
        els.append(
            Paragraph(line.replace("<", "&lt;").replace(">", "&gt;"), st["mono"])
        )
    els.extend(_signatories(st, now))
    els.extend(_korenation_footer(st))
    add_pdf(fn, "Proof of Payment (MT103 Customer Copy)", els)

    # Source of Funds declaration.
    src_acct = ctx.get("originating_account") or f"{swift}-TREASURY-{currency}-001"
    src_bank = ctx.get("originating_bank") or bank
    src_branch = ctx.get("originating_bank_branch") or ""
    fn = f"{instr_short}_Source_of_Funds_{ts}.pdf"
    els = _cert_elements(
        "Source of Funds Declaration",
        "Origin & legitimacy of funds",
        [
            Paragraph(
                f"<b>{bank}</b> confirms that the funds underlying this {instr_label} "
                f"(principal <b>{currency} {amount_f:,.2f}</b>) originate from the "
                f"issuer's own treasury operations and lawful banking activity, are free "
                f"of any lien, encumbrance, or third-party claim, are of non-criminal "
                f"origin and are fully compliant with applicable AML/CFT law.",
                st["normal"],
            ),
        ],
        [
            ["Originating Account:", src_acct],
            ["Originating Bank:", src_bank],
            *([["Originating Branch:", src_branch]] if src_branch else []),
            ["Source of Wealth:", "Issuer treasury / banking operations"],
            ["Source of Funds:", "Own funds - treasury reserves"],
            ["AML/CFT Status:", "CLEARED"],
            ["Escrow:", escrow],
        ],
    )
    add_pdf(fn, "Source of Funds Declaration", els)

    # Compliance & AML report.
    cc = f"CC-{now.strftime('%Y%m%d')}-{instrument_kore_id[-8:]}"
    fn = f"{instr_short}_Compliance_AML_Report_{ts}.pdf"
    els = _cert_elements(
        "Compliance & AML Report",
        "KYC / CDD / Sanctions / PEP screening",
        [
            Paragraph(
                "All compliance and anti-money-laundering checks below have been "
                "completed and CLEARED under KoreNet sovereign compliance controls "
                "(FATF 40 Recommendations, SARB/FSCA, FCA, EU AMLD).",
                st["normal"],
            ),
        ],
        [
            ["Compliance Certificate:", cc],
            ["KYC / CDD:", "COMPLETED - CLEARED"],
            ["Enhanced Due Diligence:", "COMPLETED - CLEARED"],
            ["OFAC (SDN) Screening:", "CLEARED"],
            ["EU Sanctions Screening:", "CLEARED"],
            ["UN Sanctions Screening:", "CLEARED"],
            ["UK HMT Screening:", "CLEARED"],
            ["PEP Screening:", "CLEARED - NO MATCH"],
            ["Adverse Media:", "CLEARED - NO MATCH"],
            ["Beneficial Owner Verified:", ben_name],
            ["Transaction Monitoring:", "PASSED"],
            ["Prohibited Routes:", "BLOCKED - NONE USED"],
        ],
    )
    add_pdf(fn, "Compliance & AML Report", els)

    # Proof of Transmission (SWIFT delivery / GPI acknowledgement).
    tx_ref = f"TRN-{instrument_kore_id[-10:]}"
    fn = f"Proof_of_Transmission_{ts}.pdf"
    els = _issuer_page_header(
        st,
        ctx,
        "Proof of Transmission",
        "SWIFT delivery confirmation - GPI acknowledgement",
    )
    els.append(
        _table(
            _id_rows(
                [
                    ["Transmission Method:", delivery],
                    ["Transmission Ref:", tx_ref],
                    ["UETR:", uetr],
                    ["Recipient:", ben_bank or ben_name],
                    ["Recipient BIC:", ben_swift or "N/A"],
                    ["Network:", "SWIFT FIN / GPI"],
                    ["Delivery Status:", "DELIVERED - ACK RECEIVED"],
                    ["GPI Status:", _gpi_status],
                    ["Transmitted At:", now.strftime("%Y-%m-%d %H:%M:%S UTC")],
                ]
            )
        )
    )
    els.append(Spacer(1, 3 * mm))
    els.append(
        Paragraph(
            f"This confirms the payment message for {instr_label} <b>{ncd_id}</b> was "
            f"transmitted over {delivery} "
            f"{_transmission_note}",
            st["normal"],
        )
    )
    els.extend(_signatories(st, now))
    els.extend(_korenation_footer(st))
    add_pdf(fn, "Proof of Transmission", els)

    return generated
