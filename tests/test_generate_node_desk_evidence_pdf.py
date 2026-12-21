import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "Scripts" / "generate_node_desk_evidence_pdf.py"


def run_generator(payload, tmp_path):
    source = tmp_path / "evidence.json"
    source.write_text(json.dumps(payload), encoding="utf-8")
    out = tmp_path / "out"
    return subprocess.run(
        [sys.executable, str(SCRIPT), "--input", str(source), "--output-dir", str(out)],
        capture_output=True,
        text=True,
        cwd=ROOT,
    ), out


def local_evidence():
    return {
        "found": True,
        "crossing": {
            "reference": "NDX-TEST-001",
            "status": "SETTLED_LOCAL",
            "amount": "7777777.77",
            "currency": "ZAR",
            "fromBank": "capitec",
            "toBank": "capitec",
            "treasuryAccount": "1560706447",
        },
        "reservations": [{"reference": "RSV-TEST", "status": "RESERVED_LOCAL_ONLY"}],
        "ledgerEntries": [
            {"entryType": "DEBIT", "amount": "7777777.77"},
            {"entryType": "CREDIT", "amount": "7777777.77"},
        ],
        "settlementRegistrations": [{"reference": "USR-TEST", "status": "REGISTERED_LOCAL_ONLY"}],
        "truth": {
            "evidenceClass": "MEMBER_LEDGER_LOCAL_ONLY",
            "bankPostingEvidence": "NOT_PRESENT",
            "beneficiaryCreditEvidence": "NOT_PRESENT",
            "externalSettlementEvidence": "NOT_PRESENT",
            "documentGenerationPermittedAsBankProof": False,
        },
    }


def test_generates_local_member_ledger_pdf_with_non_bank_truth(tmp_path):
    proc, out = run_generator(local_evidence(), tmp_path)
    assert proc.returncode == 0, proc.stderr
    result = json.loads(proc.stdout)
    assert result["status"] == "GENERATED_LOCAL_EVIDENCE_ONLY"
    assert result["documentType"] == "LOCAL_MEMBER_LEDGER_EVIDENCE_NOT_BANK_PROOF"
    assert result["bankProofOfPaymentGenerated"] is False
    assert result["truth"]["beneficiaryCreditEvidence"] == "NOT_PRESENT"
    pdfs = list(out.glob("*LOCAL-MEMBER-LEDGER-EVIDENCE.pdf"))
    assert len(pdfs) == 1
    assert pdfs[0].stat().st_size > 1000
    assert json.loads(Path(result["summary"]).read_text(encoding="utf-8"))["pdfSha256"] == result["pdfSha256"]


def test_missing_truth_labels_fail_closed_without_pdf(tmp_path):
    payload = local_evidence()
    del payload["truth"]
    proc, out = run_generator(payload, tmp_path)
    assert proc.returncode == 1
    assert "missing truth" in proc.stderr
    assert not list(out.glob("*.pdf"))


def test_bank_proof_labels_are_never_promoted(tmp_path):
    payload = local_evidence()
    payload["truth"]["beneficiaryCreditEvidence"] = "CONFIRMED"
    proc, out = run_generator(payload, tmp_path)
    assert proc.returncode == 1
    assert "beneficiaryCreditEvidence" in proc.stderr
    assert not list(out.glob("*.pdf"))


def test_gate_blocked_evidence_generates_refusal_pdf_not_bank_proof(tmp_path):
    payload = {
        "documentType": "GATE-BLOCKED EXECUTION EVIDENCE - NO PAYMENT EXECUTED",
        "correlationId": "gateblocked-test",
        "requestedOperation": {"amount": "7777777.77", "currency": "ZAR"},
        "result": {
            "paymentExecuted": False,
            "bankDocsProduced": False,
            "status": "BLOCKED_BEFORE_ANY_STATE_CHANGE",
        },
    }
    proc, out = run_generator(payload, tmp_path)
    assert proc.returncode == 0, proc.stderr
    result = json.loads(proc.stdout)
    assert result["status"] == "GENERATED_GATE_BLOCKED_EVIDENCE"
    assert result["documentType"] == "GATE_BLOCKED_NO_PAYMENT_EXECUTED"
    assert result["bankProofOfPaymentGenerated"] is False
    assert len(list(out.glob("*GATE-BLOCKED-NO-PAYMENT-EXECUTED.pdf"))) == 1
