"""Prometheus metrics for the L.I.F.E. Bridge."""

from __future__ import annotations

import time
from contextlib import contextmanager
from typing import Generator, Optional

try:
    from prometheus_client import Counter, Gauge, Histogram
except ImportError:  # pragma: no cover - optional dep in dev
    Counter = Gauge = Histogram = None  # type: ignore[misc, assignment]

_METRICS_ENABLED = Counter is not None

if _METRICS_ENABLED:
    bridge_requests_total = Counter(
        "bridge_requests_total",
        "Total bridge transfer requests",
        ["lane", "direction"],
    )
    bridge_completed_total = Counter(
        "bridge_completed_total",
        "Completed bridge transfers",
        ["lane"],
    )
    bridge_failed_total = Counter(
        "bridge_failed_total",
        "Failed bridge transfers",
        ["lane", "code"],
    )
    bridge_rollback_total = Counter(
        "bridge_rollback_total",
        "Bridge rollbacks",
        ["lane"],
    )
    bridge_halted_total = Counter("bridge_halted_total", "Bridge halts", ["reason"])
    bridge_duration_seconds = Histogram(
        "bridge_duration_seconds",
        "End-to-end bridge duration",
        ["lane"],
    )
    oracle_verification_seconds = Histogram(
        "oracle_verification_seconds",
        "Oracle verification duration",
    )
    destination_finality_wait_seconds = Histogram(
        "destination_finality_wait_seconds",
        "Destination finality wait",
        ["lane"],
    )
    reconciliation_duration_seconds = Histogram(
        "reconciliation_duration_seconds",
        "Reconciliation duration",
    )
    drift_score_gauge = Gauge("drift_score_gauge", "Latest drift score bps", ["transfer_id"])
    bridge_exchange_requests_total = Counter(
        "bridge_exchange_requests_total",
        "Exchange lane requests",
        ["venue"],
    )
    bridge_exchange_completed_total = Counter(
        "bridge_exchange_completed_total",
        "Exchange lane completions",
        ["venue"],
    )
    bridge_exchange_failed_total = Counter(
        "bridge_exchange_failed_total",
        "Exchange lane failures",
        ["venue", "code"],
    )
    bridge_exchange_rollback_total = Counter(
        "bridge_exchange_rollback_total",
        "Exchange lane rollbacks",
        ["venue"],
    )
    bridge_exchange_duration_seconds = Histogram(
        "bridge_exchange_duration_seconds",
        "Exchange lane duration",
        ["venue"],
    )
    exchange_order_fill_seconds = Histogram(
        "exchange_order_fill_seconds",
        "Exchange order fill wait",
        ["venue"],
    )
    exchange_withdrawal_wait_seconds = Histogram(
        "exchange_withdrawal_wait_seconds",
        "Exchange withdrawal confirmation wait",
        ["venue"],
    )


def record_request(lane: str, direction: str) -> None:
    if _METRICS_ENABLED:
        bridge_requests_total.labels(lane=lane, direction=direction).inc()


def record_completed(lane: str, duration_s: float) -> None:
    if _METRICS_ENABLED:
        bridge_completed_total.labels(lane=lane).inc()
        bridge_duration_seconds.labels(lane=lane).observe(duration_s)


def record_failed(lane: str, code: str) -> None:
    if _METRICS_ENABLED:
        bridge_failed_total.labels(lane=lane, code=code).inc()


def record_rollback(lane: str) -> None:
    if _METRICS_ENABLED:
        bridge_rollback_total.labels(lane=lane).inc()


def record_halted(reason: str) -> None:
    if _METRICS_ENABLED:
        bridge_halted_total.labels(reason=reason).inc()


def record_drift(transfer_id: str, drift_bps: int) -> None:
    if _METRICS_ENABLED:
        drift_score_gauge.labels(transfer_id=transfer_id).set(drift_bps)


def record_exchange_request(venue: str) -> None:
    if _METRICS_ENABLED:
        bridge_exchange_requests_total.labels(venue=venue).inc()


def record_exchange_completed(venue: str, duration_s: float) -> None:
    if _METRICS_ENABLED:
        bridge_exchange_completed_total.labels(venue=venue).inc()
        bridge_exchange_duration_seconds.labels(venue=venue).observe(duration_s)


def record_exchange_failed(venue: str, code: str) -> None:
    if _METRICS_ENABLED:
        bridge_exchange_failed_total.labels(venue=venue, code=code).inc()


@contextmanager
def timed_exchange_order(venue: str) -> Generator[None, None, None]:
    start = time.monotonic()
    try:
        yield
    finally:
        if _METRICS_ENABLED:
            exchange_order_fill_seconds.labels(venue=venue).observe(time.monotonic() - start)


@contextmanager
def timed_exchange_withdrawal(venue: str) -> Generator[None, None, None]:
    start = time.monotonic()
    try:
        yield
    finally:
        if _METRICS_ENABLED:
            exchange_withdrawal_wait_seconds.labels(venue=venue).observe(
                time.monotonic() - start
            )
