"""KoreOne chip HSM tests — attestation signing (fake HSM + software fallback) and
payment key custody. No real Azure calls."""

import os
import sys

import pytest

sys.path.insert(0, os.path.dirname(__file__))

from hsm import ChipHsmSigner, HsmError, PaymentKeyCustodian  # noqa: E402


class _FakeSig:
    def __init__(self, sig):
        self.signature = sig


class _FakeVerify:
    def __init__(self, ok):
        self.is_valid = ok


class _FakeHsmClient:
    """Deterministic fake HSM: signs by returning a fixed transform of the digest."""

    def __init__(self, url):
        self.url = url
        self._last = {}

    def sign(self, alg, digest):
        sig = bytes((b ^ 0x5A) for b in digest)
        self._last[digest] = sig
        return _FakeSig(sig)

    def verify(self, alg, digest, signature):
        return _FakeVerify(signature == bytes((b ^ 0x5A) for b in digest))


def test_software_dev_signer_roundtrip():
    signer = ChipHsmSigner(algorithm="RS256", key_url_resolver=lambda k: "", require_hsm=False)
    assert signer.mode == "software-dev"
    res = signer.sign(b"chip-payload")
    assert res.mode == "software-dev"
    assert signer.verify(b"chip-payload", res.signature, algorithm=res.algorithm)
    assert not signer.verify(b"tampered", res.signature, algorithm=res.algorithm)


def test_require_hsm_without_key_fails_closed():
    with pytest.raises(HsmError):
        ChipHsmSigner(algorithm="RS256", key_url_resolver=lambda k: "", require_hsm=True)


def test_hsm_signer_roundtrip_with_fake_client():
    signer = ChipHsmSigner(algorithm="RS256", key_url="kv://key", require_hsm=True,
                           client_factory=_FakeHsmClient)
    assert signer.mode == "hsm"
    res = signer.sign(b"chip-payload")
    assert res.mode == "hsm"
    assert res.key_reference == "kv://key"
    assert signer.verify(b"chip-payload", res.signature)
    assert not signer.verify(b"other", res.signature)


def test_unsupported_algorithm_fails_closed():
    with pytest.raises(HsmError):
        ChipHsmSigner(algorithm="MD5", key_url="kv://key")


def test_empty_payload_refused():
    signer = ChipHsmSigner(algorithm="RS256", key_url_resolver=lambda k: "", require_hsm=False)
    with pytest.raises(HsmError):
        signer.sign(b"")


def test_payment_key_custodian_software_dev():
    cust = PaymentKeyCustodian(key_url_resolver=lambda p: "", require_hsm=False)
    ref = cust.key_reference("emv-issuer-master", card_id="KORE-CRD-ABCD1234")
    assert ref.mode == "software-dev"
    assert ref.purpose == "emv-issuer-master"
    assert len(ref.kcv) == 6


def test_payment_key_custodian_hsm_ref():
    cust = PaymentKeyCustodian(key_url_resolver=lambda p: f"kv://{p}", require_hsm=True)
    ref = cust.key_reference("pin-encryption", card_id="KORE-CRD-ABCD1234")
    assert ref.mode == "hsm"
    assert ref.key_reference == "kv://pin-encryption"
    assert ref.key_type == "RSA-HSM"


def test_payment_key_custodian_rejects_unknown_purpose():
    cust = PaymentKeyCustodian(require_hsm=False)
    with pytest.raises(HsmError):
        cust.key_reference("not-a-purpose", card_id="KORE-CRD-ABCD1234")


def test_payment_key_custodian_kcv_deterministic():
    cust = PaymentKeyCustodian(require_hsm=False)
    a = cust.key_reference("card-authentication", card_id="KORE-CRD-ABCD1234")
    b = cust.key_reference("card-authentication", card_id="KORE-CRD-ABCD1234")
    c = cust.key_reference("card-authentication", card_id="KORE-CRD-ZZZZ9999")
    assert a.kcv == b.kcv
    assert a.kcv != c.kcv
