"""South African bank definitions for full sovereign stack (MS/Citi parity)."""
from __future__ import annotations

from dataclasses import dataclass
from typing import List, Optional


@dataclass(frozen=True)
class SaBankSpec:
    key: str
    display_name: str
    bank_name: str
    swift: str
    slug: str
    vault_id: str
    pairing_id: str
    pool_id: str
    treasury_account: str
    treasury_account_id: str
    edge_node_id: str
    pairing_yaml: str
    account_profile_yaml: str
    jurisdiction: str = "ZA"
    overdraft_limit_zar: int = 50_000_000
    treasury_stub: bool = False
    shared_bic_note: Optional[str] = None


SA_BANKS: List[SaBankSpec] = [
    SaBankSpec(
        key="fnb",
        display_name="FNB",
        bank_name="First National Bank Limited",
        swift="FIRNZAJJ",
        slug="fnb",
        vault_id="FIRNZAJJ_CORRIDOR",
        pairing_id="PAIR-FIRNZAJJ",
        pool_id="POOL-FIRNZAJJ",
        treasury_account="62792142095",
        treasury_account_id="SOV-FIRNZAJJ-62792142095",
        edge_node_id="edge-fnb-southafricanorth",
        pairing_yaml="config/vaults/sovereign-activated-corridor-vault-pairing.yaml",
        account_profile_yaml="config/accounts/fnb.yaml",
    ),
    SaBankSpec(
        key="standard-bank",
        display_name="Standard Bank",
        bank_name="Standard Bank of South Africa Limited",
        swift="SBZAZAJJ",
        slug="standardbank",
        vault_id="STANDBANK_ZAR_CORRIDOR",
        pairing_id="PAIR-SBZAZAJJ",
        pool_id="POOL-SBZAZAJJ",
        treasury_account="",
        treasury_account_id="",
        edge_node_id="edge-standardbank-southafricanorth",
        pairing_yaml="config/vaults/sovereign-activated-corridor-vault-pairing.yaml",
        account_profile_yaml="config/accounts/standard-bank.yaml",
        treasury_stub=True,
        shared_bic_note="Treasury account removed pending re-onboarding; corridor must fail closed until a replacement is authorised.",
    ),
    SaBankSpec(
        key="nedbank",
        display_name="Nedbank",
        bank_name="Nedbank Limited",
        swift="NEDSZAJJ",
        slug="nedbank",
        vault_id="NEDSZAJJ_CORRIDOR",
        pairing_id="PAIR-NEDSZAJJ",
        pool_id="POOL-NEDSZAJJ",
        treasury_account="19870727451",
        treasury_account_id="SOV-NEDSZAJJ-19870727451",
        edge_node_id="edge-nedbank-southafricanorth",
        pairing_yaml="config/vaults/sovereign-activated-corridor-vault-pairing.yaml",
        account_profile_yaml="config/accounts/nedbank.yaml",
    ),
    SaBankSpec(
        key="absa",
        display_name="ABSA",
        bank_name="Absa Bank Limited",
        swift="ABSAZAJJ",
        slug="absa",
        vault_id="ABSAZAJJ_CORRIDOR",
        pairing_id="PAIR-ABSAZAJJ",
        pool_id="POOL-ABSAZAJJ",
        treasury_account="4110296083",
        treasury_account_id="SOV-ABSAZAJJ-4110296083",
        edge_node_id="edge-absa-southafricanorth",
        pairing_yaml="config/vaults/sovereign-activated-corridor-vault-pairing.yaml",
        account_profile_yaml="config/accounts/absa.yaml",
    ),
    SaBankSpec(
        key="capitec-business",
        display_name="Capitec Business",
        bank_name="Capitec Business Bank",
        swift="CABLZAJJ",
        slug="capitec-business",
        vault_id="CABLZAJJ_CORRIDOR",
        pairing_id="PAIR-CABLZAJJ",
        pool_id="POOL-CABLZAJJ",
        treasury_account="1560706447",
        treasury_account_id="SOV-CABLZAJJ-1560706447",
        edge_node_id="edge-capitec-southafricanorth",
        pairing_yaml="config/vaults/sovereign-activated-corridor-vault-pairing.yaml",
        account_profile_yaml="config/accounts/capitec-business-ops.yaml",
    ),
    SaBankSpec(
        key="capitec",
        display_name="Capitec",
        bank_name="Capitec Bank Limited",
        swift="CABLZAJJ",
        slug="capitec",
        vault_id="CAPITEC_RETAIL_CORRIDOR",
        pairing_id="PAIR-CAPITEC-RETAIL",
        pool_id="POOL-CAPITEC-RETAIL",
        treasury_account="1560706447",
        treasury_account_id="SOV-CAPITEC-RETAIL-1560706447",
        edge_node_id="edge-capitec-southafricanorth",
        pairing_yaml="config/vaults/capitec-retail-treasury-vault-pairing.yaml",
        account_profile_yaml="config/accounts/capitec.yaml",
        shared_bic_note="Retail corridor shares CABLZAJJ host; treasury ref from CABLZAJJ_CORRIDOR",
    ),
    SaBankSpec(
        key="rmb",
        display_name="RMB",
        bank_name="Rand Merchant Bank",
        swift="FIRNZAJJ",
        slug="rmb",
        vault_id="RMB_ZAR_CORRIDOR",
        pairing_id="PAIR-RMB-ZAR",
        pool_id="POOL-RMB-ZAR",
        treasury_account="62890547123",
        treasury_account_id="SOV-RMB-ZAR-62890547123",
        edge_node_id="edge-rmb-southafricanorth",
        pairing_yaml="config/vaults/rmb-treasury-vault-pairing.yaml",
        account_profile_yaml="config/accounts/rmb.yaml",
        shared_bic_note="RMB routes via FIRNZAJJ per regional-edge-routes; dedicated logical corridor",
    ),
    SaBankSpec(
        key="investec",
        display_name="Investec",
        bank_name="Investec Bank Limited",
        swift="IVESZAJJ",
        slug="investec",
        vault_id="IVESZAJJ_CORRIDOR",
        pairing_id="PAIR-IVESZAJJ",
        pool_id="POOL-IVESZAJJ",
        treasury_account="50023258486",
        treasury_account_id="SOV-IVESZAJJ-50023258486",
        edge_node_id="edge-investec-southafricanorth",
        pairing_yaml="config/vaults/investec-vault-pairing.yaml",
        account_profile_yaml="config/accounts/investec.yaml",
    ),
]


def bank_by_key(key: str) -> SaBankSpec:
    for b in SA_BANKS:
        if b.key == key:
            return b
    raise KeyError(key)


def bank_keys() -> List[str]:
    return [b.key for b in SA_BANKS]
