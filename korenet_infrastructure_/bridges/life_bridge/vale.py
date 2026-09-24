"""Vale provider pairing for the L.I.F.E. Bridge.

Pairs the real ``ValeGenericBridge`` (Fabric-first Vale payment/transfer
provider) with the bridge as an optional settlement / off-ramp liquidity
provider. Vale shares the same Fabric channel manager as the bridge, so a
Vale-settled leg publishes to the canonical channels too.

Fail-closed: ``from_environment`` returns ``None`` when Vale API credentials
are not configured - the bridge then simply does not offer the Vale leg rather
than calling an unauthenticated endpoint.
"""

from __future__ import annotations

import asyncio
import os
from decimal import Decimal
from typing import Any, Optional

from .models import BridgeError, BridgeErrorCode, BridgeRequest


class BridgeValeAdapter:
    """Pairs ValeGenericBridge as a settlement/liquidity provider."""

    def __init__(self, vale: Any) -> None:
        self._vale = vale

    @property
    def available(self) -> bool:
        return self._vale is not None

    @classmethod
    def from_environment(
        cls, fabric_manager: Any = None
    ) -> Optional["BridgeValeAdapter"]:
        api_key = os.environ.get("VALE_API_KEY", "").strip()
        if not api_key:
            return None  # not provisioned -> bridge does not offer the Vale leg
        try:
            from services.external_integrations.providers.vale_generic_bridge import (
                ValeGenericBridge,
            )
        except Exception:  # noqa: BLE001 - provider import gate
            return None
        vale = ValeGenericBridge(
            fabric_manager,
            {
                "api_key": api_key,
                "api_secret": os.environ.get("VALE_API_SECRET", ""),
                "merchant_id": os.environ.get("VALE_MERCHANT_ID", ""),
                "api_base_url": os.environ.get(
                    "VALE_API_URL", "https://api.vale.com/v1"
                ),
            },
        )
        return cls(vale)

    def settle_transfer(
        self, request: BridgeRequest, *, amount: Decimal, currency: str
    ) -> dict:
        """Settle a leg via Vale (real ``process_transfer``). Fail-closed."""
        if self._vale is None:
            raise BridgeError(
                BridgeErrorCode.CHAIN_UNCONFIGURED,
                "Vale provider is not configured (set VALE_API_KEY).",
                http_status=503,
                context={"transferId": request.transfer_id},
            )
        transfer_data = {
            "transfer_id": request.transfer_id,
            "amount": float(amount),
            "currency": currency,
            "from_address": request.from_address,
            "to_address": request.to_address,
            "metadata": dict(request.metadata or {}),
        }
        try:
            return _run_async(self._vale.process_transfer(transfer_data))
        except BridgeError:
            raise
        except Exception as exc:  # noqa: BLE001
            raise BridgeError(
                BridgeErrorCode.CHAIN_EXECUTION_FAILED,
                f"Vale settlement failed: {exc}",
                http_status=502,
                context={"transferId": request.transfer_id},
            ) from exc


def _run_async(coro: Any) -> Any:
    """Run a coroutine to completion from sync context (fail-closed)."""
    try:
        loop = asyncio.get_running_loop()
    except RuntimeError:
        loop = None
    if loop and loop.is_running():
        # Already inside an event loop - run in a dedicated loop on a thread.
        import concurrent.futures

        with concurrent.futures.ThreadPoolExecutor(max_workers=1) as pool:
            return pool.submit(asyncio.run, coro).result()
    return asyncio.run(coro)
