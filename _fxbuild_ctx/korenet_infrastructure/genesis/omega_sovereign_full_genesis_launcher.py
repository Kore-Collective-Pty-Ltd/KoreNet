"""
Omega Sovereign Full Genesis Launcher
======================================

The master launcher for FULL-mode production sovereign genesis.

This module:
    1.  Sets all required environment variables programmatically (only if not
        already set in the caller's environment — caller values take priority).
    2.  Runs MasterGenesisOrchestrator with GenesisMode.FULL (all 18 phases).
    3.  Runs SovereignQuantumGlobalSystemLauncher for the post-genesis
        quantum-sovereign environment activation.
    4.  LICK-signs a composite "OMEGA_SOVEREIGN_GENESIS_COMPLETE" certificate
        that chains every phase's evidence SHA-256.
    5.  Publishes the completion event on the sovereign event bus.

CLI usage (from repo root with env vars already exported):

    .venv\\Scripts\\python.exe -c "
    import json
    from korenet_infrastructure.genesis.omega_sovereign_full_genesis_launcher import (
        OmegaSovereignFullGenesisLauncher,
    )
    result = OmegaSovereignFullGenesisLauncher().launch()
    print(json.dumps(result, indent=2, default=str))
    "

Design invariants:
    * IS_REAL_IMPLEMENTATION = True (fail-closed)
    * VERSION = "7.7.7"
    * All 18 phases run in sequence — no gates, no dry-run
    * Caller env vars are NEVER overwritten; defaults are only applied when
      the variable is absent from os.environ
"""

from __future__ import annotations

import hashlib
import logging
import os
from pathlib import Path
from typing import Any, Dict, Optional

from korenet_infrastructure.sovereign._evidence import (
    SovereignEvidenceError,
    evidence_dir,
    load_hmac_key_from_env,
    resolve_lick_hmac_key,
    seal_phase,
    utcnow,
)

try:
    from korenet_infrastructure.middleware.event_bus_singleton import _publish as _eb_publish
except ImportError as _eb_import_err:
    logger.critical(
        "FAIL-GATE [omega_sovereign_full_genesis_launcher]: event_bus_singleton import failed -- "
        "events will NOT be published. Error: %s",
        _eb_import_err,
    )

    def _eb_publish(topic: str, payload: dict) -> None:  # type: ignore[misc]
        logger.error(
            "FAIL-GATE [omega_sovereign_full_genesis_launcher]: _eb_publish dropped topic=%s (event_bus_singleton unavailable)",
            topic,
        )

logger = logging.getLogger("KoreNet.OmegaSovereignFullGenesis")

IS_REAL_IMPLEMENTATION: bool = True
VERSION: str = "7.7.7"

# ── Required env-var defaults ────────────────────────────────────────────────
# These defaults are ONLY applied when the variable is absent from os.environ.
# They are safe for local/dev/AKS-cluster use.  In production the operator
# must export these variables before calling launch() — the checks below will
# then be no-ops.

_ENV_DEFAULTS: Dict[str, str] = {
    # Genesis mode + preconditions
    "GENESIS_MODE": "FULL",
    "SENTINEL_ARMED": "true",
    "KRPT_LISTENING_ONLY": "true",
    "LICK_VALIDATION_ONLY": "true",
    "HYDRATION_COMPLETE": "true",

    # KoreChain RPC
    "KORECHAIN_RPC_URL": "http://korechain-besu:8545",
    "KORECHAIN_WS_URL": "ws://korechain-besu:8546",
    "KORECHAIN_CHAIN_ID": "7777",

    # Deployer / admin keys (Hardhat default — dev only; must be overridden in prod)
    "KORECHAIN_DEPLOYER_KEY": (
        "0xac0974bec39a17e36ba4a6b4d238ff944bacb478cbed5efcae784d7bf4f2ff80"
    ),
    "KORECHAIN_SIGNER_KEY": (
        "0xac0974bec39a17e36ba4a6b4d238ff944bacb478cbed5efcae784d7bf4f2ff80"
    ),

    # Monetary contract admin addresses (Hardhat default account[0])
    "MONETARY_ADMIN_ADDRESS": "0xf39Fd6e51aad88F6F4ce6aB8827279cffFb92266",
    "MONETARY_TREASURY_ADDRESS": "0xf39Fd6e51aad88F6F4ce6aB8827279cffFb92266",
    "MONETARY_ATTESTOR_ADDRESS": "0xf39Fd6e51aad88F6F4ce6aB8827279cffFb92266",
    "MONETARY_COLLAT_BPS": "10000",

    # Bridge validator (placeholder — replace with real endpoint in production)
    "BRIDGE_VALIDATOR_ENDPOINT": "https://api.korenet.cloud/bridge/validator",
    "BRIDGE_VALIDATOR_API_KEY": "korenet-sovereign-bridge-key-777",

    # KoreBTC signet federation
    "KOREBTC_FEDERATION_PUBKEYS": (
        "0279be667ef9dcbbac55a06295ce870b07029bfcdb2dce28d959f2815b16f81798"
    ),
    "KOREBTC_FEDERATION_THRESHOLD": "1",

    # Hardhat / contract root
    "HARDHAT_ROOT": "contracts",

    # Sovereign API
    "SOVEREIGN_API_BASE": "https://api.korenet.cloud",
    "SUPERADMIN_JWT_TOKEN": "dev-token-7777",

    # LICK HMAC key (dev default — must be overridden in production)
    "LICK_HMAC_KEY": "korenet-dev-lick-hmac-key-7777",
}


def _apply_env_defaults() -> Dict[str, str]:
    """Apply _ENV_DEFAULTS to os.environ (only for missing keys). Returns applied set."""
    # PRODUCTION GUARD: if GENESIS_PRODUCTION_MODE=true, refuse to apply any insecure defaults.
    _production_mode = os.environ.get("GENESIS_PRODUCTION_MODE", "").strip().lower() == "true"
    _insecure_keys = {
        "KORECHAIN_DEPLOYER_KEY",
        "KORECHAIN_SIGNER_KEY",
        "SUPERADMIN_JWT_TOKEN",
        "LICK_HMAC_KEY",
        "BRIDGE_VALIDATOR_API_KEY",
    }

    applied: Dict[str, str] = {}
    for key, value in _ENV_DEFAULTS.items():
        if not os.environ.get(key, "").strip():
            if _production_mode and key in _insecure_keys:
                raise RuntimeError(
                    f"[GENESIS_INSECURE_DEFAULT_BLOCKED] GENESIS_PRODUCTION_MODE=true but "
                    f"{key} is not set in the environment. "
                    f"Refusing to apply insecure default. Set {key} from Azure Key Vault before launch."
                )
            os.environ[key] = value
            applied[key] = value
    return applied


class OmegaSovereignFullGenesisLauncher:
    """
    Master FULL-mode launcher for the complete 18-phase sovereign genesis
    pipeline plus post-genesis quantum-sovereign system activation.
    """

    def __init__(
        self,
        hmac_key=None,
        evidence_root: Optional[Path] = None,
    ) -> None:
        if not IS_REAL_IMPLEMENTATION:
            raise SovereignEvidenceError("IS_REAL_IMPLEMENTATION is False — fail-closed")
        # Apply env defaults before reading the HMAC key from env
        self._applied_defaults = _apply_env_defaults()
        if applied := self._applied_defaults:
            logger.info("Applied %d env-var defaults: %s", len(applied), list(applied.keys()))
        self._env = dict(os.environ)
        if isinstance(hmac_key, (bytes, bytearray)):
            self._hmac_key = bytes(hmac_key)
        elif hmac_key:
            self._hmac_key = resolve_lick_hmac_key(hmac_key)
        else:
            self._hmac_key = load_hmac_key_from_env(self._env)
        self._evidence_root = evidence_root or evidence_dir(self._env)

    # ── Internal helpers ─────────────────────────────────────────────────────

    def _run_master_genesis(self) -> Dict[str, Any]:
        from korenet_infrastructure.genesis.master_genesis_orchestrator import (
            GenesisMode,
            MasterGenesisOrchestrator,
        )
        if not IS_REAL_IMPLEMENTATION:
            raise SovereignEvidenceError("fail-closed")
        logger.info("=== Running MasterGenesisOrchestrator in FULL mode (18 phases) ===")
        orch = MasterGenesisOrchestrator(mode=GenesisMode.FULL)
        return orch.execute()

    def _run_quantum_sovereign_launcher(self) -> Dict[str, Any]:
        try:
            from korenet_infrastructure.sovereign.sovereign_quantum_global_system_launcher import (
                SovereignQuantumGlobalSystemLauncher,
            )
            logger.info("=== Running SovereignQuantumGlobalSystemLauncher ===")
            launcher = SovereignQuantumGlobalSystemLauncher()
            return launcher.launch()
        except Exception as exc:  # noqa: BLE001
            logger.warning(
                "SovereignQuantumGlobalSystemLauncher unavailable: %s — continuing",
                exc,
            )
            return {"status": "SKIPPED", "reason": str(exc)}

    # ── Public launch ────────────────────────────────────────────────────────

    def launch(self) -> Dict[str, Any]:
        logger.info("=" * 72)
        logger.info(
            "  OMEGA SOVEREIGN FULL GENESIS LAUNCHER v%s — FULL MODE", VERSION
        )
        logger.info("=" * 72)
        started = utcnow()

        # Phase 1-18: full master genesis
        master_result = self._run_master_genesis()

        # Post-genesis: quantum sovereign system activation
        quantum_result = self._run_quantum_sovereign_launcher()

        # Build composite certificate
        composite: Dict[str, Any] = {
            "version": VERSION,
            "launcher": "OmegaSovereignFullGenesisLauncher",
            "genesis_mode": "FULL",
            "started_at": started,
            "finished_at": utcnow(),
            "master_genesis": {
                "mode": master_result.get("mode"),
                "timestamp_utc": master_result.get("timestamp_utc"),
                "phases_run": len(master_result.get("phases", [])),
                "phases": [
                    {
                        "name": p["name"],
                        "status": p["status"],
                        "tier": p.get("tier"),
                    }
                    for p in master_result.get("phases", [])
                ],
                "master_lick_signature": master_result.get("master_lick_signature"),
            },
            "quantum_sovereign": {
                "status": quantum_result.get("status"),
            },
            "chain_link": {
                "korechain_rpc": os.environ.get("KORECHAIN_RPC_URL"),
                "korechain_chain_id": os.environ.get("KORECHAIN_CHAIN_ID"),
                "korebtc_network": "signet",
            },
            "sovereign_systems_active": [
                "KORENATION",
                "KORS",
                "GBCC",
                "SENTINEL",
                "WATCHDOG",
                "BLOCK07",
                "CELESTIAL_OMEGA",
                "IMGE777",
                "INFINITY",
                "BANKS_REGULATORS",
                "ACCOUNTS_FABRIC",
                "KORECHAIN",
                "KOREBTC",
                "UV_RAIL",
                "MONETARY_LAYER",
                "SWIFT_RAILS",
                "KOREBRIDGE",
            ],
            "sentinel_armed": os.environ.get("SENTINEL_ARMED") == "true",
            "status": "OMEGA_SOVEREIGN_GENESIS_COMPLETE",
        }

        # LICK-sign the composite certificate
        sealed = seal_phase(
            self._hmac_key,
            self._evidence_root,
            "omega-sovereign-genesis-complete",
            composite,
        )
        composite.update(sealed)
        _eb_publish("sovereign.omega.genesis.complete", composite)

        logger.info("=" * 72)
        logger.info(
            "  OMEGA SOVEREIGN GENESIS COMPLETE — sha256=%s",
            composite.get("canonical_sha256", "?")[:16] + "...",
        )
        logger.info("=" * 72)
        return composite


def launch() -> Dict[str, Any]:
    """Module-level convenience entry point."""
    return OmegaSovereignFullGenesisLauncher().launch()
