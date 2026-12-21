"""VectorMesh unified-memory client.

Reads (retrieve) and writes (store) the shared VectorMesh corpus that the fleet
Benjii and every agent instance share, so the chat has unified memory across
users and machines. Auth: fleet JWT + LICK signature + the namespace header.

Fail-open on retrieve (an unreachable mesh yields no context rather than
breaking the chat); store returns an explicit status so the caller can surface
a persistence failure per the ``NO_SILENT_FAILURES`` doctrine.
"""
from __future__ import annotations

import json
import logging
import uuid

import httpx

from .config import Settings
from .lick import fleet_headers
from .logging_utils import get_logger, log

_LOG = get_logger("memory")


class MemoryClient:
    def __init__(self, settings: Settings) -> None:
        self._s = settings

    def _headers(self, method: str, path: str, body: str = "") -> dict[str, str]:
        headers = fleet_headers(self._s, method, path, body)
        headers["x-kore-memory-namespace"] = self._s.vectormesh_namespace
        headers["accept"] = "application/json"
        return headers

    async def health(self, client: httpx.AsyncClient) -> dict:
        s = self._s
        if s.vectormesh_disabled:
            return {"connected": False, "disabled": True, "endpoint": s.vectormesh_url, "namespace": s.vectormesh_namespace}
        path = f"/api/v1/memory/{s.vectormesh_namespace}/status"
        url = f"{s.vectormesh_url}{path}"
        try:
            resp = await client.get(url, headers=self._headers("GET", path), timeout=8.0)
            connected = resp.status_code < 400
            return {
                "connected": connected,
                "disabled": False,
                "shared": True,
                "linkedToRealBenjii": connected,
                "endpoint": s.vectormesh_url,
                "namespace": s.vectormesh_namespace,
                "status": resp.status_code,
            }
        except httpx.HTTPError as exc:
            return {
                "connected": False,
                "disabled": False,
                "endpoint": s.vectormesh_url,
                "namespace": s.vectormesh_namespace,
                "error": str(exc),
            }

    async def retrieve(self, client: httpx.AsyncClient, query: str, top_k: int = 6) -> list[dict]:
        s = self._s
        if s.vectormesh_disabled or not query.strip():
            return []
        path = f"/api/v1/memory/{s.vectormesh_namespace}/search"
        url = f"{s.vectormesh_url}{path}"
        body = json.dumps({"query": query, "topK": top_k})
        try:
            resp = await client.post(url, headers={**self._headers("POST", path, body), "content-type": "application/json"}, content=body, timeout=12.0)
            if resp.status_code >= 400:
                log(_LOG, logging.WARNING, "vectormesh retrieve non-2xx", status=resp.status_code)
                return []
            data = resp.json()
            raw = data.get("results") if isinstance(data, dict) else data
            items: list[dict] = []
            for r in raw if isinstance(raw, list) else []:
                if not isinstance(r, dict):
                    continue
                # Map the server's {key,value,tags,score,updatedAt} shape to the
                # ``content`` field the system-prompt builder reads.
                items.append(
                    {
                        "content": r.get("value"),
                        "key": r.get("key"),
                        "tags": r.get("tags", []),
                        "score": r.get("score"),
                        "updatedAt": r.get("updatedAt"),
                    }
                )
            return items
        except (httpx.HTTPError, ValueError) as exc:
            log(_LOG, logging.WARNING, "vectormesh retrieve failed (fail-open)", error=str(exc))
            return []

    async def store(self, client: httpx.AsyncClient, content: str, metadata: dict | None = None) -> dict:
        s = self._s
        if s.vectormesh_disabled or not content.strip():
            return {"stored": False, "disabled": s.vectormesh_disabled}
        md = metadata or {}
        path = f"/api/v1/memory/{s.vectormesh_namespace}/entries"
        url = f"{s.vectormesh_url}{path}"
        key = str(md.get("key") or f"{md.get('kind', 'mem')}:{md.get('correlationId') or uuid.uuid4().hex}")
        tags = [t for t in [md.get("kind"), md.get("agentId"), md.get("twin")] if t]
        body = json.dumps({"key": key, "value": content, "tags": tags, "author": md.get("agentId")})
        try:
            resp = await client.post(url, headers={**self._headers("POST", path, body), "content-type": "application/json"}, content=body, timeout=12.0)
            if resp.status_code >= 400:
                return {"stored": False, "status": resp.status_code, "error": resp.text[:200]}
            return {"stored": True, "status": resp.status_code, "key": key}
        except httpx.HTTPError as exc:
            return {"stored": False, "error": str(exc)}
