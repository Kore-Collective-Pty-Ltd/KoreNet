"""
Global Ledger Sync Orchestrator — PR-11

Perpetual reconciliation of three independent financial truth sources keyed
by UETR:

    1. **rails** — bank / RTGS / SWIFT GPI tracker
    2. **UV**    — KoreNet Omnivision
    3. **ledger** — KoreNet canonical ledger (Fabric.Data / CoreLedger)

For every tracked UETR the orchestrator polls all three sources, normalises
each response to a canonical three-state axis (``PENDING`` / ``POSTED`` /
``SETTLED``) and classifies divergence on one of six axes:

    - ``AGREED``        — all three sources concur
    - ``RAILS_AHEAD``   — rails settled / posted, UV+ledger still pending
    - ``UV_AHEAD``      — UV ahead of both peers
    - ``LEDGER_AHEAD``  — ledger ahead of both peers
    - ``DIVERGED``      — three distinct states (no majority)
    - ``ERROR``         — at least one source failed to respond / malformed

Every tick emits a LICK-anchored evidence pack (canonical JSON + SHA-256 +
HMAC-SHA256 signature) that can be cross-verified by
``MasterGenesisOrchestrator`` because both sides use the same canonical
``resolve_lick_hmac_key`` byte-for-byte rules.

Design invariants:

    * **Fail-closed at construction** — any missing required env var raises
      ``GlobalLedgerSyncError``.  ``run_forever`` never starts a tick on a
      half-configured orchestrator.
    * **Per-UETR fault isolation** — transport failures on a single UETR
      are captured as ``source.error`` and the tick continues.  A failed
      UETR never halts other UETRs and never halts the perpetual loop.
    * **Deterministic evidence** — canonical JSON (``sort_keys=True``,
      ``separators=(",", ":")``) + stable hashing so two independent
      observers with the same inputs produce byte-identical signatures.
    * **No secrets on disk or in logs** — HMAC key never crosses the
      logging boundary; RPC URLs are recorded but credentials can be
      redacted by the caller before passing them in.
"""

from __future__ import annotations

import hashlib
import hmac
import json
import logging
import os
import time
import urllib.error
import urllib.request
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable, Dict, Iterable, List, Optional, Tuple

__all__ = [
    "GlobalLedgerSyncError",
    "GlobalLedgerSyncOrchestrator",
    "UetrReconciliation",
    "TickResult",
    "UetrStateStore",
    "resolve_lick_hmac_key",
    "STATUS_PENDING",
    "STATUS_POSTED",
    "STATUS_SETTLED",
    "DRIFT_AGREED",
    "DRIFT_RAILS_AHEAD",
    "DRIFT_UV_AHEAD",
    "DRIFT_LEDGER_AHEAD",
    "DRIFT_DIVERGED",
    "DRIFT_ERROR",
    "SOURCE_RAILS",
    "SOURCE_UV",
    "SOURCE_LEDGER",
]

logger = logging.getLogger(__name__)

IS_REAL_IMPLEMENTATION: bool = True  # fail-closed — never set False


# ────────────────────────────────────────────────────────────────────────
# Canonical constants
# ────────────────────────────────────────────────────────────────────────

STATUS_PENDING = "PENDING"
STATUS_POSTED = "POSTED"
STATUS_SETTLED = "SETTLED"
# Source answered definitively that it holds no record of the UETR (HTTP
# 404 or ``success: false``).  Not a lifecycle state — it ranks below
# PENDING so an untracked source classifies as behind, never as an
# infrastructure error.
STATUS_UNTRACKED = "UNTRACKED"

VALID_STATUSES: Tuple[str, ...] = (STATUS_PENDING, STATUS_POSTED, STATUS_SETTLED)

# Ordered by increasing lifecycle depth — comparing two statuses with
# ``_RANK`` lets us say whether one source has advanced past another.
_STATUS_RANK: Dict[str, int] = {
    STATUS_UNTRACKED: -1,
    STATUS_PENDING: 0,
    STATUS_POSTED: 1,
    STATUS_SETTLED: 2,
}

DRIFT_AGREED = "AGREED"
DRIFT_RAILS_AHEAD = "RAILS_AHEAD"
DRIFT_UV_AHEAD = "UV_AHEAD"
DRIFT_LEDGER_AHEAD = "LEDGER_AHEAD"
DRIFT_DIVERGED = "DIVERGED"
DRIFT_ERROR = "ERROR"

SOURCE_RAILS = "rails"
SOURCE_UV = "uv"
SOURCE_LEDGER = "ledger"

# ────────────────────────────────────────────────────────────────────────


class GlobalLedgerSyncError(RuntimeError):
    """Fatal configuration or evidence-integrity error.  Fail-closed."""


def resolve_lick_hmac_key(raw: str) -> bytes:
    """Canonical LICK HMAC key resolution.

    Accepts ``0x``-prefixed hex, raw hex, or arbitrary UTF-8, matching
    :meth:`MasterGenesisOrchestrator._resolve_hmac_key` and
    ``broadcast_reconciliation_orchestrator.resolve_lick_hmac_key``
    byte-for-byte so signatures produced here verify against the master's
    signatures (and vice versa).  Any change here MUST be mirrored there.
    """
    stripped = (raw or "").strip()
    if not stripped:
        raise GlobalLedgerSyncError("LICK_HMAC_KEY env var is required (fail-closed).")
    if stripped.startswith("0x"):
        try:
            return bytes.fromhex(stripped[2:])
        except ValueError as exc:
            raise GlobalLedgerSyncError(
                f"LICK_HMAC_KEY begins with 0x but is not valid hex: {exc}"
            ) from exc
    try:
        return bytes.fromhex(stripped)
    except ValueError:
        return stripped.encode("utf-8")


# ────────────────────────────────────────────────────────────────────────
# Data classes
# ────────────────────────────────────────────────────────────────────────


@dataclass
class SourceObservation:
    """One source's view of a single UETR at tick time."""

    source: str
    endpoint: str
    status: Optional[str] = None  # PENDING / POSTED / SETTLED or None on error
    raw: Any = None
    error: Optional[str] = None

    def to_canonical(self) -> Dict[str, Any]:
        out: Dict[str, Any] = {
            "source": self.source,
            "endpoint": self.endpoint,
            "status": self.status,
        }
        if self.error is not None:
            out["error"] = self.error
        return out


@dataclass
class UetrReconciliation:
    """Reconciled state for a single UETR across all three sources."""

    uetr: str
    observed_at: str
    rails: SourceObservation
    uv: SourceObservation
    ledger: SourceObservation
    drift: str = DRIFT_ERROR

    def to_canonical(self) -> Dict[str, Any]:
        return {
            "uetr": self.uetr,
            "observed_at": self.observed_at,
            "drift": self.drift,
            "rails": self.rails.to_canonical(),
            "uv": self.uv.to_canonical(),
            "ledger": self.ledger.to_canonical(),
        }


@dataclass
class TickResult:
    """One tick's worth of reconciled UETRs + evidence pack."""

    tick_id: str
    started_at: str
    finished_at: str
    reconciliations: List[UetrReconciliation] = field(default_factory=list)
    summary: Dict[str, int] = field(default_factory=dict)
    evidence_sha256: Optional[str] = None
    evidence_signature: Optional[str] = None
    evidence_path: Optional[str] = None

    def canonical_payload(self) -> Dict[str, Any]:
        return {
            "tick_id": self.tick_id,
            "started_at": self.started_at,
            "finished_at": self.finished_at,
            "summary": dict(sorted(self.summary.items())),
            "reconciliations": [r.to_canonical() for r in self.reconciliations],
        }


# ────────────────────────────────────────────────────────────────────────
# Status normalisation
# ────────────────────────────────────────────────────────────────────────


# Rail, UV and ledger APIs all use slightly different vocabularies.  We
# normalise to the canonical three-state axis once, in one place, so that
# downstream classification is trivially fair.  Any unknown status must
# surface as ``None`` + error so a tick doesn't silently map e.g. a
# ``REJECTED`` response to ``PENDING``.
_STATUS_ALIASES: Dict[str, str] = {
    # canonical
    "PENDING": STATUS_PENDING,
    "POSTED": STATUS_POSTED,
    "SETTLED": STATUS_SETTLED,
    # rails — SWIFT GPI tracker vocabulary
    "ACSC": STATUS_SETTLED,  # AcceptedSettlementCompleted
    "ACCC": STATUS_SETTLED,
    "ACSP": STATUS_POSTED,  # AcceptedSettlementInProcess
    "ACTC": STATUS_POSTED,  # AcceptedTechnicalValidation
    "ACWP": STATUS_POSTED,  # AcceptedWithoutPosting (still posted in our axis)
    "RCVD": STATUS_PENDING,
    "PDNG": STATUS_PENDING,
    # UV (Omnivision) vocabulary
    "SYNCED": STATUS_POSTED,
    # Deployed UV surface emits compound SYNCED_<axis> states
    # (e.g. ``uvState: "SYNCED_POSTED"``); map the suffix onto the
    # canonical axis or every tracked UETR classifies ERROR.
    "SYNCED_PENDING": STATUS_PENDING,
    "SYNCED_POSTED": STATUS_POSTED,
    "SYNCED_SETTLED": STATUS_SETTLED,
    "ANCHORED": STATUS_POSTED,
    "VERIFIED": STATUS_SETTLED,
    "VISIBLE": STATUS_PENDING,
    "DEPENDABLE": STATUS_POSTED,
    "AVAILABLE": STATUS_POSTED,
    "SPENDABLE": STATUS_SETTLED,
    # ledger (CoreLedger) vocabulary
    "POST": STATUS_POSTED,
    "SETTLE": STATUS_SETTLED,
    "PEND": STATUS_PENDING,
    # /api/v1/uetr/search/{uetr} emits koreStatus="FINAL" for terminal
    # records — finality is the settled axis.
    "FINAL": STATUS_SETTLED,
}


def _normalise_status(raw: Any) -> Optional[str]:
    """Map an arbitrary provider-supplied status to the canonical axis.

    Returns ``None`` for anything we don't recognise so the caller can
    surface a clear error rather than classifying drift on a misread.
    """
    if not isinstance(raw, str):
        return None
    key = raw.strip().upper()
    return _STATUS_ALIASES.get(key)


def _classify_drift(
    rails_status: Optional[str],
    uv_status: Optional[str],
    ledger_status: Optional[str],
) -> str:
    """Classify divergence between rails, UV, ledger for a single UETR."""
    statuses = (rails_status, uv_status, ledger_status)
    if any(s is None for s in statuses):
        return DRIFT_ERROR
    if all(s == STATUS_UNTRACKED for s in statuses):
        # No observation surface tracks this UETR at all — the canonical
        # store is the only record; that's divergence, not agreement.
        return DRIFT_DIVERGED
    if rails_status == uv_status == ledger_status:
        return DRIFT_AGREED
    ranks = {
        SOURCE_RAILS: _STATUS_RANK[rails_status],  # type: ignore[index]
        SOURCE_UV: _STATUS_RANK[uv_status],  # type: ignore[index]
        SOURCE_LEDGER: _STATUS_RANK[ledger_status],  # type: ignore[index]
    }
    max_rank = max(ranks.values())
    min_rank = min(ranks.values())
    if max_rank == min_rank:
        # Defensive: all equal caught above; this is unreachable in practice.
        return DRIFT_AGREED
    # Which sources are tied at the top?
    top = {name for name, r in ranks.items() if r == max_rank}
    bottom = {name for name, r in ranks.items() if r == min_rank}
    if len(top) == 1 and len(bottom) == 2:
        winner = next(iter(top))
        return {
            SOURCE_RAILS: DRIFT_RAILS_AHEAD,
            SOURCE_UV: DRIFT_UV_AHEAD,
            SOURCE_LEDGER: DRIFT_LEDGER_AHEAD,
        }[winner]
    # Two at top, one at bottom → the lone low source is behind its
    # peers; flag as DIVERGED so ops treats it as a real 3-way split
    # rather than a single-source lead.
    return DRIFT_DIVERGED


# ────────────────────────────────────────────────────────────────────────
# UETR state store
# ────────────────────────────────────────────────────────────────────────


class UetrStateStore:
    """Persist the last observed drift + timestamp for every UETR.

    Stored as a single JSON file so restarts don't lose the watermark and
    a fresh tick can detect "flapping" (a UETR that oscillates between
    AGREED and DIVERGED across ticks).
    """

    def __init__(self, path: Path) -> None:
        self._path = Path(path)

    @property
    def path(self) -> Path:
        return self._path

    def load(self) -> Dict[str, Dict[str, Any]]:
        if not self._path.exists():
            return {}
        try:
            raw = self._path.read_text(encoding="utf-8")
        except OSError as exc:
            raise GlobalLedgerSyncError(
                f"unable to read UETR state store at {self._path}: {exc}"
            ) from exc
        try:
            data = json.loads(raw)
        except json.JSONDecodeError as exc:
            raise GlobalLedgerSyncError(
                f"UETR state store at {self._path} is not valid JSON: {exc}"
            ) from exc
        if not isinstance(data, dict):
            raise GlobalLedgerSyncError(
                f"UETR state store at {self._path} must be a JSON object "
                f"(got {type(data).__name__})."
            )
        return data

    def save(self, state: Dict[str, Dict[str, Any]]) -> None:
        tmp = self._path.with_suffix(self._path.suffix + ".tmp")
        tmp.parent.mkdir(parents=True, exist_ok=True)
        tmp.write_text(
            json.dumps(state, sort_keys=True, separators=(",", ":")),
            encoding="utf-8",
        )
        os.replace(tmp, self._path)


# ────────────────────────────────────────────────────────────────────────
# HTTP caller
# ────────────────────────────────────────────────────────────────────────


HttpCaller = Callable[[str, Dict[str, str], float], Any]
"""``(url, headers, timeout) -> parsed-json-body``"""


def _default_http_caller(url: str, headers: Dict[str, str], timeout: float) -> Any:
    """Minimal stdlib GET + JSON-decode.  Fails closed on non-2xx or
    malformed body so the caller can capture the error per UETR without
    the exception propagating out of ``tick``.

    Note: ``urllib.request.urlopen`` raises ``HTTPError`` (a subclass of
    ``URLError``) for non-2xx responses, so we catch it explicitly to
    surface a clear message with the response body.
    """
    req = urllib.request.Request(url, headers=headers, method="GET")
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:  # noqa: S310
            body = resp.read().decode("utf-8")
    except urllib.error.HTTPError as exc:
        try:
            err_body = exc.read().decode("utf-8")
        except Exception:  # noqa: BLE001
            err_body = ""
        raise GlobalLedgerSyncError(
            f"HTTP {exc.code} from {url}: {err_body!r}"
        ) from exc
    try:
        return json.loads(body)
    except json.JSONDecodeError as exc:
        raise GlobalLedgerSyncError(f"non-JSON body from {url}: {exc}") from exc


# ────────────────────────────────────────────────────────────────────────
# Orchestrator
# ────────────────────────────────────────────────────────────────────────


class GlobalLedgerSyncOrchestrator:
    """Perpetual global ledger / UV / rails reconciliation (PR-11)."""

    DEFAULT_HTTP_TIMEOUT_SECONDS = 10.0
    DEFAULT_INTERVAL_SECONDS = 60.0

    def __init__(
        self,
        *,
        state_store: UetrStateStore,
        http_caller: Optional[HttpCaller] = None,
        env: Optional[Dict[str, str]] = None,
        uetr_provider: Optional[Callable[[], Iterable[str]]] = None,
        clock: Optional[Callable[[], datetime]] = None,
        evidence_dir: Optional[Path] = None,
        hmac_key: Optional[bytes] = None,
    ) -> None:
        self._env = dict(env) if env is not None else dict(os.environ)
        self._state_store = state_store
        self._http = http_caller or _default_http_caller
        self._clock = clock or (lambda: datetime.now(timezone.utc))
        self._http_timeout = float(
            self._env.get(
                "GLOBAL_SYNC_HTTP_TIMEOUT_SECONDS",
                str(self.DEFAULT_HTTP_TIMEOUT_SECONDS),
            )
        )
        self._interval = float(
            self._env.get(
                "GLOBAL_SYNC_INTERVAL_SECONDS",
                str(self.DEFAULT_INTERVAL_SECONDS),
            )
        )
        # Fail-closed config resolution.
        self._rails_endpoint = self._require_env("GLOBAL_SYNC_RAILS_ENDPOINT")
        self._uv_endpoint = self._require_env("GLOBAL_SYNC_UV_ENDPOINT")
        self._ledger_endpoint = self._require_env("GLOBAL_SYNC_LEDGER_ENDPOINT")
        self._hmac_key = resolve_lick_hmac_key(self._env.get("LICK_HMAC_KEY", ""))
        self._evidence_dir = evidence_dir
        if self._evidence_dir is not None:
            Path(self._evidence_dir).mkdir(parents=True, exist_ok=True)
        # UETR source: explicit provider callable takes precedence;
        # otherwise a file path via env var, one UETR per line.
        if uetr_provider is not None:
            self._uetr_provider: Callable[[], Iterable[str]] = uetr_provider
        else:
            uetr_file = self._env.get("GLOBAL_SYNC_UETR_FILE", "").strip()
            if not uetr_file:
                raise GlobalLedgerSyncError(
                    "either pass ``uetr_provider`` or set "
                    "GLOBAL_SYNC_UETR_FILE to a path containing UETRs "
                    "(one per line)."
                )
            uetr_path = Path(uetr_file)
            self._uetr_provider = lambda p=uetr_path: _read_uetrs(p)

    # ── fail-closed env helpers ─────────────────────────────────────────

    def _require_env(self, name: str) -> str:
        v = self._env.get(name, "").strip()
        if not v:
            raise GlobalLedgerSyncError(f"{name} env var is required (fail-closed).")
        return v

    # ── public API ──────────────────────────────────────────────────────

    @property
    def http_timeout(self) -> float:
        return self._http_timeout

    @property
    def interval(self) -> float:
        return self._interval

    def run_tick(self) -> TickResult:
        """One reconciliation tick across every tracked UETR.

        Per-UETR transport / parse errors are captured as
        ``source.error`` and set the reconciliation's drift to
        ``ERROR`` — the tick itself always completes so callers
        (``run_forever``, master orchestrator) can keep scheduling.
        """
        started_dt = self._clock()
        started = started_dt.isoformat()
        # Deterministic tick-id built from start timestamp so evidence
        # files sort naturally on disk.
        tick_id = f"gsync-{started_dt.strftime('%Y%m%dT%H%M%SZ')}"
        logger.info("▶ global-ledger-sync tick %s", tick_id)

        reconciliations: List[UetrReconciliation] = []
        summary: Dict[str, int] = {
            DRIFT_AGREED: 0,
            DRIFT_RAILS_AHEAD: 0,
            DRIFT_UV_AHEAD: 0,
            DRIFT_LEDGER_AHEAD: 0,
            DRIFT_DIVERGED: 0,
            DRIFT_ERROR: 0,
        }

        try:
            uetrs = list(self._uetr_provider())
        except Exception as exc:  # noqa: BLE001
            raise GlobalLedgerSyncError(
                f"uetr_provider failed: {type(exc).__name__}: {exc}"
            ) from exc

        for uetr in uetrs:
            rec = self._reconcile_one(uetr)
            reconciliations.append(rec)
            summary[rec.drift] = summary.get(rec.drift, 0) + 1

        finished_dt = self._clock()
        finished = finished_dt.isoformat()

        result = TickResult(
            tick_id=tick_id,
            started_at=started,
            finished_at=finished,
            reconciliations=reconciliations,
            summary=summary,
        )

        payload = result.canonical_payload()
        canonical_bytes = json.dumps(
            payload, sort_keys=True, separators=(",", ":")
        ).encode("utf-8")
        result.evidence_sha256 = hashlib.sha256(canonical_bytes).hexdigest()
        result.evidence_signature = hmac.new(
            self._hmac_key, canonical_bytes, hashlib.sha256
        ).hexdigest()

        if self._evidence_dir is not None:
            path = Path(self._evidence_dir) / f"{tick_id}.json"
            envelope = {
                "payload": payload,
                "sha256": result.evidence_sha256,
                "signature": result.evidence_signature,
                "signature_algo": "HMAC-SHA256",
            }
            path.write_text(
                json.dumps(envelope, sort_keys=True, separators=(",", ":")),
                encoding="utf-8",
            )
            result.evidence_path = str(path)

        # Persist per-UETR last-seen state so restarts can detect
        # flapping UETRs across ticks.
        state = self._state_store.load()
        for rec in reconciliations:
            state[rec.uetr] = {
                "drift": rec.drift,
                "observed_at": rec.observed_at,
                "rails_status": rec.rails.status,
                "uv_status": rec.uv.status,
                "ledger_status": rec.ledger.status,
            }
        self._state_store.save(state)

        logger.info(
            "◀ global-ledger-sync tick %s finished "
            "(agreed=%d rails_ahead=%d uv_ahead=%d ledger_ahead=%d "
            "diverged=%d error=%d)",
            tick_id,
            summary[DRIFT_AGREED],
            summary[DRIFT_RAILS_AHEAD],
            summary[DRIFT_UV_AHEAD],
            summary[DRIFT_LEDGER_AHEAD],
            summary[DRIFT_DIVERGED],
            summary[DRIFT_ERROR],
        )
        return result

    async def run_sync_cycle(self) -> Dict[str, Any]:
        """Async wrapper used by SovereignStackUnifiedOrchestrator.

        Runs one sync tick in a thread-pool executor so the sync HTTP calls
        don't block the event loop.  Returns a summary dict with ``synced``
        (number of UETRs processed) and per-drift classification counts.
        """
        import asyncio

        loop = asyncio.get_event_loop()
        result = await loop.run_in_executor(None, self.run_tick)
        summary = result.summary or {}
        return {
            "synced": len(result.reconciliations),
            "agreed": summary.get("AGREED", 0),
            "rails_ahead": summary.get("RAILS_AHEAD", 0),
            "uv_ahead": summary.get("UV_AHEAD", 0),
            "ledger_ahead": summary.get("LEDGER_AHEAD", 0),
            "diverged": summary.get("DIVERGED", 0),
            "errors": summary.get("ERROR", 0),
        }

    def run_forever(self, max_ticks: Optional[int] = None) -> None:
        """Perpetual daemon entry-point.  ``max_ticks`` is for tests only."""
        n = 0
        while max_ticks is None or n < max_ticks:
            try:
                self.run_tick()
            except GlobalLedgerSyncError as exc:
                # Fatal config / provider errors kill the daemon — we
                # never want to silently loop with bad configuration.
                logger.error("global-ledger-sync fatal: %s", exc)
                raise
            except Exception as exc:  # noqa: BLE001
                # Any other exception is logged but does not halt the
                # daemon — per-UETR errors are already handled inside
                # tick() and reach this branch only on unforeseen bugs.
                logger.exception("global-ledger-sync tick raised unexpectedly: %s", exc)
            n += 1
            if max_ticks is None or n < max_ticks:
                time.sleep(self._interval)

    # ── internal helpers ────────────────────────────────────────────────

    def _reconcile_one(self, uetr: str) -> UetrReconciliation:
        observed_at = self._clock().isoformat()
        rails = self._query_source(SOURCE_RAILS, self._rails_endpoint, uetr)
        uv = self._query_source(SOURCE_UV, self._uv_endpoint, uetr)
        ledger = self._query_source(SOURCE_LEDGER, self._ledger_endpoint, uetr)
        drift = _classify_drift(rails.status, uv.status, ledger.status)
        return UetrReconciliation(
            uetr=uetr,
            observed_at=observed_at,
            rails=rails,
            uv=uv,
            ledger=ledger,
            drift=drift,
        )

    def _query_source(
        self, source: str, endpoint_template: str, uetr: str
    ) -> SourceObservation:
        url = _expand_endpoint(endpoint_template, uetr)
        obs = SourceObservation(source=source, endpoint=url)
        try:
            body = self._http(url, {"Accept": "application/json"}, self._http_timeout)
        except GlobalLedgerSyncError as exc:
            # A 404 from a reachable source means "this source has no record
            # of this UETR" — real divergence, not an infrastructure error.
            if str(exc).startswith("HTTP 404"):
                obs.status = "UNTRACKED"
                return obs
            obs.error = f"{type(exc).__name__}: {exc}"
            return obs
        except (
            urllib.error.URLError,
            ValueError,
            TypeError,
        ) as exc:
            obs.error = f"{type(exc).__name__}: {exc}"
            return obs
        except Exception as exc:  # noqa: BLE001 — per-UETR isolation
            obs.error = f"{type(exc).__name__}: {exc}"
            return obs
        obs.raw = body
        if isinstance(body, dict) and body.get("success") is False:
            # The source answered deterministically that it has no record —
            # e.g. FastAPI ``search/{uetr}`` returns ``success: false`` with
            # null status fields for UETRs it does not track.
            obs.status = "UNTRACKED"
            return obs
        status_raw: Any = None
        if isinstance(body, dict):
            # Accept the real field names emitted by the deployed KoreNet
            # surfaces; first non-empty wins.  ``status``/``state`` are the
            # generic contract (e.g. SWIFT gpi tracker), ``uvState`` is the
            # UV ladder (``/api/v1/uetr/uv/search/{uetr}``), ``koreStatus``
            # is the kore-ledger sync state and ``coreStatus`` the core
            # banking state (``/api/v1/uetr/search/{uetr}``), ``gpiStatus`` /
            # ``apoState`` are rail-side fallbacks.
            for key in (
                "status",
                "state",
                "Status",
                "State",
                "uvState",
                "koreStatus",
                "coreStatus",
                "gpiStatus",
                "apoState",
            ):
                if key in body and body[key] is not None:
                    status_raw = body[key]
                    break
        status = _normalise_status(status_raw)
        if status is None:
            obs.error = f"unrecognised status payload from {source}: {status_raw!r}"
            return obs
        obs.status = status
        return obs


# ────────────────────────────────────────────────────────────────────────
# Helpers
# ────────────────────────────────────────────────────────────────────────


def _expand_endpoint(template: str, uetr: str) -> str:
    """Return ``template`` with ``{uetr}`` replaced, or ``template`` +
    ``uetr`` appended if no placeholder is present.  Used so operators
    can configure endpoints either as templates (``/gpi/{uetr}``) or as
    plain prefixes (``/gpi/``)."""
    if "{uetr}" in template:
        return template.replace("{uetr}", uetr)
    if template.endswith("/"):
        return template + uetr
    return f"{template}/{uetr}"


def _read_uetrs(path: Path) -> List[str]:
    if not path.exists():
        raise GlobalLedgerSyncError(
            f"UETR source file {path} does not exist (fail-closed)."
        )
    out: List[str] = []
    for line in path.read_text(encoding="utf-8").splitlines():
        s = line.strip()
        if not s or s.startswith("#"):
            continue
        out.append(s)
    return out
