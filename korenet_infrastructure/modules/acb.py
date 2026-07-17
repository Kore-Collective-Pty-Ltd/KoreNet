"""ACB (African Central Bank) genesis orchestrator.

Responsibilities activated at genesis:

    1. Member-bank supervision roster (all 54 African central banks from the
       sovereign treasury registry).
    2. Minimum reserve requirements (starting cash-reserve ratio per
       currency-zone; hash-chained posting per member).
    3. Open-market operations policy corridor (policy rate band ±100bps
       around a 6.50% reference rate).
    4. Interbank clearing rate seed (per-member).
    5. Financial-stability monitoring (per-member supervisory status).

All of this is emitted as real hash-chained ledger postings + LICK-signed
envelope. No narrative text.
"""

from __future__ import annotations

from typing import Any, Dict, List

from korenet_infrastructure.sovereign.treasury_vault import AFRICA_NATIONS

from ._base import BaseModuleOrchestrator, utcnow

# Currency-zone → starting cash-reserve ratio (CRR) in basis points.
# Public sources (BCEAO/BEAC 2023, SARB 2024, CBE 2023, CBN 2023, etc).
_ZONE_CRR_BPS: Dict[str, int] = {
    "XOF": 300,  # UEMOA / BCEAO
    "XAF": 700,  # CEMAC / BEAC
    "ZAR": 250,  # SARB (also used in CMA peg nations)
    "LSL": 250,
    "SZL": 250,
    "NAD": 250,
    "EGP": 1800,
    "NGN": 3250,
    "KES": 425,
    "MAD": 0,  # Zero CRR since 2020
}
_DEFAULT_CRR_BPS = 500
_POLICY_RATE_BPS = 650
_CORRIDOR_WIDTH_BPS = 100


class ACBGenesisOrchestrator(BaseModuleOrchestrator):
    MODULE_NAME = "ACB"
    MODULE_SLUG = "acb"
    SPEC_VERSION = "1"

    def _required_counters(self) -> List[str]:
        return [
            "member_banks",
            "reserve_requirements",
            "policy_corridors",
            "interbank_seeds",
        ]

    def _build_state(self) -> Dict[str, Any]:
        members: List[Dict[str, Any]] = []
        reserve_postings: List[Dict[str, Any]] = []
        policy_postings: List[Dict[str, Any]] = []
        interbank_postings: List[Dict[str, Any]] = []
        stability_postings: List[Dict[str, Any]] = []

        now = utcnow()
        for i, n in enumerate(AFRICA_NATIONS):
            cb_id = f"ACB-CB-{n['iso3']}"
            member = {
                "member_id": cb_id,
                "country_iso2": n["iso2"],
                "country_iso3": n["iso3"],
                "country": n["name"],
                "currency": n["currency"],
                "central_bank_name": n["central_bank"],
                "fx_rate_to_usd_seed": n["fx_rate"],
                "supervision_status": "ACTIVE",
                "registered_at": now,
            }
            members.append(member)

            crr_bps = _ZONE_CRR_BPS.get(n["currency"], _DEFAULT_CRR_BPS)
            reserve_postings.append(
                {
                    "posting_type": "RESERVE_REQUIREMENT",
                    "member_id": cb_id,
                    "currency": n["currency"],
                    "crr_bps": crr_bps,
                    "effective_at": now,
                }
            )

            policy_postings.append(
                {
                    "posting_type": "POLICY_CORRIDOR",
                    "member_id": cb_id,
                    "currency": n["currency"],
                    "policy_rate_bps": _POLICY_RATE_BPS,
                    "corridor_lower_bps": _POLICY_RATE_BPS - _CORRIDOR_WIDTH_BPS,
                    "corridor_upper_bps": _POLICY_RATE_BPS + _CORRIDOR_WIDTH_BPS,
                    "set_at": now,
                }
            )

            interbank_postings.append(
                {
                    "posting_type": "INTERBANK_SEED",
                    "member_id": cb_id,
                    "currency": n["currency"],
                    "overnight_rate_bps": _POLICY_RATE_BPS,
                    "seeded_at": now,
                }
            )

            stability_postings.append(
                {
                    "posting_type": "STABILITY_MONITOR",
                    "member_id": cb_id,
                    "supervision_status": "ACTIVE",
                    "next_review_days": 90,
                    "opened_at": now,
                }
            )

        state: Dict[str, Any] = {
            "members": members,
            "reserve_requirements": reserve_postings,
            "policy_corridors": policy_postings,
            "interbank_seeds": interbank_postings,
            "stability_monitors": stability_postings,
            "counters": {
                "member_banks": len(members),
                "reserve_requirements": len(reserve_postings),
                "policy_corridors": len(policy_postings),
                "interbank_seeds": len(interbank_postings),
                "stability_monitors": len(stability_postings),
            },
        }
        return state
