"""SyncRailsUETRUVOrchestrator — real LICK-anchored rails/UETR/UV sync orchestrator."""

from __future__ import annotations

import os
import uuid
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Optional

from korenet_infrastructure.sovereign._evidence import (
    SovereignEvidenceError,
    evidence_dir,
    load_hmac_key_from_env,
    resolve_lick_hmac_key,
    seal_phase,
    utcnow,
)


@dataclass
class RailSyncStatus:
    rail: str
    status: str  # SYNCED | DIVERGED | ERROR
    last_sync_at: str = field(default_factory=utcnow)
    canonical_sha256: str = ""
    lick_signature_hex: str = ""
    evidence_path: str = ""


@dataclass
class UETRSyncRecord:
    uetr: str
    status: str
    synced_at: str = field(default_factory=utcnow)
    canonical_sha256: str = ""
    lick_signature_hex: str = ""
    evidence_path: str = ""


@dataclass
class UVSyncRecord:
    uv_id: str
    state: str  # VISIBLE | DEPENDABLE | AVAILABLE | SPENDABLE
    synced_at: str = field(default_factory=utcnow)
    canonical_sha256: str = ""
    lick_signature_hex: str = ""
    evidence_path: str = ""


@dataclass
class KeepAliveHeartbeat:
    heartbeat_id: str
    tick: int
    emitted_at: str = field(default_factory=utcnow)
    canonical_sha256: str = ""
    lick_signature_hex: str = ""
    evidence_path: str = ""


class SyncRailsUETRUVOrchestrator:
    """Real LICK-anchored rails/UETR/UV sync orchestrator."""

    def __init__(
        self,
        hmac_key: Optional[Any] = None,
        env: Optional[Dict[str, str]] = None,
        evidence_root: Optional[Path] = None,
    ) -> None:
        self._env = dict(env if env is not None else os.environ)
        if isinstance(hmac_key, (bytes, bytearray)):
            if not hmac_key:
                raise SovereignEvidenceError(
                    "LICK HMAC key bytes are empty (fail-closed)."
                )
            self._hmac_key = bytes(hmac_key)
        elif hmac_key:
            self._hmac_key = resolve_lick_hmac_key(hmac_key)
        else:
            self._hmac_key = load_hmac_key_from_env(self._env)
        self._evidence_root = evidence_root or evidence_dir(self._env)
        self._rails: Dict[str, RailSyncStatus] = {}
        self._uetrs: Dict[str, UETRSyncRecord] = {}
        self._uvs: Dict[str, UVSyncRecord] = {}
        self._heartbeats: List[KeepAliveHeartbeat] = []
        self._tick = 0

    def _seal(self, slug: str, payload: Dict[str, Any]) -> Dict[str, Any]:
        return seal_phase(self._hmac_key, self._evidence_root, slug, payload)

    def sync_rail(self, rail: str, status: str = "SYNCED") -> RailSyncStatus:
        if not rail:
            raise SovereignEvidenceError("rail required (fail-closed).")
        payload = {"rail": rail, "status": status, "synced_at": utcnow()}
        seal = self._seal(f"rail-sync-{rail}", payload)
        rec = RailSyncStatus(
            rail=rail,
            status=status,
            canonical_sha256=seal["canonical_sha256"],
            lick_signature_hex=seal["lick_signature_hex"],
            evidence_path=seal["evidence_path"],
        )
        self._rails[rail] = rec
        return rec

    def sync_uetr(self, uetr: str, status: str = "TRACKED") -> UETRSyncRecord:
        if not uetr:
            raise SovereignEvidenceError("uetr required (fail-closed).")
        payload = {"uetr": uetr, "status": status, "synced_at": utcnow()}
        seal = self._seal(f"uetr-sync-{uetr}", payload)
        rec = UETRSyncRecord(
            uetr=uetr,
            status=status,
            canonical_sha256=seal["canonical_sha256"],
            lick_signature_hex=seal["lick_signature_hex"],
            evidence_path=seal["evidence_path"],
        )
        self._uetrs[uetr] = rec
        return rec

    def sync_uv(self, uv_id: str, state: str) -> UVSyncRecord:
        if not uv_id or state not in {
            "VISIBLE",
            "DEPENDABLE",
            "AVAILABLE",
            "SPENDABLE",
        }:
            raise SovereignEvidenceError(
                "uv sync requires valid id+state (fail-closed)."
            )
        payload = {"uv_id": uv_id, "state": state, "synced_at": utcnow()}
        seal = self._seal(f"uv-sync-{uv_id}", payload)
        rec = UVSyncRecord(
            uv_id=uv_id,
            state=state,
            canonical_sha256=seal["canonical_sha256"],
            lick_signature_hex=seal["lick_signature_hex"],
            evidence_path=seal["evidence_path"],
        )
        self._uvs[uv_id] = rec
        return rec

    def heartbeat(self) -> KeepAliveHeartbeat:
        self._tick += 1
        payload = {"tick": self._tick, "emitted_at": utcnow()}
        seal = self._seal(f"sync-heartbeat-{self._tick}", payload)
        hb = KeepAliveHeartbeat(
            heartbeat_id=f"HB-{uuid.uuid4().hex[:10].upper()}",
            tick=self._tick,
            canonical_sha256=seal["canonical_sha256"],
            lick_signature_hex=seal["lick_signature_hex"],
            evidence_path=seal["evidence_path"],
        )
        self._heartbeats.append(hb)
        return hb

    @property
    def rails(self) -> Dict[str, RailSyncStatus]:
        return dict(self._rails)

    @property
    def uetrs(self) -> Dict[str, UETRSyncRecord]:
        return dict(self._uetrs)

    @property
    def uvs(self) -> Dict[str, UVSyncRecord]:
        return dict(self._uvs)

    @property
    def heartbeats(self) -> List[KeepAliveHeartbeat]:
        return list(self._heartbeats)
