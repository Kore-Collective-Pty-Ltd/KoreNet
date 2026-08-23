"""Canonical Tier One Trading Platform panel and action contracts."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Final


@dataclass(frozen=True)
class PanelContract:
    key: str
    label: str
    environment_variable: str
    path: str


@dataclass(frozen=True)
class ActionContract:
    key: str
    label: str
    approval_mode: str
    financial: bool = True
    autonomous: bool = False


def _source_panel(key: str, label: str) -> PanelContract:
    return PanelContract(
        f"source-{key}",
        label,
        "TIER_ONE_DATA_SOURCES_URL",
        "/api/ecosystem-control/project-inventory",
    )


UPSTREAM_SOURCE_PANELS: Final[tuple[PanelContract, ...]] = tuple(
    _source_panel(key, label)
    for key, label in (
        ("kore-card", "KoreCard"), ("quantum", "Quantum Handshake"),
        ("korenet-api", "KoreNet API"), ("tier-one-trading", "Tier One Trading"),
        ("blockchain", "KoreChain"), ("oracle", "Oracle"),
        ("settlement", "Settlement source"), ("treasury", "Treasury"),
        ("governance", "Governance"), ("compliance", "Compliance"),
        ("crm", "CRM"), ("ncd", "NCD"), ("escrow", "Escrow"),
        ("kore-router", "KoreRouter"), ("kore-now", "KoreNow"),
        ("kore-id", "KoreID"), ("kore-pulse", "KorePulse"),
        ("paylockx", "PayLockX"), ("fraud-detection", "Fraud Detection"),
        ("kore-orchestrator", "KoreOrchestrator"), ("kore-nation", "KoreNation"),
        ("kore-oracle", "KoreOracle"), ("kore-vault", "KoreVault"),
        ("kore-pay", "KorePay"), ("kore-treasury", "KoreTreasury"),
        ("kore-ledger", "KoreLedger"), ("money-supply", "Money Supply"),
        ("corridor", "Corridor Management"), ("kore-audit", "KoreAudit"),
        ("kore-bridge", "KoreBridge"), ("swift-bridge", "SWIFT Bridge"),
        ("atomic-swap", "Atomic Swap"), ("stablecoin", "Stablecoin"),
        ("kore-dex", "KoreDEX"), ("kore-exchange", "KoreExchange"),
        ("sahara-sands", "Sahara Sands"), ("afro-nexus", "AfroNexus"),
        ("commodity-hub", "Commodity Hub"), ("ual", "Universal Asset Ledger"),
        ("ull", "Universal Liquidity Ledger"), ("kore-card-gateway", "KoreCard Gateway"),
        ("quest", "Q.U.E.S.T."), ("one-kore", "OneKore"),
        ("kore-hq", "KoreHQ"), ("sentinel", "Sentinel"),
        ("kore-guard", "KoreGuard"), ("smart-contracts", "Smart Contracts"),
        ("lick", "LICK Signing"), ("kore-iso20022", "KoreISO 20022"),
        ("korebank", "KoreBank"), ("swift-dashboard", "SWIFT Dashboard"),
        ("kma", "KMA"), ("uma", "UMA"), ("uma-me", "UMA.me"),
        ("vaults", "Vaults"), ("payments", "Payments"),
        ("crypto", "Crypto"), ("koreone", "KoreOne"),
        ("admin", "Admin Portal"), ("superadmin", "SuperAdmin"),
        ("academy", "KoreAcademy"), ("suite", "KoreNet Suite"),
        ("one", "One Portal"), ("cards", "Cards Portal"),
        ("cardpairing", "Card Pairing"), ("omniview", "Omniview"),
        ("settlements", "Settlements Dashboard"), ("exchange", "Exchange Dashboard"),
        ("trading", "Trading Dashboard"), ("dex", "DEX Dashboard"),
        ("elite-bank", "Elite Bank"), ("morrisonbank", "Morrison Bank"),
        ("omega777", "Omega777"),
    )
)


PANELS: Final[tuple[PanelContract, ...]] = (
    PanelContract(
        "data-sources",
        "Data sources",
        "TIER_ONE_DATA_SOURCES_URL",
        "/api/bff/orchestration/data-sources",
    ),
    PanelContract(
        "markets",
        "Markets",
        "TIER_ONE_MARKET_DATA_URL",
        "/api/v1/market/summary?symbol=BTC/USD&symbol=ETH/USD&symbol=USD/ZAR",
    ),
    PanelContract("signals", "Signals", "TIER_ONE_DATA_SOURCES_URL", "/api/signals"),
    PanelContract("trunks", "Trunks", "TIER_ONE_DATA_SOURCES_URL", "/api/trunks"),
    PanelContract("lights", "Lights", "TIER_ONE_DATA_SOURCES_URL", "/api/lights"),
    PanelContract("orders", "Orders", "TIER_ONE_ORDERS_URL", "/api/orders"),
    PanelContract("positions", "Positions", "TIER_ONE_POSITIONS_URL", "/api/positions"),
    PanelContract("risk", "Risk", "TIER_ONE_RISK_URL", "/api/risk"),
    PanelContract("custody", "Custody", "TIER_ONE_CUSTODY_URL", "/api/custody"),
    PanelContract(
        "tokenization",
        "Tokenization",
        "TIER_ONE_TOKENIZATION_URL",
        "/api/tokenization",
    ),
    PanelContract(
        "mint-proposals",
        "Mint proposals",
        "TIER_ONE_BPM_URL",
        "/api/v1/proposals?domain=asset-mint",
    ),
    PanelContract(
        "settlement",
        "Settlement",
        "TIER_ONE_SETTLEMENT_URL",
        "/api/settlement",
    ),
    PanelContract("audit", "Audit", "TIER_ONE_AUDIT_URL", "/api/audit"),
    *UPSTREAM_SOURCE_PANELS,
)

PANEL_BY_KEY: Final = {panel.key: panel for panel in PANELS}

ACTIONS: Final[tuple[ActionContract, ...]] = (
    ActionContract("trade-order", "Submit trade order", "HUMAN_RBAC"),
    ActionContract("asset-mint", "Propose asset mint", "BPM_APPROVAL"),
    ActionContract("asset-burn", "Propose asset burn", "BPM_APPROVAL"),
    ActionContract("cross-chain-bridge", "Propose cross-chain bridge", "BPM_APPROVAL"),
    ActionContract("settlement", "Propose settlement", "BPM_APPROVAL"),
)

ACTION_BY_KEY: Final = {action.key: action for action in ACTIONS}
