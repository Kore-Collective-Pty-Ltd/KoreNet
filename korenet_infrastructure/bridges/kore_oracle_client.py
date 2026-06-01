"""
KoreOracle HTTP Client — Real TWAP + Outlier Rejection (PR-8)
=============================================================

Replaces the hard-coded ``ExchangeRate = 1.0`` in
``KoreBridge.Module/Services/CrossChainOrchestrationService.cs``
with a real HTTP price feed that:

1. Pulls the last N raw samples from the KoreOracle endpoint for a given
   quote pair (e.g. ``ETH/USD``).
2. Rejects outliers using Median Absolute Deviation (MAD) — samples whose
   z-score in the MAD-robust sense exceeds ``KORE_ORACLE_MAD_Z`` are dropped.
3. Computes a time-weighted average (TWAP) over the kept samples, using
   each sample's ``timestamp`` as the weight anchor.
4. Enforces a staleness cap: if the most recent sample is older than
   ``KORE_ORACLE_MAX_STALENESS_S`` the client raises (fail-closed).
5. Enforces a minimum sample floor (``KORE_ORACLE_MIN_SAMPLES``) after
   outlier rejection.
6. Returns a ``Decimal`` rate and the evidence payload used to compute it
   (raw samples, kept samples, MAD, median, twap, staleness) so the
   bridge orchestrator can LICK-anchor the oracle result alongside every
   cross-chain transfer.

The client does not ship with a fallback value: if the endpoint is missing,
unreachable, or returns malformed JSON the call raises
``KoreOracleError`` — matching the Kore ecosystem "no stubs, no simulations,
fail-closed on any validation failure" policy
(note-eeba124696ba484f8e73031b4494387e).

Configuration (all environment variables, all required unless noted):
    KORE_ORACLE_ENDPOINT         Base URL, e.g. https://koreoracle.korenet.cloud
    KORE_ORACLE_API_KEY          Bearer token for Authorization header.
    KORE_ORACLE_TIMEOUT_S        Default 5.0
    KORE_ORACLE_WINDOW           Default 60  (samples)
    KORE_ORACLE_MIN_SAMPLES      Default 5
    KORE_ORACLE_MAX_STALENESS_S  Default 90
    KORE_ORACLE_MAD_Z            Default 3.5

Endpoint contract:
    GET {KORE_ORACLE_ENDPOINT}/v1/quotes?pair=<base>/<quote>&window=<N>
    Headers: Authorization: Bearer <KORE_ORACLE_API_KEY>
    Response (JSON):
      {
        "pair":    "ETH/USD",
        "samples": [
          {"timestamp": 1713100000, "price": "3124.55", "source": "coinbase"},
          ...
        ]
      }
"""

from __future__ import annotations

import json
import logging
import math
import os
import time
import urllib.error
import urllib.parse
import urllib.request
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from decimal import Decimal, InvalidOperation
from typing import Any, Dict, List, Optional, Tuple

logger = logging.getLogger("KoreNet.KoreOracle")


class KoreOracleError(RuntimeError):
    """Raised on any oracle configuration / fetch / validation failure."""


# ──────────────────────────────────────────────────────────────────────
# Data classes


@dataclass(frozen=True)
class RawSample:
    timestamp: int
    price: Decimal
    source: str


@dataclass(frozen=True)
class OracleQuote:
    """Result of :meth:`KoreOracleClient.get_rate`."""

    pair: str
    rate: Decimal
    as_of_unix: int
    samples_considered: int
    samples_kept: int
    median: Decimal
    mad: Decimal
    staleness_s: int
    evidence: Dict[str, Any] = field(default_factory=dict)


# ──────────────────────────────────────────────────────────────────────
# Client


class KoreOracleClient:
    """
    Minimal dependency-free (stdlib urllib only) KoreOracle client.

    ``requests`` is not used so the client runs in the same hardened
    execution surface as the rest of the sovereign orchestrator.
    """

    _DEFAULT_WINDOW = 60
    _DEFAULT_MIN_SAMPLES = 5
    _DEFAULT_MAX_STALENESS_S = 90
    _DEFAULT_TIMEOUT_S = 5.0
    _DEFAULT_MAD_Z = Decimal("3.5")

    def __init__(
        self,
        endpoint: Optional[str] = None,
        api_key: Optional[str] = None,
        timeout_s: Optional[float] = None,
        window: Optional[int] = None,
        min_samples: Optional[int] = None,
        max_staleness_s: Optional[int] = None,
        mad_z: Optional[Decimal] = None,
        transport: Optional["_Transport"] = None,
    ) -> None:
        resolved_endpoint = (
            endpoint or os.environ.get("KORE_ORACLE_ENDPOINT", "").strip()
        )
        if not resolved_endpoint:
            raise KoreOracleError(
                "KoreOracleClient: KORE_ORACLE_ENDPOINT is not configured. "
                "This client fails closed — no implicit fallback to '1.0' or any "
                "local cache. Set KORE_ORACLE_ENDPOINT (and KORE_ORACLE_API_KEY) "
                "to the KoreOracle production URL."
            )
        resolved_api_key = api_key or os.environ.get("KORE_ORACLE_API_KEY", "").strip()
        if not resolved_api_key:
            raise KoreOracleError(
                "KoreOracleClient: KORE_ORACLE_API_KEY is not configured. "
                "Bearer auth is required on every oracle request."
            )

        self._endpoint = resolved_endpoint.rstrip("/")
        self._api_key = resolved_api_key
        self._timeout_s = float(
            timeout_s
            if timeout_s is not None
            else os.environ.get("KORE_ORACLE_TIMEOUT_S", self._DEFAULT_TIMEOUT_S)
        )
        self._window = int(
            window
            if window is not None
            else os.environ.get("KORE_ORACLE_WINDOW", self._DEFAULT_WINDOW)
        )
        self._min_samples = int(
            min_samples
            if min_samples is not None
            else os.environ.get("KORE_ORACLE_MIN_SAMPLES", self._DEFAULT_MIN_SAMPLES)
        )
        self._max_staleness_s = int(
            max_staleness_s
            if max_staleness_s is not None
            else os.environ.get(
                "KORE_ORACLE_MAX_STALENESS_S", self._DEFAULT_MAX_STALENESS_S
            )
        )
        self._mad_z = Decimal(
            str(
                mad_z
                if mad_z is not None
                else os.environ.get("KORE_ORACLE_MAD_Z", self._DEFAULT_MAD_Z)
            )
        )
        if self._window <= 0 or self._min_samples <= 0:
            raise KoreOracleError(
                "KoreOracleClient: window and min_samples must be > 0."
            )
        if self._min_samples > self._window:
            raise KoreOracleError("KoreOracleClient: min_samples > window.")
        if self._max_staleness_s <= 0:
            raise KoreOracleError("KoreOracleClient: max_staleness_s must be > 0.")

        self._transport: _Transport = transport or _UrllibTransport()

    # ──────────────────────────────────────────────────────────────
    # Public API

    def get_rate(self, pair: str, *, now: Optional[int] = None) -> OracleQuote:
        """
        Return a TWAP-over-outlier-filtered exchange rate for ``pair``.

        Raises :class:`KoreOracleError` on any validation failure.
        """
        if not pair or "/" not in pair:
            raise KoreOracleError(
                f"KoreOracleClient: invalid pair {pair!r} (expected BASE/QUOTE)."
            )

        samples = self._fetch_samples(pair)
        if len(samples) < self._min_samples:
            raise KoreOracleError(
                f"KoreOracleClient: pair={pair} returned {len(samples)} samples; "
                f"minimum is {self._min_samples}."
            )

        # Staleness check on freshest sample.
        wall = int(now if now is not None else time.time())
        newest = max(s.timestamp for s in samples)
        staleness = wall - newest
        if staleness > self._max_staleness_s:
            raise KoreOracleError(
                f"KoreOracleClient: pair={pair} freshest sample is {staleness}s old "
                f"(cap {self._max_staleness_s}s)."
            )

        kept = _mad_filter(samples, self._mad_z)
        if len(kept) < self._min_samples:
            raise KoreOracleError(
                f"KoreOracleClient: pair={pair} has only {len(kept)} samples after "
                f"MAD-filter (z={self._mad_z}); minimum is {self._min_samples}."
            )

        median, mad = _median_and_mad(kept)
        twap = _twap(kept)

        evidence = {
            "pair": pair,
            "as_of_unix": wall,
            "window": self._window,
            "mad_z": str(self._mad_z),
            "raw_samples": [
                {"ts": s.timestamp, "price": str(s.price), "source": s.source}
                for s in samples
            ],
            "kept_samples": [
                {"ts": s.timestamp, "price": str(s.price), "source": s.source}
                for s in kept
            ],
            "median": str(median),
            "mad": str(mad),
            "twap": str(twap),
            "staleness_s": staleness,
        }

        return OracleQuote(
            pair=pair,
            rate=twap,
            as_of_unix=wall,
            samples_considered=len(samples),
            samples_kept=len(kept),
            median=median,
            mad=mad,
            staleness_s=staleness,
            evidence=evidence,
        )

    # ──────────────────────────────────────────────────────────────
    # Internals

    def _fetch_samples(self, pair: str) -> List[RawSample]:
        qs = urllib.parse.urlencode({"pair": pair, "window": self._window})
        url = f"{self._endpoint}/v1/quotes?{qs}"
        try:
            payload = self._transport.get(
                url,
                headers={
                    "Authorization": f"Bearer {self._api_key}",
                    "Accept": "application/json",
                },
                timeout_s=self._timeout_s,
            )
        except Exception as exc:
            raise KoreOracleError(
                f"KoreOracleClient: HTTP GET {url} failed: {exc}"
            ) from exc

        try:
            body = json.loads(payload)
        except json.JSONDecodeError as exc:
            raise KoreOracleError(
                f"KoreOracleClient: non-JSON response from {url}: {exc}"
            ) from exc

        if not isinstance(body, dict) or body.get("pair") != pair:
            raise KoreOracleError(
                f"KoreOracleClient: response shape invalid for pair={pair}: {body!r}"
            )

        raw_samples = body.get("samples") or []
        if not isinstance(raw_samples, list):
            raise KoreOracleError(
                f"KoreOracleClient: 'samples' is not a list for pair={pair}."
            )

        out: List[RawSample] = []
        for i, item in enumerate(raw_samples):
            if not isinstance(item, dict):
                raise KoreOracleError(f"KoreOracleClient: sample {i} is not an object.")
            try:
                ts = int(item["timestamp"])
                price = Decimal(str(item["price"]))
                source = str(item["source"])
            except (KeyError, ValueError, InvalidOperation) as exc:
                raise KoreOracleError(
                    f"KoreOracleClient: sample {i} malformed: {exc} ({item!r})"
                ) from exc
            if price <= 0:
                raise KoreOracleError(
                    f"KoreOracleClient: sample {i} has non-positive price {price}."
                )
            out.append(RawSample(timestamp=ts, price=price, source=source))
        return out


# ──────────────────────────────────────────────────────────────────────
# Statistics helpers


def _median(values: List[Decimal]) -> Decimal:
    s = sorted(values)
    n = len(s)
    if n == 0:
        raise KoreOracleError("_median: empty input")
    mid = n // 2
    if n % 2 == 1:
        return s[mid]
    return (s[mid - 1] + s[mid]) / Decimal(2)


def _median_and_mad(samples: List[RawSample]) -> Tuple[Decimal, Decimal]:
    prices = [s.price for s in samples]
    m = _median(prices)
    deviations = [abs(p - m) for p in prices]
    mad = _median(deviations)
    return m, mad


def _mad_filter(samples: List[RawSample], z: Decimal) -> List[RawSample]:
    """
    Robust outlier filter. Keeps samples whose MAD-robust z-score is ≤ z.

    For Decimal precision we approximate the constant 1/Φ⁻¹(3/4) ≈ 1.4826
    inline (kept as Decimal to avoid float drift in the multiplier).
    """
    if len(samples) <= 1:
        return list(samples)
    median, mad = _median_and_mad(samples)
    if mad == 0:
        # All samples equal the median — any non-equal value is an outlier.
        return [s for s in samples if s.price == median]
    scale = Decimal("1.4826")  # normal consistency constant
    keep: List[RawSample] = []
    for s in samples:
        dev = abs(s.price - median)
        zscore = dev / (scale * mad)
        if zscore <= z:
            keep.append(s)
    return keep


def _twap(samples: List[RawSample]) -> Decimal:
    """
    Time-weighted average price. Weights are the length of each sample's
    "support interval" — the gap to the next-newer sample, with the newest
    sample carrying a weight equal to the median gap.
    """
    if not samples:
        raise KoreOracleError("_twap: empty input")
    s = sorted(samples, key=lambda x: x.timestamp)
    if len(s) == 1:
        return s[0].price
    gaps = [s[i + 1].timestamp - s[i].timestamp for i in range(len(s) - 1)]
    # Guard against identical timestamps — default weight 1s if gap is 0.
    gaps = [max(g, 1) for g in gaps]
    median_gap = sorted(gaps)[len(gaps) // 2]
    weights = gaps + [median_gap]
    weighted_sum = Decimal(0)
    total_w = Decimal(0)
    for sample, w in zip(s, weights):
        weighted_sum += sample.price * Decimal(w)
        total_w += Decimal(w)
    if total_w == 0:
        raise KoreOracleError("_twap: total weight is zero.")
    return weighted_sum / total_w


# ──────────────────────────────────────────────────────────────────────
# Transport abstraction (urllib by default, mockable for tests)


class _Transport(ABC):
    """Transport contract: GET a URL and return the response body as text.

    This is the seam KoreOracle uses to swap urllib for a mock in tests. The
    base class is a formal ABC — instantiating it directly is rejected at
    ``__init__`` time, removing the silent-bug surface where the bare
    ``raise NotImplementedError`` could fire deep inside a price fetch.
    """

    @abstractmethod
    def get(self, url: str, *, headers: Dict[str, str], timeout_s: float) -> str:
        """Perform an HTTP GET and return the decoded response body.

        Implementations must raise :class:`KoreOracleError` on any network /
        decode failure (fail-closed; no silent fallback values).
        """


class _UrllibTransport(_Transport):
    def get(self, url: str, *, headers: Dict[str, str], timeout_s: float) -> str:
        req = urllib.request.Request(url, method="GET")
        for k, v in headers.items():
            req.add_header(k, v)
        try:
            with urllib.request.urlopen(req, timeout=timeout_s) as resp:
                return resp.read().decode("utf-8")
        except urllib.error.HTTPError as exc:
            raise KoreOracleError(
                f"KoreOracle HTTP {exc.code}: {exc.reason} @ {url}"
            ) from exc
        except urllib.error.URLError as exc:
            raise KoreOracleError(f"KoreOracle URLError @ {url}: {exc.reason}") from exc
