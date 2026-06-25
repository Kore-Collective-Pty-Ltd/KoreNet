"""Fail-closed guard for synthetic portal/dashboard API responses.

Vendored from services/shared/korenet_no_stubs.py so the command-dashboard
container image (whose Docker build context is this directory only) can import
it. Keep in sync with the shared copy.
"""
from __future__ import annotations

import os
from functools import wraps
from typing import Callable, TypeVar

from flask import jsonify

F = TypeVar("F", bound=Callable)


def stubs_disabled() -> bool:
    return os.environ.get("NO_STUBS", "true").strip().lower() in {
        "1",
        "true",
        "yes",
        "on",
    }


def reject_synthetic(endpoint: str):
    if not stubs_disabled():
        return None
    return (
        jsonify(
            {
                "success": False,
                "error": "SYNTHETIC_ENDPOINT_DISABLED",
                "detail": (
                    f"{endpoint} requires live KoreNet.API integration; "
                    "synthetic responses are disabled (NO_STUBS=true)."
                ),
                "sovereignStack": "primeval-grandmaster-omega-ultra-apex",
                "omnivision": True,
            }
        ),
        503,
    )


def no_synthetic_api(fn: F) -> F:
    @wraps(fn)
    def wrapper(*args, **kwargs):
        from flask import request

        blocked = reject_synthetic(request.path)
        if blocked is not None:
            return blocked
        return fn(*args, **kwargs)

    return wrapper  # type: ignore[return-value]
