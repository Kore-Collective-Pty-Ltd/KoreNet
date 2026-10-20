"""Acceptance tests for canonical Genesis Block 07 (brief §26/§27).

The controlling requirement is §27: Block 07 must be reconstructable independently,
and verification must fail if ANY byte affecting the canonical commitment differs.

These tests are the standing protection against a second "verified but incorrect"
Block 07. The defect they exist to prevent is concrete and was found in
``GenesisBlock07.Module``: a commitment that embedded ``DateTime.UtcNow.Ticks`` and
so could never be recomputed, paired with a read path that returned a different
hash function entirely. See docs/Genesis_Block_07_Reconstruction_Report.md.
"""

from __future__ import annotations

import hashlib
import json
import os
import secrets
import subprocess
import sys
from decimal import Decimal, localcontext
from pathlib import Path

import pytest

from korenet_infrastructure.genesis.block07_canonical import (
    CANONICAL_PROTOCOL_VERSION,
    COMMITMENT_DOMAIN,
    SOVEREIGN_ANCHOR_BLOCK,
    SOVEREIGN_ANCHOR_WINDOW_END,
    Block07VerificationResult,
    CanonicalizationError,
    CheckStatus,
    SignerAuthority,
    build_canonical_block07,
    canonical_bytes,
    canonical_digest,
    canonical_json,
    compute_commitment,
    verify_block07,
    verify_sealed_block07,
)

H = "0x" + "a" * 64
ADDR = "0x" + "1" * 40


def test_canonical_import_requires_only_standard_library():
    result = subprocess.run(
        [
            sys.executable,
            "-S",
            "-c",
            "from korenet_infrastructure.genesis.block07_canonical import canonical_json; "
            "assert canonical_json({'b': 2, 'a': 1}) == '{\"a\":1,\"b\":2}'",
        ],
        cwd=Path(__file__).resolve().parents[1],
        capture_output=True,
        text=True,
        timeout=30,
        env={
            name: os.environ[name]
            for name in ("LD_LIBRARY_PATH", "DYLD_LIBRARY_PATH", "SystemRoot")
            if name in os.environ
        },
    )
    assert result.returncode == 0, result.stderr


def test_persisted_seal_verifies_real_hmac_without_claiming_authority(tmp_path):
    from korenet_infrastructure.sovereign._evidence import seal_phase

    key = secrets.token_bytes(32)
    payload = evidence()
    payload.pop("lick_signature")
    payload["canonical_commitment"] = compute_commitment(payload)
    sealed = seal_phase(key, tmp_path, "block07-unit-test", payload)
    envelope = json.loads(Path(sealed["evidence_path"]).read_text())
    result = verify_sealed_block07(envelope, verification_key=key)
    assert _status(result, "B07-15") is CheckStatus.PASS
    assert _status(result, "B07-16") is CheckStatus.PASS
    assert _status(result, "B07-17") is CheckStatus.PASS
    assert _status(result, "B07-14") is CheckStatus.UNRESOLVED
    assert _status(result, "B07-04") is CheckStatus.UNRESOLVED
    assert result.canonical is False

    assert _status(verify_sealed_block07(envelope), "B07-16") is CheckStatus.UNRESOLVED
    wrong_key = secrets.token_bytes(32)
    assert (
        _status(verify_sealed_block07(envelope, verification_key=wrong_key), "B07-16")
        is CheckStatus.FAIL
    )

    envelope["evidence"]["operator_metadata"] = "modified after sealing"
    tampered = verify_sealed_block07(envelope, verification_key=key)
    assert _status(tampered, "B07-15") is CheckStatus.FAIL
    assert _status(tampered, "B07-16") is CheckStatus.FAIL


@pytest.mark.parametrize("envelope", [{}, {"evidence": []}, None])
def test_invalid_sealed_envelope_returns_failed_check(envelope):
    result = verify_sealed_block07(envelope)
    assert _status(result, "B07-15") is CheckStatus.FAIL
    assert result.canonical is False
    json.dumps(result.to_dict())


def test_rehashed_payload_cannot_forge_persisted_signature(tmp_path):
    from korenet_infrastructure.sovereign._evidence import canonical_sha256, seal_phase

    key = secrets.token_bytes(32)
    payload = evidence()
    payload["canonical_commitment"] = compute_commitment(payload)
    sealed = seal_phase(key, tmp_path, "block07-integrity-test", payload)
    envelope = json.loads(Path(sealed["evidence_path"]).read_text())
    envelope["evidence"]["operator_metadata"] = "untrusted change"
    envelope["canonical_sha256"] = canonical_sha256(envelope["evidence"])
    result = verify_sealed_block07(envelope, verification_key=key)
    assert _status(result, "B07-15") is CheckStatus.PASS
    assert _status(result, "B07-16") is CheckStatus.FAIL
    assert result.canonical is False
    assert key.hex() not in json.dumps(result.to_dict())


def test_valid_seal_does_not_bless_wrong_candidate_commitment(tmp_path):
    from korenet_infrastructure.sovereign._evidence import seal_phase

    key = secrets.token_bytes(32)
    payload = evidence()
    payload["canonical_commitment"] = "0" * 64
    sealed = seal_phase(key, tmp_path, "block07-commitment-test", payload)
    envelope = json.loads(Path(sealed["evidence_path"]).read_text())
    result = verify_sealed_block07(envelope, verification_key=key)
    assert _status(result, "B07-16") is CheckStatus.PASS
    assert _status(result, "B07-17") is CheckStatus.FAIL
    assert result.canonical is False


@pytest.mark.parametrize("key", [b"", "not-bytes"])
def test_invalid_verification_key_fails_without_exposing_it(tmp_path, key):
    from korenet_infrastructure.sovereign._evidence import seal_phase

    payload = evidence()
    sealed = seal_phase(secrets.token_bytes(32), tmp_path, "block07-key-test", payload)
    envelope = json.loads(Path(sealed["evidence_path"]).read_text())
    result = verify_sealed_block07(envelope, verification_key=key)
    assert _status(result, "B07-16") is CheckStatus.FAIL
    assert "not-bytes" not in json.dumps(result.to_dict())


def test_verification_cli_reads_existing_pack_without_writing(tmp_path):
    from korenet_infrastructure.sovereign._evidence import seal_phase

    payload = evidence()
    payload.pop("lick_signature")
    payload["canonical_commitment"] = compute_commitment(payload)
    sealed = seal_phase(secrets.token_bytes(32), tmp_path, "block07-cli-test", payload)
    pack = Path(sealed["evidence_path"])
    before = pack.read_bytes()
    command = (
        Path(__file__).resolve().parents[1] / "Scripts" / "verify_genesis_block07.py"
    )
    result = subprocess.run(
        [sys.executable, "-S", str(command), str(pack)],
        capture_output=True,
        text=True,
        timeout=30,
    )
    assert result.returncode == 2, result.stderr
    output = json.loads(result.stdout)
    assert output["status"] == "UNRESOLVED"
    assert output["canonical"] is False
    assert pack.read_bytes() == before
    assert set(tmp_path.iterdir()) == {pack}


def test_verification_cli_rejects_duplicate_fields(tmp_path):
    pack = tmp_path / "duplicate.json"
    pack.write_text('{"evidence":{},"evidence":{}}', encoding="utf-8")
    command = (
        Path(__file__).resolve().parents[1] / "Scripts" / "verify_genesis_block07.py"
    )
    result = subprocess.run(
        [sys.executable, "-S", str(command), str(pack)],
        capture_output=True,
        text=True,
        timeout=30,
    )
    assert result.returncode == 1
    assert (
        json.loads(result.stdout)["errorCode"] == "GENESIS_VERIFICATION_INPUT_INVALID"
    )


def _calldata(attestation: dict) -> str:
    """Reproduce exactly how the orchestrator encodes attestation calldata."""
    body = json.dumps(attestation, sort_keys=True, separators=(",", ":"))
    return "0x" + body.encode("utf-8").hex()


def evidence(**overrides):
    """A structurally complete, internally consistent Block 07 evidence pack."""
    sarb_att = {"bic": "SARBZAJ0", "epoch": "BLOCK07", "seq": 1}
    ives_att = {"bic": "IVESZAJJ", "nostro": "10010101", "seq": 2}
    pack = {
        "version": CANONICAL_PROTOCOL_VERSION,
        "chain_id": 7777,
        "deployer_address": ADDR,
        "sarb_attestation": {
            "bic": "SARBZAJ0",
            "tx_hash": "0x" + "b" * 64,
            "block_number": SOVEREIGN_ANCHOR_BLOCK,
            "block_hash": "0x" + "c" * 64,
            "status": "0x1",
            "attestation": sarb_att,
            "calldata": _calldata(sarb_att),
        },
        "investec_attestation": {
            "bic": "IVESZAJJ",
            "nostro_account": "10010101",
            "tx_hash": "0x" + "d" * 64,
            "block_number": SOVEREIGN_ANCHOR_WINDOW_END,
            "block_hash": "0x" + "e" * 64,
            "status": "0x1",
            "attestation": ives_att,
            "calldata": _calldata(ives_att),
        },
        "m1_burn": {
            "status": "OK",
            "m1_contract": ADDR,
            "token_decimals": 18,
            "burn_base_units": 7 * 10**18,
            "tx_hash": "0x" + "f" * 64,
            "block_number": 9,
            "block_hash": H,
            "receipt_status": "0x1",
        },
        "lick_signature": "sig-placeholder",
    }
    pack.update(overrides)
    return pack


def _status(result: Block07VerificationResult, check_id: str) -> CheckStatus:
    return next(c.status for c in result.checks if c.id == check_id)


# ── Canonical serialization (§3) ─────────────────────────────────────────────


def test_mapping_key_order_cannot_influence_serialization():
    assert canonical_json({"b": 1, "a": 2}) == canonical_json({"a": 2, "b": 1})


def test_nested_mapping_key_order_cannot_influence_serialization():
    left = {"outer": {"z": {"q": 1, "a": 2}, "a": 3}}
    right = {"outer": {"a": 3, "z": {"a": 2, "q": 1}}}
    assert canonical_digest(left) == canonical_digest(right)


def test_sequence_order_is_semantic_and_preserved():
    assert canonical_json([2, 1]) == "[2,1]"
    assert canonical_digest([1, 2]) != canonical_digest([2, 1])


def test_float_is_rejected_outright():
    # IEEE-754 text formatting is platform-sensitive; it must never reach a commitment.
    with pytest.raises(CanonicalizationError):
        canonical_json({"amount": 1.1})


def test_non_finite_decimal_is_rejected():
    with pytest.raises(CanonicalizationError):
        canonical_json(Decimal("NaN"))


def test_non_string_mapping_key_is_rejected():
    with pytest.raises(CanonicalizationError):
        canonical_json({1: "one"})


def test_unsupported_type_is_rejected():
    with pytest.raises(CanonicalizationError):
        canonical_json({"when": object()})


def test_decimal_is_emitted_exponent_free():
    assert canonical_json(Decimal("1E+3")) == '"1000"'


@pytest.mark.parametrize("precision", [6, 28, 80])
def test_decimal_serialization_preserves_every_digit_at_any_precision(precision):
    amount = Decimal("123456789012345678901234567890.123456789")
    with localcontext() as context:
        context.prec = precision
        assert canonical_json(amount) == '"123456789012345678901234567890.123456789"'


def test_decimal_negative_zero_has_one_canonical_representation():
    assert canonical_json(Decimal("-0.00")) == canonical_json(Decimal("0"))


def test_decimal_scale_is_normalised_away():
    # Pinning actual behaviour: normalize() erases trailing zeros, so 1.50 and 1.5
    # are the same canonical value. Numerically correct; the module docstring
    # describes this imprecisely.
    assert canonical_json(Decimal("1.50")) == canonical_json(Decimal("1.5"))


def test_bytes_are_hex_encoded():
    assert canonical_json(b"\xde\xad") == '"0xdead"'


def test_canonical_json_emits_no_incidental_whitespace():
    assert canonical_json({"a": 1, "b": [1, 2]}) == '{"a":1,"b":[1,2]}'


# ── Commitment (§5, §27) ─────────────────────────────────────────────────────


def test_commitment_is_reproducible_across_invocations():
    # The precise defect that made the .NET Block 07 unverifiable.
    assert compute_commitment(evidence()) == compute_commitment(evidence())


def test_commitment_is_independent_of_key_insertion_order():
    pack = evidence()
    reordered = dict(reversed(list(pack.items())))
    assert compute_commitment(reordered) == compute_commitment(pack)


def test_commitment_is_domain_separated():
    pack = evidence()
    body = canonical_bytes(build_canonical_block07(pack))
    assert compute_commitment(pack) != hashlib.sha256(body).hexdigest()
    assert (
        compute_commitment(pack) == hashlib.sha256(COMMITMENT_DOMAIN + body).hexdigest()
    )


def test_address_and_hash_casing_is_normalised():
    upper = evidence(deployer_address=ADDR.upper().replace("0X", "0x"))
    assert compute_commitment(upper) == compute_commitment(evidence())


def test_malformed_address_becomes_none_rather_than_being_accepted():
    assert (
        build_canonical_block07({"deployer_address": "nope"})["deployerAddress"] is None
    )


@pytest.mark.parametrize(
    "path,value",
    [
        (("version",), "7.7.8"),
        (("chain_id",), 1),
        (("deployer_address",), "0x" + "2" * 40),
        (("sarb_attestation", "tx_hash"), "0x" + "9" * 64),
        (("sarb_attestation", "block_number"), 8),
        (("sarb_attestation", "block_hash"), "0x" + "9" * 64),
        (("sarb_attestation", "status"), "0x0"),
        (("sarb_attestation", "bic"), "OTHERBIC"),
        (("investec_attestation", "tx_hash"), "0x" + "9" * 64),
        (("investec_attestation", "nostro_account"), "99999999"),
        (("investec_attestation", "block_number"), 12),
        (("m1_burn", "burn_base_units"), 6 * 10**18),
        (("m1_burn", "token_decimals"), 6),
        (("m1_burn", "m1_contract"), "0x" + "3" * 40),
        (("m1_burn", "receipt_status"), "0x0"),
    ],
)
def test_any_canonical_field_change_changes_the_commitment(path, value):
    """§27.8 — fail if ANY byte affecting the canonical commitment differs."""
    baseline = evidence()
    mutated = evidence()
    target = mutated
    for key in path[:-1]:
        target[key] = dict(target[key])
        target = target[key]
    target[path[-1]] = value
    assert compute_commitment(mutated) != compute_commitment(baseline)


def test_attestation_payload_change_changes_the_commitment():
    mutated = evidence()
    mutated["sarb_attestation"] = dict(mutated["sarb_attestation"])
    mutated["sarb_attestation"]["attestation"] = {"bic": "SARBZAJ0", "seq": 99}
    assert compute_commitment(mutated) != compute_commitment(evidence())


@pytest.mark.parametrize(
    "key,value",
    [
        ("generated_at", "2026-09-13T00:00:00Z"),
        ("operator", "bryan.maiden"),
        ("run_id", "abc-123"),
        ("elapsed_seconds", 41),
    ],
)
def test_presentation_and_timing_metadata_does_not_affect_the_commitment(key, value):
    """Reproducibility requires excluding anything that varies per run."""
    pack = evidence()
    pack[key] = value
    assert compute_commitment(pack) == compute_commitment(evidence())


def test_embedding_the_commitment_into_the_payload_is_stable():
    """Guards the orchestrator's `payload['canonical_commitment'] = compute_commitment(payload)`.

    Safe only because build_canonical_block07 projects a fixed key set. If that
    projection is ever changed to pass through unknown keys, the embed becomes
    self-referential and this test fails.
    """
    pack = evidence()
    first = compute_commitment(pack)
    pack["canonical_commitment"] = first
    assert compute_commitment(pack) == first


# ── Independent verification (§5) ────────────────────────────────────────────


def test_unresolved_is_never_counted_as_a_pass():
    result = verify_block07(evidence())  # no expected/known commitments supplied
    assert _status(result, "B07-04") is CheckStatus.UNRESOLVED
    assert _status(result, "B07-13") is CheckStatus.UNRESOLVED
    assert result.canonical is False
    assert result.unresolved


def test_verification_is_fail_closed_without_signature_verification():
    """B07-14 can never PASS: the module does not hold the LICK key.

    Consequence: `canonical` is structurally unreachable today. That is the correct
    posture — the module must not bless a Block 07 whose seal it cannot check — but
    it must never be "fixed" by defaulting B07-14 to PASS.
    """
    result = verify_block07(
        evidence(),
        expected_commitment=compute_commitment(evidence()),
        known_commitments=[compute_commitment(evidence())],
    )
    assert _status(result, "B07-14") is CheckStatus.UNRESOLVED
    assert result.canonical is False
    assert [c.id for c in result.failed] == []


def test_missing_signature_is_a_failure_not_an_unknown():
    pack = evidence()
    pack.pop("lick_signature")
    assert _status(verify_block07(pack), "B07-14") is CheckStatus.FAIL


def test_expected_commitment_mismatch_fails():
    result = verify_block07(evidence(), expected_commitment="0" * 64)
    assert _status(result, "B07-04") is CheckStatus.FAIL


def test_expected_commitment_match_passes():
    pack = evidence()
    result = verify_block07(pack, expected_commitment=compute_commitment(pack))
    assert _status(result, "B07-04") is CheckStatus.PASS


def test_missing_leg_fails_structural_check():
    pack = evidence()
    pack.pop("m1_burn")
    result = verify_block07(pack)
    assert _status(result, "B07-01") is CheckStatus.FAIL


@pytest.mark.parametrize(
    "section,field,value",
    [
        (None, "chain_id", True),
        (None, "chain_id", 0),
        (None, "deployer_address", "invalid"),
        ("sarb_attestation", "tx_hash", "invalid"),
        ("investec_attestation", "block_hash", None),
        ("m1_burn", "m1_contract", "invalid"),
        ("m1_burn", "block_number", True),
        ("m1_burn", "block_number", -1),
    ],
)
def test_structural_check_rejects_malformed_chain_identity(section, field, value):
    pack = evidence()
    target = pack if section is None else pack[section]
    target[field] = value
    result = verify_block07(pack)
    assert _status(result, "B07-01") is CheckStatus.FAIL
    assert result.canonical is False


def test_wrong_protocol_version_fails():
    assert (
        _status(verify_block07(evidence(version="6.0.0")), "B07-02") is CheckStatus.FAIL
    )


def test_tampered_calldata_fails_attestation_binding():
    pack = evidence()
    pack["sarb_attestation"] = dict(pack["sarb_attestation"])
    pack["sarb_attestation"]["calldata"] = _calldata({"bic": "FORGED"})
    assert _status(verify_block07(pack), "B07-05") is CheckStatus.FAIL


@pytest.mark.parametrize(
    "raw_json",
    [
        '{"bic":"DISCARDED","bic":"SARBZAJ0","epoch":"BLOCK07","seq":1}',
        '{ "bic": "SARBZAJ0", "epoch": "BLOCK07", "seq": 1 }',
    ],
)
def test_calldata_binding_checks_exact_bytes(raw_json):
    pack = evidence()
    pack["sarb_attestation"]["calldata"] = "0x" + raw_json.encode("utf-8").hex()
    assert _status(verify_block07(pack), "B07-05") is CheckStatus.FAIL


def test_calldata_binding_matches_producer_unicode_encoding():
    pack = evidence()
    payload = {"label": "\u00e9"}
    pack["sarb_attestation"]["attestation"] = payload
    pack["sarb_attestation"]["calldata"] = _calldata(payload)
    assert _status(verify_block07(pack), "B07-05") is CheckStatus.PASS


@pytest.mark.parametrize("value", [1.5, Decimal("NaN"), object()])
def test_invalid_attestation_value_returns_structured_failure(value):
    pack = evidence()
    pack["sarb_attestation"]["attestation"] = {"amount": value}
    result = verify_block07(pack)
    assert _status(result, "B07-03") is CheckStatus.FAIL
    assert _status(result, "B07-05") is CheckStatus.FAIL
    assert result.canonical is False
    json.dumps(result.to_dict())


def test_undecodable_calldata_fails_rather_than_being_unresolved():
    pack = evidence()
    pack["investec_attestation"] = dict(pack["investec_attestation"])
    pack["investec_attestation"]["calldata"] = "0xzzzz"
    assert _status(verify_block07(pack), "B07-06") is CheckStatus.FAIL


def test_absent_calldata_is_unresolved_not_a_pass():
    pack = evidence()
    pack["sarb_attestation"] = dict(pack["sarb_attestation"])
    pack["sarb_attestation"].pop("calldata")
    assert _status(verify_block07(pack), "B07-05") is CheckStatus.UNRESOLVED


def test_failed_receipt_status_fails():
    pack = evidence()
    pack["sarb_attestation"] = dict(pack["sarb_attestation"])
    pack["sarb_attestation"]["status"] = "0x0"
    assert _status(verify_block07(pack), "B07-07") is CheckStatus.FAIL


@pytest.mark.parametrize(
    "block_number",
    [SOVEREIGN_ANCHOR_BLOCK - 1, SOVEREIGN_ANCHOR_WINDOW_END + 1, None, "7"],
)
def test_attestation_outside_anchor_window_fails(block_number):
    pack = evidence()
    pack["sarb_attestation"] = dict(pack["sarb_attestation"])
    pack["sarb_attestation"]["block_number"] = block_number
    assert _status(verify_block07(pack), "B07-10") is CheckStatus.FAIL


def test_anchor_window_bounds_are_inclusive():
    for block_number in (SOVEREIGN_ANCHOR_BLOCK, SOVEREIGN_ANCHOR_WINDOW_END):
        pack = evidence()
        pack["sarb_attestation"] = dict(pack["sarb_attestation"])
        pack["sarb_attestation"]["block_number"] = block_number
        assert _status(verify_block07(pack), "B07-10") is CheckStatus.PASS


def test_skipped_burn_is_unresolved_not_a_pass():
    pack = evidence()
    pack["m1_burn"] = {"status": "SKIPPED"}
    result = verify_block07(pack)
    assert _status(result, "B07-09") is CheckStatus.UNRESOLVED
    assert _status(result, "B07-12") is CheckStatus.UNRESOLVED


def test_burn_without_decimals_is_uninterpretable_and_fails():
    pack = evidence()
    pack["m1_burn"] = dict(pack["m1_burn"])
    pack["m1_burn"].pop("token_decimals")
    assert _status(verify_block07(pack), "B07-12") is CheckStatus.FAIL


@pytest.mark.parametrize("base_units", [0, -1])
def test_non_positive_burn_fails(base_units):
    pack = evidence()
    pack["m1_burn"] = dict(pack["m1_burn"])
    pack["m1_burn"]["burn_base_units"] = base_units
    assert _status(verify_block07(pack), "B07-12") is CheckStatus.FAIL


def test_implausible_token_decimals_fails():
    pack = evidence()
    pack["m1_burn"] = dict(pack["m1_burn"])
    pack["m1_burn"]["token_decimals"] = 99
    assert _status(verify_block07(pack), "B07-12") is CheckStatus.FAIL


@pytest.mark.parametrize(
    "field,value",
    [
        ("token_decimals", True),
        ("token_decimals", Decimal("6.5")),
        ("token_decimals", "6"),
        ("burn_base_units", True),
        ("burn_base_units", 7.5),
        ("burn_base_units", Decimal("7.5")),
        ("burn_base_units", "7.5"),
        ("burn_base_units", 2**256),
    ],
)
def test_monetary_verification_rejects_lossy_or_out_of_range_inputs(field, value):
    pack = evidence()
    pack["m1_burn"][field] = value
    assert _status(verify_block07(pack), "B07-12") is CheckStatus.FAIL


def test_monetary_verification_detail_preserves_exact_quantity():
    pack = evidence()
    pack["m1_burn"]["burn_base_units"] = "123456789012345678901234567890123456"
    pack["m1_burn"]["token_decimals"] = 6
    with localcontext() as context:
        context.prec = 6
        result = verify_block07(pack)
    check = next(check for check in result.checks if check.id == "B07-12")
    assert check.status is CheckStatus.PASS
    assert "123456789012345678901234567890.123456 tokens" in check.detail


def test_conflicting_commitment_is_detected():
    pack = evidence()
    result = verify_block07(
        pack, known_commitments=[compute_commitment(pack), "0" * 64]
    )
    assert _status(result, "B07-13") is CheckStatus.FAIL


def test_no_conflicting_commitment_passes():
    pack = evidence()
    result = verify_block07(pack, known_commitments=[compute_commitment(pack)])
    assert _status(result, "B07-13") is CheckStatus.PASS


def test_empty_commitment_registry_is_unresolved():
    result = verify_block07(evidence(), known_commitments=[])
    assert _status(result, "B07-13") is CheckStatus.UNRESOLVED


@pytest.mark.parametrize("registry", ["a" * 64, 1, [None], [""], [False], ["invalid"]])
def test_malformed_commitment_registry_fails_structurally(registry):
    result = verify_block07(evidence(), known_commitments=registry)
    assert _status(result, "B07-13") is CheckStatus.FAIL
    json.dumps(result.to_dict())


# ── Chain linkage, B07-18 (§3) ───────────────────────────────────────────────

PREV = "0x" + "9" * 64


def test_canonical_projection_key_set_is_pinned():
    """The projection must never pass through unknown keys.

    If it did, a sealed pack could embed its own commitment and the commitment
    would stop being stable. The report calls this out explicitly as the
    fragility to guard.
    """
    canonical = build_canonical_block07(evidence(previous_block_hash=PREV))
    assert set(canonical) == {
        "protocolVersion",
        "chainId",
        "deployerAddress",
        "previousBlock",
        "sarb",
        "investec",
        "m1Burn",
    }
    noise = build_canonical_block07(
        evidence(
            previous_block_hash=PREV,
            operator_note="ignore me",
            canonical_commitment="x",
        )
    )
    assert noise == canonical


def test_absent_previous_block_is_unresolved_not_passed():
    result = verify_block07(evidence())
    assert _status(result, "B07-18") is CheckStatus.UNRESOLVED
    assert result.canonical is False


@pytest.mark.parametrize("bad", ["0xdeadbeef", "not-a-hash", "0x" + "z" * 64, 7, ""])
def test_malformed_previous_block_fails(bad):
    result = verify_block07(evidence(previous_block_hash=bad))
    assert _status(result, "B07-18") is CheckStatus.FAIL


def test_wellformed_previous_block_without_expectation_is_unresolved():
    result = verify_block07(evidence(previous_block_hash=PREV))
    assert _status(result, "B07-18") is CheckStatus.UNRESOLVED


def test_previous_block_mismatch_fails():
    result = verify_block07(
        evidence(previous_block_hash=PREV), expected_previous_block="0x" + "8" * 64
    )
    assert _status(result, "B07-18") is CheckStatus.FAIL


def test_previous_block_match_passes_and_is_case_insensitive():
    result = verify_block07(
        evidence(previous_block_hash=PREV.upper().replace("0X", "0x")),
        expected_previous_block=PREV,
    )
    assert _status(result, "B07-18") is CheckStatus.PASS


def test_malformed_expectation_fails_rather_than_being_ignored():
    result = verify_block07(
        evidence(previous_block_hash=PREV), expected_previous_block="garbage"
    )
    assert _status(result, "B07-18") is CheckStatus.FAIL


def test_previous_block_is_committed_to():
    """An unlinked pack must not share a commitment with a linked one."""
    unlinked = compute_commitment(evidence())
    linked = compute_commitment(evidence(previous_block_hash=PREV))
    other = compute_commitment(evidence(previous_block_hash="0x" + "8" * 64))
    assert len({unlinked, linked, other}) == 3


# ── Signer authority, B07-14 (§5) ────────────────────────────────────────────


def _authority(**kw):
    base = {
        "key_id": "genesis-signer-01",
        "key_vault_ref": "https://kv.example/keys/genesis-signer-01",
    }
    base.update(kw)
    return SignerAuthority(**base)


@pytest.mark.parametrize(
    "kw",
    [
        {"key_id": ""},
        {"key_id": "   "},
        {"key_id": None},
        {"key_vault_ref": ""},
        {"key_vault_ref": None},
        {"certificate_thumbprint": "nothex"},
        {"certificate_thumbprint": "ab"},
    ],
)
def test_signer_authority_rejects_unusable_declarations(kw):
    with pytest.raises(ValueError):
        _authority(**kw)


def _sealed(tmp_path, key, **envelope_extra):
    from korenet_infrastructure.sovereign._evidence import seal_phase

    payload = evidence()
    payload.pop("lick_signature")
    payload["canonical_commitment"] = compute_commitment(payload)
    sealed = seal_phase(key, tmp_path, "block07-signer-test", payload)
    envelope = json.loads(Path(sealed["evidence_path"]).read_text())
    envelope.update(envelope_extra)
    return envelope


def test_verified_hmac_without_declared_authority_stays_unresolved(tmp_path):
    key = secrets.token_bytes(32)
    envelope = _sealed(tmp_path, key, signer_key_id="genesis-signer-01")
    result = verify_sealed_block07(envelope, verification_key=key)
    assert _status(result, "B07-16") is CheckStatus.PASS
    assert _status(result, "B07-14") is CheckStatus.UNRESOLVED


def test_declared_authority_without_signer_claim_is_unresolved(tmp_path):
    key = secrets.token_bytes(32)
    envelope = _sealed(tmp_path, key)
    result = verify_sealed_block07(
        envelope, verification_key=key, signer_authority=_authority()
    )
    assert _status(result, "B07-14") is CheckStatus.UNRESOLVED


def test_signer_mismatch_fails(tmp_path):
    key = secrets.token_bytes(32)
    envelope = _sealed(tmp_path, key, signer_key_id="some-other-key")
    result = verify_sealed_block07(
        envelope, verification_key=key, signer_authority=_authority()
    )
    assert _status(result, "B07-14") is CheckStatus.FAIL


def test_matching_signer_without_trust_anchor_is_unresolved(tmp_path):
    key = secrets.token_bytes(32)
    envelope = _sealed(tmp_path, key, signer_key_id="genesis-signer-01")
    result = verify_sealed_block07(
        envelope, verification_key=key, signer_authority=_authority()
    )
    assert _status(result, "B07-14") is CheckStatus.UNRESOLVED


def test_matching_signer_metadata_does_not_establish_trust(tmp_path):
    key = secrets.token_bytes(32)
    thumb = "A" * 40
    envelope = _sealed(
        tmp_path,
        key,
        signer_key_id="genesis-signer-01",
        signer_certificate_thumbprint=thumb.lower(),
    )
    result = verify_sealed_block07(
        envelope,
        verification_key=key,
        signer_authority=_authority(certificate_thumbprint=thumb),
    )
    assert _status(result, "B07-14") is CheckStatus.UNRESOLVED


def test_thumbprint_mismatch_fails(tmp_path):
    key = secrets.token_bytes(32)
    envelope = _sealed(
        tmp_path,
        key,
        signer_key_id="genesis-signer-01",
        signer_certificate_thumbprint="b" * 40,
    )
    result = verify_sealed_block07(
        envelope,
        verification_key=key,
        signer_authority=_authority(certificate_thumbprint="a" * 40),
    )
    assert _status(result, "B07-14") is CheckStatus.FAIL


@pytest.fixture
def rsa_seal_authority(request):
    from datetime import datetime, timedelta, timezone

    from cryptography import x509
    from cryptography.hazmat.primitives import hashes, serialization
    from cryptography.hazmat.primitives.asymmetric import ec, rsa
    from cryptography.x509.oid import NameOID

    options = getattr(request, "param", {})
    if options.get("algorithm") == "ES256":
        private_key = ec.generate_private_key(
            ec.SECP256R1()
            if options.get("curve", "P-256") == "P-256"
            else ec.SECP384R1()
        )
    else:
        private_key = rsa.generate_private_key(
            public_exponent=65537, key_size=options.get("key_size", 2048)
        )
    name = x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, "offline-test-signer")])
    now = datetime.now(timezone.utc)
    builder = (
        x509.CertificateBuilder()
        .subject_name(name)
        .issuer_name(name)
        .public_key(private_key.public_key())
        .serial_number(x509.random_serial_number())
        .not_valid_before(now + timedelta(hours=options.get("not_before", -1)))
        .not_valid_after(now + timedelta(hours=options.get("not_after", 1)))
    )
    if not options.get("omit_usage"):
        builder = builder.add_extension(
            x509.KeyUsage(
                options.get("digital_signature", True),
                False,
                False,
                False,
                False,
                False,
                False,
                None,
                None,
            ),
            critical=True,
        )
    certificate = builder.sign(private_key, hashes.SHA256())
    return private_key, _authority(
        certificate_thumbprint=certificate.fingerprint(hashes.SHA256()).hex(),
        certificate_pem=certificate.public_bytes(serialization.Encoding.PEM),
        algorithm=options.get("algorithm", "RS256"),
    )


def _rsa_cosign(envelope, authority, private_key):
    import base64

    from cryptography.hazmat.primitives import hashes
    from cryptography.hazmat.primitives.asymmetric import ec, padding, utils

    from korenet_infrastructure.genesis.block07_canonical import seal_signing_bytes

    envelope["sovereign_signature_algorithm"] = authority.algorithm
    if authority.algorithm == "ES256":
        signature = private_key.sign(
            seal_signing_bytes(envelope, authority), ec.ECDSA(hashes.SHA256())
        )
        scalar_r, scalar_s = utils.decode_dss_signature(signature)
        signature = scalar_r.to_bytes(32, "big") + scalar_s.to_bytes(32, "big")
    else:
        signature = private_key.sign(
            seal_signing_bytes(envelope, authority), padding.PKCS1v15(), hashes.SHA256()
        )
    envelope["sovereign_signature_base64"] = base64.b64encode(signature).decode("ascii")


def test_rsa_cosignature_verifies_only_with_pinned_certificate(
    tmp_path, rsa_seal_authority
):
    private_key, authority = rsa_seal_authority
    key = secrets.token_bytes(32)
    envelope = _sealed(
        tmp_path,
        key,
        signer_key_id=authority.key_id,
        signer_certificate_thumbprint=authority.certificate_thumbprint,
    )
    _rsa_cosign(envelope, authority, private_key)
    result = verify_sealed_block07(
        envelope, verification_key=key, signer_authority=authority
    )
    assert _status(result, "B07-14") is CheckStatus.PASS
    assert result.canonical is False


def test_cli_verifies_rsa_cosignature_using_public_certificate(
    tmp_path, rsa_seal_authority
):
    import os

    private_key, authority = rsa_seal_authority
    key = secrets.token_bytes(32)
    envelope = _sealed(
        tmp_path,
        key,
        signer_key_id=authority.key_id,
        signer_certificate_thumbprint=authority.certificate_thumbprint,
    )
    _rsa_cosign(envelope, authority, private_key)
    pack = tmp_path / "seal.json"
    certificate = tmp_path / "signer.pem"
    pack.write_text(json.dumps(envelope), encoding="utf-8")
    certificate.write_bytes(authority.certificate_pem)
    result = subprocess.run(
        [
            sys.executable,
            str(
                Path(__file__).resolve().parents[1]
                / "Scripts"
                / "verify_genesis_block07.py"
            ),
            str(pack),
            "--verification-key-env",
            "OFFLINE_SEAL_TEST_KEY",
            "--signer-key-id",
            authority.key_id,
            "--signer-vault-ref",
            authority.key_vault_ref,
            "--signer-thumbprint",
            authority.certificate_thumbprint,
            "--signer-certificate",
            str(certificate),
        ],
        capture_output=True,
        text=True,
        timeout=30,
        env={**os.environ, "OFFLINE_SEAL_TEST_KEY": key.hex()},
    )
    assert result.returncode == 2, result.stderr
    checks = {
        check["id"]: check["status"] for check in json.loads(result.stdout)["checks"]
    }
    assert checks["B07-14"] == "PASS"
    assert json.loads(result.stdout)["canonical"] is False


@pytest.mark.parametrize(
    "rsa_seal_authority",
    [
        {"not_before": -2, "not_after": -1},
        {"not_before": 1, "not_after": 2},
        {"digital_signature": False},
        {"omit_usage": True},
        {"key_size": 1024},
    ],
    indirect=True,
)
def test_rsa_cosignature_rejects_unusable_certificate(tmp_path, rsa_seal_authority):
    private_key, authority = rsa_seal_authority
    key = secrets.token_bytes(32)
    envelope = _sealed(
        tmp_path,
        key,
        signer_key_id=authority.key_id,
        signer_certificate_thumbprint=authority.certificate_thumbprint,
    )
    _rsa_cosign(envelope, authority, private_key)
    result = verify_sealed_block07(
        envelope, verification_key=key, signer_authority=authority
    )
    assert _status(result, "B07-14") is CheckStatus.FAIL


@pytest.mark.parametrize(
    "mutation", ["payload", "signature", "algorithm", "vault", "certificate"]
)
def test_rsa_cosignature_rejects_tampering(tmp_path, rsa_seal_authority, mutation):
    import hmac
    from dataclasses import replace

    from korenet_infrastructure.sovereign._evidence import canonical_json as seal_json

    private_key, authority = rsa_seal_authority
    key = secrets.token_bytes(32)
    envelope = _sealed(
        tmp_path,
        key,
        signer_key_id=authority.key_id,
        signer_certificate_thumbprint=authority.certificate_thumbprint,
    )
    _rsa_cosign(envelope, authority, private_key)
    if mutation == "payload":
        envelope["evidence"]["operator_metadata"] = "changed after RSA signing"
        envelope["canonical_sha256"] = hashlib.sha256(
            seal_json(envelope["evidence"]).encode()
        ).hexdigest()
        envelope["lick_signature_hex"] = hmac.new(
            key,
            seal_json(
                {
                    "canonical_sha256": envelope["canonical_sha256"],
                    "payload": envelope["evidence"],
                }
            ).encode(),
            hashlib.sha256,
        ).hexdigest()
    elif mutation == "signature":
        envelope["sovereign_signature_base64"] = "invalid!"
    elif mutation == "algorithm":
        envelope["sovereign_signature_algorithm"] = "HS256"
    elif mutation == "vault":
        authority = replace(
            authority, key_vault_ref="https://other.example/keys/signer/version"
        )
    else:
        authority = replace(authority, certificate_pem=b"invalid certificate")
    result = verify_sealed_block07(
        envelope, verification_key=key, signer_authority=authority
    )
    assert _status(result, "B07-14") is CheckStatus.FAIL


@pytest.mark.parametrize(
    "rsa_seal_authority", [{}, {"algorithm": "ES256"}], indirect=True
)
@pytest.mark.parametrize("tamper", [False, True])
def test_prepare_unsigned_attestation_envelope(tmp_path, rsa_seal_authority, tamper):
    import base64
    import os

    from korenet_infrastructure.genesis.block07_canonical import seal_signing_bytes
    from korenet_infrastructure.sovereign._evidence import seal_phase

    private_key, authority = rsa_seal_authority
    key = secrets.token_bytes(32)
    payload = evidence(previous_block_hash=PREV)
    payload.pop("lick_signature")
    payload["canonical_commitment"] = compute_commitment(payload)
    sealed = seal_phase(key, tmp_path, "offline-attestation-request", payload)
    pack = Path(sealed["evidence_path"])
    if tamper:
        envelope = json.loads(pack.read_text())
        envelope["evidence"]["operator_metadata"] = "tampered"
        pack.write_text(json.dumps(envelope), encoding="utf-8")
    original = pack.read_bytes()
    certificate = tmp_path / "public.pem"
    certificate.write_bytes(authority.certificate_pem)
    result = subprocess.run(
        [
            sys.executable,
            str(
                Path(__file__).resolve().parents[1]
                / "Scripts"
                / "verify_genesis_block07.py"
            ),
            str(pack),
            "--prepare-signing-envelope",
            "--signer-algorithm",
            authority.algorithm,
            "--verification-key-env",
            "OFFLINE_SEAL_TEST_KEY",
            "--expected-previous-block",
            PREV,
            "--signer-key-id",
            authority.key_id,
            "--signer-vault-ref",
            authority.key_vault_ref,
            "--signer-thumbprint",
            authority.certificate_thumbprint,
            "--signer-certificate",
            str(certificate),
        ],
        capture_output=True,
        text=True,
        timeout=30,
        env={**os.environ, "OFFLINE_SEAL_TEST_KEY": key.hex()},
    )
    assert pack.read_bytes() == original
    output = json.loads(result.stdout)
    if tamper:
        assert result.returncode == 1
        assert output["errorCode"] == "GENESIS_VERIFICATION_INPUT_INVALID"
        return
    assert result.returncode == 0, result.stderr
    assert output["status"] == "AWAITING_SIGNATURE"
    assert output["executionAuthorized"] is False
    signing_payload = base64.b64decode(output["payloadBase64"])
    assert signing_payload == seal_signing_bytes(output["envelope"], authority)
    assert (
        base64.b64decode(output["digestBase64"])
        == hashlib.sha256(signing_payload).digest()
    )
    _rsa_cosign(output["envelope"], authority, private_key)
    verified = verify_sealed_block07(
        output["envelope"], verification_key=key, signer_authority=authority
    )
    assert _status(verified, "B07-14") is CheckStatus.PASS
    assert verified.canonical is False


@pytest.mark.parametrize("rsa_seal_authority", [{"algorithm": "ES256"}], indirect=True)
@pytest.mark.parametrize("mutation", ["none", "short", "der", "algorithm", "payload"])
def test_es256_uses_keyvault_p1363_signature(tmp_path, rsa_seal_authority, mutation):
    import base64

    from cryptography.hazmat.primitives import hashes
    from cryptography.hazmat.primitives.asymmetric import ec

    from korenet_infrastructure.genesis.block07_canonical import seal_signing_bytes

    private_key, authority = rsa_seal_authority
    key = secrets.token_bytes(32)
    envelope = _sealed(
        tmp_path,
        key,
        signer_key_id=authority.key_id,
        signer_certificate_thumbprint=authority.certificate_thumbprint,
    )
    _rsa_cosign(envelope, authority, private_key)
    assert len(base64.b64decode(envelope["sovereign_signature_base64"])) == 64
    if mutation == "short":
        envelope["sovereign_signature_base64"] = base64.b64encode(b"x" * 63).decode(
            "ascii"
        )
    elif mutation == "der":
        envelope["sovereign_signature_base64"] = base64.b64encode(
            private_key.sign(
                seal_signing_bytes(envelope, authority), ec.ECDSA(hashes.SHA256())
            )
        ).decode("ascii")
    elif mutation == "algorithm":
        envelope["sovereign_signature_algorithm"] = "RS256"
    elif mutation == "payload":
        envelope["evidence"]["operator_metadata"] = "altered"
    verified = verify_sealed_block07(
        envelope, verification_key=key, signer_authority=authority
    )
    assert _status(verified, "B07-14") is (
        CheckStatus.PASS if mutation == "none" else CheckStatus.FAIL
    )
    assert verified.canonical is False


@pytest.mark.parametrize(
    "rsa_seal_authority", [{"algorithm": "ES256", "curve": "P-384"}], indirect=True
)
def test_es256_rejects_other_ec_curves(rsa_seal_authority):
    from korenet_infrastructure.genesis.block07_signature import load_trusted_signer_key

    _, authority = rsa_seal_authority
    with pytest.raises(ValueError, match="P-256"):
        load_trusted_signer_key(
            authority.certificate_pem,
            authority.certificate_thumbprint,
            authority.algorithm,
        )


def test_failed_signature_makes_signer_trust_fail(tmp_path):
    key = secrets.token_bytes(32)
    envelope = _sealed(tmp_path, key, signer_key_id="genesis-signer-01")
    result = verify_sealed_block07(
        envelope,
        verification_key=secrets.token_bytes(32),
        signer_authority=_authority(certificate_thumbprint="a" * 40),
    )
    assert _status(result, "B07-16") is CheckStatus.FAIL
    assert _status(result, "B07-14") is CheckStatus.FAIL


def test_sealed_pack_never_becomes_canonical_through_signer_trust(tmp_path):
    key = secrets.token_bytes(32)
    envelope = _sealed(
        tmp_path,
        key,
        signer_key_id="genesis-signer-01",
        signer_certificate_thumbprint="a" * 40,
    )
    result = verify_sealed_block07(
        envelope,
        verification_key=key,
        signer_authority=_authority(certificate_thumbprint="a" * 40),
    )
    assert result.canonical is False


@pytest.mark.parametrize("expected", [1, False, b"a" * 64, "", "bad"])
def test_invalid_expected_commitment_returns_failed_check(expected):
    result = verify_block07(evidence(), expected_commitment=expected)
    assert _status(result, "B07-04") is CheckStatus.FAIL
    json.dumps(result.to_dict())


def test_repeated_matching_registry_entries_are_not_conflicts():
    pack = evidence()
    digest = compute_commitment(pack)
    result = verify_block07(pack, known_commitments=[digest, digest.upper()])
    assert _status(result, "B07-13") is CheckStatus.PASS
    assert result.canonical is False


def test_result_serialises_for_machine_consumption():
    payload = verify_block07(evidence()).to_dict()
    assert set(payload) == {
        "canonical",
        "commitment",
        "protocolVersion",
        "failedCount",
        "unresolvedCount",
        "checks",
    }
    assert all(
        set(c) == {"id", "question", "status", "detail"} for c in payload["checks"]
    )
    json.dumps(payload)  # must be JSON-serialisable for audit/Sentinel emission


# ── Chain linkage, B07-18 (§3) ───────────────────────────────────────────────

PREV = "0x" + "9" * 64


def test_canonical_projection_key_set_is_pinned():
    """The projection must never pass through unknown keys.

    If it did, a sealed pack could embed its own commitment and the commitment
    would stop being stable. The report calls this out as the fragility to guard.
    """
    canonical = build_canonical_block07(evidence(previous_block_hash=PREV))
    assert set(canonical) == {
        "protocolVersion",
        "chainId",
        "deployerAddress",
        "previousBlock",
        "sarb",
        "investec",
        "m1Burn",
    }
    noise = build_canonical_block07(
        evidence(
            previous_block_hash=PREV,
            operator_note="ignore me",
            canonical_commitment="x",
        )
    )
    assert noise == canonical


def test_absent_previous_block_is_unresolved_not_passed():
    result = verify_block07(evidence())
    assert _status(result, "B07-18") is CheckStatus.UNRESOLVED
    assert result.canonical is False


@pytest.mark.parametrize("bad", ["0xdeadbeef", "not-a-hash", "0x" + "z" * 64, 7, ""])
def test_malformed_previous_block_fails(bad):
    result = verify_block07(evidence(previous_block_hash=bad))
    assert _status(result, "B07-18") is CheckStatus.FAIL


def test_wellformed_previous_block_without_expectation_is_unresolved():
    result = verify_block07(evidence(previous_block_hash=PREV))
    assert _status(result, "B07-18") is CheckStatus.UNRESOLVED


def test_previous_block_mismatch_fails():
    result = verify_block07(
        evidence(previous_block_hash=PREV), expected_previous_block="0x" + "8" * 64
    )
    assert _status(result, "B07-18") is CheckStatus.FAIL


def test_previous_block_match_passes_and_is_case_insensitive():
    result = verify_block07(
        evidence(previous_block_hash=PREV.upper().replace("0X", "0x")),
        expected_previous_block=PREV,
    )
    assert _status(result, "B07-18") is CheckStatus.PASS


def test_malformed_expectation_fails_rather_than_being_ignored():
    result = verify_block07(
        evidence(previous_block_hash=PREV), expected_previous_block="garbage"
    )
    assert _status(result, "B07-18") is CheckStatus.FAIL


def test_previous_block_is_committed_to():
    """An unlinked pack must not share a commitment with a linked one."""
    unlinked = compute_commitment(evidence())
    linked = compute_commitment(evidence(previous_block_hash=PREV))
    other = compute_commitment(evidence(previous_block_hash="0x" + "8" * 64))
    assert len({unlinked, linked, other}) == 3


# ── Signer authority, B07-14 (§5) ────────────────────────────────────────────


def _authority(**kw):
    base = {
        "key_id": "genesis-signer-01",
        "key_vault_ref": "https://vault.example/keys/genesis-signer-01",
    }
    base.update(kw)
    return SignerAuthority(**base)


@pytest.mark.parametrize(
    "kw",
    [
        {"key_id": ""},
        {"key_id": "   "},
        {"key_id": None},
        {"key_vault_ref": ""},
        {"key_vault_ref": None},
        {"certificate_thumbprint": "nothex"},
        {"certificate_thumbprint": "ab"},
    ],
)
def test_signer_authority_rejects_unusable_declarations(kw):
    with pytest.raises(ValueError):
        _authority(**kw)


def _sealed(tmp_path, key, **envelope_extra):
    from korenet_infrastructure.sovereign._evidence import seal_phase

    payload = evidence()
    payload.pop("lick_signature")
    payload["canonical_commitment"] = compute_commitment(payload)
    sealed = seal_phase(key, tmp_path, "block07-signer-test", payload)
    envelope = json.loads(Path(sealed["evidence_path"]).read_text())
    envelope.update(envelope_extra)
    return envelope


def test_verified_hmac_without_declared_authority_stays_unresolved(tmp_path):
    key = secrets.token_bytes(32)
    envelope = _sealed(tmp_path, key, signer_key_id="genesis-signer-01")
    result = verify_sealed_block07(envelope, verification_key=key)
    assert _status(result, "B07-16") is CheckStatus.PASS
    assert _status(result, "B07-14") is CheckStatus.UNRESOLVED


def test_declared_authority_without_signer_claim_is_unresolved(tmp_path):
    key = secrets.token_bytes(32)
    envelope = _sealed(tmp_path, key)
    result = verify_sealed_block07(
        envelope, verification_key=key, signer_authority=_authority()
    )
    assert _status(result, "B07-14") is CheckStatus.UNRESOLVED


def test_signer_mismatch_fails(tmp_path):
    key = secrets.token_bytes(32)
    envelope = _sealed(tmp_path, key, signer_key_id="some-other-key")
    result = verify_sealed_block07(
        envelope, verification_key=key, signer_authority=_authority()
    )
    assert _status(result, "B07-14") is CheckStatus.FAIL


def test_matching_signer_without_trust_anchor_is_unresolved(tmp_path):
    key = secrets.token_bytes(32)
    envelope = _sealed(tmp_path, key, signer_key_id="genesis-signer-01")
    result = verify_sealed_block07(
        envelope, verification_key=key, signer_authority=_authority()
    )
    assert _status(result, "B07-14") is CheckStatus.UNRESOLVED


def test_fully_anchored_signer_passes(tmp_path, rsa_seal_authority):
    private_key, authority = rsa_seal_authority
    key = secrets.token_bytes(32)
    envelope = _sealed(
        tmp_path,
        key,
        signer_key_id=authority.key_id,
        signer_certificate_thumbprint=authority.certificate_thumbprint.lower(),
    )
    _rsa_cosign(envelope, authority, private_key)
    result = verify_sealed_block07(
        envelope,
        verification_key=key,
        signer_authority=authority,
    )
    assert _status(result, "B07-14") is CheckStatus.PASS


def test_thumbprint_mismatch_fails(tmp_path):
    key = secrets.token_bytes(32)
    envelope = _sealed(
        tmp_path,
        key,
        signer_key_id="genesis-signer-01",
        signer_certificate_thumbprint="b" * 40,
    )
    result = verify_sealed_block07(
        envelope,
        verification_key=key,
        signer_authority=_authority(certificate_thumbprint="a" * 40),
    )
    assert _status(result, "B07-14") is CheckStatus.FAIL


def test_failed_signature_makes_signer_trust_fail(tmp_path):
    key = secrets.token_bytes(32)
    envelope = _sealed(tmp_path, key, signer_key_id="genesis-signer-01")
    result = verify_sealed_block07(
        envelope,
        verification_key=secrets.token_bytes(32),
        signer_authority=_authority(certificate_thumbprint="a" * 40),
    )
    assert _status(result, "B07-16") is CheckStatus.FAIL
    assert _status(result, "B07-14") is CheckStatus.FAIL


def test_sealed_pack_never_becomes_canonical_through_signer_trust(tmp_path):
    key = secrets.token_bytes(32)
    envelope = _sealed(
        tmp_path,
        key,
        signer_key_id="genesis-signer-01",
        signer_certificate_thumbprint="a" * 40,
    )
    result = verify_sealed_block07(
        envelope,
        verification_key=key,
        signer_authority=_authority(certificate_thumbprint="a" * 40),
    )
    assert result.canonical is False
