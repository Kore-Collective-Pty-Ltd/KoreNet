"""Fabric channel lifecycle publication + KoreChain anchoring for the bridge.

Canonical channels used by the bridge:
  * ``settlement-channel``   - value/settlement state transitions
  * ``oracle-channel``       - oracle attestation / proof events
  * ``notification-channel`` - operator notifications
  * ``krpt-channel``         - KRPT visibility triggers

Consistency model: every lifecycle event is **durably committed** to the
production append-only audit store (``persist_event``) before the bridge
advances. That durable, hash-chained, KoreChain-anchored record is the
consistency guarantee. Hyperledger Fabric chaincode broadcast is layered on top
as inter-module distribution when a Fabric gateway is wired in; a broadcast
failure on a consistency-critical event fails the transfer closed.
"""

from __future__ import annotations

import logging
from typing import Any, Callable, Dict, List, Optional

from korenet_infrastructure.api.business_module_base import persist_event
from korenet_infrastructure.services.korechain_anchor_client import anchor_payload

from .models import BridgeError, BridgeErrorCode

logger = logging.getLogger("KoreNet.LifeBridge.Channels")

SETTLEMENT_CHANNEL = "settlement-channel"
ORACLE_CHANNEL = "oracle-channel"
NOTIFICATION_CHANNEL = "notification-channel"
KRPT_CHANNEL = "krpt-channel"

CANONICAL_CHANNELS = (
    SETTLEMENT_CHANNEL,
    ORACLE_CHANNEL,
    NOTIFICATION_CHANNEL,
    KRPT_CHANNEL,
)

_EVENTS_MODULE = "life-bridge-events"

# A Fabric broadcaster has the signature of
# FabricChannelManager.publish_service_event:
#   (event_type: str, event_data: dict, channel: str) -> awaitable[str]
FabricBroadcaster = Callable[[str, Dict[str, Any], str], Any]

# Process-wide Fabric channel manager, registered by the Fabric DB service on
# startup. Wiring Fabric to the bridge (and escrow) means setting this so bridge
# lifecycle + escrow events are broadcast to the canonical channels in addition
# to the durable append-only commit.
_FABRIC_MANAGER: Any = None


def set_fabric_channel_manager(manager: Any) -> None:
    """Register the running FabricChannelManager so the bridge broadcasts to it."""
    global _FABRIC_MANAGER
    _FABRIC_MANAGER = manager


def build_fabric_broadcaster() -> Optional[FabricBroadcaster]:
    """Return the registered Fabric broadcaster, or None (durable-only)."""
    mgr = _FABRIC_MANAGER
    if mgr is None:
        return None
    publish = getattr(mgr, "publish_service_event", None)
    return publish if callable(publish) else None


class BridgeEventPublisher:
    """Durable + (optional) Fabric channel publisher, fail-closed-aware."""

    def __init__(self, fabric_broadcaster: Optional[FabricBroadcaster] = None) -> None:
        self._broadcaster = fabric_broadcaster

    def publish(
        self,
        channel: str,
        event_type: str,
        data: Dict[str, Any],
        *,
        consistency_critical: bool = False,
    ) -> str:
        if channel not in CANONICAL_CHANNELS:
            raise BridgeError(
                BridgeErrorCode.EVENT_PUBLISH_FAILED,
                f"Refusing to publish to non-canonical channel '{channel}'.",
                http_status=500,
                context={"channel": channel},
            )
        transfer_id = str(data.get("transferId") or data.get("correlationId") or "")
        # 1. Durable, append-only commit - the consistency record.
        try:
            event_id = persist_event(
                _EVENTS_MODULE,
                f"PUBLISH:{channel}:{event_type}",
                transfer_id or event_type,
                {"channel": channel, "eventType": event_type, "data": data},
            )
        except Exception as exc:  # noqa: BLE001 - fail-closed on durable commit failure
            raise BridgeError(
                BridgeErrorCode.EVENT_PUBLISH_FAILED,
                f"Durable event commit failed for {channel}/{event_type}: {exc}",
                http_status=500,
                context={"channel": channel, "eventType": event_type},
            ) from exc

        # 2. Optional Fabric chaincode broadcast (inter-module distribution).
        if self._broadcaster is not None:
            try:
                self._broadcast(event_type, {**data, "eventId": event_id}, channel)
            except Exception as exc:  # noqa: BLE001
                if consistency_critical:
                    raise BridgeError(
                        BridgeErrorCode.EVENT_PUBLISH_FAILED,
                        f"Fabric broadcast failed on consistency-critical event "
                        f"{channel}/{event_type}: {exc}",
                        http_status=502,
                        context={"channel": channel, "eventType": event_type},
                    ) from exc
                logger.warning(
                    "Non-critical Fabric broadcast failed for %s/%s: %s",
                    channel,
                    event_type,
                    exc,
                )
        return event_id

    def _broadcast(self, event_type: str, data: Dict[str, Any], channel: str) -> None:
        """Invoke the injected Fabric broadcaster, handling sync or async."""
        result = self._broadcaster(event_type, data, channel)  # type: ignore[misc]
        if hasattr(result, "__await__"):
            import asyncio

            try:
                loop = asyncio.get_running_loop()
            except RuntimeError:
                loop = None
            if loop and loop.is_running():
                # Schedule without blocking an already-running loop.
                loop.create_task(result)  # type: ignore[arg-type]
            else:
                asyncio.run(result)  # type: ignore[arg-type]


def anchor_to_korechain(
    *,
    kore_id: str,
    uetr: str,
    pid: str,
    artifacts: Dict[str, Any],
) -> str:
    """Anchor a proof artifact to KoreChain; return the anchor reference.

    Uses the production ``anchor_payload`` (HTTP to KoreChain with deterministic
    local-hash fallback). Raises :class:`BridgeError` only if anchoring cannot
    produce any reference at all.
    """
    try:
        result = anchor_payload(
            kore_id=kore_id, uetr=uetr, pid=pid, artifacts=artifacts
        )
    except Exception as exc:  # noqa: BLE001
        raise BridgeError(
            BridgeErrorCode.ANCHOR_FAILED,
            f"KoreChain anchoring failed: {exc}",
            http_status=502,
            context={"koreId": kore_id},
        ) from exc
    ref = str(result.get("txId") or result.get("anchorHash") or "")
    if not ref:
        raise BridgeError(
            BridgeErrorCode.ANCHOR_FAILED,
            "KoreChain anchoring returned no reference.",
            http_status=502,
            context={"koreId": kore_id},
        )
    return ref
