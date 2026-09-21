from __future__ import annotations

import importlib.util
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
MODULE_PATH = ROOT / "services/shared/portal_sync_contract.py"
SPEC = importlib.util.spec_from_file_location("portal_sync_contract", MODULE_PATH)
assert SPEC and SPEC.loader
sync_contract = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(sync_contract)


def test_complete_sync_requires_all_records_and_targets() -> None:
    summary = sync_contract.build_sync_summary(
        attempted=2,
        succeeded=2,
        targets=[{"ok": True}, {"ok": True}],
    )

    assert summary["success"] is True
    assert summary["synchronized"] is True
    assert sync_contract.sync_http_status(summary) == 200


def test_partial_or_unacknowledged_sync_fails_closed() -> None:
    summary = sync_contract.build_sync_summary(
        attempted=2,
        succeeded=2,
        targets=[{"ok": True}, {"ok": False, "http_status": 502}],
    )

    assert summary["success"] is False
    assert summary["synchronized"] is False
    assert sync_contract.sync_http_status(summary) == 502


def test_empty_source_or_missing_target_cannot_claim_sync() -> None:
    empty = sync_contract.build_sync_summary(attempted=0, succeeded=0, targets=[])
    missing_target = sync_contract.build_sync_summary(
        attempted=1, succeeded=1, targets=[]
    )

    assert empty["success"] is False
    assert sync_contract.sync_http_status(empty) == 503
    assert missing_target["success"] is False
    assert sync_contract.sync_http_status(missing_target) == 502


def test_portals_use_supported_checked_korenet_sync_contract() -> None:
    crm_source = (ROOT / "services/crm-portal/app.py").read_text(encoding="utf-8")
    ncd_source = (ROOT / "services/ncd-portal/app.py").read_text(encoding="utf-8")

    assert "_crm_korenet_post_checked(" in crm_source
    assert '"/api/v1/crm/sync/ncd-instruments"' in crm_source
    assert "_korenet_api_post_checked(" in ncd_source
    assert '"/api/v1/instruments"' not in ncd_source
    assert '"/api/v1/crm/sync/ncd-instruments"' in ncd_source