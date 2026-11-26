"""Verified registries — fail-closed lookups.

Bank roots, DLT networks, assets, smart contracts and bridges must come from
verified registries. Unknown entries return None; the engine then applies the
spec's BLOCK actions. No synthetic roots/assets may be created.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional


@dataclass
class BankRoot:
    bank_bic: str
    bank_name: str = ""
    identity_verified: bool = False
    network_eligible: bool = False
    route_verified: bool = False
    compliance_approved: bool = False
    routing_enabled: bool = False
    account_verified_ids: List[str] = field(default_factory=list)  # tokenized account refs
    routes: List[str] = field(default_factory=list)                # SWIFT/ACH/...
    jurisdiction: str = ""
    transaction_limit: str = ""
    liquidity_score: float = 0.0
    settlement_speed_minutes: int = 0
    cost_score: float = 0.0
    cutoff_available: bool = True

    def satisfies_required_conditions(self, required: List[str]) -> List[str]:
        mapping = {
            "BANK_IDENTITY_VERIFIED": self.identity_verified,
            "NETWORK_ELIGIBLE": self.network_eligible,
            "BANK_ROUTE_VERIFIED": self.route_verified,
            "COMPLIANCE_APPROVED": self.compliance_approved,
            "ROUTING_ENABLED": self.routing_enabled,
        }
        return [c for c in required if not mapping.get(c, False)]

    @property
    def verified(self) -> bool:
        return not self.satisfies_required_conditions(list(self._DEFAULT_REQUIRED))

    _DEFAULT_REQUIRED = [
        "BANK_IDENTITY_VERIFIED", "NETWORK_ELIGIBLE", "BANK_ROUTE_VERIFIED",
        "COMPLIANCE_APPROVED", "ROUTING_ENABLED",
    ]


@dataclass
class DLTNetwork:
    network_id: str
    chain_or_ledger_id: str = ""
    active: bool = False
    finality_policy: Optional[Dict[str, Any]] = None   # e.g. {"type":"confirmations","count":N} or {"type":"instant"}
    monitoring_enabled: bool = False
    reconciliation_adapter: bool = False
    issuer_identity: str = ""
    gateway_or_custodian: str = ""
    settlement_models: List[str] = field(default_factory=list)
    supports_dvp: bool = False
    supports_pvp: bool = False
    supports_bridge: bool = False

    def registry_requirements_met(self) -> List[str]:
        missing = []
        if not self.active:
            missing.append("networkMustBeActive")
        if not self.finality_policy:
            missing.append("networkMustHaveFinalityPolicy")
        if not self.monitoring_enabled:
            missing.append("networkMustHaveMonitoring")
        if not self.reconciliation_adapter:
            missing.append("networkMustHaveReconciliationAdapter")
        return missing

    @property
    def verified(self) -> bool:
        return not self.registry_requirements_met()


@dataclass
class AssetRecord:
    asset_id: str
    network_id: str = ""
    issuer_identity: str = ""
    issuer_verified: bool = False
    decimals: Optional[int] = None
    contract_address: str = ""
    token_standard: str = ""
    frozen: bool = False
    blacklisted: bool = False
    native: bool = False  # native chain asset (no contract)


@dataclass
class ContractRecord:
    network_id: str
    contract_address: str
    code_hash: str = ""
    verified: bool = False
    proxy: bool = False
    implementation_address: str = ""
    upgrade_authority: str = ""
    paused: bool = False
    current_code_hash: str = ""  # observed on-chain; mismatch => unexpected upgrade


@dataclass
class BridgeRecord:
    bridge_id: str
    source_network: str
    destination_network: str
    verified: bool = False
    liquidity_ok: bool = True
    contract_verified: bool = False
    wrapped_asset_mapping: Dict[str, str] = field(default_factory=dict)  # src asset -> dst asset


class BankRootRegistry:
    def __init__(self, roots: Optional[List[BankRoot]] = None):
        self._by_bic: Dict[str, BankRoot] = {}
        for r in roots or []:
            self._by_bic[r.bank_bic.upper()] = r

    def add(self, root: BankRoot) -> None:
        self._by_bic[root.bank_bic.upper()] = root

    def get(self, bic: str) -> Optional[BankRoot]:
        b = (bic or "").upper()
        return (self._by_bic.get(b)
                or self._by_bic.get(b + "XXX")
                or self._by_bic.get(b[:8]))

    def verified_roots(self) -> List[BankRoot]:
        return [r for r in self._by_bic.values() if r.verified]


class DLTRegistry:
    def __init__(self,
                 networks: Optional[List[DLTNetwork]] = None,
                 assets: Optional[List[AssetRecord]] = None,
                 contracts: Optional[List[ContractRecord]] = None,
                 bridges: Optional[List[BridgeRecord]] = None):
        self._networks: Dict[str, DLTNetwork] = {n.network_id: n for n in networks or []}
        self._assets: Dict[str, AssetRecord] = {a.asset_id: a for a in assets or []}
        self._contracts: Dict[str, ContractRecord] = {}
        for c in contracts or []:
            self._contracts[f"{c.network_id}:{c.contract_address.lower()}"] = c
        self._bridges: Dict[str, BridgeRecord] = {b.bridge_id: b for b in bridges or []}

    def add_network(self, n: DLTNetwork) -> None:
        self._networks[n.network_id] = n

    def add_asset(self, a: AssetRecord) -> None:
        self._assets[a.asset_id] = a

    def add_contract(self, c: ContractRecord) -> None:
        self._contracts[f"{c.network_id}:{c.contract_address.lower()}"] = c

    def add_bridge(self, b: BridgeRecord) -> None:
        self._bridges[b.bridge_id] = b

    def network(self, network_id: str) -> Optional[DLTNetwork]:
        return self._networks.get(network_id)

    def asset(self, asset_id: str) -> Optional[AssetRecord]:
        return self._assets.get(asset_id)

    def contract(self, network_id: str, address: str) -> Optional[ContractRecord]:
        return self._contracts.get(f"{network_id}:{(address or '').lower()}")

    def bridge(self, bridge_id: str) -> Optional[BridgeRecord]:
        return self._bridges.get(bridge_id)

    def verified_networks(self) -> List[DLTNetwork]:
        return [n for n in self._networks.values() if n.verified]

    def verified_bridges(self) -> List[BridgeRecord]:
        return [b for b in self._bridges.values() if b.verified]
