"""Pay-pack acknowledgement must come from the live gpi tracker.

`swift_gpi_live.poll_gpi_payment` already queries SWIFT and is wired into the
rail connector, but the document path never reached it -- packs carried
`ACK-GPI-{uuid5(employee_id)}` while a real tracker sat one import away.
"""

import os

os.environ.setdefault("KORE_LICK_HMAC_KEY", "test-lick-key-0123456789abcdef")

import korenet_infrastructure.services.bank_documentation_service as svc

UETR = "11111111-1111-4111-8111-111111111111"


def _params(**kw):
    base = {"transactionId": "TX", "amount": 100.0, "currency": "ZAR", "uetr": UETR}
    base.update(kw)
    return base


def _stub(monkeypatch, payload):
    monkeypatch.setattr(svc, "poll_gpi_payment", lambda uetr, **kw: payload)


def test_unconfigured_tracker_never_presents_as_an_acknowledgement(monkeypatch):
    _stub(monkeypatch, {"status": "NOT_CONFIGURED", "trackerAvailable": False})
    ctx = svc.BankDocumentationService()._ctx_from_params(_params())

    assert ctx.bank_ack == ""
    assert ctx.uetr_search_ok is False
    assert ctx.settlement_confirmed is False


def test_query_failure_never_presents_as_an_acknowledgement(monkeypatch):
    _stub(monkeypatch, {"status": "GPI_QUERY_FAILED", "trackerAvailable": True})
    ctx = svc.BankDocumentationService()._ctx_from_params(_params())

    assert ctx.bank_ack == ""
    assert ctx.transfer_track_ok is False


def test_in_process_status_is_tracked_but_not_settled(monkeypatch):
    _stub(
        monkeypatch,
        {"status": "ACSP", "trackerAvailable": True, "lastUpdated": "2026-09-21T10:00:00Z"},
    )
    ctx = svc.BankDocumentationService()._ctx_from_params(_params())

    assert ctx.bank_ack == "GPI-ACSP-2026-09-21T10:00:00Z"
    assert ctx.uetr_search_ok is True
    assert ctx.settlement_confirmed is False


def test_completed_status_settles(monkeypatch):
    _stub(
        monkeypatch,
        {"status": "ACCC", "trackerAvailable": True, "lastUpdated": "2026-09-21T10:00:00Z"},
    )
    ctx = svc.BankDocumentationService()._ctx_from_params(_params())

    assert ctx.settlement_confirmed is True
    assert "ACCC" in ctx.bank_ack


def test_rejected_status_is_recorded_and_not_settled(monkeypatch):
    _stub(
        monkeypatch,
        {"status": "RJCT", "trackerAvailable": True, "lastUpdated": "2026-09-21T10:00:00Z"},
    )
    ctx = svc.BankDocumentationService()._ctx_from_params(_params())

    assert "RJCT" in ctx.bank_ack
    assert ctx.settlement_confirmed is False


def test_caller_supplied_acknowledgement_skips_the_tracker(monkeypatch):
    def _fail(*a, **kw):
        raise AssertionError("tracker must not be polled when evidence is supplied")

    monkeypatch.setattr(svc, "poll_gpi_payment", _fail)
    ctx = svc.BankDocumentationService()._ctx_from_params(
        _params(bankAck="MT910-CAPTURED-9F2C")
    )

    assert ctx.bank_ack == "MT910-CAPTURED-9F2C"
