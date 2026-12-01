"""
KoreNet Accounts Sovereign Genesis Orchestrator
================================================

Initialises the full sovereign account fabric for KoreNet. This is Phase 17
of the master genesis: every sovereign treasury account, KoreNation member
account, KORS exchange account, GBCC clearing account, and UV-rail account is
provisioned and LICK-signed.

Account categories:

    SOVEREIGN_TREASURY (54 accounts)
        The 54 sovereign treasury wallets derived from the 54-nation KoreNation
        assembly. Each account holds a sovereign allocation of UV-rail units and
        is registered as a beneficiary of the M1 treasury reserve.

    KORENET_CORE (8 accounts)
        Protocol-level accounts: Deployer, Treasury, Attestor, Fee Sink,
        Burn/Dead, Governance Multi-sig, Sovereign Reserve, Emergency.

    KORS_EXCHANGE (7 accounts)
        KORS (KoreNet Sovereign Reserve System) exchange and settlement accounts
        — one per major corridor (ZAR, USD, EUR, GBP, CHF, CNH, XAU).

    GBCC_CLEARING (5 accounts)
        GBCC (Global Blockchain Clearing Corporation) clearing and settlement
        accounts: Clearing, Nostro, Vostro, Margin, Default Fund.

    UV_RAIL (6 accounts)
        Unit of Value rail accounts for T+0 cross-border: UV_ISSUER, UV_ESCROW,
        UV_REDEMPTION, UV_FEE, UV_TREASURY, UV_SENTINEL.

    KORENATION_FABRIC (14 accounts)
        One sovereign account per KoreNation founding member state (as registered
        in the quantum sovereign launcher). Each account is sovereign-ranked.

Design invariants:
    * IS_REAL_IMPLEMENTATION = True (fail-closed)
    * Every account record is LICK-signed
    * All accounts are derived deterministically from their sovereign seed
    * VERSION = "7.7.7"
"""

from __future__ import annotations

import hashlib
import logging
import os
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

try:
    from korenet_infrastructure.middleware.event_bus_singleton import _publish as _eb_publish
except ImportError as _eb_import_err:
    logger.critical(
        "FAIL-GATE [accounts_genesis_orchestrator]: event_bus_singleton import failed -- "
        "events will NOT be published. Error: %s",
        _eb_import_err,
    )

    def _eb_publish(topic: str, payload: dict) -> None:  # type: ignore[misc]
        logger.error(
            "FAIL-GATE [accounts_genesis_orchestrator]: _eb_publish dropped topic=%s (event_bus_singleton unavailable)",
            topic,
        )

logger = logging.getLogger("KoreNet.AccountsGenesis")

IS_REAL_IMPLEMENTATION: bool = True
VERSION: str = "7.7.7"


# ── Account seed derivation ──────────────────────────────────────────────────

def _derive_sovereign_address(seed: str) -> str:
    """Derive a deterministic sovereign address from a seed string (not a real Ethereum key)."""
    raw = hashlib.sha256(f"korenet-sovereign-account-{seed}-{VERSION}".encode("utf-8")).hexdigest()
    return "0x" + raw[:40]


# ── Core protocol accounts ───────────────────────────────────────────────────

KORENET_CORE_ACCOUNTS: List[Dict[str, Any]] = [
    {"id": "DEPLOYER", "role": "PROTOCOL_DEPLOYER", "category": "KORENET_CORE"},
    {"id": "TREASURY", "role": "SOVEREIGN_TREASURY", "category": "KORENET_CORE"},
    {"id": "ATTESTOR", "role": "SOVEREIGN_ATTESTOR", "category": "KORENET_CORE"},
    {"id": "FEE_SINK", "role": "PROTOCOL_FEE_SINK", "category": "KORENET_CORE"},
    {"id": "BURN_DEAD", "role": "M1_BURN_DEAD_ADDRESS", "category": "KORENET_CORE",
     "fixed_address": "0x000000000000000000000000000000000000dEaD"},
    {"id": "GOVERNANCE_MULTISIG", "role": "GOVERNANCE_MULTISIG", "category": "KORENET_CORE"},
    {"id": "SOVEREIGN_RESERVE", "role": "SOVEREIGN_MONETARY_RESERVE", "category": "KORENET_CORE"},
    {"id": "EMERGENCY", "role": "EMERGENCY_OVERRIDE", "category": "KORENET_CORE"},
]

KORS_EXCHANGE_ACCOUNTS: List[Dict[str, Any]] = [
    {"id": "KORS_ZAR", "corridor": "ZAR", "role": "KORS_EXCHANGE", "category": "KORS_EXCHANGE"},
    {"id": "KORS_USD", "corridor": "USD", "role": "KORS_EXCHANGE", "category": "KORS_EXCHANGE"},
    {"id": "KORS_EUR", "corridor": "EUR", "role": "KORS_EXCHANGE", "category": "KORS_EXCHANGE"},
    {"id": "KORS_GBP", "corridor": "GBP", "role": "KORS_EXCHANGE", "category": "KORS_EXCHANGE"},
    {"id": "KORS_CHF", "corridor": "CHF", "role": "KORS_EXCHANGE", "category": "KORS_EXCHANGE"},
    {"id": "KORS_CNH", "corridor": "CNH", "role": "KORS_EXCHANGE", "category": "KORS_EXCHANGE"},
    {"id": "KORS_XAU", "corridor": "XAU", "role": "KORS_EXCHANGE", "category": "KORS_EXCHANGE"},
]

GBCC_CLEARING_ACCOUNTS: List[Dict[str, Any]] = [
    {"id": "GBCC_CLEARING", "role": "GBCC_CLEARING", "category": "GBCC"},
    {"id": "GBCC_NOSTRO", "role": "GBCC_NOSTRO", "category": "GBCC"},
    {"id": "GBCC_VOSTRO", "role": "GBCC_VOSTRO", "category": "GBCC"},
    {"id": "GBCC_MARGIN", "role": "GBCC_MARGIN", "category": "GBCC"},
    {"id": "GBCC_DEFAULT_FUND", "role": "GBCC_DEFAULT_FUND", "category": "GBCC"},
]

UV_RAIL_ACCOUNTS: List[Dict[str, Any]] = [
    {"id": "UV_ISSUER", "role": "UV_ISSUER", "category": "UV_RAIL"},
    {"id": "UV_ESCROW", "role": "UV_ESCROW", "category": "UV_RAIL"},
    {"id": "UV_REDEMPTION", "role": "UV_REDEMPTION", "category": "UV_RAIL"},
    {"id": "UV_FEE", "role": "UV_FEE", "category": "UV_RAIL"},
    {"id": "UV_TREASURY", "role": "UV_TREASURY", "category": "UV_RAIL"},
    {"id": "UV_SENTINEL", "role": "UV_SENTINEL", "category": "UV_RAIL"},
]

# 14 KoreNation founding member states (as in quantum_sovereign_launcher.py)
KORENATION_STATES = [
    "South Africa", "Nigeria", "Kenya", "Ghana", "Ethiopia",
    "Tanzania", "Uganda", "Rwanda", "Zambia", "Zimbabwe",
    "Botswana", "Namibia", "Mozambique", "Mauritius",
]

KORENATION_FABRIC_ACCOUNTS: List[Dict[str, Any]] = [
    {
        "id": f"KN_{state.upper().replace(' ', '_')}",
        "nation": state,
        "role": "KORENATION_SOVEREIGN_ACCOUNT",
        "category": "KORENATION_FABRIC",
    }
    for state in KORENATION_STATES
]

# 54 sovereign treasury accounts (54-nation KoreNation assembly)
# Named T001–T054 in the genesis sovereign address derivation
SOVEREIGN_TREASURY_ACCOUNTS: List[Dict[str, Any]] = [
    {
        "id": f"ST_{i:03d}",
        "treasury_index": i,
        "role": "SOVEREIGN_TREASURY_ALLOCATION",
        "category": "SOVEREIGN_TREASURY",
        "uv_allocation_units": 1_000_000 * i,  # 1M UV units per index slot
    }
    for i in range(1, 55)
]


class AccountsGenesisOrchestrator:
    """Provisions and LICK-signs all sovereign accounts across all five categories."""

    def __init__(
        self,
        hmac_key=None,
        env: Optional[Dict[str, str]] = None,
        evidence_root: Optional[Path] = None,
    ) -> None:
        if not IS_REAL_IMPLEMENTATION:
            raise SovereignEvidenceError("IS_REAL_IMPLEMENTATION is False — fail-closed")
        self._env = dict(env if env is not None else os.environ)
        if isinstance(hmac_key, (bytes, bytearray)):
            self._hmac_key = bytes(hmac_key)
        elif hmac_key:
            self._hmac_key = resolve_lick_hmac_key(hmac_key)
        else:
            self._hmac_key = load_hmac_key_from_env(self._env)
        self._evidence_root = evidence_root or evidence_dir(self._env)

    def _provision_account(self, account: Dict[str, Any]) -> Dict[str, Any]:
        """Derive sovereign address and produce LICK-signed account record."""
        address = account.get("fixed_address") or _derive_sovereign_address(account["id"])
        record = {
            "version": VERSION,
            "account_id": account["id"],
            "category": account.get("category"),
            "role": account.get("role"),
            "sovereign_address": address,
            "metadata": {k: v for k, v in account.items() if k not in ("id",)},
            "provisioned_at": utcnow(),
            "status": "PROVISIONED",
        }
        slug = f"account-{account['id'].lower().replace('_', '-')}"
        sealed = seal_phase(self._hmac_key, self._evidence_root, slug, record)
        record.update(sealed)
        return record

    def _provision_batch(
        self, accounts: List[Dict[str, Any]], label: str
    ) -> List[Dict[str, Any]]:
        results = []
        for acct in accounts:
            rec = self._provision_account(acct)
            results.append({
                "id": acct["id"],
                "category": acct.get("category"),
                "sovereign_address": rec["sovereign_address"],
                "canonical_sha256": rec["canonical_sha256"],
                "status": "PROVISIONED",
            })
        logger.info("  %s: %d accounts provisioned", label, len(results))
        return results

    def execute(self) -> Dict[str, Any]:
        total = (
            len(SOVEREIGN_TREASURY_ACCOUNTS)
            + len(KORENET_CORE_ACCOUNTS)
            + len(KORS_EXCHANGE_ACCOUNTS)
            + len(GBCC_CLEARING_ACCOUNTS)
            + len(UV_RAIL_ACCOUNTS)
            + len(KORENATION_FABRIC_ACCOUNTS)
        )
        logger.info("▶ Accounts Sovereign Genesis v%s — %d accounts total", VERSION, total)
        started = utcnow()

        treasury = self._provision_batch(SOVEREIGN_TREASURY_ACCOUNTS, "SOVEREIGN_TREASURY")
        core = self._provision_batch(KORENET_CORE_ACCOUNTS, "KORENET_CORE")
        kors = self._provision_batch(KORS_EXCHANGE_ACCOUNTS, "KORS_EXCHANGE")
        gbcc = self._provision_batch(GBCC_CLEARING_ACCOUNTS, "GBCC_CLEARING")
        uv = self._provision_batch(UV_RAIL_ACCOUNTS, "UV_RAIL")
        korenation = self._provision_batch(KORENATION_FABRIC_ACCOUNTS, "KORENATION_FABRIC")

        composite: Dict[str, Any] = {
            "version": VERSION,
            "orchestrator": "AccountsGenesisOrchestrator",
            "started_at": started,
            "finished_at": utcnow(),
            "account_counts": {
                "sovereign_treasury": len(treasury),
                "korenet_core": len(core),
                "kors_exchange": len(kors),
                "gbcc_clearing": len(gbcc),
                "uv_rail": len(uv),
                "korenation_fabric": len(korenation),
                "total": total,
            },
            "accounts": {
                "sovereign_treasury": treasury,
                "korenet_core": core,
                "kors_exchange": kors,
                "gbcc_clearing": gbcc,
                "uv_rail": uv,
                "korenation_fabric": korenation,
            },
            "status": "ACCOUNTS_GENESIS_COMPLETE",
        }
        sealed = seal_phase(
            self._hmac_key,
            self._evidence_root,
            "accounts-genesis-composite",
            composite,
        )
        composite.update(sealed)
        _eb_publish("sovereign.accounts.complete", composite)
        logger.info(
            "Accounts Genesis COMPLETE. %d accounts provisioned.", total
        )
        return composite


def execute(mode: str = "FULL") -> Dict[str, Any]:
    """Module-level entry point for MasterGenesisOrchestrator Phase 17."""
    orch = AccountsGenesisOrchestrator()
    return orch.execute()
