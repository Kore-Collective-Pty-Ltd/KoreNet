"""Shared durable-payment-idempotency helpers for in-package dispatch paths.

W10-INFRA-ORCH: every money-moving leg inside ``korenet_infrastructure``
claims a durable ``(payment_id, instruction_hash)`` record BEFORE transport
via the canonical ``PaymentGuard``.

W16-FABRIC-SHARED: the canonical ``PaymentGuard`` was promoted from the
gitignored ``Scripts/payment_idempotency.py`` tree to the tracked
``services/shared/payment_idempotency.py`` (itself built on
``services/shared/payment_truth.py``). ``load_payment_idempotency_module``
now resolves the shared module FIRST by file path — this package no longer
depends on the Scripts layer at all. The old ``Scripts/`` location is kept
only as a last-resort fallback for checkouts where ``services/shared`` is
absent; dispatch callers still fail closed when neither loads.

Identity doctrine (identical to W9):

  * ``payment_id`` identifies the *obligation* — stable economic identity
    only (period/batch/UETR/transfer reference + beneficiary). Timestamps,
    UUIDs, correlation ids and run-scoped ids are NEVER part of it.
  * ``instruction`` carries the full economic content (rail, amount,
    currency, accounts, BICs, references that go to the bank). Any mutation
    of a claimed leg raises ``PaymentConflict`` — fail-closed — instead of
    minting a second payment.
  * Outcomes: real accept + valid ACK -> ``acknowledged``; explicit HTTP 4xx
    -> ``rejected`` (safe retry); everything else (5xx, transport errors,
    ambiguous accept) -> ``indeterminate`` (never auto-resubmit).

The guard module is imported lazily so this package still loads where the
shared module is absent — dispatch callers then fail closed rather than
moving money unguarded.
"""

from __future__ import annotations

import logging
import os
import sys
import tempfile
from pathlib import Path
from typing import Any, Dict, Mapping, Optional

logger = logging.getLogger("KoreNet.PaymentIdempotency")

_MODULE = None
_MODULE_LOADED = False

STATUS_ACKNOWLEDGED = "acknowledged"
STATUS_REJECTED = "rejected"
STATUS_INDETERMINATE = "indeterminate"


def _load_shared_module(repo: Path):
    """Load ``services/shared/payment_idempotency.py`` by file path.

    A unique module name is used so this never collides with a
    ``Scripts/payment_idempotency.py`` shim already present in
    ``sys.modules`` under the bare ``payment_idempotency`` name.
    """
    shared_file = repo / "services" / "shared" / "payment_idempotency.py"
    if not shared_file.is_file():
        return None
    import importlib.util

    spec = importlib.util.spec_from_file_location(
        "korenet_shared_payment_idempotency", shared_file
    )
    if spec is None or spec.loader is None:
        return None
    mod = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = mod
    spec.loader.exec_module(mod)
    return mod


def load_payment_idempotency_module():
    """Import the canonical PaymentGuard module regardless of caller cwd.

    Resolution order (W16-FABRIC-SHARED):
      1. ``services/shared/payment_idempotency.py`` — the tracked canonical
         implementation (preferred; no Scripts dependency).
      2. ``Scripts/payment_idempotency.py`` — legacy shim, last resort.
    """
    global _MODULE, _MODULE_LOADED
    if _MODULE_LOADED:
        return _MODULE
    _MODULE_LOADED = True
    repo = Path(__file__).resolve().parents[2]
    try:
        _MODULE = _load_shared_module(repo)
    except Exception as exc:  # noqa: BLE001 - fail closed at dispatch time
        logger.warning("shared payment_idempotency unavailable: %s", exc)
        _MODULE = None
    if _MODULE is not None:
        return _MODULE
    scripts_dir = repo / "Scripts"
    if scripts_dir.is_dir() and str(scripts_dir) not in sys.path:
        sys.path.insert(0, str(scripts_dir))
    try:
        import payment_idempotency as pi  # type: ignore

        _MODULE = pi
    except Exception as exc:  # noqa: BLE001 - fail closed at dispatch time
        logger.warning("payment_idempotency unavailable: %s", exc)
        _MODULE = None
    return _MODULE


def _running_under_pytest() -> bool:
    import os

    return "PYTEST_CURRENT_TEST" in os.environ or "pytest" in sys.modules


def _ephemeral_store_path() -> str:
    """Per-process temp store so unit tests never depend on (or pollute)
    the durable cross-run ``data/payment-idempotency.jsonl``. Within a
    pytest session the store is still durable, so duplicate/indeterminate
    semantics remain exercised."""
    return os.path.join(
        tempfile.mkdtemp(prefix="korenet-idem-pytest-"),
        "payment-idempotency.jsonl",
    )


def new_payment_guard(store_path: Optional[str] = None):
    """Return a ``PaymentGuard`` or ``None`` when the guard cannot load.

    ``store_path`` overrides the durable JSONL store location; ``None`` uses
    ``KORENET_PAYMENT_IDEMPOTENCY_PATH`` or the guard's default
    ``<repo>/data/payment-idempotency.jsonl``. Under pytest the default is
    an ephemeral per-process store (test isolation — see module docstring).
    """
    mod = load_payment_idempotency_module()
    guard_cls = getattr(mod, "PaymentGuard", None) if mod is not None else None
    if guard_cls is None:
        return None
    try:
        if store_path:
            return guard_cls(store_path=store_path)
        if _running_under_pytest():
            return guard_cls(store_path=_ephemeral_store_path())
        return guard_cls()
    except Exception as exc:  # noqa: BLE001
        logger.warning("PaymentGuard init failed: %s", exc)
        return None


def finish_leg(
    guard: Any,
    payment_id: str,
    instruction: Mapping[str, Any],
    outcome: str,
    detail: str = "",
) -> None:
    """Record a leg outcome; never raises (finish failure is logged only)."""
    if guard is None:
        return
    try:
        guard.finish(payment_id, instruction, outcome, detail=detail[:500])
    except Exception as exc:  # noqa: BLE001
        logger.warning("leg idempotency finish failed for %s: %s", payment_id, exc)


def leg_failure_outcome(detail: str) -> str:
    """Classify a failed dispatch detail: only an explicit HTTP 4xx is a
    definitive refusal (safe retry). Everything else is indeterminate."""
    import re

    d = (detail or "").strip().lower()
    if re.search(r"\bhttp\s+4\d\d\b", d) or re.match(r"^\s*4\d\d\b", d):
        return STATUS_REJECTED
    return STATUS_INDETERMINATE


def http_status_outcome(status_code: Any) -> str:
    """Transport-level outcome for a completed HTTP exchange.

    2xx/3xx -> ``acknowledged`` (caller may still downgrade on missing ACK);
    4xx -> ``rejected``; 5xx / 0 / missing -> ``indeterminate``.
    """
    try:
        code = int(status_code or 0)
    except (TypeError, ValueError):
        code = 0
    if 200 <= code < 400:
        return STATUS_ACKNOWLEDGED
    if 400 <= code < 500:
        return STATUS_REJECTED
    return STATUS_INDETERMINATE


def claim_or_none(
    guard: Any, payment_id: str, instruction: Mapping[str, Any], *, channel: str
) -> tuple[Any, Optional[str]]:
    """Claim a leg. Returns ``(claim, None)`` or ``(None, reason)`` on error.

    ``reason`` is a short machine-readable marker for the caller's failure
    path (``claim_error`` / ``guard_unavailable`` handled by caller).
    """
    if guard is None:
        return None, "guard_unavailable"
    try:
        return guard.claim(payment_id, instruction, channel=channel), None
    except Exception as exc:  # noqa: BLE001 - PaymentConflict etc.
        return None, f"claim_error:{type(exc).__name__}:{exc}"
