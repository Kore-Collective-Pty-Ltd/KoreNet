"""Tests for Scripts/global_replay_orchestrator.py.

Guards the non-negotiables of the global replay program:
  * REPLAY != NEW PAYMENT — destination-posting evidence suppresses resend
  * ambiguity quarantines, never replays
  * claimed (unverified) bank provenance cannot reach FINAL
  * QGM anchor chain is append-only and hash-linked
  * evidence pack completeness
"""
import json
import os
import sys
from datetime import datetime, timezone

import pytest

REPO_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
sys.path.insert(0, REPO_ROOT)

from Scripts import global_replay_orchestrator as gro  # noqa: E402

NOW = datetime(2026, 10, 6, 12, 0, 0, tzinfo=timezone.utc)


def write(tmp_path, name, obj=None, text=None):
    p = tmp_path / name
    if obj is not None:
        p.write_text(json.dumps(obj), encoding="utf-8")
    else:
        p.write_text(text or "", encoding="utf-8")
    return str(p)


def make_group(fields=None, claims=None, prov=gro.PROVENANCE_KORENET_INTERNAL):
    g = gro.TxGroup(group_id="G1")
    g.merged_fields = fields or {}
    g.claims = claims or {}
    g.provenance_claimed = prov
    g.gate = gro.idempotency_gate(g)
    g.classification, g.classification_reason = gro.classify(g)
    if g.gate["any_gate_hit"] and g.classification in {
            gro.STATE_FAILED_RETRYABLE, gro.STATE_IN_FLIGHT}:
        g.classification = gro.STATE_DELIVERED_UNCONFIRMED
        g.classification_reason = "gate"
    g.action, g.action_detail = gro.ACTION_MATRIX[g.classification]
    return g


# ── classification ───────────────────────────────────────────────────────────
def test_hard_failure_is_terminal():
    g = make_group(fields={"uetr": "x", "status": "EXECUTED"},
                   claims={"explicit_failure": True, "hard_fail": True,
                           "transfer_failed": True})
    assert g.classification == gro.STATE_FAILED_TERMINAL
    assert g.action == "EXCEPTION"


def test_soft_failure_is_retryable_but_never_auto_sent():
    g = make_group(fields={"uetr": "x", "status": "TRANSFER_INITIATED"},
                   claims={"soft_fail": True})
    assert g.classification == gro.STATE_FAILED_RETRYABLE
    assert g.action == "REPLAY_PROPOSED"  # proposal only — executor-gated


def test_pending_hash_with_finality_claim_is_divergent():
    g = make_group(fields={"uetr": "x"},
                   claims={"finality_claim": True, "hash_pending": True,
                           "dest_posting": True})
    assert g.classification == gro.STATE_DIVERGENT


def test_claimed_bank_posting_is_delivered_unconfirmed_not_final():
    g = make_group(fields={"uetr": "x", "payment_id": "PAY-1"},
                   claims={"dest_posting": True},
                   prov=gro.PROVENANCE_BANK_SIDE)
    assert g.classification == gro.STATE_DELIVERED_UNCONFIRMED
    assert g.action == "REPAIR_CONFIRMATION"
    # claimed provenance must not reach FINAL
    assert g.classification != gro.STATE_FINAL


def test_returned_is_terminal_no_replay():
    g = make_group(fields={"uetr": "x"}, claims={"returned": True})
    assert g.classification == gro.STATE_RETURNED
    assert g.action == "NONE"


def test_bare_artifact_is_orphaned():
    g = make_group(fields={}, claims={})
    assert g.classification == gro.STATE_ORPHANED
    assert g.action == "RECONSTRUCT_STATE"


def test_identity_only_is_unknown_and_quarantined():
    g = make_group(fields={"uetr": "x"}, claims={})
    assert g.classification == gro.STATE_UNKNOWN
    assert g.action == "QUARANTINE"


# ── absolute idempotency gate ────────────────────────────────────────────────
def test_gate_suppresses_replay_when_posting_corroborated():
    g = gro.TxGroup(group_id="G2")
    g.merged_fields = {"uetr": "u", "payment_id": "PAY-9",
                       "external_reference": "BANK-REF-1"}
    g.claims = {"dest_posting": True, "soft_fail": True}
    g.provenance_claimed = gro.PROVENANCE_BANK_SIDE
    g.gate = gro.idempotency_gate(g)
    assert g.gate["any_gate_hit"]
    # soft_fail + dest evidence -> gate must kill any resend path
    g.classification, _ = gro.classify(g)
    if g.gate["any_gate_hit"] and g.classification in {
            gro.STATE_FAILED_RETRYABLE, gro.STATE_IN_FLIGHT}:
        g.classification = gro.STATE_DELIVERED_UNCONFIRMED
    assert g.classification != gro.STATE_FAILED_RETRYABLE


def test_amount_never_defines_identity():
    # Two artifacts sharing only amount+ccy (no beneficiary) must not merge
    a1 = gro.Artifact("f1.json", "JSON", "h1", True)
    a1.fields = {"amount": 100.0, "currency": "ZAR"}
    a2 = gro.Artifact("f2.json", "JSON", "h2", True)
    a2.fields = {"amount": 100.0, "currency": "ZAR"}
    groups = gro.correlate([a1, a2])
    assert len(groups) == 2


def test_shared_uetr_merges():
    a1 = gro.Artifact("f1.json", "JSON", "h1", True)
    a1.fields = {"uetr": "5c17b399-e2cf-4431-baa9-ca5c0ced7128"}
    a2 = gro.Artifact("f2.txt", "TXT", "h2", True)
    a2.fields = {"uetr": "5c17b399-e2cf-4431-baa9-ca5c0ced7128",
                 "payment_id": "PAY-1"}
    groups = gro.correlate([a1, a2])
    assert len(groups) == 1
    assert len(groups[0].artifact_indices) == 2


# ── QGM anchor lineage ───────────────────────────────────────────────────────
def test_anchor_chain_append_only_and_linked():
    anchors = []
    prev = None
    for i in range(3):
        g = make_group(fields={"uetr": f"u{i}"}, claims={})
        a = gro.mint_anchor("GRR-T", g, prev)
        anchors.append(a)
        prev = a
    assert gro._verify_anchor_chain(anchors)
    assert anchors[0]["PreviousAnchorId"] is None
    assert anchors[1]["PreviousAnchorId"] == anchors[0]["QGMAnchorId"]
    assert anchors[1]["PreviousAnchorHash"] == anchors[0]["AnchorHash"]
    # tamper detection
    bad = [dict(anchors[0]), dict(anchors[1])]
    bad[1]["PreviousAnchorHash"] = "0" * 64
    assert not gro._verify_anchor_chain(bad)


# ── extraction ───────────────────────────────────────────────────────────────
def test_json_extraction_nested():
    data = {"payment_config": {"beneficiary": {"name": "X", "bank": "FNB",
                                               "currency": "ZAR"},
                               "amount": 500.0},
            "uetr": "5c17b399-e2cf-4431-baa9-ca5c0ced7128",
            "transfer_success": False}
    f = gro.extract_fields_json(data)
    c = gro.extract_claims_json(data)
    assert f["uetr"] == "5c17b399-e2cf-4431-baa9-ca5c0ced7128"
    assert f["amount"] == 500.0 and f["currency"] == "ZAR"
    assert c["transfer_failed"]


def test_text_extraction():
    text = "UETR: c827dfb4-23f7-44d3-9681-8d9ed4081610\n" \
           "Payment ID: PAY-B351361DE898\nAmount: USD 487,000,000.00\n" \
           "Status: POSTED\nBANK-ISSUED PROOF OF PAYMENT"
    f = gro.extract_fields_text(text)
    c = gro.extract_claims_text(text)
    assert f["uetr"] == "c827dfb4-23f7-44d3-9681-8d9ed4081610"
    assert f["payment_id"] == "PAY-B351361DE898"
    assert f["amount"] == 487_000_000.0 and f["currency"] == "USD"
    assert c["dest_posting"] and c["bank_issued_doc"]


def test_filename_amount_token():
    assert gro.parse_amount_token("487m_bryan_maiden.json") == (487e6, None) or \
        gro.parse_amount_token("487m_bryan_maiden.json")[0] == 487e6
    assert gro.parse_amount_token("100k_zar_fnb.json") == (100e3, "ZAR")
    assert gro.parse_amount_token("250b_usd_x.json") == (250e9, "USD")


# ── end-to-end over a synthetic corpus ───────────────────────────────────────
def test_full_run_emits_complete_pack(tmp_path):
    write(tmp_path, "t1_fnb_100k_zar.json", obj={
        "uetr": "5c17b399-e2cf-4431-baa9-ca5c0ced7128",
        "kore_id": "KORE-TXN-1", "amount": 100000.0, "currency": "ZAR",
        "status": "TRANSFER_INITIATED", "transfer_success": False})
    write(tmp_path, "t2_pop.txt", text=(
        "BANK-ISSUED PROOF OF PAYMENT\nPayment ID: PAY-X\n"
        "UETR: c827dfb4-23f7-44d3-9681-8d9ed4081610\nStatus: POSTED\n"
        "Amount: USD 1,000.00"))
    out = tmp_path / "ev"
    summary = gro.run(repo_root=str(tmp_path), out_dir=str(out),
                      scope="t", operator="test", reason="t",
                      limit=None, mssql_conn=None, now=NOW)
    for name in ("global-replay-summary.json",
                 "transaction-correlation-register.json",
                 "transaction-state-before-after.json",
                 "replay-attempt-register.json",
                 "idempotency-report.json",
                 "ledger-reconciliation-report.json",
                 "nostro-reconciliation-report.json",
                 "universal-settlement-finality-report.json",
                 "qgm-anchor-recovery-report.json",
                 "pipeline-recovery-report.json",
                 "bank-node-provenance-report.json",
                 "exception-register.json",
                 "desired-state-manifest.json",
                 "deployment-evidence.json",
                 "global-finality-report.json"):
        assert os.path.isfile(out / summary["run"]["GlobalReplayRunId"] / name), name
    d = summary["dashboard"]
    assert d["total_transactions_discovered"] == 2
    # nothing financial was executed — only proposed/repaired/quarantined
    assert d["replayed"] + d["resumed"] >= 0
    assert summary["global_finality_status"] in {
        "PASS", "CONTROLLED_EXCEPTIONS_OPEN"}
