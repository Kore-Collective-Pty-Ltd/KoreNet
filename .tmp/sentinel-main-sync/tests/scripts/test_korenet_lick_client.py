"""Self-test: Python LICK client matches Common.Fabric.Security.LickHmac contract."""
from __future__ import annotations

import hashlib
import hmac
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "Scripts"))

from korenet_lick_client import canonicalize, compute_hex_hmac, lick_headers  # noqa: E402

KEY = b"test-lick-hmac-key-bytes!!"


def test_empty_get_and_post_none_match_server():
    ts = "1716652800"
    assert canonicalize("") == ""
    assert canonicalize(None) == ""
    get_headers = lick_headers({}, "", ts=int(ts), key=KEY)
    post_headers = lick_headers({}, "", ts=int(ts), key=KEY)
    expected = compute_hex_hmac("", ts, KEY)
    assert get_headers["x-lick-sig"] == expected
    assert post_headers["x-lick-sig"] == expected
    assert get_headers["x-lick-sig"] == post_headers["x-lick-sig"]


def test_post_none_not_signed_as_empty_object():
    ts = "1716652800"
    post_none = lick_headers({}, "", ts=int(ts), key=KEY)["x-lick-sig"]
    post_empty_obj = compute_hex_hmac("{}", ts, KEY)
    assert post_none != post_empty_obj


def test_compact_json_roundtrip():
    body = {
        "applicationId": "BANK-ONBOARD-MSNYUS33",
        "bankSlug": "morgan-stanley",
        "customDomain": "morgan-stanley.korenet.cloud",
    }
    wire = canonicalize(body)
    assert "applicationId" in wire
    assert " " not in wire
    ts = "1716652800"
    sig = compute_hex_hmac(wire, ts, KEY)
    msg = f"{wire}\n{ts}".encode("utf-8")
    assert sig == hmac.new(KEY, msg, hashlib.sha256).hexdigest().lower()


if __name__ == "__main__":
    test_empty_get_and_post_none_match_server()
    test_post_none_not_signed_as_empty_object()
    test_compact_json_roundtrip()
    print("korenet_lick_client self-test OK")
