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

STATE_CREDENTIALS_PENDING = "CREDENTIALS_PENDING"
STATE_PENDING_DISPATCH = "PENDING_DISPATCH"
STATE_DISPATCHED = "DISPATCHED"
REASON_NO_CREDENTIALS = "CITICONNECT_NOT_AUTHENTICATED"
REASON_PORTAL_STRIPPED = "CITIDIRECT_UETR_STRIPPED_NO_AUTH"


def _is_production() -> bool:
    env = os.environ.get(
        "ASPNETCORE_ENVIRONMENT", os.environ.get("ENVIRONMENT", "")
    ).lower()
    if env in ("production", "prod"):
        return True
    return os.environ.get("KORENET_PRODUCTION", "").lower() in ("1", "true", "yes")


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def citibank_credentials_configured() -> bool:
    """Return True when minimum CitiConnect credential env vars are present."""
    required = (
        "CITIBANK_CLIENT_ID",
        "CITIBANK_CLIENT_SECRET",
        "CITIBANK_API_KEY",
    )
    return all(os.environ.get(key, "").strip() for key in required)


def _index_transaction(canonical: str, transaction_id: str, kore_id: str) -> None:
    for key in (f"tx:{transaction_id}", f"kore:{kore_id}"):
        if key.endswith(":"):
            continue
        _ALIAS_STORE.upsert(
            key,
            {
                "canonicalUetr": canonical,
                "transactionId": transaction_id,
                "koreId": kore_id,
                "updatedAt": _now(),
            },
        )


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
    credentials_ready: Optional[bool] = None,
    uetr_stripped_reason: str = "",
) -> Dict[str, Any]:
    """Anchor canonical UETR to transaction metadata before/after CitiConnect dispatch."""
    if not transaction_id or not kore_id:
        raise ValueError("transaction_id and kore_id are required")
    canonical_norm = canonical_uetr(canonical)
    creds_ok = (
        citibank_credentials_configured()
        if credentials_ready is None
        else credentials_ready
    )
    portal_visible = state == STATE_DISPATCHED and bool(observed_uetr)
    if state == STATE_CREDENTIALS_PENDING or not creds_ok:
        portal_visible = False
        if not uetr_stripped_reason:
            uetr_stripped_reason = REASON_NO_CREDENTIALS
    payload: Dict[str, Any] = {
        "canonicalUetr": canonical_norm,
        "transactionId": transaction_id,
        "koreId": kore_id,
        "citiReference": citi_reference,
        "channel": channel,
        "state": state,
        "credentialsReady": creds_ok,
        "uetrPortalVisible": portal_visible,
        "uetrStrippedReason": uetr_stripped_reason or None,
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
    _index_transaction(canonical_norm, transaction_id, kore_id)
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
    _STORE.append_audit(
        "OBSERVED", canonical_norm, {"observedUetr": observed_norm, "portal": portal}
    )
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
            if observed.startswith(query) or query.startswith(
                observed.replace("-", "")[:35]
            ):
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
    return {
        "found": False,
        "matchType": "NONE",
        "canonicalUetr": None,
        "observedUetr": query,
    }


def resolve_by_transaction(transaction_id: str) -> Dict[str, Any]:
    """Resolve canonical UETR by KoreNet transaction/kore id when portal stripped UETR."""
    query = str(transaction_id or "").strip()
    if not query:
        raise ValueError("transaction id is required")

    for alias_key in (f"tx:{query}", f"kore:{query}", query):
        alias = _ALIAS_STORE.get(alias_key)
        if alias and alias.get("canonicalUetr"):
            canonical = alias["canonicalUetr"]
            record = _STORE.get(_record_id(canonical))
            return {
                "found": True,
                "matchType": "TRANSACTION_INDEX",
                "canonicalUetr": canonical,
                "transactionId": query,
                "record": record,
                "uetrPortalVisible": (record or {}).get("uetrPortalVisible", False),
                "uetrStrippedReason": (record or {}).get("uetrStrippedReason"),
            }

    for item in _STORE.list_all():
        if item.get("transactionId") == query or item.get("koreId") == query:
            return {
                "found": True,
                "matchType": "REGISTRY_SCAN",
                "canonicalUetr": item.get("canonicalUetr"),
                "transactionId": query,
                "record": item,
                "uetrPortalVisible": item.get("uetrPortalVisible", False),
                "uetrStrippedReason": item.get("uetrStrippedReason"),
            }

    if _is_production():
        raise ValueError(f"No UETR anchor for transaction: {query}")
    return {
        "found": False,
        "matchType": "NONE",
        "transactionId": query,
        "canonicalUetr": None,
        "uetrStrippedReason": REASON_NO_CREDENTIALS,
    }


def anchor_uetr_for_credentials_gap(
    *,
    canonical: str,
    transaction_id: str,
    kore_id: str,
    channel: str = "CITIDIRECT_BE",
    reason: str = REASON_NO_CREDENTIALS,
) -> Dict[str, Any]:
    """
    Preserve canonical UETR when CitiConnect credentials are absent.

    Citibank/CitiDirect strips or omits UETR on the portal when PACS.008 never
    reaches an authenticated CitiConnect session. KoreNet still anchors locally
    so operators can resolve by transaction reference until credentials are live.
    """
    return register_dispatch_anchor(
        canonical=canonical,
        transaction_id=transaction_id,
        kore_id=kore_id,
        channel=channel,
        state=STATE_CREDENTIALS_PENDING,
        credentials_ready=False,
        uetr_stripped_reason=reason or REASON_NO_CREDENTIALS,
    )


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
        raise ValueError(
            "LICK signature required to lift Citidirect mask in production"
        )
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
            raise RuntimeError(
                f"BPM visibility workflow failed after mask lift: {exc}"
            ) from exc
        logger.warning("BPM workflow optional in dev after mask lift: %s", exc)

    return record


def get_anchor(canonical: str) -> Optional[Dict[str, Any]]:
    try:
        return _STORE.get(_record_id(canonical))
    except ScaffoldPersistenceRequired:
        raise
