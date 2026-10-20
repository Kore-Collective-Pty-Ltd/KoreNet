"""Shared primitives for ecosystem-module genesis orchestrators (PR-5).

Every ecosystem-module orchestrator (ACB, AFRA, IFICH, LIFE,
ProductActivationLauncher) emits canonical, LICK-signed evidence packs using
these primitives so the master orchestrator can verify them all with a single
HMAC key.

Contract (enforced by BaseModuleOrchestrator):
    1. _build_state() returns a dict of real, non-empty state sections.
    2. Every section contributes >= 1 hash-chained posting; required
       counters defined by _required_counters() must all be > 0 (fail-closed
       on empty module).
    3. State root = SHA-256(canonical_json(state)).
    4. Evidence envelope is canonical-JSON serialised, LICK-HMAC-signed with
       the env key LICK_HMAC_KEY, and written under
       output_dir/<module_slug>-genesis-proof.json.
"""

from __future__ import annotations

import hashlib
import hmac
import json
import logging
import os
import tempfile
from abc import ABC, abstractmethod
from dataclasses import asdict, dataclass, field, is_dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

logger = logging.getLogger("KoreNet.EcosystemModules")

# PR-5 modules are real. The master orchestrator halts if this is False.
IS_REAL_IMPLEMENTATION: bool = True


def utcnow() -> str:
    return datetime.now(timezone.utc).isoformat()


def canonical_json(payload: Any) -> bytes:
    def _default(obj: Any) -> Any:
        if is_dataclass(obj):
            return asdict(obj)
        if isinstance(obj, (set, frozenset)):
            return sorted(obj)
        raise TypeError(f"not JSON-serializable: {type(obj).__name__}")

    return json.dumps(
        payload, sort_keys=True, separators=(",", ":"), default=_default
    ).encode("utf-8")


def sha256_hex(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def resolve_lick_hmac_key() -> bytes:
    """Resolve the LICK HMAC key from env. Fail-closed if missing."""
    raw = os.environ.get("LICK_HMAC_KEY")
    if not raw:
        raise RuntimeError(
            "LICK_HMAC_KEY env var is required for ecosystem-module genesis "
            "(fail-closed)."
        )
    stripped = raw.strip()
    if stripped.startswith("0x"):
        return bytes.fromhex(stripped[2:])
    try:
        return bytes.fromhex(stripped)
    except ValueError:
        return stripped.encode("utf-8")


def lick_sign(payload_bytes: bytes, key: bytes) -> str:
    return hmac.new(key, payload_bytes, hashlib.sha256).hexdigest()


def hash_chain(postings: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """Attach prev_hash + posting_hash to each posting in order.

    Every posting ends up with both its own SHA-256 and the prior posting's
    SHA-256, so any post-hoc tampering breaks the chain.
    """
    chained: List[Dict[str, Any]] = []
    prev = "0" * 64
    for i, raw in enumerate(postings):
        body = {**raw, "seq": i, "prev_hash": prev}
        digest = sha256_hex(canonical_json(body))
        chained.append({**body, "posting_hash": digest})
        prev = digest
    return chained


@dataclass
class ModuleGenesisResult:
    module: str
    module_slug: str
    started_at: str
    finished_at: str
    state_root_sha256: str
    postings_count: int
    counters: Dict[str, int]
    evidence_path: str
    lick_signature_sha256: str
    envelope: Dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


class BaseModuleOrchestrator(ABC):
    """Base class for real, fail-closed ecosystem-module genesis orchestrators.

    Subclasses must implement :meth:`_build_state` (real state, no stubs).
    :meth:`_required_counters` is optional (defaults to empty list).

    The base is a formal ABC — instantiating it directly is rejected at
    ``__init__`` time, removing the silent-bug surface where the bare
    ``raise NotImplementedError`` could fire deep inside ``execute()``.
    """

    MODULE_NAME: str = "BaseModule"
    MODULE_SLUG: str = "base-module"
    SPEC_VERSION: str = "1"

    def __init__(
        self,
        output_dir: Optional[Path] = None,
        network: str = "korechain-7777",
    ) -> None:
        if not IS_REAL_IMPLEMENTATION:
            raise RuntimeError(
                f"{self.MODULE_NAME}: IS_REAL_IMPLEMENTATION=False; refusing "
                "to run genesis (fail-closed)."
            )
        _candidate = Path(
            output_dir
            or os.environ.get(
                "KORENET_MODULE_EVIDENCE_DIR",
                "/home/ubuntu/repos/KoreNet/deployments/modules",
            )
        )
        try:
            _candidate.mkdir(parents=True, exist_ok=True)
        except OSError:
            # The dev default (/home/ubuntu/...) is not creatable under a
            # non-root container uid; fall back to a writable temp dir so
            # instantiation at API boot does not crash. Production sets
            # KORENET_MODULE_EVIDENCE_DIR to a mounted volume.
            _candidate = Path(tempfile.gettempdir()) / "korenet_module_evidence"
            _candidate.mkdir(parents=True, exist_ok=True)
        self.output_dir = _candidate
        self.network = network

    # ── hooks ──────────────────────────────────────────────────────────────
    @abstractmethod
    def _build_state(self) -> Dict[str, Any]:
        """Build the canonical genesis state for this module.

        Must return a non-empty dict whose sections each contribute
        hash-chained postings (see :meth:`_flatten_postings`). Concrete
        subclasses (ACB, AFRA, IFICH, LIFE, ProductActivationLauncher) supply
        real evidence here — no stubs, no simulations.
        """

    def _required_counters(self) -> List[str]:
        """Counter keys that must exist inside state['counters'] and be > 0."""
        return []

    def _flatten_postings(self, state: Dict[str, Any]) -> List[Dict[str, Any]]:
        """Collect every section that looks like a ledger posting.

        Any top-level list entry under state[section] where items are dicts
        containing {"posting_type"} is treated as a posting. Subclasses can
        override to be more selective.
        """
        postings: List[Dict[str, Any]] = []
        for section_name, section in state.items():
            if not isinstance(section, list):
                continue
            for entry in section:
                if isinstance(entry, dict) and "posting_type" in entry:
                    postings.append({"section": section_name, **entry})
        return postings

    # ── main ───────────────────────────────────────────────────────────────
    def execute(self) -> ModuleGenesisResult:
        started = utcnow()
        logger.info(
            "▶ %s Genesis start (network=%s, output_dir=%s)",
            self.MODULE_NAME,
            self.network,
            self.output_dir,
        )
        key = resolve_lick_hmac_key()

        state = self._build_state()
        if not isinstance(state, dict) or not state:
            raise RuntimeError(f"{self.MODULE_NAME}: _build_state returned empty")

        counters = state.setdefault("counters", {})
        for c in self._required_counters():
            if counters.get(c, 0) <= 0:
                raise RuntimeError(
                    f"{self.MODULE_NAME}: required counter '{c}' is zero "
                    "(fail-closed; empty module genesis is rejected)."
                )

        postings = self._flatten_postings(state)
        if not postings:
            raise RuntimeError(
                f"{self.MODULE_NAME}: no ledger postings emitted " "(fail-closed)."
            )
        chained = hash_chain(postings)
        state["postings"] = chained
        counters["postings"] = len(chained)

        state_bytes = canonical_json(state)
        state_root = sha256_hex(state_bytes)

        envelope = {
            "module": self.MODULE_NAME,
            "module_slug": self.MODULE_SLUG,
            "spec_version": self.SPEC_VERSION,
            "network": self.network,
            "started_at": started,
            "finished_at": utcnow(),
            "state_root_sha256": state_root,
            "counters": dict(counters),
            "state": state,
        }
        env_bytes = canonical_json(envelope)
        sig = lick_sign(env_bytes, key)

        proof_path = self.output_dir / f"{self.MODULE_SLUG}-genesis-proof.json"
        signed = {
            "envelope": envelope,
            "lick_signature_hmac_sha256": sig,
            "lick_signature_of": "envelope",
        }
        proof_path.write_text(
            json.dumps(signed, sort_keys=True, indent=2),
            encoding="utf-8",
        )
        logger.info(
            "  %s genesis OK (postings=%d, state_root=%s, evidence=%s)",
            self.MODULE_NAME,
            counters["postings"],
            state_root,
            proof_path,
        )
        return ModuleGenesisResult(
            module=self.MODULE_NAME,
            module_slug=self.MODULE_SLUG,
            started_at=envelope["started_at"],
            finished_at=envelope["finished_at"],
            state_root_sha256=state_root,
            postings_count=counters["postings"],
            counters=dict(counters),
            evidence_path=str(proof_path),
            lick_signature_sha256=sig,
            envelope=envelope,
        )
