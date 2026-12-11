"""FNB RTN early-ACK contract tests.

Pins the FNB variant of the early-acknowledgement surface: accepted-for-
settlement statuses (ACCP/ACSC/ACSP/ACWC/ACWP) produce a distinctly-typed
RTN_EARLY_ACK envelope for the escrow-release path, while credit evidence,
rejections and mere receipt never do. Also pins behavioural parity with the
bank-agent reference implementation — the two RTN ports must agree.

MODULE-PURGE PREAMBLE (required): sibling services define top-level
``config.py`` / ``rtn.py`` — purge before importing this service's modules.
"""

from __future__ import annotations

import os
import sys

for _name in ("app", "config", "eventbus", "rtn", "schemas"):
    sys.modules.pop(_name, None)

SERVICE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
while SERVICE_DIR in sys.path:
    sys.path.remove(SERVICE_DIR)
sys.path.insert(0, SERVICE_DIR)

import rtn  # noqa: E402


def test_early_ack_tokens_detect_acceptance():
    for status in ("ACCP", "ACSC", "ACSP", "ACWC", "ACWP"):
        acked, basis = rtn.detect_early_ack({"status": status})
        assert acked, status
        assert status in basis


def test_early_ack_rejects_terminal_and_receipt_statuses():
    for event in (
        {"status": "ACCC"},
        {"messageType": "MT910"},
        {"status": "PDNG"},
        {"status": "RCVD"},
        {"status": "RJCT"},
        {"foo": "bar"},
    ):
        acked, _ = rtn.detect_early_ack(event)
        assert not acked, event


def test_terminal_token_supersedes_acceptance_token():
    for event in (
        {"status": "ACCC", "txStatus": "ACSC"},
        {"status": "RJCT", "txStatus": "ACCP"},
    ):
        acked, basis = rtn.detect_early_ack(event)
        assert not acked, event
        assert "terminal" in basis


def test_early_ack_is_not_a_finality_class():
    assert rtn.CLASS_EARLY_ACK not in rtn.EVIDENCE_CLASSES


def test_early_ack_envelope_shape():
    env = rtn.build_early_ack_envelope(
        {
            "status": "ACSC",
            "instructionId": "INS-1",
            "uetr": "UETR-9",
            "amount": "100.00",
            "currency": "ZAR",
        },
        "status=ACSC",
        "FNB",
        "fnb",
        "FIRNZAJJ",
        "fnb-agent-node",
        "cid-1",
    )
    assert env["messageType"] == "RTN_EARLY_ACK"
    assert env["rtnClass"] == rtn.CLASS_EARLY_ACK
    assert env["earlyAck"] is True
    assert env["instructionId"] == "INS-1"
    assert env["uetr"] == "UETR-9"
    assert env["correlationId"] == "cid-1"
    assert env["upstreamDigest"].startswith("sha256:")
    assert "upstreamPayload" not in env


def test_stable_instruction_hash_derivation():
    # The same observed event must produce the same upstreamDigest — the
    # escrow oracle verifies release against it as the instructionHash.
    event = {"status": "ACSC", "instructionId": "INS-7", "uetr": "U1", "amount": "5.00"}
    a = rtn.build_early_ack_envelope(
        event, "status=ACSC", "FNB", "fnb", "FIRNZAJJ", "n", "cid-a"
    )
    b = rtn.build_early_ack_envelope(
        dict(event), "status=ACSC", "FNB", "fnb", "FIRNZAJJ", "n", "cid-b"
    )
    assert a["upstreamDigest"] == b["upstreamDigest"]
    assert a["correlationId"] != b["correlationId"]


def test_parity_with_bank_agent_reference():
    # The FNB port must agree with the bank-agent reference implementation on
    # detection outcomes and envelope semantics.
    import types as _t

    sys.modules.setdefault(
        "httpx",
        _t.SimpleNamespace(
            post=lambda *a, **k: (_ for _ in ()).throw(
                AssertionError("httpx not needed for contract parity")
            )
        ),
    )
    bank_service_dir = os.path.join(os.path.dirname(SERVICE_DIR), "bank-agent-node")
    if not os.path.isdir(os.path.join(bank_service_dir, "bank_agent")):
        return  # reference impl not checked out here — contract tests above stand
    if bank_service_dir not in sys.path:
        sys.path.insert(0, bank_service_dir)
    from bank_agent import rtn as bank_rtn

    for event in (
        {"status": "ACCP"},
        {"status": "ACSC"},
        {"status": "ACSP"},
        {"status": "PDNG"},
        {"status": "ACCC"},
        {"status": "RJCT"},
        {"foo": "bar"},
    ):
        assert rtn.detect_early_ack(event)[0] == bank_rtn.detect_early_ack(event)[0]

    event = {"status": "ACSC", "instructionId": "INS-9", "uetr": "U5"}
    for impl in (rtn, bank_rtn):
        env = impl.build_early_ack_envelope(
            event, "status=ACSC", "FNB", "fnb", "FIRNZAJJ", "n", "cid"
        )
        assert env["messageType"] == "RTN_EARLY_ACK"
        assert env["instructionId"] == "INS-9"
        assert env["uetr"] == "U5"
    # instructionHash must be identical across ports — the oracle verifies it
    fa = rtn.build_early_ack_envelope(event, "b", "FNB", "fnb", "B", "n", "c")
    ba = bank_rtn.build_early_ack_envelope(event, "b", "FNB", "fnb", "B", "n", "c")
    assert fa["upstreamDigest"] == ba["upstreamDigest"]


def test_config_early_ack_toggle_default(monkeypatch):
    import pytest

    for key in (
        "FNB_API_BASE",
        "FnbApi__BaseUrl",
        "FNB_ENDPOINT_ENVIRONMENT",
        "FNB_ENVIRONMENT",
        "KORENET_ENVIRONMENT",
        "RTN_EARLY_ACK_ENABLED",
    ):
        monkeypatch.delenv(key, raising=False)
    sys.modules.pop("config", None)
    import config as config_module

    try:
        cfg = config_module.load_config()
    except config_module.ConfigurationError:
        pytest.skip("ambient environment blocks default config load")
    assert cfg.rtn_early_ack_enabled is True
