"""Tests for screening, KYC, and transaction monitoring."""

from __future__ import annotations

from acm.config import get_settings
from acm.models import ListType, MonitoringRule
from acm.monitoring import TransactionMonitor
from acm.screening import Screener, name_similarity


def test_name_similarity():
    assert name_similarity("Vladimir Ivanov", "Vladimir Ivanov") == 1.0
    assert name_similarity("BNY Mellon", "Bank of New York Mellon") > 0.0
    assert name_similarity("John Smith", "Vladimir Ivanov") < 0.3


def test_screening_hits_sanctioned_party(snapshot):
    hits = Screener(get_settings()).screen(snapshot.parties, snapshot.watchlist)
    by_party = {h.party_id for h in hits}
    assert "p2" in by_party  # Vladimir Ivanov matches OFAC + declared PEP
    assert "p1" not in by_party  # John Smith clean
    assert "p3" not in by_party
    # p2 has both an OFAC hit and a PEP posture
    p2_lists = {h.list_type for h in hits if h.party_id == "p2"}
    assert ListType.OFAC_SDN in p2_lists
    assert ListType.PEP in p2_lists


def test_kyc_gaps(snapshot):
    gaps = {g.party_id: g for g in Screener(get_settings()).kyc_gaps(snapshot.parties)}
    assert gaps["p1"].flagged is False  # complete
    assert gaps["p1"].completeness == 1.0
    assert gaps["p2"].flagged is True  # only 2 of 7 fields
    assert "tax_id" in gaps["p2"].missing_fields


def test_monitoring_rules(snapshot):
    alerts = TransactionMonitor(get_settings()).monitor(snapshot.transactions)
    rules = {a.rule for a in alerts}
    assert MonitoringRule.THRESHOLD in rules
    assert MonitoringRule.ROUND_AMOUNT in rules
    assert MonitoringRule.STRUCTURING in rules
    assert MonitoringRule.HIGH_RISK_JURISDICTION in rules
    assert MonitoringRule.VELOCITY in rules
    # structuring is highest-risk and attributed to p3
    struct = [a for a in alerts if a.rule == MonitoringRule.STRUCTURING]
    assert struct and struct[0].party_id == "p3"
    assert struct[0].risk_score >= 0.9


def test_high_risk_attributed_to_party(snapshot):
    alerts = TransactionMonitor(get_settings()).monitor(snapshot.transactions)
    hr = [a for a in alerts if a.rule == MonitoringRule.HIGH_RISK_JURISDICTION]
    assert hr and hr[0].party_id == "p2"
