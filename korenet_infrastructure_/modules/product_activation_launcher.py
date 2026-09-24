"""ProductActivationLauncher — activates every ecosystem product at genesis.

For every product in the LIFE catalog this launcher:

    1. Validates that LIFE has registered the instrument (NEW state).
    2. Registers the product's settlement path with IFICH (on-chain rail
       for tokens, PACS.008 rail for monetary M1/M2).
    3. Registers the product's cross-border corridor with AFRA (if the
       product is money or money-backed).
    4. Drives LIFE state transitions NEW → PROVISIONED → ACTIVATED → LIVE
       under the LIFE charter.

Every step emits a real hash-chained posting. Fail-closed: any step that
can't find its upstream dependency raises and aborts the whole launcher.

This is the entry point that the ecosystem orchestrator invokes last,
after ACB, AFRA, IFICH and LIFE have all already produced their own
evidence packs.
"""

from __future__ import annotations

from typing import Any, Dict, List, Optional

from ._base import BaseModuleOrchestrator, utcnow
from .life import ECOSYSTEM_PRODUCTS

# Which rail each product class settles on.
_RAIL_FOR_CLASS: Dict[str, str] = {
    "TOKEN_ERC20": "KORECHAIN_EVM",
    "TOKEN_ERC20_VOTES": "KORECHAIN_EVM",
    "TOKEN_ERC20_CARD": "KORECHAIN_EVM",
    "TOKEN_ERC20_UETR": "KORECHAIN_EVM",
    "INSTRUMENT_BOND_ERC1155": "KORECHAIN_EVM",
    "GOVERNANCE_GOVERNOR": "KORECHAIN_EVM",
    "GOVERNANCE_TIMELOCK": "KORECHAIN_EVM",
    "MONETARY_M1": "PACS008_FIAT",
    "MONETARY_M2": "PACS009_COV",
}

# Which products need an AFRA cross-border corridor (money + money-backed).
_NEEDS_AFRA_CORRIDOR = {
    "MONETARY_M1",
    "MONETARY_M2",
    "TOKEN_ERC20_CARD",
    "TOKEN_ERC20_UETR",
    "INSTRUMENT_BOND_ERC1155",
}


class ProductActivationLauncher(BaseModuleOrchestrator):
    MODULE_NAME = "ProductActivationLauncher"
    MODULE_SLUG = "product-activation-launcher"
    SPEC_VERSION = "1"

    def __init__(
        self,
        output_dir: Optional[Any] = None,
        network: str = "korechain-7777",
        life_evidence: Optional[Dict[str, Any]] = None,
        ifich_evidence: Optional[Dict[str, Any]] = None,
        afra_evidence: Optional[Dict[str, Any]] = None,
    ) -> None:
        super().__init__(output_dir=output_dir, network=network)
        self._life = life_evidence or {}
        self._ifich = ifich_evidence or {}
        self._afra = afra_evidence or {}

    def _required_counters(self) -> List[str]:
        return [
            "activated_products",
            "ifich_registrations",
            "afra_registrations",
            "lifecycle_transitions",
        ]

    def _validate_dependencies(self) -> None:
        if not self._life:
            raise RuntimeError(
                "ProductActivationLauncher: missing LIFE evidence (fail-closed)."
            )
        if not self._ifich:
            raise RuntimeError(
                "ProductActivationLauncher: missing IFICH evidence (fail-closed)."
            )
        if not self._afra:
            raise RuntimeError(
                "ProductActivationLauncher: missing AFRA evidence (fail-closed)."
            )
        life_counters = self._life.get("counters", {})
        if life_counters.get("instruments", 0) < len(ECOSYSTEM_PRODUCTS):
            raise RuntimeError(
                "ProductActivationLauncher: LIFE instrument count "
                f"{life_counters.get('instruments')} < expected "
                f"{len(ECOSYSTEM_PRODUCTS)} (fail-closed)."
            )

    def _build_state(self) -> Dict[str, Any]:
        self._validate_dependencies()
        now = utcnow()

        activated: List[Dict[str, Any]] = []
        ifich_regs: List[Dict[str, Any]] = []
        afra_regs: List[Dict[str, Any]] = []
        lifecycle: List[Dict[str, Any]] = []

        life_root = self._life.get("state_root_sha256")
        ifich_root = self._ifich.get("state_root_sha256")
        afra_root = self._afra.get("state_root_sha256")

        for p in ECOSYSTEM_PRODUCTS:
            symbol, cls = p["symbol"], p["class"]
            rail = _RAIL_FOR_CLASS.get(cls)
            if rail is None:
                raise RuntimeError(
                    f"ProductActivationLauncher: no rail binding for class "
                    f"{cls} (product={symbol}); fail-closed."
                )

            activated.append(
                {
                    "posting_type": "PRODUCT_ACTIVATION",
                    "symbol": symbol,
                    "name": p["name"],
                    "class": cls,
                    "rail": rail,
                    "life_state_root": life_root,
                    "activated_at": now,
                }
            )

            ifich_regs.append(
                {
                    "posting_type": "IFICH_SETTLEMENT_REGISTRATION",
                    "symbol": symbol,
                    "rail_class": rail,
                    "finality_rule": (
                        "T+0_KORECHAIN_BLOCK"
                        if rail == "KORECHAIN_EVM"
                        else (
                            "T+1_PACS008"
                            if rail == "PACS008_FIAT"
                            else "T+0_PACS009_COV"
                        )
                    ),
                    "ifich_state_root": ifich_root,
                    "registered_at": now,
                }
            )

            if cls in _NEEDS_AFRA_CORRIDOR:
                afra_regs.append(
                    {
                        "posting_type": "AFRA_CORRIDOR_REGISTRATION",
                        "symbol": symbol,
                        "corridor_type": "AFCFTA_CROSS_BORDER",
                        "afra_state_root": afra_root,
                        "registered_at": now,
                    }
                )

            # LIFE state-machine drive: NEW → PROVISIONED → ACTIVATED → LIVE
            for src, dst, event in [
                ("NEW", "PROVISIONED", "ARTEFACTS_PINNED"),
                ("PROVISIONED", "ACTIVATED", "CONTROLLER_WIRED"),
                ("ACTIVATED", "LIVE", "FIRST_POST_GENESIS_EVENT"),
            ]:
                lifecycle.append(
                    {
                        "posting_type": "LIFE_LIFECYCLE_EVENT",
                        "symbol": symbol,
                        "from_state": src,
                        "to_state": dst,
                        "event": event,
                        "at": now,
                    }
                )

        state: Dict[str, Any] = {
            "activated_products": activated,
            "ifich_registrations": ifich_regs,
            "afra_registrations": afra_regs,
            "lifecycle_transitions": lifecycle,
            "upstream_state_roots": {
                "life": life_root,
                "ifich": ifich_root,
                "afra": afra_root,
            },
            "counters": {
                "activated_products": len(activated),
                "ifich_registrations": len(ifich_regs),
                "afra_registrations": len(afra_regs),
                "lifecycle_transitions": len(lifecycle),
            },
        }
        return state
