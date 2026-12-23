"""Load canonical Service Bus / Event Hub namespace settings from bus registry."""

from __future__ import annotations

import os
import re
from functools import lru_cache
from pathlib import Path
from typing import Dict, List, Mapping, Optional

PRIMARY_SERVICEBUS_NAME = "korenet-servicebus"
PRIMARY_SERVICEBUS_FQDN = "korenet-sbus-alias.servicebus.windows.net"
PRIMARY_EVENTHUB_FQDN = "korenet-eventhub-ns.servicebus.windows.net"

_CONN_ENV_KEYS = (
    "SERVICE_BUS_CONNECTION_STRING",
    "AZURE_SERVICEBUS_CONNECTION_STRING",
    "SERVICEBUS_CONNECTION_STRING",
    "ConnectionStrings__ServiceBus",
    "BOND_SERVICEBUS_CONNECTION_STRING",
)

_FQDN_ENV_KEYS = (
    "SERVICE_BUS_NAMESPACE_FQDN",
    "AZURE_SERVICEBUS_FQDN",
    "MessageBus__Namespace",
    "AZURE_SERVICEBUS_BOND_FQDN",
)


def _repo_root() -> Path:
    for key in ("KORENET_REPO_ROOT", "REPO_ROOT"):
        val = os.environ.get(key, "").strip()
        if val:
            return Path(val)
    return Path(__file__).resolve().parents[2]


@lru_cache(maxsize=1)
def _load_registry_yaml() -> str:
    path = _repo_root() / "config" / "messaging" / "korenet-bus-registry.yaml"
    if path.is_file():
        return path.read_text(encoding="utf-8")
    return ""


def resolve_fqdn(env: Optional[Mapping[str, str]] = None) -> str:
    """Return primary Service Bus FQDN from env override or registry default."""
    source = dict(env if env is not None else os.environ)
    for key in _FQDN_ENV_KEYS:
        val = source.get(key, "").strip()
        if val:
            return val if "." in val else f"{val}.servicebus.windows.net"
    text = _load_registry_yaml()
    match = re.search(r'fqdn:\s*"(korenet-servicebus\.servicebus\.windows\.net)"', text)
    return match.group(1) if match else PRIMARY_SERVICEBUS_FQDN


def resolve_connection_string(env: Optional[Mapping[str, str]] = None) -> str:
    """Resolve Service Bus connection string from env (empty if unset)."""
    source = dict(env if env is not None else os.environ)
    for key in _CONN_ENV_KEYS:
        val = source.get(key, "").strip()
        if val:
            # Canonicalize the alias host to the primary namespace so
            # downstream resolves always see korenet-servicebus.
            val = val.replace("korenet-sbus-alias", "korenet-servicebus")
            if key != "SERVICE_BUS_CONNECTION_STRING":
                os.environ.setdefault("SERVICE_BUS_CONNECTION_STRING", val)
            return val
    return ""


def sovereign_chain_topics() -> List[str]:
    """Topic names for Block07 / genesis chain publishes."""
    text = _load_registry_yaml()
    block = re.search(r"sovereign_chain:\s*\n((?:\s+-\s+[\w.-]+\n)+)", text)
    if not block:
        return [
            "korenet-chain-events",
            "korenet-block07-events",
            "korenet-sovereign-events",
        ]
    return re.findall(r"-\s+([\w.-]+)", block.group(1))


def tier_topics() -> Dict[str, List[str]]:
    """All logical tiers from registry (empty dict if registry missing)."""
    text = _load_registry_yaml()
    tiers: Dict[str, List[str]] = {}
    for tier in ("control_plane", "sovereign_chain", "payments_ops", "error_routing"):
        block = re.search(rf"{tier}:\s*\n((?:\s+-\s+[\w.-]+\n)+)", text)
        if block:
            tiers[tier] = re.findall(r"-\s+([\w.-]+)", block.group(1))
    return tiers
