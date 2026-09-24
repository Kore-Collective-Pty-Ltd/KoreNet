"""Master Vault Sync Orchestrator — PR-13.

Perpetual reconciliation of sovereign vaults, nostros, treasury accounts
and the payment corridors that link them.  Polls an authoritative vault
state endpoint once per tick, classifies drift per-vault and per-corridor,
and emits a LICK-signed evidence pack that can be byte-verified by every
other orchestrator in the program (master genesis, broadcast
reconciliation, global ledger sync, godmode supervisor).

Drift axes
----------

Per-vault (expected vs. observed balance, minor units, integer math):

    MATCH   — observed == expected (within tolerance_bps)
    OVER    — observed > expected
    UNDER   — observed < expected
    ERROR   — transport / schema / currency mismatch

Per-corridor (source + destination pair behaviour):

    IN_SYNC      — both vaults match their expected balances
    SOURCE_HIGH  — source is OVER, destination is MATCH/UNDER
    DEST_HIGH    — destination is OVER, source is MATCH/UNDER
    BOTH_HIGH    — both sides drifted OVER
    BOTH_LOW     — both sides drifted UNDER
    ERROR        — either leg errored

Design invariants
-----------------

* **Fail-closed at construction** — missing required env vars
  (``VAULT_SYNC_STATE_ENDPOINT``, ``LICK_HMAC_KEY``, registry source)
  raise ``MasterVaultSyncError``.  ``run_forever`` never starts a tick
  on a half-configured orchestrator.
* **Per-vault fault isolation** — transport or parse errors on a single
  vault are captured as ``observation.error`` and set drift to
  ``ERROR``.  The tick itself always completes.
* **Deterministic evidence** — canonical JSON (``sort_keys=True``,
  ``separators=(",", ":")``) + stable hashing so two independent
  observers with the same state inputs produce byte-identical
  signatures.
* **No secrets on disk or in logs** — HMAC key never crosses the
  logging boundary; endpoint URLs are recorded verbatim but callers
  are expected to redact credentials before passing them in.
"""

from __future__ import annotations

import hashlib
import hmac
import json
import logging
import os
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable, Dict, Iterable, List, Optional, Tuple

__all__ = [
    "CORRIDOR_BOTH_HIGH",
    "CORRIDOR_BOTH_LOW",
    "CORRIDOR_DEST_HIGH",
    "CORRIDOR_ERROR",
    "CORRIDOR_IN_SYNC",
    "CORRIDOR_SOURCE_HIGH",
    "VAULT_DRIFT_ERROR",
    "VAULT_DRIFT_MATCH",
    "VAULT_DRIFT_OVER",
    "VAULT_DRIFT_UNDER",
    "Corridor",
    "CorridorReconciliation",
    "MasterVaultSyncError",
    "MasterVaultSyncOrchestrator",
    "TickResult",
    "Vault",
    "VaultObservation",
    "VaultReconciliation",
    "VaultStateStore",
    "resolve_lick_hmac_key",
]

logger = logging.getLogger(__name__)


# ────────────────────────────────────────────────────────────────────────
# Constants
# ────────────────────────────────────────────────────────────────────────

VAULT_DRIFT_MATCH = "MATCH"
VAULT_DRIFT_OVER = "OVER"
VAULT_DRIFT_UNDER = "UNDER"
VAULT_DRIFT_ERROR = "ERROR"

VAULT_DRIFTS: Tuple[str, ...] = (
    VAULT_DRIFT_MATCH,
    VAULT_DRIFT_OVER,
    VAULT_DRIFT_UNDER,
    VAULT_DRIFT_ERROR,
)

CORRIDOR_IN_SYNC = "IN_SYNC"
CORRIDOR_SOURCE_HIGH = "SOURCE_HIGH"
CORRIDOR_DEST_HIGH = "DEST_HIGH"
CORRIDOR_BOTH_HIGH = "BOTH_HIGH"
CORRIDOR_BOTH_LOW = "BOTH_LOW"
CORRIDOR_ERROR = "ERROR"

CORRIDOR_DRIFTS: Tuple[str, ...] = (
    CORRIDOR_IN_SYNC,
    CORRIDOR_SOURCE_HIGH,
    CORRIDOR_DEST_HIGH,
    CORRIDOR_BOTH_HIGH,
    CORRIDOR_BOTH_LOW,
    CORRIDOR_ERROR,
)

_VAULT_TYPES: Tuple[str, ...] = (
    "TREASURY",
    "NOSTRO",
    "OPERATIONAL",
    "RESERVE",
    "KORESAFE",
    "SOVEREIGN",
    "ACB",
    "CORRESPONDENT",
)


# ────────────────────────────────────────────────────────────────────────
# Errors + LICK
# ────────────────────────────────────────────────────────────────────────


class MasterVaultSyncError(RuntimeError):
    """Fatal configuration / evidence-integrity error.  Fail-closed."""


def resolve_lick_hmac_key(raw: str) -> bytes:
    """Canonical LICK HMAC key resolution.

    Accepts ``0x``-prefixed hex, raw hex, or arbitrary UTF-8.  Byte-for-
    byte identical to the resolver in
    ``master_genesis_orchestrator._resolve_hmac_key``,
    ``broadcast_reconciliation_orchestrator.resolve_lick_hmac_key``,
    ``global_ledger_sync_orchestrator.resolve_lick_hmac_key`` and
    ``godmode_supervisor.resolve_lick_hmac_key``.  Any change here MUST
    be mirrored there or signatures will stop verifying cross-module.
    """
    stripped = (raw or "").strip()
    if not stripped:
        raise MasterVaultSyncError("LICK_HMAC_KEY env var is required (fail-closed).")
    if stripped.startswith("0x"):
        try:
            return bytes.fromhex(stripped[2:])
        except ValueError as exc:
            raise MasterVaultSyncError(
                f"LICK_HMAC_KEY begins with 0x but is not valid hex: {exc}"
            ) from exc
    try:
        return bytes.fromhex(stripped)
    except ValueError:
        return stripped.encode("utf-8")


# ────────────────────────────────────────────────────────────────────────
# Domain model
# ────────────────────────────────────────────────────────────────────────


@dataclass(frozen=True)
class Vault:
    """Registry entry for a single vault under master sync."""

    vault_id: str
    vault_type: str
    custodian: str
    currency: str
    expected_balance_minor: int

    def __post_init__(self) -> None:
        if not self.vault_id or not isinstance(self.vault_id, str):
            raise MasterVaultSyncError("Vault.vault_id must be a non-empty string.")
        if self.vault_type not in _VAULT_TYPES:
            raise MasterVaultSyncError(
                f"Vault.vault_type={self.vault_type!r} not in {_VAULT_TYPES}"
            )
        if not self.custodian or not isinstance(self.custodian, str):
            raise MasterVaultSyncError("Vault.custodian must be a non-empty string.")
        if not self.currency or not isinstance(self.currency, str):
            raise MasterVaultSyncError(
                "Vault.currency must be a non-empty ISO currency string."
            )
        if len(self.currency) != 3 or not self.currency.isalpha():
            raise MasterVaultSyncError(
                f"Vault.currency={self.currency!r} must be a 3-letter ISO code."
            )
        if not isinstance(self.expected_balance_minor, int):
            raise MasterVaultSyncError(
                "Vault.expected_balance_minor must be int (minor units)."
            )
        if self.expected_balance_minor < 0:
            raise MasterVaultSyncError("Vault.expected_balance_minor must be >= 0.")

    def to_canonical(self) -> Dict[str, Any]:
        return {
            "vault_id": self.vault_id,
            "vault_type": self.vault_type,
            "custodian": self.custodian,
            "currency": self.currency,
            "expected_balance_minor": self.expected_balance_minor,
        }


@dataclass(frozen=True)
class Corridor:
    """Registry entry for a source→destination vault pair."""

    corridor_id: str
    source_vault_id: str
    destination_vault_id: str
    description: str = ""

    def __post_init__(self) -> None:
        if not self.corridor_id:
            raise MasterVaultSyncError("Corridor.corridor_id must be non-empty.")
        if not self.source_vault_id:
            raise MasterVaultSyncError("Corridor.source_vault_id must be non-empty.")
        if not self.destination_vault_id:
            raise MasterVaultSyncError(
                "Corridor.destination_vault_id must be non-empty."
            )
        if self.source_vault_id == self.destination_vault_id:
            raise MasterVaultSyncError(
                "Corridor source and destination must differ "
                f"(both={self.source_vault_id!r})."
            )

    def to_canonical(self) -> Dict[str, Any]:
        return {
            "corridor_id": self.corridor_id,
            "source_vault_id": self.source_vault_id,
            "destination_vault_id": self.destination_vault_id,
            "description": self.description,
        }


# ────────────────────────────────────────────────────────────────────────
# Observations & reconciliations
# ────────────────────────────────────────────────────────────────────────


@dataclass
class VaultObservation:
    """One tick's observed state for a single vault."""

    vault_id: str
    endpoint: str
    observed_balance_minor: Optional[int] = None
    observed_currency: Optional[str] = None
    observed_status: Optional[str] = None
    error: Optional[str] = None

    def to_canonical(self) -> Dict[str, Any]:
        out: Dict[str, Any] = {
            "vault_id": self.vault_id,
            "endpoint": self.endpoint,
            "observed_balance_minor": self.observed_balance_minor,
            "observed_currency": self.observed_currency,
            "observed_status": self.observed_status,
        }
        if self.error is not None:
            out["error"] = self.error
        return out


@dataclass
class VaultReconciliation:
    """Per-vault drift classification for one tick."""

    vault: Vault
    observation: VaultObservation
    drift: str = VAULT_DRIFT_ERROR
    delta_minor: Optional[int] = None

    def to_canonical(self) -> Dict[str, Any]:
        return {
            "drift": self.drift,
            "delta_minor": self.delta_minor,
            "vault": self.vault.to_canonical(),
            "observation": self.observation.to_canonical(),
        }


@dataclass
class CorridorReconciliation:
    """Per-corridor drift classification for one tick."""

    corridor: Corridor
    source_drift: str
    destination_drift: str
    corridor_drift: str = CORRIDOR_ERROR

    def to_canonical(self) -> Dict[str, Any]:
        return {
            "corridor": self.corridor.to_canonical(),
            "source_drift": self.source_drift,
            "destination_drift": self.destination_drift,
            "corridor_drift": self.corridor_drift,
        }


@dataclass
class TickResult:
    """One tick's reconciliations + LICK evidence envelope."""

    tick_id: str
    started_at: str
    finished_at: str
    vault_reconciliations: List[VaultReconciliation] = field(default_factory=list)
    corridor_reconciliations: List[CorridorReconciliation] = field(default_factory=list)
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
            "vault_reconciliations": [
                r.to_canonical() for r in self.vault_reconciliations
            ],
            "corridor_reconciliations": [
                r.to_canonical() for r in self.corridor_reconciliations
            ],
        }


# ────────────────────────────────────────────────────────────────────────
# State store
# ────────────────────────────────────────────────────────────────────────


class VaultStateStore:
    """JSON-backed store of last-seen per-vault observation + drift.

    Persists ``{vault_id: {"balance_minor": int, "currency": str,
    "status": str, "drift": str, "observed_at": str}}``.  No migrations,
    no schema validation beyond presence of the vault_id key — any
    unexpected payload is overwritten on the next successful tick.
    """

    _FILENAME = "vault_state.json"

    def __init__(self, path: Path) -> None:
        self._path = Path(path)
        self._lock = threading.Lock()
        self._path.parent.mkdir(parents=True, exist_ok=True)
        self._state: Dict[str, Dict[str, Any]] = {}
        if self._path.exists():
            try:
                data = json.loads(self._path.read_text(encoding="utf-8"))
            except (json.JSONDecodeError, OSError) as exc:  # noqa: BLE001
                raise MasterVaultSyncError(
                    f"VaultStateStore failed to load {self._path}: {exc}"
                ) from exc
            if not isinstance(data, dict):
                raise MasterVaultSyncError(
                    f"VaultStateStore expected top-level object in {self._path}"
                )
            self._state = {k: dict(v) for k, v in data.items() if isinstance(v, dict)}

    @property
    def path(self) -> Path:
        return self._path

    def get(self, vault_id: str) -> Optional[Dict[str, Any]]:
        with self._lock:
            v = self._state.get(vault_id)
            return dict(v) if v else None

    def update(self, vault_id: str, record: Dict[str, Any]) -> None:
        with self._lock:
            self._state[vault_id] = dict(record)
            self._flush_locked()

    def bulk_update(self, records: Dict[str, Dict[str, Any]]) -> None:
        with self._lock:
            for k, v in records.items():
                self._state[k] = dict(v)
            self._flush_locked()

    def all(self) -> Dict[str, Dict[str, Any]]:
        with self._lock:
            return {k: dict(v) for k, v in self._state.items()}

    def _flush_locked(self) -> None:
        tmp = self._path.with_suffix(".json.tmp")
        payload = json.dumps(self._state, sort_keys=True, separators=(",", ":"))
        tmp.write_text(payload, encoding="utf-8")
        os.replace(tmp, self._path)


# ────────────────────────────────────────────────────────────────────────
# HTTP caller (stdlib, testable)
# ────────────────────────────────────────────────────────────────────────


HttpCaller = Callable[[str, float], Dict[str, Any]]


def _default_http_caller(url: str, timeout: float) -> Dict[str, Any]:
    req = urllib.request.Request(url, method="GET")
    req.add_header("Accept", "application/json")
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            body = resp.read()
    except urllib.error.HTTPError as exc:
        try:
            err_body = exc.read().decode("utf-8", errors="replace")[:512]
        except Exception:  # noqa: BLE001
            err_body = ""
        raise MasterVaultSyncError(f"HTTP {exc.code} from {url}: {err_body!r}") from exc
    except urllib.error.URLError as exc:
        raise MasterVaultSyncError(f"transport error from {url}: {exc.reason}") from exc
    try:
        parsed = json.loads(body)
    except json.JSONDecodeError as exc:
        raise MasterVaultSyncError(f"non-JSON body from {url}: {exc}") from exc
    if not isinstance(parsed, dict):
        raise MasterVaultSyncError(
            f"expected JSON object from {url}, got {type(parsed).__name__}"
        )
    return parsed


# ────────────────────────────────────────────────────────────────────────
# Registry loading
# ────────────────────────────────────────────────────────────────────────


def _load_registry(path: Path) -> Tuple[List[Vault], List[Corridor]]:
    """Load a vault+corridor registry from a JSON file.

    Schema::

        {
          "vaults": [
            {"vault_id": "...", "vault_type": "TREASURY",
             "custodian": "...", "currency": "ZAR",
             "expected_balance_minor": 12345},
            ...
          ],
          "corridors": [
            {"corridor_id": "...", "source_vault_id": "...",
             "destination_vault_id": "...", "description": "..."},
            ...
          ]
        }
    """
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError) as exc:
        raise MasterVaultSyncError(
            f"failed to load vault registry from {path}: {exc}"
        ) from exc
    if not isinstance(data, dict):
        raise MasterVaultSyncError(
            f"vault registry {path} must be a top-level JSON object."
        )
    vaults_raw = data.get("vaults", [])
    corridors_raw = data.get("corridors", [])
    if not isinstance(vaults_raw, list):
        raise MasterVaultSyncError(f"vault registry {path}: 'vaults' must be an array.")
    if not isinstance(corridors_raw, list):
        raise MasterVaultSyncError(
            f"vault registry {path}: 'corridors' must be an array."
        )
    vaults: List[Vault] = []
    seen_vault_ids: set = set()
    for i, v in enumerate(vaults_raw):
        if not isinstance(v, dict):
            raise MasterVaultSyncError(
                f"vault registry {path}: vaults[{i}] must be an object."
            )
        try:
            vault = Vault(
                vault_id=str(v["vault_id"]),
                vault_type=str(v["vault_type"]),
                custodian=str(v["custodian"]),
                currency=str(v["currency"]),
                expected_balance_minor=int(v["expected_balance_minor"]),
            )
        except KeyError as exc:
            raise MasterVaultSyncError(
                f"vault registry {path}: vaults[{i}] missing {exc}"
            ) from exc
        if vault.vault_id in seen_vault_ids:
            raise MasterVaultSyncError(
                f"vault registry {path}: duplicate vault_id {vault.vault_id!r}"
            )
        seen_vault_ids.add(vault.vault_id)
        vaults.append(vault)
    corridors: List[Corridor] = []
    seen_corr_ids: set = set()
    for i, c in enumerate(corridors_raw):
        if not isinstance(c, dict):
            raise MasterVaultSyncError(
                f"vault registry {path}: corridors[{i}] must be an object."
            )
        try:
            corr = Corridor(
                corridor_id=str(c["corridor_id"]),
                source_vault_id=str(c["source_vault_id"]),
                destination_vault_id=str(c["destination_vault_id"]),
                description=str(c.get("description", "")),
            )
        except KeyError as exc:
            raise MasterVaultSyncError(
                f"vault registry {path}: corridors[{i}] missing {exc}"
            ) from exc
        if corr.corridor_id in seen_corr_ids:
            raise MasterVaultSyncError(
                f"vault registry {path}: duplicate corridor_id " f"{corr.corridor_id!r}"
            )
        if corr.source_vault_id not in seen_vault_ids:
            raise MasterVaultSyncError(
                f"vault registry {path}: corridor {corr.corridor_id!r} "
                f"source_vault_id {corr.source_vault_id!r} not in vaults"
            )
        if corr.destination_vault_id not in seen_vault_ids:
            raise MasterVaultSyncError(
                f"vault registry {path}: corridor {corr.corridor_id!r} "
                f"destination_vault_id {corr.destination_vault_id!r} "
                "not in vaults"
            )
        seen_corr_ids.add(corr.corridor_id)
        corridors.append(corr)
    return vaults, corridors


# ────────────────────────────────────────────────────────────────────────
# Orchestrator
# ────────────────────────────────────────────────────────────────────────


class MasterVaultSyncOrchestrator:
    """Perpetual master vault sync (PR-13).

    Construction is fail-closed: every required env var is resolved
    eagerly and any failure raises before the first tick.
    """

    DEFAULT_HTTP_TIMEOUT_SECONDS = 10.0
    DEFAULT_INTERVAL_SECONDS = 120.0
    DEFAULT_TOLERANCE_BPS = 0

    def __init__(
        self,
        *,
        state_store: VaultStateStore,
        vaults: Optional[Iterable[Vault]] = None,
        corridors: Optional[Iterable[Corridor]] = None,
        http_caller: Optional[HttpCaller] = None,
        env: Optional[Dict[str, str]] = None,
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
                "VAULT_SYNC_HTTP_TIMEOUT_SECONDS",
                str(self.DEFAULT_HTTP_TIMEOUT_SECONDS),
            )
        )
        self._interval = float(
            self._env.get(
                "VAULT_SYNC_INTERVAL_SECONDS",
                str(self.DEFAULT_INTERVAL_SECONDS),
            )
        )
        self._tolerance_bps = int(
            self._env.get(
                "VAULT_SYNC_DRIFT_TOLERANCE_BPS",
                str(self.DEFAULT_TOLERANCE_BPS),
            )
        )
        if self._tolerance_bps < 0 or self._tolerance_bps > 10_000:
            raise MasterVaultSyncError(
                "VAULT_SYNC_DRIFT_TOLERANCE_BPS must be between 0 and 10000 "
                f"(got {self._tolerance_bps})."
            )
        self._state_endpoint = self._require_env("VAULT_SYNC_STATE_ENDPOINT")
        if hmac_key is not None:
            self._hmac_key = hmac_key
        else:
            self._hmac_key = resolve_lick_hmac_key(self._env.get("LICK_HMAC_KEY", ""))
        self._evidence_dir = Path(evidence_dir) if evidence_dir else None
        if self._evidence_dir is not None:
            self._evidence_dir.mkdir(parents=True, exist_ok=True)

        vault_list: List[Vault] = []
        corridor_list: List[Corridor] = []
        if vaults is not None:
            vault_list = list(vaults)
        if corridors is not None:
            corridor_list = list(corridors)
        registry_file = self._env.get("VAULT_SYNC_REGISTRY_FILE", "").strip()
        if not vault_list and not corridor_list:
            if not registry_file:
                raise MasterVaultSyncError(
                    "either pass vaults/corridors or set "
                    "VAULT_SYNC_REGISTRY_FILE to a JSON registry path."
                )
            loaded_v, loaded_c = _load_registry(Path(registry_file))
            vault_list = loaded_v
            corridor_list = loaded_c

        if not vault_list:
            raise MasterVaultSyncError(
                "vault registry resolved to zero vaults — fail-closed."
            )

        vault_ids = {v.vault_id for v in vault_list}
        if len(vault_ids) != len(vault_list):
            raise MasterVaultSyncError("duplicate vault_ids in registry.")
        corridor_ids = {c.corridor_id for c in corridor_list}
        if len(corridor_ids) != len(corridor_list):
            raise MasterVaultSyncError("duplicate corridor_ids in registry.")
        for corr in corridor_list:
            if corr.source_vault_id not in vault_ids:
                raise MasterVaultSyncError(
                    f"corridor {corr.corridor_id!r} references missing "
                    f"source vault {corr.source_vault_id!r}"
                )
            if corr.destination_vault_id not in vault_ids:
                raise MasterVaultSyncError(
                    f"corridor {corr.corridor_id!r} references missing "
                    f"destination vault {corr.destination_vault_id!r}"
                )

        self._vaults: List[Vault] = vault_list
        self._vault_by_id: Dict[str, Vault] = {v.vault_id: v for v in vault_list}
        self._corridors: List[Corridor] = corridor_list

    # ── fail-closed env helpers ─────────────────────────────────────────

    def _require_env(self, name: str) -> str:
        v = self._env.get(name, "").strip()
        if not v:
            raise MasterVaultSyncError(f"{name} env var is required (fail-closed).")
        return v

    # ── public API ──────────────────────────────────────────────────────

    @property
    def http_timeout(self) -> float:
        return self._http_timeout

    @property
    def interval(self) -> float:
        return self._interval

    @property
    def tolerance_bps(self) -> int:
        return self._tolerance_bps

    @property
    def vaults(self) -> List[Vault]:
        return list(self._vaults)

    @property
    def corridors(self) -> List[Corridor]:
        return list(self._corridors)

    def run_tick(self) -> TickResult:
        """One reconciliation tick across every registered vault + corridor."""
        started_dt = self._clock()
        started = started_dt.isoformat()
        tick_id = f"vsync-{started_dt.strftime('%Y%m%dT%H%M%SZ')}"
        logger.info("▶ master-vault-sync tick %s", tick_id)

        vault_recons: List[VaultReconciliation] = []
        updated_state: Dict[str, Dict[str, Any]] = {}
        for vault in self._vaults:
            rec = self._reconcile_vault(vault)
            vault_recons.append(rec)
            updated_state[vault.vault_id] = {
                "balance_minor": rec.observation.observed_balance_minor,
                "currency": rec.observation.observed_currency,
                "status": rec.observation.observed_status,
                "drift": rec.drift,
                "observed_at": started,
                "error": rec.observation.error,
            }

        self._state_store.bulk_update(updated_state)

        corridor_recons: List[CorridorReconciliation] = []
        drift_by_vault: Dict[str, str] = {
            r.vault.vault_id: r.drift for r in vault_recons
        }
        for corr in self._corridors:
            src = drift_by_vault.get(corr.source_vault_id, VAULT_DRIFT_ERROR)
            dst = drift_by_vault.get(corr.destination_vault_id, VAULT_DRIFT_ERROR)
            corridor_recons.append(
                CorridorReconciliation(
                    corridor=corr,
                    source_drift=src,
                    destination_drift=dst,
                    corridor_drift=_classify_corridor(src, dst),
                )
            )

        summary: Dict[str, int] = {}
        for d in VAULT_DRIFTS:
            summary[f"vault_{d}"] = 0
        for d in CORRIDOR_DRIFTS:
            summary[f"corridor_{d}"] = 0
        for r in vault_recons:
            summary[f"vault_{r.drift}"] += 1
        for r in corridor_recons:
            summary[f"corridor_{r.corridor_drift}"] += 1

        finished_dt = self._clock()
        finished = finished_dt.isoformat()

        result = TickResult(
            tick_id=tick_id,
            started_at=started,
            finished_at=finished,
            vault_reconciliations=vault_recons,
            corridor_reconciliations=corridor_recons,
            summary=summary,
        )
        canonical_bytes = _canonical_bytes(result.canonical_payload())
        result.evidence_sha256 = hashlib.sha256(canonical_bytes).hexdigest()
        result.evidence_signature = hmac.new(
            self._hmac_key, canonical_bytes, hashlib.sha256
        ).hexdigest()

        if self._evidence_dir is not None:
            evidence_path = self._evidence_dir / f"{tick_id}.json"
            envelope = {
                "payload": result.canonical_payload(),
                "evidence_sha256": result.evidence_sha256,
                "evidence_signature": result.evidence_signature,
                "evidence_algorithm": "HMAC-SHA256",
            }
            tmp = evidence_path.with_suffix(".json.tmp")
            tmp.write_text(
                json.dumps(envelope, sort_keys=True, separators=(",", ":")),
                encoding="utf-8",
            )
            os.replace(tmp, evidence_path)
            result.evidence_path = str(evidence_path)

        logger.info(
            "✔ master-vault-sync tick %s — vaults=%d corridors=%d "
            "vault_MATCH=%d vault_ERROR=%d corridor_IN_SYNC=%d "
            "corridor_ERROR=%d",
            tick_id,
            len(vault_recons),
            len(corridor_recons),
            summary["vault_MATCH"],
            summary["vault_ERROR"],
            summary["corridor_IN_SYNC"],
            summary["corridor_ERROR"],
        )
        return result

    def run_forever(
        self,
        stop_event: threading.Event,
        *,
        max_ticks: Optional[int] = None,
    ) -> List[TickResult]:
        """Perpetual tick loop until ``stop_event`` is set."""
        if self._interval <= 0:
            raise MasterVaultSyncError(
                "run_forever requires VAULT_SYNC_INTERVAL_SECONDS > 0 "
                f"(got {self._interval})"
            )
        results: List[TickResult] = []
        tick_count = 0
        while not stop_event.is_set():
            if max_ticks is not None and tick_count >= max_ticks:
                break
            try:
                results.append(self.run_tick())
            except MasterVaultSyncError:
                raise
            except Exception as exc:  # noqa: BLE001
                logger.exception("master-vault-sync tick failed: %s", exc)
            tick_count += 1
            # Sleep in small slices so stop_event is honoured quickly.
            slept = 0.0
            slice_s = 0.5
            while slept < self._interval and not stop_event.is_set():
                time.sleep(min(slice_s, self._interval - slept))
                slept += slice_s
        return results

    # ── internals ───────────────────────────────────────────────────────

    def _reconcile_vault(self, vault: Vault) -> VaultReconciliation:
        endpoint = self._build_vault_endpoint(vault)
        obs = VaultObservation(vault_id=vault.vault_id, endpoint=endpoint)
        try:
            payload = self._http(endpoint, self._http_timeout)
        except MasterVaultSyncError as exc:
            obs.error = f"{type(exc).__name__}: {exc}"
            return VaultReconciliation(vault=vault, observation=obs)
        except Exception as exc:  # noqa: BLE001
            obs.error = f"{type(exc).__name__}: {exc}"
            return VaultReconciliation(vault=vault, observation=obs)

        try:
            balance_minor = int(payload["balance_minor"])
        except (KeyError, TypeError, ValueError) as exc:
            obs.error = f"balance_minor missing/invalid: {exc}"
            return VaultReconciliation(vault=vault, observation=obs)

        currency = payload.get("currency")
        status = payload.get("status")
        obs.observed_balance_minor = balance_minor
        obs.observed_currency = str(currency) if currency is not None else None
        obs.observed_status = str(status) if status is not None else None

        if obs.observed_currency is not None and (
            obs.observed_currency.upper() != vault.currency.upper()
        ):
            obs.error = (
                f"currency mismatch: expected {vault.currency}, "
                f"observed {obs.observed_currency}"
            )
            return VaultReconciliation(vault=vault, observation=obs)

        delta = balance_minor - vault.expected_balance_minor
        # Tolerance is a bps window around the expected balance.
        tolerance_minor = 0
        if self._tolerance_bps > 0 and vault.expected_balance_minor > 0:
            tolerance_minor = (
                vault.expected_balance_minor * self._tolerance_bps
            ) // 10_000
        if abs(delta) <= tolerance_minor:
            drift = VAULT_DRIFT_MATCH
        elif delta > 0:
            drift = VAULT_DRIFT_OVER
        else:
            drift = VAULT_DRIFT_UNDER
        return VaultReconciliation(
            vault=vault,
            observation=obs,
            drift=drift,
            delta_minor=delta,
        )

    def _build_vault_endpoint(self, vault: Vault) -> str:
        base = self._state_endpoint.rstrip("/")
        return f"{base}/{urllib.parse.quote(vault.vault_id, safe='')}"


# ────────────────────────────────────────────────────────────────────────
# Classification helpers
# ────────────────────────────────────────────────────────────────────────


def _classify_corridor(source_drift: str, destination_drift: str) -> str:
    if source_drift == VAULT_DRIFT_ERROR or destination_drift == VAULT_DRIFT_ERROR:
        return CORRIDOR_ERROR
    if source_drift == VAULT_DRIFT_MATCH and destination_drift == VAULT_DRIFT_MATCH:
        return CORRIDOR_IN_SYNC
    if source_drift == VAULT_DRIFT_OVER and destination_drift == VAULT_DRIFT_OVER:
        return CORRIDOR_BOTH_HIGH
    if source_drift == VAULT_DRIFT_UNDER and destination_drift == VAULT_DRIFT_UNDER:
        return CORRIDOR_BOTH_LOW
    if source_drift == VAULT_DRIFT_OVER:
        return CORRIDOR_SOURCE_HIGH
    if destination_drift == VAULT_DRIFT_OVER:
        return CORRIDOR_DEST_HIGH
    # Remaining combinations — exactly one side UNDER, the other MATCH.
    # Treat the corridor as BOTH_LOW (underfunded pair).
    return CORRIDOR_BOTH_LOW


def _canonical_bytes(obj: Dict[str, Any]) -> bytes:
    return json.dumps(obj, sort_keys=True, separators=(",", ":")).encode("utf-8")
