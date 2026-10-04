"""AFRA (African Free Trade Area Authority) genesis orchestrator.

Responsibilities activated at genesis:

    1. Corridor licensing: one settlement-corridor licence per member nation
       (54 total). Each licence specifies source currency, target clearing
       currency (USD through IFICH), and an ISO-20022 rail binding.
    2. AfCFTA regulatory-harmonization charter (one harmonization record
       per member, anchoring to the AU AfCFTA agreement effective 2021-01-01).
    3. Consumer-protection framework (ombudsman endpoint + dispute
       escalation tier map per member).
    4. Licensing authority: AML/KYC minimum thresholds (FATF-aligned
       baselines) per corridor.
"""

from __future__ import annotations

import uuid
from typing import Any, Dict, List

from korenet_infrastructure.sovereign.treasury_vault import AFRICA_NATIONS

from ._base import BaseModuleOrchestrator, utcnow

_AFCFTA_EFFECTIVE_DATE = "2021-01-01"
_SETTLEMENT_CLEARING_CCY = "USD"


class AFRAGenesisOrchestrator(BaseModuleOrchestrator):
    MODULE_NAME = "AFRA"
    MODULE_SLUG = "afra"
    SPEC_VERSION = "1"

    def _required_counters(self) -> List[str]:
        return [
            "corridor_licences",
            "harmonization_records",
            "consumer_protection_registrations",
            "aml_kyc_thresholds",
        ]

    def _build_state(self) -> Dict[str, Any]:
        corridor_licences: List[Dict[str, Any]] = []
        harmonization_records: List[Dict[str, Any]] = []
        consumer_protection: List[Dict[str, Any]] = []
        aml_kyc: List[Dict[str, Any]] = []
        dispute_tier_map: List[Dict[str, Any]] = []

        now = utcnow()
        for n in AFRICA_NATIONS:
            licence_id = f"AFRA-LIC-{n['iso3']}-{uuid.uuid4().hex[:8].upper()}"

            corridor_licences.append(
                {
                    "posting_type": "CORRIDOR_LICENCE",
                    "licence_id": licence_id,
                    "member_iso3": n["iso3"],
                    "member_country": n["name"],
                    "source_currency": n["currency"],
                    "clearing_currency": _SETTLEMENT_CLEARING_CCY,
                    "rail_binding": "ISO20022-PACS008",
                    "clearing_house": "IFICH",
                    "status": "ACTIVE",
                    "issued_at": now,
                }
            )

            harmonization_records.append(
                {
                    "posting_type": "AFCFTA_HARMONIZATION",
                    "member_iso3": n["iso3"],
                    "afcfta_protocol": "Trade in Services (Phase I)",
                    "effective_from": _AFCFTA_EFFECTIVE_DATE,
                    "tariff_alignment_bps": 0,
                    "registered_at": now,
                }
            )

            consumer_protection.append(
                {
                    "posting_type": "CONSUMER_PROTECTION",
                    "member_iso3": n["iso3"],
                    "ombudsman_uri": f"https://afra.korenet.cloud/ombudsman/{n['iso2'].lower()}",
                    "max_resolution_days": 30,
                    "opened_at": now,
                }
            )

            aml_kyc.append(
                {
                    "posting_type": "AML_KYC_THRESHOLD",
                    "member_iso3": n["iso3"],
                    # FATF CDD thresholds: occasional transaction USD 1,000 /
                    # wire transfer USD 1,000 / prescribed reporting USD 10,000.
                    "cdd_threshold_usd": 1000,
                    "wire_threshold_usd": 1000,
                    "prescribed_reporting_usd": 10000,
                    "sanctions_list": "UN-EU-OFAC",
                    "effective_from": now,
                }
            )

            dispute_tier_map.append(
                {
                    "posting_type": "DISPUTE_TIERS",
                    "member_iso3": n["iso3"],
                    "tier_1_days": 5,
                    "tier_2_days": 15,
                    "tier_3_days": 45,
                    "registered_at": now,
                }
            )

        state: Dict[str, Any] = {
            "corridor_licences": corridor_licences,
            "harmonization_records": harmonization_records,
            "consumer_protection_registrations": consumer_protection,
            "aml_kyc_thresholds": aml_kyc,
            "dispute_tier_maps": dispute_tier_map,
            "counters": {
                "corridor_licences": len(corridor_licences),
                "harmonization_records": len(harmonization_records),
                "consumer_protection_registrations": len(consumer_protection),
                "aml_kyc_thresholds": len(aml_kyc),
                "dispute_tier_maps": len(dispute_tier_map),
            },
        }
        return state
