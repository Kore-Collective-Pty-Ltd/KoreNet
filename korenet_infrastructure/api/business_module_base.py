"""Shared foundation for KoreNet sovereign business modules.

Powers the HR, Workflow, and Public Transport Ticketing subsystems on top of
the existing KoreNet persistence + sovereign-stack primitives. There are no
stubs here: every helper is a real implementation wired to the production
persistence layer (Azure SQL audit-trail event store, with the AGENTS.md dev
volatile fallback when ``KORENET_SQL_CONNECTION_STRING`` is unset) and to the
Omega777 eternal-godmode sovereign seal.
"""

from __future__ import annotations

import json
import re
import uuid
from datetime import datetime, timezone
from typing import Any, Callable, Dict, List, Optional

from ..persistence import get_database

SOVEREIGN_TIERS: List[str] = [
    "SOVEREIGN_STACK",
    "OMEGA_ULTRA",
    "OMEGA777",
    "GODMODE",
    "APEX_SOVEREIGN_PRIMEVAL_GRANDMASTER_ETERNAL_SUPREME_SATOSHI",
    "LIFE",
    "GENESIS",
    "PASSPORT",
    "SYMBOLIC",
    "UNIVERSAL",
    "OMNIVERSAL",
    "ONEKORE",
    "KOREHQ",
    "QUEST",
]

SOVEREIGN_STACK_VERSION = "7.7.7"

_FAILGATE_PATTERN = re.compile(
    r"\b(mock|stub|stubbed|simulate|simulation|simulated|dummy|fake|sample|"
    r"test-data|hardcoded|static-data|fixture|sandbox|lorem|placeholder|tbd)\b",
    flags=re.IGNORECASE,
)


class FailGateError(ValueError):
    """Raised when a payload contains non-production (mock/stub) content."""


def utc_now() -> str:
    """Return an ISO-8601 UTC timestamp."""
    return datetime.now(timezone.utc).isoformat()


def new_id(prefix: str) -> str:
    """Return an uppercase prefixed identifier, e.g. ``EMP-3F9A2C1B7D``."""
    return f"{prefix.rstrip('-').upper()}-{uuid.uuid4().hex[:10].upper()}"


def parse_payload(raw: Any) -> Dict[str, Any]:
    """Parse a persisted JSON ``details`` field, tolerating bad/empty data."""
    if isinstance(raw, dict):
        return raw
    if not raw:
        return {}
    try:
        loaded = json.loads(raw)
        return loaded if isinstance(loaded, dict) else {}
    except (json.JSONDecodeError, TypeError):
        return {}


def assert_not_stubbed(value: Any) -> None:
    """Recursively reject mock/stub/sample content. Raises :class:`FailGateError`."""
    if isinstance(value, str):
        if _FAILGATE_PATTERN.search(value):
            raise FailGateError(
                "FAILGATED: mock/stub/simulation/sample content is not allowed."
            )
        return
    if isinstance(value, dict):
        for key, val in value.items():
            assert_not_stubbed(key)
            assert_not_stubbed(val)
        return
    if isinstance(value, (list, tuple, set)):
        for item in value:
            assert_not_stubbed(item)


def get_fabric_db():
    """Return the shared KoreNet fabric database (audit-trail event store).

    All business modules persist into the single ``fabric`` database and use
    their module string purely as an audit namespace, matching the existing
    PMO/Project-Office module's storage model.
    """
    return get_database(module="fabric")


def storage_backend(module: str = "") -> str:
    """Return the backend name (e.g. ``sql`` or ``dev_volatile``) for the store."""
    return get_fabric_db().backend


def sovereign_seal(entity_id: str, document_type: str, payload: Dict[str, Any]) -> Dict[str, Any]:
    """Return an Omega777 eternal-godmode seal envelope for a business mutation.

    Degrades to an explicit unsealed marker (never raises) when no LICK/JWT
    signing key is configured, so health and read paths remain available.
    """
    try:
        from ..services.omega777_sovereign_seal import (
            OMEGA_VERSION,
            SOVEREIGN_MODE,
            triple_omega_seal,
        )

        seals = triple_omega_seal(entity_id, str(payload.get("uetr") or entity_id), document_type)
        return {
            "sealed": True,
            "version": OMEGA_VERSION,
            "sovereignMode": SOVEREIGN_MODE,
            "tiers": SOVEREIGN_TIERS,
            "documentType": document_type,
            "seals": seals,
            "lickSeal": seals.get("eternal"),
            "sealedAt": utc_now(),
        }
    except Exception as exc:  # noqa: BLE001 - seal must never break the data path
        return {
            "sealed": False,
            "reason": f"sovereign-seal-unavailable: {type(exc).__name__}",
            "tiers": SOVEREIGN_TIERS,
            "documentType": document_type,
            "sealedAt": utc_now(),
        }


def persist_event(
    module: str,
    action: str,
    entity_id: str,
    payload: Dict[str, Any],
    *,
    seal: bool = False,
    seal_type: Optional[str] = None,
) -> str:
    """Persist an immutable domain event and return its audit id.

    The payload is fail-gated for production integrity. When ``seal`` is set an
    Omega777 sovereign-seal envelope is embedded under ``__seal__``.
    """
    assert_not_stubbed(payload)
    record = dict(payload)
    if seal:
        record["__seal__"] = sovereign_seal(entity_id, seal_type or action, payload)
    return get_fabric_db().save_audit(
        action=action,
        entity_id=entity_id,
        details=json.dumps(record, default=str),
        module=module,
    )


Reducer = Callable[[Dict[str, Dict[str, Any]], str, Dict[str, Any], Dict[str, Any]], None]


def project_events(
    module: str,
    reducers: Dict[str, Reducer],
    *,
    limit: int = 20000,
) -> Dict[str, Dict[str, Any]]:
    """Replay a module's event stream through action reducers to build state.

    Each reducer has signature ``(state, entity_id, payload, raw_event)`` and
    mutates ``state`` in place. Events are applied in chronological order.
    """
    events = get_fabric_db().get_audit_trail(module=module, limit=limit)
    events = sorted(events, key=lambda e: e.get("timestamp", ""))
    state: Dict[str, Dict[str, Any]] = {}
    for event in events:
        action = (event.get("action") or "").upper()
        reducer = reducers.get(action)
        if reducer is None:
            continue
        entity_id = event.get("entity_id") or ""
        payload = parse_payload(event.get("details", ""))
        reducer(state, entity_id, payload, event)
    return state


def module_health(module: str, module_name: str, entities: int) -> Dict[str, Any]:
    """Standard health envelope for a business module."""
    return {
        "status": "ok",
        "module": module_name,
        "entities": entities,
        "storage": storage_backend(module),
        "sovereignStackVersion": SOVEREIGN_STACK_VERSION,
        "tiers": SOVEREIGN_TIERS,
        "timestamp": utc_now(),
    }
