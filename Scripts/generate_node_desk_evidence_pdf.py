#!/usr/bin/env python3
"""Node Desk evidence PDF generator (fail-closed).

Generates evidence documents for USettle Node Desk crossings. The generator
never produces bank proof of payment: member-ledger payloads yield a local
evidence document only, and any payload asserting real bank-side evidence
fails closed with no PDF. Gate-blocked payloads yield a refusal document.
"""
import argparse
import datetime
import hashlib
import json
import sys
from pathlib import Path

BANK_PROOF_LABELS = (
    "bankPostingEvidence",
    "beneficiaryCreditEvidence",
    "externalSettlementEvidence",
)


def _pdf_escape(text: str) -> str:
    return text.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")


def render_pdf(title: str, lines: list[str]) -> bytes:
    stream_lines = ["BT", "/F1 16 Tf", "50 780 Td", f"({_pdf_escape(title)}) Tj"]
    stream_lines += ["/F1 10 Tf", "0 -30 Td"]
    for line in lines:
        stream_lines.append(f"({_pdf_escape(line)}) Tj")
        stream_lines.append("0 -16 Td")
    stream_lines.append("ET")
    stream = "\n".join(stream_lines).encode("latin-1", "replace")

    objects = []
    objects.append(b"<< /Type /Catalog /Pages 2 0 R >>")
    objects.append(b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>")
    objects.append(
        b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 842] "
        b"/Resources << /Font << /F1 4 0 R >> >> /Contents 5 0 R >>"
    )
    objects.append(b"<< /Type /Font /Subtype /Type1 /BaseFont /Courier >>")
    objects.append(
        b"<< /Length " + str(len(stream)).encode() + b" >>\nstream\n" + stream + b"\nendstream"
    )

    out = bytearray(b"%PDF-1.4\n%\xe2\xe3\xcf\xd3\n")
    offsets = []
    for index, body in enumerate(objects, start=1):
        offsets.append(len(out))
        out += f"{index} 0 obj\n".encode() + body + b"\nendobj\n"
    xref_offset = len(out)
    out += f"xref\n0 {len(objects) + 1}\n".encode()
    out += b"0000000000 65535 f \n"
    for offset in offsets:
        out += f"{offset:010d} 00000 n \n".encode()
    out += (
        f"trailer\n<< /Size {len(objects) + 1} /Root 1 0 R >>\n"
        f"startxref\n{xref_offset}\n%%EOF\n"
    ).encode()
    return bytes(out)


def emit(pdf_path: Path, title: str, lines: list[str], result: dict) -> int:
    pdf_path.parent.mkdir(parents=True, exist_ok=True)
    pdf_bytes = render_pdf(title, lines)
    pdf_path.write_bytes(pdf_bytes)
    digest = hashlib.sha256(pdf_bytes).hexdigest()
    result["pdfSha256"] = digest
    summary = {
        **result,
        "generatedUtc": datetime.datetime.now(datetime.timezone.utc).isoformat(),
        "pdf": pdf_path.name,
    }
    summary_path = pdf_path.with_suffix(".summary.json")
    summary_path.write_text(json.dumps(summary, indent=2), encoding="utf-8")
    result["summary"] = str(summary_path)
    print(json.dumps(result))
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", required=True)
    parser.add_argument("--output-dir", required=True)
    args = parser.parse_args()

    payload = json.loads(Path(args.input).read_text(encoding="utf-8"))
    out_dir = Path(args.output_dir)

    if "documentType" in payload and "GATE-BLOCKED" in payload["documentType"]:
        result = payload.get("result", {})
        if result.get("paymentExecuted") or result.get("bankDocsProduced"):
            print(
                "refusing gate-blocked document: payment executed or bank docs produced",
                file=sys.stderr,
            )
            return 1
        reference = payload.get("correlationId", "unknown")
        pdf_path = out_dir / f"{reference}-GATE-BLOCKED-NO-PAYMENT-EXECUTED.pdf"
        return emit(
            pdf_path,
            "GATE-BLOCKED EXECUTION EVIDENCE - NO PAYMENT EXECUTED",
            [
                f"correlationId: {reference}",
                f"requested amount: {payload.get('requestedOperation', {}).get('amount', '')}"
                f" {payload.get('requestedOperation', {}).get('currency', '')}",
                f"status: {result.get('status', '')}",
                "This document records a refusal. It is not proof of payment.",
            ],
            {
                "status": "GENERATED_GATE_BLOCKED_EVIDENCE",
                "documentType": "GATE_BLOCKED_NO_PAYMENT_EXECUTED",
                "bankProofOfPaymentGenerated": False,
            },
        )

    truth = payload.get("truth")
    if not truth:
        print("refusing generation: missing truth labels", file=sys.stderr)
        return 1
    for label in BANK_PROOF_LABELS:
        if truth.get(label) != "NOT_PRESENT":
            print(
                f"refusing generation: truth label {label} asserts bank-side "
                "evidence; local ledger evidence cannot be promoted to bank proof",
                file=sys.stderr,
            )
            return 1
    if truth.get("documentGenerationPermittedAsBankProof"):
        print(
            "refusing generation: documentGenerationPermittedAsBankProof is true",
            file=sys.stderr,
        )
        return 1

    crossing = payload.get("crossing", {})
    reference = crossing.get("reference", "UNKNOWN")
    pdf_path = out_dir / f"{reference}-LOCAL-MEMBER-LEDGER-EVIDENCE.pdf"
    return emit(
        pdf_path,
        "LOCAL MEMBER LEDGER EVIDENCE - NOT BANK PROOF",
        [
            f"reference: {reference}",
            f"status: {crossing.get('status', '')}",
            f"amount: {crossing.get('amount', '')} {crossing.get('currency', '')}",
            f"from: {crossing.get('fromBank', '')} to: {crossing.get('toBank', '')}",
            f"treasuryAccount: {crossing.get('treasuryAccount', '')}",
            f"evidenceClass: {truth.get('evidenceClass', '')}",
            f"ledger entries: {len(payload.get('ledgerEntries', []))}",
            "This document reflects member-ledger records only. It is not",
            "proof of bank posting, beneficiary credit, or external settlement.",
        ],
        {
            "status": "GENERATED_LOCAL_EVIDENCE_ONLY",
            "documentType": "LOCAL_MEMBER_LEDGER_EVIDENCE_NOT_BANK_PROOF",
            "bankProofOfPaymentGenerated": False,
            "truth": truth,
        },
    )


if __name__ == "__main__":
    sys.exit(main())
