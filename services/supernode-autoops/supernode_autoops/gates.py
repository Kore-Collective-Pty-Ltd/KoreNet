"""Owner kill-switch gate (read-only view of the PNR go-live status).

The owner kill-switch is supreme: when armed, the controller halts the whole
cycle. When the status cannot be read the controller drops to observe-only
(read-only probes still run, no work order is proposed) unless PNR_REQUIRED
is explicitly disabled for local development.
"""

from __future__ import annotations

import json
import urllib.request
from dataclasses import dataclass
from typing import Any, Callable, Optional

CLEAR, ARMED, UNREADABLE = "CLEAR", "ARMED", "UNREADABLE"


@dataclass(frozen=True)
class GateState:
    state: str
    detail: str

    def as_dict(self) -> dict:
        return {"state": self.state, "detail": self.detail}


def read_kill_switch(
    url: str,
    token: str = "",
    *,
    required: bool = True,
    timeout: float = 5.0,
    opener: Optional[Callable[..., Any]] = None,
) -> GateState:
    if not url:
        result = GateState(UNREADABLE, "PNR_STATUS_URL not configured")
    else:
        try:
            req = urllib.request.Request(url, method="GET")
            if token:
                req.add_header("Authorization", f"Bearer {token}")
            with (opener or urllib.request.urlopen)(req, timeout=timeout) as resp:
                body = json.loads(resp.read().decode("utf-8"))
            armed = body.get("killSwitchArmed") if isinstance(body, dict) else None
            if not isinstance(armed, bool):
                raise ValueError("killSwitchArmed missing or not a boolean")
            result = GateState(
                ARMED if armed else CLEAR,
                f"pnr killSwitchArmed={armed} state={body.get('state')}",
            )
        except Exception as exc:  # noqa: BLE001 - any failure is fail-closed
            result = GateState(
                UNREADABLE, f"pnr status unreadable: {type(exc).__name__}: {exc}"
            )
    if result.state == UNREADABLE and not required:
        return GateState(CLEAR, result.detail + " [PNR_REQUIRED=false]")
    return result
