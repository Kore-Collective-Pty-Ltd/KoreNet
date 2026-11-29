import pytest
from pathlib import Path

from korenet_infrastructure.services.payment_trade_finance_usance_lc_manager_r467 import (
    TradeFinanceUsanceLCManagerR467,
)
from korenet_infrastructure.services.payment_trade_finance_usance_lc_gateway_r467 import (
    TradeFinanceUsanceLCGatewayR467,
)
from korenet_infrastructure.services.payment_trade_finance_usance_lc_hub_r467 import (
    TradeFinanceUsanceLCHubR467,
)
from korenet_infrastructure.services.payment_trade_finance_usance_lc_engine_r467 import (
    TradeFinanceUsanceLCEngineR467,
)
from korenet_infrastructure.services.system_trade_finance_usance_lc_analytics_r467 import (
    TradeFinanceUsanceLCAnalyticsR467,
)
from korenet_infrastructure.services.tenant_trade_finance_usance_lc_dashboard_r467 import (
    TradeFinanceUsanceLCDashboardR467,
)
from korenet_infrastructure.services.tenant_trade_finance_usance_lc_portal_r467 import (
    TradeFinanceUsanceLCPortalR467,
)
from korenet_infrastructure.services.payment_trade_finance_usance_lc_r467 import (
    TradeFinanceUsanceLCR467,
)


def _build_service(tmp_path: Path, name: str) -> TradeFinanceUsanceLCR467:
    return TradeFinanceUsanceLCR467(persistence_file=tmp_path / name)


def _build_manager(tmp_path: Path, name: str) -> TradeFinanceUsanceLCManagerR467:
    service = _build_service(tmp_path, name)
    engine = TradeFinanceUsanceLCEngineR467(service=service)
    gateway = TradeFinanceUsanceLCGatewayR467(engine=engine)
    hub = TradeFinanceUsanceLCHubR467(gateway=gateway)
    return TradeFinanceUsanceLCManagerR467(hub=hub, engine=engine)


def test_issue_usance_lc_sets_maturity_from_tenor(tmp_path: Path):
    service = _build_service(tmp_path, "issue.json")

    record = service.issue_lc(
        applicant="Acme Importers",
        beneficiary="Global Export Ltd",
        issuing_bank="KoreNet Trade Bank",
        advising_bank="Harbor Advisers",
        amount=1250000.0,
        currency="USD",
        tenor_days=90,
        issue_date="2026-04-24T00:00:00+00:00",
        goods_description="Industrial parts",
    )

    assert record.status == "ISSUED"
    assert record.amount == 1250000.0
    assert record.currency == "USD"
    assert record.maturity_date == "2026-07-23T00:00:00+00:00"


def test_document_acceptance_and_maturity_then_settlement(tmp_path: Path):
    service = _build_service(tmp_path, "lifecycle.json")
    record = service.issue_lc(
        applicant="Acme Importers",
        beneficiary="Global Export Ltd",
        issuing_bank="KoreNet Trade Bank",
        amount=500000.0,
        tenor_days=30,
        issue_date="2026-04-01T00:00:00+00:00",
    )

    accepted = service.accept_documents(
        record.record_id,
        accepted_at="2026-04-05T00:00:00+00:00",
    )
    assert accepted.status == "UNVERIFIED"  # truth-wave: documents unverified, no external evidence
    assert accepted.documents_received_at == "2026-04-05T00:00:00+00:00"

    matured = service.mark_matured(
        record.record_id,
        matured_at="2026-05-01T00:00:00+00:00",
    )
    assert matured.status == "MATURED"

    settled = service.settle(
        record.record_id,
        settled_at="2026-05-01T00:00:00+00:00",
        settlement_reference="SETTLE-001",
    )
    assert settled.status == "UNCONFIRMED"  # truth-wave: settlement claim without rail evidence
    assert settled.metadata["settlement_reference"] == "SETTLE-001"


def test_cannot_settle_before_maturity_without_matured_status(tmp_path: Path):
    service = _build_service(tmp_path, "premature_settlement.json")
    record = service.issue_lc(
        applicant="Acme Importers",
        beneficiary="Global Export Ltd",
        issuing_bank="KoreNet Trade Bank",
        amount=500000.0,
        tenor_days=60,
        issue_date="2026-04-01T00:00:00+00:00",
    )
    service.accept_documents(record.record_id)

    with pytest.raises(ValueError, match="cannot be settled before maturity_date"):
        service.settle(record.record_id, settled_at="2026-04-15T00:00:00+00:00")


def test_dashboard_tracks_pending_settlement_and_statuses(tmp_path: Path):
    service = _build_service(tmp_path, "dashboard.json")
    first = service.issue_lc(
        applicant="Acme Importers",
        beneficiary="Global Export Ltd",
        issuing_bank="KoreNet Trade Bank",
        amount=100000.0,
        tenor_days=10,
    )
    second = service.issue_lc(
        applicant="Ocean Buyer",
        beneficiary="Steel Exporters",
        issuing_bank="KoreNet Trade Bank",
        amount=250000.0,
        tenor_days=15,
    )
    service.accept_documents(first.record_id)
    service.mark_discrepancy(second.record_id, "Invoice mismatch")

    dashboard = service.get_dashboard()

    assert dashboard["total"] == 2
    assert dashboard["total_exposure"] == 350000.0
    assert dashboard["pending_settlement"] == 350000.0
    assert dashboard["status_breakdown"]["UNVERIFIED"] == 1
    assert dashboard["status_breakdown"]["DISCREPANT"] == 1


def test_manager_and_tenant_facades_share_expected_trade_finance_view(tmp_path: Path):
    manager = _build_manager(tmp_path, "facades.json")
    dashboard_view = TradeFinanceUsanceLCDashboardR467(manager)
    portal = TradeFinanceUsanceLCPortalR467(manager)
    analytics = TradeFinanceUsanceLCAnalyticsR467(manager)

    record = portal.submit_application(
        applicant="Atlas Buyer",
        beneficiary="Port Export Co",
        issuing_bank="KoreNet Trade Bank",
        amount=750000.0,
        tenor_days=45,
        currency="USD",
    )
    manager.accept_documents(record.record_id)

    dashboard = dashboard_view.render()
    portal_state = portal.get_portal_state()
    summary = analytics.summarize()

    assert dashboard["service"] == "TradeFinanceUsanceLCDashboardR467"
    assert dashboard["tenant_summary"]["open_cases"] == 1
    assert portal_state["service"] == "TradeFinanceUsanceLCPortalR467"
    assert summary["service"] == "TradeFinanceUsanceLCAnalyticsR467"
    assert summary["total"] == 1
    assert summary["matured_count"] == 0
    assert summary["discrepant_count"] == 0


def test_persistence_reloads_records_from_store(tmp_path: Path):
    store = tmp_path / "usance_store.json"
    service = TradeFinanceUsanceLCR467(persistence_file=store)
    record = service.issue_lc(
        applicant="Persisted Buyer",
        beneficiary="Stored Exporter",
        issuing_bank="KoreNet Trade Bank",
        amount=333000.0,
        tenor_days=21,
        currency="USD",
    )

    reloaded = TradeFinanceUsanceLCR467(persistence_file=store)
    fetched = reloaded.get(record.record_id)

    assert fetched is not None
    assert fetched.applicant == "Persisted Buyer"
    assert reloaded.get_dashboard()["total"] == 1