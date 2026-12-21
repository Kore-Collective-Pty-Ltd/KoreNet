# -*- coding: utf-8 -*-
"""Resolve the C# korenet-api host for ledger / GFO / settlement rails.

FastAPI shares ``api.korenet.cloud`` but does not serve ``/api/v1/ledger/*``.
Sovereign payment scripts must target ``bank-api.korenet.cloud`` (or explicit override).
"""
from __future__ import annotations

import os

DEFAULT_SOVEREIGN_API_BASE = "https://bank-api.korenet.cloud"


def resolve_sovereign_api_base() -> str:
    for name in (
        "KORENET_BANK_API_URL",
        "KORENET_SOVEREIGN_API_URL",
        "KORENET_API_URL",
    ):
        raw = (os.environ.get(name) or "").strip().rstrip("/")
        if raw:
            return raw
    return DEFAULT_SOVEREIGN_API_BASE


def apply_sovereign_api_base_env() -> str:
    base = resolve_sovereign_api_base()
    os.environ.setdefault("KORENET_BANK_API_URL", base)
    os.environ.setdefault("KORENET_SOVEREIGN_API_URL", base)
    os.environ.setdefault("KORENET_API_URL", base)
    return base
