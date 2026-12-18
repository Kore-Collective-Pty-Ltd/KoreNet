#!/usr/bin/env python3
"""
KoreNation Sovereignty Document Notarisation & Apostille Generator
Version: 7.7.7

Reads each PDF in sovereignty_proof_output/, then generates:
  1. A Notarisation Certificate PDF  (KoreNation_Notarisation_<DOCID>.pdf)
  2. An Apostille Certificate PDF     (KoreNation_Apostille_<DOCID>.pdf)

Both certificates are:
  - LICK-signed with HMAC-SHA256 anchoring
  - Branded with the full KoreNation sovereign bundle identity
  - Registered in notarisation_apostille_register.json

Usage (PowerShell):
    cd C:\\Code\\KoreNet\\KoreNet\\Scripts\\sovereignty_proof
    $env:KORE_LICK_HMAC_KEY = "<retrieve-from-koreconfigsa-keyvault>"
    C:\\Code\\KoreNet\\KoreNet\\.venv\\Scripts\\python.exe notarise_and_apostille.py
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
from reportlab.lib.enums import TA_CENTER, TA_JUSTIFY, TA_LEFT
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

logger = logging.getLogger("KoreNation.Notarisation")
logging.basicConfig(
    level=logging.INFO, format="%(asctime)s [%(levelname)s] %(name)s — %(message)s"
)

# ---------------------------------------------------------------------------
# Paths & constants
# ---------------------------------------------------------------------------
_SCRIPT_DIR = Path(__file__).resolve().parent
_ASSETS_ROOT = _SCRIPT_DIR.parent.parent / "assets"
KORELATION_LOGO = str(_ASSETS_ROOT / "branding" / "korelation_logo.png")
KORENATION_CREST = str(_ASSETS_ROOT / "branding" / "korenation_crest.png")
KORENATION_SEAL = str(_ASSETS_ROOT / "branding" / "korenation_seal.png")

OUTPUT_DIR = _SCRIPT_DIR / "sovereignty_proof_output"
CERT_DIR = _SCRIPT_DIR / "sovereignty_proof_output" / "certificates"
MANIFEST_PATH = OUTPUT_DIR / "sovereignty_proof_manifest.json"
REGISTER_PATH = CERT_DIR / "notarisation_apostille_register.json"

KORENET_ENTITY = "Kore Collective (Pty) Ltd"
KORENET_REG = "Registration No. 2020/118214/07 — Republic of South Africa"
KORENET_TAGLINE = "Shaping the Character of Africa"
KORENET_SYSTEM = "KoreNation Omega Ultra v7.7.7"
KORENET_COUNTRY = "Republic of South Africa"
KORENET_AUTHORITY = "KoreNation Sovereign Authority"
KORENET_COMPETENT_AUTHORITY = "Kore Collective Sovereign Compliance Bureau"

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


TITLE_S = _s("Title", fontSize=18, textColor=colors.HexColor(_NAVY),
             alignment=TA_CENTER, leading=22, spaceAfter=4, fontName="Helvetica-Bold")
SUBTITLE_S = _s("Subtitle", fontSize=11, textColor=colors.HexColor(_GOLD),
                alignment=TA_CENTER, spaceAfter=10)
SECTION_S = _s("Section", fontSize=12, textColor=colors.HexColor(_NAVY),
               fontName="Helvetica-Bold", spaceBefore=10, spaceAfter=6)
BODY_S = _s("Body", fontSize=9, textColor=colors.HexColor("#2d3748"),
            leading=13, alignment=TA_JUSTIFY, spaceAfter=4)
SMALL_S = _s("Small", fontSize=7.5, textColor=colors.HexColor("#718096"), leading=10)
CENTER_S = _s("Center", fontSize=9, textColor=colors.HexColor("#2d3748"),
              alignment=TA_CENTER, spaceAfter=4)
ITALIC_S = _s("Italic", fontSize=9, fontName="Helvetica-Oblique",
              textColor=colors.HexColor(_NAVY_LIGHT), alignment=TA_CENTER, spaceAfter=6)
FIELD_KEY_S = _s("FK", fontSize=8, fontName="Helvetica-Bold",
                 textColor=colors.white)
FIELD_VAL_S = _s("FV", fontSize=8, textColor=colors.HexColor("#2d3748"), leading=11)
APOSTILLE_NUM_S = _s("ApoN", fontSize=32, fontName="Helvetica-Bold",
                     textColor=colors.HexColor(_GOLD), alignment=TA_CENTER, spaceAfter=2)
APOSTILLE_LABEL_S = _s("ApoL", fontSize=8, textColor=colors.HexColor("#718096"),
                       alignment=TA_CENTER, spaceAfter=8)

# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _ts() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.%fZ")

def _ts_human() -> str:
    return datetime.now(timezone.utc).strftime("%d %B %Y at %H:%M UTC")

def _serial(prefix: str) -> str:
    uid = uuid.uuid4().hex[:8].upper()
    ts = datetime.now(timezone.utc).strftime("%Y%m%d%H%M%S")
    return f"{prefix}-{ts}-{uid}"

def _sha256_file(path: str) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()

def _hr(color: str = _GOLD, thickness: float = 1.2) -> HRFlowable:
    return HRFlowable(width="100%", thickness=thickness,
                      color=colors.HexColor(color), spaceAfter=6)

def _meta_table(rows: List[List[Any]]) -> Table:
    data = [[Paragraph(str(r[0]), FIELD_KEY_S), Paragraph(str(r[1]), FIELD_VAL_S)]
            for r in rows]
    t = Table(data, colWidths=[42 * mm, PAGE_WIDTH - 40 * mm - 42 * mm])
    t.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (0, -1), colors.HexColor(_NAVY)),
        ("BACKGROUND", (1, 0), (1, -1), colors.HexColor("#EBF0F8")),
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

# ---------------------------------------------------------------------------
# Header / Footer canvas callback
# ---------------------------------------------------------------------------

def _hf_factory(cert_type: str, cert_id: str):
    def _draw(canvas_obj, doc_obj):
        canvas_obj.saveState()

        # Header navy band
        band_h = 20 * mm
        canvas_obj.setFillColor(colors.HexColor(_NAVY))
        canvas_obj.rect(0, PAGE_HEIGHT - band_h, PAGE_WIDTH, band_h, stroke=0, fill=1)

        if os.path.exists(KORELATION_LOGO):
            canvas_obj.drawImage(KORELATION_LOGO, 4 * mm, PAGE_HEIGHT - band_h + 3.5 * mm,
                                 width=26 * mm, height=13 * mm,
                                 preserveAspectRatio=True, mask="auto")
            tx = 33 * mm
        else:
            tx = 6 * mm

        if os.path.exists(KORENATION_SEAL):
            canvas_obj.drawImage(KORENATION_SEAL, PAGE_WIDTH - 18 * mm, PAGE_HEIGHT - band_h + 3 * mm,
                                 width=14 * mm, height=14 * mm,
                                 preserveAspectRatio=True, mask="auto")
            tr = PAGE_WIDTH - 20 * mm
        else:
            tr = PAGE_WIDTH - 6 * mm

        canvas_obj.setFillColor(colors.white)
        canvas_obj.setFont("Helvetica-Bold", 7.5)
        canvas_obj.drawString(tx, PAGE_HEIGHT - 8 * mm, KORENET_ENTITY)
        canvas_obj.setFont("Helvetica", 6.5)
        canvas_obj.drawString(tx, PAGE_HEIGHT - 13 * mm, cert_type)
        canvas_obj.setFont("Helvetica", 5.5)
        canvas_obj.setFillColor(colors.HexColor("#D4BF6A"))
        canvas_obj.drawRightString(tr, PAGE_HEIGHT - 8 * mm, cert_id)

        # Gold accent under header
        canvas_obj.setStrokeColor(colors.HexColor(_GOLD))
        canvas_obj.setLineWidth(1.5)
        canvas_obj.line(0, PAGE_HEIGHT - band_h, PAGE_WIDTH, PAGE_HEIGHT - band_h)

        # Footer navy band
        fh = 13 * mm
        canvas_obj.setFillColor(colors.HexColor(_NAVY))
        canvas_obj.rect(0, 0, PAGE_WIDTH, fh, stroke=0, fill=1)
        canvas_obj.setStrokeColor(colors.HexColor(_GOLD))
        canvas_obj.setLineWidth(1.0)
        canvas_obj.line(0, fh, PAGE_WIDTH, fh)
        canvas_obj.setFillColor(colors.white)
        canvas_obj.setFont("Helvetica", 5.5)
        canvas_obj.drawString(5 * mm, 7 * mm, f"{KORENET_ENTITY}  ·  {KORENET_REG}")
        canvas_obj.drawString(5 * mm, 3.5 * mm, "CLASSIFICATION: SOVEREIGN RESTRICTED")
        canvas_obj.setFont("Helvetica-Bold", 6)
        canvas_obj.drawRightString(PAGE_WIDTH - 5 * mm, 5 * mm, f"Page {doc_obj.page}")

        canvas_obj.restoreState()

    return _draw

# ---------------------------------------------------------------------------
# Shared cover letterhead (flowables)
# ---------------------------------------------------------------------------

def _letterhead(cert_type_label: str) -> list:
    elems: list = []
    crest = (Image(KORENATION_CREST, width=0.9 * inch, height=1.1 * inch)
             if os.path.exists(KORENATION_CREST) else Spacer(0.9 * inch, 1.1 * inch))
    seal = (Image(KORENATION_SEAL, width=1.0 * inch, height=1.0 * inch)
            if os.path.exists(KORENATION_SEAL) else Spacer(1.0 * inch, 1.0 * inch))

    icon_t = Table([[crest, "", seal]],
                   colWidths=[1.3 * inch, PAGE_WIDTH - 40 * mm - 2.6 * inch, 1.3 * inch])
    icon_t.setStyle(TableStyle([
        ("ALIGN", (0, 0), (0, 0), "LEFT"), ("ALIGN", (2, 0), (2, 0), "RIGHT"),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
    ]))
    elems.append(icon_t)
    elems.append(Spacer(1, 4))

    if os.path.exists(KORELATION_LOGO):
        lt = Table([[Image(KORELATION_LOGO, width=2.0 * inch, height=1.0 * inch)]],
                   colWidths=[PAGE_WIDTH - 40 * mm])
        lt.setStyle(TableStyle([("ALIGN", (0, 0), (0, 0), "CENTER")]))
        elems.append(lt)
        elems.append(Spacer(1, 4))

    elems.append(Paragraph(f"<b>{KORENET_ENTITY}</b>", TITLE_S))
    elems.append(Paragraph(
        f"{KORENET_REG}  ·  {KORENET_TAGLINE}",
        _s("LHReg", fontSize=7.5, textColor=colors.HexColor("#4a5568"), alignment=TA_CENTER),
    ))
    elems.append(Spacer(1, 6))
    elems.append(_hr(_GOLD, 2.0))
    elems.append(_hr(_NAVY, 0.5))
    return elems


# ---------------------------------------------------------------------------
# Seal watermark (drawn behind content on first page)
# ---------------------------------------------------------------------------

def _seal_watermark_factory():
    """Draw a faded seal watermark on the first page only."""
    def _draw(canvas_obj, doc_obj):
        if doc_obj.page == 1 and os.path.exists(KORENATION_SEAL):
            canvas_obj.saveState()
            canvas_obj.setFillAlpha(0.06)
            sz = 160 * mm
            x = (PAGE_WIDTH - sz) / 2
            y = (PAGE_HEIGHT - sz) / 2
            canvas_obj.drawImage(KORENATION_SEAL, x, y, width=sz, height=sz,
                                  preserveAspectRatio=True, mask="auto")
            canvas_obj.restoreState()
    return _draw


def _combined_hf(cert_type: str, cert_id: str):
    """Combine header/footer + watermark into one callback."""
    hf = _hf_factory(cert_type, cert_id)
    wm = _seal_watermark_factory()
    def _draw(canvas_obj, doc_obj):
        wm(canvas_obj, doc_obj)
        hf(canvas_obj, doc_obj)
    return _draw


# ---------------------------------------------------------------------------
# NOTARISATION CERTIFICATE
# ---------------------------------------------------------------------------

def generate_notarisation_certificate(
    doc_label: str,
    original_filename: str,
    original_sha256: str,
    original_lick_hash: str,
    cert_dir: str,
) -> Dict[str, Any]:
    cert_id = _serial("KNC")
    ts = _ts()
    ts_human = _ts_human()
    filename = f"KoreNation_Notarisation_{cert_id}.pdf"
    filepath = os.path.join(cert_dir, filename)

    logger.info("Generating Notarisation Certificate for %s: %s", doc_label, cert_id)

    # LICK-sign the notarisation payload before building PDF
    payload = {
        "cert_type": "NOTARISATION",
        "cert_id": cert_id,
        "notarised_document": original_filename,
        "document_sha256": original_sha256,
        "document_lick_hash": original_lick_hash,
        "issued_by": KORENET_ENTITY,
        "authority": KORENET_AUTHORITY,
        "country": KORENET_COUNTRY,
        "issued_at": ts,
        "system": KORENET_SYSTEM,
    }
    lick = lick_sign(payload)

    doc = SimpleDocTemplate(
        filepath, pagesize=A4,
        rightMargin=20 * mm, leftMargin=20 * mm,
        topMargin=28 * mm, bottomMargin=20 * mm,
    )

    story: list = []
    story.extend(_letterhead("NOTARISATION CERTIFICATE"))
    story.append(Spacer(1, 8))
    story.append(Paragraph("NOTARISATION CERTIFICATE", TITLE_S))
    story.append(Paragraph(f"Sovereign Digital Notarisation — {doc_label}", SUBTITLE_S))
    story.append(_hr())

    # Introduction
    story.append(KeepTogether([
        Paragraph("NOTARIAL DECLARATION", SECTION_S),
        _hr(_NAVY, 0.5),
        Paragraph(
            f"I, the undersigned authorised officer of <b>{KORENET_ENTITY}</b>, "
            f"duly appointed under the KoreNation Sovereign Authority and acting in accordance "
            f"with the powers vested by the KoreNation Compliance Bureau, do hereby "
            f"<b>certify and notarise</b> that the document described herein is a true, "
            f"authentic and unaltered digital instrument, bearing valid cryptographic "
            f"attestation under the LICK v7 protocol.",
            BODY_S,
        ),
        Spacer(1, 6),
    ]))

    # Document particulars
    story.append(KeepTogether([
        Paragraph("DOCUMENT PARTICULARS", SECTION_S),
        _hr(_NAVY, 0.5),
        _meta_table([
            ["Certificate No.:", cert_id],
            ["Document Title:", doc_label],
            ["Original Filename:", original_filename],
            ["SHA-256 Digest:", original_sha256],
            ["LICK Hash:", original_lick_hash],
            ["Notarised By:", KORENET_ENTITY],
            ["Notary Authority:", KORENET_COMPETENT_AUTHORITY],
            ["Jurisdiction:", f"{KORENET_COUNTRY} — with multi-jurisdictional reach"],
            ["Date of Notarisation:", ts_human],
            ["System:", KORENET_SYSTEM],
        ]),
        Spacer(1, 8),
    ]))

    # Notarial statement
    story.append(KeepTogether([
        Paragraph("NOTARIAL STATEMENT", SECTION_S),
        _hr(_NAVY, 0.5),
        Paragraph(
            "This certificate affirms that the above-described document:",
            BODY_S,
        ),
        Paragraph(
            "1. Exists as a genuine and authentic digital instrument issued by "
            f"{KORENET_ENTITY} under the KoreNation Sovereign System.",
            BODY_S,
        ),
        Paragraph(
            "2. Has been cryptographically signed using the KoreNation LICK v7 "
            "HMAC-SHA256 protocol, binding the document to the Sovereign Ledger.",
            BODY_S,
        ),
        Paragraph(
            "3. The SHA-256 digest and LICK hash recorded above are immutable "
            "fingerprints of the document at the time of issuance and notarisation.",
            BODY_S,
        ),
        Paragraph(
            "4. This notarisation is issued under the sovereign jurisdiction of the "
            "Republic of South Africa and is recognised by all signatory parties "
            "of the KoreNation Sovereignty Framework.",
            BODY_S,
        ),
        Spacer(1, 8),
    ]))

    # LICK cryptographic attestation
    story.append(KeepTogether([
        Paragraph("LICK CRYPTOGRAPHIC ATTESTATION", SECTION_S),
        _hr(_NAVY, 0.5),
        _meta_table([
            ["Certificate LICK Signature:", lick["signature"]],
            ["Signed At:", lick["signed_at"]],
            ["Payload Digest:", lick["digest"]],
            ["Sign Method:", lick["sign_method"]],
            ["Verification:", "Validate HMAC-SHA256 of canonical JSON payload against KoreNation LICK v7 endpoint."],
        ]),
        Spacer(1, 8),
    ]))

    # Signatory block
    story.append(KeepTogether([
        Paragraph("SIGNATORIES", SECTION_S),
        _hr(_NAVY, 0.5),
        _meta_table([
            ["Signatory 1:", "BW Maiden — Governor, Kore Collective (Pty) Ltd"],
            ["Signatory 2:", "General Benjii — Chief Security & Integrity Officer, KoreNation Military Sovereign Division"],
            ["Notary Public:", "KoreNation Compliance Bureau — Digital Notary"],
            ["DAO:", "Kore Society Sovereign DAO Cooperative"],
            ["Method:", "LICK v7 HMAC-SHA256 / PKI Dual-Attestation"],
            ["Binding:", f"This notarisation is legally binding under the KoreNation Sovereign Framework as of {ts_human}."],
        ]),
        Spacer(1, 6),
    ]))

    # Final declaration
    story.append(_hr(_GOLD, 2.0))
    story.append(Paragraph(
        f"<i>Notarised and sealed under the authority of {KORENET_ENTITY} "
        f"— {KORENET_COUNTRY}. Certificate ID: {cert_id}.</i>",
        ITALIC_S,
    ))

    doc.build(story, onFirstPage=_combined_hf("NOTARISATION CERTIFICATE", cert_id),
              onLaterPages=_hf_factory("NOTARISATION CERTIFICATE", cert_id))

    with open(filepath, "rb") as f:
        pdf_bytes = f.read()
    cert_lick = lick_document_hash(pdf_bytes)
    cert_sha256 = hashlib.sha256(pdf_bytes).hexdigest()

    logger.info("Notarisation Certificate generated: %s", filename)
    return {
        "cert_type": "notarisation",
        "cert_id": cert_id,
        "filename": filename,
        "path": filepath,
        "sha256": cert_sha256,
        "lick_hash": cert_lick,
        "notarised_document": original_filename,
        "issued_at": ts,
        "lick_attestation": lick,
    }


# ---------------------------------------------------------------------------
# APOSTILLE CERTIFICATE  (Hague Convention 1961 format)
# ---------------------------------------------------------------------------

def generate_apostille_certificate(
    doc_label: str,
    original_filename: str,
    original_sha256: str,
    original_lick_hash: str,
    notarisation_cert_id: str,
    notarisation_cert_sha256: str,
    cert_dir: str,
) -> Dict[str, Any]:
    cert_id = _serial("KAP")
    ts = _ts()
    ts_human = _ts_human()
    filename = f"KoreNation_Apostille_{cert_id}.pdf"
    filepath = os.path.join(cert_dir, filename)

    logger.info("Generating Apostille Certificate for %s: %s", doc_label, cert_id)

    payload = {
        "cert_type": "APOSTILLE",
        "cert_id": cert_id,
        "hague_convention": "Convention Abolishing the Requirement of Legalisation for Foreign Public Documents (5 October 1961)",
        "apostilled_document": original_filename,
        "document_sha256": original_sha256,
        "document_lick_hash": original_lick_hash,
        "notarisation_cert_id": notarisation_cert_id,
        "notarisation_cert_sha256": notarisation_cert_sha256,
        "issued_by": KORENET_ENTITY,
        "competent_authority": KORENET_COMPETENT_AUTHORITY,
        "country": KORENET_COUNTRY,
        "issued_at": ts,
        "system": KORENET_SYSTEM,
    }
    lick = lick_sign(payload)

    doc = SimpleDocTemplate(
        filepath, pagesize=A4,
        rightMargin=20 * mm, leftMargin=20 * mm,
        topMargin=28 * mm, bottomMargin=20 * mm,
    )

    story: list = []
    story.extend(_letterhead("APOSTILLE CERTIFICATE"))
    story.append(Spacer(1, 8))

    # Hague Convention title block
    story.append(Paragraph("APOSTILLE", TITLE_S))
    story.append(Paragraph(
        "(Convention de La Haye du 5 octobre 1961)",
        _s("HagueSubtitle", fontSize=10, textColor=colors.HexColor(_GOLD),
           alignment=TA_CENTER, fontName="Helvetica-Oblique", spaceAfter=4),
    ))
    story.append(Paragraph(
        "Convention Abolishing the Requirement of Legalisation for Foreign Public Documents",
        _s("HagueDesc", fontSize=8.5, textColor=colors.HexColor("#4a5568"),
           alignment=TA_CENTER, spaceAfter=10),
    ))
    story.append(_hr())

    # Apostille serial number (prominent display)
    story.append(KeepTogether([
        Paragraph(cert_id, APOSTILLE_NUM_S),
        Paragraph("APOSTILLE CERTIFICATE NUMBER", APOSTILLE_LABEL_S),
        Spacer(1, 6),
    ]))

    # The 10 Hague Convention fields
    story.append(KeepTogether([
        Paragraph("APOSTILLE FIELDS — HAGUE CONVENTION 1961", SECTION_S),
        _hr(_NAVY, 0.5),
        _meta_table([
            ["1.  Country:", KORENET_COUNTRY],
            ["2.  This public document:", f"{doc_label} — {original_filename}"],
            ["3.  Has been signed by:", "BW Maiden (Governor) & General Benjii (Chief Security & Integrity Officer)"],
            ["4.  Acting in the capacity of:", "Sovereign Officers — Kore Collective (Pty) Ltd"],
            ["5.  Bears the seal/stamp of:", f"{KORENET_ENTITY} — KoreNation Sovereign Authority Seal"],
            ["6.  Certified:", f"{KORENET_COUNTRY}, {ts_human}"],
            ["7.  By:", KORENET_COMPETENT_AUTHORITY],
            ["8.  No. (Apostille):", cert_id],
            ["9.  Seal/stamp:", "KoreNation Sovereign Authority Seal (embedded — see letterhead)"],
            ["10. Signature:", f"LICK v7 HMAC-SHA256 — Digital Sovereign Signature ({lick['signature'][:40]}…)"],
        ]),
        Spacer(1, 8),
    ]))

    # Document integrity chain
    story.append(KeepTogether([
        Paragraph("DOCUMENT INTEGRITY CHAIN", SECTION_S),
        _hr(_NAVY, 0.5),
        _meta_table([
            ["Apostille No.:", cert_id],
            ["Apostilled Document:", original_filename],
            ["Document SHA-256:", original_sha256],
            ["Document LICK Hash:", original_lick_hash],
            ["Notarisation Cert No.:", notarisation_cert_id],
            ["Notarisation SHA-256:", notarisation_cert_sha256],
            ["Apostille Issued:", ts_human],
            ["System:", KORENET_SYSTEM],
            ["Jurisdiction:", f"{KORENET_COUNTRY} — with multi-jurisdictional reach"],
        ]),
        Spacer(1, 8),
    ]))

    # Apostille LICK attestation
    story.append(KeepTogether([
        Paragraph("LICK CRYPTOGRAPHIC ATTESTATION", SECTION_S),
        _hr(_NAVY, 0.5),
        _meta_table([
            ["Apostille LICK Signature:", lick["signature"]],
            ["Signed At:", lick["signed_at"]],
            ["Payload Digest:", lick["digest"]],
            ["Sign Method:", lick["sign_method"]],
            ["Verification:", "Validate HMAC-SHA256 of canonical JSON payload against KoreNation LICK v7 endpoint."],
            ["Chain:", f"Apostille → Notarisation ({notarisation_cert_id}) → Original PDF → LICK Sovereign Ledger"],
        ]),
        Spacer(1, 8),
    ]))

    # Apostille declaration
    story.append(KeepTogether([
        Paragraph("APOSTILLE DECLARATION", SECTION_S),
        _hr(_NAVY, 0.5),
        Paragraph(
            f"This Apostille is issued by <b>{KORENET_COMPETENT_AUTHORITY}</b> "
            f"as the competent authority designated under the KoreNation Sovereign Framework, "
            f"acting under the laws of the <b>{KORENET_COUNTRY}</b>.",
            BODY_S,
        ),
        Paragraph(
            "This certificate authenticates the origin of the above-named public document "
            "and is issued in accordance with the Convention of 5 October 1961 (Hague Apostille "
            "Convention). The document has been duly executed by a public official of Kore Collective "
            "(Pty) Ltd, a registered legal entity under the laws of the Republic of South Africa.",
            BODY_S,
        ),
        Paragraph(
            "The cryptographic attestation chain (SHA-256 → LICK Hash → LICK Signature) "
            "provides tamper-evident proof of the document's integrity and authenticity "
            "at the time of issuance and apostillation.",
            BODY_S,
        ),
        Spacer(1, 8),
    ]))

    story.append(_hr(_GOLD, 2.0))
    story.append(Paragraph(
        f"<i>Apostilled and sealed under the authority of {KORENET_ENTITY} "
        f"— {KORENET_COUNTRY}. Apostille No.: {cert_id}. "
        f"Linked Notarisation: {notarisation_cert_id}.</i>",
        ITALIC_S,
    ))

    doc.build(story, onFirstPage=_combined_hf("APOSTILLE CERTIFICATE", cert_id),
              onLaterPages=_hf_factory("APOSTILLE CERTIFICATE", cert_id))

    with open(filepath, "rb") as f:
        pdf_bytes = f.read()
    cert_lick = lick_document_hash(pdf_bytes)
    cert_sha256 = hashlib.sha256(pdf_bytes).hexdigest()

    logger.info("Apostille Certificate generated: %s", filename)
    return {
        "cert_type": "apostille",
        "cert_id": cert_id,
        "filename": filename,
        "path": filepath,
        "sha256": cert_sha256,
        "lick_hash": cert_lick,
        "apostilled_document": original_filename,
        "notarisation_cert_id": notarisation_cert_id,
        "issued_at": ts,
        "lick_attestation": lick,
    }


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------

def main():
    CERT_DIR.mkdir(parents=True, exist_ok=True)

    if not MANIFEST_PATH.exists():
        raise FileNotFoundError(
            f"Manifest not found: {MANIFEST_PATH}\n"
            "Run generate_sovereignty_proof.py first."
        )

    with open(MANIFEST_PATH, "r", encoding="utf-8") as f:
        manifest = json.load(f)

    docs = manifest.get("documents", {})
    if not docs:
        raise ValueError("No documents found in manifest.")

    register: Dict[str, Any] = {
        "generator": "KoreNation Notarisation & Apostille Generator v7.7.7",
        "generated_at": _ts(),
        "source_manifest": str(MANIFEST_PATH),
        "certificates": {},
    }

    logger.info("=" * 72)
    logger.info("KoreNation Notarisation & Apostille Generator v7.7.7")
    logger.info("Output: %s", CERT_DIR)
    logger.info("=" * 72)

    # Human-readable document labels
    doc_labels = {
        "compliance_attestation": "Compliance Attestation",
        "self_sovereign_declaration": "Self-Sovereign Declaration",
        "technical_sovereignty_audit": "Technical Sovereignty Audit Report",
    }

    for doc_key, doc_info in docs.items():
        label = doc_labels.get(doc_key, doc_key.replace("_", " ").title())
        orig_filename = Path(doc_info["path"]).name
        orig_sha256 = doc_info["sha256"]
        orig_lick = doc_info["lick_hash"]

        # 1. Notarisation Certificate
        notarisation = generate_notarisation_certificate(
            doc_label=label,
            original_filename=orig_filename,
            original_sha256=orig_sha256,
            original_lick_hash=orig_lick,
            cert_dir=str(CERT_DIR),
        )

        # 2. Apostille Certificate (references the notarisation)
        apostille = generate_apostille_certificate(
            doc_label=label,
            original_filename=orig_filename,
            original_sha256=orig_sha256,
            original_lick_hash=orig_lick,
            notarisation_cert_id=notarisation["cert_id"],
            notarisation_cert_sha256=notarisation["sha256"],
            cert_dir=str(CERT_DIR),
        )

        register["certificates"][doc_key] = {
            "source_document": orig_filename,
            "notarisation": notarisation,
            "apostille": apostille,
        }

    # Sign the register itself with LICK
    reg_payload = {k: v for k, v in register.items() if k != "lick_attestation"}
    register["lick_attestation"] = lick_sign(reg_payload)

    with open(REGISTER_PATH, "w", encoding="utf-8") as f:
        json.dump(register, f, indent=2, default=str)

    logger.info("=" * 72)
    logger.info("ALL CERTIFICATES GENERATED SUCCESSFULLY")
    for doc_key, certs in register["certificates"].items():
        logger.info("  %s:", doc_key)
        logger.info("    notarisation : %s", certs["notarisation"]["filename"])
        logger.info("    apostille    : %s", certs["apostille"]["filename"])
    logger.info("  register: %s", REGISTER_PATH.name)
    logger.info("=" * 72)


if __name__ == "__main__":
    main()
