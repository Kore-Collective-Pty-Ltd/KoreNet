import hashlib
import json

import pymupdf
import pytest

from generate_deutsche_treasury_blackscreen import (
    DISCLAIMER,
    EvidenceValidationError,
    generate_pack,
    load_evidence,
)


def _evidence():
    return {
        "bankName": "Deutsche Bank AG",
        "sourceSystem": "TEST-FIXTURE-NOT-A-BANK-SYSTEM",
        "sourceRecordId": "TEST-RECORD-001",
        "capturedAt": "2026-09-03T00:00:00Z",
        "treasury": {
            "accountReference": "REDACTED-TEST-ACCOUNT",
            "currency": "EUR",
            "balance": "NOT_PROVIDED",
        },
        "nodes": [
            {
                "nodeId": node_id,
                "name": f"Test Node {node_id:02d}",
                "status": "OBSERVED",
            }
            for node_id in range(1, 40)
        ],
    }


def test_generate_pack_binds_outputs_to_exact_source_bytes(tmp_path):
    source_path = tmp_path / "source.json"
    source_bytes = (json.dumps(_evidence(), indent=2) + "\n").encode()
    source_path.write_bytes(source_bytes)

    result = generate_pack(source_path, tmp_path / "output")

    assert result["source"]["sha256"] == hashlib.sha256(source_bytes).hexdigest()
    assert result["nodeCount"] == 39
    assert result["disclaimer"] == DISCLAIMER
    for artifact_name in result["artifacts"].values():
        artifact_path = tmp_path / "output" / artifact_name
        assert artifact_path.exists()
        assert artifact_path.stat().st_size > 0

    black_screen_path = tmp_path / "output" / result["artifacts"]["blackScreenPdf"]
    certificate_path = (
        tmp_path / "output" / result["artifacts"]["originalDataCertificatePdf"]
    )
    with pymupdf.open(black_screen_path) as document:
        black_screen_text = "".join(page.get_text() for page in document)
    with pymupdf.open(certificate_path) as document:
        certificate_text = "".join(page.get_text() for page in document)

    assert "01    Test Node 01" in black_screen_text
    assert "39    Test Node 39" in black_screen_text
    assert result["source"]["sha256"] in black_screen_text
    assert result["source"]["sha256"] in certificate_text
    assert "NOT ISSUED, SIGNED, OR ENDORSED BY DEUTSCHE BANK AG" in certificate_text


@pytest.mark.parametrize(
    "node_ids",
    [list(range(1, 39)), list(range(1, 39)) + [38], list(range(2, 41))],
)
def test_load_evidence_rejects_incomplete_duplicate_or_shifted_nodes(
    tmp_path, node_ids
):
    evidence = _evidence()
    evidence["nodes"] = [
        {"nodeId": node_id, "name": f"Node {node_id}", "status": "OBSERVED"}
        for node_id in node_ids
    ]
    source_path = tmp_path / "invalid.json"
    source_path.write_text(json.dumps(evidence), encoding="utf-8")

    with pytest.raises(EvidenceValidationError, match="1 through 39 exactly once"):
        load_evidence(source_path)


def test_load_evidence_rejects_a_different_bank(tmp_path):
    evidence = _evidence()
    evidence["bankName"] = "Another Bank"
    source_path = tmp_path / "invalid.json"
    source_path.write_text(json.dumps(evidence), encoding="utf-8")

    with pytest.raises(EvidenceValidationError, match="Deutsche Bank AG"):
        load_evidence(source_path)
