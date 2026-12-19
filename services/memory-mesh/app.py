"""KoreNet Memory Mesh — dedicated memory replication plane.

Purpose-built mesh for memory replication and exchange across the Benjii
federation: the fan-out plane the estate never had. Receives mirrored memory
records from the unified VectorMesh fan-out (and any KoreID-valid instance),
stores them durably on a shared RWX volume (coherent across replicas), and
serves bounded read/recall surfaces so the replica is never dark data.

Doctrine boundaries:
  * memory corpus only — no money, no customer PII, no payment data;
  * compulsory KoreID — records without one are rejected fail-closed (422),
    never silently stored;
  * auth fail-closed — fleet HS256 service JWT (KORENET_JWT_SECRET) required
    on every non-health path; LICK fan-out headers are accepted+correlated;
  * NO_SILENT_FAILURES — every rejection is explicit, every mutation logged
    as a structured event.
"""

from __future__ import annotations

import hashlib
import json
import logging
import os
import re
import threading
import uuid
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

import jwt as pyjwt
import uvicorn
from fastapi import FastAPI, Header, HTTPException, Query
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("KoreNet.MemoryMesh")

VERSION = "1.0.0"
_MEMORY_KINDS = ("episodic", "semantic", "procedural", "economic", "collective")
_KOREID_RE = re.compile(
    r"^(KID-|KOREID-)[A-Za-z0-9_-]{6,}$"
    r"|^[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}$"
)

_STATE_PATH = (
    os.getenv("MESH_STATE_PATH") or "/var/lib/memory-mesh/mesh-log.jsonl"
).strip()
_JWT_SECRET = (os.getenv("KORENET_JWT_SECRET") or "").strip() or None
_JWT_ISSUER = (os.getenv("KORENET_JWT_ISSUER") or "korenet.cloud").strip()
_JWT_AUDIENCE = (os.getenv("KORENET_JWT_AUDIENCE") or "api.korenet.cloud").strip()
_AUTH_ENFORCE = os.getenv("MESH_AUTH_ENFORCE", "true").strip().lower() == "true"
_MAX_TEXT = int((os.getenv("MESH_MAX_TEXT_CHARS") or "16384").strip())


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def _emit(
    event_type: str, correlation_id: str, data: Dict[str, Any], severity: str = "LOW"
) -> None:
    logger.info(
        json.dumps(
            {
                "eventType": event_type,
                "correlationId": correlation_id,
                "timestamp": _now_iso(),
                "source": "memory-mesh",
                "severity": severity,
                "data": data,
            }
        )
    )


class MeshStore:
    """Append-only JSONL log + in-memory index, deduped by memoryId.

    The log lives on a shared RWX volume, so replicas converge on the same
    durable record set. Writes append then fsync; the index is rebuilt from
    the log at boot and refreshed from the shared log before reads, so a
    write through one replica is visible through another.
    """

    def __init__(self, path: str) -> None:
        self._path = path
        self._lock = threading.RLock()
        self._index: Dict[str, Dict[str, Any]] = {}
        self._offset = 0
        os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
        if not os.path.exists(path):
            # create the durable log up front so health honestly reports
            # durability before the first write rather than after it
            open(path, "a", encoding="utf-8").close()
        self._rehydrate()

    def _rehydrate(self) -> None:
        if not os.path.exists(self._path):
            return
        with open(self._path, encoding="utf-8") as fh:
            for line in fh:
                line = line.strip()
                if not line:
                    continue
                try:
                    record = json.loads(line)
                except json.JSONDecodeError:
                    continue
                memory_id = record.get("memoryId")
                if memory_id:
                    self._index[memory_id] = record
        self._offset = os.path.getsize(self._path)

    def _refresh(self) -> None:
        """Pull log lines appended by other replicas since our last read."""
        if not os.path.exists(self._path):
            return
        size = os.path.getsize(self._path)
        if size < self._offset:  # rotated/compacted externally — full rebuild
            self._index.clear()
            self._offset = 0
            size = os.path.getsize(self._path)
        if size == self._offset:
            return
        with open(self._path, encoding="utf-8") as fh:
            fh.seek(self._offset)
            for line in fh:
                line = line.strip()
                if not line:
                    continue
                try:
                    record = json.loads(line)
                except json.JSONDecodeError:
                    continue
                memory_id = record.get("memoryId")
                if memory_id:
                    self._index[memory_id] = record
        self._offset = size

    def store(self, record: Dict[str, Any]) -> bool:
        """Append a record. Returns False when it is an exact duplicate write."""
        memory_id = record["memoryId"]
        with self._lock:
            self._refresh()
            existing = self._index.get(memory_id)
            if existing and existing.get("textSha256") == record.get("textSha256"):
                return False
            line = json.dumps(
                record, separators=(",", ":"), ensure_ascii=False, default=str
            )
            with open(self._path, "a", encoding="utf-8") as fh:
                fh.write(line + "\n")
                fh.flush()
                os.fsync(fh.fileno())
            self._offset = os.path.getsize(self._path)
            self._index[memory_id] = record
            return True

    def get(self, memory_id: str) -> Optional[Dict[str, Any]]:
        with self._lock:
            self._refresh()
            return self._index.get(memory_id)

    def records(self, limit: int, kind: Optional[str]) -> List[Dict[str, Any]]:
        with self._lock:
            self._refresh()
            items = list(self._index.values())
        if kind:
            items = [r for r in items if r.get("kind") == kind]
        items.sort(key=lambda r: r.get("storedAt") or "", reverse=True)
        return items[:limit]

    def search(self, query: str, limit: int) -> List[Dict[str, Any]]:
        needle = query.lower()
        with self._lock:
            self._refresh()
            items = list(self._index.values())
        hits = [
            r
            for r in items
            if needle in str(r.get("text") or "").lower()
            or needle in json.dumps(r.get("metadata") or {}, default=str).lower()
        ]
        hits.sort(key=lambda r: r.get("storedAt") or "", reverse=True)
        return hits[:limit]

    def stats(self) -> Dict[str, Any]:
        with self._lock:
            self._refresh()
            items = list(self._index.values())
        by_kind: Dict[str, int] = {}
        for r in items:
            key = str(r.get("kind") or "unknown")
            by_kind[key] = by_kind.get(key, 0) + 1
        return {
            "recordCount": len(items),
            "byKind": by_kind,
            "durable": os.path.exists(self._path),
            "statePath": self._path,
        }


class StoreRequest(BaseModel):
    memoryId: str = Field(..., min_length=1)
    koreId: str = Field(..., min_length=1)
    kind: str
    text: str = Field(..., min_length=1)
    metadata: Optional[Dict[str, Any]] = None
    correlationId: Optional[str] = None


def create_app(store_path: Optional[str] = None) -> FastAPI:
    store = MeshStore(store_path or _STATE_PATH)

    app = FastAPI(title="KoreNet Memory Mesh", version=VERSION)

    open_paths = {"/health", "/healthz", "/openapi.json", "/docs", "/redoc", "/"}

    def verify(authorization: Optional[str]) -> None:
        if not _AUTH_ENFORCE:
            return
        if not authorization or not authorization.startswith("Bearer "):
            raise HTTPException(
                status_code=401,
                detail={
                    "error": "JWT_MISSING",
                    "message": "Authorization bearer token required.",
                },
            )
        token = authorization[len("Bearer ") :]
        if not _JWT_SECRET:
            # fail-closed: enforced auth with no verifier key means nothing passes
            raise HTTPException(
                status_code=503,
                detail={
                    "error": "AUTH_NOT_CONFIGURED",
                    "message": "Token verification unavailable.",
                },
            )
        try:
            claims = pyjwt.decode(
                token,
                _JWT_SECRET,
                algorithms=["HS256"],
                options={
                    "verify_aud": False,
                    "verify_iss": False,
                    "require": ["exp", "iat", "iss", "aud"],
                },
            )
        except pyjwt.PyJWTError as exc:
            raise HTTPException(
                status_code=401, detail={"error": "JWT_INVALID", "message": str(exc)}
            )
        if claims.get("iss") not in {_JWT_ISSUER, "korenet.cloud"} or claims.get(
            "aud"
        ) not in {
            _JWT_AUDIENCE,
            "api.korenet.cloud",
        }:
            raise HTTPException(
                status_code=401, detail={"error": "JWT_CLAIMS_REJECTED"}
            )

    @app.middleware("http")
    async def auth_middleware(request, call_next):
        if request.url.path not in open_paths and _AUTH_ENFORCE:
            try:
                verify(request.headers.get("authorization"))
            except HTTPException as exc:
                return JSONResponse(status_code=exc.status_code, content=exc.detail)
        return await call_next(request)

    @app.get("/")
    def root() -> Dict[str, Any]:
        return {"service": "memory-mesh", "version": VERSION}

    @app.get("/health")
    @app.get("/healthz")
    def health() -> Dict[str, Any]:
        stats = store.stats()
        return {
            "status": "healthy",
            "service": "memory-mesh",
            "version": VERSION,
            "durable": stats["durable"],
            "recordCount": stats["recordCount"],
            "authEnforced": _AUTH_ENFORCE,
            "timestamp": _now_iso(),
        }

    @app.post("/api/v1/mesh/store", status_code=200)
    def store_record(
        req: StoreRequest,
        x_correlation_id: Optional[str] = Header(default=None),
    ) -> Dict[str, Any]:
        correlation_id = req.correlationId or x_correlation_id or str(uuid.uuid4())
        if not _KOREID_RE.match(req.koreId.strip()):
            _emit(
                "mesh.store.rejected",
                correlation_id,
                {"reason": "invalid-koreId", "memoryId": req.memoryId},
                "MEDIUM",
            )
            raise HTTPException(
                status_code=422,
                detail={"error": "KOREID_INVALID", "correlationId": correlation_id},
            )
        if req.kind not in _MEMORY_KINDS:
            _emit(
                "mesh.store.rejected",
                correlation_id,
                {"reason": "invalid-kind", "memoryId": req.memoryId},
                "MEDIUM",
            )
            raise HTTPException(
                status_code=422,
                detail={"error": "KIND_INVALID", "correlationId": correlation_id},
            )
        text = req.text[:_MAX_TEXT]
        record = {
            "memoryId": req.memoryId,
            "koreId": req.koreId.strip(),
            "kind": req.kind,
            "text": text,
            "textSha256": hashlib.sha256(text.encode("utf-8")).hexdigest(),
            "metadata": req.metadata or {},
            "correlationId": correlation_id,
            "storedAt": _now_iso(),
        }
        written = store.store(record)
        _emit(
            "mesh.store.accepted" if written else "mesh.store.duplicate",
            correlation_id,
            {"memoryId": req.memoryId, "kind": req.kind},
        )
        return {
            "ok": True,
            "memoryId": req.memoryId,
            "written": written,
            "duplicate": not written,
            "correlationId": correlation_id,
        }

    @app.get("/api/v1/mesh/record/{memory_id}")
    def get_record(memory_id: str) -> Dict[str, Any]:
        record = store.get(memory_id)
        if record is None:
            raise HTTPException(
                status_code=404, detail={"error": "NOT_FOUND", "memoryId": memory_id}
            )
        return {"ok": True, "record": record}

    @app.get("/api/v1/mesh/records")
    def list_records(
        limit: int = Query(50, ge=1, le=200),
        kind: Optional[str] = Query(default=None),
    ) -> Dict[str, Any]:
        return {"ok": True, "records": store.records(limit, kind)}

    @app.get("/api/v1/mesh/search")
    def search_records(
        q: str = Query(..., min_length=1), limit: int = Query(20, ge=1, le=100)
    ) -> Dict[str, Any]:
        return {"ok": True, "query": q, "hits": store.search(q, limit)}

    @app.get("/api/v1/mesh/stats")
    def mesh_stats() -> Dict[str, Any]:
        return {"ok": True, **store.stats()}

    return app


# NOTE: the store is constructed inside create_app(), which must therefore run
# at runtime startup — not at module import. Importing this module (tests,
# tooling) must never touch the default corpus path; a startup failure to
# create it remains honestly fail-closed because that IS the runtime path.
if __name__ == "__main__":
    uvicorn.run(
        create_app(), host="0.0.0.0", port=int(os.getenv("HEALTH_PORT", "8080"))
    )
