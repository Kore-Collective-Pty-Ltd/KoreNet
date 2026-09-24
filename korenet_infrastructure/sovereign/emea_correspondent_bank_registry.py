"""EMEA correspondent bank definitions - UK, EU, CH sovereign corridors (Citi/MS single-rail parity)."""
from __future__ import annotations

from dataclasses import dataclass
from typing import List, Optional


@dataclass(frozen=True)
class EmeaCorrespondentBankSpec:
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
    jurisdiction: str
    base_currency: str
    rtgs: str
    azure_region: str
    overdraft_limit: int = 75_000_000
    treasury_stub: bool = False
    bic_source: Optional[str] = None


EMEA_CORRESPONDENT_BANKS: List[EmeaCorrespondentBankSpec] = [
    EmeaCorrespondentBankSpec(
        key="barclays",
        display_name="Barclays UK",
        bank_name="Barclays Bank PLC",
        swift="BARCGB22",
        slug="barclays",
        vault_id="BARCGB22_CORRIDOR",
        pairing_id="PAIR-BARCGB22",
        pool_id="POOL-BARCGB22",
        treasury_account="90212744887707",
        treasury_account_id="SOV-BARCGB22-90212744887707",
        edge_node_id="edge-barclays-westeurope",
        pairing_yaml="config/vaults/barclays-treasury-vault-pairing.yaml",
        account_profile_yaml="config/accounts/barclays.yaml",
        jurisdiction="GB",
        base_currency="GBP",
        rtgs="CHAPS",
        azure_region="westeurope",
        bic_source="config/banks/barclays.yaml",
    ),
    EmeaCorrespondentBankSpec(
        key="hsbc-uk",
        display_name="HSBC UK",
        bank_name="HSBC Bank plc",
        swift="HBUKGB4B",
        slug="hsbc-uk",
        vault_id="HBUKGB4B_CORRIDOR",
        pairing_id="PAIR-HBUKGB4B",
        pool_id="POOL-HBUKGB4B",
        treasury_account="403516823456",
        treasury_account_id="SOV-HBUKGB4B-403516823456",
        edge_node_id="edge-hsbc-uk-westeurope",
        pairing_yaml="config/vaults/hsbc-uk-treasury-vault-pairing.yaml",
        account_profile_yaml="config/accounts/hsbc-uk.yaml",
        jurisdiction="GB",
        base_currency="GBP",
        rtgs="CHAPS",
        azure_region="westeurope",
        treasury_stub=True,
        bic_source="config/banks/hsbc-uk.yaml",
    ),
    EmeaCorrespondentBankSpec(
        key="lloyds",
        display_name="Lloyds UK",
        bank_name="Lloyds Bank PLC",
        swift="LOYDGB2L",
        slug="lloyds",
        vault_id="LOYDGB2L_CORRIDOR",
        pairing_id="PAIR-LOYDGB2L",
        pool_id="POOL-LOYDGB2L",
        treasury_account="309634689012",
        treasury_account_id="SOV-LOYDGB2L-309634689012",
        edge_node_id="edge-lloyds-westeurope",
        pairing_yaml="config/vaults/lloyds-treasury-vault-pairing.yaml",
        account_profile_yaml="config/accounts/lloyds.yaml",
        jurisdiction="GB",
        base_currency="GBP",
        rtgs="CHAPS",
        azure_region="westeurope",
        bic_source="config/banks/lloyds.yaml",
    ),
    EmeaCorrespondentBankSpec(
        key="abn-amro",
        display_name="ABN AMRO",
        bank_name="ABN AMRO Bank N.V.",
        swift="ABNANL2A",
        slug="abn-amro",
        vault_id="ABNANL2A_CORRIDOR",
        pairing_id="PAIR-ABNANL2A",
        pool_id="POOL-ABNANL2A",
        treasury_account="487256901234",
        treasury_account_id="SOV-ABNANL2A-487256901234",
        edge_node_id="edge-abn-amro-westeurope",
        pairing_yaml="config/vaults/abn-amro-treasury-vault-pairing.yaml",
        account_profile_yaml="config/accounts/abn-amro.yaml",
        jurisdiction="NL",
        base_currency="EUR",
        rtgs="TARGET2",
        azure_region="westeurope",
        bic_source="config/banks/abn-amro.yaml",
    ),
    EmeaCorrespondentBankSpec(
        key="rabobank",
        display_name="Rabobank",
        bank_name="Cooperatieve Rabobank U.A.",
        swift="RABONL2U",
        slug="rabobank",
        vault_id="RABONL2U_CORRIDOR",
        pairing_id="PAIR-RABONL2U",
        pool_id="POOL-RABONL2U",
        treasury_account="315286624",
        treasury_account_id="SOV-RABONL2U-315286624",
        edge_node_id="edge-rabobank-westeurope",
        pairing_yaml="config/vaults/rabobank-treasury-vault-pairing.yaml",
        account_profile_yaml="config/accounts/rabobank.yaml",
        jurisdiction="NL",
        base_currency="EUR",
        rtgs="TARGET2",
        azure_region="westeurope",
        treasury_stub=True,
        bic_source="config/banks/rabobank.yaml",
    ),
    EmeaCorrespondentBankSpec(
        key="ing",
        display_name="ING",
        bank_name="ING Bank N.V.",
        swift="INGBNL2A",
        slug="ing",
        vault_id="INGBNL2A_CORRIDOR",
        pairing_id="PAIR-INGBNL2A",
        pool_id="POOL-INGBNL2A",
        treasury_account="876543210987",
        treasury_account_id="SOV-INGBNL2A-876543210987",
        edge_node_id="edge-ing-westeurope",
        pairing_yaml="config/vaults/ing-treasury-vault-pairing.yaml",
        account_profile_yaml="config/accounts/ing.yaml",
        jurisdiction="NL",
        base_currency="EUR",
        rtgs="TARGET2",
        azure_region="westeurope",
        bic_source="config/banks/ing.yaml",
    ),
    EmeaCorrespondentBankSpec(
        key="deutsche-bank",
        display_name="Deutsche Bank",
        bank_name="Deutsche Bank AG",
        swift="DEUTDEFF",
        slug="deutsche-bank",
        vault_id="DEUTDEFF_CORRIDOR",
        pairing_id="PAIR-DEUTDEFF",
        pool_id="POOL-DEUTDEFF",
        treasury_account="1002050012345678",
        treasury_account_id="SOV-DEUTDEFF-1002050012345678",
        edge_node_id="edge-deutsche-bank-westeurope",
        pairing_yaml="config/vaults/deutsche-bank-treasury-vault-pairing.yaml",
        account_profile_yaml="config/accounts/deutsche-bank.yaml",
        jurisdiction="DE",
        base_currency="EUR",
        rtgs="TARGET2",
        azure_region="westeurope",
        bic_source="config/banks/deutsche-bank.yaml",
    ),
    EmeaCorrespondentBankSpec(
        key="ubs",
        display_name="UBS",
        bank_name="UBS Group AG",
        swift="UBSWCHZH",
        slug="ubs",
        vault_id="UBSWCHZH_CORRIDOR",
        pairing_id="PAIR-UBSWCHZH",
        pool_id="POOL-UBSWCHZH",
        treasury_account="2300123456701",
        treasury_account_id="SOV-UBSWCHZH-2300123456701",
        edge_node_id="edge-ubs-switzerlandnorth",
        pairing_yaml="config/vaults/ubs-treasury-vault-pairing.yaml",
        account_profile_yaml="config/accounts/ubs.yaml",
        jurisdiction="CH",
        base_currency="CHF",
        rtgs="SIC",
        azure_region="switzerlandnorth",
        overdraft_limit=50_000_000,
        bic_source="config/banks/ubs.yaml",
    ),
    EmeaCorrespondentBankSpec(
        key="zurich-kantonalbank",
        display_name="Zurich Cantonal Bank",
        bank_name="Zuercher Kantonalbank",
        swift="ZKBKCHZZ",
        slug="zurich-kantonalbank",
        vault_id="ZKBKCHZZ_CORRIDOR",
        pairing_id="PAIR-ZKBKCHZZ",
        pool_id="POOL-ZKBKCHZZ",
        treasury_account="700012345678",
        treasury_account_id="SOV-ZKBKCHZZ-700012345678",
        edge_node_id="edge-zkb-switzerlandnorth",
        pairing_yaml="config/vaults/zurich-kantonalbank-treasury-vault-pairing.yaml",
        account_profile_yaml="config/accounts/zurich-kantonalbank.yaml",
        jurisdiction="CH",
        base_currency="CHF",
        rtgs="SIC",
        azure_region="switzerlandnorth",
        overdraft_limit=50_000_000,
        treasury_stub=True,
        bic_source="config/banks/zurich-kantonalbank.yaml",
    ),
]


def bank_by_key(key: str) -> EmeaCorrespondentBankSpec:
    for b in EMEA_CORRESPONDENT_BANKS:
        if b.key == key:
            return b
    raise KeyError(f"Unknown EMEA bank key: {key}")
