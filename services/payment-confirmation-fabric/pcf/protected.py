"""Protected Transaction Assurance cohort (spec §1-§3, §42).

``ProtectedTransactionAssuranceProfile`` declares entities whose transactions
receive ENHANCED observability, evidence retention, SLA monitoring, anomaly
detection, reconciliation and escalation. Protected status NEVER modifies
payment authorisation, sanctions/AML/fraud controls, holds, routing or any
bank-side control — it is observational only.

Matching is by **configured identifiers only** (spec §1): KoreId,
beneficiaryId, employeeId, account reference, entity/organisation id. There
is deliberately no fuzzy or display-name matching — a name alone can never
place a payment under protection.

Registry loads from ``config/omegafinal/protected-transaction-assurance.v1.yaml``
(or ``PCF_PTA_CONFIG``). A ``config_hash`` over the canonical config is
computed at load for tamper detection (spec §41-§42); any mutation of the
profile file changes the hash and is detectable/monitored.
"""

from __future__ import annotations

import hashlib
import json
import os
import re
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Dict, List, Mapping, Optional, Tuple

import yaml

DEFAULT_PTA_CONFIG = os.environ.get(
    "PCF_PTA_CONFIG", "config/omegafinal/protected-transaction-assurance.v1.yaml"
)

# Canonical identifier kinds we accept — all exact-match only.
ID_KINDS = ("koreIds", "employeeIds", "beneficiaryIds", "accountRefs", "entityIds", "orgIds")

# Payment fields each identifier kind is compared against (exact equality).
_MATCH_FIELDS: Mapping[str, Tuple[str, ...]] = {
    "koreIds": ("kore_id",),
    "employeeIds": ("payer_identifier", "payee_identifier"),
    "beneficiaryIds": ("payer_identifier", "payee_identifier"),
    "accountRefs": ("sending_account", "receiving_account", "payer_identifier", "payee_identifier"),
    "entityIds": ("payer_identifier", "payee_identifier"),
    "orgIds": ("payer_identifier", "payee_identifier"),
}


def _mask(identifier: str) -> str:
    """Never expose raw identifiers beyond first/last 3 chars (spec §1)."""
    if len(identifier) <= 8:
        return identifier[:2] + "***"
    return identifier[:4] + "…" + identifier[-3:]


@dataclass(frozen=True)
class ProtectedEntity:
    entity_id: str
    display_name: str
    kind: str  # PERSON | ORGANISATION
    identifiers: Mapping[str, Tuple[str, ...]]  # ID_KINDS -> configured ids
    identifier_status: str  # BOUND | DECLARED (no configured identifiers yet)
    alternate_refs: Tuple[str, ...] = ()
    escalation_class: str = "ENHANCED"
    since: str = ""

    def masked_identifiers(self) -> Dict[str, List[str]]:
        return {k: [_mask(i) for i in v] for k, v in self.identifiers.items() if v}


@dataclass(frozen=True)
class ProtectedMatch:
    entity: ProtectedEntity
    matched_kind: str
    matched_field: str
    matched_identifier_masked: str


class ProtectedAssuranceRegistry:
    """Registry + exact-match resolver for the protected cohort."""

    def __init__(self, entities: List[ProtectedEntity], config_hash: str, version: str) -> None:
        self._entities = entities
        self.config_hash = config_hash
        self.version = version
        # index: kind -> identifier -> entity (lowercased for case-insensitive ids)
        self._index: Dict[str, Dict[str, ProtectedEntity]] = {k: {} for k in ID_KINDS}
        for e in entities:
            for kind, ids in e.identifiers.items():
                for ident in ids:
                    self._index.setdefault(kind, {})[ident.lower()] = e

    # ------------------------------------------------------------------ load
    @classmethod
    def load(cls, path: Optional[str] = None) -> "ProtectedAssuranceRegistry":
        cfg_path = path or DEFAULT_PTA_CONFIG
        raw: Dict[str, Any] = {}
        if os.path.exists(cfg_path):
            with open(cfg_path, encoding="utf-8") as fh:
                raw = yaml.safe_load(fh) or {}
        cfg_hash = hashlib.sha256(
            json.dumps(raw, sort_keys=True, default=str).encode()
        ).hexdigest()
        entities = [
            ProtectedEntity(
                entity_id=e["entityId"],
                display_name=e.get("displayName", e["entityId"]),
                kind=e.get("kind", "PERSON"),
                identifiers={k: tuple(e.get("identifiers", {}).get(k, [])) for k in ID_KINDS},
                identifier_status=e.get("identifierStatus", "DECLARED"),
                alternate_refs=tuple(e.get("alternateRefs", [])),
                escalation_class=e.get("escalationClass", "ENHANCED"),
                since=e.get("since", ""),
            )
            for e in raw.get("entities", [])
        ]
        return cls(entities, cfg_hash, raw.get("version", "unversioned"))

    # ------------------------------------------------------------------ match
    def resolve(self, payment: Mapping[str, Any]) -> Optional[ProtectedMatch]:
        """Exact identifier match — returns None if no configured id hits.

        ``payment`` fields are the normalised payment attributes
        (kore_id, payer_identifier, payee_identifier, sending_account,
        receiving_account). No substring/fuzzy matching by design.
        """
        for kind, fields in _MATCH_FIELDS.items():
            index = self._index.get(kind, {})
            if not index:
                continue
            for fld in fields:
                value = payment.get(fld)
                if not value:
                    continue
                hit = index.get(str(value).strip().lower())
                if hit:
                    return ProtectedMatch(
                        entity=hit,
                        matched_kind=kind,
                        matched_field=fld,
                        matched_identifier_masked=_mask(str(value).strip()),
                    )
        return None

    def is_protected(self, payment: Mapping[str, Any]) -> bool:
        return self.resolve(payment) is not None

    # ------------------------------------------------------------------ info
    @property
    def entities(self) -> List[ProtectedEntity]:
        return list(self._entities)

    def cohort(self) -> List[Dict[str, Any]]:
        return [
            {
                "entityId": e.entity_id,
                "displayName": e.display_name,
                "kind": e.kind,
                "identifierStatus": e.identifier_status,
                "identifiers": e.masked_identifiers(),
                "escalationClass": e.escalation_class,
            }
            for e in self._entities
        ]

    def descriptor(self) -> Dict[str, Any]:
        return {
            "version": self.version,
            "configHash": self.config_hash,
            "entityCount": len(self._entities),
            "boundCount": sum(1 for e in self._entities if e.identifier_status == "BOUND"),
            "declaredCount": sum(1 for e in self._entities if e.identifier_status == "DECLARED"),
        }
