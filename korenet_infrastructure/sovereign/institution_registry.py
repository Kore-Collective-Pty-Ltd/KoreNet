"""Unified institution registry — merges YAML catalogue with genesis bank/regulator list."""

from __future__ import annotations

import logging
import re
from functools import lru_cache
from pathlib import Path
from typing import Any, Dict, List, Optional

import yaml

logger = logging.getLogger("korenet.institution_registry")

VERSION = "7.7.7"
_REPO_ROOT = Path(__file__).resolve().parents[2]
_REGISTRY_YAML = _REPO_ROOT / "infra" / "institution-registry" / "institutions.yaml"

_TYPE_MAP = {
    "CENTRAL_BANK": "central_bank",
    "PRIMARY_TREASURY_BANK": "bank",
    "GENESIS_BENEFICIARY_BANK": "bank",
    "COMMERCIAL_BANK": "bank",
    "PRIVATE_NOSTRO_BANK": "bank",
    "INTERNATIONAL_CORRESPONDENT": "correspondent",
    "GLOBAL_REGULATOR": "regulator",
    "AML_CFT_REGULATOR": "regulator",
    "PAN_AFRICAN_REGULATOR": "regulator",
    "RTGS_CLEARING": "clearing",
    "MESSAGING_NETWORK": "messaging_network",
    "SOVEREIGN_FOUNDING_NATION": "country",
}


def _slug(value: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", value.lower()).strip("-")


def _bank_channel_slug(inst_id: str) -> str:
    mapping = {
        "FNB": "bank-escalations-fnb",
        "CAP": "bank-escalations-capitec",
        "ABSA": "bank-escalations-absa",
        "STD": "bank-escalations-standardbank",
        "NED": "bank-escalations-nedbank",
    }
    return mapping.get(inst_id.upper(), "bank-escalations")


def _institution_type(role: Optional[str]) -> str:
    if not role:
        return "institution"
    return _TYPE_MAP.get(role.upper(), "institution")


def _enrich_genesis_institution(raw: Dict[str, Any], defaults: Dict[str, Any]) -> Dict[str, Any]:
    inst_id = raw["id"]
    slug = _slug(inst_id)
    inst_type = _institution_type(raw.get("role"))
    inbound = defaults.get("inbound_topic_pattern", "institution.{id}.inbound").format(id=slug)
    outbound = defaults.get("outbound_topic_pattern", "institution.{id}.outbound").format(id=slug)
    channel = _bank_channel_slug(inst_id) if inst_type == "bank" else defaults.get(
        "teams_channel_slug_pattern", "institution-{slug}"
    ).format(slug=slug)
    return {
        "id": inst_id,
        "type": inst_type,
        "name": raw.get("full_name") or inst_id,
        "jurisdiction": raw.get("jurisdiction"),
        "bic": raw.get("bic"),
        "role": raw.get("role"),
        "sovereign_role": raw.get("sovereign_role"),
        "korenet_tier": raw.get("korenet_tier"),
        "teams_channel": channel,
        "inbound_topics": [inbound, "escalation-events", "bank-escalation-events"],
        "outbound_topics": [outbound, "korenet-registry-events"],
        "bpm_process_key": defaults.get("bpm_process_key", "SOVEREIGN_INSTITUTION_FLOW"),
        "two_way_comms": True,
        "source": "genesis",
    }


@lru_cache(maxsize=1)
def load_registry_yaml() -> Dict[str, Any]:
    if not _REGISTRY_YAML.is_file():
        logger.warning("Institution registry YAML missing: %s", _REGISTRY_YAML)
        return {"version": VERSION, "control_planes": [], "countries": [], "kingdoms": []}
    with _REGISTRY_YAML.open(encoding="utf-8") as fh:
        return yaml.safe_load(fh) or {}


def _load_genesis_institutions(defaults: Dict[str, Any]) -> List[Dict[str, Any]]:
    try:
        from korenet_infrastructure.genesis.banks_regulators_genesis_orchestrator import (
            SOVEREIGN_BANKS,
        )
    except ImportError as exc:
        logger.error("Genesis institution list unavailable: %s", exc)
        return []
    return [_enrich_genesis_institution(item, defaults) for item in SOVEREIGN_BANKS]


def load_all_institutions() -> List[Dict[str, Any]]:
    doc = load_registry_yaml()
    defaults = doc.get("defaults") or {}
    items: List[Dict[str, Any]] = []
    for section in ("control_planes", "countries", "kingdoms", "vault_tiers"):
        for entry in doc.get(section) or []:
            row = dict(entry)
            row.setdefault("two_way_comms", True)
            row.setdefault("source", section)
            items.append(row)
    items.extend(_load_genesis_institutions(defaults))
    return items


def get_institution(institution_id: str) -> Optional[Dict[str, Any]]:
    key = institution_id.upper()
    for inst in load_all_institutions():
        if str(inst.get("id", "")).upper() == key:
            return inst
    return None


def list_by_type(institution_type: str) -> List[Dict[str, Any]]:
    want = institution_type.lower()
    return [i for i in load_all_institutions() if str(i.get("type", "")).lower() == want]


def registry_summary() -> Dict[str, Any]:
    all_items = load_all_institutions()
    by_type: Dict[str, int] = {}
    for inst in all_items:
        t = str(inst.get("type", "unknown"))
        by_type[t] = by_type.get(t, 0) + 1
    return {
        "version": load_registry_yaml().get("version", VERSION),
        "totalCount": len(all_items),
        "byType": by_type,
        "twoWayCommsEnabled": sum(1 for i in all_items if i.get("two_way_comms")),
        "bpmFlows": list((load_registry_yaml().get("bpm_flows") or {}).keys()),
    }
