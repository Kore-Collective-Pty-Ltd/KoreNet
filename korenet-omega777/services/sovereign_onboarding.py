"""Sovereign Onboarding Engine — Convert external assets to KUSDv2.

Converts: Fiat / BTC / Gold → KUSDv2

Provides:
- Reserve status
- Redemption rights
- Yield access

Contracts: MSPA, LPA, SCA, RPA
"""

from __future__ import annotations

from dataclasses import dataclass, field
from decimal import Decimal
from enum import Enum

import structlog

logger = structlog.get_logger(__name__)


class OnboardingStatus(str, Enum):
    INITIATED = "initiated"
    KYC_PENDING = "kyc_pending"
    APPROVED = "approved"
    FUNDED = "funded"
    ACTIVE = "active"
    REDEEMED = "redeemed"


class ContractType(str, Enum):
    MSPA = "MSPA"  # Master Subscription & Purchase Agreement
    LPA = "LPA"    # Liquidity Provider Agreement
    SCA = "SCA"    # Sovereign Capital Agreement
    RPA = "RPA"    # Reserve Participation Agreement


@dataclass
class SovereignParticipant:
    id: str
    name: str
    jurisdiction: str
    status: OnboardingStatus = OnboardingStatus.INITIATED
    contract_type: ContractType = ContractType.MSPA
    deposit_asset: str = "fiat"  # fiat | btc | gold
    deposit_value_usd: Decimal = Decimal("0")
    kusdv2_issued: Decimal = Decimal("0")
    yield_rate_bps: int = 0


class SovereignOnboardingEngine:
    """Onboards sovereign participants into the KUSDv2 ecosystem."""

    def __init__(self) -> None:
        self._participants: dict[str, SovereignParticipant] = {}

    def initiate_onboarding(
        self,
        participant_id: str,
        name: str,
        jurisdiction: str,
        contract_type: ContractType,
        deposit_asset: str,
    ) -> SovereignParticipant:
        if participant_id in self._participants:
            raise ValueError(f"participant {participant_id} already exists")

        participant = SovereignParticipant(
            id=participant_id,
            name=name,
            jurisdiction=jurisdiction,
            contract_type=contract_type,
            deposit_asset=deposit_asset,
        )
        self._participants[participant_id] = participant
        logger.info("sovereign_onboarding_initiated", id=participant_id, name=name)
        return participant

    def approve(self, participant_id: str) -> None:
        p = self._get_participant(participant_id)
        p.status = OnboardingStatus.APPROVED
        logger.info("sovereign_approved", id=participant_id)

    def record_deposit(self, participant_id: str, value_usd: Decimal) -> None:
        p = self._get_participant(participant_id)
        if p.status != OnboardingStatus.APPROVED:
            raise ValueError("participant must be approved before deposit")
        p.deposit_value_usd = value_usd
        p.status = OnboardingStatus.FUNDED
        logger.info("sovereign_funded", id=participant_id, value_usd=str(value_usd))

    def issue_kusdv2(self, participant_id: str, nav: Decimal) -> Decimal:
        """Issue KUSDv2 at current NAV for the deposited reserves."""
        p = self._get_participant(participant_id)
        if p.status != OnboardingStatus.FUNDED:
            raise ValueError("participant must be funded before issuance")
        if nav <= 0:
            raise ValueError("NAV must be positive")

        kusdv2_amount = p.deposit_value_usd / nav
        p.kusdv2_issued = kusdv2_amount
        p.status = OnboardingStatus.ACTIVE
        logger.info("kusdv2_issued_to_sovereign", id=participant_id, amount=str(kusdv2_amount))
        return kusdv2_amount

    def _get_participant(self, participant_id: str) -> SovereignParticipant:
        p = self._participants.get(participant_id)
        if not p:
            raise ValueError(f"participant {participant_id} not found")
        return p

    def get_status(self) -> dict:
        return {
            "total_participants": len(self._participants),
            "active": sum(1 for p in self._participants.values() if p.status == OnboardingStatus.ACTIVE),
            "total_deposits_usd": str(
                sum(p.deposit_value_usd for p in self._participants.values())
            ),
            "total_kusdv2_issued": str(
                sum(p.kusdv2_issued for p in self._participants.values())
            ),
        }
