from datetime import date

import pytest
import quest_evidence as qe

SHA = "0" * 63 + "1"


def _rec(**over):
    kw = dict(
        claim_key="insurance.policy",
        doc_type="POLICY_SCHEDULE",
        issuer="Placing Broker Ltd",
        document_sha256=SHA,
        document_ref="dataroom://policy.pdf",
        issued_on="2026-01-01",
        submitted_by="alice",
    )
    kw.update(over)
    return qe.build_record(**kw)


def _approve(register, rid, who=("bob", "carol")):
    for w in who:
        qe.review(
            register, rid, reviewer=w, decision="APPROVED", note="matched schedule"
        )


def test_committed_register_is_empty_and_valid():
    report = qe.validate_register(qe.load_register())
    assert report.ok and report.records == []


def test_two_independent_approvals_required():
    reg = {"evidence": []}
    rec = qe.submit(reg, _rec())
    today = date(2026, 6, 1)
    assert (
        qe.validate_register(reg, today=today).records[0]["state"] == "PENDING_REVIEW"
    )
    qe.review(reg, rec["id"], reviewer="bob", decision="APPROVED", note="ok")
    assert (
        qe.validate_register(reg, today=today).records[0]["state"] == "PENDING_REVIEW"
    )
    qe.review(reg, rec["id"], reviewer="carol", decision="APPROVED", note="ok")
    assert qe.validate_register(reg, today=today).records[0]["state"] == "APPROVED"


def test_submitter_cannot_review_and_duplicates_blocked():
    reg = {"evidence": []}
    rec = qe.submit(reg, _rec())
    with pytest.raises(qe.EvidenceError, match="own evidence"):
        qe.review(reg, rec["id"], reviewer="Alice", decision="APPROVED", note="x")
    qe.review(reg, rec["id"], reviewer="bob", decision="APPROVED", note="x")
    qe.review(
        reg, rec["id"], reviewer="BOB", decision="APPROVED", note="x"
    )  # idempotent
    assert len(rec["reviews"]) == 1
    with pytest.raises(qe.EvidenceError, match="already reviewed"):
        qe.review(reg, rec["id"], reviewer="bob", decision="REJECTED", note="x")


def test_hand_edited_self_review_is_invalid():
    reg = {"evidence": []}
    rec = qe.submit(reg, _rec())
    rec["reviews"] = [
        {"reviewer": "alice", "decision": "APPROVED", "note": "x"},
        {"reviewer": "bob", "decision": "APPROVED", "note": "x"},
        {"reviewer": "bob", "decision": "APPROVED", "note": "x"},
    ]
    report = qe.validate_register(reg)
    assert report.records[0]["state"] == "INVALID"
    assert any("submitter cannot review" in e for e in report.errors)
    assert any("already reviewed" in e for e in report.errors)


def test_rejection_and_expiry():
    reg = {"evidence": []}
    rec = qe.submit(reg, _rec(expires_on="2026-12-31"))
    _approve(reg, rec["id"])
    assert (
        qe.validate_register(reg, today=date(2027, 1, 1)).records[0]["state"]
        == "EXPIRED"
    )
    qe.review(reg, rec["id"], reviewer="dave", decision="REJECTED", note="forged")
    assert (
        qe.validate_register(reg, today=date(2026, 6, 1)).records[0]["state"]
        == "REJECTED"
    )


def test_submit_is_idempotent():
    reg = {"evidence": []}
    a = qe.submit(reg, _rec())
    b = qe.submit(reg, _rec())
    assert a is b and len(reg["evidence"]) == 1


@pytest.mark.parametrize(
    "over, msg",
    [
        ({"doc_type": "INTERNAL_LEDGER_ENTRY"}, "not accepted"),
        ({"doc_type": "SIGNED_AGREEMENT"}, "not accepted"),
        ({"issuer": "KoreBank Treasury"}, "independent third party"),
        ({"issuer": "General Benjii"}, "independent third party"),
        ({"document_sha256": "abc"}, "64 lowercase hex"),
        ({"claim_key": "insurance"}, "unknown claim_key"),
        ({"issued_on": "yesterday"}, "ISO dates"),
        ({"expires_on": "2025-01-01"}, "after issued_on"),
        ({"submitted_by": " "}, "missing submitted_by"),
    ],
)
def test_build_record_rejects(over, msg):
    with pytest.raises(qe.EvidenceError, match=msg):
        _rec(**over)


def test_tampered_id_is_invalid():
    reg = {"evidence": []}
    rec = qe.submit(reg, _rec())
    _approve(reg, rec["id"])
    rec["document_sha256"] = "f" * 64
    report = qe.validate_register(reg)
    assert report.records[0]["state"] == "INVALID"


def test_review_requires_note():
    reg = {"evidence": []}
    rec = qe.submit(reg, _rec())
    with pytest.raises(qe.EvidenceError, match="note"):
        qe.review(reg, rec["id"], reviewer="bob", decision="APPROVED", note=" ")


def test_cli_submit_review_status(tmp_path, capsys):
    reg_path = tmp_path / "reg.yaml"
    reg_path.write_text("# header kept\nevidence: []\n")
    doc = tmp_path / "policy.pdf"
    doc.write_bytes(b"policy schedule")
    base = ["--register", str(reg_path)]
    assert (
        qe.main(
            base
            + [
                "submit",
                "--claim",
                "insurance.policy",
                "--doc-type",
                "POLICY_SCHEDULE",
                "--issuer",
                "Placing Broker Ltd",
                "--file",
                str(doc),
                "--document-ref",
                "dataroom://p",
                "--issued-on",
                "2026-01-01",
                "--submitted-by",
                "alice",
            ]
        )
        == 0
    )
    rid = capsys.readouterr().out.strip()
    assert reg_path.read_text().startswith("# header kept")
    assert qe.load_register(reg_path)["evidence"][0][
        "document_sha256"
    ] == qe.sha256_file(doc)

    other = tmp_path / "other.pdf"
    other.write_bytes(b"different")
    review = ["review", "--id", rid, "--decision", "APPROVED", "--note", "checked"]
    assert qe.main(base + review + ["--reviewer", "bob", "--file", str(other)]) == 2
    assert qe.main(base + review + ["--reviewer", "bob", "--file", str(doc)]) == 0
    assert qe.main(base + review + ["--reviewer", "carol"]) == 0
    assert capsys.readouterr().out.strip().endswith("APPROVED")
    assert qe.main(base + ["status"]) == 0


def test_cli_missing_register_fails_closed(tmp_path):
    assert qe.main(["--register", str(tmp_path / "nope.yaml"), "status"]) == 2
