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
