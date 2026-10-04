"""LIFE (Asset Lifecycle) genesis orchestrator.

LIFE is the ecosystem-wide asset lifecycle registry that binds every
product/instrument to a deterministic state machine:

    NEW → PROVISIONED → ACTIVATED → LIVE → (SUSPENDED | REDEEMED | BURNED)

Every ecosystem product gets a lifecycle record at genesis so the
ProductActivationLauncher can drive NEW → LIVE transitions under audit.

Genesis outputs:

    1. Instrument catalog (one entry per ecosystem product — token +
       non-token instruments).
    2. State-machine charter (allowed transitions + guard conditions).
    3. Initial lifecycle postings (every product starts at NEW).
"""

from __future__ import annotations

from typing import Any, Dict, List

from ._base import BaseModuleOrchestrator, utcnow

# Canonical ecosystem product catalog consumed by both LIFE and the
# ProductActivationLauncher. Keeping it in LIFE keeps it authoritative.
ECOSYSTEM_PRODUCTS: List[Dict[str, Any]] = [
    {"symbol": "AFRI", "name": "AFRI Governance Token", "class": "TOKEN_ERC20_VOTES"},
    {"symbol": "FUX", "name": "FUX Fuel Token", "class": "TOKEN_ERC20"},
    {"symbol": "HELP", "name": "HELP Relief Token", "class": "TOKEN_ERC20"},
    {"symbol": "KoreCoin", "name": "KoreCoin", "class": "TOKEN_ERC20"},
    {"symbol": "KoreSilver", "name": "KoreSilver", "class": "TOKEN_ERC20"},
    {
        "symbol": "KoreSovereign",
        "name": "KoreSovereign (legacy)",
        "class": "TOKEN_ERC20",
    },
    {
        "symbol": "KoreBond",
        "name": "KoreBond (series)",
        "class": "INSTRUMENT_BOND_ERC1155",
    },
    {"symbol": "KoreUBI", "name": "KoreUBI", "class": "TOKEN_ERC20"},
    {
        "symbol": "KoreCard",
        "name": "KoreCard Stored-Value",
        "class": "TOKEN_ERC20_CARD",
    },
    {"symbol": "KoreDAO", "name": "KoreDAO Governor", "class": "GOVERNANCE_GOVERNOR"},
    {"symbol": "KoreTimelock", "name": "KoreTimelock", "class": "GOVERNANCE_TIMELOCK"},
    {"symbol": "PMIR", "name": "PaymentMirror Token", "class": "TOKEN_ERC20_UETR"},
    {"symbol": "M1", "name": "KoreStableV2 (M1)", "class": "MONETARY_M1"},
    {"symbol": "M2", "name": "KoreSovereignV2 (M2)", "class": "MONETARY_M2"},
]


class LIFEGenesisOrchestrator(BaseModuleOrchestrator):
    MODULE_NAME = "LIFE"
    MODULE_SLUG = "life"
    SPEC_VERSION = "1"

    def _required_counters(self) -> List[str]:
        return ["instruments", "charter_transitions", "lifecycle_postings"]

    def _build_state(self) -> Dict[str, Any]:
        now = utcnow()
        charter_transitions: List[Dict[str, Any]] = []

        # Deterministic allowed transitions (state-machine charter).
        charter = [
            ("NEW", "PROVISIONED", "artefacts_pinned"),
            ("PROVISIONED", "ACTIVATED", "controller_wired"),
            ("ACTIVATED", "LIVE", "first_post_genesis_event"),
            ("LIVE", "SUSPENDED", "compliance_or_ops_hold"),
            ("SUSPENDED", "LIVE", "hold_cleared"),
            ("LIVE", "REDEEMED", "underlying_settled"),
            ("LIVE", "BURNED", "full_burn_executed"),
        ]
        for src, dst, guard in charter:
            charter_transitions.append(
                {
                    "posting_type": "LIFE_CHARTER_TRANSITION",
                    "from_state": src,
                    "to_state": dst,
                    "guard": guard,
                    "ratified_at": now,
                }
            )

        instruments: List[Dict[str, Any]] = []
        lifecycle_postings: List[Dict[str, Any]] = []
        for p in ECOSYSTEM_PRODUCTS:
            instruments.append(
                {
                    "posting_type": "LIFE_INSTRUMENT_REGISTRATION",
                    "symbol": p["symbol"],
                    "name": p["name"],
                    "class": p["class"],
                    "registered_at": now,
                }
            )
            lifecycle_postings.append(
                {
                    "posting_type": "LIFE_LIFECYCLE_EVENT",
                    "symbol": p["symbol"],
                    "from_state": None,
                    "to_state": "NEW",
                    "event": "GENESIS_REGISTRATION",
                    "at": now,
                }
            )

        state: Dict[str, Any] = {
            "instruments": instruments,
            "charter_transitions": charter_transitions,
            "lifecycle_postings": lifecycle_postings,
            "counters": {
                "instruments": len(instruments),
                "charter_transitions": len(charter_transitions),
                "lifecycle_postings": len(lifecycle_postings),
            },
        }
        return state
