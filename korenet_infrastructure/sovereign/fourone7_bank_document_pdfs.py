"""Bank-branded stamped & sealed PDFs for 4ONE7 sovereign bank documents."""

from __future__ import annotations

import hashlib
import io
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from korenet_infrastructure.sovereign.fourone7_bank_bridge import (
    RECEIVER_CORE_DOCUMENT_TYPES,
    SENDER_CORE_DOCUMENT_TYPES,
)

try:
    import qrcode
    from reportlab.lib import colors
    from reportlab.lib.enums import TA_CENTER
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
    from reportlab.lib.units import mm
    from reportlab.platypus import (
        Image as RLImage,
        Paragraph,
        Preformatted,
        SimpleDocTemplate,
        Spacer,
        Table,
        TableStyle,
    )
    from reportlab.lib.utils import ImageReader

    REPORTLAB_AVAILABLE = True
except ImportError:
    REPORTLAB_AVAILABLE = False

CORE_DOC_LABELS = {
    "mt900Confirmation": "MT900 Confirmation of Debit",
    "mt910Confirmation": "MT910 Confirmation of Credit",
    "mt910PayrollConfirmation": "MT910 Confirmation of Credit — Payroll (Stamped & Sealed, Receiving Bank)",
    "mt950Statement": "MT950 Statement Message",
    "mt950PayrollStatement": "MT950 Statement Message — Payroll T+0 (Stamped & Sealed, Receiving Bank)",
    "outboundPaymentConfirmation": "Outbound Payment Confirmation",
    "inboundSettlementConfirmation": "Inbound Credit Settlement Confirmation",
    "settlementConfirmation": "Settlement Confirmation",
    "statementExtract": "Statement Extract",
    "proofOfPayment": "Proof of Payment",
    "mt103Confirmation": "MT103 SWIFT Confirmation",
    "ackReply": "Bank ACK Reply",
    "pain001Initiation": "PAIN.001.001.09 - Official Customer Copy",
    "pain002Status": "PAIN.002.001.10 - Official Customer Copy",
    "pacs008Instruction": "PACS.008.001.08 - Official Customer Copy",
    "pacs002Status": "PACS.002.001.10 - Official Customer Copy",
}

ISO_MESSAGE_LABELS = {
    "pain001": "PAIN.001.001.09 - Official Customer Copy",
    "pain002": "PAIN.002.001.10 - Official Customer Copy",
    "pacs008": "PACS.008.001.08 - Official Customer Copy",
    "pacs002": "PACS.002.001.10 - Official Customer Copy",
}

BANK_PROFILES: Dict[str, Dict[str, str]] = {
    "FNB-SA-ZA": {
        "name": "First National Bank",
        "legal": "FirstRand Bank Limited (trading as FNB)",
        "color": "#00856A",
        "swift": "FIRNZAJJ",
        "regulator": "South African Reserve Bank / PASA",
    },
    "LLOYDS-UK-EU": {
        "name": "Lloyds Bank plc",
        "legal": "Lloyds Banking Group",
        "color": "#006A4D",
        "swift": "LOYDGB2L",
        "regulator": "PRA / FCA (UK)",
    },
    "CORRESPONDENT-GENERIC": {
        "name": "Correspondent Banking Services",
        "legal": "SWIFT Correspondent Network",
        "color": "#1B365D",
        "swift": "",
        "regulator": "SWIFT / ISO 20022",
    },
}


def _profile(data: Dict[str, Any]) -> Dict[str, str]:
    key = (data.get("bankConnector") or "CORRESPONDENT-GENERIC").upper()
    for k, v in BANK_PROFILES.items():
        if k in key or key in k:
            return v
    bic = (data.get("accountBic") or data.get("accountOwnerBic") or "").upper()
    if "FIRNZAJ" in bic:
        return BANK_PROFILES["FNB-SA-ZA"]
    if "LOYDGB" in bic:
        return BANK_PROFILES["LLOYDS-UK-EU"]
    return BANK_PROFILES["CORRESPONDENT-GENERIC"]


def _qr_payload(doc_type: str, data: Dict[str, Any], side: str = "") -> str:
    seal = data.get("sovereignSeal") or {}
    payload = {
        "service": "KoreNet-BankBridge",
        "documentType": doc_type,
        "documentId": data.get("documentId", ""),
        "messageType": data.get("messageType", doc_type),
        "bankSide": data.get("bankSide", side),
        "uetr": data.get("uetr", ""),
        "koreId": data.get("koreId", ""),
        "sealId": seal.get("sealId", ""),
        "sealHash": seal.get("sealHash", ""),
        "issuedAt": data.get("issuedAt", ""),
        "verify": "https://api.korenet.cloud/api/v1/bankbridge/verify",
    }
    return json.dumps(payload, separators=(",", ":"))


def _iso_qr_payload(message_key: str, evidence: Dict[str, Any], extra: Dict[str, Any]) -> str:
    payload = {
        "service": "KoreNet-4ONE7",
        "message": message_key,
        "uetr": evidence.get("uetr") or extra.get("uetr", ""),
        "canonical_sha256": extra.get("canonical_sha256", ""),
        "lick_signature_hex": extra.get("lick_signature_hex", ""),
        "evidence": evidence,
        "verify": "https://api.korenet.cloud/api/v1/bankbridge/verify",
    }
    return json.dumps(payload, separators=(",", ":"))


def _flatten_rows(data: Dict[str, Any], skip: Tuple[str, ...] = ("sovereignSeal",)) -> List[List[str]]:
    rows: List[List[str]] = []
    priority_keys = (
        ("From Account", data.get("senderAccountNumber") or data.get("senderAccount") or data.get("debtorAccount")),
        ("To Account", data.get("beneficiaryAccountNumber") or data.get("beneficiaryAccount") or data.get("creditorAccount") or data.get("accountId") or data.get("perspectiveAccount")),
    )
    for label, val in priority_keys:
        if val:
            rows.append([label, str(val)])
    for key, val in sorted(data.items()):
        if key in skip:
            continue
        if key in {
            "senderAccountNumber",
            "senderAccount",
            "debtorAccount",
            "beneficiaryAccountNumber",
            "beneficiaryAccount",
            "creditorAccount",
            "accountId",
            "perspectiveAccount",
        }:
            continue
        if isinstance(val, (dict, list)):
            val = json.dumps(val, indent=0)
        rows.append([str(key), str(val)])
    seal = data.get("sovereignSeal")
    if isinstance(seal, dict):
        for sk, sv in sorted(seal.items()):
            rows.append([f"seal.{sk}", str(sv)])
    return rows


def _draw_header_footer(canvas, doc, profile: Dict[str, str], title: str, copy_label: str):
    canvas.saveState()
    w, h = A4
    brand = colors.HexColor(profile["color"])
    canvas.setFillColor(brand)
    canvas.rect(0, h - 52, w, 52, fill=1, stroke=0)
    canvas.setFillColor(colors.white)
    canvas.setFont("Helvetica-Bold", 14)
    canvas.drawString(20, h - 28, profile["name"])
    canvas.setFont("Helvetica", 8)
    canvas.drawString(20, h - 42, profile["legal"])
    canvas.setFont("Helvetica-Bold", 9)
    canvas.drawRightString(w - 20, h - 28, copy_label)
    canvas.setFont("Helvetica", 8)
    canvas.drawRightString(w - 20, h - 42, title[:72])
    canvas.setFillColor(brand)
    canvas.rect(0, 0, w, 28, fill=1, stroke=0)
    canvas.setFillColor(colors.white)
    canvas.setFont("Helvetica", 7)
    canvas.drawString(
        20,
        10,
        f"STAMPED & SEALED | {profile.get('regulator', '')} | SWIFT {profile.get('swift', '')}",
    )
    canvas.drawRightString(w - 20, 10, f"Page {doc.page}")
    canvas.restoreState()


def generate_bank_document_pdf(
    *,
    doc_label: str,
    data: Dict[str, Any],
    output_path: Path,
    side: str = "",
    copy_label: str = "OFFICIAL CUSTOMER COPY",
    extra_body: Optional[str] = None,
    qr_text: Optional[str] = None,
) -> Optional[str]:
    if not REPORTLAB_AVAILABLE:
        return None

    profile = _profile(data)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    qr_text = qr_text or _qr_payload(doc_label, data, side)

    doc = SimpleDocTemplate(
        str(output_path),
        pagesize=A4,
        rightMargin=18 * mm,
        leftMargin=18 * mm,
        topMargin=62 * mm,
        bottomMargin=38 * mm,
    )
    styles = getSampleStyleSheet()
    title_style = ParagraphStyle(
        "Title",
        parent=styles["Heading1"],
        fontSize=14,
        alignment=TA_CENTER,
        textColor=colors.HexColor(profile["color"]),
    )
    sub_style = ParagraphStyle(
        "Sub",
        parent=styles["Normal"],
        fontSize=9,
        alignment=TA_CENTER,
    )
    cell_style = ParagraphStyle("Cell", parent=styles["Normal"], fontSize=8, leading=10)

    story: List[Any] = []
    story.append(Paragraph(f"<b>{doc_label}</b>", title_style))
    story.append(
        Paragraph(
            f"Document ID: {data.get('documentId', 'N/A')} | UETR: {data.get('uetr', 'N/A')}",
            sub_style,
        )
    )
    story.append(Spacer(1, 8))

    try:
        qr_img = qrcode.make(qr_text)
        buf = io.BytesIO()
        qr_img.save(buf, format="PNG")
        buf.seek(0)
        story.append(RLImage(ImageReader(buf), width=52 * mm, height=52 * mm))
        story.append(Paragraph("QR code - scan to verify message authenticity & sovereign seal", sub_style))
        story.append(Spacer(1, 8))
    except Exception:
        pass

    rows = [[Paragraph("<b>Field</b>", cell_style), Paragraph("<b>Value</b>", cell_style)]]
    for label, value in _flatten_rows(data):
        rows.append([Paragraph(label, cell_style), Paragraph(value.replace("\r\n", "<br/>"), cell_style)])

    table = Table(rows, colWidths=[55 * mm, 115 * mm])
    table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor(profile["color"])),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("GRID", (0, 0), (-1, -1), 0.25, colors.grey),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.whitesmoke, colors.white]),
            ]
        )
    )
    story.append(table)

    if extra_body:
        story.append(Spacer(1, 10))
        story.append(Paragraph("<b>Message payload</b>", title_style))
        story.append(Spacer(1, 4))
        story.append(Preformatted(extra_body[:12000], styles["Code"]))

    seal = data.get("sovereignSeal") or {}
    if seal:
        story.append(Spacer(1, 10))
        story.append(
            Paragraph(
                f"<b>SOVEREIGN SEAL:</b> {seal.get('status', '')} | "
                f"{seal.get('authority', '')} | {seal.get('sealId', '')}",
                sub_style,
            )
        )

    def _hf(canvas, d):
        _draw_header_footer(canvas, d, profile, doc_label, copy_label)

    doc.build(story, onFirstPage=_hf, onLaterPages=_hf)
    return str(output_path)


def generate_iso_message_pdf(
    *,
    message_key: str,
    label: str,
    evidence: Dict[str, Any],
    envelope: Dict[str, Any],
    output_path: Path,
    body_text: Optional[str] = None,
) -> Optional[str]:
    data: Dict[str, Any] = {
        "documentId": envelope.get("canonical_sha256", "")[:16].upper(),
        "messageType": message_key.upper(),
        "uetr": evidence.get("uetr", ""),
        "koreId": evidence.get("koreId", "KORE-TXN-190526/45362728-8B8A"),
        "bankConnector": "FNB-SA-ZA",
        "issuedAt": datetime.now(timezone.utc).isoformat(),
        "status": evidence.get("status_code") or evidence.get("mode") or "SEALED",
        "lickSignature": envelope.get("lick_signature_hex", ""),
        "canonicalSha256": envelope.get("canonical_sha256", ""),
    }
    for k, v in evidence.items():
        if k not in data:
            data[k] = v
    data["sovereignSeal"] = {
        "sealId": f"SEAL-ISO-{data['documentId']}",
        "authority": "KoreNet Sovereign Authority",
        "status": "STAMPED_AND_SEALED",
        "sealHash": hashlib.sha256(
            json.dumps(envelope, sort_keys=True).encode()
        ).hexdigest(),
        "lickVersion": "V6",
        "quantumHandshake": "QU.E.S.T-v1.0.0",
    }
    qr = _iso_qr_payload(message_key, evidence, envelope)
    return generate_bank_document_pdf(
        doc_label=label,
        data=data,
        output_path=output_path,
        copy_label="OFFICIAL CUSTOMER COPY",
        extra_body=body_text,
        qr_text=qr,
    )


def _doc_slug(doc_key: str) -> str:
    return (
        doc_key.replace("Confirmation", "_confirm")
        .replace("Statement", "_stmt")
        .replace("Status", "_status")
        .replace("Initiation", "_initiation")
        .replace("Instruction", "_instruction")
        .replace("OfPayment", "OfPayment")
    )


def _resolve_side_json(bank_docs_dir: Path, side_name: str, json_name: str) -> Optional[Path]:
    for candidate in (
        bank_docs_dir / side_name / json_name,
        bank_docs_dir / "core" / side_name / json_name,
    ):
        if candidate.is_file():
            return candidate
    return None


def generate_pdfs_from_bilateral_index(bank_docs_dir: Path) -> Dict[str, Any]:
    """Generate PDFs for all retrieved bank docs listed in BILATERAL_INDEX_*.json."""
    index_files = sorted(bank_docs_dir.glob("BILATERAL_INDEX_*.json"))
    if not index_files:
        return {"ok": False, "error": "No BILATERAL_INDEX_*.json", "pdfs": []}

    index = json.loads(index_files[-1].read_text(encoding="utf-8"))
    ts = index_files[-1].stem.replace("BILATERAL_INDEX_", "")
    pdf_dir = bank_docs_dir / "pdf" / ts
    pdf_dir.mkdir(parents=True, exist_ok=True)
    generated: List[str] = []

    for side_name, side_files in (index.get("sides") or index.get("coreSides") or {}).items():
        copy = "ORDERING BANK CUSTOMER COPY" if side_name == "sender" else "BENEFICIARY BANK CUSTOMER COPY"
        for doc_key, files in side_files.items():
            if doc_key not in CORE_DOC_LABELS:
                continue
            json_name = files.get("json")
            if not json_name:
                continue
            json_path = _resolve_side_json(bank_docs_dir, side_name, json_name)
            if not json_path:
                continue
            data = json.loads(json_path.read_text(encoding="utf-8"))
            label = CORE_DOC_LABELS[doc_key]
            slug = _doc_slug(doc_key)
            pdf_name = f"{side_name}_{slug}_STAMPED_SEALED_{ts}.pdf"
            extra = None
            if doc_key == "mt950Statement" and data.get("swiftFinBlock"):
                extra = str(data["swiftFinBlock"])
            elif data.get("iso20022Xml"):
                extra = str(data["iso20022Xml"])
            elif doc_key in ("pain002Status", "pacs008Instruction", "pacs002Status"):
                extra = json.dumps(data, indent=2)
            path = generate_bank_document_pdf(
                doc_label=label,
                data=data,
                output_path=pdf_dir / pdf_name,
                side=side_name,
                copy_label=copy,
                extra_body=extra,
            )
            if path:
                generated.append(path)

    summary = {
        "ok": bool(generated),
        "pdf_dir": str(pdf_dir),
        "count": len(generated),
        "pdfs": generated,
        "timestamp": ts,
    }
    (pdf_dir / f"PDF_GENERATION_SUMMARY_{ts}.json").write_text(
        json.dumps(summary, indent=2), encoding="utf-8"
    )
    return summary


def generate_iso_pdfs_from_runbook(runbook_dir: Path) -> Dict[str, Any]:
    """Generate ISO message customer-copy PDFs from runbook evidence JSON/XML."""
    ts = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
    pdf_dir = runbook_dir / "bank_documents" / "pdf" / f"iso_messages_{ts}"
    pdf_dir.mkdir(parents=True, exist_ok=True)
    generated: List[str] = []

    pain_xml = runbook_dir / "pain001_initiation.xml"
    pain_body = pain_xml.read_text(encoding="utf-8") if pain_xml.is_file() else None

    mapping = [
        ("pain001", "pain-transmitted-*.json", ISO_MESSAGE_LABELS["pain001"], pain_body),
        ("pain002", "pain002-ack-*.json", ISO_MESSAGE_LABELS["pain002"], None),
        ("pacs008", "pacs008-derived-*.json", ISO_MESSAGE_LABELS["pacs008"], None),
        ("pacs002", "pacs002-settlement-*.json", ISO_MESSAGE_LABELS["pacs002"], None),
    ]

    for key, pattern, label, body in mapping:
        matches = sorted(runbook_dir.glob(pattern))
        if not matches:
            continue
        envelope = json.loads(matches[-1].read_text(encoding="utf-8"))
        evidence = envelope.get("evidence") or envelope
        if isinstance(evidence, dict) and isinstance(evidence.get("evidence"), dict):
            evidence = evidence["evidence"]
        pdf_path = pdf_dir / f"{key.upper()}_OFFICIAL_CUSTOMER_COPY_{ts}.pdf"
        path = generate_iso_message_pdf(
            message_key=key,
            label=label,
            evidence=evidence if isinstance(evidence, dict) else {},
            envelope=envelope,
            output_path=pdf_path,
            body_text=body if key == "pain001" else json.dumps(evidence, indent=2),
        )
        if path:
            generated.append(path)

    summary = {
        "ok": bool(generated),
        "pdf_dir": str(pdf_dir),
        "count": len(generated),
        "pdfs": generated,
    }
    (pdf_dir / f"ISO_PDF_SUMMARY_{ts}.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    return summary


def generate_full_runbook_pdf_pack(runbook_dir: Path) -> Dict[str, Any]:
    bank_docs = runbook_dir / "bank_documents"
    core = generate_pdfs_from_bilateral_index(bank_docs) if bank_docs.is_dir() else {"pdfs": []}
    iso = generate_iso_pdfs_from_runbook(runbook_dir)
    all_pdfs = list(core.get("pdfs") or []) + list(iso.get("pdfs") or [])
    summary = {
        "runbook_dir": str(runbook_dir),
        "total_pdfs": len(all_pdfs),
        "core_bank_documents": core,
        "iso_messages": iso,
        "pdfs": all_pdfs,
    }
    out = runbook_dir / "BANK_DOCUMENT_PDF_PACK_SUMMARY.json"
    out.write_text(json.dumps(summary, indent=2), encoding="utf-8")
    return summary
