#!/usr/bin/env python3
import json
import os
import sys
import time
from typing import List, Tuple
from urllib import error as urllib_error
from urllib import request as urllib_request

POLL_INTERVAL_SECONDS = int(os.getenv("KORENET_ADAPTIVE_POLL_SECONDS", "10"))
SIGNAL_ENDPOINTS = [
    endpoint.strip()
    for endpoint in os.getenv("KORENET_ADAPTIVE_SIGNAL_ENDPOINTS", "").split(",")
    if endpoint.strip()
]


def load_signal(endpoint: str) -> Tuple[str, str]:
    req = urllib_request.Request(endpoint, headers={"Accept": "application/json"})
    with urllib_request.urlopen(req, timeout=5) as response:
        payload = json.loads(response.read().decode("utf-8") or "{}")

    status = str(payload.get("status") or payload.get("gateway_status") or "unknown").lower()
    if status not in {"healthy", "stable", "degraded", "critical", "unhealthy"}:
        status = "unknown"

    return endpoint, status


def determine_state(signals: List[Tuple[str, str]]) -> str:
    states = [status for _, status in signals]
    if any(state in {"critical", "unhealthy", "unknown"} for state in states):
        return "critical"
    if any(state == "degraded" for state in states):
        return "degraded"
    return "stable"


def main() -> int:
    if not SIGNAL_ENDPOINTS:
        print("No adaptive signal endpoints configured. Set KORENET_ADAPTIVE_SIGNAL_ENDPOINTS.", file=sys.stderr)
        return 2

    print("=== ADAPTIVE MODE START ===")

    while True:
        signals: List[Tuple[str, str]] = []

        for endpoint in SIGNAL_ENDPOINTS:
            try:
                signals.append(load_signal(endpoint))
            except (urllib_error.URLError, urllib_error.HTTPError, TimeoutError, json.JSONDecodeError) as exc:
                print(f"Signal read failed for {endpoint}: {exc}")
                signals.append((endpoint, "unknown"))

        state = determine_state(signals)
        print(f"Current system state: {state}")
        print("Signals:")
        for endpoint, signal_state in signals:
            print(f" - {endpoint}: {signal_state}")

        if state == "stable":
            print("Continuing rollout / normal operation")
        elif state == "degraded":
            print("Reducing rollout concurrency and monitoring closely")
        else:
            print("Pausing rollout and recommending rollback")

        time.sleep(POLL_INTERVAL_SECONDS)


if __name__ == "__main__":
    raise SystemExit(main())
