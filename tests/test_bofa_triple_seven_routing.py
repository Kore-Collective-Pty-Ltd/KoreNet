import sys
from pathlib import Path
from unittest.mock import patch

import korenet_infrastructure.sovereign as sovereign_package
from korenet_infrastructure.banking_rails.rail_dispatcher import RailDispatcher

with patch.dict(sys.modules):
    from Scripts import (
        execute_4one7_infinity_foundation_orchestration as foundation_orchestration,
    )


def test_collection_preserves_sovereign_package_identity() -> None:
    assert sys.modules["korenet_infrastructure.sovereign"] is sovereign_package


def test_resolve_connector_bic_maps_bofa_8char_prefix() -> None:
    dispatcher = RailDispatcher()
    dispatcher._connectors = {"BOFAUS3NXXX": object()}

    resolved = dispatcher._resolve_connector_bic("BOFAUS3N")

    assert resolved == "BOFAUS3NXXX"


def test_4one7_bofa_target_propagates_institution_context_and_iban_channel(
    monkeypatch, tmp_path: Path
) -> None:
    cfg = {
        "orderingInstitution": {
            "bic": "FIRNZAJJ",
            "account_ref": "KORE-FNB-TREASURY-ZAR-001",
            "account_number": "1234567890",
        },
        "globalFoundationBanks": [
            {
                "bank": "Bank of America",
                "swift": "BOFAUS3N",
                "currency": "USD",
                "iban": "US64SVBKUS6S3300958879",
                "institution_context": "bofa_triple_seven_capital",
                "beneficiary_name": "Triple Seven Capital",
            }
        ],
        "probeAmounts": {"USD": "70000000.00"},
    }
    env = {}
    captured_payload: dict = {}

    def _fake_retrieve(payload, _env, _correlation_id, lick_key=None):
        captured_payload.update(payload)
        return {"retrievalMode": "live", "unifiedPackId": "UP-BOFA-777"}

    def _fake_persist(_pack_dir, _unified, _correlation_id):
        return {"sides": {"left": {"json": {"ok": True}}, "right": {"json": {}}}}

    monkeypatch.setattr(
        foundation_orchestration, "retrieve_full_sovereign_stack", _fake_retrieve
    )
    monkeypatch.setattr(
        foundation_orchestration, "persist_unified_bilateral_pack", _fake_persist
    )

    target = foundation_orchestration._iter_foundation_targets(cfg)[0]
    row = foundation_orchestration._process_one_foundation_target(
        idx=1,
        target=target,
        cfg=cfg,
        env=env,
        batch_id="20260612T000000Z",
        batch_dir=tmp_path,
        skip_on_error=True,
        lick_key=None,
    )

    assert target["receiver_bic"] == "BOFAUS3N"
    assert row["status"] == "OK"
    assert captured_payload["deliveryChannel"] == "IBAN_AMD"
    assert captured_payload["beneficiaryIban"] == "US64SVBKUS6S3300958879"
    assert captured_payload["institutionContext"] == "bofa_triple_seven_capital"
