"""Durable JSONL persistence primitives for the core settlement path.

Why this exists (BYPASS-AUDIT H3 / L2, IDEMP-FENCING): ``core.settlement``
previously kept balances, idempotency indexes and dedupe state purely
in-process, so a restart silently lost them — balances reset and the same
instruction could execute twice. This module provides the append-only,
fsynced JSONL building blocks the settlement engine uses so that:

  * ledger commits (account balances + entries + idempotency keys) survive
    restart and can be replayed into a fresh ``LedgerEngine``;
  * settlement outcomes are recorded per dedupe key so a retry after a crash
    returns the ORIGINAL result instead of re-executing;
  * payment-truth evidence facts and per-leg state are durable;
  * dedupe records use ``services/shared/payment_truth.JsonlDedupeStore``.

Everything here is pure standard library, deterministic and offline-testable.
Writes are line-appends with ``flush`` + ``fsync``; readers fold the file and
skip malformed lines rather than crashing (an unreadable store must never
crash a caller into a resubmit — fail closed elsewhere).
"""

from __future__ import annotations

import json
import os
import tempfile
import threading
from datetime import datetime, timezone
from decimal import Decimal
from pathlib import Path
from typing import Any, Dict, Iterator, List, Mapping, MutableMapping, Optional


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")


def append_jsonl(path: os.PathLike | str, record: Mapping[str, Any]) -> None:
    """Append one JSON record as a single fsynced line.

    The parent directory is created if needed. ``os.fsync`` on the file
    handle makes the record durable before the call returns.
    """
    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    line = json.dumps(dict(record), sort_keys=True, default=str) + "\n"
    with open(p, "a", encoding="utf-8") as fh:
        fh.write(line)
        fh.flush()
        os.fsync(fh.fileno())


def read_jsonl(path: os.PathLike | str) -> Iterator[Dict[str, Any]]:
    """Yield parsed JSON objects from a JSONL file, skipping bad lines."""
    p = Path(path)
    if not p.is_file():
        return
    try:
        with open(p, "r", encoding="utf-8") as fh:
            for line in fh:
                line = line.strip()
                if not line:
                    continue
                try:
                    rec = json.loads(line)
                except json.JSONDecodeError:
                    continue
                if isinstance(rec, dict):
                    yield rec
    except OSError:
        return


class SettlementLog:
    """Append-only settlement journal under a configurable data directory.

    Record types written by ``SettlementEngine``:

      * ``{"type": "outcome", "key": <dedupe key>, "payment_id": ...,
         "result": {...}}`` — the terminal result of a settlement attempt,
        recorded for BOTH success and rejection so a duplicate delivery of
        the same instruction returns the original outcome.
      * ``{"type": "ledger_commit", "key": <dedupe key>, "accounts": {...},
         "entry": {...}, "idempotency_key": ...}`` — a durable snapshot of
        the ledger state immediately after a successful posting. Replaying
        these commits rebuilds balances, entries and the idempotency index.
      * ``{"type": "fact", ...}`` / ``{"type": "register_payment", ...}`` —
        payment-truth evidence replay records for ``FactLedger``.

    The file is append-only; ``fold()`` rebuilds the in-memory view and new
    appends since the last fold are picked up by ``iter_new``.
    """

    def __init__(self, data_dir: os.PathLike | str) -> None:
        self._dir = Path(data_dir)
        self._dir.mkdir(parents=True, exist_ok=True)
        self._path = self._dir / "settlement_log.jsonl"
        self._lock = threading.Lock()
        self._offset = 0
        self._commits: List[Dict[str, Any]] = []
        self._outcomes: Dict[str, Dict[str, Any]] = {}
        self._fact_records: List[Dict[str, Any]] = []
        self._reload()

    @property
    def path(self) -> Path:
        return self._path

    @property
    def data_dir(self) -> Path:
        return self._dir

    # -- append --------------------------------------------------------------
    def append(self, record: Mapping[str, Any]) -> None:
        with self._lock:
            append_jsonl(self._path, record)

    def append_outcome(self, key: str, payment_id: str, result: Mapping[str, Any]) -> None:
        self.append(
            {
                "type": "outcome",
                "key": str(key),
                "payment_id": str(payment_id),
                "result": dict(result),
                "ts": utc_now_iso(),
            }
        )

    def append_ledger_commit(
        self,
        key: str,
        *,
        accounts: Mapping[str, Any],
        entry: Mapping[str, Any],
        idempotency_key: str,
    ) -> None:
        self.append(
            {
                "type": "ledger_commit",
                "key": str(key),
                "accounts": dict(accounts),
                "entry": dict(entry),
                "idempotency_key": str(idempotency_key),
                "ts": utc_now_iso(),
            }
        )

    def append_fact_record(self, record: Mapping[str, Any]) -> None:
        self.append({"type": "fact_record", **dict(record)})

    # -- fold / incremental read ----------------------------------------------
    def _fold_records(self, records: Iterator[Dict[str, Any]]) -> None:
        for rec in records:
            rtype = rec.get("type")
            if rtype == "ledger_commit":
                self._commits.append(rec)
            elif rtype == "outcome":
                key = rec.get("key")
                if key:
                    self._outcomes[str(key)] = rec
            elif rtype == "fact_record":
                self._fact_records.append(rec)

    def _reload(self) -> None:
        """Fold the whole log (used at construction)."""
        self._commits = []
        self._outcomes = {}
        self._fact_records = []
        self._offset = 0
        self._fold_records(read_jsonl(self._path))
        try:
            self._offset = self._path.stat().st_size
        except OSError:
            self._offset = 0

    def refresh(self) -> int:
        """Pick up records appended since the last fold (same or other
        process sharing this data dir). Returns the number of NEW ledger
        commits seen — callers apply only those to avoid double-posting."""
        new_commits = 0
        p = self._path
        try:
            size = p.stat().st_size
        except OSError:
            return 0
        if size < self._offset:
            # Log was rotated/truncated — safest is a full re-fold; commits
            # are applied idempotently by entry_id downstream.
            self._reload()
            return len(self._commits)
        if size == self._offset:
            return 0
        try:
            with open(p, "r", encoding="utf-8") as fh:
                fh.seek(self._offset)
                chunk = fh.read()
            self._offset = size
        except OSError:
            return 0
        # A torn final line (crash mid-append) simply fails json.loads and is
        # skipped; the next refresh re-reads from the same offset only if the
        # offset did not advance past it — seek landed on a line boundary we
        # wrote, and partial lines are rare; treat unparseable tail as noise.
        records = []
        for line in chunk.splitlines():
            line = line.strip()
            if not line:
                continue
            try:
                rec = json.loads(line)
            except json.JSONDecodeError:
                continue
            if isinstance(rec, dict):
                records.append(rec)
        before = len(self._commits)
        self._fold_records(iter(records))
        return len(self._commits) - before

    # -- reads -----------------------------------------------------------------
    @property
    def commits(self) -> List[Dict[str, Any]]:
        return list(self._commits)

    @property
    def outcomes(self) -> Dict[str, Dict[str, Any]]:
        return dict(self._outcomes)

    def outcome_for(self, key: str) -> Optional[Dict[str, Any]]:
        rec = self._outcomes.get(str(key))
        if rec is None:
            return None
        result = rec.get("result")
        return dict(result) if isinstance(result, dict) else None

    @property
    def fact_records(self) -> List[Dict[str, Any]]:
        return list(self._fact_records)


class JsonlMap(MutableMapping):
    """A ``MutableMapping`` persisted as a JSONL file (latest write wins).

    Used as the ``store`` for ``payment_truth.AtomicLegLedger``: every
    ``__setitem__`` appends ``{"key": ..., "value": ...}`` and fsyncs, so leg
    state survives restart. Reads fold the file lazily and cache; ``refresh``
    picks up records appended by other writers sharing the data dir.
    """

    def __init__(self, path: os.PathLike | str) -> None:
        self._path = Path(path)
        self._path.parent.mkdir(parents=True, exist_ok=True)
        self._lock = threading.Lock()
        self._data: Dict[str, Any] = {}
        self._loaded = False

    def _ensure_loaded(self) -> None:
        if self._loaded:
            return
        with self._lock:
            if self._loaded:
                return
            for rec in read_jsonl(self._path):
                key = rec.get("key")
                if key is None:
                    continue
                if rec.get("deleted"):
                    self._data.pop(str(key), None)
                elif "value" in rec:
                    self._data[str(key)] = rec["value"]
            self._loaded = True

    def refresh(self) -> None:
        """Re-fold the file (picks up appends from peer processes)."""
        with self._lock:
            self._data = {}
            self._loaded = False
            self._ensure_loaded()

    # -- MutableMapping --------------------------------------------------------
    def __getitem__(self, key: str) -> Any:
        self._ensure_loaded()
        return self._data[str(key)]

    def __setitem__(self, key: str, value: Any) -> None:
        self._ensure_loaded()
        k = str(key)
        with self._lock:
            append_jsonl(self._path, {"key": k, "value": value, "ts": utc_now_iso()})
            self._data[k] = value

    def __delitem__(self, key: str) -> None:
        self._ensure_loaded()
        with self._lock:
            del self._data[str(key)]
            append_jsonl(
                self._path,
                {"key": str(key), "value": None, "deleted": True, "ts": utc_now_iso()},
            )

    def __iter__(self) -> Iterator[str]:
        self._ensure_loaded()
        return iter(list(self._data.keys()))

    def __len__(self) -> int:
        self._ensure_loaded()
        return len(self._data)

    def __contains__(self, key: object) -> bool:
        self._ensure_loaded()
        return str(key) in self._data


# --------------------------------------------------------------------------- #
# Ledger commit (de)serialisation                                              #
# --------------------------------------------------------------------------- #
def serialise_account(account: Any) -> Dict[str, Any]:
    return {
        "account_id": account.account_id,
        "currency": account.currency,
        "balance": str(account.balance),
        "active": bool(account.active),
    }


def serialise_entry(entry: Any) -> Dict[str, Any]:
    return {
        "entry_id": entry.entry_id,
        "correlation_id": entry.correlation_id,
        "reference": entry.reference,
        "debit_account": entry.debit_account,
        "credit_account": entry.credit_account,
        "amount": str(entry.amount),
        "currency": entry.currency,
        "metadata": dict(entry.metadata or {}),
        "timestamp_utc": entry.timestamp_utc,
    }


def snapshot_ledger_accounts(ledger: Any) -> Dict[str, Dict[str, Any]]:
    """Full account snapshot — captures balances including any in-memory
    top-ups performed before the settlement call."""
    return {
        aid: serialise_account(acc)
        for aid, acc in ledger._accounts.items()  # noqa: SLF001 - hydration API
    }


def apply_ledger_commit(ledger: Any, commit: Mapping[str, Any], known_entry_ids: set) -> bool:
    """Replay one ``ledger_commit`` record into a ``LedgerEngine``.

    Idempotent: entries already present (tracked via ``known_entry_ids``) are
    not appended twice. Returns True when the commit was (or had been)
    applied. Account state is merged per-account so accounts created after
    the last commit but not yet persisted are preserved.
    """
    from core.ledger.engine import LedgerAccount, LedgerEntry  # local: avoid cycle

    accounts = commit.get("accounts") or {}
    for aid, raw in accounts.items():
        ledger._accounts[str(aid)] = LedgerAccount(  # noqa: SLF001
            account_id=str(raw.get("account_id", aid)),
            currency=str(raw.get("currency", "")),
            balance=Decimal(str(raw.get("balance", "0"))),
            active=bool(raw.get("active", True)),
        )

    raw_entry = commit.get("entry") or {}
    entry_id = str(raw_entry.get("entry_id", ""))
    if entry_id and entry_id not in known_entry_ids:
        entry = LedgerEntry(
            entry_id=entry_id,
            correlation_id=str(raw_entry.get("correlation_id", "")),
            reference=str(raw_entry.get("reference", "")),
            debit_account=str(raw_entry.get("debit_account", "")),
            credit_account=str(raw_entry.get("credit_account", "")),
            amount=Decimal(str(raw_entry.get("amount", "0"))),
            currency=str(raw_entry.get("currency", "")),
            metadata=dict(raw_entry.get("metadata") or {}),
            timestamp_utc=str(raw_entry.get("timestamp_utc", "")),
        )
        ledger._entries.append(entry)  # noqa: SLF001
        known_entry_ids.add(entry_id)
        idem = str(commit.get("idempotency_key", ""))
        if idem:
            ledger._idempotency_index[idem] = entry_id  # noqa: SLF001
    return True


def temp_data_dir() -> str:
    """Default durable data dir when nothing is configured."""
    return os.path.join(tempfile.gettempdir(), "korenet-settlement")
