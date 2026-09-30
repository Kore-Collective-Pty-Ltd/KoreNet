import time

import os
import json
import tempfile
from datetime import datetime, timezone
from types import SimpleNamespace

import pytest

import importlib.util
from pathlib import Path

_REPO_ROOT = Path(__file__).resolve().parents[2]
_SCRIPT_DIR = _REPO_ROOT / "scripts"
if not _SCRIPT_DIR.is_dir():
    # Tracked directory is `Scripts/` (capital S); Linux filesystems are
    # case-sensitive so `scripts/` does not resolve there.
    _SCRIPT_DIR = _REPO_ROOT / "Scripts"
SCRIPT_PATH = _SCRIPT_DIR / "resync_all_payments_with_kip.py"
spec = importlib.util.spec_from_file_location("resync_script", str(SCRIPT_PATH))
if spec is None or spec.loader is None:
    pytest.skip("resync script not available for import", allow_module_level=True)
resync_script = importlib.util.module_from_spec(spec)
spec.loader.exec_module(resync_script)


def test_resync_offline_generates_packs(tmp_path, monkeypatch):
    offline = tmp_path / "offline_payments.json"
    out_dir = tmp_path / "out"
    payments = [
        {
            "pid": "PID-001",
            "uetr": "11111111-1111-1111-1111-111111111111",
            "trn": "TRN001",
            "amount": 1000,
            "currency": "USD",
            "senderBic": "CITIUS33XXX",
            "receiverBic": "BKTRUS33XXX",
            "orderingCustomer": "Kore Treasury",
            "beneficiaryName": "Acme LLC",
            "beneficiaryAccount": "1234567890",
            "koreId": "KORE-TXN-AAAA1111-BBBB",
            "message_format": "swift",
            "beneficiaryCountry": "US",
            "valueDate": datetime.now(timezone.utc).strftime("%Y-%m-%d"),
        },
        {
            "pid": "PID-002",
            "uetr": "22222222-2222-2222-2222-222222222222",
            "trn": "TRN002",
            "amount": 50000,
            "currency": "ZAR",
            "senderBic": "SBZAZAJJ",
            "receiverBic": "FIRNZAJJ",
            "orderingCustomer": "Kore Treasury",
            "beneficiaryName": "ACME SA",
            "beneficiaryAccount": "9876543210",
            "koreId": "KORE-TXN-CCCC2222-DDDD",
            "message_format": "swift",
            "beneficiaryCountry": "ZA",
            "valueDate": datetime.now(timezone.utc).strftime("%Y-%m-%d"),
        },
    ]
    with open(offline, "w") as f:
        json.dump(payments, f)

    monkeypatch.setenv("KIP_OFFLINE_PAYMENTS_JSON", str(offline))
    monkeypatch.setenv("KIP_OUT_DIR", str(out_dir))
    monkeypatch.setenv("KIP_BANK_STYLE", "absa")
    monkeypatch.setenv("KIP_LAYOUT", "slip")
    monkeypatch.setenv("SENTINEL_MODE", "mock")
    monkeypatch.setenv("KIP_FORCE_OFFLINE", "1")

    class DummyResp:
        def raise_for_status(self):
            raise Exception("offline")

    class DummySession:
        def get(self, *a, **kw):
            return DummyResp()

    res = resync_script.resync_all(out_dir=str(out_dir), layout="slip")
    assert res["count"] == 2
    assert len(res["packs"]) == 2

    for pack in res["packs"]:
        paths = pack["paths"]
        assert os.path.exists(paths["json"])
        assert os.path.exists(paths["pdf"])
        assert os.path.exists(paths["docx"])
        assert os.path.getsize(paths["json"]) > 0
        assert os.path.getsize(paths["pdf"]) > 0
        assert os.path.getsize(paths["docx"]) > 0


@pytest.mark.parametrize(
    "acct,expected", [("1234567890", True), ("", False), ("ABC123", False)]
)
def test_numeric_account_fallback(monkeypatch, tmp_path, acct, expected):
    payment = {
        "pid": "PID-X",
        "uetr": "33333333-3333-3333-3333-333333333333",
        "trn": "TRN003",
        "amount": 10,
        "currency": "USD",
        "senderBic": "CITIUS33XXX",
        "receiverBic": "BKTRUS33XXX",
        "orderingCustomer": "Kore Treasury",
        "beneficiaryName": "X Corp",
        "beneficiaryAccount": acct,
        "koreId": "KORE-TXN-XXXX0000-YYYY",
        "message_format": "swift",
        "beneficiaryCountry": "US",
        "valueDate": datetime.now(timezone.utc).strftime("%Y-%m-%d"),
    }
    ctx = resync_script._payment_to_ctx(payment)
    if expected:
        assert ctx.beneficiary_account == acct
    else:
        assert ctx.beneficiary_account.isdigit()


def test_readme_contains_resync_section():
    readme = Path(__file__).resolve().parents[2] / "README.KIP.md"
    text = readme.read_text()
    assert "Resync all historical payments with KIP" in text


def test_hmac_headers(monkeypatch):
    monkeypatch.setenv("LICK_AUTH_MODE", "hmac")
    monkeypatch.setenv("LICK_HMAC_SECRET", "c2VjcmV0")
    fixed_ts = 1700000000
    import time as _time

    monkeypatch.setattr(_time, "time", lambda: fixed_ts)
    body = {"a": 1}
    h = resync_script._auth_headers("GET", "x", body)
    assert h.get("x-lick-ts") == str(fixed_ts)
    assert "x-lick-sig" in h
    assert len(h["x-lick-sig"]) == 64


def test_auth_selection_prefers_hmac_over_bearer(monkeypatch):
    monkeypatch.setenv("LICK_AUTH_MODE", "auto")
    monkeypatch.setenv("LICK_HMAC_SECRET", "c2VjcmV0")
    monkeypatch.setenv("LICK_BEARER", "token-ignored")
    h = resync_script._auth_headers("GET", "x", {"b": 2})
    assert "x-lick-sig" in h
    assert "Authorization" not in h


def test_pagination_and_idempotency(monkeypatch, tmp_path):
    class DummyResp:
        def __init__(self, payload, status=200):
            self._payload = payload
            self.status_code = status

        def raise_for_status(self):
            if self.status_code >= 400:
                raise Exception("bad")

        def json(self):
            return self._payload

    pages = [
        {
            "items": [
                {
                    "pid": "P1",
                    "uetr": "11111111-1111-1111-1111-111111111111",
                    "amount": 1,
                    "currency": "USD",
                    "beneficiaryAccount": "1234567890",
                    "valueDate": "2025-01-01",
                }
            ]
        },
        {
            "items": [
                {
                    "pid": "P2",
                    "uetr": "22222222-2222-2222-2222-222222222222",
                    "amount": 2,
                    "currency": "USD",
                    "beneficiaryAccount": "1234567890",
                    "valueDate": "2025-01-02",
                }
            ]
        },
        {"items": []},
    ]
    calls = {"i": 0}

    def fake_get(url, headers=None, params=None, timeout=None):
        i = calls["i"]
        calls["i"] += 1
        idx = 0 if i == 0 else 1 if i == 1 else 2
        return DummyResp(pages[idx])

    from requests import Session as _S

    class DummySession(_S):
        def get(self, url, headers=None, params=None, timeout=None):
            return fake_get(url, headers, params, timeout)

    monkeypatch.setenv("KIP_FORCE_OFFLINE", "0")
    out_dir = tmp_path / "out"
    out_dir.mkdir()
    (out_dir / "KIP_P1_test.json").write_text("{}")
    monkeypatch.setenv("KIP_OUT_DIR", str(out_dir))
    resync_script.Session = DummySession  # type: ignore
    res = resync_script.resync_all(
        out_dir=str(out_dir), layout="slip", page_size=1, force=False
    )
    assert res["skipped"] == 1
    assert res["count"] == 1
    res2 = resync_script.resync_all(
        out_dir=str(out_dir), layout="slip", page_size=1, force=True
    )
    assert res2["count"] >= 1
