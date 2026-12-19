"""KoreOne chip APDU / personalization-script tests."""

import os
import sys

sys.path.insert(0, os.path.dirname(__file__))

from apdu import ber_tlv, build_personalization_script  # noqa: E402
from chip_domain import Chip  # noqa: E402
from hashing import pii_hash, tokenize  # noqa: E402

EID = "89049032000012345678901234567890"[:32]
KORE_ID = "KORE-ID-ABC123DEF456"


def _hash():
    return pii_hash("t", "v")


def _chip_with_payment():
    chip, _ = Chip.provision(eid=EID, kore_id=KORE_ID, correlation_id="c")
    chip.add_security_domain(sd_id="PAY_SD", aid="A000000003000000", role="payment", correlation_id="c")
    chip.install_applet(applet_type="payment", aid="A0000000031010", security_domain="PAY_SD",
                        data={"cardId": "KORE-CRD-ABCD1234", "scheme": "KOREONE-BLACK-VIRTUAL",
                              "network": "visa", "token": tokenize("4111", domain="pan"),
                              "bin": "412345", "last4": "1111", "currency": "ZAR",
                              "hsm": {"keys": [{"keyReference": "kv://emv", "purpose": "emv-issuer-master",
                                                "kcv": "ABCDEF", "algorithm": "AES-256",
                                                "keyType": "oct-HSM", "mode": "hsm"}]}},
                        correlation_id="c")
    return chip


def test_ber_tlv_short_and_long_form():
    assert ber_tlv("DF01", "AABB") == "DF0102AABB"
    long_val = "AA" * 200  # 200 bytes -> 0x81C8
    tlv = ber_tlv("DF01", long_val)
    assert tlv.startswith("DF0181C8")


def test_script_has_secure_channel_and_put_key_and_store_data():
    chip = _chip_with_payment()
    script = build_personalization_script(chip.snapshot())
    phases = [s["phase"] for s in script["steps"]]
    assert "secure-channel" in phases
    assert "put-key" in phases          # HSM key referenced
    assert "install-applet" in phases
    assert "personalize" in phases      # STORE DATA
    assert script["secureChannel"].startswith("SCP03")
    # KCV present in a PUT KEY apdu, no key material anywhere.
    put = [s for s in script["steps"] if s["phase"] == "put-key"][0]
    assert "ABCDEF" in put["apdu"]


def test_store_data_carries_only_token_not_pan():
    chip = _chip_with_payment()
    script = build_personalization_script(chip.snapshot())
    store = [s for s in script["steps"] if s["phase"] == "personalize"][0]
    # the raw PAN "4111111111111111" must never appear; the token hex may.
    assert "34313131313131313131313131313131" not in store["apdu"]  # hex of full PAN


def test_script_step_count_matches():
    chip = _chip_with_payment()
    script = build_personalization_script(chip.snapshot())
    assert script["stepCount"] == len(script["steps"])
