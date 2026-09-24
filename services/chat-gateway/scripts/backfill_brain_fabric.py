"""Backfill the two legacy memory stores into the Knowledge Memory Fabric.

Sources (read-only):
  1. benjii-prime file snapshot  ``/data/vectormesh.snapshot.json`` (PVC in ns
     ``default``), read via ``kubectl exec ... cat``  -> ``{namespace: {key: entry}}``
  2. ``korenet_fabric.public.vectormesh_embeddings`` (22 rows with real
     azure-openai embeddings) read via the ``mcp-vectormesh-db`` secret.

Target (write, audited by the server): ``memory_store`` on mcp-memory
(korenet_brain.memory_fabric). Idempotent: each import carries the tag
``import:<source>:<namespace>:<key>``; keys already present under the import
agentId are skipped. Dry-run by default; ``--apply`` writes.

Never prints connection strings or secret values. Never touches the sources.
"""

from __future__ import annotations

import argparse
import base64
import hashlib
import json
import subprocess
import sys
import uuid
from typing import Any

import httpx

CTX = "akskoreneet"
MEMORY_URL_DEFAULT = "https://mcp-memory.korenet.cloud/mcp"
IMPORT_AGENT = "brain-backfill"
SNAPSHOT_PATH = "/data/vectormesh.snapshot.json"
MAX_CONTENT = 16000


def _kubectl(*args: str) -> str:
    return subprocess.run(
        ["kubectl", "--context", CTX, *args],
        capture_output=True,
        text=True,
        check=True,
        encoding="utf-8",
    ).stdout


def read_snapshot(namespace: str, deployment: str) -> dict[str, dict[str, Any]]:
    pod = _kubectl(
        "-n",
        namespace,
        "get",
        "pods",
        "-l",
        f"app={deployment}",
        "-o",
        "jsonpath={.items[0].metadata.name}",
    ).strip()
    if not pod:
        pods = json.loads(_kubectl("-n", namespace, "get", "pods", "-o", "json"))[
            "items"
        ]
        pod = next(
            p["metadata"]["name"]
            for p in pods
            if p["metadata"]["name"].startswith(deployment)
        )
    raw = subprocess.run(
        [
            "kubectl",
            "--context",
            CTX,
            "-n",
            namespace,
            "exec",
            pod,
            "-c",
            deployment,
            "--",
            "cat",
            SNAPSHOT_PATH,
        ],
        capture_output=True,
        check=True,
    ).stdout
    data = json.loads(raw.decode("utf-8"))
    return data if isinstance(data, dict) else {}


def _to_libpq(dsn: str) -> str:
    """Accept libpq URIs/keyword strings as-is; convert Npgsql-style
    ``Host=..;Port=..;Database=..;Username=..;Password=..;SSL Mode=Require``."""
    if dsn.startswith(("postgres://", "postgresql://")) or "Host=" not in dsn:
        return dsn
    keymap = {
        "host": "host",
        "server": "host",
        "port": "port",
        "database": "dbname",
        "username": "user",
        "user id": "user",
        "user": "user",
        "password": "password",
        "ssl mode": "sslmode",
        "sslmode": "sslmode",
    }
    parts = []
    for kv in dsn.split(";"):
        if "=" not in kv:
            continue
        k, v = kv.split("=", 1)
        key = keymap.get(k.strip().lower())
        if not key:
            continue
        v = v.strip()
        if key == "sslmode":
            v = (
                v.lower()
                .replace("verifyfull", "verify-full")
                .replace("verify full", "verify-full")
            )
        parts.append(f"{key}='{v}'")
    return " ".join(parts)


def read_vectormesh_rows() -> list[dict[str, Any]]:
    import psycopg  # local dependency only for this source

    b64 = _kubectl(
        "-n",
        "korenet-copilot",
        "get",
        "secret",
        "mcp-vectormesh-db",
        "-o",
        "jsonpath={.data.POSTGRES_CONNECTION_STRING}",
    ).strip()
    dsn = _to_libpq(base64.b64decode(b64).decode())
    rows: list[dict[str, Any]] = []
    with psycopg.connect(dsn, connect_timeout=15) as cx, cx.cursor() as cur:
        cur.execute("SET TRANSACTION READ ONLY")
        cur.execute(
            "select id, content, embedding::text, metadata, created_at from public.vectormesh_embeddings order by created_at"
        )
        for rid, content, emb, md, created in cur.fetchall():
            vec = [float(x) for x in emb.strip("[]").split(",")] if emb else None
            rows.append(
                {
                    "id": str(rid),
                    "content": content,
                    "embedding": vec,
                    "metadata": md or {},
                    "created_at": str(created),
                }
            )
    return rows


class Fabric:
    """Stateful streamable-HTTP MCP client. Through the public ingress the
    cookie jar carries KORENET_AFFINITY so every request lands on the pod that
    owns the session; one session is opened for the whole run."""

    def __init__(self, url: str, headers: dict[str, str]) -> None:
        self.url, self.headers = url, headers
        self.client = httpx.Client(timeout=30.0)
        self.session_id: str | None = None
        self._handshake()

    def _post(self, rpc: dict[str, Any]) -> httpx.Response:
        h = {
            **self.headers,
            "accept": "application/json, text/event-stream",
            "content-type": "application/json",
        }
        if self.session_id:
            h["mcp-session-id"] = self.session_id
        return self.client.post(self.url, json=rpc, headers=h)

    @staticmethod
    def _unwrap(r: httpx.Response) -> dict[str, Any]:
        r.raise_for_status()
        body = r.text
        if "text/event-stream" in r.headers.get("content-type", ""):
            body = [
                ln[5:].strip() for ln in body.splitlines() if ln.startswith("data:")
            ][-1]
        rpc = json.loads(body)
        if "error" in rpc:
            raise RuntimeError(rpc["error"].get("message", "rpc error"))
        return rpc.get("result") or {}

    def _handshake(self) -> None:
        r = self._post(
            {
                "jsonrpc": "2.0",
                "id": "init",
                "method": "initialize",
                "params": {
                    "protocolVersion": "2025-03-26",
                    "capabilities": {},
                    "clientInfo": {"name": "brain-backfill", "version": "1"},
                },
            }
        )
        self._unwrap(r)
        self.session_id = r.headers.get("mcp-session-id")
        if self.session_id:
            self._post({"jsonrpc": "2.0", "method": "notifications/initialized"})

    def close(self) -> None:
        if self.session_id:
            try:
                self.client.delete(
                    self.url, headers={"mcp-session-id": self.session_id}
                )
            except httpx.HTTPError:
                pass
        self.client.close()

    def call(self, tool: str, arguments: dict[str, Any]) -> dict[str, Any]:
        res = self._unwrap(
            self._post(
                {
                    "jsonrpc": "2.0",
                    "id": uuid.uuid4().hex,
                    "method": "tools/call",
                    "params": {"name": tool, "arguments": arguments},
                }
            )
        )
        if res.get("isError"):
            raise RuntimeError(
                next(
                    (
                        c.get("text")
                        for c in res.get("content", [])
                        if c.get("type") == "text"
                    ),
                    "tool error",
                )
            )
        text = next(
            (c.get("text") for c in res.get("content", []) if c.get("type") == "text"),
            "{}",
        )
        return json.loads(text)

    def existing_import_tags(self) -> set[str]:
        tags: set[str] = set()
        # Imports are spread across agentIds (authoring agent), so scan the whole
        # fabric's recent rows rather than one agent.
        data = self.call(
            "memory_recent", {"limit": 1000, "correlationId": str(uuid.uuid4())}
        )
        for m in data.get("memories", []):
            tags.update(
                t for t in (m.get("tags") or []) if str(t).startswith("import:")
            )
        return tags


def _tag(source: str, ns: str, key: str) -> str:
    # Tags are capped at 128 chars server-side; hash long keys so the tag stays unique.
    raw = f"import:{source}:{ns}:{key}"
    return (
        raw
        if len(raw) <= 128
        else f"import:{source}:{ns}:{hashlib.sha256(key.encode()).hexdigest()[:32]}"
    )


def plan_snapshot(snap: dict[str, Any], source: str) -> list[dict[str, Any]]:
    """benjii-prime VectorMesh v2 dump: ``records[]`` carry the memories;
    ``df`` is a document-frequency term index and is NOT memory - skipped."""
    items: list[dict[str, Any]] = []
    records = snap.get("records") if isinstance(snap, dict) else None
    if not isinstance(records, list):
        raise SystemExit(
            f"unexpected snapshot shape (version={snap.get('version')!r}); refusing to guess"
        )
    for r in records:
        p = r.get("payload") if isinstance(r, dict) else None
        if not isinstance(p, dict) or p.get("op") == "delete":
            continue
        ns = str(p.get("namespace") or r.get("namespace") or "unknown")
        key = str(p.get("key") or r.get("record_id"))
        value = p.get("value")
        content = (
            value
            if isinstance(value, str)
            else json.dumps(value, ensure_ascii=False, default=str)
        )
        if not content or not content.strip():
            continue
        # Store under the AUTHORING agent so its primary brain recalls its own history;
        # legacy rows with no author land under the import identity.
        agent = str(p.get("author") or "").strip() or IMPORT_AGENT
        is_chat = key.startswith("chat-exchange:") or "chat-exchange" in (
            p.get("tags") or []
        )
        items.append(
            {
                "tag": _tag(source, ns, key),
                "agentId": agent[:128],
                "memoryType": "episodic" if is_chat else "semantic",
                "content": content[:MAX_CONTENT],
                "confidence": 0.6,
                "tags": [
                    _tag(source, ns, key),
                    f"ns:{ns}",
                    "legacy-vectormesh",
                    *[str(t)[:128] for t in (p.get("tags") or [])][:20],
                ],
                "metadata": {
                    "source": source,
                    "namespace": ns,
                    "key": key,
                    "recordId": r.get("record_id"),
                    "koreId": r.get("kore_id"),
                    "author": p.get("author"),
                    "machine": p.get("machine"),
                    "environment": p.get("environment"),
                    "storedAt": r.get("stored_at"),
                    "updatedAt": p.get("updatedAt") or r.get("updated_at"),
                    "payloadHash": r.get("payload_hash"),
                },
            }
        )
    return items


def plan_rows(rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    items = []
    for r in rows:
        items.append(
            {
                "tag": _tag("korenet_fabric", "vectormesh_embeddings", r["id"]),
                "agentId": IMPORT_AGENT,
                "memoryType": "semantic",
                "content": r["content"][:MAX_CONTENT],
                "embedding": r["embedding"],
                "confidence": 0.7,
                "tags": [
                    _tag("korenet_fabric", "vectormesh_embeddings", r["id"]),
                    f"src:{(r['metadata'] or {}).get('source', 'unknown')}",
                    "legacy-vectormesh",
                ],
                "metadata": {
                    "source": "korenet_fabric.vectormesh_embeddings",
                    "id": r["id"],
                    "createdAt": r["created_at"],
                    **{
                        k: v
                        for k, v in (r["metadata"] or {}).items()
                        if k != "embedding"
                    },
                },
            }
        )
    return items


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--apply", action="store_true")
    ap.add_argument("--memory-url", default=MEMORY_URL_DEFAULT)
    ap.add_argument("--skip-snapshot", action="store_true")
    ap.add_argument("--skip-fabric-rows", action="store_true")
    ap.add_argument(
        "--bearer-env",
        default="BRAIN_BACKFILL_BEARER",
        help="env var holding an optional bearer token (never printed)",
    )
    args = ap.parse_args()

    import os

    headers = {}
    if os.environ.get(args.bearer_env):
        headers["authorization"] = f"Bearer {os.environ[args.bearer_env]}"
    fabric = Fabric(args.memory_url, headers)

    plan: list[dict[str, Any]] = []
    if not args.skip_snapshot:
        snap = read_snapshot("default", "benjii-prime")
        plan += plan_snapshot(snap, "benjii-prime-default")
        recs = snap.get("records") or []
        print(
            f"snapshot default/benjii-prime: version={snap.get('version')} records={len(recs)} doc_count={snap.get('doc_count')} df_terms(skipped)={len(snap.get('df') or {})}"
        )
    if not args.skip_fabric_rows:
        rows = read_vectormesh_rows()
        plan += plan_rows(rows)
        print(
            f"korenet_fabric.vectormesh_embeddings: rows={len(rows)} with_embedding={sum(1 for r in rows if r['embedding'])}"
        )

    existing = fabric.existing_import_tags()
    todo = [p for p in plan if p["tag"] not in existing]
    print(
        f"planned={len(plan)} already_imported={len(plan) - len(todo)} to_write={len(todo)} mode={'APPLY' if args.apply else 'DRY-RUN'}"
    )
    by_ns: dict[str, int] = {}
    for p in todo:
        k = f"{p['metadata'].get('namespace') or p['metadata']['source']} / agent={p['agentId']}"
        by_ns[k] = by_ns.get(k, 0) + 1
    for k, v in sorted(by_ns.items(), key=lambda kv: -kv[1])[:20]:
        print(f"  {v:5}  {k}")
    if not args.apply:
        fabric.close()
        return 0

    ok = fail = 0
    for p in todo:
        body = {k: v for k, v in p.items() if k != "tag" and v is not None}
        body["correlationId"] = str(uuid.uuid4())
        body["sourceCorrelationId"] = p["tag"]
        try:
            res = fabric.call("memory_store", body)
            ok += 1 if res.get("stored") else 0
        except Exception as exc:  # noqa: BLE001 - report, keep going, never silent
            fail += 1
            print(f"  FAIL {p['tag']}: {str(exc)[:160]}")
    print(f"written={ok} failed={fail}")
    stats = fabric.call("memory_stats", {"correlationId": str(uuid.uuid4())})
    print("memory_stats:", json.dumps(stats, default=str)[:400])
    fabric.close()
    return 1 if fail else 0


if __name__ == "__main__":
    sys.exit(main())
