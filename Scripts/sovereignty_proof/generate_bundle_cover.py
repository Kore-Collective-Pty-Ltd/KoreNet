#!/usr/bin/env python3
"""
KoreNation Sovereign Document Bundle Cover Generator
Version: 7.7.7

Reads the sovereignty proof manifest and notarisation/apostille register and
generates a single master cover PDF:

  KoreNation_Sovereign_Bundle_Cover_KNSB-<ID>.pdf

This serves as the official table-of-contents and transmittal cover for the
complete KoreNation Sovereign Document Package (10 documents total):
  3 × Sovereignty Proof PDFs
  3 × Notarisation Certificates
  3 × Apostille Certificates
  1 × This Bundle Cover

Usage (PowerShell):
    cd C:\\Code\\KoreNet\\KoreNet\\Scripts\\sovereignty_proof
    $env:KORE_LICK_HMAC_KEY = "<retrieve-from-koreconfigsa-keyvault>"
    C:\\Code\\KoreNet\\KoreNet\\.venv\\Scripts\\python.exe generate_bundle_cover.py
"""
from __future__ import annotations

import hashlib
import json
import logging
import os
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List

from lick_signer import lick_document_hash, lick_sign
from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_JUSTIFY, TA_LEFT, TA_RIGHT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import inch, mm
from reportlab.platypus import (
    HRFlowable,
    Image,
    KeepTogether,
    PageBreak,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

logger = logging.getLogger("KoreNation.BundleCover")
logging.basicConfig(
    level=logging.INFO, format="%(asctime)s [%(levelname)s] %(name)s — %(message)s"
)

_SCRIPT_DIR = Path(__file__).resolve().parent
_ASSETS_ROOT = _SCRIPT_DIR.parent.parent / "assets"
KORELATION_LOGO = str(_ASSETS_ROOT / "branding" / "korelation_logo.png")
KORENATION_CREST = str(_ASSETS_ROOT / "branding" / "korenation_crest.png")
KORENATION_SEAL = str(_ASSETS_ROOT / "branding" / "korenation_seal.png")

OUTPUT_DIR = _SCRIPT_DIR / "sovereignty_proof_output"
CERT_DIR = OUTPUT_DIR / "certificates"
MANIFEST_PATH = OUTPUT_DIR / "sovereignty_proof_manifest.json"
REGISTER_PATH = CERT_DIR / "notarisation_apostille_register.json"

KORENET_ENTITY = "Kore Collective (Pty) Ltd"
KORENET_REG = "Registration No. 2020/118214/07 — Republic of South Africa"
KORENET_TAGLINE = "Shaping the Character of Africa"
KORENET_SYSTEM = "KoreNation Omega Ultra v7.7.7"
KORENET_COUNTRY = "Republic of South Africa"
KORENET_AUTHORITY = "KoreNation Sovereign Authority"

_NAVY = "#003366"
_GOLD = "#C9A227"
_NAVY_LIGHT = "#1a3a6b"

PAGE_WIDTH, PAGE_HEIGHT = A4

# ---------------------------------------------------------------------------
# Styles
# ---------------------------------------------------------------------------
_BASE = getSampleStyleSheet()

def _s(name: str, **kw) -> ParagraphStyle:
    return ParagraphStyle(name, parent=_BASE["Normal"], **kw)


TITLE_S = _s("T", fontSize=22, textColor=colors.HexColor(_NAVY),
             alignment=TA_CENTER, leading=26, spaceAfter=4, fontName="Helvetica-Bold")
SUBTITLE_S = _s("ST", fontSize=12, textColor=colors.HexColor(_GOLD),
                alignment=TA_CENTER, spaceAfter=6, fontName="Helvetica-Oblique")
TAGLINE_S = _s("TG", fontSize=9, textColor=colors.HexColor("#4a5568"),
               alignment=TA_CENTER, spaceAfter=10)
SECTION_S = _s("SEC", fontSize=11, textColor=colors.HexColor(_NAVY),
               fontName="Helvetica-Bold", spaceBefore=10, spaceAfter=5)
BODY_S = _s("BD", fontSize=9, textColor=colors.HexColor("#2d3748"),
            leading=13, alignment=TA_JUSTIFY, spaceAfter=4)
ITALIC_S = _s("IT", fontSize=9, fontName="Helvetica-Oblique",
              textColor=colors.HexColor(_NAVY_LIGHT), alignment=TA_CENTER, spaceAfter=6)
SMALL_S = _s("SM", fontSize=7.5, textColor=colors.HexColor("#718096"), leading=10)
DOC_TYPE_S = _s("DT", fontSize=8, fontName="Helvetica-Bold",
                textColor=colors.white, alignment=TA_CENTER)
DOC_LABEL_S = _s("DL", fontSize=8, textColor=colors.HexColor("#1a202c"), leading=11)
DOC_ID_S = _s("DID", fontSize=7, fontName="Helvetica-Oblique",
              textColor=colors.HexColor("#4a5568"), leading=10)
HASH_S = _s("HS", fontSize=6.5, textColor=colors.HexColor("#718096"),
            fontName="Courier", leading=9)
STAT_NUM_S = _s("SN", fontSize=28, fontName="Helvetica-Bold",
                textColor=colors.HexColor(_GOLD), alignment=TA_CENTER, spaceAfter=0)
STAT_LBL_S = _s("SL", fontSize=7.5, textColor=colors.HexColor("#718096"),
                alignment=TA_CENTER, spaceAfter=6)


def _hr(color: str = _GOLD, thickness: float = 1.2) -> HRFlowable:
    return HRFlowable(width="100%", thickness=thickness,
                      color=colors.HexColor(color), spaceAfter=6)


def _ts() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.%fZ")


def _ts_human() -> str:
    return datetime.now(timezone.utc).strftime("%d %B %Y at %H:%M UTC")


def _serial() -> str:
    uid = uuid.uuid4().hex[:8].upper()
    ts = datetime.now(timezone.utc).strftime("%Y%m%d%H%M%S")
    return f"KNSB-{ts}-{uid}"


# ---------------------------------------------------------------------------
# Header / Footer
# ---------------------------------------------------------------------------

def _hf(cert_id: str):
    def _draw(cv, doc_obj):
        cv.saveState()
        band_h = 20 * mm
        cv.setFillColor(colors.HexColor(_NAVY))
        cv.rect(0, PAGE_HEIGHT - band_h, PAGE_WIDTH, band_h, stroke=0, fill=1)

        if os.path.exists(KORELATION_LOGO):
            cv.drawImage(KORELATION_LOGO, 4 * mm, PAGE_HEIGHT - band_h + 3.5 * mm,
                         width=26 * mm, height=13 * mm,
                         preserveAspectRatio=True, mask="auto")
            tx = 33 * mm
        else:
            tx = 6 * mm

        if os.path.exists(KORENATION_SEAL):
            cv.drawImage(KORENATION_SEAL, PAGE_WIDTH - 18 * mm, PAGE_HEIGHT - band_h + 3 * mm,
                         width=14 * mm, height=14 * mm,
                         preserveAspectRatio=True, mask="auto")
            tr = PAGE_WIDTH - 20 * mm
        else:
            tr = PAGE_WIDTH - 6 * mm

        cv.setFillColor(colors.white)
        cv.setFont("Helvetica-Bold", 7.5)
        cv.drawString(tx, PAGE_HEIGHT - 8 * mm, KORENET_ENTITY)
        cv.setFont("Helvetica", 6.5)
        cv.drawString(tx, PAGE_HEIGHT - 13 * mm, "SOVEREIGN DOCUMENT BUNDLE COVER")
        cv.setFont("Helvetica", 5.5)
        cv.setFillColor(colors.HexColor("#D4BF6A"))
        cv.drawRightString(tr, PAGE_HEIGHT - 8 * mm, cert_id)

        cv.setStrokeColor(colors.HexColor(_GOLD))
        cv.setLineWidth(1.5)
        cv.line(0, PAGE_HEIGHT - band_h, PAGE_WIDTH, PAGE_HEIGHT - band_h)

        fh = 13 * mm
        cv.setFillColor(colors.HexColor(_NAVY))
        cv.rect(0, 0, PAGE_WIDTH, fh, stroke=0, fill=1)
        cv.setStrokeColor(colors.HexColor(_GOLD))
        cv.setLineWidth(1.0)
        cv.line(0, fh, PAGE_WIDTH, fh)
        cv.setFillColor(colors.white)
        cv.setFont("Helvetica", 5.5)
        cv.drawString(5 * mm, 7 * mm, f"{KORENET_ENTITY}  ·  {KORENET_REG}")
        cv.drawString(5 * mm, 3.5 * mm, "CLASSIFICATION: SOVEREIGN RESTRICTED")
        cv.setFont("Helvetica-Bold", 6)
        cv.drawRightString(PAGE_WIDTH - 5 * mm, 5 * mm, f"Page {doc_obj.page}")
        cv.restoreState()

    return _draw


def _wm():
    def _draw(cv, doc_obj):
        if doc_obj.page == 1 and os.path.exists(KORENATION_SEAL):
            cv.saveState()
            cv.setFillAlpha(0.055)
            sz = 170 * mm
            x = (PAGE_WIDTH - sz) / 2
            y = (PAGE_HEIGHT - sz) / 2
            cv.drawImage(KORENATION_SEAL, x, y, width=sz, height=sz,
                         preserveAspectRatio=True, mask="auto")
            cv.restoreState()

    return _draw


def _combined(cert_id: str):
    hf = _hf(cert_id)
    wm = _wm()
    def _draw(cv, doc_obj):
        wm(cv, doc_obj)
        hf(cv, doc_obj)
    return _draw


# ---------------------------------------------------------------------------
# Letterhead
# ---------------------------------------------------------------------------

def _letterhead() -> list:
    elems: list = []
    crest = (Image(KORENATION_CREST, width=0.95 * inch, height=1.15 * inch)
             if os.path.exists(KORENATION_CREST) else Spacer(0.95 * inch, 1.15 * inch))
    seal = (Image(KORENATION_SEAL, width=1.05 * inch, height=1.05 * inch)
            if os.path.exists(KORENATION_SEAL) else Spacer(1.05 * inch, 1.05 * inch))

    icon_t = Table([[crest, "", seal]],
                   colWidths=[1.3 * inch, PAGE_WIDTH - 40 * mm - 2.6 * inch, 1.3 * inch])
    icon_t.setStyle(TableStyle([
        ("ALIGN", (0, 0), (0, 0), "LEFT"), ("ALIGN", (2, 0), (2, 0), "RIGHT"),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
    ]))
    elems.append(icon_t)
    elems.append(Spacer(1, 4))

    if os.path.exists(KORELATION_LOGO):
        lt = Table([[Image(KORELATION_LOGO, width=2.1 * inch, height=1.05 * inch)]],
                   colWidths=[PAGE_WIDTH - 40 * mm])
        lt.setStyle(TableStyle([("ALIGN", (0, 0), (0, 0), "CENTER")]))
        elems.append(lt)
        elems.append(Spacer(1, 4))

    elems.append(Paragraph(f"<b>{KORENET_ENTITY}</b>", TITLE_S))
    elems.append(Paragraph(
        f"{KORENET_REG}  ·  {KORENET_TAGLINE}",
        _s("LHR", fontSize=7.5, textColor=colors.HexColor("#4a5568"), alignment=TA_CENTER),
    ))
    elems.append(Spacer(1, 6))
    elems.append(_hr(_GOLD, 2.0))
    elems.append(_hr(_NAVY, 0.5))
    return elems


# ---------------------------------------------------------------------------
# Document row builder
# ---------------------------------------------------------------------------

TYPE_COLORS = {
    "proof": _NAVY,
    "notarisation": "#1a5276",
    "apostille": "#7d6608",
}

def _doc_row(seq: int, doc_type: str, label: str, filename: str,
             cert_id: str, lick_hash: str, sha256: str) -> list:
    """Build a styled 2-row table entry for one document."""
    bg = TYPE_COLORS.get(doc_type, _NAVY)
    type_tag = doc_type.upper()

    header = Table(
        [[Paragraph(f"#{seq}  {type_tag}", DOC_TYPE_S), Paragraph(label, DOC_TYPE_S)]],
        colWidths=[18 * mm, PAGE_WIDTH - 40 * mm - 18 * mm],
    )
    header.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), colors.HexColor(bg)),
        ("TOPPADDING", (0, 0), (-1, -1), 3),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
        ("LEFTPADDING", (0, 0), (-1, -1), 5),
    ]))

    detail = Table(
        [
            [Paragraph("File:", _s("_fk", fontSize=7.5, fontName="Helvetica-Bold",
                                   textColor=colors.HexColor(_NAVY))),
             Paragraph(filename, DOC_LABEL_S)],
            [Paragraph("ID / No.:", _s("_fk2", fontSize=7.5, fontName="Helvetica-Bold",
                                       textColor=colors.HexColor(_NAVY))),
             Paragraph(cert_id, DOC_ID_S)],
            [Paragraph("LICK Hash:", _s("_fk3", fontSize=7.5, fontName="Helvetica-Bold",
                                        textColor=colors.HexColor(_NAVY))),
             Paragraph(lick_hash, HASH_S)],
        ],
        colWidths=[22 * mm, PAGE_WIDTH - 40 * mm - 22 * mm],
    )
    detail.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), colors.HexColor("#F4F7FB")),
        ("ROWBACKGROUNDS", (0, 0), (-1, -1),
         [colors.HexColor("#EBF0F8"), colors.HexColor("#F4F7FB"), colors.HexColor("#EBF0F8")]),
        ("TOPPADDING", (0, 0), (-1, -1), 3),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
        ("LEFTPADDING", (0, 0), (-1, -1), 6),
        ("LINEBELOW", (0, 0), (-1, -2), 0.3, colors.HexColor("#D4D8E2")),
    ]))

    return [header, detail, Spacer(1, 5)]


# ---------------------------------------------------------------------------
# Statistics bar
# ---------------------------------------------------------------------------

def _stats_bar(n_proof: int, n_notarise: int, n_apostille: int, total: int) -> Table:
    cells = [
        [Paragraph(str(n_proof), STAT_NUM_S), Paragraph(str(n_notarise), STAT_NUM_S),
         Paragraph(str(n_apostille), STAT_NUM_S), Paragraph(str(total), STAT_NUM_S)],
        [Paragraph("SOVEREIGNTY PROOFS", STAT_LBL_S), Paragraph("NOTARISATION CERTS", STAT_LBL_S),
         Paragraph("APOSTILLE CERTS", STAT_LBL_S), Paragraph("TOTAL DOCUMENTS", STAT_LBL_S)],
    ]
    col_w = (PAGE_WIDTH - 40 * mm) / 4
    t = Table(cells, colWidths=[col_w] * 4)
    t.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), colors.HexColor("#EBF0F8")),
        ("BACKGROUND", (3, 0), (3, -1), colors.HexColor(_NAVY)),
        ("TEXTCOLOR", (3, 0), (3, 0), colors.HexColor(_GOLD)),
        ("TEXTCOLOR", (3, 1), (3, 1), colors.white),
        ("LINEAFTER", (0, 0), (2, -1), 0.5, colors.HexColor("#CBD5E0")),
        ("TOPPADDING", (0, 0), (-1, -1), 4),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
    ]))
    return t


# ---------------------------------------------------------------------------
# Main builder
# ---------------------------------------------------------------------------

def generate_bundle_cover():
    if not MANIFEST_PATH.exists():
        raise FileNotFoundError(f"Manifest not found: {MANIFEST_PATH}")
    if not REGISTER_PATH.exists():
        raise FileNotFoundError(f"Register not found: {REGISTER_PATH}")

    with open(MANIFEST_PATH, "r", encoding="utf-8") as f:
        manifest = json.load(f)
    with open(REGISTER_PATH, "r", encoding="utf-8") as f:
        register = json.load(f)

    bundle_id = _serial()
    ts_human = _ts_human()
    filename = f"KoreNation_Sovereign_Bundle_Cover_{bundle_id}.pdf"
    filepath = OUTPUT_DIR / filename

    logger.info("Generating Sovereign Bundle Cover: %s", bundle_id)

    doc = SimpleDocTemplate(
        str(filepath), pagesize=A4,
        rightMargin=20 * mm, leftMargin=20 * mm,
        topMargin=28 * mm, bottomMargin=20 * mm,
    )

    story: list = []
    story.extend(_letterhead())
    story.append(Spacer(1, 6))

    # Title block
    story.append(Paragraph("SOVEREIGN DOCUMENT BUNDLE", TITLE_S))
    story.append(Paragraph(
        "Official Transmittal Cover — KoreNation Sovereignty Framework",
        SUBTITLE_S,
    ))
    story.append(Paragraph(
        f"Complete package of {KORENET_ENTITY} sovereign instruments, "
        f"notarisation certificates, and Hague Apostille certifications",
        TAGLINE_S,
    ))
    story.append(_hr())

    # Stats bar
    docs_in_manifest = manifest.get("documents", {})
    n_proof = len(docs_in_manifest)
    certs = register.get("certificates", {})
    n_notarise = sum(1 for v in certs.values() if "notarisation" in v)
    n_apostille = sum(1 for v in certs.values() if "apostille" in v)
    total = n_proof + n_notarise + n_apostille + 1  # +1 this cover
    story.append(_stats_bar(n_proof, n_notarise, n_apostille, total))
    story.append(Spacer(1, 8))

    # Bundle metadata
    story.append(KeepTogether([
        Paragraph("BUNDLE PARTICULARS", SECTION_S),
        _hr(_NAVY, 0.5),
        _build_meta_table([
            ["Bundle No.:", bundle_id],
            ["Issued By:", KORENET_ENTITY],
            ["Authority:", KORENET_AUTHORITY],
            ["Jurisdiction:", f"{KORENET_COUNTRY} — with multi-jurisdictional reach"],
            ["Date of Issue:", ts_human],
            ["System:", KORENET_SYSTEM],
            ["LICK Protocol:", "HMAC-SHA256 v7 (LICK v7)"],
            ["Total Documents:", str(total)],
        ]),
        Spacer(1, 8),
    ]))

    # Document inventory
    story.append(Paragraph("DOCUMENT INVENTORY", SECTION_S))
    story.append(_hr(_NAVY, 0.5))
    story.append(Paragraph(
        "The following documents constitute the complete KoreNation Sovereign Document Package. "
        "Each document is independently LICK-signed. The notarisation and apostille certificates "
        "form a verifiable chain of custody anchored to the original sovereignty proof PDFs.",
        BODY_S,
    ))
    story.append(Spacer(1, 6))

    doc_labels = {
        "compliance_attestation": "Compliance Attestation",
        "self_sovereign_declaration": "Self-Sovereign Declaration",
        "technical_sovereignty_audit": "Technical Sovereignty Audit Report",
    }

    seq = 1
    for doc_key, doc_info in docs_in_manifest.items():
        label = doc_labels.get(doc_key, doc_key.replace("_", " ").title())
        proof_filename = Path(doc_info["path"]).name
        proof_id = proof_filename.split("_")[-1].replace(".pdf", "")

        story.append(KeepTogether(
            _doc_row(seq, "proof", f"{label} (Sovereignty Proof)",
                     proof_filename, proof_id,
                     doc_info["lick_hash"], doc_info["sha256"])
        ))
        seq += 1

        if doc_key in certs:
            nc = certs[doc_key]["notarisation"]
            story.append(KeepTogether(
                _doc_row(seq, "notarisation", f"{label} — Notarisation Certificate",
                         nc["filename"], nc["cert_id"],
                         nc["lick_hash"], nc["sha256"])
            ))
            seq += 1

            ac = certs[doc_key]["apostille"]
            story.append(KeepTogether(
                _doc_row(seq, "apostille", f"{label} — Apostille Certificate",
                         ac["filename"], ac["cert_id"],
                         ac["lick_hash"], ac["sha256"])
            ))
            seq += 1

    # This cover (self-referential entry — id only, hash computed after build)
    story.append(KeepTogether(
        _doc_row(seq, "proof", "Sovereign Bundle Cover (this document)",
                 filename, bundle_id, "(computed post-build)", "(computed post-build)")
    ))

    story.append(Spacer(1, 8))

    # Certificate chain explanation
    story.append(KeepTogether([
        Paragraph("CRYPTOGRAPHIC CHAIN OF CUSTODY", SECTION_S),
        _hr(_NAVY, 0.5),
        Paragraph(
            "Each document in this bundle participates in an unbroken LICK v7 cryptographic "
            "chain of custody. The chain reads as follows for each sovereign document group:",
            BODY_S,
        ),
        Paragraph(
            "① Sovereignty Proof PDF  →  SHA-256 Digest + LICK Hash (HMAC-SHA256)",
            BODY_S,
        ),
        Paragraph(
            "② Notarisation Certificate  →  Signs ① hashes with a new LICK v7 payload; "
            "itself hashed and LICK-signed.",
            BODY_S,
        ),
        Paragraph(
            "③ Apostille Certificate  →  Signs ② cert ID + ① hashes; "
            "formatted per Hague Convention 1961 (10 fields); itself hashed and LICK-signed.",
            BODY_S,
        ),
        Paragraph(
            "④ This Bundle Cover  →  References all 9 documents + their LICK hashes; "
            "the full bundle register is itself LICK-signed at the manifest level.",
            BODY_S,
        ),
        Spacer(1, 6),
    ]))

    # Signatories
    story.append(KeepTogether([
        Paragraph("AUTHORISED SIGNATORIES", SECTION_S),
        _hr(_NAVY, 0.5),
        _build_meta_table([
            ["Signatory 1:", "BW Maiden — Governor, Kore Collective (Pty) Ltd"],
            ["Signatory 2:", "General Benjii — Chief Security & Integrity Officer, KoreNation Military Sovereign Division"],
            ["DAO:", "Kore Society Sovereign DAO Cooperative"],
            ["Notary:", "KoreNation Compliance Bureau — Digital Notary"],
            ["Method:", "LICK v7 HMAC-SHA256 / PKI Dual-Attestation"],
        ]),
        Spacer(1, 8),
    ]))

    story.append(_hr(_GOLD, 2.0))
    story.append(Paragraph(
        f"<i>Sovereign Document Bundle issued under the authority of {KORENET_ENTITY} "
        f"— {KORENET_COUNTRY}. Bundle No.: {bundle_id}. "
        f"Issued {ts_human}.</i>",
        ITALIC_S,
    ))

    doc.build(story, onFirstPage=_combined(bundle_id),
              onLaterPages=_hf(bundle_id))

    with open(str(filepath), "rb") as f:
        pdf_bytes = f.read()
    cover_lick = lick_document_hash(pdf_bytes)
    cover_sha256 = hashlib.sha256(pdf_bytes).hexdigest()

    logger.info("Bundle Cover generated: %s", filename)
    logger.info("  LICK Hash : %s", cover_lick)
    logger.info("  SHA-256   : %s", cover_sha256)
    logger.info("  Path      : %s", filepath)

    # Append cover entry to register
    register["bundle_cover"] = {
        "filename": filename,
        "path": str(filepath),
        "bundle_id": bundle_id,
        "sha256": cover_sha256,
        "lick_hash": cover_lick,
        "issued_at": _ts(),
        "total_documents": total,
    }
    # Re-sign register with updated bundle cover entry
    reg_payload = {k: v for k, v in register.items() if k not in ("lick_attestation",)}
    register["lick_attestation"] = lick_sign(reg_payload)

    with open(REGISTER_PATH, "w", encoding="utf-8") as f:
        json.dump(register, f, indent=2, default=str)

    logger.info("Register updated: %s", REGISTER_PATH.name)
    return str(filepath)


# ---------------------------------------------------------------------------
# Inline meta table helper (self-contained for this script)
# ---------------------------------------------------------------------------

def _build_meta_table(rows: List[List[Any]]) -> Table:
    data = [
        [Paragraph(str(r[0]), _s("_mk", fontSize=8, fontName="Helvetica-Bold",
                                  textColor=colors.white)),
         Paragraph(str(r[1]), _s("_mv", fontSize=8,
                                  textColor=colors.HexColor("#2d3748"), leading=11))]
        for r in rows
    ]
    col_w = PAGE_WIDTH - 40 * mm
    t = Table(data, colWidths=[42 * mm, col_w - 42 * mm])
    t.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (0, -1), colors.HexColor(_NAVY)),
        ("ROWBACKGROUNDS", (1, 0), (1, -1),
         [colors.HexColor("#EBF0F8"), colors.HexColor("#F7F9FC")]),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("TOPPADDING", (0, 0), (-1, -1), 4),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
        ("LEFTPADDING", (0, 0), (-1, -1), 6),
        ("RIGHTPADDING", (0, 0), (-1, -1), 6),
        ("LINEBELOW", (0, 0), (-1, -2), 0.3, colors.HexColor("#D4D8E2")),
    ]))
    return t


if __name__ == "__main__":
    result = generate_bundle_cover()
    print(f"\nBundle Cover PDF: {result}")
