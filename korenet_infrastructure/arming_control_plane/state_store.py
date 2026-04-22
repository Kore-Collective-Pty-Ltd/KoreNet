"""LICK-anchored state store for the KoreNet arming control plane.

The store keeps the canonical Sentinel / GBCC / KORS / GlobalAutonomy state in
process memory and persists every transition (with a LICK-signed envelope) to
Azure PostgreSQL.  Memory is the source of truth for `/state` reads; PG is the
durable audit log.

Fail-closed semantics:
- Missing PG connection string aborts at construction.
- Persistence failures are NOT swallowed — every transition raises if the row
  cannot be written.
"""

from __future__ import annotations

import hashlib
import hmac
import json
import os
import threading
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Dict, Mapping, Optional

import psycopg
from psycopg.types.json import Jsonb

from korenet_infrastructure.arming.sentinel_gbcc_arming_orchestrator import (
    SentinelGbccArmingConfigError,
)
from korenet_infrastructure.arming.sentinel_gbcc_arming_orchestrator import (
    resolve_lick_hmac_key as _resolve_lick_hmac_key_canonical,
)


def _utcnow_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def _canonical_bytes(payload: Mapping[str, Any]) -> bytes:
    return json.dumps(payload, sort_keys=True, separators=(",", ":")).encode("utf-8")


@dataclass
class ComponentState:
    """In-memory state for a single governance component."""

    name: str
    state: str = "DISARMED"
    mode: Optional[str] = None
    armed_at: Optional[str] = None
    last_payload_sha256: Optional[str] = None
    history_id: Optional[str] = None
    metadata: Dict[str, Any] = field(default_factory=dict)

    def snapshot(self) -> Dict[str, Any]:
        return {
            "component": self.name,
            "state": self.state,
            "mode": self.mode,
            "armed_at": self.armed_at,
            "last_payload_sha256": self.last_payload_sha256,
            "history_id": self.history_id,
            "metadata": dict(self.metadata),
        }


class ArmingStateStore:
    """Thread-safe LICK-anchored state store with PG persistence."""

    _SCHEMA_DDL = """
    CREATE TABLE IF NOT EXISTS arming_state (
        component TEXT PRIMARY KEY,
        state TEXT NOT NULL,
        mode TEXT,
        armed_at TIMESTAMPTZ,
        last_payload_sha256 TEXT,
        history_id TEXT,
        metadata JSONB NOT NULL DEFAULT '{}'::JSONB,
        updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
    );

    CREATE TABLE IF NOT EXISTS arming_history (
        history_id TEXT PRIMARY KEY,
        component TEXT NOT NULL,
        action TEXT NOT NULL,
        previous_state TEXT,
        new_state TEXT NOT NULL,
        mode TEXT,
        payload_sha256 TEXT,
        envelope JSONB NOT NULL,
        envelope_sha256 TEXT NOT NULL,
        envelope_signature TEXT NOT NULL,
        signature_algo TEXT NOT NULL DEFAULT 'HMAC-SHA256',
        created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
    );

    CREATE INDEX IF NOT EXISTS idx_arming_history_component_created
        ON arming_history (component, created_at DESC);
    """

    _COMPONENTS = ("sentinel", "gbcc", "kors")

    def __init__(self, *, dsn: str, hmac_key: bytes) -> None:
        if not dsn:
            raise RuntimeError("ArmingStateStore: PG DSN is required (fail-closed)")
        if not hmac_key:
            raise RuntimeError("ArmingStateStore: hmac_key is required (fail-closed)")
        self._dsn = dsn
        self._hmac_key = bytes(hmac_key)
        # ``_lock`` guards in-memory ``_components`` reads/writes; it is held
        # only for brief snapshot operations so `/readyz` and read endpoints
        # are never blocked by PG latency.
        self._lock = threading.RLock()
        # ``_write_locks`` serializes concurrent ARM calls per-component so
        # that the DB row and the in-memory snapshot stay consistent even
        # while the main ``_lock`` is released during PG persist.
        self._write_locks: Dict[str, threading.Lock] = {
            name: threading.Lock() for name in self._COMPONENTS
        }
        self._components: Dict[str, ComponentState] = {
            name: ComponentState(name=name) for name in self._COMPONENTS
        }
        self._init_schema()
        self._reload_from_pg()

    # ---- schema / load -----------------------------------------------

    def _connect(self) -> psycopg.Connection:
        return psycopg.connect(self._dsn, autocommit=False)

    def _init_schema(self) -> None:
        with self._connect() as conn:
            with conn.cursor() as cur:
                cur.execute(self._SCHEMA_DDL)
            conn.commit()

    def _reload_from_pg(self) -> None:
        with self._connect() as conn, conn.cursor() as cur:
            cur.execute(
                "SELECT component, state, mode, armed_at, last_payload_sha256, "
                "history_id, metadata FROM arming_state"
            )
            for row in cur.fetchall():
                component, state, mode, armed_at, sha, hist_id, metadata = row
                if component not in self._components:
                    continue
                comp = self._components[component]
                comp.state = state
                comp.mode = mode
                comp.armed_at = armed_at.isoformat() if armed_at else None
                comp.last_payload_sha256 = sha
                comp.history_id = hist_id
                comp.metadata = dict(metadata or {})

    # ---- public API ---------------------------------------------------

    def get_state(self, component: str) -> Dict[str, Any]:
        with self._lock:
            comp = self._components.get(component)
            if comp is None:
                raise KeyError(f"unknown component: {component}")
            return comp.snapshot()

    def all_states(self) -> Dict[str, Dict[str, Any]]:
        with self._lock:
            return {name: comp.snapshot() for name, comp in self._components.items()}

    def arm_component(
        self,
        component: str,
        *,
        mode: str,
        payload: Mapping[str, Any],
        request_signature: str,
        actor: Optional[str] = None,
    ) -> Dict[str, Any]:
        if component not in self._components:
            raise KeyError(f"unknown component: {component}")

        # Concurrent ARM calls for the same component are serialized by the
        # per-component write lock.  Reads (and ARMs for OTHER components)
        # proceed independently.  The shared ``_lock`` is only held for the
        # brief in-memory snapshot / update windows — NEVER across PG I/O —
        # so a slow or unreachable DB cannot block `/readyz`, `/state`, or
        # `/governance/state`.
        with self._write_locks[component]:
            with self._lock:
                comp = self._components[component]
                previous_state = comp.state

            payload_sha = hashlib.sha256(_canonical_bytes(payload)).hexdigest()
            history_id = str(uuid.uuid4()).lower()
            armed_at = _utcnow_iso()
            envelope = {
                "history_id": history_id,
                "component": component,
                "action": "ARM",
                "previous_state": previous_state,
                "new_state": "ARMED",
                "mode": mode,
                "payload_sha256": payload_sha,
                "request_signature": request_signature,
                "actor": actor,
                "created_at": armed_at,
            }
            envelope_canonical = _canonical_bytes(envelope)
            envelope_sha = hashlib.sha256(envelope_canonical).hexdigest()
            envelope_sig = hmac.new(
                self._hmac_key, envelope_canonical, hashlib.sha256
            ).hexdigest()

            # PG persist happens OUTSIDE ``_lock`` — readers are not blocked.
            self._persist_transition(
                component=component,
                action="ARM",
                previous_state=previous_state,
                new_state="ARMED",
                mode=mode,
                payload_sha256=payload_sha,
                history_id=history_id,
                envelope=envelope,
                envelope_sha=envelope_sha,
                envelope_sig=envelope_sig,
                armed_at=armed_at,
                metadata={
                    "request_signature": request_signature,
                    "actor": actor,
                },
            )

            # Re-acquire ``_lock`` briefly to publish the new in-memory
            # snapshot atomically.  Because the per-component write lock is
            # still held, no other ARM for this component can have raced
            # ahead of us in PG either.
            with self._lock:
                comp = self._components[component]
                comp.state = "ARMED"
                comp.mode = mode
                comp.armed_at = armed_at
                comp.last_payload_sha256 = payload_sha
                comp.history_id = history_id
                comp.metadata = {
                    "request_signature": request_signature,
                    "actor": actor,
                }
                snapshot = comp.snapshot()

            return {
                "component": component,
                "state": snapshot["state"],
                "mode": snapshot["mode"],
                "armed_at": snapshot["armed_at"],
                "history_id": history_id,
                "envelope_sha256": envelope_sha,
                "envelope_signature": envelope_sig,
                "signature_algo": "HMAC-SHA256",
            }

    def composite_governance_state(self) -> Dict[str, Any]:
        """Return the response shape expected by `/governance/state`."""
        with self._lock:
            sentinel = self._components["sentinel"]
            gbcc = self._components["gbcc"]
            kors = self._components["kors"]

            sentinel_active = sentinel.state == "ARMED"
            gbcc_active = gbcc.state == "ARMED"
            # KORS is derived: ACTIVE iff both sentinel + gbcc are ARMED.
            kors_active = sentinel_active and gbcc_active

            global_active = sentinel_active and gbcc_active and kors_active

            payload = {
                "sentinel": "ACTIVE" if sentinel_active else sentinel.state,
                "gbcc": "ACTIVE" if gbcc_active else gbcc.state,
                "kors": "ACTIVE" if kors_active else "INACTIVE",
                "global_autonomy_state": "ACTIVE" if global_active else "INACTIVE",
                "components": {
                    "sentinel": sentinel.snapshot(),
                    "gbcc": gbcc.snapshot(),
                    "kors": kors.snapshot(),
                },
                "as_of": _utcnow_iso(),
            }
            return payload

    # ---- persistence --------------------------------------------------

    def _persist_transition(
        self,
        *,
        component: str,
        action: str,
        previous_state: str,
        new_state: str,
        mode: str,
        payload_sha256: str,
        history_id: str,
        envelope: Mapping[str, Any],
        envelope_sha: str,
        envelope_sig: str,
        armed_at: str,
        metadata: Mapping[str, Any],
    ) -> None:
        with self._connect() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    "INSERT INTO arming_history (history_id, component, action, "
                    "previous_state, new_state, mode, payload_sha256, envelope, "
                    "envelope_sha256, envelope_signature) VALUES "
                    "(%s, %s, %s, %s, %s, %s, %s, %s, %s, %s)",
                    (
                        history_id,
                        component,
                        action,
                        previous_state,
                        new_state,
                        mode,
                        payload_sha256,
                        Jsonb(dict(envelope)),
                        envelope_sha,
                        envelope_sig,
                    ),
                )
                cur.execute(
                    "INSERT INTO arming_state (component, state, mode, armed_at, "
                    "last_payload_sha256, history_id, metadata, updated_at) VALUES "
                    "(%s, %s, %s, %s, %s, %s, %s, NOW()) "
                    "ON CONFLICT (component) DO UPDATE SET "
                    "state = EXCLUDED.state, mode = EXCLUDED.mode, "
                    "armed_at = EXCLUDED.armed_at, "
                    "last_payload_sha256 = EXCLUDED.last_payload_sha256, "
                    "history_id = EXCLUDED.history_id, "
                    "metadata = EXCLUDED.metadata, updated_at = NOW()",
                    (
                        component,
                        new_state,
                        mode,
                        armed_at,
                        payload_sha256,
                        history_id,
                        Jsonb(dict(metadata)),
                    ),
                )
            conn.commit()


def resolve_lick_hmac_key(raw: str) -> bytes:
    """Resolve a LICK HMAC key string into raw bytes.

    Delegates to the canonical implementation in
    :mod:`korenet_infrastructure.arming.sentinel_gbcc_arming_orchestrator`
    so that the client (orchestrator) and server (control plane) produce
    byte-identical HMAC keys for the same input — including edge cases
    like a ``0X`` (capital X) prefix or an odd-length non-hex string.

    Any :class:`SentinelGbccArmingConfigError` from the canonical resolver
    is re-raised as :class:`RuntimeError` so callers outside the arming
    package don't need to import the more specific exception type.
    """

    try:
        return _resolve_lick_hmac_key_canonical(raw)
    except SentinelGbccArmingConfigError as exc:
        raise RuntimeError(str(exc)) from exc


def build_pg_dsn_from_env(env: Optional[Mapping[str, str]] = None) -> str:
    env = env if env is not None else os.environ
    explicit = (env.get("ARMING_PG_DSN") or "").strip()
    if explicit:
        return explicit
    host = (env.get("ARMING_PG_HOST") or "").strip()
    db = (env.get("ARMING_PG_DATABASE") or "").strip()
    user = (env.get("ARMING_PG_USER") or "").strip()
    password = (env.get("ARMING_PG_PASSWORD") or "").strip()
    if not (host and db and user and password):
        raise RuntimeError(
            "ARMING_PG_DSN or ARMING_PG_{HOST,DATABASE,USER,PASSWORD} is required"
        )
    sslmode = (env.get("ARMING_PG_SSLMODE") or "require").strip()
    port = (env.get("ARMING_PG_PORT") or "5432").strip()
    return (
        f"host={host} port={port} dbname={db} user={user} "
        f"password={password} sslmode={sslmode}"
    )
