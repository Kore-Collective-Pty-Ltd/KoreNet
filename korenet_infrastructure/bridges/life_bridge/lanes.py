"""Policy- and asset-driven lane selection for the L.I.F.E. Bridge.

Lane selection is never hard-coded by a brittle switch on chain names. It is a
function of (asset definition, corridor policy, governance toggle, optional
caller request). Selection is deterministic and fail-closed.
"""

from __future__ import annotations

from .config import AssetDefinition, CorridorPolicy, LifeBridgeConfig
from .models import BridgeError, BridgeErrorCode, BridgeLane, BridgeRequest


def select_lane(
    request: BridgeRequest,
    asset: AssetDefinition,
    corridor: CorridorPolicy,
    config: LifeBridgeConfig,
) -> BridgeLane:
    """Resolve the execution lane, fail-closed.

    Precedence:
      1. If the caller requested a specific lane, it must be permitted by the
         asset AND (for BURN_AND_MINT) by sovereign governance. Otherwise reject.
      2. Otherwise pick the most constrained safe default:
         - LOCK_AND_MINT for vault-backed / wrapped flows (the canonical default).
         - HTLC_ATOMIC_SWAP only when the corridor supports atomic swap AND the
           asset allows it AND no encumbrance-until-proof requirement applies.
      3. BURN_AND_MINT is never selected automatically - it must be explicitly
         requested AND fully authorised.
    """
    requested = request.requested_lane

    if requested is not None:
        if requested not in asset.lanes_allowed:
            raise BridgeError(
                BridgeErrorCode.LANE_NOT_ALLOWED,
                f"Lane {requested.value} is not permitted for asset {asset.symbol}.",
                http_status=403,
                context={"asset": asset.symbol, "lane": requested.value},
            )
        if requested == BridgeLane.BURN_AND_MINT:
            _assert_burn_mint_authorised(asset, config)
        if (
            requested == BridgeLane.HTLC_ATOMIC_SWAP
            and not corridor.atomic_swap_supported
        ):
            raise BridgeError(
                BridgeErrorCode.LANE_NOT_ALLOWED,
                f"Corridor {corridor.corridor} does not support atomic swap.",
                http_status=403,
                context={"corridor": corridor.corridor},
            )
        if requested == BridgeLane.VALE_EXCHANGE and not corridor.vale_exchange_supported:
            raise BridgeError(
                BridgeErrorCode.LANE_NOT_ALLOWED,
                f"Corridor {corridor.corridor} does not support Vale exchange lane.",
                http_status=403,
                context={"corridor": corridor.corridor},
            )
        return requested

    # Automatic selection - safe defaults only.
    if BridgeLane.LOCK_AND_MINT in asset.lanes_allowed:
        return BridgeLane.LOCK_AND_MINT
    if (
        corridor.atomic_swap_supported
        and BridgeLane.HTLC_ATOMIC_SWAP in asset.lanes_allowed
    ):
        return BridgeLane.HTLC_ATOMIC_SWAP

    raise BridgeError(
        BridgeErrorCode.LANE_UNRESOLVABLE,
        f"No safe default lane resolvable for asset {asset.symbol} on "
        f"corridor {corridor.corridor}. BURN_AND_MINT must be explicitly requested.",
        http_status=422,
        context={"asset": asset.symbol, "corridor": corridor.corridor},
    )


def _assert_burn_mint_authorised(
    asset: AssetDefinition, config: LifeBridgeConfig
) -> None:
    """BURN_AND_MINT requires both asset issuer authority and governance toggle."""
    if not asset.burn_mint_authority:
        raise BridgeError(
            BridgeErrorCode.BURN_MINT_FORBIDDEN,
            f"Asset {asset.symbol} is not sovereign supply-controlled; "
            f"burn-and-mint is forbidden.",
            http_status=403,
            context={"asset": asset.symbol},
        )
    if not config.allow_burn_mint:
        raise BridgeError(
            BridgeErrorCode.BURN_MINT_FORBIDDEN,
            "Burn-and-mint lane is disabled by sovereign governance "
            "(LIFE_BRIDGE_ALLOW_BURN_MINT is not enabled).",
            http_status=403,
            context={"asset": asset.symbol},
        )
