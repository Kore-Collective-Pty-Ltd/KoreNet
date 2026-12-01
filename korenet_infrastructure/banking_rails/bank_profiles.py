"""
Bank profiles for ledger sync.

One profile per bank account that can feed the common ledger. Keeping BIC,
currency and vault together in a single object is what lets the ledger-sync
pipeline be bank-agnostic: the sync logic never hardcodes a bank, so adding a
rail is adding a profile rather than duplicating the reconciliation path.

A profile asserts nothing about money. It records which vault a bank account's
statements are attributed to. Attribution remains one-directional — a
bank-confirmed credit may be attributed to a vault; a vault balance never
becomes money in the account.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, Optional


@dataclass(frozen=True)
class BankProfile:
    """Identity of one bank account participating in ledger sync."""

    bic: str
    bank_name: str
    country_iso2: str
    currency: str
    vault_id: str
    bank_id: str = ""
    account_identifier: str = ""

    def __post_init__(self) -> None:
        if len(self.currency) != 3 or not self.currency.isalpha():
            raise ValueError(f"currency must be ISO-4217 alpha-3: {self.currency!r}")
        if len(self.country_iso2) != 2:
            raise ValueError(f"country must be ISO-3166 alpha-2: {self.country_iso2!r}")
        if not self.bic:
            raise ValueError("profile requires a BIC")
        if not self.vault_id:
            raise ValueError(f"profile for {self.bic} requires a vault_id")
        # bankId defaults to the BIC when unset — the BIC is always a unique,
        # bank-issued identity, so a profile never emits an anonymous event.
        if not self.bank_id:
            object.__setattr__(self, "bank_id", self.bic.upper())


#: ČSOB Slovakia — MultiCash channel.
CSOB_SK_PROFILE = BankProfile(
    bic="CEKOSKBX",
    bank_name="Ceskoslovenska obchodna banka, a.s.",
    country_iso2="SK",
    currency="EUR",
    vault_id="VAULT-CEKOSKBX",
    bank_id="CSOB_SK",
)

#: FNB common account. Statement collection is not yet provisioned.
FNB_PROFILE = BankProfile(
    bic="FIRNZAJJ",
    bank_name="First National Bank",
    country_iso2="ZA",
    currency="ZAR",
    vault_id="FNB-ZAR-VAULT-TREASURY-627921",
    bank_id="FNB",
)

#: Standard Bank treasury (BW Maiden). Vault id matches linked_bank_accounts.
STANDARD_BANK_PROFILE = BankProfile(
    bic="SBZAZAJJ",
    bank_name="The Standard Bank of South Africa Limited",
    country_iso2="ZA",
    currency="ZAR",
    vault_id="STANDARD-BANK-SOVEREIGN-PERPETUAL-20251203",
    bank_id="SBSA",
)

#: Citibank N.A. — nostro-master ("supernode"). The KoreNet-facing ZAR nostro
#: (50023258486) is a Citi account held at Investec: ownership CITIUS33, venue
#: IVESZAJJ. Instruction rails via Citi are Fedwire/ACH/book transfer/SWIFT;
#: ZAR domestic clearing executes downstream as Citi -> Investec -> SAMOS.
#: currency is ZAR because the profiled statements are the nostro's, which is
#: denominated in ZAR even though the owner is a US bank.
CITIBANK_PROFILE = BankProfile(
    bic="CITIUS33",
    bank_name="Citibank N.A.",
    country_iso2="US",
    currency="ZAR",
    vault_id="kcsa_vault",
    bank_id="CITIBANK",
)

#: Sohar International Bank, Oman. No account exists yet - the bank has not
#: answered whether one does (Form F-6), so account_identifier stays empty and
#: nothing can post until a statement arrives bearing a resolved account.
#:
#: vault_id is deliberately a FRESH vault rather than the OMR 12,000,000,000
#: `oman_sohar_islamic_banking` record in config/portal. That record is a
#: config-file entry with no database row, no account number and no bank
#: confirmation; attributing real credits to it would stack confirmed money on
#: top of an unconfirmed figure and report the sum as one balance.
SOHAR_OM_PROFILE = BankProfile(
    bic="BSHROMRU",
    bank_name="Sohar International Bank S.A.O.G",
    country_iso2="OM",
    currency="OMR",
    vault_id="VAULT-BSHROMRU",
    bank_id="SOHAR_OM",
)

_PROFILES: Dict[str, BankProfile] = {
    p.bic: p
    for p in (
        CSOB_SK_PROFILE,
        CITIBANK_PROFILE,
        FNB_PROFILE,
        STANDARD_BANK_PROFILE,
        SOHAR_OM_PROFILE,
    )
}


def profile_for(bic: str) -> BankProfile:
    """Look up a profile. Unknown BICs fail closed rather than defaulting."""
    resolved = _PROFILES.get((bic or "").upper())
    if resolved is None:
        raise KeyError(
            f"no ledger-sync profile for BIC {bic!r}; register one rather than "
            "letting statements post against an unidentified vault"
        )
    return resolved


def registered_bics() -> tuple:
    return tuple(sorted(_PROFILES))


def with_account(profile: BankProfile, account_identifier: str) -> BankProfile:
    """Bind a resolved account number to a profile."""
    return BankProfile(
        bic=profile.bic,
        bank_name=profile.bank_name,
        country_iso2=profile.country_iso2,
        currency=profile.currency,
        vault_id=profile.vault_id,
        bank_id=profile.bank_id,
        account_identifier=account_identifier,
    )
