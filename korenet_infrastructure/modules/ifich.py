"""IFICH (Financial & Information Clearing House) genesis orchestrator.

IFICH is the neutral truth-engine for the African ecosystem — every corridor
settles through it so cross-border flows are netted, notarised, and given
settlement finality. At genesis it must record:

    1. Member institutions (every central bank + sovereign treasury vault).
    2. Neutral-nostro clearing accounts, one per participating currency.
    3. Bilateral netting rings (each member is paired with every other — a
       full mesh of C(54,2) = 1,431 pairs — so batch netting is possible
       from t=0).
    4. Notarisation keys (SHA-256 over a per-member canonical identifier).
    5. Settlement-finality rules: finality_rule = "T+0_KORECHAIN_BLOCK"
       for on-chain legs, "T+1_PACS008" for fiat legs.

The output is consumed by the ProductActivationLauncher so every ecosystem
product registers its settlement path with IFICH before going live.
"""

from __future__ import annotations

import hashlib
from itertools import combinations
from typing import Any, Dict, List

from korenet_infrastructure.sovereign.treasury_vault import AFRICA_NATIONS

from ._base import BaseModuleOrchestrator, utcnow


def _notary_key(identifier: str) -> str:
    return hashlib.sha256(f"IFICH|v1|{identifier}".encode("utf-8")).hexdigest()


class IFICHGenesisOrchestrator(BaseModuleOrchestrator):
    MODULE_NAME = "IFICH"
    MODULE_SLUG = "ifich"
    SPEC_VERSION = "1"

    def _required_counters(self) -> List[str]:
        return [
            "members",
            "clearing_accounts",
            "netting_rings",
            "notarisation_keys",
            "finality_rules",
        ]

    def _build_state(self) -> Dict[str, Any]:
        now = utcnow()
        member_postings: List[Dict[str, Any]] = []
        clearing_accounts: List[Dict[str, Any]] = []
        netting_rings: List[Dict[str, Any]] = []
        notarisation_postings: List[Dict[str, Any]] = []
        finality_postings: List[Dict[str, Any]] = []

        seen_currencies: Dict[str, int] = {}
        member_ids: List[str] = []
        for n in AFRICA_NATIONS:
            member_id = f"IFICH-MBR-{n['iso3']}"
            member_ids.append(member_id)
            member_postings.append(
                {
                    "posting_type": "MEMBER_INSTITUTION",
                    "member_id": member_id,
                    "country_iso3": n["iso3"],
                    "country": n["name"],
                    "central_bank": n["central_bank"],
                    "role": "CLEARING_MEMBER",
                    "status": "ACTIVE",
                    "admitted_at": now,
                }
            )
            notarisation_postings.append(
                {
                    "posting_type": "NOTARISATION_KEY",
                    "member_id": member_id,
                    "key_sha256": _notary_key(member_id),
                    "registered_at": now,
                }
            )
            seen_currencies[n["currency"]] = seen_currencies.get(n["currency"], 0) + 1

        # Neutral clearing account per currency (+ USD clearing).
        for ccy in sorted(set(list(seen_currencies.keys()) + ["USD"])):
            clearing_accounts.append(
                {
                    "posting_type": "CLEARING_ACCOUNT",
                    "currency": ccy,
                    "account_id": f"IFICH-NOSTRO-{ccy}",
                    "account_type": "NEUTRAL_NOSTRO",
                    "opened_at": now,
                }
            )

        # Bilateral netting rings — full mesh (C(n,2) pairs).
        for a, b in combinations(member_ids, 2):
            netting_rings.append(
                {
                    "posting_type": "NETTING_RING",
                    "member_a": a,
                    "member_b": b,
                    "netting_basis": "BILATERAL_NETTING",
                    "cycle": "T+0",
                    "opened_at": now,
                }
            )

        # Settlement-finality rule posting (one per rail class).
        for rail, rule in [
            ("KORECHAIN_EVM", "T+0_KORECHAIN_BLOCK"),
            ("KOREBTC", "T+0_KOREBTC_BLOCK"),
            ("PACS008_FIAT", "T+1_PACS008"),
            ("SAMOS_RTGS", "T+0_SAMOS_RTGS"),
            ("PACS009_COV", "T+0_PACS009_COV"),
        ]:
            finality_postings.append(
                {
                    "posting_type": "FINALITY_RULE",
                    "rail_class": rail,
                    "finality_rule": rule,
                    "effective_from": now,
                }
            )

        state: Dict[str, Any] = {
            "members": member_postings,
            "clearing_accounts": clearing_accounts,
            "netting_rings": netting_rings,
            "notarisation_keys": notarisation_postings,
            "finality_rules": finality_postings,
            "counters": {
                "members": len(member_postings),
                "clearing_accounts": len(clearing_accounts),
                "netting_rings": len(netting_rings),
                "notarisation_keys": len(notarisation_postings),
                "finality_rules": len(finality_postings),
            },
        }
        return state
