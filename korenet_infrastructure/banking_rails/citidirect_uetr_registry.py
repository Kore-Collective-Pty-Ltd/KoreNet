"""
Citidirect portal UETR anchoring - dual-reference registry for masked/truncated UETRs.

CitiDirect may display a truncated or portal-masked UETR that does not match the
canonical SWIFT gpi UUID v4 KoreNet assigned at dispatch. This registry anchors:

  canonical UETR (KoreNet / PACS.008 Tag 108) <-> observed UETR (CitiDirect portal)

All writes are fail-closed: invalid UUIDs are rejected; production requires persistence.
"""

from __future__ import annotations

import logging
import os
import uuid
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from korenet_infrastructure.services.scaffold_persistence import (
    ScaffoldPersistenceRequired,
    ScaffoldStore,
)
from korenet_infrastructure.uetr import canonical_uetr

logger = logging.getLogger("KoreNet.CitidirectUetr")

_STORE = ScaffoldStore("citidirect_uetr_registry")
_ALIAS_STORE = ScaffoldStore("citidirect_uetr_aliases")

_BLANKET_TYPES = ("CITIDIRECT_MASK", "PORTAL_MASK")


def _is_production() -> bool:
    env = os.environ.get("ASPNETCORE_ENVIRONMENT", os.environ.get("ENVIRONMENT", "")).lower()
    if env in ("production", "prod"):
        return True
    return os.environ.get("KORENET_PRODUCTION", "").lower() in ("1", "true", "yes")


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _normalize_observed(value: str) -> str:
    raw = str(value or "").strip().lower()
    if not raw:
        raise ValueError("observed UETR is required")
    if len(raw) == 35:
        return raw
    return canonical_uetr(raw)


def _record_id(canonical: str) -> str:
    return canonical_uetr(canonical)


def register_dispatch_anchor(
    *,
    canonical: str,
    transaction_id: str,
    kore_id: str,
    citi_reference: str = "",
    observed_uetr: str = "",
    channel: str = "CITIDIRECT_BE",
    state: str = "DISPATCHED",
) -> Dict[str, Any]:
    """Anchor canonical UETR to transaction metadata before/after CitiConnect dispatch."""
    if not transaction_id or not kore_id:
        raise ValueError("transaction_id and kore_id are required")
    canonical_norm = canonical_uetr(canonical)
    payload: Dict[str, Any] = {
        "canonicalUetr": canonical_norm,
        "transactionId": transaction_id,
        "koreId": kore_id,
        "citiReference": citi_reference,
        "channel": channel,
        "state": state,
        "blanketTypes": list(_BLANKET_TYPES),
        "maskLifted": False,
        "updatedAt": _now(),
    }
    existing = _STORE.get(_record_id(canonical_norm))
    if existing:
        payload["createdAt"] = existing.get("createdAt", _now())
    else:
        payload["createdAt"] = _now()

    if observed_uetr:
        observed_norm = _normalize_observed(observed_uetr)
        payload["observedUetr"] = observed_norm
        _ALIAS_STORE.upsert(
            observed_norm,
            {
                "observedUetr": observed_norm,
                "canonicalUetr": canonical_norm,
                "transactionId": transaction_id,
                "updatedAt": _now(),
            },
        )
        if observed_norm != canonical_norm:
            prefix = observed_norm.replace("-", "")[:32]
            _ALIAS_STORE.upsert(
                f"prefix:{prefix[:16]}",
                {
                    "prefix": prefix[:16],
                    "canonicalUetr": canonical_norm,
                    "observedUetr": observed_norm,
                    "transactionId": transaction_id,
                },
            )

    _STORE.upsert(_record_id(canonical_norm), payload)
    _STORE.append_audit("ANCHOR", canonical_norm, payload)
    logger.info(
        "Citidirect UETR anchored canonical=%s transaction=%s channel=%s",
        canonical_norm,
        transaction_id,
        channel,
    )
    return payload


def register_observed_uetr(
    *,
    canonical: str,
    observed_uetr: str,
    portal: str = "citidirect.com",
) -> Dict[str, Any]:
    """Register portal-observed UETR against an existing canonical anchor."""
    canonical_norm = canonical_uetr(canonical)
    record = _STORE.get(_record_id(canonical_norm))
    if not record:
        raise ValueError(f"No canonical UETR anchor registered: {canonical_norm}")
    observed_norm = _normalize_observed(observed_uetr)
    record["observedUetr"] = observed_norm
    record["portal"] = portal
    record["updatedAt"] = _now()
    _STORE.upsert(_record_id(canonical_norm), record)
    _ALIAS_STORE.upsert(
        observed_norm,
        {
            "observedUetr": observed_norm,
            "canonicalUetr": canonical_norm,
            "portal": portal,
            "updatedAt": _now(),
        },
    )
    _STORE.append_audit("OBSERVED", canonical_norm, {"observedUetr": observed_norm, "portal": portal})
    return record


def resolve_portal_uetr(portal_uetr: str) -> Dict[str, Any]:
    """Resolve a portal/truncated UETR to canonical metadata - fail-closed if unknown."""
    query = str(portal_uetr or "").strip().lower()
    if not query:
        raise ValueError("portal UETR query is required")

    alias = _ALIAS_STORE.get(query)
    if alias:
        canonical = alias.get("canonicalUetr", "")
        record = _STORE.get(_record_id(canonical)) if canonical else None
        return {
            "found": True,
            "matchType": "EXACT_ALIAS",
            "canonicalUetr": canonical,
            "observedUetr": query,
            "record": record,
        }

    if len(query) == 35:
        for _key, alias_val in _scan_aliases():
            observed = str(alias_val.get("observedUetr", ""))
            if observed.startswith(query) or query.startswith(observed.replace("-", "")[:35]):
                canonical = alias_val.get("canonicalUetr", "")
                record = _STORE.get(_record_id(canonical)) if canonical else None
                return {
                    "found": True,
                    "matchType": "TRUNCATED_PREFIX",
                    "canonicalUetr": canonical,
                    "observedUetr": observed,
                    "record": record,
                }

    try:
        canonical_norm = canonical_uetr(query)
        record = _STORE.get(_record_id(canonical_norm))
        if record:
            return {
                "found": True,
                "matchType": "CANONICAL",
                "canonicalUetr": canonical_norm,
                "observedUetr": record.get("observedUetr"),
                "record": record,
            }
    except ValueError:
        pass

    if _is_production():
        raise ValueError(f"UETR not found in Citidirect registry: {query}")
    return {"found": False, "matchType": "NONE", "canonicalUetr": None, "observedUetr": query}


def _scan_aliases() -> List[tuple[str, Dict[str, Any]]]:
    out: List[tuple[str, Dict[str, Any]]] = []
    for item in _ALIAS_STORE.list_all():
        key = str(item.get("observedUetr") or item.get("prefix") or "")
        if key:
            out.append((key, item))
    return out


def lift_citidirect_mask(
    canonical: str,
    *,
    lick_signature: str = "",
    actor: str = "",
) -> Dict[str, Any]:
    """Lift CITIDIRECT_MASK / PORTAL_MASK for a registered payment."""
    if _is_production() and not lick_signature:
        raise ValueError("LICK signature required to lift Citidirect mask in production")
    canonical_norm = canonical_uetr(canonical)
    record = _STORE.get(_record_id(canonical_norm))
    if not record:
        raise ValueError(f"No UETR anchor for mask lift: {canonical_norm}")

    record["maskLifted"] = True
    record["blanketLiftedAt"] = _now()
    record["blanketTypesLifted"] = list(_BLANKET_TYPES)
    if lick_signature:
        record["lickSignature"] = lick_signature
    if actor:
        record["liftActor"] = actor
    _STORE.upsert(_record_id(canonical_norm), record)
    _STORE.append_audit("LIFT_MASK", canonical_norm, record)

    try:
        from korenet_infrastructure.services.ecosystem_bpm_bridge import (
            persist_treasury_release_workflow,
            start_treasury_release_workflow,
        )

        wf = start_treasury_release_workflow(
            vault_id="CITIDIRECT",
            payment_id=record.get("transactionId", canonical_norm),
            uetr=canonical_norm,
            correlation_id=f"citidirect-mask-{uuid.uuid4()}",
        )
        persist_treasury_release_workflow(
            wf,
            payment_reference=record.get("transactionId", canonical_norm),
            bank_code="CITI",
            amount=0.0,
            currency="USD",
        )
        record["bpmWorkflowId"] = wf.get("workflowId")
    except Exception as exc:  # noqa: BLE001
        if _is_production():
            raise RuntimeError(f"BPM visibility workflow failed after mask lift: {exc}") from exc
        logger.warning("BPM workflow optional in dev after mask lift: %s", exc)

    return record


def get_anchor(canonical: str) -> Optional[Dict[str, Any]]:
    try:
        return _STORE.get(_record_id(canonical))
    except ScaffoldPersistenceRequired:
        raise
