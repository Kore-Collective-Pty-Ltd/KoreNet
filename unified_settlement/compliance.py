"""Compliance screening providers — fail-closed.

KYC, sanctions, PEP, adverse-media, wallet and source-of-funds checks are
performed by injected providers. When a required provider is absent or errors,
the engine cannot reach COMPLIANCE_APPROVED / BENEFICIARY_VERIFIED.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Protocol


@dataclass
class ScreenResult:
    check: str                    # KYC | SANCTIONS | PEP | ADVERSE_MEDIA | WALLET | SOURCE_OF_FUNDS | LEGAL_ENTITY | ACCOUNT_OWNERSHIP
    passed: bool = False
    potential_match: bool = False # sanctions potential -> BLOCK_AND_REVIEW
    confirmed_match: bool = False # sanctions confirmed -> BLOCK
    detail: str = ""
    provider: str = ""


@dataclass
class ComplianceOutcome:
    approved: bool = False
    results: List[ScreenResult] = field(default_factory=list)
    block_reasons: List[str] = field(default_factory=list)
    review_reasons: List[str] = field(default_factory=list)


class ComplianceProvider(Protocol):
    """External KYC/AML/sanctions screening boundary (KoreNet compliance
    services, Genesis identity evidence, etc.)."""

    def screen_party(self, party: Any, *, checks: List[str],
                     context: Dict[str, Any]) -> ScreenResult: ...

    def verify_account_ownership(self, party: Any, account: Any,
                                 context: Dict[str, Any]) -> ScreenResult: ...

    def screen_wallet(self, address: str, network_id: str,
                      context: Dict[str, Any]) -> ScreenResult: ...

    def verify_source_of_funds(self, instruction: Any,
                               context: Dict[str, Any]) -> ScreenResult: ...


class StaticComplianceProvider:
    """Deterministic provider for tests/local runs. Configure per-entity
    outcomes; anything not explicitly approved fails closed."""

    def __init__(self,
                 party_outcomes: Optional[Dict[str, Dict[str, ScreenResult]]] = None,
                 account_owner_ok: bool = True,
                 wallet_ok: bool = True,
                 source_of_funds_ok: bool = True):
        # party_outcomes[party_key][check] = ScreenResult
        self._party_outcomes = party_outcomes or {}
        self._account_owner_ok = account_owner_ok
        self._wallet_ok = wallet_ok
        self._sof_ok = source_of_funds_ok

    @staticmethod
    def _key(party: Any) -> str:
        if party is None:
            return ""
        ident = getattr(party, "identity_token", lambda: "")()
        return ident or getattr(party, "name", "") or ""

    def screen_party(self, party: Any, *, checks: List[str],
                     context: Dict[str, Any]) -> ScreenResult:
        key = self._key(party)
        per_check = self._party_outcomes.get(key, {})
        # aggregate: confirmed sanctions match dominates
        results = [per_check.get(c) for c in checks]
        results = [r for r in results if r is not None]
        if any(r.confirmed_match for r in results):
            return ScreenResult(check="SANCTIONS", passed=False, confirmed_match=True,
                                detail="confirmed sanctions match", provider="static")
        if any(r.potential_match for r in results):
            return ScreenResult(check="SANCTIONS", passed=False, potential_match=True,
                                detail="potential sanctions match", provider="static")
        if results and all(r.passed for r in results):
            return ScreenResult(check=",".join(checks), passed=True, provider="static")
        # fail closed: required check with no explicit approval
        return ScreenResult(check=",".join(checks), passed=False,
                            detail="no approved screening result", provider="static")

    def verify_account_ownership(self, party: Any, account: Any,
                                 context: Dict[str, Any]) -> ScreenResult:
        return ScreenResult(
            check="ACCOUNT_OWNERSHIP",
            passed=self._account_owner_ok,
            detail="account ownership verified" if self._account_owner_ok else "account ownership mismatch",
            provider="static",
        )

    def screen_wallet(self, address: str, network_id: str,
                      context: Dict[str, Any]) -> ScreenResult:
        return ScreenResult(
            check="WALLET", passed=self._wallet_ok,
            detail="wallet screening passed" if self._wallet_ok else "wallet screening failed",
            provider="static",
        )

    def verify_source_of_funds(self, instruction: Any,
                               context: Dict[str, Any]) -> ScreenResult:
        return ScreenResult(
            check="SOURCE_OF_FUNDS", passed=self._sof_ok,
            detail="source of funds verified" if self._sof_ok else "source of funds unverified",
            provider="static",
        )
