#!/usr/bin/env python3
"""Generate an honest Node Desk / USETTL evidence PDF.

The generator is deliberately truth-preserving: it produces an operational
member-ledger evidence report, never a bank proof of payment. It refuses input
that does not carry explicit non-bank truth labels. Bank debit/credit evidence
must come from the bank and be ingested separately; this script never mints it.

Usage:
  python Scripts/generate_node_desk_evidence_pdf.py \
    --input crossing-evidence.json --output-dir docs/node_desk_evidence/<ref>
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

REQUIRED_TRUTH_KEYS = (
    "bankPostingEvidence",
    "beneficiaryCreditEvidence",
    "externalSettlementEvidence",
)
ACCOUNT_KEY_RE = re.compile(
    r"(account(number|id)?|sourceaccount|treasuryaccount|beneficiaryaccount|nostromirroraccount|targetaccount)$",
    re.I,
)
DIGITS_RE = re.compile(r"\d{5,}")


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha256_json(value: Any) -> str:
    return sha256_bytes(
        json.dumps(value, sort_keys=True, separators=(",", ":"), default=str).encode(
            "utf-8"
        )
    )


def mask_digits(value: str) -> str:
    def repl(match: re.Match[str]) -> str:
        digits = match.group(0)
        return "*" * max(4, len(digits) - 4) + digits[-4:]

    return DIGITS_RE.sub(repl, value)


def redact(value: Any, key: str = "") -> Any:
    if isinstance(value, list):
        return [redact(item, key) for item in value]
    if isinstance(value, dict):
        return {k: redact(v, k) for k, v in value.items()}
    if isinstance(value, str) and ACCOUNT_KEY_RE.search(key.replace("_", "")):
        return mask_digits(value)
    if isinstance(value, str) and key.lower().endswith("account"):
        return mask_digits(value)
    return value


def extract_payload(document: dict[str, Any]) -> tuple[dict[str, Any], dict[str, Any]]:
    """Accept either the MCP toolResult envelope or a raw result object."""
    if isinstance(document.get("result"), dict) and (
        isinstance(document.get("provenance"), dict)
        or isinstance(document["result"].get("crossing"), dict)
        or isinstance(document["result"].get("truth"), dict)
    ):
        return document["result"], (
            document.get("provenance", {})
            if isinstance(document.get("provenance"), dict)
            else {}
        )
    content = document.get("content")
    if (
        isinstance(content, list)
        and content
        and isinstance(content[0], dict)
        and isinstance(content[0].get("text"), str)
    ):
        parsed = json.loads(content[0]["text"])
        if isinstance(parsed.get("result"), dict):
            return parsed["result"], (
                parsed.get("provenance", {})
                if isinstance(parsed.get("provenance"), dict)
                else {}
            )
    if (
        isinstance(document.get("crossing"), dict)
        or isinstance(document.get("truth"), dict)
        or str(document.get("documentType", "")).startswith("GATE-BLOCKED")
    ):
        return document, {}
    raise ValueError(
        "input is neither an MCP toolResult nor a crossing evidence object"
    )


def require_truth(payload: dict[str, Any]) -> dict[str, Any]:
    truth = payload.get("truth")
    result_flags = (
        payload.get("result") if isinstance(payload.get("result"), dict) else {}
    )
    if (
        not isinstance(truth, dict)
        and str(payload.get("documentType", "")).startswith("GATE-BLOCKED")
        and result_flags.get("paymentExecuted") is False
        and result_flags.get("bankDocsProduced") is False
    ):
        truth = {
            "evidenceClass": "GATE_BLOCKED_NO_PAYMENT_EXECUTED",
            "bankPostingEvidence": "NOT_PRESENT",
            "beneficiaryCreditEvidence": "NOT_PRESENT",
            "externalSettlementEvidence": "NOT_PRESENT",
            "documentGenerationPermittedAsBankProof": False,
        }
    if not isinstance(truth, dict):
        raise ValueError(
            "missing truth object; refusing to generate unlabeled evidence"
        )
    missing = [key for key in REQUIRED_TRUTH_KEYS if key not in truth]
    if missing:
        raise ValueError(f"missing truth labels: {', '.join(missing)}")
    if truth.get("evidenceClass") not in (
        "MEMBER_LEDGER_LOCAL_ONLY",
        "GATE_BLOCKED_NO_PAYMENT_EXECUTED",
    ):
        raise ValueError(
            "evidenceClass must explicitly identify local-only or gate-blocked evidence"
        )
    for key in REQUIRED_TRUTH_KEYS:
        if truth.get(key) not in (
            "NOT_PRESENT",
            "NOT_SUBMITTED",
            "UNVERIFIED",
            "NOT_EVIDENCED",
        ):
            raise ValueError(f"{key} is not an explicit non-bank truth label")
    if truth.get("documentGenerationPermittedAsBankProof") is not False:
        raise ValueError("documentGenerationPermittedAsBankProof must be false")
    return truth


def count_by_type(entries: Any) -> dict[str, int]:
    counts: dict[str, int] = {}
    if isinstance(entries, list):
        for entry in entries:
            if isinstance(entry, dict):
                key = str(entry.get("entryType") or entry.get("status") or "UNKNOWN")
                counts[key] = counts.get(key, 0) + 1
    return counts


def build_rows(
    payload: dict[str, Any], truth: dict[str, Any], provenance: dict[str, Any]
) -> list[tuple[str, str]]:
    crossing = (
        payload.get("crossing") if isinstance(payload.get("crossing"), dict) else {}
    )
    requested = (
        payload.get("requestedOperation")
        if isinstance(payload.get("requestedOperation"), dict)
        else {}
    )
    result_flags = (
        payload.get("result") if isinstance(payload.get("result"), dict) else {}
    )
    reservations = (
        payload.get("reservations")
        if isinstance(payload.get("reservations"), list)
        else []
    )
    ledger_entries = (
        payload.get("ledgerEntries")
        if isinstance(payload.get("ledgerEntries"), list)
        else []
    )
    registrations = (
        payload.get("settlementRegistrations")
        if isinstance(payload.get("settlementRegistrations"), list)
        else []
    )
    document_type = (
        "GATE-BLOCKED EXECUTION EVIDENCE — NO PAYMENT EXECUTED"
        if truth.get("evidenceClass") == "GATE_BLOCKED_NO_PAYMENT_EXECUTED"
        else "LOCAL MEMBER-LEDGER EVIDENCE — NOT BANK PROOF"
    )
    rows = [
        ("Document type", document_type),
        ("Generated UTC", datetime.now(timezone.utc).isoformat()),
        (
            "Correlation ID",
            str(
                provenance.get("correlationId")
                or payload.get("correlationId")
                or "NOT_PRESENT"
            ),
        ),
        (
            "Crossing reference",
            str(
                crossing.get("reference")
                or payload.get("reference")
                or payload.get("runbookId")
                or "NOT_PRESENT"
            ),
        ),
        (
            "Crossing status",
            str(
                crossing.get("status")
                or result_flags.get("status")
                or payload.get("status")
                or "NOT_PRESENT"
            ),
        ),
        (
            "Amount",
            f"{crossing.get('amount', payload.get('amount', requested.get('amount', 'NOT_PRESENT')))} {crossing.get('currency', payload.get('currency', requested.get('currency', '')))}".strip(),
        ),
        (
            "From / to bank",
            f"{crossing.get('fromBank', 'NOT_PRESENT')} / {crossing.get('toBank', 'NOT_PRESENT')}",
        ),
        ("Reservations", str(len(reservations))),
        (
            "Ledger entries",
            f"{len(ledger_entries)} {json.dumps(count_by_type(ledger_entries), sort_keys=True)}",
        ),
        ("Settlement registrations", str(len(registrations))),
        ("Evidence class", str(truth.get("evidenceClass"))),
        ("Bank posting evidence", str(truth.get("bankPostingEvidence"))),
        ("Beneficiary credit evidence", str(truth.get("beneficiaryCreditEvidence"))),
        ("External settlement evidence", str(truth.get("externalSettlementEvidence"))),
        ("Bank proof permitted", "FALSE"),
    ]
    return rows


def write_pdf(
    path: Path, title: str, rows: list[tuple[str, str]], payload: dict[str, Any]
) -> None:
    from reportlab.lib import colors
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
    from reportlab.lib.units import mm
    from reportlab.platypus import (
        Paragraph,
        SimpleDocTemplate,
        Spacer,
        Table,
        TableStyle,
    )

    styles = getSampleStyleSheet()
    styles.add(
        ParagraphStyle(name="Small", parent=styles["BodyText"], fontSize=7, leading=9)
    )
    styles.add(
        ParagraphStyle(
            name="Warn",
            parent=styles["BodyText"],
            fontSize=9,
            leading=12,
            textColor=colors.darkred,
        )
    )
    doc = SimpleDocTemplate(
        str(path),
        pagesize=A4,
        rightMargin=14 * mm,
        leftMargin=14 * mm,
        topMargin=14 * mm,
        bottomMargin=14 * mm,
    )
    story = [
        Paragraph(title, styles["Title"]),
        Paragraph(
            "This document is operational member-ledger evidence only. It is not a bank statement, bank confirmation, proof of payment, debit advice or credit advice.",
            styles["Warn"],
        ),
        Spacer(1, 5 * mm),
    ]
    table_rows = [
        [Paragraph(f"<b>{k}</b>", styles["Small"]), Paragraph(str(v), styles["Small"])]
        for k, v in rows
    ]
    table = Table(table_rows, colWidths=[52 * mm, 126 * mm])
    table.setStyle(
        TableStyle(
            [
                ("GRID", (0, 0), (-1, -1), 0.25, colors.lightgrey),
                ("BACKGROUND", (0, 0), (0, -1), colors.whitesmoke),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("LEFTPADDING", (0, 0), (-1, -1), 4),
                ("RIGHTPADDING", (0, 0), (-1, -1), 4),
                ("TOPPADDING", (0, 0), (-1, -1), 3),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
            ]
        )
    )
    story.append(table)
    story.append(Spacer(1, 5 * mm))
    redacted_payload = json.dumps(
        redact(payload), indent=2, sort_keys=True, default=str
    )
    if len(redacted_payload) > 14000:
        redacted_payload = redacted_payload[:14000] + "\n…TRUNCATED…"
    story.append(Paragraph("Redacted evidence payload", styles["Heading2"]))
    for line in redacted_payload.splitlines():
        story.append(
            Paragraph(
                line.replace("&", "&amp;").replace("<", "&lt;").replace(" ", "&nbsp;"),
                styles["Small"],
            )
        )
    doc.build(story)


def generate(input_path: Path, output_dir: Path) -> dict[str, Any]:
    raw = input_path.read_bytes()
    document = json.loads(raw.decode("utf-8"))
    if not isinstance(document, dict):
        raise ValueError("input JSON must be an object")
    payload, provenance = extract_payload(document)
    truth = require_truth(payload)
    output_dir.mkdir(parents=True, exist_ok=True)
    crossing = (
        payload.get("crossing") if isinstance(payload.get("crossing"), dict) else {}
    )
    ref = str(
        crossing.get("reference") or payload.get("reference") or "node-desk-evidence"
    )
    safe_ref = re.sub(r"[^A-Za-z0-9_.-]+", "-", ref)[:160]
    pdf_kind = (
        "GATE-BLOCKED-NO-PAYMENT-EXECUTED"
        if truth.get("evidenceClass") == "GATE_BLOCKED_NO_PAYMENT_EXECUTED"
        else "LOCAL-MEMBER-LEDGER-EVIDENCE"
    )
    pdf_path = output_dir / f"{safe_ref}-{pdf_kind}.pdf"
    rows = build_rows(redact(payload), truth, provenance)
    title = (
        "Gate-Blocked Execution Evidence — No Payment Executed"
        if truth.get("evidenceClass") == "GATE_BLOCKED_NO_PAYMENT_EXECUTED"
        else "Node Desk / USETTL Local Member-Ledger Evidence"
    )
    write_pdf(pdf_path, title, rows, payload)
    result = {
        "generatedAtUtc": datetime.now(timezone.utc).isoformat(),
        "input": str(input_path),
        "inputSha256": sha256_bytes(raw),
        "payloadSha256": sha256_json(payload),
        "pdf": str(pdf_path),
        "pdfSha256": sha256_bytes(pdf_path.read_bytes()),
        "documentType": (
            "GATE_BLOCKED_NO_PAYMENT_EXECUTED"
            if truth.get("evidenceClass") == "GATE_BLOCKED_NO_PAYMENT_EXECUTED"
            else "LOCAL_MEMBER_LEDGER_EVIDENCE_NOT_BANK_PROOF"
        ),
        "truth": truth,
        "bankProofOfPaymentGenerated": False,
    }
    summary_path = output_dir / f"{safe_ref}-evidence-summary.json"
    summary_path.write_text(
        json.dumps(result, indent=2, sort_keys=True), encoding="utf-8"
    )
    result["summary"] = str(summary_path)
    return result


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--input", required=True, type=Path)
    parser.add_argument("--output-dir", required=True, type=Path)
    args = parser.parse_args(argv)
    try:
        result = generate(args.input, args.output_dir)
    except Exception as exc:
        print(
            json.dumps(
                {
                    "status": "REFUSED",
                    "error": str(exc),
                    "bankProofOfPaymentGenerated": False,
                },
                indent=2,
            ),
            file=sys.stderr,
        )
        return 1
    status = (
        "GENERATED_GATE_BLOCKED_EVIDENCE"
        if result["documentType"] == "GATE_BLOCKED_NO_PAYMENT_EXECUTED"
        else "GENERATED_LOCAL_EVIDENCE_ONLY"
    )
    print(json.dumps({"status": status, **result}, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
