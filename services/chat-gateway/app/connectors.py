"""Connector registry.

Operators add external connectors (MCP endpoints, webhooks, data sources) that
the agents can use. Persisted as JSON on a writable path (a durable volume in
cluster). No secrets are stored inline — a connector references a Key Vault
secret name via ``secretRef``; the actual secret is resolved at call time from
the environment / Key Vault, never persisted here.
"""
from __future__ import annotations

import json
import threading
import uuid
from datetime import datetime, timezone
from pathlib import Path

from .config import Settings

_ALLOWED_TYPES = {"mcp", "http", "webhook", "eventgrid", "servicebus", "graph", "custom"}


class ConnectorStore:
    def __init__(self, settings: Settings) -> None:
        self._path = Path(settings.connectors_path)
        self._lock = threading.Lock()
        self._path.parent.mkdir(parents=True, exist_ok=True)

    def _load(self) -> list[dict]:
        if not self._path.exists():
            return []
        try:
            data = json.loads(self._path.read_text(encoding="utf-8"))
            return data if isinstance(data, list) else []
        except (OSError, json.JSONDecodeError):
            return []

    def _save(self, items: list[dict]) -> None:
        tmp = self._path.with_suffix(".tmp")
        tmp.write_text(json.dumps(items, indent=2), encoding="utf-8")
        tmp.replace(self._path)  # atomic

    def list(self) -> list[dict]:
        return self._load()

    def add(self, connector: dict) -> dict:
        ctype = str(connector.get("type", "custom")).lower()
        if ctype not in _ALLOWED_TYPES:
            raise ValueError(f"unsupported connector type '{ctype}'; allowed: {sorted(_ALLOWED_TYPES)}")
        name = str(connector.get("name", "")).strip()
        if not name:
            raise ValueError("connector name is required")
        base_url = str(connector.get("baseUrl", "")).strip()
        if base_url and not base_url.startswith(("http://", "https://")):
            raise ValueError("baseUrl must be an http(s) URL")
        entry = {
            "id": str(uuid.uuid4()),
            "name": name,
            "type": ctype,
            "baseUrl": base_url,
            "description": str(connector.get("description", "")).strip(),
            "authType": str(connector.get("authType", "none")),
            "secretRef": str(connector.get("secretRef", "")),  # Key Vault secret NAME, not value
            "enabled": bool(connector.get("enabled", True)),
            "createdAt": datetime.now(timezone.utc).isoformat(),
        }
        with self._lock:
            items = self._load()
            items.append(entry)
            self._save(items)
        return entry

    def update(self, connector_id: str, patch: dict) -> dict:
        with self._lock:
            items = self._load()
            for entry in items:
                if entry["id"] == connector_id:
                    for key in ("name", "baseUrl", "description", "authType", "secretRef", "enabled"):
                        if key in patch:
                            entry[key] = patch[key]
                    entry["updatedAt"] = datetime.now(timezone.utc).isoformat()
                    self._save(items)
                    return entry
        raise KeyError(connector_id)

    def delete(self, connector_id: str) -> bool:
        with self._lock:
            items = self._load()
            new_items = [e for e in items if e["id"] != connector_id]
            if len(new_items) == len(items):
                return False
            self._save(new_items)
            return True
