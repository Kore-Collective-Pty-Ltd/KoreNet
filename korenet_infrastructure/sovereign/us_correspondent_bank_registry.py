"""US correspondent bank definitions for full sovereign stack (MSNYUS33 / CITIUS33 parity)."""
from __future__ import annotations

from dataclasses import dataclass
from typing import List, Optional


@dataclass(frozen=True)
class UsCorrespondentBankSpec:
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
    jurisdiction: str = "US"
    overdraft_limit_usd: int = 100_000_000
    treasury_stub: bool = False
    shared_bic_note: Optional[str] = None
    bic_source: Optional[str] = None


# BICs from config/banks/*.yaml, Scripts/run_global_bic_worker2_activation.py,
# korenet_infrastructure/services/bank_*_usa.py, and BIC directory correspondent tuples.
US_CORRESPONDENT_BANKS: List[UsCorrespondentBankSpec] = [
    UsCorrespondentBankSpec(
        key="bank-of-america",
        display_name="Bank of America",
        bank_name="Bank of America, N.A.",
        swift="BOFAUS3N",
        slug="bank-of-america",
        vault_id="BOFAUS3N_CORRIDOR",
        pairing_id="PAIR-BOFAUS3N",
        pool_id="POOL-BOFAUS3N",
        treasury_account="138135116634",
        treasury_account_id="SOV-BOFAUS3N-138135116634",
        edge_node_id="edge-bank-of-america-eastus",
        pairing_yaml="config/vaults/bank-of-america-treasury-vault-pairing.yaml",
        account_profile_yaml="config/accounts/bank-of-america.yaml",
        bic_source="config/banks/bank-of-america.yaml; Scripts/prod/create_bofa_institutional_vault_and_pair_mlg.py",
    ),
    UsCorrespondentBankSpec(
        key="jpmorgan",
        display_name="JPMorgan Chase",
        bank_name="JPMorgan Chase Bank, N.A.",
        swift="CHASUS33",
        slug="jpmorgan",
        vault_id="CHASUS33_CORRIDOR",
        pairing_id="PAIR-CHASUS33",
        pool_id="POOL-CHASUS33",
        treasury_account="595097828",
        treasury_account_id="SOV-CHASUS33-595097828",
        edge_node_id="edge-jpmorgan-eastus",
        pairing_yaml="config/vaults/jpmorgan-treasury-vault-pairing.yaml",
        account_profile_yaml="config/accounts/jpmorgan.yaml",
        bic_source="config/banks/jpmorgan.yaml; Scripts/run_global_bic_worker2_activation.py",
    ),
    UsCorrespondentBankSpec(
        key="truist",
        display_name="Truist",
        bank_name="Truist Financial",
        swift="TRUSUS33",
        slug="truist",
        vault_id="TRUSUS33_CORRIDOR",
        pairing_id="PAIR-TRUSUS33",
        pool_id="POOL-TRUSUS33",
        treasury_account="8800123456",
        treasury_account_id="SOV-TRUSUS33-8800123456",
        edge_node_id="edge-truist-eastus",
        pairing_yaml="config/vaults/truist-treasury-vault-pairing.yaml",
        account_profile_yaml="config/accounts/truist.yaml",
        treasury_stub=True,
        shared_bic_note="Sovereign corridor TRUSUS33 (BIC directory); legacy SNTRUS3A in usa_topology / bank_truist_usa.py",
        bic_source="korenet_infrastructure BIC correspondent tuple TRUSUS33XXX",
    ),
    UsCorrespondentBankSpec(
        key="bny-mellon",
        display_name="BNY Mellon",
        bank_name="BNY Mellon",
        swift="IRVTUS3N",
        slug="bny-mellon",
        vault_id="IRVTUS3N_CORRIDOR",
        pairing_id="PAIR-IRVTUS3N",
        pool_id="POOL-IRVTUS3N",
        treasury_account="8900123456",
        treasury_account_id="SOV-IRVTUS3N-8900123456",
        edge_node_id="edge-bny-mellon-eastus",
        pairing_yaml="config/vaults/bny-mellon-treasury-vault-pairing.yaml",
        account_profile_yaml="config/accounts/bny-mellon.yaml",
        treasury_stub=True,
        bic_source="korenet_infrastructure/sovereign/usa_topology.py; services/bank_bny_mellon_usa.py",
    ),
    UsCorrespondentBankSpec(
        key="wells-fargo",
        display_name="Wells Fargo",
        bank_name="Wells Fargo Bank, N.A.",
        swift="WFBIUS6S",
        slug="wells-fargo",
        vault_id="WFBIUS6S_CORRIDOR",
        pairing_id="PAIR-WFBIUS6S",
        pool_id="POOL-WFBIUS6S",
        treasury_account="4942680135",
        treasury_account_id="SOV-WFBIUS6S-4942680135",
        edge_node_id="edge-wells-fargo-eastus",
        pairing_yaml="config/vaults/wells-fargo-treasury-vault-pairing.yaml",
        account_profile_yaml="config/accounts/wells-fargo.yaml",
        treasury_stub=True,
        bic_source="config/banks/wells-fargo.yaml",
    ),
    UsCorrespondentBankSpec(
        key="us-bancorp",
        display_name="US Bancorp",
        bank_name="US Bank National Association",
        swift="USBKUS44",
        slug="us-bancorp",
        vault_id="USBKUS44_CORRIDOR",
        pairing_id="PAIR-USBKUS44",
        pool_id="POOL-USBKUS44",
        treasury_account="091000022",
        treasury_account_id="SOV-USBKUS44-091000022",
        edge_node_id="edge-us-bancorp-eastus",
        pairing_yaml="config/vaults/us-bancorp-treasury-vault-pairing.yaml",
        account_profile_yaml="config/accounts/us-bancorp.yaml",
        treasury_stub=True,
        bic_source="korenet_infrastructure/sovereign/global_bank_ledger.py; services/bank_us_bancorp_usa.py",
    ),
]


def bank_by_key(key: str) -> UsCorrespondentBankSpec:
    for b in US_CORRESPONDENT_BANKS:
        if b.key == key:
            return b
    raise KeyError(key)


def bank_keys() -> List[str]:
    return [b.key for b in US_CORRESPONDENT_BANKS]
