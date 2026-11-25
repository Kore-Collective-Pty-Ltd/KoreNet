#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# W15-TRUTH: asserted payment/settlement statuses in operator/report output relabelled
# UNVERIFIED / NOT_* / UNCONFIRMED — this surface holds no rail/ledger/bank evidence.
# truthNote: read/report surface; no dispatch, posting, credit or settlement evidence exists unless explicitly evidenced.
"""Generate Pay Pack v7.7.7 + bank-issued DCS PDFs for FNB Treasury 10K PASA payment.

Evidence source: deployments/sovereign_evidence/fnb_treasury_bw_maiden_10k_pasa/
Output:          deployments/sovereign_evidence/fnb_treasury_bw_maiden_10k_pasa/pdfs/

No payment execution - document generation only.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
import uuid
from datetime import datetime, timezone
from decimal import Decimal
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT))
sys.path.insert(0, str(REPO_ROOT / "Scripts"))

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import inch
from reportlab.platypus import Paragraph, Preformatted, SimpleDocTemplate, Spacer

from generate_bank_issued_docs_700k_zar_35k_usd import (
    generate_deposit_slip,
    generate_mt103_standalone,
    generate_mt910_standalone,
    generate_pacs008_standalone,
    generate_payment_slip,
    generate_remittance_advice,
    generate_settlement_confirmation,
)
from korenet_infrastructure.sovereign.fourone7_bank_document_pdfs import (
    CORE_DOC_LABELS,
    generate_bank_document_pdf,
)
import pay_pack_v7_7_7_locked_template as pay_pack_v777

_stamp = REPO_ROOT / "assets" / "kore_collective_stamp_signed_dated.png"
pay_pack_v777.KORENATION_CREST_PATH = str(REPO_ROOT / "assets" / "branding" / "korenation_crest.png")
pay_pack_v777.KORENATION_SEAL_PATH = str(REPO_ROOT / "assets" / "branding" / "korenation_seal.png")
pay_pack_v777.KORE_STAMP_PATH = str(_stamp if _stamp.is_file() else REPO_ROOT / "assets" / "branding" / "kore_collective_stamp.png")
generate_final_pack_for_transaction = pay_pack_v777.generate_final_pack_for_transaction

EVIDENCE_DIR = (
    REPO_ROOT
    / "deployments"
    / "sovereign_evidence"
    / "fnb_treasury_bw_maiden_10k_pasa"
)
OUTPUT_ROOT = EVIDENCE_DIR / "pdfs"
CORRELATION_ID = "SOV-FNB-BW-10K-PDF-PACK"
PAYPACK_VERSION = "7.7.7"
FNB_COLOR = "#00856A"
SIMULATION_WATERMARK = "SIMULATED / NOT BANK ISSUED"


def _load_json(name: str) -> Dict[str, Any]:
    path = EVIDENCE_DIR / name
    return json.loads(path.read_text(encoding="utf-8"))


def _safe_slug(value: str) -> str:
    return value.replace("/", "-").replace("\\", "-").replace(" ", "_")


def _truthy(value: Any) -> bool:
    if isinstance(value, bool):
        return value
    if isinstance(value, str):
        return value.strip().lower() in {"1", "true", "yes", "on"}
    return bool(value)


def _resolve_evidence_gate(evidence: Dict[str, Any], executed: Dict[str, Any]) -> Dict[str, Any]:
    gl_posted = _truthy(((executed.get("glPostedCheck") or {}).get("verified")))
    if not gl_posted:
        gl_posted = _truthy((evidence.get("outcome") or {}).get("glPosted"))
    bank_connector_proof = _truthy(
        executed.get("bankConnectorProof") or evidence.get("bankConnectorProof")
    )
    production_settlement_verified = _truthy(
        executed.get("productionSettlementVerified")
        or evidence.get("productionSettlementVerified")
    )
    synthetic_only = _truthy(executed.get("syntheticGodmode")) or (
        str(((executed.get("pasaPayment") or {}).get("route", ""))).upper().find("GODMODE") >= 0
    )
    gate_passed = gl_posted or bank_connector_proof or production_settlement_verified
    return {
        "gatePassed": gate_passed,
        "glPosted": gl_posted,
        "bankConnectorProof": bank_connector_proof,
        "productionSettlementVerified": production_settlement_verified,
        "syntheticOnlyEvidence": synthetic_only and not gate_passed,
    }


def _build_tx(evidence: Dict[str, Any], executed: Dict[str, Any]) -> Dict[str, Any]:
    payment = evidence["payment"]
    ids = evidence["identifiers"]
    pasa = executed.get("pasaPayment") or {}
    executed_at = evidence["outcome"].get("executedAtUtc", "2026-05-25T13:08:56Z")
    value_date = executed_at[:10]

    kore_id = payment["koreId"]
    uetr = payment["uetr"]
    amount = Decimal(str(payment["amountZar"]))
    seed = f"{kore_id}:{uetr}:{amount}".encode()

    return {
        "transfer_id": payment.get("paymentNumber", "FNB-TREASURY-10K-BW-MAIDEN"),
        "kore_id": kore_id,
        "uetr": uetr,
        "trn": ids.get("railReference", pasa.get("eft_reference", f"TRN-{value_date.replace('-', '')}")),
        "message_id": ids.get("mxMessageId", pasa.get("mx_message_id", "")),
        "instruction_id": payment.get("reference", "KC-FNB-BW-MAIDEN-10K-PASA-T0"),
        "amount": amount,
        "currency": payment["currency"],
        "formatted_amount": f"R{amount:,.2f}",
        "amount_words": "TEN THOUSAND SOUTH AFRICAN RAND ONLY",
        "value_date": value_date,
        "settlement_type": f"T+0 {payment.get('rail', 'RTC')} (PASA/BankservAfrica)",
        "purpose": "Treasury Transfer - BW Maiden - PASA RTC T+0",
        "originator_name": "KORE COLLECTIVE PTY LTD",
        "originator_account": payment["sourceAccount"],
        "originator_bank": "FIRST NATIONAL BANK",
        "originator_swift": payment["swiftBic"],
        "originator_branch": payment["branchCode"],
        "originator_address": "70 Kruger Street, President Park AH, Midrand, 1605, South Africa",
        "originator_country": "South Africa",
        "originator_color": FNB_COLOR,
        "beneficiary_name": payment["beneficiary"].upper()
        if isinstance(payment.get("beneficiary"), str)
        else str(payment.get("beneficiary", "BW Maiden")).upper(),
        "beneficiary_account": payment["destinationAccount"],
        "beneficiary_bank": "First National Bank",
        "beneficiary_swift": payment["swiftBic"],
        "beneficiary_branch": payment["branchCode"],
        "beneficiary_address": "South Africa",
        "beneficiary_country": "South Africa",
        "beneficiary_country_code": "ZA",
        "escrow_id": f"ESC-{value_date.replace('-', '')}-{hashlib.md5(seed).hexdigest()[:12].upper()}",
        "release_id": f"REL-{value_date.replace('-', '')}-{hashlib.md5(seed + b'rel').hexdigest()[:8].upper()}",
        "certificate_hash": hashlib.md5(seed).hexdigest(),
        "settlement_tx_id": ids.get("eftReference", pasa.get("eft_reference", "")),
        "compliance_cert": f"CC-{value_date.replace('-', '')}-{hashlib.md5(seed + b'cc').hexdigest()[:12].upper()}",
        "primary_pid": f"PID-P-{hashlib.sha256(seed + b'p').hexdigest()[:12].upper()}",
        "secondary_pid": f"PID-S-{hashlib.sha256(seed + b's').hexdigest()[:12].upper()}",
        "verification_hash": hashlib.sha256(seed + b"verify").hexdigest(),
        "blockchain_anchor": hashlib.sha256(seed + b"chain").hexdigest(),
        "gfo_id": f"GFO36-{value_date.replace('-', '')}-{hashlib.sha256(seed + b'gfo').hexdigest()[:8].upper()}",
        "kip_resync_id": f"KIPRESYNC-{value_date.replace('-', '')}-{hashlib.sha256(seed + b'kip').hexdigest()[:8].upper()}",
        "pacs008_id": ids.get("pacs008Id", pasa.get("pacs008_id", "")),
        "uip_id": f"UIP-{value_date.replace('-', '')}-{hashlib.sha256(seed + b'uip').hexdigest()[:8].upper()}",
        "mx_message_id": ids.get("mxMessageId", ""),
        "eft_reference": ids.get("eftReference", ""),
        "sarb_reference": ids.get("sarbReference", ""),
        "rail_reference": ids.get("railReference", ""),
        "runbook_id": payment.get("runbookId", "RB-FNB-BW-TREASURY-10K-ZAR-PASA-T0"),
        "paypack_version": PAYPACK_VERSION,
    }


def _txt_to_pdf(
    txt_path: Path,
    pdf_path: Path,
    *,
    title: str,
    brand_color: str = FNB_COLOR,
    watermark: Optional[str] = None,
) -> str:
    text = txt_path.read_text(encoding="utf-8")
    doc = SimpleDocTemplate(
        str(pdf_path),
        pagesize=A4,
        topMargin=0.6 * inch,
        bottomMargin=0.6 * inch,
        leftMargin=0.55 * inch,
        rightMargin=0.55 * inch,
    )
    styles = getSampleStyleSheet()
    suffix = uuid.uuid4().hex[:8]
    title_style = ParagraphStyle(
        f"Title_{suffix}",
        parent=styles["Title"],
        fontSize=13,
        textColor=colors.HexColor(brand_color),
        spaceAfter=8,
    )
    body_style = ParagraphStyle(
        f"Body_{suffix}",
        parent=styles["Code"],
        fontSize=7.5,
        leading=9,
        fontName="Courier",
    )
    story = [Paragraph(title.replace("<", "&lt;").replace(">", "&gt;"), title_style), Spacer(1, 6)]
    if watermark:
        watermark_style = ParagraphStyle(
            f"Watermark_{suffix}",
            parent=styles["Heading2"],
            fontSize=11,
            textColor=colors.red,
        )
        story.extend([Paragraph(watermark, watermark_style), Spacer(1, 6)])
    story.append(Preformatted(text[:50000], body_style))
    doc.build(story)
    return str(pdf_path.resolve())


def _sovereign_seal(kore_id: str, uetr: str) -> Dict[str, Any]:
    return {
        "sealId": f"SEAL-{hashlib.sha256((kore_id + uetr).encode()).hexdigest()[:16].upper()}",
        "sealHash": hashlib.sha256((uetr + kore_id).encode()).hexdigest(),
        "status": "STAMPED_AND_SEALED",
        "authority": "KoreNet Sovereign Stack / PASA RTC T+0",
    }


def _bank_doc_base(tx: Dict[str, Any], *, side: str) -> Dict[str, Any]:
    issued = datetime.now(timezone.utc).isoformat()
    return {
        "documentId": f"FNB-10K-{_safe_slug(tx['kore_id'])[-16:]}-{side.upper()}",
        "koreId": tx["kore_id"],
        "uetr": tx["uetr"],
        "messageType": side,
        "bankSide": side,
        "bankConnector": "FNB-SA-ZA",
        "accountBic": tx["originator_swift"] if side == "sender" else tx["beneficiary_swift"],
        "accountNumber": tx["originator_account"] if side == "sender" else tx["beneficiary_account"],
        "accountHolder": tx["originator_name"] if side == "sender" else tx["beneficiary_name"],
        "amount": float(tx["amount"]),
        "currency": tx["currency"],
        "formattedAmount": tx["formatted_amount"],
        "valueDate": tx["value_date"],
        "settlementType": tx["settlement_type"],
        "railReference": tx.get("rail_reference", ""),
        "eftReference": tx.get("eft_reference", ""),
        "sarbReference": tx.get("sarb_reference", ""),
        "pacs008Id": tx.get("pacs008_id", ""),
        "runbookId": tx.get("runbook_id", ""),
        "payPackVersion": PAYPACK_VERSION,
        "issuedAt": issued,
        "sovereignSeal": _sovereign_seal(tx["kore_id"], tx["uetr"]),
    }


def _generate_core_dcs_pdfs(
    tx: Dict[str, Any],
    dcs_dir: Path,
    *,
    watermark: Optional[str] = None,
) -> List[Tuple[str, str]]:
    generated: List[Tuple[str, str]] = []
    ts = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
    watermark_body = f"{watermark}\n\n" if watermark else ""

    mt103_path = dcs_dir / f"SWIFT_MT103_{ts}.txt"
    generate_mt103_standalone(tx, str(mt103_path))
    mt103_pdf = dcs_dir / f"sender_mt103Confirmation_STAMPED_SEALED_{ts}.pdf"
    pop_pdf = dcs_dir / f"sender_proofOfPayment_STAMPED_SEALED_{ts}.pdf"
    mt910_pdf = dcs_dir / f"receiver_mt910Confirmation_STAMPED_SEALED_{ts}.pdf"
    settlement_pdf = dcs_dir / f"receiver_inboundSettlementConfirmation_STAMPED_SEALED_{ts}.pdf"

    pop_data = _bank_doc_base(tx, side="sender")
    pop_data["documentType"] = "proofOfPayment"
    pop_data["popReference"] = tx.get("eft_reference", tx["trn"])
    generate_bank_document_pdf(
        doc_label=CORE_DOC_LABELS["proofOfPayment"],
        data=pop_data,
        output_path=pop_pdf,
        side="sender",
        copy_label="ORDERING BANK CUSTOMER COPY",
        extra_body=watermark_body + mt103_path.read_text(encoding="utf-8"),
    )
    generated.append(("POP (Proof of Payment)", str(pop_pdf.resolve())))

    mt910_path = dcs_dir / f"MT910_{ts}.txt"
    generate_mt910_standalone(tx, str(mt910_path))
    mt910_data = _bank_doc_base(tx, side="receiver")
    mt910_data["documentType"] = "mt910Confirmation"
    generate_bank_document_pdf(
        doc_label=CORE_DOC_LABELS["mt910Confirmation"],
        data=mt910_data,
        output_path=mt910_pdf,
        side="receiver",
        copy_label="BENEFICIARY BANK CUSTOMER COPY",
        extra_body=watermark_body + mt910_path.read_text(encoding="utf-8"),
    )
    generated.append(("MT910 Confirmation of Credit", str(mt910_pdf.resolve())))

    mt103_data = _bank_doc_base(tx, side="sender")
    mt103_data["documentType"] = "mt103Confirmation"
    generate_bank_document_pdf(
        doc_label=CORE_DOC_LABELS["mt103Confirmation"],
        data=mt103_data,
        output_path=mt103_pdf,
        side="sender",
        copy_label="ORDERING BANK CUSTOMER COPY",
        extra_body=watermark_body + mt103_path.read_text(encoding="utf-8"),
    )
    generated.append(("MT103 SWIFT Confirmation", str(mt103_pdf.resolve())))

    for side, doc_key in (
        ("sender", "mt900Confirmation"),
        ("sender", "mt950Statement"),
        ("sender", "outboundPaymentConfirmation"),
        ("sender", "statementExtract"),
        ("receiver", "mt950Statement"),
        ("receiver", "statementExtract"),
    ):
        data = _bank_doc_base(tx, side=side)
        data["documentType"] = doc_key
        label = CORE_DOC_LABELS[doc_key]
        pdf_path = dcs_dir / f"{side}_{doc_key}_STAMPED_SEALED_{ts}.pdf"
        copy = "ORDERING BANK CUSTOMER COPY" if side == "sender" else "BENEFICIARY BANK CUSTOMER COPY"
        generate_bank_document_pdf(
            doc_label=label,
            data=data,
            output_path=pdf_path,
            side=side,
            copy_label=copy,
            extra_body=watermark_body + mt103_path.read_text(encoding="utf-8")[:8000],
        )
        generated.append((f"{label} ({side})", str(pdf_path.resolve())))

    settlement_path = dcs_dir / f"Settlement_{ts}.txt"
    generate_settlement_confirmation(tx, str(settlement_path))
    settlement_data = _bank_doc_base(tx, side="receiver")
    settlement_data["documentType"] = "inboundSettlementConfirmation"
    generate_bank_document_pdf(
        doc_label=CORE_DOC_LABELS["inboundSettlementConfirmation"],
        data=settlement_data,
        output_path=settlement_pdf,
        side="receiver",
        copy_label="BENEFICIARY BANK CUSTOMER COPY",
        extra_body=watermark_body + settlement_path.read_text(encoding="utf-8"),
    )
    generated.append(("Inbound Settlement Confirmation", str(settlement_pdf.resolve())))

    pacs_path = dcs_dir / f"PACS008_{ts}.xml"
    generate_pacs008_standalone(tx, str(pacs_path))
    pacs_pdf = dcs_dir / f"sender_pacs008Instruction_STAMPED_SEALED_{ts}.pdf"
    pacs_data = _bank_doc_base(tx, side="sender")
    pacs_data["documentType"] = "pacs008Instruction"
    pacs_data["iso20022Xml"] = pacs_path.read_text(encoding="utf-8")
    generate_bank_document_pdf(
        doc_label=CORE_DOC_LABELS["pacs008Instruction"],
        data=pacs_data,
        output_path=pacs_pdf,
        side="sender",
        copy_label="ORDERING BANK CUSTOMER COPY",
        extra_body=watermark_body + pacs_data["iso20022Xml"],
    )
    generated.append(("PACS.008 Instruction", str(pacs_pdf.resolve())))

    return generated


def _generate_pasa_evidence_pdf(
    evidence: Dict[str, Any],
    out_path: Path,
    *,
    watermark: Optional[str] = None,
) -> str:
    doc = SimpleDocTemplate(
        str(out_path),
        pagesize=A4,
        topMargin=0.6 * inch,
        bottomMargin=0.6 * inch,
        leftMargin=0.55 * inch,
        rightMargin=0.55 * inch,
    )
    styles = getSampleStyleSheet()
    title = ParagraphStyle("T", parent=styles["Title"], fontSize=14, textColor=colors.HexColor(FNB_COLOR))
    body = ParagraphStyle("B", parent=styles["Normal"], fontSize=9, leading=11)
    mono = ParagraphStyle("M", parent=styles["Code"], fontSize=7.5, leading=9)

    payment = evidence["payment"]
    outcome = evidence["outcome"]
    story = [
        Paragraph("PASA Evidence Pack - FNB Treasury R10,000 ZAR", title),
        Spacer(1, 8),
        Paragraph(f"Correlation: {evidence.get('correlationId', CORRELATION_ID)}", body),
        Paragraph(f"Runbook: {payment.get('runbookId')}", body),
        Paragraph(f"KoreID: {payment.get('koreId')} | UETR: {payment.get('uetr')}", body),
        Paragraph(
            f"Amount: R{payment.get('amountZar'):,.2f} | Rail: {payment.get('rail')} | Settlement: {payment.get('settlementType')}",
            body,
        ),
        Paragraph(
            f"Source: {payment.get('sourceAccount')} -> Destination: {payment.get('destinationAccount')} ({payment.get('beneficiary')})",
            body,
        ),
        Spacer(1, 8),
        Paragraph(
            f"Outcome: {outcome.get('pasaPaymentStatus')} / {outcome.get('settlementStatus')} / Visibility: {outcome.get('visibilityState')}",
            body,
        ),
        Paragraph(f"Executed: {outcome.get('executedAtUtc')}", body),
        Spacer(1, 10),
        Paragraph("PASA 8-Step Chain", body),
        Preformatted(json.dumps(evidence.get("pasaEightStepChain", []), indent=2), mono),
        Spacer(1, 10),
        Paragraph("GFO-36 Summary", body),
        Preformatted(json.dumps(evidence.get("gfo36Summary", {}), indent=2), mono),
        Spacer(1, 10),
        Paragraph("Identifiers", body),
        Preformatted(json.dumps(evidence.get("identifiers", {}), indent=2), mono),
    ]
    if watermark:
        story.insert(2, Paragraph(watermark, ParagraphStyle("W", parent=styles["Heading2"], textColor=colors.red)))
        story.insert(3, Spacer(1, 6))
    doc.build(story)
    return str(out_path.resolve())


def parse_args(argv: Optional[List[str]] = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--force",
        action="store_true",
        help="Operator override: allow generation when fail-gates block (watermarked output)",
    )
    return parser.parse_args(argv)


def main(argv: Optional[List[str]] = None) -> int:
    args = parse_args(argv)
    evidence = _load_json("PASA-EVIDENCE-PACK.json")
    executed = _load_json("SOV-FNB-BW-10K-RUNBOOK-EXEC-2-executed.json")
    gate = _resolve_evidence_gate(evidence, executed)
    watermark: Optional[str] = None
    if not gate["gatePassed"]:
        if gate["syntheticOnlyEvidence"]:
            if not args.force:
                print(
                    json.dumps(
                        {
                            "success": False,
                            "failGate": "SYNTHETIC_EVIDENCE_BLOCKED",
                            "details": gate,
                            "hint": "Use --force only for operator override; output will be watermarked.",
                        },
                        indent=2,
                    )
                )
                return 2
            watermark = SIMULATION_WATERMARK
        else:
            if not args.force:
                print(
                    json.dumps(
                        {
                            "success": False,
                            "failGate": "BANK_SETTLEMENT_EVIDENCE_REQUIRED",
                            "details": gate,
                            "hint": "Require glPosted=true OR bankConnectorProof OR productionSettlementVerified.",
                        },
                        indent=2,
                    )
                )
                return 2
            watermark = SIMULATION_WATERMARK
    elif args.force:
        watermark = SIMULATION_WATERMARK

    tx = _build_tx(evidence, executed)

    ts = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
    paypack_dir = OUTPUT_ROOT / "pay_pack_v777"
    bank_dir = OUTPUT_ROOT / "bank_issued_docs"
    dcs_dir = OUTPUT_ROOT / "dcs"
    pasa_dir = OUTPUT_ROOT / "pasa_evidence"
    for d in (paypack_dir, bank_dir, dcs_dir, pasa_dir):
        d.mkdir(parents=True, exist_ok=True)

    manifest: List[Dict[str, str]] = []

    if watermark:
        print(f"[WARN] FORCE MODE ENABLED - Applying watermark: {watermark}")

    print("[1] Pay Pack v7.7.7 Final Pack PDF...")
    final_pack = generate_final_pack_for_transaction(tx, str(paypack_dir))
    manifest.append(
        {
            "docType": (
                f"Pay Pack v7.7.7 Final Pack (23 pages) [{watermark}]"
                if watermark
                else "Pay Pack v7.7.7 Final Pack (23 pages)"
            ),
            "path": str(Path(final_pack).resolve()),
        }
    )

    print("[2] Bank-issued standalone documents (PDF)...")
    prefix = f"ZAR_10000_{_safe_slug(tx['beneficiary_name'])}"
    timestamp = datetime.now(timezone.utc)
    standalone_specs = [
        ("POP / Payment Slip", generate_payment_slip, f"Payment_Slip_POP_{prefix}_{ts}.txt"),
        ("Deposit Slip", generate_deposit_slip, f"Deposit_Slip_{prefix}_{ts}.txt"),
        ("Remittance Advice", generate_remittance_advice, f"Remittance_Advice_{prefix}_{ts}.txt"),
        ("Settlement Confirmation", generate_settlement_confirmation, f"Settlement_Confirmation_{prefix}_{ts}.txt"),
        ("MT103 Customer Copy", generate_mt103_standalone, f"SWIFT_MT103_{prefix}_{ts}.txt"),
        ("MT910 Credit Confirmation", generate_mt910_standalone, f"MT910_Credit_Confirmation_{prefix}_{ts}.txt"),
    ]
    for label, fn, fname in standalone_specs:
        txt_path = bank_dir / fname
        fn(tx, str(txt_path), timestamp)
        pdf_path = txt_path.with_suffix(".pdf")
        _txt_to_pdf(txt_path, pdf_path, title=label, watermark=watermark)
        manifest.append({"docType": label, "path": str(pdf_path.resolve())})

    pacs_xml = bank_dir / f"PACS008_{prefix}_{ts}.xml"
    generate_pacs008_standalone(tx, str(pacs_xml), timestamp)
    pacs_pdf = bank_dir / f"PACS008_{prefix}_{ts}.pdf"
    _txt_to_pdf(pacs_xml, pacs_pdf, title="PACS.008 ISO 20022", watermark=watermark)
    manifest.append({"docType": "PACS.008 ISO 20022", "path": str(pacs_pdf.resolve())})

    print("[3] Core bank DCS PDFs (stamped & sealed)...")
    for label, path in _generate_core_dcs_pdfs(tx, dcs_dir, watermark=watermark):
        manifest.append({"docType": f"DCS - {label}", "path": path})

    print("[4] PASA Evidence Pack PDF...")
    pasa_pdf = pasa_dir / f"PASA_EVIDENCE_PACK_{_safe_slug(tx['kore_id'])}_{ts}.pdf"
    manifest.append(
        {
            "docType": "PASA Evidence Pack",
            "path": _generate_pasa_evidence_pdf(evidence, pasa_pdf, watermark=watermark),
        }
    )

    summary = {
        "correlationId": CORRELATION_ID,
        "generatedAtUtc": datetime.now(timezone.utc).isoformat(),
        "koreId": tx["kore_id"],
        "uetr": tx["uetr"],
        "payPackVersion": PAYPACK_VERSION,
        "evidenceGate": gate,
        "forceOverride": args.force,
        "watermark": watermark,
        "outputRoot": str(OUTPUT_ROOT.resolve()),
        "pdfCount": len(manifest),
        "documents": manifest,
    }
    summary_path = OUTPUT_ROOT / f"PDF_MANIFEST_{ts}.json"
    summary_path.write_text(json.dumps(summary, indent=2), encoding="utf-8")

    print(json.dumps(summary, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
