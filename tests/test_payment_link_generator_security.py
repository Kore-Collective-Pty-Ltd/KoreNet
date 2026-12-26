import hashlib
import re
import secrets
from datetime import datetime, timedelta, timezone

import pytest

from korenet_infrastructure.services.payment_link_generator import (
    LinkStatus,
    PaymentLink,
    PaymentLinkManager,
)


def test_short_code_is_urlsafe_192_bit_token() -> None:
    mgr = PaymentLinkManager()

    link = mgr.create_link(amount_zar=100.0, beneficiary_name="Test Beneficiary")

    assert len(link.short_code) == 32
    assert re.fullmatch(r"[A-Za-z0-9_-]{32}", link.short_code)
    assert link.to_dict()["url"] == f"https://pay.korenet.cloud/{link.short_code}"


def test_short_code_generation_uses_24_random_bytes(monkeypatch) -> None:
    calls = []

    def fake_token_urlsafe(nbytes):
        calls.append(nbytes)
        return "A" * 32

    monkeypatch.setattr(secrets, "token_urlsafe", fake_token_urlsafe)
    mgr = PaymentLinkManager()

    link = mgr.create_link(amount_zar=100.0, beneficiary_name="Test Beneficiary")

    assert calls == [24]
    assert link.short_code == "A" * 32


def test_resolve_uses_stored_code_without_rederivation() -> None:
    mgr = PaymentLinkManager()
    link = PaymentLink(
        amount_zar=100.0,
        beneficiary_name="Legacy Beneficiary",
        expires_at=(datetime.now(timezone.utc) + timedelta(hours=1)).isoformat(),
    )
    legacy_code = hashlib.sha256(link.link_id.encode()).hexdigest()[:8]
    link.short_code = legacy_code
    mgr._links[link.link_id] = link
    mgr._code_map[legacy_code] = link.link_id

    assert mgr.resolve_link(legacy_code).link_id == link.link_id


def test_expired_link_cannot_be_resolved() -> None:
    mgr = PaymentLinkManager()
    link = mgr.create_link(amount_zar=100.0, beneficiary_name="Test Beneficiary")
    link.expires_at = (datetime.now(timezone.utc) - timedelta(seconds=1)).isoformat()

    with pytest.raises(ValueError, match="has expired"):
        mgr.resolve_link(link.short_code)

    assert link.status == LinkStatus.EXPIRED


def test_expired_link_cannot_record_payment() -> None:
    mgr = PaymentLinkManager()
    link = mgr.create_link(amount_zar=100.0, beneficiary_name="Test Beneficiary")
    link.expires_at = (datetime.now(timezone.utc) - timedelta(seconds=1)).isoformat()

    with pytest.raises(ValueError, match="has expired"):
        mgr.record_payment(link.link_id, payer_name="Payer")

    assert link.status == LinkStatus.EXPIRED
    assert mgr.list_payments(link.link_id) == []
