"""Enhancement #47 — deterministic observability metrics registry.

A pure-stdlib, thread-safe, in-memory telemetry primitive supporting the three
canonical metric kinds — counter, gauge, and histogram — with a deterministic,
audit-friendly snapshot. This is the sovereign-core building block for exposing
Prometheus-style metrics without pulling in a third-party client, and it is
fail-closed by design so that a metric mistake surfaces immediately rather than
silently corrupting a dashboard.

Snapshots are fully ordered (metrics by name, histogram buckets ascending) so
two processes observing the same events produce byte-identical output — a
requirement for the reconciliation/audit paths that diff telemetry.

Fail-closed:
  * operating on an unregistered metric raises;
  * registering the same name twice raises;
  * a counter can only move up by a non-negative amount;
  * a histogram must be created with a non-empty, strictly-increasing bucket
    boundary set, and observing produces cumulative ("less-than-or-equal")
    counts plus a ``+Inf`` bucket.
"""

from __future__ import annotations

import threading
from dataclasses import dataclass
from enum import Enum
from typing import Dict, List, Tuple

from .errors import SovereignCoreError


class ObservabilityError(SovereignCoreError):
    code = "OBSERVABILITY_ERROR"
    category = "infrastructure"


class MetricKind(str, Enum):
    COUNTER = "COUNTER"
    GAUGE = "GAUGE"
    HISTOGRAM = "HISTOGRAM"


def _validate_name(name: str) -> str:
    if not name or not isinstance(name, str):
        raise ObservabilityError("metric name is required")
    return name


class _Counter:
    __slots__ = ("name", "help_text", "_value")

    def __init__(self, name: str, help_text: str) -> None:
        self.name = name
        self.help_text = help_text
        self._value = 0

    def inc(self, amount: int = 1) -> None:
        if amount < 0:
            raise ObservabilityError("counter increment must be >= 0")
        self._value += amount

    @property
    def value(self) -> int:
        return self._value


class _Gauge:
    __slots__ = ("name", "help_text", "_value")

    def __init__(self, name: str, help_text: str) -> None:
        self.name = name
        self.help_text = help_text
        self._value = 0

    def set(self, value: int) -> None:
        self._value = value

    def inc(self, amount: int = 1) -> None:
        self._value += amount

    def dec(self, amount: int = 1) -> None:
        self._value -= amount

    @property
    def value(self) -> int:
        return self._value


class _Histogram:
    __slots__ = ("name", "help_text", "_bounds", "_counts", "_sum", "_count")

    def __init__(self, name: str, help_text: str, bounds: Tuple[int, ...]) -> None:
        if not bounds:
            raise ObservabilityError("histogram requires at least one bucket bound")
        for a, b in zip(bounds, bounds[1:]):
            if b <= a:
                raise ObservabilityError("histogram bounds must be strictly increasing")
        self.name = name
        self.help_text = help_text
        self._bounds = tuple(bounds)
        # One cumulative counter per bound plus the implicit +Inf bucket.
        self._counts = [0] * (len(bounds) + 1)
        self._sum = 0
        self._count = 0

    def observe(self, value: int) -> None:
        self._sum += value
        self._count += 1
        placed = False
        for i, bound in enumerate(self._bounds):
            if value <= bound:
                self._counts[i] += 1
                placed = True
                break
        if not placed:
            self._counts[-1] += 1  # +Inf bucket

    def cumulative(self) -> List[Tuple[str, int]]:
        """Prometheus-style cumulative ``le`` buckets."""
        running = 0
        out: List[Tuple[str, int]] = []
        for i, bound in enumerate(self._bounds):
            running += self._counts[i]
            out.append((str(bound), running))
        running += self._counts[-1]
        out.append(("+Inf", running))
        return out

    @property
    def sample_sum(self) -> int:
        return self._sum

    @property
    def sample_count(self) -> int:
        return self._count


@dataclass(frozen=True)
class MetricSnapshot:
    name: str
    kind: MetricKind
    help_text: str
    value: int = 0
    buckets: Tuple[Tuple[str, int], ...] = ()
    sample_sum: int = 0
    sample_count: int = 0

    def to_dict(self) -> dict:
        d: dict = {
            "name": self.name,
            "kind": self.kind.value,
            "help": self.help_text,
        }
        if self.kind is MetricKind.HISTOGRAM:
            d["buckets"] = [{"le": le, "count": c} for le, c in self.buckets]
            d["sum"] = self.sample_sum
            d["count"] = self.sample_count
        else:
            d["value"] = self.value
        return d


class MetricsRegistry:
    """Thread-safe registry of named metrics with a deterministic snapshot."""

    def __init__(self) -> None:
        self._lock = threading.RLock()
        self._counters: Dict[str, _Counter] = {}
        self._gauges: Dict[str, _Gauge] = {}
        self._histograms: Dict[str, _Histogram] = {}

    def _assert_unregistered(self, name: str) -> None:
        if name in self._counters or name in self._gauges or name in self._histograms:
            raise ObservabilityError(f"metric already registered: {name}")

    # -- registration ----------------------------------------------------- #
    def register_counter(self, name: str, help_text: str = "") -> None:
        _validate_name(name)
        with self._lock:
            self._assert_unregistered(name)
            self._counters[name] = _Counter(name, help_text)

    def register_gauge(self, name: str, help_text: str = "") -> None:
        _validate_name(name)
        with self._lock:
            self._assert_unregistered(name)
            self._gauges[name] = _Gauge(name, help_text)

    def register_histogram(
        self, name: str, bounds: Tuple[int, ...], help_text: str = ""
    ) -> None:
        _validate_name(name)
        with self._lock:
            self._assert_unregistered(name)
            self._histograms[name] = _Histogram(name, help_text, tuple(bounds))

    # -- mutation --------------------------------------------------------- #
    def inc_counter(self, name: str, amount: int = 1) -> None:
        with self._lock:
            c = self._counters.get(name)
            if c is None:
                raise ObservabilityError(f"unknown counter: {name}")
            c.inc(amount)

    def set_gauge(self, name: str, value: int) -> None:
        with self._lock:
            g = self._gauges.get(name)
            if g is None:
                raise ObservabilityError(f"unknown gauge: {name}")
            g.set(value)

    def inc_gauge(self, name: str, amount: int = 1) -> None:
        with self._lock:
            g = self._gauges.get(name)
            if g is None:
                raise ObservabilityError(f"unknown gauge: {name}")
            g.inc(amount)

    def dec_gauge(self, name: str, amount: int = 1) -> None:
        with self._lock:
            g = self._gauges.get(name)
            if g is None:
                raise ObservabilityError(f"unknown gauge: {name}")
            g.dec(amount)

    def observe_histogram(self, name: str, value: int) -> None:
        with self._lock:
            h = self._histograms.get(name)
            if h is None:
                raise ObservabilityError(f"unknown histogram: {name}")
            h.observe(value)

    # -- read ------------------------------------------------------------- #
    def counter_value(self, name: str) -> int:
        with self._lock:
            c = self._counters.get(name)
            if c is None:
                raise ObservabilityError(f"unknown counter: {name}")
            return c.value

    def gauge_value(self, name: str) -> int:
        with self._lock:
            g = self._gauges.get(name)
            if g is None:
                raise ObservabilityError(f"unknown gauge: {name}")
            return g.value

    def snapshot(self) -> Tuple[MetricSnapshot, ...]:
        """A fully-ordered snapshot (by name) suitable for scraping / audit."""
        with self._lock:
            snaps: List[MetricSnapshot] = []
            for c in self._counters.values():
                snaps.append(
                    MetricSnapshot(
                        name=c.name,
                        kind=MetricKind.COUNTER,
                        help_text=c.help_text,
                        value=c.value,
                    )
                )
            for g in self._gauges.values():
                snaps.append(
                    MetricSnapshot(
                        name=g.name,
                        kind=MetricKind.GAUGE,
                        help_text=g.help_text,
                        value=g.value,
                    )
                )
            for h in self._histograms.values():
                snaps.append(
                    MetricSnapshot(
                        name=h.name,
                        kind=MetricKind.HISTOGRAM,
                        help_text=h.help_text,
                        buckets=tuple(h.cumulative()),
                        sample_sum=h.sample_sum,
                        sample_count=h.sample_count,
                    )
                )
            return tuple(sorted(snaps, key=lambda s: (s.kind.value, s.name)))

    def to_dict(self) -> dict:
        return {"metrics": [s.to_dict() for s in self.snapshot()]}
