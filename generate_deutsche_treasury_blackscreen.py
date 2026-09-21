#!/usr/bin/env python3
"""Generate a source-bound Deutsche Bank treasury evidence pack.

The output is a KoreNet rendering of supplied records. It is not a Deutsche
Bank statement, bank certificate, proof of funds, or confirmation of balance.
"""

from __future__ import annotations

import argparse
import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4, landscape
from reportlab.pdfbase.pdfmetrics import stringWidth
from reportlab.pdfgen import canvas

EXPECTED_NODE_IDS = tuple(range(1, 40))
DISCLAIMER = (
    "KoreNet source-data rendering only - not issued or endorsed by Deutsche Bank, "
    "not a bank statement, and not proof of funds."
)


class EvidenceValidationError(ValueError):
    """Raised when supplied evidence cannot support the requested pack."""


def _required_text(record: dict[str, Any], key: str) -> str:
    value = record.get(key)
    if not isinstance(value, str) or not value.strip():
        raise EvidenceValidationError(f"{key} must be a non-empty string")
    return value.strip()


def load_evidence(source_path: Path) -> tuple[dict[str, Any], str]:
    """Load and validate an approved source record without altering its bytes."""
    source_bytes = source_path.read_bytes()
    try:
        evidence = json.loads(source_bytes)
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise EvidenceValidationError("source must be valid UTF-8 JSON") from exc

    if not isinstance(evidence, dict):
        raise EvidenceValidationError("source root must be a JSON object")

    bank_name = _required_text(evidence, "bankName")
    if bank_name.casefold() != "deutsche bank ag":
        raise EvidenceValidationError("bankName must be exactly 'Deutsche Bank AG'")

    _required_text(evidence, "sourceSystem")
    _required_text(evidence, "sourceRecordId")
    _required_text(evidence, "capturedAt")

    treasury = evidence.get("treasury")
    if not isinstance(treasury, dict) or not treasury:
        raise EvidenceValidationError("treasury must be a non-empty object")

    nodes = evidence.get("nodes")
    if not isinstance(nodes, list):
        raise EvidenceValidationError("nodes must be an array")
    node_ids = [node.get("nodeId") for node in nodes if isinstance(node, dict)]
    if len(nodes) != 39 or sorted(node_ids) != list(EXPECTED_NODE_IDS):
        raise EvidenceValidationError(
            "nodes must contain each integer nodeId from 1 through 39 exactly once"
        )
    for node in nodes:
        _required_text(node, "name")
        _required_text(node, "status")

    return evidence, hashlib.sha256(source_bytes).hexdigest()


def _fit_text(value: Any, max_width: float, font: str, size: int) -> str:
    text = str(value)
    if stringWidth(text, font, size) <= max_width:
        return text
    suffix = "..."
    while text and stringWidth(text + suffix, font, size) > max_width:
        text = text[:-1]
    return text + suffix


def _draw_footer(pdf: canvas.Canvas, width: float, source_hash: str) -> None:
    pdf.setFillColor(colors.HexColor("#94A3B8"))
    pdf.setFont("Courier", 7)
    pdf.drawString(28, 18, f"SOURCE SHA-256: {source_hash}")
    pdf.drawRightString(width - 28, 18, DISCLAIMER)


def generate_black_screen(
    evidence: dict[str, Any], source_hash: str, output_path: Path
) -> None:
    """Render supplied treasury fields and all 39 supplied node records."""
    width, height = landscape(A4)
    pdf = canvas.Canvas(str(output_path), pagesize=(width, height))
    pdf.setTitle("Deutsche Bank Treasury Source Data View")

    def new_page(page_number: int) -> None:
        pdf.setFillColor(colors.black)
        pdf.rect(0, 0, width, height, fill=1, stroke=0)
        pdf.setFillColor(colors.HexColor("#22D3EE"))
        pdf.setFont("Courier-Bold", 16)
        pdf.drawString(28, height - 34, "KORENET TREASURY SOURCE DATA VIEW")
        pdf.setFillColor(colors.white)
        pdf.setFont("Courier-Bold", 13)
        pdf.drawString(28, height - 55, "DEUTSCHE BANK AG")
        pdf.setFillColor(colors.HexColor("#FACC15"))
        pdf.setFont("Courier", 8)
        pdf.drawRightString(width - 28, height - 34, f"PAGE {page_number}")
        pdf.drawRightString(width - 28, height - 49, "SOURCE-BOUND / READ-ONLY")

    new_page(1)
    y = height - 82
    pdf.setFillColor(colors.HexColor("#4ADE80"))
    pdf.setFont("Courier-Bold", 10)
    pdf.drawString(28, y, "SOURCE PROVENANCE")
    y -= 16
    pdf.setFillColor(colors.white)
    pdf.setFont("Courier", 8)
    for label, value in (
        ("Source system", evidence["sourceSystem"]),
        ("Source record", evidence["sourceRecordId"]),
        ("Captured at", evidence["capturedAt"]),
    ):
        pdf.drawString(28, y, f"{label:<15}: {_fit_text(value, 680, 'Courier', 8)}")
        y -= 13

    y -= 7
    pdf.setFillColor(colors.HexColor("#4ADE80"))
    pdf.setFont("Courier-Bold", 10)
    pdf.drawString(28, y, "TREASURY FIELDS AS SUPPLIED")
    y -= 16
    pdf.setFillColor(colors.white)
    pdf.setFont("Courier", 8)
    for key in sorted(evidence["treasury"]):
        value = evidence["treasury"][key]
        if isinstance(value, (dict, list)):
            value = json.dumps(value, sort_keys=True, separators=(",", ":"))
        pdf.drawString(28, y, f"{key:<24}: {_fit_text(value, 610, 'Courier', 8)}")
        y -= 13
        if y < 55:
            _draw_footer(pdf, width, source_hash)
            pdf.showPage()
            new_page(pdf.getPageNumber())
            y = height - 82

    if y < 125:
        _draw_footer(pdf, width, source_hash)
        pdf.showPage()
        new_page(pdf.getPageNumber())
        y = height - 82

    y -= 7
    pdf.setFillColor(colors.HexColor("#4ADE80"))
    pdf.setFont("Courier-Bold", 10)
    pdf.drawString(28, y, "NODES 01-39")
    y -= 18
    pdf.setFillColor(colors.HexColor("#22D3EE"))
    pdf.setFont("Courier-Bold", 8)
    pdf.drawString(
        28,
        y,
        "NODE  NAME                                  STATUS              OBSERVED AT",
    )
    y -= 13

    for node in sorted(evidence["nodes"], key=lambda item: item["nodeId"]):
        if y < 45:
            _draw_footer(pdf, width, source_hash)
            pdf.showPage()
            new_page(pdf.getPageNumber())
            y = height - 82
        observed_at = node.get("observedAt", evidence["capturedAt"])
        row = (
            f"{node['nodeId']:02d}    "
            f"{_fit_text(node['name'], 250, 'Courier', 8):<38}"
            f"{_fit_text(node['status'], 115, 'Courier', 8):<20}"
            f"{_fit_text(observed_at, 220, 'Courier', 8)}"
        )
        pdf.setFillColor(colors.HexColor("#E2E8F0"))
        pdf.setFont("Courier", 8)
        pdf.drawString(28, y, row)
        y -= 12

    _draw_footer(pdf, width, source_hash)
    pdf.save()


def generate_certificate(
    evidence: dict[str, Any], source_hash: str, output_path: Path
) -> str:
    """Generate a KoreNet provenance certificate for the exact source bytes."""
    certificate_id = f"KORENET-ODC-DB-{source_hash[:16].upper()}"
    width, height = A4
    pdf = canvas.Canvas(str(output_path), pagesize=A4)
    pdf.setTitle("KoreNet Original Data Provenance Certificate")

    pdf.setFillColor(colors.HexColor("#0F172A"))
    pdf.rect(0, 0, width, height, fill=1, stroke=0)
    pdf.setStrokeColor(colors.HexColor("#22D3EE"))
    pdf.setLineWidth(2)
    pdf.rect(22, 22, width - 44, height - 44, fill=0, stroke=1)

    pdf.setFillColor(colors.white)
    pdf.setFont("Helvetica-Bold", 21)
    pdf.drawCentredString(
        width / 2, height - 72, "ORIGINAL DATA PROVENANCE CERTIFICATE"
    )
    pdf.setFillColor(colors.HexColor("#22D3EE"))
    pdf.setFont("Helvetica-Bold", 12)
    pdf.drawCentredString(
        width / 2, height - 96, "KORENET-ISSUED SOURCE INTEGRITY RECORD"
    )

    fields = (
        ("Certificate ID", certificate_id),
        ("Subject", "Deutsche Bank AG treasury source-data rendering"),
        ("Source system", evidence["sourceSystem"]),
        ("Source record ID", evidence["sourceRecordId"]),
        ("Source captured at", evidence["capturedAt"]),
        ("Node coverage", "39 records; nodeId 1 through 39 exactly once"),
        ("Digest algorithm", "SHA-256 over the original source file bytes"),
        ("Source SHA-256", source_hash),
    )
    y = height - 145
    for label, value in fields:
        pdf.setFillColor(colors.HexColor("#94A3B8"))
        pdf.setFont("Helvetica-Bold", 9)
        pdf.drawString(48, y, label.upper())
        y -= 14
        pdf.setFillColor(colors.white)
        pdf.setFont("Courier", 8)
        pdf.drawString(48, y, _fit_text(value, width - 96, "Courier", 8))
        y -= 26

    pdf.setFillColor(colors.HexColor("#FACC15"))
    pdf.setFont("Helvetica-Bold", 10)
    pdf.drawString(48, y, "ATTESTATION SCOPE")
    y -= 18
    pdf.setFillColor(colors.white)
    pdf.setFont("Helvetica", 9)
    for line in (
        "This certificate attests only that the generated artifacts are bound to the",
        "identified source file by the SHA-256 digest above and that the file contained",
        "39 uniquely numbered node records. It does not independently verify the truth,",
        "ownership, availability, or bank acceptance of any financial value in that file.",
    ):
        pdf.drawString(48, y, line)
        y -= 14

    y -= 12
    pdf.setFillColor(colors.HexColor("#FCA5A5"))
    pdf.setFont("Helvetica-Bold", 9)
    for line in (
        "NOT ISSUED, SIGNED, OR ENDORSED BY DEUTSCHE BANK AG.",
        "NOT A BANK STATEMENT, BALANCE CONFIRMATION, OR PROOF OF FUNDS.",
    ):
        pdf.drawString(48, y, line)
        y -= 15

    pdf.setFillColor(colors.HexColor("#94A3B8"))
    pdf.setFont("Helvetica", 7)
    pdf.drawString(48, 42, DISCLAIMER)
    pdf.save()
    return certificate_id


def generate_pack(source_path: Path, output_dir: Path) -> dict[str, Any]:
    evidence, source_hash = load_evidence(source_path)
    output_dir.mkdir(parents=True, exist_ok=True)
    suffix = source_hash[:12]
    black_screen_path = output_dir / f"deutsche_treasury_black_screen_{suffix}.pdf"
    certificate_path = (
        output_dir / f"deutsche_treasury_original_data_certificate_{suffix}.pdf"
    )

    generate_black_screen(evidence, source_hash, black_screen_path)
    certificate_id = generate_certificate(evidence, source_hash, certificate_path)

    manifest = {
        "artifactType": "KORENET_SOURCE_DATA_EVIDENCE_PACK",
        "bankName": evidence["bankName"],
        "certificateId": certificate_id,
        "generatedAt": datetime.now(timezone.utc).isoformat(),
        "source": {
            "path": str(source_path.resolve()),
            "sha256": source_hash,
            "sourceSystem": evidence["sourceSystem"],
            "sourceRecordId": evidence["sourceRecordId"],
            "capturedAt": evidence["capturedAt"],
        },
        "nodeCount": 39,
        "artifacts": {
            "blackScreenPdf": black_screen_path.name,
            "originalDataCertificatePdf": certificate_path.name,
        },
        "disclaimer": DISCLAIMER,
    }
    manifest_path = output_dir / f"deutsche_treasury_evidence_manifest_{suffix}.json"
    manifest_path.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    manifest["manifestPath"] = str(manifest_path)
    return manifest


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--source", required=True, type=Path, help="Approved UTF-8 JSON source record"
    )
    parser.add_argument("--output-dir", required=True, type=Path)
    args = parser.parse_args()
    try:
        result = generate_pack(args.source, args.output_dir)
    except (OSError, EvidenceValidationError) as exc:
        parser.error(str(exc))
    print(json.dumps(result, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
