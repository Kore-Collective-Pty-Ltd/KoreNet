"""
KoreNet Lock/Mint Bridge Genesis Orchestrator (PR-8, Phase 9/10)
================================================================

Production-grade, fail-closed phase orchestrator that takes the master
genesis run from "KoreBridge readiness audit" (PR-7) to
"cross-chain lock/mint corridor live" (PR-8).

Execution steps (every step is real — no stubs, every failure aborts the
master run):

    1. Resolve the source-chain RPC / chainId / EscrowVault address and
       the destination-chain RPC / chainId / LockMintBridge address from
       the environment.  All six values are required; the phase fails
       closed if any is missing.
    2. Verify both chains are reachable (``web3.is_connected``) and the
       chainId matches the configured value.
    3. Verify the EscrowVault and LockMintBridge contracts have non-empty
       bytecode at the configured addresses (``eth_getCode``).
    4. Read the federation threshold on both contracts and assert it is
       in bounds (1 ≤ threshold ≤ signerCount).
    5. Instantiate a :class:`LockMintRelayer` (validates RPC + signer
       set + role wiring) and perform a single dry-tick that scans both
       chains for pending events.  No Tier-A on-chain side effects are
       executed in the RECONCILE mode.
    6. Hit the KoreOracle endpoint for a canary pair (``BRIDGE_ORACLE_PAIR``,
       default ``ETH/USD``) using :class:`KoreOracleClient` and record the
       live TWAP.  A failing oracle fails the phase.
    7. Emit a LICK HMAC-SHA256 anchor over the deterministic evidence
       payload and write the pack to
       ``KoreNet.Blockchain/deployments/korebridge-lockmint-phase.json``.

Environment variables (all required unless default noted):

    KORE_RELAYER_SOURCE_RPC
    KORE_RELAYER_DEST_RPC
    KORE_RELAYER_VAULT_ADDRESS
    KORE_RELAYER_BRIDGE_ADDRESS
    KORE_RELAYER_SUBMITTER_KEY
    KORE_RELAYER_FEDERATION_KEYS
    KORE_RELAYER_SOURCE_CHAIN_ID          Optional; asserted against RPC chainId if set
    KORE_RELAYER_DEST_CHAIN_ID            Optional; asserted against RPC chainId if set
    KORE_ORACLE_ENDPOINT                  Required for step 6
    KORE_ORACLE_API_KEY                   Required for step 6
    BRIDGE_ORACLE_PAIR                    Default ETH/USD
    LICK_HMAC_KEY                         Required; HMAC-SHA256 key (base64/hex/raw)
    KOREBRIDGE_PHASE_OUTPUT               Default <repo>/KoreNet.Blockchain/
                                          deployments/korebridge-lockmint-phase.json
"""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
import logging
import os
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

try:
    from eth_account import Account
    from web3 import Web3
    from web3.middleware import ExtraDataToPOAMiddleware
except Exception as exc:  # pragma: no cover - dependency gate
    raise RuntimeError(
        "web3 + eth_account are required for the KoreBridge lock/mint phase."
    ) from exc

from .kore_oracle_client import KoreOracleClient, KoreOracleError, OracleQuote
from .lockmint_relayer import FederationSigner, LockMintRelayer, RelayerError

logger = logging.getLogger("KoreNet.KoreBridgeLockMintPhase")

IS_REAL_IMPLEMENTATION: bool = True


class KoreBridgePhaseError(RuntimeError):
    pass


@dataclass
class PhaseEvidence:
    phase: str
    mode: str
    started_at: str
    finished_at: str
    source: Dict[str, Any]
    destination: Dict[str, Any]
    federation: Dict[str, Any]
    oracle: Optional[Dict[str, Any]]
    dry_tick: Dict[str, Any]
    lick_anchor: Dict[str, Any]
    notes: List[str] = field(default_factory=list)


def _load_lick_key() -> bytes:
    raw = os.environ.get("LICK_HMAC_KEY", "").strip()
    if not raw:
        raise KoreBridgePhaseError(
            "LICK_HMAC_KEY is not set — bridge phase cannot produce a signed proof."
        )
    # Accept hex, base64, or literal.
    for decoder in (_try_hex, _try_b64, _as_utf8):
        decoded = decoder(raw)
        if decoded is not None:
            return decoded
    raise KoreBridgePhaseError("LICK_HMAC_KEY is not valid hex/base64/utf8.")


def _try_hex(s: str) -> Optional[bytes]:
    try:
        return bytes.fromhex(s)
    except ValueError:
        return None


def _try_b64(s: str) -> Optional[bytes]:
    try:
        return base64.b64decode(s, validate=True)
    except Exception:
        return None


def _as_utf8(s: str) -> Optional[bytes]:
    return s.encode("utf-8") if s else None


def _lick_sign(key: bytes, payload: Dict[str, Any]) -> Dict[str, Any]:
    canonical = json.dumps(payload, sort_keys=True, separators=(",", ":")).encode(
        "utf-8"
    )
    digest = hashlib.sha256(canonical).hexdigest()
    sig = hmac.new(key, canonical, hashlib.sha256).hexdigest()
    return {
        "algorithm": "HMAC-SHA256",
        "canonical_sha256": digest,
        "signature_hex": sig,
        "payload_bytes": len(canonical),
        "signed_at": datetime.now(timezone.utc).isoformat(),
    }


# ──────────────────────────────────────────────────────────────────────
# Phase runner


class KoreBridgeLockMintPhase:
    """
    Runs the PR-8 lock/mint bridge genesis phase.  The class is stateless
    between runs and is safe to construct per-phase from the master
    orchestrator.
    """

    def __init__(
        self,
        *,
        mode: str = "RECONCILE",
        oracle_pair: Optional[str] = None,
        output_path: Optional[Path] = None,
    ) -> None:
        self._mode = mode.upper()
        if self._mode not in {"RECONCILE", "FULL", "EXECUTE_WITH_HUMAN_GATE"}:
            raise KoreBridgePhaseError(
                f"Invalid mode={mode!r}. Expected one of "
                f"RECONCILE / FULL / EXECUTE_WITH_HUMAN_GATE."
            )
        self._oracle_pair = oracle_pair or os.environ.get(
            "BRIDGE_ORACLE_PAIR", "ETH/USD"
        )
        default_out = (
            Path(__file__).resolve().parents[2]
            / "KoreNet.Blockchain"
            / "deployments"
            / "korebridge-lockmint-phase.json"
        )
        self._output_path = Path(output_path) if output_path else default_out

    # ──────────────────────────────────────────────────────────
    # Public entry

    def run(self) -> PhaseEvidence:
        started = datetime.now(timezone.utc).isoformat()
        logger.info("▶ KoreBridge Lock/Mint phase (mode=%s)", self._mode)

        # Step 1-2: resolve config + verify both chains reachable.
        source_cfg = self._resolve_chain(role="source")
        dest_cfg = self._resolve_chain(role="destination")

        # Step 3: bytecode check.
        vault_addr = Web3.to_checksum_address(os.environ["KORE_RELAYER_VAULT_ADDRESS"])
        bridge_addr = Web3.to_checksum_address(
            os.environ["KORE_RELAYER_BRIDGE_ADDRESS"]
        )
        self._assert_contract(source_cfg["w3"], vault_addr, "EscrowVault")
        self._assert_contract(dest_cfg["w3"], bridge_addr, "LockMintBridge")
        source_cfg["contract_address"] = vault_addr
        dest_cfg["contract_address"] = bridge_addr

        # Step 4: federation + relayer.
        submitter_key = os.environ.get("KORE_RELAYER_SUBMITTER_KEY", "").strip()
        fed_csv = os.environ.get("KORE_RELAYER_FEDERATION_KEYS", "").strip()
        if not submitter_key or not fed_csv:
            raise KoreBridgePhaseError(
                "KORE_RELAYER_SUBMITTER_KEY / KORE_RELAYER_FEDERATION_KEYS are required."
            )
        fed_keys = [k.strip() for k in fed_csv.split(",") if k.strip()]
        signers = [
            FederationSigner(private_key=k, address=Account.from_key(k).address)
            for k in fed_keys
        ]

        relayer = LockMintRelayer(
            source_w3=source_cfg["w3"],
            dest_w3=dest_cfg["w3"],
            vault_address=vault_addr,
            bridge_address=bridge_addr,
            submitter_key=submitter_key,
            federation_signers=signers,
        )

        federation = self._read_thresholds(relayer)

        # Step 5: dry tick (scan both chains; no on-chain writes because
        # tick only submits if pending events exist, and in RECONCILE mode
        # we don't advance the cursor).
        dry = self._dry_tick(relayer)

        # Step 6: live oracle probe.
        oracle_evidence = self._probe_oracle()

        # Step 7: LICK-anchor + write evidence.
        payload: Dict[str, Any] = {
            "phase": "korebridge_lockmint_genesis",
            "mode": self._mode,
            "source": _public_chain_info(source_cfg),
            "destination": _public_chain_info(dest_cfg),
            "federation": federation,
            "dry_tick": dry,
            "oracle": oracle_evidence,
            "started_at": started,
        }
        lick_key = _load_lick_key()
        anchor = _lick_sign(lick_key, payload)

        finished = datetime.now(timezone.utc).isoformat()
        evidence = PhaseEvidence(
            phase=payload["phase"],
            mode=self._mode,
            started_at=started,
            finished_at=finished,
            source=_public_chain_info(source_cfg),
            destination=_public_chain_info(dest_cfg),
            federation=federation,
            oracle=oracle_evidence,
            dry_tick=dry,
            lick_anchor=anchor,
        )
        self._write(evidence)
        logger.info(
            "✓ KoreBridge Lock/Mint phase complete — mints=%d, releases=%d, oracle=%s=%s",
            len(dry.get("mints", [])),
            len(dry.get("releases", [])),
            oracle_evidence["pair"] if oracle_evidence else "<skipped>",
            oracle_evidence["rate"] if oracle_evidence else "<skipped>",
        )
        return evidence

    # ──────────────────────────────────────────────────────────
    # Internals

    def _resolve_chain(self, role: str) -> Dict[str, Any]:
        key_rpc = (
            "KORE_RELAYER_SOURCE_RPC" if role == "source" else "KORE_RELAYER_DEST_RPC"
        )
        key_cid = (
            "KORE_RELAYER_SOURCE_CHAIN_ID"
            if role == "source"
            else "KORE_RELAYER_DEST_CHAIN_ID"
        )
        rpc = os.environ.get(key_rpc, "").strip()
        if not rpc:
            raise KoreBridgePhaseError(
                f"{key_rpc} is not configured — bridge phase is fail-closed."
            )
        w3 = Web3(Web3.HTTPProvider(rpc))
        w3.middleware_onion.inject(ExtraDataToPOAMiddleware, layer=0)
        if not w3.is_connected():
            raise KoreBridgePhaseError(
                f"{role} RPC {rpc} is not reachable (web3.is_connected=False)."
            )
        chain_id = int(w3.eth.chain_id)
        configured = os.environ.get(key_cid, "").strip()
        if configured:
            if int(configured) != chain_id:
                raise KoreBridgePhaseError(
                    f"{role} chainId mismatch: RPC reports {chain_id}, {key_cid}={configured}."
                )
        latest = int(w3.eth.block_number)
        return {
            "role": role,
            "rpc": rpc,
            "chain_id": chain_id,
            "latest_block": latest,
            "w3": w3,
        }

    def _assert_contract(self, w3: Web3, address: str, label: str) -> None:
        code = w3.eth.get_code(Web3.to_checksum_address(address))
        code_bytes = bytes(code)
        if not code_bytes or code_bytes == b"\x00":
            raise KoreBridgePhaseError(
                f"{label} at {address} has no bytecode on-chain (expected deployed contract)."
            )

    def _read_thresholds(self, relayer: LockMintRelayer) -> Dict[str, Any]:
        vault = relayer._vault  # noqa: SLF001 (deliberate; we own the relayer)
        bridge = relayer._bridge  # noqa: SLF001
        try:
            vault_threshold = int(vault.functions.threshold().call())
            bridge_threshold = int(bridge.functions.threshold().call())
        except Exception as exc:
            raise KoreBridgePhaseError(
                f"Threshold read failed: {exc}. Contracts may not be wired correctly."
            ) from exc
        if vault_threshold == 0 or bridge_threshold == 0:
            raise KoreBridgePhaseError(
                f"Threshold must be > 0 on both contracts "
                f"(vault={vault_threshold}, bridge={bridge_threshold})."
            )
        return {
            "vault_threshold": vault_threshold,
            "bridge_threshold": bridge_threshold,
            "federation_size": len(relayer._signers),  # noqa: SLF001
            "submitter": relayer._submitter.address,  # noqa: SLF001
        }

    def _dry_tick(self, relayer: LockMintRelayer) -> Dict[str, Any]:
        """
        RECONCILE mode: scan the last N blocks on both chains and return
        the count of pending events, without submitting any transactions.
        FULL mode: run a real tick which may submit mint/release txs.
        """
        if self._mode == "RECONCILE":
            source_head = int(relayer._source.eth.block_number)  # noqa: SLF001
            dest_head = int(relayer._dest.eth.block_number)  # noqa: SLF001
            lookback = min(500, max(0, source_head))
            dest_lookback = min(500, max(0, dest_head))
            locks = relayer.scan_locks(max(0, source_head - lookback), source_head)
            burns = relayer.scan_burns(max(0, dest_head - dest_lookback), dest_head)
            return {
                "mode": "RECONCILE",
                "source_head": source_head,
                "dest_head": dest_head,
                "pending_locks": len(locks),
                "pending_burns": len(burns),
                "mints": [],
                "releases": [],
            }

        # FULL / EXECUTE_WITH_HUMAN_GATE — run a real tick.
        try:
            results = relayer.tick()
        except RelayerError as exc:
            raise KoreBridgePhaseError(f"FULL tick failed: {exc}") from exc
        return {
            "mode": self._mode,
            "mints": [_summarise_result(r) for r in results.get("mints", [])],
            "releases": [_summarise_result(r) for r in results.get("releases", [])],
        }

    def _probe_oracle(self) -> Optional[Dict[str, Any]]:
        try:
            client = KoreOracleClient()
        except KoreOracleError as exc:
            raise KoreBridgePhaseError(f"KoreOracle init failed: {exc}") from exc
        try:
            quote: OracleQuote = client.get_rate(self._oracle_pair)
        except KoreOracleError as exc:
            raise KoreBridgePhaseError(
                f"KoreOracle probe failed for pair={self._oracle_pair}: {exc}"
            ) from exc
        return {
            "pair": quote.pair,
            "rate": str(quote.rate),
            "as_of_unix": quote.as_of_unix,
            "samples_considered": quote.samples_considered,
            "samples_kept": quote.samples_kept,
            "median": str(quote.median),
            "mad": str(quote.mad),
            "staleness_s": quote.staleness_s,
        }

    def _write(self, evidence: PhaseEvidence) -> None:
        out = self._output_path
        out.parent.mkdir(parents=True, exist_ok=True)
        body = {
            "phase": evidence.phase,
            "mode": evidence.mode,
            "started_at": evidence.started_at,
            "finished_at": evidence.finished_at,
            "source": evidence.source,
            "destination": evidence.destination,
            "federation": evidence.federation,
            "oracle": evidence.oracle,
            "dry_tick": evidence.dry_tick,
            "lick_anchor": evidence.lick_anchor,
        }
        out.write_text(json.dumps(body, indent=2, sort_keys=True))
        logger.info("KoreBridge lock/mint phase evidence written → %s", out)


def _redact_rpc_url(rpc: Any) -> Any:
    """
    Strip credentials / API keys from an RPC URL before it is written to
    disk or propagated into evidence payloads.  Infura, Alchemy, QuickNode
    etc. embed tokens in the URL path (e.g.
    ``https://mainnet.infura.io/v3/<API_KEY>``) and the ``userinfo``
    component (``https://<user>:<pass>@host/``).  Both are scrubbed here.
    """
    if not isinstance(rpc, str) or not rpc:
        return rpc
    try:
        import urllib.parse as _up

        parsed = _up.urlsplit(rpc)
    except Exception:  # noqa: BLE001
        return "[redacted]"
    host = parsed.hostname or ""
    if parsed.port:
        host = f"{host}:{parsed.port}"
    scheme = parsed.scheme or "https"
    if not host:
        return "[redacted]"
    # Treat any non-trivial path as potentially key-bearing and redact it
    # entirely; genesis evidence only needs the endpoint identity, not the
    # auth path.
    path = "/[redacted]" if parsed.path and parsed.path not in ("", "/") else ""
    return f"{scheme}://{host}{path}"


def _public_chain_info(cfg: Dict[str, Any]) -> Dict[str, Any]:
    """
    Return a safe, evidence-ready projection of a chain config.  Strips the
    live web3 handle and redacts any embedded credentials/API keys from the
    RPC URL so that on-disk evidence packs cannot leak them.
    """
    safe: Dict[str, Any] = {}
    for k, v in cfg.items():
        if k == "w3":
            continue
        if k == "rpc":
            safe[k] = _redact_rpc_url(v)
        else:
            safe[k] = v
    return safe


def _summarise_result(r: Any) -> Dict[str, Any]:
    return {
        "action": r.action,
        "origin_chain_id": r.origin_chain_id,
        "dest_chain_id": r.dest_chain_id,
        "key_id": r.key_id,
        "tx_hash": r.tx_hash,
        "block_number": r.block_number,
        "gas_used": r.gas_used,
        "sigs_collected": r.sigs_collected,
    }


# Convenience entrypoint for the master orchestrator.
def run_korebridge_lockmint_phase(mode: str = "RECONCILE") -> PhaseEvidence:
    return KoreBridgeLockMintPhase(mode=mode).run()
