#!/usr/bin/env python3
"""Fail-closed PNR GO-LIVE preflight check (mirrors Tools/runbook-executor/pnrPreflight.ts)."""

from __future__ import annotations

import json
import os
import ssl
import time
import urllib.error
import urllib.request
from typing import Any, Dict, Tuple


def _pick_state(body: Dict[str, Any]) -> str | None:
    state = body.get("state", body.get("State"))
    if isinstance(state, str):
        return state
    if state == 0:
        return "NotArmed"
    if state == 1:
        return "Armed"
    if state == 2:
        return "Revoked"
    return None


def _pick_kill_switch(body: Dict[str, Any]) -> bool | None:
    if isinstance(body.get("killSwitchArmed"), bool):
        return body["killSwitchArmed"]
    if isinstance(body.get("KillSwitchArmed"), bool):
        return body["KillSwitchArmed"]
    return None


def evaluate_status(body: Dict[str, Any]) -> Tuple[bool, str, Dict[str, Any]]:
    state = _pick_state(body)
    kill = _pick_kill_switch(body)
    if state is None or kill is None:
        return False, "PNR_PREFLIGHT_MALFORMED_RESPONSE", body
    if kill:
        return False, "PNR_KILL_SWITCH_ARMED", body
    if state != "Armed":
        return False, "PNR_GO_LIVE_NOT_ARMED", body
    return True, "ARMED", body


def _fetch_once(url: str, bearer: str | None, timeout: float) -> Tuple[int | None, Dict[str, Any] | str]:
    req = urllib.request.Request(url, method="GET")
    req.add_header("Accept", "application/json")
    if bearer:
        req.add_header("Authorization", f"Bearer {bearer.strip()}")
    context = ssl.create_default_context()
    try:
        with urllib.request.urlopen(req, timeout=timeout, context=context) as resp:  # noqa: S310
            text = resp.read().decode("utf-8", errors="replace")
            return resp.status, json.loads(text) if text else {}
    except urllib.error.HTTPError as exc:
        return exc.code, exc.read().decode("utf-8", errors="replace")
    except (urllib.error.URLError, TimeoutError, OSError) as exc:
        return None, str(exc)


def fetch_pnr_status(
    base_url: str | None = None,
    token: str | None = None,
    timeout: float | None = None,
) -> Tuple[int | None, Dict[str, Any] | str]:
    """Fetch the PNR status with a bounded retry for transient network stalls.

    The koreops-pnr status endpoint intermittently answers slowly (~6s+),
    and runner-side port-forwards add further jitter; a single 15s read was
    enough to refuse whole governed dispatches. Retries are bounded and any
    final failure still reports a network error (fail-closed).

    Env:
      PNR_PREFLIGHT_TIMEOUT      per-attempt timeout seconds (default 30)
      PNR_PREFLIGHT_ATTEMPTS     max attempts (default 3)
      PNR_PREFLIGHT_RETRY_DELAY  seconds between attempts (default 2)
    """
    if os.getenv("PNR_PREFLIGHT_DISABLED", "").lower() == "true":
        return 200, {"state": "Armed", "killSwitchArmed": False, "bootstrapExemption": True}

    url_base = (base_url or os.getenv("PNR_PREFLIGHT_URL") or "https://pnr.korenet.cloud").rstrip("/")
    status_path = os.getenv("PNR_PREFLIGHT_STATUS_PATH", "/api/v1/pnr/go-live/status")
    url = f"{url_base}{status_path}"
    bearer = token or os.getenv("PNR_PREFLIGHT_TOKEN") or os.getenv("PNR_BEARER_TOKEN") or os.getenv("SENTINEL_BEARER")

    if timeout is None:
        timeout = float(os.getenv("PNR_PREFLIGHT_TIMEOUT", "30"))
    attempts = max(1, int(os.getenv("PNR_PREFLIGHT_ATTEMPTS", "3")))
    delay = float(os.getenv("PNR_PREFLIGHT_RETRY_DELAY", "2"))

    last: Tuple[int | None, Dict[str, Any] | str] = (None, "no attempts")
    for i in range(attempts):
        last = _fetch_once(url, bearer, timeout)
        if last[0] is not None:
            return last
        if i + 1 < attempts:
            time.sleep(delay)
    return last


def check_pnr_preflight() -> Dict[str, Any]:
    status_code, body = fetch_pnr_status()
    if status_code != 200 or not isinstance(body, dict):
        return {
            "allowed": False,
            "reason": "PNR_PREFLIGHT_HTTP_ERROR" if status_code else "PNR_PREFLIGHT_NETWORK_ERROR",
            "httpStatus": status_code,
            "detail": body,
        }
    allowed, reason, raw = evaluate_status(body)
    return {
        "allowed": allowed,
        "reason": reason if not allowed else "ARMED",
        "httpStatus": status_code,
        "status": raw,
    }


def main() -> int:
    result = check_pnr_preflight()
    print(json.dumps(result, indent=2))
    return 0 if result.get("allowed") else 1


if __name__ == "__main__":
    raise SystemExit(main())
