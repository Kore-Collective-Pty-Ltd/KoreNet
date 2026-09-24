"""Tests for hardening tier 2: rate limiting/backpressure (E091),
trusted timestamping (E077), and programmable/conditional money (E081).

Covers services/shared/rate_limiter.py, trusted_timestamp.py, programmable_money.py.
"""

from __future__ import annotations

import os
import sys
from datetime import datetime, timedelta, timezone
from decimal import Decimal

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "services", "shared"))

import koreid  # noqa: E402
import monetary_ledger as ml  # noqa: E402
import programmable_money as pm  # noqa: E402
import rate_limiter as rl  # noqa: E402
import trusted_timestamp as ts  # noqa: E402

FIXED = datetime(2026, 7, 4, 12, 0, 0, tzinfo=timezone.utc)


def _kid(n: str) -> str:
    return koreid.mint("ACC", "LEDGER", {"a": n}, when=FIXED)


class _Clock:
    def __init__(self, t):
        self.t = t

    def __call__(self):
        return self.t

    def advance(self, d):
        self.t = self.t + d


# ---- rate limiter (E091) --------------------------------------------------


def test_rate_limiter_allows_within_budget():
    clock = _Clock(FIXED)
    limiter = rl.RateLimiter(3, 1, clock=clock)
    assert limiter.allow("k") is True
    assert limiter.allow("k") is True
    assert limiter.allow("k") is True
    assert limiter.allow("k") is False  # bucket empty


def test_rate_limiter_refills_over_time():
    clock = _Clock(FIXED)
    limiter = rl.RateLimiter(2, 1, clock=clock)  # 1 token/sec
    limiter.allow("k")
    limiter.allow("k")
    assert limiter.allow("k") is False
    clock.advance(timedelta(seconds=2))
    assert limiter.allow("k") is True


def test_rate_limiter_per_key_isolation():
    clock = _Clock(FIXED)
    limiter = rl.RateLimiter(1, 1, clock=clock)
    assert limiter.allow("a") is True
    assert limiter.allow("b") is True  # separate bucket
    assert limiter.allow("a") is False


def test_rate_limiter_require_raises():
    clock = _Clock(FIXED)
    limiter = rl.RateLimiter(1, 1, clock=clock)
    limiter.require("k")
    with pytest.raises(rl.RateLimitError, match="rate limit exceeded"):
        limiter.require("k")


def test_backpressure_queue_rejects_when_full():
    q = rl.BackpressureQueue(2)
    q.offer("a")
    q.offer("b")
    assert q.is_full is True
    with pytest.raises(rl.RateLimitError, match="backpressure"):
        q.offer("c")
    assert q.poll() == "a"
    q.offer("c")  # room again


def test_backpressure_poll_empty_raises():
    q = rl.BackpressureQueue(1)
    with pytest.raises(rl.RateLimitError, match="empty"):
        q.poll()


# ---- trusted timestamping (E077) ------------------------------------------


def test_timestamp_and_verify():
    clock = _Clock(FIXED)
    tsa = ts.TimestampAuthority(clock=clock)
    tok = tsa.stamp("hello world")
    assert tok.id.startswith("KID-TSA-TIME-")
    assert tsa.verify("hello world", tok) is True
    assert tsa.verify("tampered", tok) is False


def test_timestamp_chain_links_and_validates():
    clock = _Clock(FIXED)
    tsa = ts.TimestampAuthority(clock=clock)
    t0 = tsa.stamp("a")
    clock.advance(timedelta(seconds=1))
    t1 = tsa.stamp("b")
    clock.advance(timedelta(seconds=1))
    t2 = tsa.stamp("c")
    assert t1.prev_token == t0.id
    assert t2.prev_token == t1.id
    assert t2.seq == 2
    assert tsa.validate_chain() is True


def test_timestamp_rejects_backwards_clock():
    clock = _Clock(FIXED)
    tsa = ts.TimestampAuthority(clock=clock)
    tsa.stamp("a")
    clock.t = FIXED - timedelta(seconds=5)
    with pytest.raises(ts.TimestampError, match="backwards"):
        tsa.stamp("b")


def test_timestamp_bytes_content():
    tsa = ts.TimestampAuthority(clock=lambda: FIXED)
    tok = tsa.stamp(b"\x00\x01\x02")
    assert tsa.verify(b"\x00\x01\x02", tok) is True


# ---- programmable / conditional money (E081) ------------------------------


def _ledger(clock=None):
    return ml.MonetaryLedger("LIFE", 10_000_000, clock=clock or (lambda: FIXED))


def test_conditional_release_when_condition_true():
    led = _ledger()
    payer, payee = _kid("payer"), _kid("payee")
    led.mint(payer, "100.00", "c0")
    engine = pm.ConditionalPaymentEngine(led, clock=lambda: FIXED)
    p = engine.create(
        payer, payee, "40.00", lambda ctx: ctx.get("delivered") is True, "c1"
    )
    assert led.balance(payer) == Decimal("60.00")  # locked
    engine.try_release(p.id, {"delivered": True})
    assert led.balance(payee) == Decimal("40.00")
    assert engine.get(p.id).status == "RELEASED"
    assert led.validate() is True


def test_conditional_stays_locked_when_condition_false():
    led = _ledger()
    payer, payee = _kid("payer"), _kid("payee")
    led.mint(payer, "100.00", "c0")
    engine = pm.ConditionalPaymentEngine(led, clock=lambda: FIXED)
    p = engine.create(
        payer, payee, "40.00", lambda ctx: ctx.get("delivered") is True, "c1"
    )
    with pytest.raises(pm.ProgrammableMoneyError, match="condition not met"):
        engine.try_release(p.id, {"delivered": False})
    assert engine.get(p.id).status == "LOCKED"
    assert led.balance(payee) == Decimal("0.00")


def test_conditional_raising_condition_keeps_locked():
    led = _ledger()
    payer, payee = _kid("payer"), _kid("payee")
    led.mint(payer, "100.00", "c0")
    engine = pm.ConditionalPaymentEngine(led, clock=lambda: FIXED)

    def _boom(ctx):
        raise RuntimeError("oracle down")

    p = engine.create(payer, payee, "40.00", _boom, "c1")
    with pytest.raises(pm.ProgrammableMoneyError, match="funds remain locked"):
        engine.try_release(p.id, {})
    assert engine.get(p.id).status == "LOCKED"


def test_conditional_refund_on_expiry():
    clock = _Clock(FIXED)
    led = _ledger(clock)
    payer, payee = _kid("payer"), _kid("payee")
    led.mint(payer, "100.00", "c0")
    engine = pm.ConditionalPaymentEngine(led, clock=clock)
    p = engine.create(
        payer, payee, "40.00", lambda ctx: False, "c1", ttl=timedelta(hours=1)
    )
    clock.advance(timedelta(hours=2))
    engine.refund_if_expired(p.id)
    assert engine.get(p.id).status == "REFUNDED"
    assert led.balance(payer) == Decimal("100.00")


def test_conditional_insufficient_funds_rejected():
    led = _ledger()
    payer, payee = _kid("payer"), _kid("payee")
    led.mint(payer, "10.00", "c0")
    engine = pm.ConditionalPaymentEngine(led, clock=lambda: FIXED)
    with pytest.raises(pm.ProgrammableMoneyError, match="insufficient"):
        engine.create(payer, payee, "40.00", lambda ctx: True, "c1")


def test_conditional_double_release_rejected():
    led = _ledger()
    payer, payee = _kid("payer"), _kid("payee")
    led.mint(payer, "100.00", "c0")
    engine = pm.ConditionalPaymentEngine(led, clock=lambda: FIXED)
    p = engine.create(payer, payee, "40.00", lambda ctx: True, "c1")
    engine.try_release(p.id, {})
    with pytest.raises(pm.ProgrammableMoneyError, match="not LOCKED"):
        engine.try_release(p.id, {})
