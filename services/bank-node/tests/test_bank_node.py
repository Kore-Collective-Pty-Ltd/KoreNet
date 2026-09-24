"""The node's job is authentication, so most of these assert a refusal.

The service directory is hyphenated and so cannot be imported as a package;
sibling services also share top-level module names, so the path is inserted
here rather than in a conftest (see services/fnb-bank-node/tests for why).
"""

import hashlib
import hmac
import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from bank_node import (  # noqa: E402  (path must be set before import)
    BankNode,
    InboundAuthError,
    channel_for,
    verify_signature,
)

BICS = ("CEKOSKBX", "FIRNZAJJ", "SBZAZAJJ")
SECRET = "s3cr3t-provisioned-by-the-bank"


def _env(bic="CEKOSKBX", secret=SECRET, **extra):
    env = {f"BANK_NODE_CALLBACK_SECRET_{bic}": secret} if secret else {}
    env.update(extra)
    return env


def _sign(body: bytes, secret: str = SECRET) -> str:
    return hmac.new(secret.encode(), body, hashlib.sha256).hexdigest()


def _node(env=None):
    return BankNode(BICS, environ=env if env is not None else _env())


BODY = json.dumps({"entryRef": "E1", "amount": "100.00"}).encode()


# --- authenticity -----------------------------------------------------------


def test_unprovisioned_bank_is_503_not_200():
    node = BankNode(BICS, environ={})
    out = node.handle_callback("CEKOSKBX", BODY, _sign(BODY))
    assert out.status_code == 503
    assert out.accepted is False
    assert "authenticity cannot be established" in out.reason


def test_missing_signature_is_refused():
    out = _node().handle_callback("CEKOSKBX", BODY, None)
    assert out.status_code == 401
    assert "signature header absent" in out.reason


def test_wrong_signature_is_refused():
    out = _node().handle_callback("CEKOSKBX", BODY, _sign(BODY, "wrong-secret"))
    assert out.status_code == 401
    assert "does not match" in out.reason


def test_tampered_body_is_refused():
    signature = _sign(BODY)
    tampered = json.dumps({"entryRef": "E1", "amount": "999999.00"}).encode()
    out = _node().handle_callback("CEKOSKBX", tampered, signature)
    assert out.status_code == 401


def test_valid_callback_is_accepted_and_hashed():
    out = _node().handle_callback("CEKOSKBX", BODY, _sign(BODY))
    assert out.status_code == 202
    assert out.accepted is True
    assert out.body_sha256 == hashlib.sha256(BODY).hexdigest()


def test_sha256_prefix_is_tolerated():
    out = _node().handle_callback("CEKOSKBX", BODY, f"sha256={_sign(BODY)}")
    assert out.accepted is True


def test_unregistered_bic_is_refused():
    out = _node().handle_callback("NOSUCHBIC", BODY, _sign(BODY))
    assert out.status_code == 404
    assert "no profile registered" in out.reason


def test_authentic_but_unparseable_body_is_reported_not_guessed():
    body = b"\x00not json"
    out = _node().handle_callback("CEKOSKBX", body, _sign(body))
    assert out.status_code == 400
    assert out.accepted is False


# --- per-bank isolation -----------------------------------------------------


def test_one_banks_secret_does_not_authenticate_another():
    env = _env("CEKOSKBX")
    out = BankNode(BICS, environ=env).handle_callback("SBZAZAJJ", BODY, _sign(BODY))
    assert out.status_code == 503, "SBZAZAJJ has no secret of its own"


def test_a_bank_can_be_disabled_without_removing_its_secret():
    env = _env("CEKOSKBX")
    env["BANK_NODE_DISABLED_CEKOSKBX"] = "true"
    out = BankNode(BICS, environ=env).handle_callback("CEKOSKBX", BODY, _sign(BODY))
    assert out.status_code == 503


def test_secret_is_read_per_call_so_rotation_needs_no_restart():
    env = _env("CEKOSKBX")
    node = BankNode(BICS, environ=env)
    assert node.handle_callback("CEKOSKBX", BODY, _sign(BODY)).accepted is True
    env["BANK_NODE_CALLBACK_SECRET_CEKOSKBX"] = "rotated"
    assert node.handle_callback("CEKOSKBX", BODY, _sign(BODY)).accepted is False


# --- visibility -------------------------------------------------------------


def test_unprovisioned_banks_stay_visible_in_readiness():
    report = BankNode(BICS, environ=_env("CEKOSKBX")).readiness()
    assert report["registeredBanks"] == 3
    assert report["inboundReadyBanks"] == 1
    assert report["banks"]["SBZAZAJJ"]["state"] == "NOT_PROVISIONED"
    assert report["banks"]["SBZAZAJJ"]["unmetRequirements"]


def test_counters_separate_accepted_from_refused():
    node = _node()
    node.handle_callback("CEKOSKBX", BODY, _sign(BODY))
    node.handle_callback("CEKOSKBX", BODY, None)
    assert (node.accepted, node.refused) == (1, 1)


def test_verify_signature_raises_rather_than_returning_false():
    with pytest.raises(InboundAuthError):
        verify_signature(BODY, None, SECRET)


def test_channel_without_secret_is_not_ready():
    assert channel_for("CEKOSKBX", {}).inbound_ready is False
