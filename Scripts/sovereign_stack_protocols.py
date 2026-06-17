"""Shared sovereign stack protocol constants for gated runbook execution."""

from __future__ import annotations

import os

DEFAULT_SOVEREIGN_STACK = [
    "Omega777",
    "Godmode",
    "Eternal",
]

FULL_SOVEREIGN_STACK = [
    "Omega-Ultra-Apex-Sovereign",
    "Omega777",
    "Godmode",
    "Eternal",
    "LIFE",
    "Genesis",
    "Supreme-Satoshi",
    "PNR",
    "GBCC",
    "LICK",
]


def parse_sovereign_stack(raw: str | None = None) -> list[str]:
    value = (raw or os.getenv("KORENET_SOVEREIGN_STACK", "")).strip()
    if not value:
        return list(DEFAULT_SOVEREIGN_STACK)
    return [part.strip() for part in value.split(",") if part.strip()]


def sovereign_stack_parameters(extra: dict | None = None) -> dict:
    stack = parse_sovereign_stack()
    params = {
        "sovereignStack": stack,
        "sovereignStackMode": True,
        "protocols": {
            "Omega777": "Omega777" in stack,
            "Godmode": "Godmode" in stack,
            "Eternal": "Eternal" in stack,
        },
    }
    if extra:
        params.update(extra)
    return params
