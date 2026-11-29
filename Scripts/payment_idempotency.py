#!/usr/bin/env python3
"""Compatibility shim — canonical implementation moved to services/shared.

W16-FABRIC-SHARED: ``PaymentGuard`` and the whole claim/finish idempotency
machinery now live in ``services/shared/payment_idempotency.py`` (tracked,
importable by library code such as ``korenet_infrastructure.fabric.client``).
This file previously held the implementation but sits in the gitignored
``Scripts/`` tree, which made it unusable as a shared dependency.

Every existing ``import payment_idempotency`` / ``from payment_idempotency
import ...`` caller keeps working: this module loads the canonical shared
module by file path (avoiding any ``sys.path``/module-name ambiguity with
this shim) and re-exports all of its public names.
"""

from __future__ import annotations

import importlib.util
import os
import sys

_HERE = os.path.dirname(os.path.abspath(__file__))
_SHARED_FILE = os.path.abspath(
    os.path.join(_HERE, os.pardir, "services", "shared", "payment_idempotency.py")
)


def _load_shared():
    if not os.path.isfile(_SHARED_FILE):
        raise ImportError(
            f"canonical payment idempotency module not found at {_SHARED_FILE}"
        )
    spec = importlib.util.spec_from_file_location(
        "korenet_shared_payment_idempotency", _SHARED_FILE
    )
    if spec is None or spec.loader is None:  # pragma: no cover
        raise ImportError(f"cannot load {_SHARED_FILE}")
    mod = importlib.util.module_from_spec(spec)
    # Register before exec so dataclass/typing introspection inside the
    # module resolves its own module object correctly.
    sys.modules[spec.name] = mod
    spec.loader.exec_module(mod)
    return mod


_mod = _load_shared()

__all__ = list(getattr(_mod, "__all__", [])) or [
    _name for _name in dir(_mod) if not _name.startswith("_")
]
for _name in __all__:
    globals()[_name] = getattr(_mod, _name)
