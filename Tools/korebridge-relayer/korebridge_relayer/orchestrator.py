"""Optional correlation feedback to the KoreNet orchestrator.

The on-chain lock/mint events do not carry the KoreNet ``koreId``; correlation
is done off-chain. When KOREBRIDGE_ORCHESTRATOR_URL is configured, the relayer
reports the real on-chain tx hashes so the orchestrator (or an operator job)
can attach ``source_tx_hash`` to the matching CrossChainTransferRequest. When
unset, this is a no-op (the relayer still performs the on-chain mint/release).
"""
from __future__ import annotations

import logging
from typing import Any

import requests

logger = logging.getLogger("korebridge.orchestrator")


class OrchestratorClient:
    def __init__(self, url: str | None, token: str | None = None, timeout_s: int = 15) -> None:
        self._url = url.rstrip("/") if url else None
        self._token = token
        self._timeout_s = timeout_s

    @property
    def enabled(self) -> bool:
        return self._url is not None

    def report_bridge_event(self, event: dict[str, Any]) -> None:
        if not self._url:
            return
        headers = {"Content-Type": "application/json"}
        if self._token:
            headers["Authorization"] = f"Bearer {self._token}"
        try:
            resp = requests.post(
                f"{self._url}/api/v1/korebridge/relayer-events",
                json=event,
                headers=headers,
                timeout=self._timeout_s,
            )
            if resp.status_code >= 300:
                logger.warning(
                    "orchestrator feedback non-2xx %s: %s", resp.status_code, resp.text[:200]
                )
        except requests.RequestException as exc:
            # Best-effort: correlation feedback must never block the on-chain relay.
            logger.warning("orchestrator feedback failed: %s", exc)
