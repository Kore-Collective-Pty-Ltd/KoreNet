import json

from app import deals, portal_bank


SETTLEMENTS = [
    {"koreId": "FNB-1", "bank": "First National Bank", "amount": 1},
    {"koreId": "STD-1", "bank": "Standard Bank", "amount": 2},
    {"koreId": "ABN-1", "bank": "ABN AMRO Bank N.V.", "amount": 3},
    {"koreId": "INV-1", "bank": "Investec Bank Limited", "amount": 4},
]


def _settlement_file(tmp_path):
    path = tmp_path / "visibility_settlements.json"
    path.write_text(json.dumps({"settlements": SETTLEMENTS}), encoding="utf-8")
    return path


def test_bank_hosts_filter_deals_settlements_and_payments(tmp_path, monkeypatch):
    path = _settlement_file(tmp_path)
    monkeypatch.setattr(deals, "_candidate_paths", lambda: [path])
    monkeypatch.setattr(portal_bank, "_candidate_paths", lambda: [path])
    monkeypatch.setattr(portal_bank.deal_detail_feed, "fetch_documents", lambda _: [])

    expected = {
        "fnb.korenet.cloud": "FNB-1",
        "standardbank.korenet.cloud": "STD-1",
        "abn-amro.korenet.cloud": "ABN-1",
    }
    for host, deal_id in expected.items():
        assert [row.deal_id for row in deals.load_deals(host)] == [deal_id]
        assert [row["koreId"] for row in portal_bank.settlements_feed(host)["settlements"]] == [deal_id]
        assert [row["koreId"] for row in portal_bank.payments_feed(host)["payments"]] == [deal_id]


def test_aggregator_operator_scope_combines_assigned_banks(tmp_path, monkeypatch):
    path = _settlement_file(tmp_path)
    monkeypatch.setattr(portal_bank, "_candidate_paths", lambda: [path])
    monkeypatch.setattr(portal_bank.deal_detail_feed, "fetch_documents", lambda _: [])
    rows = portal_bank.settlements_feed(
        "tenant.korenet.cloud", scope="fnb,standardbank,abn-amro"
    )["settlements"]
    assert [row["koreId"] for row in rows] == ["FNB-1", "STD-1", "ABN-1"]


def test_proof_of_reserves_is_bank_scoped(monkeypatch):
    monkeypatch.setattr(
        portal_bank,
        "fetch_proof_of_reserves",
        lambda: {"success": True, "vaults": SETTLEMENTS, "grandTotal": 10},
    )
    result = portal_bank.proof_of_reserves_feed("standardbank.korenet.cloud")
    assert [row["koreId"] for row in result["vaults"]] == ["STD-1"]
    assert result["grandTotal"] is None
    assert result["scoped"] is True


def test_proof_of_reserves_without_identifiable_collection_fails_closed(monkeypatch):
    monkeypatch.setattr(
        portal_bank,
        "fetch_proof_of_reserves",
        lambda: {"success": True, "grandTotal": 10},
    )
    result = portal_bank.proof_of_reserves_feed("fnb.korenet.cloud")
    assert result["success"] is False
    assert result["error"] == "scoped_proof_of_reserves_unavailable"