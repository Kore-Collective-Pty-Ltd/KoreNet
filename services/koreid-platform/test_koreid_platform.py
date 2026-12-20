"""KoreID Sovereign Identity Platform — test suite (no stubs; real crypto).

Run:
    cd services/koreid-platform
    PYTHONPATH="$PWD:$PWD/../shared" pytest test_koreid_platform.py -v
"""

from __future__ import annotations

import base64
import hashlib
import os
import sys
from datetime import datetime, timezone

import pytest

sys.path.insert(0, os.path.dirname(__file__))
sys.path.insert(
    0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "shared"))
)

import crypto  # noqa: E402
import risk as risk_mod  # noqa: E402
import validators as val  # noqa: E402
from cryptography.hazmat.primitives import hashes, serialization  # noqa: E402
from cryptography.hazmat.primitives.asymmetric import ec  # noqa: E402
from domain import (  # noqa: E402
    AssuranceLevel,
    IdentityAggregate,
    IdentityError,
    IdentityStatus,
)
from vc import VerifiableCredentialService  # noqa: E402

# --------------------------------------------------------------------------- crypto


def test_ed25519_detached_jws_roundtrip():
    priv, pub = crypto.generate_ed25519_keypair()
    payload = {"sub": "alice", "n": 42}
    jws = crypto.sign_detached_jws(priv, payload)
    assert crypto.verify_detached_jws(pub, payload, jws) is True
    # tamper detection
    assert crypto.verify_detached_jws(pub, {"sub": "alice", "n": 43}, jws) is False


def test_aes_gcm_vault_roundtrip_and_tamper():
    key = os.urandom(32)
    vault = crypto.CredentialVault(key=key)
    sealed = vault.seal(b"passport:L898902C3")
    assert vault.open(sealed) == b"passport:L898902C3"
    with pytest.raises(crypto.CryptoError):
        vault.open(sealed[:-2] + "xy")  # corrupt ciphertext -> tamper


def test_vault_fail_closed_without_key():
    vault = crypto.CredentialVault(key=None)
    if not vault.configured:
        with pytest.raises(crypto.CryptoError):
            vault.seal(b"secret")


def test_webauthn_es256_assertion_roundtrip():
    sk = ec.EllipticCurvePrivateKey = ec.generate_private_key(ec.SECP256R1())
    pub_point = sk.public_key().public_bytes(
        serialization.Encoding.X962, serialization.PublicFormat.UncompressedPoint
    )
    authenticator_data = os.urandom(32) + b"\x01" + (1).to_bytes(4, "big")
    client_data_json = b'{"type":"webauthn.get","challenge":"abc"}'
    signed = authenticator_data + hashlib.sha256(client_data_json).digest()
    signature = sk.sign(signed, ec.ECDSA(hashes.SHA256()))
    assert (
        crypto.verify_webauthn_assertion(
            algorithm="ES256",
            public_key_raw=pub_point,
            authenticator_data=authenticator_data,
            client_data_json=client_data_json,
            signature=signature,
        )
        is True
    )
    # wrong client data -> fail
    assert (
        crypto.verify_webauthn_assertion(
            algorithm="ES256",
            public_key_raw=pub_point,
            authenticator_data=authenticator_data,
            client_data_json=b"tampered",
            signature=signature,
        )
        is False
    )


# --------------------------------------------------------------------------- validators


def test_mrz_check_digit_known_vector():
    # ICAO 9303 canonical example fields
    assert val.mrz_check_digit("L898902C3") == 6
    assert val.mrz_check_digit("740812") == 2
    assert val.mrz_check_digit("120415") == 9


def test_passport_mrz_checksums_pass_but_expired():
    line1 = "P<UTOERIKSSON<<ANNA<MARIA<<<<<<<<<<<<<<<<<<<"
    line2 = "L898902C36UTO7408122F1204159ZE184226B<<<<<10"
    res = val.validate_passport(line1, line2, today=datetime(2026, 7, 17).date())
    assert res["checksumFailures"] == []  # all check digits correct
    assert res["documentNumber"] == "L898902C3"
    assert res["issuingCountry"] == "UTO"
    assert res["expired"] is True  # 2012 expiry
    assert res["valid"] is False


def test_luhn():
    assert val.verify_luhn("453957XXXXXX1486") is True  # valid Luhn
    assert val.verify_luhn("4539578763621487") is False


def test_drivers_license_aamva():
    barcode = (
        "@\nANSI 636000\nDAQD12345678\nDCSDOE\nDACJOHN\n" "DBB01151990\nDBA01152030\n"
    )
    res = val.validate_drivers_license(barcode, today=datetime(2026, 7, 17).date())
    assert res["licenceNumber"] == "D12345678"
    assert res["surname"] == "DOE"
    assert res["expired"] is False
    assert res["valid"] is True


def test_liveness_score():
    live = val.liveness_score(
        {
            "texture_entropy": 0.9,
            "depth_consistency": 0.95,
            "micro_motion": 0.8,
            "specular_reflection": 0.85,
            "frequency_artifact": 0.05,
            "audio_prosody": 0.7,
        }
    )
    assert live["disposition"] == "live"
    spoof = val.liveness_score(
        {"texture_entropy": 0.2, "depth_consistency": 0.1, "frequency_artifact": 0.9}
    )
    assert spoof["disposition"] == "spoof"


# --------------------------------------------------------------------------- risk / fraud


def test_device_trust_scorer():
    scorer = risk_mod.DeviceTrustScorer()
    high = scorer.score(
        {
            "attestation_passed": True,
            "known_device": True,
            "os_up_to_date": True,
            "screen_lock": True,
            "not_rooted": True,
            "not_emulator": True,
        }
    )
    assert high == 1.0
    assert scorer.score({}) == 0.0


def test_geo_velocity_impossible_travel():
    t1 = datetime(2026, 7, 17, 10, 0, tzinfo=timezone.utc)
    t2 = datetime(2026, 7, 17, 10, 30, tzinfo=timezone.utc)
    # London -> New York in 30 minutes => impossible
    kmh = risk_mod.geo_velocity_kmh(51.5, -0.12, t1, 40.71, -74.0, t2)
    assert kmh > risk_mod.RiskEngine.IMPOSSIBLE_TRAVEL_KMH


def test_risk_engine_decisions():
    eng = risk_mod.RiskEngine()
    allow = eng.evaluate(
        device_trust=0.95, behavioral=0.95, ip_reputation=0.9, assurance_level="IAL2"
    )
    assert allow.outcome == "allow"
    deny = eng.evaluate(device_trust=0.1, behavioral=0.9, watchlist_hit=True)
    assert deny.outcome == "deny"
    step = eng.evaluate(
        device_trust=0.55,
        behavioral=0.5,
        ip_reputation=0.5,
        new_device=True,
        assurance_level="IAL1",
    )
    assert step.outcome in {"step_up", "deny"}


def test_fraud_graph_ring():
    g = risk_mod.FraudIdentityGraph()
    g.link("id1", ["device:A", "email:x"])
    g.link("id2", ["device:A"])  # shares device with id1
    g.link("id3", ["email:x"])  # shares email with id1
    g.link("id4", ["device:Z"])  # isolated
    ring = g.ring_risk("id1")
    assert set(ring["members"]) == {"id1", "id2", "id3"}
    assert g.ring_risk("id4")["ringSize"] == 1


def test_jaro_winkler_and_watchlist():
    assert risk_mod.jaro_winkler("MARTHA", "MARHTA") > 0.9
    screener = risk_mod.WatchlistScreener(threshold=0.9)
    screener.load([{"name": "OSAMA BIN LADEN", "list": "OFAC-SDN", "program": "SDGT"}])
    hit = screener.screen("OSAMA BIN LADEN")
    assert hit["hit"] is True and hit["disposition"] == "suspend"
    clean = screener.screen("JANE ORDINARY")
    assert clean["hit"] is False


# --------------------------------------------------------------------------- domain (event sourcing)


def test_identity_event_sourcing_and_rehydration():
    agg, reg = IdentityAggregate.register(
        subject_ref="ref-1",
        subject_type="person",
        display_name="Jane Doe",
        correlation_id="c1",
    )
    assert agg.status == IdentityStatus.PROVISIONAL
    assert agg.kore_id.startswith("KID-ACC-KOREID-")

    e_did = agg.create_did(
        verification_method_id="key-1",
        public_key_multibase="zABC",
        key_type="Ed25519",
        correlation_id="c1",
    )
    e_kyc = agg.mark_kyc_verified(
        assurance_level="IAL2",
        method="doc",
        document_type="passport",
        document_country="ZA",
        correlation_id="c1",
    )
    assert agg.status == IdentityStatus.ACTIVE
    assert agg.assurance_level == AssuranceLevel.IAL2

    # rehydrate from the event stream -> identical state
    rebuilt = IdentityAggregate.rehydrate(agg.aggregate_id, [reg, e_did, e_kyc])
    assert rebuilt.snapshot() == agg.snapshot()


def test_watchlist_hit_suspends_identity():
    agg, _ = IdentityAggregate.register(
        subject_ref="r", subject_type="person", display_name="X", correlation_id="c"
    )
    agg.record_watchlist_hit(
        list_name="OFAC",
        matched_name="X",
        score=0.99,
        disposition="suspend",
        correlation_id="c",
    )
    assert agg.status == IdentityStatus.SUSPENDED
    with pytest.raises(IdentityError):
        agg.mark_kyc_verified(
            assurance_level="IAL2",
            method="d",
            document_type="passport",
            document_country="ZA",
            correlation_id="c",
        )


def test_invalid_subject_type_fails_closed():
    with pytest.raises(IdentityError):
        IdentityAggregate.register(
            subject_ref="r", subject_type="alien", display_name="X", correlation_id="c"
        )


# --------------------------------------------------------------------------- VC


def test_verifiable_credential_issue_and_verify():
    svc = VerifiableCredentialService()
    vc = svc.issue(
        subject_did="did:kore:abc#1",
        credential_type="AMLCleared",
        claims={"cleared": True},
        credential_id="cred-1",
        valid_days=30,
    )
    result = svc.verify(vc)
    assert result["valid"] is True
    # tamper the claim -> invalid signature
    vc["credentialSubject"]["cleared"] = False
    assert svc.verify(vc)["valid"] is False
