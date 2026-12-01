import json
import os

from Scripts import release_manager


def make_tx():
    return {
        "transaction": {
            "koreId": "K-1",
            "uetr": "U-1",
            "amount": "10",
            "currency": "USD",
            "destination": {"vaultId": "V-1", "pid": "P-1"},
        }
    }


def test_build_recon_report_empty():
    report = release_manager.build_recon_report([])
    assert report["count"] == 0
    assert report["totals_by_currency"] == {}
    assert report["issues"] == []


def test_build_recon_report_with_tx(tmp_path, monkeypatch):
    tx = make_tx()
    report = release_manager.build_recon_report([tx])
    assert report["count"] == 1
    assert report["totals_by_currency"].get("USD") == 10.0
    # issues may include missing signature
    assert isinstance(report["issues"], list)


def test_resync_payload_fields():
    tx = make_tx()
    payload = release_manager.resync_kip_visibility_payload(tx)
    assert payload["koreId"] == "K-1"
    assert payload["vaultId"] == "V-1"
    assert payload["pid"] == "P-1"
