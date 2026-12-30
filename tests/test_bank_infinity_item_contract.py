"""Regression for descriptive Infinity service records; no readiness or bank authority changes."""

from korenet_infrastructure.engines.bank_infinity_engine import (
    BankInfinityEngine,
    BankProfile,
)


def test_created_item_reports_authoritative_service_profile():
    engine = BankInfinityEngine.__new__(BankInfinityEngine)
    engine.profile = BankProfile(
        bank_name="Fixture Bank",
        bic="TESTZAJJ",
        currency="ZAR",
        corridor_vault_id="fixture-corridor",
        ssi_ref="fixture-ssi",
        nostro_ref="fixture-nostro",
        rail_subscription="fixture-rail",
        prefund_id="fixture-prefund",
    )
    engine._items = {}
    engine._operation_count = 0
    # The labels derive from the engine's configured profile, never caller data.
    record = engine.create(
        name="fixture", bank_name="Other Bank", service_type="Other Service"
    )
    assert record.bank_name == "Fixture Bank"
    assert record.service_type == "Infinity Engine"
    assert record.to_dict()["bank_name"] == "Fixture Bank"
    assert record.to_dict()["service_type"] == "Infinity Engine"
    assert engine.get(record.item_id) is record
    assert engine._operation_count == 1


def test_legacy_item_labels_are_projected_on_all_reads_without_rewriting_record():
    from korenet_infrastructure.engines.bank_infinity_engine import BankInfinityItem
    from korenet_infrastructure.services.scaffold_persistence import _record_from_dict

    engine = BankInfinityEngine.__new__(BankInfinityEngine)
    engine.profile = BankProfile(
        bank_name="Fixture Bank",
        bic="TESTZAJJ",
        currency="ZAR",
        corridor_vault_id="fixture-corridor",
        ssi_ref="fixture-ssi",
        nostro_ref="fixture-nostro",
        rail_subscription="fixture-rail",
        prefund_id="fixture-prefund",
    )
    legacy = _record_from_dict(
        BankInfinityItem, {"item_id": "fixture-legacy", "name": "legacy"}
    )
    named = BankInfinityItem(item_id="fixture-named", bank_name="Existing Label")
    engine._items = {legacy.item_id: legacy, named.item_id: named}
    engine._evaluations = []
    engine._operation_count = 0
    engine._initialized_at = "fixture"
    assert engine.get(legacy.item_id).bank_name == "Fixture Bank"
    assert engine.get("missing") is None
    assert engine.get(named.item_id) is named
    assert [item.bank_name for item in engine.list_all()] == [
        "Fixture Bank",
        "Existing Label",
    ]
    assert engine.get_dashboard()["items"][0]["bank_name"] == "Fixture Bank"
    assert engine.get_dashboard()["items"][0]["service_type"] == "Infinity Engine"
    assert legacy.bank_name == ""
    assert engine._items[legacy.item_id] is legacy
    assert engine._operation_count == 0
