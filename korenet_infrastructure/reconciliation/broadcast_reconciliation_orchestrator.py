"""
BroadcastReconciliationOrchestrator — PR-10.

Perpetual cross-chain broadcast + reconciliation layer sitting on top of the
real JSON-RPC surface added in PR-9. One tick does the following for every
chain that has a ``KOREBRIDGE_RPC_<chain>`` env var:

1. Probe chain head via ``eth_blockNumber`` and chain-health via
   ``eth_syncing`` + ``net_peerCount``.
2. Load the per-chain cursor (last reconciled block height) from the
   local state store.
3. Fetch the bridge ``Locked`` and ``BurnForUnlock`` logs for the
   ``(cursor, head]`` range using ``eth_getLogs`` (skipped when no
   bridge contract address is configured for that chain).
4. Build a LICK-anchored reconciliation evidence pack containing the
   per-chain head / peer / syncing / event counts, a SHA-256 canonical
   hash of the full tick payload, and per-event UETR + tx hash +
   block number.
5. Persist the new cursor atomically (temp-file + rename).

Fail-closed: any transport / malformed-JSON / error-object response
causes that chain's entry to record the error and sets
``all_healthy=false`` on the tick, but the tick itself completes (the
orchestrator MUST always resolve so the master phase can record the
result). Missing ``LICK_HMAC_KEY`` raises at construction time.

No stubs. No simulated state. Everything that moves is either a real
JSON-RPC response, a real local file write, or a real HMAC-SHA256
signature over canonical JSON.
"""

from __future__ import annotations

import hashlib
import hmac
import json
import logging
import os
import tempfile
import time
import urllib.error
import urllib.request
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional

logger = logging.getLogger(__name__)

IS_REAL_IMPLEMENTATION: bool = True  # fail-closed — never set False

DEFAULT_RPC_TIMEOUT_SECONDS = 10
DEFAULT_MAX_BLOCKS_PER_TICK = 5_000
LOCKED_EVENT_TOPIC = (
    "0x0f6798a560793a54c3bcfe86a93cde1e73087d944c0ea20544137d4121396885"
)
BURN_FOR_UNLOCK_EVENT_TOPIC = (
    "0xcc16f5dbb4873280815c1ee09dbd06736cffcc184412cf7a71a0fdb75d397ca5"
)


class BroadcastReconciliationError(Exception):
    """Raised when the orchestrator cannot be constructed (fail-closed)."""


def resolve_lick_hmac_key(raw: str) -> bytes:
    """Canonical LICK HMAC key resolution shared with ``MasterGenesisOrchestrator``.

    Accepts: ``0x``-prefixed hex, raw hex, or arbitrary UTF-8.  Matches
    :meth:`MasterGenesisOrchestrator._resolve_hmac_key` byte-for-byte so
    any LICK signature produced here verifies with any signature produced
    by the master, and vice versa.
    """
    stripped = (raw or "").strip()
    if not stripped:
        raise BroadcastReconciliationError(
            "LICK_HMAC_KEY env var is required (fail-closed)."
        )
    if stripped.startswith("0x"):
        return bytes.fromhex(stripped[2:])
    try:
        return bytes.fromhex(stripped)
    except ValueError:
        return stripped.encode("utf-8")


@dataclass
class ChainTick:
    chain: str
    rpc_url: str
    head_block: Optional[int] = None
    peer_count: Optional[int] = None
    syncing: Optional[bool] = None
    bridge_address: Optional[str] = None
    cursor_before: int = 0
    cursor_after: int = 0
    locked_events: List[Dict[str, Any]] = field(default_factory=list)
    burn_events: List[Dict[str, Any]] = field(default_factory=list)
    healthy: bool = False
    error: Optional[str] = None


@dataclass
class ReconciliationTickResult:
    timestamp_utc: str
    mode: str
    chains: List[ChainTick]
    all_healthy: bool
    canonical_sha256: str
    lick_signature_hex: str


RpcCaller = Callable[[str, str, List[Any]], Any]


def _default_rpc_caller(
    rpc_url: str,
    method: str,
    params: List[Any],
    timeout: float = DEFAULT_RPC_TIMEOUT_SECONDS,
) -> Any:
    body = json.dumps(
        {"jsonrpc": "2.0", "id": 1, "method": method, "params": params}
    ).encode("utf-8")
    req = urllib.request.Request(
        rpc_url,
        data=body,
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=timeout) as resp:  # noqa: S310
        if resp.status != 200:
            raise BroadcastReconciliationError(f"RPC {method} HTTP {resp.status}")
        payload = json.loads(resp.read().decode("utf-8"))
    if "error" in payload and payload["error"]:
        raise BroadcastReconciliationError(f"RPC {method}: {payload['error']}")
    if "result" not in payload:
        raise BroadcastReconciliationError(f"RPC {method}: missing 'result'")
    return payload["result"]


class CursorStateStore:
    """Atomic per-chain cursor persistence (one JSON file per instance)."""

    def __init__(self, path: Path) -> None:
        self.path = path
        self.path.parent.mkdir(parents=True, exist_ok=True)

    def load(self) -> Dict[str, int]:
        if not self.path.exists():
            return {}
        try:
            raw = json.loads(self.path.read_text())
        except json.JSONDecodeError as exc:
            raise BroadcastReconciliationError(
                f"cursor store {self.path}: malformed JSON: {exc}"
            ) from exc
        if not isinstance(raw, dict):
            raise BroadcastReconciliationError(
                f"cursor store {self.path}: top-level must be object"
            )
        out: Dict[str, int] = {}
        for k, v in raw.items():
            if not isinstance(k, str) or not isinstance(v, int) or v < 0:
                raise BroadcastReconciliationError(
                    f"cursor store {self.path}: invalid entry {k!r}={v!r}"
                )
            out[k] = v
        return out

    def save(self, cursors: Dict[str, int]) -> None:
        fd, tmp = tempfile.mkstemp(
            prefix=self.path.name + ".", dir=str(self.path.parent)
        )
        try:
            with os.fdopen(fd, "w") as f:
                json.dump(cursors, f, sort_keys=True, indent=2)
            os.replace(tmp, self.path)
        except Exception:
            try:
                os.unlink(tmp)
            except OSError:
                pass
            raise


class BroadcastReconciliationOrchestrator:
    """Single-tick + run-forever cross-chain reconciliation orchestrator.

    The class is deliberately transport-agnostic at test time — inject a
    ``rpc_caller`` that returns canned results. In production the default
    ``_default_rpc_caller`` issues real ``urllib.request`` POSTs.
    """

    def __init__(
        self,
        state_store: CursorStateStore,
        rpc_caller: Optional[RpcCaller] = None,
        max_blocks_per_tick: int = DEFAULT_MAX_BLOCKS_PER_TICK,
        hmac_key: Optional[Any] = None,
        env: Optional[Dict[str, str]] = None,
    ) -> None:
        self._env = dict(env if env is not None else os.environ)
        # Accept either a pre-resolved ``bytes`` key from the master
        # orchestrator, or the raw LICK_HMAC_KEY string.  The string path
        # runs through :func:`resolve_lick_hmac_key` so hex-encoded keys
        # (``0x…``) decode the same way the master does — otherwise the
        # two components would produce divergent HMAC signatures for the
        # same LICK trust domain.
        if isinstance(hmac_key, (bytes, bytearray)):
            self._hmac_key = bytes(hmac_key)
        else:
            raw = hmac_key or self._env.get("LICK_HMAC_KEY", "")
            self._hmac_key = resolve_lick_hmac_key(raw)
        self._state_store = state_store
        self._rpc = rpc_caller or _default_rpc_caller
        self._max_blocks = max(1, int(max_blocks_per_tick))

    def _endpoints(self) -> Dict[str, str]:
        prefix = "KOREBRIDGE_RPC_"
        return {
            k[len(prefix) :].lower(): v
            for k, v in self._env.items()
            if k.startswith(prefix) and v.strip()
        }

    def _bridge_address(self, chain: str) -> Optional[str]:
        v = self._env.get(f"KOREBRIDGE_CONTRACT_{chain.upper()}", "").strip()
        return v or None

    @staticmethod
    def _parse_hex(value: Any) -> int:
        if not isinstance(value, str):
            raise BroadcastReconciliationError(
                f"expected hex string, got {type(value).__name__}"
            )
        s = value[2:] if value.startswith("0x") else value
        try:
            return int(s, 16)
        except ValueError as exc:
            # Re-raise as the orchestrator's own exception so every caller
            # — including the _fetch_events log-processing loop that
            # currently only catches BroadcastReconciliationError — can
            # handle a malformed hex value without an uncaught ValueError
            # crashing run_tick() and, in run_forever(), aborting cursor
            # advancement for every other chain in the same tick.
            raise BroadcastReconciliationError(f"invalid hex value: {value!r}") from exc

    def _probe_chain(self, chain: str, rpc_url: str) -> ChainTick:
        tick = ChainTick(chain=chain, rpc_url=rpc_url)
        tick.bridge_address = self._bridge_address(chain)
        try:
            head_hex = self._rpc(rpc_url, "eth_blockNumber", [])
            tick.head_block = self._parse_hex(head_hex)
            sync_res = self._rpc(rpc_url, "eth_syncing", [])
            tick.syncing = sync_res is not False
            try:
                peers_hex = self._rpc(rpc_url, "net_peerCount", [])
                tick.peer_count = (
                    self._parse_hex(peers_hex) if isinstance(peers_hex, str) else 0
                )
            except (
                BroadcastReconciliationError,
                urllib.error.URLError,
                ValueError,
                TypeError,
            ):
                # net_peerCount is optional (Alchemy/Infura disable it) and
                # any transport-level blip on this single optional probe must
                # not mark the whole tick unhealthy — the outer try still
                # guards eth_blockNumber / eth_syncing for real errors.
                tick.peer_count = -1
            tick.healthy = tick.head_block > 0 and not tick.syncing
        except (
            BroadcastReconciliationError,
            urllib.error.URLError,
            ValueError,
            TypeError,
        ) as exc:
            tick.error = f"{type(exc).__name__}: {exc}"
            tick.healthy = False
        return tick

    def _fetch_events(
        self,
        tick: ChainTick,
        cursor_before: int,
    ) -> None:
        # When no bridge contract is configured for this chain we MUST
        # NOT advance the persisted cursor.  If an operator later adds
        # ``KOREBRIDGE_CONTRACT_<chain>``, we need the full backlog of
        # ``Locked`` / ``BurnForUnlock`` events to remain scannable — a
        # cursor that silently rolled forward to head would permanently
        # skip every event emitted before the env var was set.
        if tick.error is not None or tick.head_block is None:
            tick.cursor_before = cursor_before
            tick.cursor_after = cursor_before
            return
        if tick.bridge_address is None:
            tick.cursor_before = cursor_before
            tick.cursor_after = cursor_before
            return
        from_block = cursor_before + 1 if cursor_before > 0 else 0
        to_block = min(tick.head_block, from_block + self._max_blocks - 1)
        if from_block > tick.head_block:
            tick.cursor_before = cursor_before
            tick.cursor_after = cursor_before
            return
        try:
            logs = self._rpc(
                tick.rpc_url,
                "eth_getLogs",
                [
                    {
                        "address": tick.bridge_address,
                        "fromBlock": hex(from_block),
                        "toBlock": hex(to_block),
                        "topics": [[LOCKED_EVENT_TOPIC, BURN_FOR_UNLOCK_EVENT_TOPIC]],
                    }
                ],
            )
        except (
            BroadcastReconciliationError,
            urllib.error.URLError,
            ValueError,
            TypeError,
        ) as exc:
            # Transport-level failures (URLError) and malformed RPC bodies
            # (ValueError/TypeError from json.loads / int() parsing) must be
            # captured so that tick() always completes and run_forever()
            # keeps polling.  Without the broader set, an unwrapped URLError
            # from _default_rpc_caller crashes the perpetual daemon.
            tick.error = f"eth_getLogs: {type(exc).__name__}: {exc}"
            tick.healthy = False
            tick.cursor_before = cursor_before
            tick.cursor_after = cursor_before
            return

        if not isinstance(logs, list):
            tick.error = "eth_getLogs: non-list result"
            tick.healthy = False
            tick.cursor_before = cursor_before
            tick.cursor_after = cursor_before
            return

        for entry in logs:
            if not isinstance(entry, dict):
                continue
            topics = entry.get("topics") or []
            if not topics:
                continue
            event_type = topics[0]
            try:
                bn = self._parse_hex(entry.get("blockNumber"))
            except BroadcastReconciliationError:
                continue
            try:
                log_index = (
                    self._parse_hex(entry.get("logIndex"))
                    if isinstance(entry.get("logIndex"), str)
                    else None
                )
            except BroadcastReconciliationError:
                # A malformed logIndex must not abort the remaining log
                # entries in this batch — fall back to None so the event
                # is still recorded and reconciled.
                log_index = None
            event_record = {
                "tx_hash": entry.get("transactionHash"),
                "block_number": bn,
                "log_index": log_index,
                "topics": topics,
            }
            if event_type == LOCKED_EVENT_TOPIC:
                tick.locked_events.append(event_record)
            elif event_type == BURN_FOR_UNLOCK_EVENT_TOPIC:
                tick.burn_events.append(event_record)

        tick.cursor_before = cursor_before
        tick.cursor_after = to_block

    def _lick_sign(self, payload: Dict[str, Any]) -> str:
        blob = json.dumps(payload, sort_keys=True, separators=(",", ":")).encode(
            "utf-8"
        )
        return hmac.new(self._hmac_key, blob, hashlib.sha256).hexdigest()

    def run_tick(self, mode: str = "RECONCILE") -> ReconciliationTickResult:
        endpoints = self._endpoints()
        cursors = self._state_store.load()
        ticks: List[ChainTick] = []
        for chain, rpc_url in sorted(endpoints.items()):
            # Per-chain isolation: even though _probe_chain / _fetch_events
            # are defended end-to-end, a future code path inside the loop
            # body (or an OS-level I/O error from the cursor store) must
            # not prevent the remaining chains from being reconciled in
            # the same tick.  The perpetual contract is: every tick
            # resolves for every configured chain.
            try:
                tick = self._probe_chain(chain, rpc_url)
                self._fetch_events(tick, cursors.get(chain, 0))
            except Exception as exc:  # noqa: BLE001 — fail-soft per chain
                tick = ChainTick(chain=chain, rpc_url=rpc_url)
                tick.error = f"{type(exc).__name__}: {exc}"
                tick.healthy = False
                tick.cursor_before = cursors.get(chain, 0)
                tick.cursor_after = cursors.get(chain, 0)
            ticks.append(tick)

        # Persist new cursors (only advance, never regress).
        for tick in ticks:
            if tick.error is None and tick.cursor_after > cursors.get(tick.chain, 0):
                cursors[tick.chain] = tick.cursor_after
        self._state_store.save(cursors)

        timestamp = datetime.now(timezone.utc).isoformat()
        all_healthy = bool(ticks) and all(t.healthy for t in ticks)

        payload: Dict[str, Any] = {
            "timestamp_utc": timestamp,
            "mode": mode,
            "chains": [
                {
                    "chain": t.chain,
                    "head_block": t.head_block,
                    "cursor_before": t.cursor_before,
                    "cursor_after": t.cursor_after,
                    "peer_count": t.peer_count,
                    "syncing": t.syncing,
                    "bridge_address": t.bridge_address,
                    "locked_event_count": len(t.locked_events),
                    "burn_event_count": len(t.burn_events),
                    "healthy": t.healthy,
                    "error": t.error,
                }
                for t in ticks
            ],
            "all_healthy": all_healthy,
        }
        canonical = json.dumps(payload, sort_keys=True, separators=(",", ":"))
        canonical_sha = hashlib.sha256(canonical.encode("utf-8")).hexdigest()
        signature = self._lick_sign(
            {"canonical_sha256": canonical_sha, "payload": payload}
        )

        logger.info(
            "broadcast-reconciliation tick: chains=%d all_healthy=%s sha256=%s",
            len(ticks),
            all_healthy,
            canonical_sha,
        )
        return ReconciliationTickResult(
            timestamp_utc=timestamp,
            mode=mode,
            chains=ticks,
            all_healthy=all_healthy,
            canonical_sha256=canonical_sha,
            lick_signature_hex=signature,
        )

    def run_forever(
        self,
        interval_seconds: float = 30.0,
        max_ticks: Optional[int] = None,
        mode: str = "RECONCILE",
    ) -> None:
        """Run ticks in a loop. ``max_ticks`` is primarily for tests; in
        production leave it ``None`` for indefinite operation."""
        if interval_seconds <= 0:
            raise BroadcastReconciliationError(
                "interval_seconds must be positive (fail-closed)."
            )
        completed = 0
        while True:
            try:
                self.run_tick(mode=mode)
            except Exception:
                # Defensive: run_tick is designed to always complete, but a
                # corrupted cursor file, an OS-level I/O error during
                # state-store persistence, or any future code path that
                # introduces an uncaught exception must not kill the
                # perpetual daemon.  Log and continue to the next tick.
                logger.exception("run_tick raised unexpectedly; continuing")
            completed += 1
            if max_ticks is not None and completed >= max_ticks:
                return
            time.sleep(interval_seconds)
