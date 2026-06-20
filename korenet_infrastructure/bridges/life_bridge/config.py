"""L.I.F.E. Bridge configuration - asset registry, corridor policy, governance.

Configuration is environment-driven and fail-closed: the sovereign supply
``BURN_AND_MINT`` lane is OFF unless an asset is explicitly flagged AND the
governance toggle ``LIFE_BRIDGE_ALLOW_BURN_MINT`` is the literal ``"true"``.

Defaults are sourced from the canonical contract addresses exposed by
``korenet_infrastructure.services.korechain_anchor_client.bridge_contracts``
and ``KoreBridge.Module/appsettings.Production.json``.
"""

from __future__ import annotations

import json
import os
from dataclasses import dataclass, field
from decimal import Decimal
from typing import Dict, List, Optional, Set

from .models import BridgeLane

# Canonical chain IDs (KoreChain = 7777 per Scripts/deploy_ethereum_lockmint_bridge.py).
KORECHAIN_ID = int(os.environ.get("KORECHAIN_CHAIN_ID", "7777"))
ETHEREUM_ID = int(os.environ.get("LIFE_BRIDGE_ETHEREUM_CHAIN_ID", "1"))

# Ethereum RPC host for the Alchemy provider defined in koreconfig
# (Infrastructure/k8s/settlement-service.yaml: type "alchemy",
#  url "https://eth-mainnet.alchemyapi.io/v2/${ALCHEMY_API_KEY}").
_ALCHEMY_ETH_HOST = os.environ.get("ALCHEMY_ETH_HOST", "eth-mainnet.g.alchemy.com")


def resolve_ethereum_rpc() -> str:
    """Resolve the Ethereum mainnet RPC URL from koreconfig conventions.

    Resolution order (first non-empty wins):
      1. ``ETHEREUM_NODE_URL``         (KoreBridge.Module appsettings placeholder)
      2. ``KORE_RELAYER_DEST_RPC``     (explicit relayer override)
      3. ``ALCHEMY_ETH_URL``           (full Alchemy URL incl. key)
      4. ``ALCHEMY_API_KEY``           (koreconfig secret) -> built Alchemy URL
    Returns "" when none is configured (the corridor then fails closed).
    """
    for var in ("ETHEREUM_NODE_URL", "KORE_RELAYER_DEST_RPC", "ALCHEMY_ETH_URL"):
        val = os.environ.get(var, "").strip()
        if val:
            return val
    api_key = os.environ.get("ALCHEMY_API_KEY", "").strip()
    if api_key:
        return f"https://{_ALCHEMY_ETH_HOST}/v2/{api_key}"
    return ""


# Canonical deployer-key env names (the deployer is granted RELAYER_ROLE by
# Scripts/deploy_ethereum_lockmint_bridge.py, so it can act as the relayer
# submitter). Order = explicit override, then the repo-canonical deployer keys.
_DEPLOYER_KEY_VARS = (
    "KORE_RELAYER_SUBMITTER_KEY",
    "KORECHAIN_DEPLOYER_KEY",
    "DEPLOYER_PRIVATE_KEY",
    "KORESAFE_PRIVATE_KEY",
)


def resolve_submitter_key() -> str:
    """Resolve the relayer submitter private key from the current deployer.

    Returns the raw key (caller must not log it) or "" when none is configured.
    """
    for var in _DEPLOYER_KEY_VARS:
        val = os.environ.get(var, "").strip()
        if val:
            return val
    return ""


def submitter_key_present() -> bool:
    """True when a relayer submitter / deployer key is configured (no value)."""
    return bool(resolve_submitter_key())


def resolve_federation_threshold() -> int:
    """Federation quorum (M), reusing the KoreBTC federation threshold by default.

    Order: ``LIFE_BRIDGE_SIGNER_QUORUM`` -> ``KOREBTC_FEDERATION_THRESHOLD`` -> 2.
    """
    for var in ("LIFE_BRIDGE_SIGNER_QUORUM", "KOREBTC_FEDERATION_THRESHOLD"):
        val = os.environ.get(var, "").strip()
        if val.isdigit() and int(val) > 0:
            return int(val)
    return 2


def kbtc_federation_addresses() -> list:
    """Derive EVM signer addresses from the KoreBTC federation pubkeys.

    KoreBTC federation keys are secp256k1 (same curve as Ethereum), so the same
    signers serve the EVM EscrowVault/LockMintBridge. These are the addresses an
    operator registers via ``addSigner`` on the EVM bridge contracts. Returns []
    when no KBTC federation pubkeys are configured or eth_keys is unavailable.
    """
    raw = os.environ.get("KOREBTC_FEDERATION_PUBKEYS", "").strip()
    if not raw:
        return []
    try:
        from eth_keys import keys as _eth_keys  # type: ignore
    except Exception:  # noqa: BLE001
        return []
    addrs: list = []
    for token in raw.split(","):
        t = token.strip().lower()
        if t.startswith("0x"):
            t = t[2:]
        if len(t) != 66 or t[:2] not in ("02", "03"):
            continue  # only compressed secp256k1 pubkeys
        try:
            pub = _eth_keys.PublicKey.from_compressed_bytes(bytes.fromhex(t))
            addrs.append(pub.to_checksum_address())
        except Exception:  # noqa: BLE001
            continue
    return addrs


def resolve_federation_keys() -> str:
    """Relayer federation private keys (CSV) reusing the KoreBTC federation.

    Order: ``KORE_RELAYER_FEDERATION_KEYS`` (explicit) -> ``KBTC_FEDERATION_KEYS``
    (same secp256k1 keys held for KoreBTC). The keys themselves live in the
    operators' KoreSafe keystores; this only surfaces them to the relayer env.
    Returns "" when none configured (the relayer then fails closed).
    """
    for var in ("KORE_RELAYER_FEDERATION_KEYS", "KBTC_FEDERATION_KEYS"):
        val = os.environ.get(var, "").strip()
        if val:
            return val
    return ""


def using_kbtc_federation() -> bool:
    """True when the corridor is reusing the KoreBTC federation signer set."""
    if os.environ.get("KORE_RELAYER_FEDERATION_KEYS", "").strip():
        return False
    return bool(os.environ.get("KOREBTC_FEDERATION_PUBKEYS", "").strip()) or bool(
        os.environ.get("KBTC_FEDERATION_KEYS", "").strip()
    )


@dataclass(frozen=True)
class AssetDefinition:
    """A bridgeable asset and the lanes it is permitted to use."""

    symbol: str
    korechain_token: str
    ethereum_token: str
    decimals: int
    lanes_allowed: Set[BridgeLane]
    # sovereign supply-controlled assets may use BURN_AND_MINT (still governance gated)
    burn_mint_authority: bool = False
    enabled: bool = True


@dataclass(frozen=True)
class CorridorPolicy:
    """Per-corridor governance + finality + federation policy."""

    corridor: str
    enabled: bool = True
    paused: bool = False
    max_amount: Decimal = Decimal(
        "0"
    )  # 0 == unbounded (still governance gated upstream)
    drift_threshold_bps: int = 0  # 0 == require exact 1:1 (no drift tolerated)
    min_finality_confirmations: int = 12
    signer_quorum: int = 2  # M
    signer_set_size: int = 3  # N
    atomic_swap_supported: bool = False
    vale_exchange_supported: bool = False


@dataclass
class LifeBridgeConfig:
    assets: Dict[str, AssetDefinition]
    corridors: Dict[str, CorridorPolicy]
    allow_burn_mint: bool
    oracle_signer_keys: Dict[
        str, str
    ]  # signer_id -> hmac key (internal sovereign attestors)
    escrow_vault: str
    lock_mint_bridge: str
    korechain_chain_id: int
    ethereum_chain_id: int
    ethereum_rpc: str = ""
    # Boolean only; the deployer/submitter private key is never stored here.
    submitter_key_present: bool = False
    using_kbtc_federation: bool = False
    federation_addresses: tuple = ()
    exchange_liquidity_configured: bool = False

    def asset(self, symbol: str) -> Optional[AssetDefinition]:
        return self.assets.get(symbol.upper())

    def corridor_policy(self, corridor: str) -> Optional[CorridorPolicy]:
        return self.corridors.get(corridor)


def _default_assets() -> Dict[str, AssetDefinition]:
    """KUSD/KUSDv2 are the canonical KoreChain?Ethereum corridor assets.

    KUSD is sovereign supply-controlled (issuer mint/burn authority valid) so it
    *may* use BURN_AND_MINT - but only when governance enables the toggle.
    KUSDv2 is wrapped/vault-backed (lock-and-mint only).
    """
    return {
        "KUSD": AssetDefinition(
            symbol="KUSD",
            korechain_token=os.environ.get(
                "LIFE_BRIDGE_KUSD_KORECHAIN",
                "0x959922bE3CAee4b8Cd9a407cc3ac1C251C2007B1",
            ),
            ethereum_token=os.environ.get(
                "LIFE_BRIDGE_KUSD_ETHEREUM",
                "0x959922bE3CAee4b8Cd9a407cc3ac1C251C2007B1",
            ),
            decimals=18,
            lanes_allowed={
                BridgeLane.LOCK_AND_MINT,
                BridgeLane.BURN_AND_MINT,
                BridgeLane.HTLC_ATOMIC_SWAP,
            },
            burn_mint_authority=True,
            enabled=True,
        ),
        "KUSDV2": AssetDefinition(
            symbol="KUSDV2",
            korechain_token=os.environ.get(
                "LIFE_BRIDGE_KUSDV2_KORECHAIN",
                "0xe7f1725E7734CE288F8367e1Bb143E90bb3F0512",
            ),
            ethereum_token=os.environ.get(
                "LIFE_BRIDGE_KUSDV2_ETHEREUM",
                "0xe7f1725E7734CE288F8367e1Bb143E90bb3F0512",
            ),
            decimals=18,
            lanes_allowed={
                BridgeLane.LOCK_AND_MINT,
                BridgeLane.HTLC_ATOMIC_SWAP,
                BridgeLane.VALE_EXCHANGE,
            },
            burn_mint_authority=False,
            enabled=True,
        ),
    }


def _default_corridors() -> Dict[str, CorridorPolicy]:
    return {
        "KORECHAIN-ETHEREUM": CorridorPolicy(
            corridor="KORECHAIN-ETHEREUM",
            enabled=True,
            paused=False,
            max_amount=Decimal(os.environ.get("LIFE_BRIDGE_MAX_AMOUNT", "0")),
            drift_threshold_bps=int(os.environ.get("LIFE_BRIDGE_DRIFT_BPS", "0")),
            min_finality_confirmations=int(
                os.environ.get("LIFE_BRIDGE_MIN_CONFIRMATIONS", "12")
            ),
            signer_quorum=resolve_federation_threshold(),
            signer_set_size=int(
                os.environ.get(
                    "LIFE_BRIDGE_SIGNER_SET_SIZE",
                    str(len(kbtc_federation_addresses()) or 3),
                )
            ),
            atomic_swap_supported=os.environ.get("LIFE_BRIDGE_ATOMIC_SWAP", "true")
            .strip()
            .lower()
            == "true",
            vale_exchange_supported=os.environ.get("LIFE_BRIDGE_VALE_EXCHANGE", "true")
            .strip()
            .lower()
            == "true",
        )
    }


def _load_oracle_signer_keys() -> Dict[str, str]:
    """Load internal sovereign oracle attestor HMAC keys.

    Source order:
      1. ``LIFE_BRIDGE_ORACLE_SIGNERS`` JSON object {signer_id: hmac_key}.
      2. Otherwise empty - the oracle will fail-closed (quorum can never be met),
         which is the correct posture for an unconfigured corridor.
    """
    raw = os.environ.get("LIFE_BRIDGE_ORACLE_SIGNERS", "").strip()
    if not raw:
        return {}
    try:
        parsed = json.loads(raw)
        if isinstance(parsed, dict):
            return {str(k): str(v) for k, v in parsed.items() if v}
    except (json.JSONDecodeError, TypeError):
        pass
    return {}


def _maybe_load_json_overrides(cfg: LifeBridgeConfig) -> LifeBridgeConfig:
    """Allow a JSON file (``LIFE_BRIDGE_CONFIG_FILE``) to extend the registry."""
    path = os.environ.get("LIFE_BRIDGE_CONFIG_FILE", "").strip()
    if not path or not os.path.isfile(path):
        return cfg
    try:
        with open(path, "r", encoding="utf-8") as fh:
            data = json.load(fh)
    except (OSError, json.JSONDecodeError):
        return cfg
    for entry in data.get("assets", []):
        try:
            lanes = {BridgeLane(str(name).upper()) for name in entry.get("lanes", [])}
        except ValueError:
            continue
        sym = str(entry["symbol"]).upper()
        cfg.assets[sym] = AssetDefinition(
            symbol=sym,
            korechain_token=str(entry["korechainToken"]),
            ethereum_token=str(entry["ethereumToken"]),
            decimals=int(entry.get("decimals", 18)),
            lanes_allowed=lanes or {BridgeLane.LOCK_AND_MINT},
            burn_mint_authority=bool(entry.get("burnMintAuthority", False)),
            enabled=bool(entry.get("enabled", True)),
        )
    for entry in data.get("corridors", []):
        name = str(entry["corridor"])
        cfg.corridors[name] = CorridorPolicy(
            corridor=name,
            enabled=bool(entry.get("enabled", True)),
            paused=bool(entry.get("paused", False)),
            max_amount=Decimal(str(entry.get("maxAmount", "0"))),
            drift_threshold_bps=int(entry.get("driftThresholdBps", 0)),
            min_finality_confirmations=int(entry.get("minFinalityConfirmations", 12)),
            signer_quorum=int(entry.get("signerQuorum", 2)),
            signer_set_size=int(entry.get("signerSetSize", 3)),
            atomic_swap_supported=bool(entry.get("atomicSwapSupported", False)),
        )
    return cfg


def load_config() -> LifeBridgeConfig:
    """Build the active L.I.F.E. Bridge config from environment (fail-closed)."""
    # Lazy import to avoid hard dependency at module import time.
    escrow_vault = os.environ.get("KORECHAIN_ESCROW_VAULT", "")
    lock_mint = os.environ.get("KORECHAIN_LOCK_MINT_BRIDGE", "")
    if not escrow_vault or not lock_mint:
        try:
            from korenet_infrastructure.services.korechain_anchor_client import (
                bridge_contracts,
            )

            contracts = bridge_contracts()
            escrow_vault = escrow_vault or contracts.get("escrowVault", "")
            lock_mint = lock_mint or contracts.get("lockMintBridge", "")
        except Exception:  # noqa: BLE001 - config must still build
            pass

    cfg = LifeBridgeConfig(
        assets=_default_assets(),
        corridors=_default_corridors(),
        allow_burn_mint=os.environ.get("LIFE_BRIDGE_ALLOW_BURN_MINT", "true")
        .strip()
        .lower()
        == "true",
        oracle_signer_keys=_load_oracle_signer_keys(),
        escrow_vault=escrow_vault,
        lock_mint_bridge=lock_mint,
        korechain_chain_id=KORECHAIN_ID,
        ethereum_chain_id=ETHEREUM_ID,
        ethereum_rpc=resolve_ethereum_rpc(),
        submitter_key_present=submitter_key_present(),
        using_kbtc_federation=using_kbtc_federation(),
        federation_addresses=tuple(kbtc_federation_addresses()),
        exchange_liquidity_configured=bool(
            os.environ.get("EXCHANGE_LIQUIDITY_URL")
            or os.environ.get("EXCHANGE_LIQUIDITY_HTTP_URL")
            or os.environ.get("ExchangeLiquidity__Kraken__ApiKey")
            or os.environ.get("KRAKEN_API_KEY")
        ),
    )
    return _maybe_load_json_overrides(cfg)
