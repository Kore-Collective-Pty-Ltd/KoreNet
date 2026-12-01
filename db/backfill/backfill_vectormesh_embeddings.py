"""Backfill embeddings into the VectorMesh brain-layer corpus on Azure SQL.

Populates ``fabric.vectormesh_embeddings`` in KoreNetProd (see
``db/azure-sql/010_consolidated.sql``) from a text corpus so the read-only
``mcp-vectormesh-server`` semantic-search surface returns results. The
``embedding`` column is ``nvarchar(max)`` holding a JSON float array.

Doctrine:
  * FAIL-CLOSED — dry-run by default; you must opt in with ``--apply``. If no
    embedding provider is configured you must explicitly allow the deterministic
    offline fallback (``--allow-deterministic``) or the run aborts (no silent
    "empty" backfill).
  * NO SECRETS — connection string + Azure OpenAI credentials come from the
    environment / Workload Identity only, never hardcoded, never logged.
  * IDEMPOTENT — every row id is a stable hash of ``{relpath}#{chunk}`` and writes
    are an UPDATE-or-INSERT upsert keyed on ``id``. Re-running updates in place.
  * AUDITABLE — structured JSON logs with a correlationId; each row records its
    provider/model/dim/sha256 in ``metadata`` so deterministic-dev rows are
    identifiable and can be re-embedded later.

Embedding provider (reuses services/korenet-prime/embeddings.py contract):
  AZURE_OPENAI_ENDPOINT, AZURE_OPENAI_EMBEDDING_DEPLOYMENT,
  AZURE_OPENAI_API_VERSION (default 2024-10-21), AZURE_OPENAI_API_KEY (optional;
  Workload Identity / DefaultAzureCredential preferred).

Usage::

    # plan only (no writes)
    python db/backfill/backfill_vectormesh_embeddings.py --globs "docs/**/*.md" --limit 50

    # real backfill via Azure OpenAI
    python db/backfill/backfill_vectormesh_embeddings.py --apply --globs "docs/**/*.md"

    # offline/dev seed (deterministic vectors, clearly labelled in metadata)
    python db/backfill/backfill_vectormesh_embeddings.py --apply --allow-deterministic --limit 10
"""

from __future__ import annotations

import argparse
import glob
import hashlib
import json
import math
import os
import struct
import sys
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Iterable, List, Optional, Sequence, Tuple

SERVICE_NAME = "vectormesh-backfill"
DEFAULT_DIM = int(os.getenv("VECTORMESH_EMBED_DIM", "1536"))
DEFAULT_SCHEMA = os.getenv("VECTORMESH_SCHEMA", "fabric")
DEFAULT_TABLE = os.getenv("VECTORMESH_TABLE", "vectormesh_embeddings")
DEFAULT_ID_COLUMN = os.getenv("VECTORMESH_ID_COLUMN", "id")
DEFAULT_CONTENT_COLUMN = os.getenv("VECTORMESH_CONTENT_COLUMN", "content")
DEFAULT_EMBEDDING_COLUMN = os.getenv("VECTORMESH_EMBEDDING_COLUMN", "embedding")

_IDENT_RE = __import__("re").compile(r"^[A-Za-z_][A-Za-z0-9_]*$")


def _log(severity: str, message: str, correlation_id: str, **data: object) -> None:
    """Structured JSON log line (repo doctrine: correlationId/severity/source/ts)."""
    rec = {
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "source": SERVICE_NAME,
        "severity": severity,
        "correlationId": correlation_id,
        "message": message,
    }
    if data:
        rec["data"] = data
    stream = sys.stderr if severity in ("ERROR", "CRITICAL", "HIGH") else sys.stdout
    print(json.dumps(rec), file=stream, flush=True)


def _assert_identifier(name: str, value: str) -> str:
    if not _IDENT_RE.match(value):
        raise ValueError(f"unsafe SQL identifier for {name}: {value!r}")
    return value


# --------------------------------------------------------------------------- conn


def parse_connection_string(raw: str) -> str:
    """Validate and return an ADO-style SQL Server connection string.

    Accepts ``Server=...;Database=...;User ID=...;Password=...;`` form.
    PostgreSQL URIs are retired and rejected. Never logs the password.
    """
    raw = (raw or "").strip()
    if not raw:
        raise ValueError("empty connection string")
    if raw.startswith("postgresql://") or raw.startswith("postgres://"):
        raise ValueError(
            "PostgreSQL connection strings are retired; supply an ADO/ODBC "
            "SQL Server connection string (Server=tcp:host,1433;Database=...)"
        )
    keys = set()
    for seg in raw.split(";"):
        seg = seg.strip()
        if not seg or "=" not in seg:
            continue
        key, _, _ = seg.partition("=")
        keys.add(key.strip().lower())
    if not ({"server", "data source"} & keys):
        raise ValueError("connection string missing Server")
    if "database" not in keys:
        raise ValueError("connection string missing Database")
    return raw


def resolve_connection_string() -> str:
    for env in (
        "VECTORMESH_SQL_CONNECTION_STRING",
        "KORENET_SQL_CONNECTION_STRING",
        "SQL_CONNECTION_STRING",
        "DATABASE_URL",
    ):
        val = os.getenv(env)
        if val:
            return parse_connection_string(val)
    raise ValueError(
        "no connection string in VECTORMESH_SQL_CONNECTION_STRING / "
        "KORENET_SQL_CONNECTION_STRING / SQL_CONNECTION_STRING / DATABASE_URL"
    )


# ---------------------------------------------------------------------- provider


class EmbeddingProvider:
    """Pluggable embedding provider: Azure OpenAI when configured, else a
    deterministic offline fallback (opt-in). ``name`` and ``model`` are recorded
    in each row's metadata for provenance."""

    def __init__(self, dim: int, allow_deterministic: bool) -> None:
        self.dim = dim
        self._allow_deterministic = allow_deterministic
        self._endpoint = os.getenv("AZURE_OPENAI_ENDPOINT", "").strip()
        self._deployment = os.getenv("AZURE_OPENAI_EMBEDDING_DEPLOYMENT", "").strip()
        self._api_version = os.getenv("AZURE_OPENAI_API_VERSION", "2024-10-21").strip()
        self._api_key = os.getenv("AZURE_OPENAI_API_KEY", "").strip()
        self._client = None
        if self._azure_configured():
            self.name = "azure-openai"
            self.model = self._deployment
        elif allow_deterministic:
            self.name = "deterministic-dev"
            self.model = f"sha256-unit-{dim}"
        else:
            raise ValueError(
                "no Azure OpenAI embedding deployment configured "
                "(AZURE_OPENAI_ENDPOINT + AZURE_OPENAI_EMBEDDING_DEPLOYMENT) and "
                "--allow-deterministic not set: refusing to backfill silently"
            )

    def _azure_configured(self) -> bool:
        return bool(self._endpoint and self._deployment)

    def _supports_dimensions(self) -> bool:
        # Only the text-embedding-3 family supports the `dimensions` param.
        d = self._deployment.lower()
        return "embedding-3" in d or "text-embedding-3" in d

    def _get_client(self):
        if self._client is not None:
            return self._client
        from openai import AzureOpenAI

        if self._api_key:
            self._client = AzureOpenAI(
                azure_endpoint=self._endpoint,
                api_key=self._api_key,
                api_version=self._api_version,
            )
        else:
            from azure.identity import DefaultAzureCredential, get_bearer_token_provider

            token_provider = get_bearer_token_provider(
                DefaultAzureCredential(),
                "https://cognitiveservices.azure.com/.default",
            )
            self._client = AzureOpenAI(
                azure_endpoint=self._endpoint,
                azure_ad_token_provider=token_provider,
                api_version=self._api_version,
            )
        return self._client

    def embed(self, text: str) -> List[float]:
        if self.name == "azure-openai":
            # text-embedding-3-* support Matryoshka dimension reduction via the
            # `dimensions` param so the output matches the table's vector(dim).
            # Older models (e.g. ada-002) ignore/​reject it; guarded accordingly.
            kwargs = {"model": self._deployment, "input": text}
            if self._supports_dimensions():
                kwargs["dimensions"] = self.dim
            resp = self._get_client().embeddings.create(**kwargs)
            vec = list(resp.data[0].embedding)
            if len(vec) != self.dim:
                raise ValueError(
                    f"embedding dim {len(vec)} != expected {self.dim}; check the "
                    f"deployment ({self._deployment}) matches the table vector({self.dim})"
                )
            return vec
        return deterministic_embedding(text, self.dim)


def deterministic_embedding(text: str, dim: int) -> List[float]:
    """Reproducible, deterministic unit vector derived from sha256(text).

    NOT semantically meaningful — for offline/dev seeding only so the pipeline and
    search path can be exercised without an external model. Rows are labelled
    ``provider=deterministic-dev`` in metadata so they can be re-embedded later.
    """
    out: List[float] = []
    counter = 0
    while len(out) < dim:
        digest = hashlib.sha256(f"{text}|{counter}".encode("utf-8")).digest()
        # 8 float64 per 64-byte... actually 4 doubles (8 bytes each) per 32-byte digest
        for i in range(0, len(digest), 8):
            (val,) = struct.unpack("<Q", digest[i : i + 8])
            out.append((val / float(1 << 64)) * 2.0 - 1.0)  # -> [-1, 1)
            if len(out) >= dim:
                break
        counter += 1
    norm = math.sqrt(sum(x * x for x in out)) or 1.0
    return [x / norm for x in out]


# ------------------------------------------------------------------------ corpus


def chunk_text(text: str, max_chars: int) -> List[str]:
    """Split text into <= max_chars chunks on paragraph boundaries."""
    text = text.strip()
    if not text:
        return []
    if len(text) <= max_chars:
        return [text]
    chunks: List[str] = []
    current: List[str] = []
    size = 0
    for para in text.split("\n\n"):
        para = para.strip()
        if not para:
            continue
        if size + len(para) + 2 > max_chars and current:
            chunks.append("\n\n".join(current))
            current, size = [], 0
        if len(para) > max_chars:
            for i in range(0, len(para), max_chars):
                chunks.append(para[i : i + max_chars])
            continue
        current.append(para)
        size += len(para) + 2
    if current:
        chunks.append("\n\n".join(current))
    return chunks


def iter_corpus(
    repo_root: Path, globs: Sequence[str], max_chars: int, limit: Optional[int]
) -> Iterable[Tuple[str, str, dict]]:
    """Yield (row_id, content, metadata) for each chunk of each matched file."""
    emitted = 0
    for pattern in globs:
        for match in sorted(glob.glob(str(repo_root / pattern), recursive=True)):
            path = Path(match)
            if not path.is_file():
                continue
            try:
                raw = path.read_text(encoding="utf-8", errors="strict")
            except (UnicodeDecodeError, OSError):
                continue
            rel = path.relative_to(repo_root).as_posix()
            for idx, chunk in enumerate(chunk_text(raw, max_chars)):
                row_id = hashlib.sha256(f"{rel}#{idx}".encode("utf-8")).hexdigest()
                meta = {
                    "source": "repo",
                    "path": rel,
                    "chunkIndex": idx,
                    "sha256": hashlib.sha256(chunk.encode("utf-8")).hexdigest(),
                }
                yield row_id, chunk, meta
                emitted += 1
                if limit and emitted >= limit:
                    return


# -------------------------------------------------------------------------- main


def vector_literal(vec: Sequence[float]) -> str:
    return "[" + ",".join(repr(float(x)) for x in vec) + "]"


def run(args: argparse.Namespace) -> int:
    correlation_id = args.correlation_id or str(uuid.uuid4())
    repo_root = Path(args.repo_root).resolve()
    schema = _assert_identifier("schema", args.schema)
    table = _assert_identifier("table", args.table)
    id_col = _assert_identifier("id_column", DEFAULT_ID_COLUMN)
    content_col = _assert_identifier("content_column", DEFAULT_CONTENT_COLUMN)
    emb_col = _assert_identifier("embedding_column", DEFAULT_EMBEDDING_COLUMN)

    provider = EmbeddingProvider(args.dim, args.allow_deterministic)
    _log(
        "INFO",
        "backfill starting",
        correlation_id,
        apply=args.apply,
        provider=provider.name,
        model=provider.model,
        dim=args.dim,
        target=f"{schema}.{table}",
        globs=list(args.globs),
        limit=args.limit,
    )
    if provider.name == "deterministic-dev":
        _log(
            "HIGH",
            "using DETERMINISTIC dev embeddings (not semantic) — rows labelled "
            "provider=deterministic-dev for later re-embedding",
            correlation_id,
        )

    rows = list(iter_corpus(repo_root, args.globs, args.max_chars, args.limit))
    if not rows:
        _log("HIGH", "no corpus matched — nothing to backfill", correlation_id)
        return 2
    _log("INFO", f"corpus resolved: {len(rows)} chunk(s)", correlation_id)

    if not args.apply:
        preview = [
            {"id": r[0][:12], "path": r[2]["path"], "chars": len(r[1])}
            for r in rows[:10]
        ]
        _log(
            "INFO",
            "DRY-RUN (no writes) — pass --apply to persist",
            correlation_id,
            wouldWrite=len(rows),
            sample=preview,
        )
        return 0

    repo_scripts = Path(__file__).resolve().parents[2] / "Scripts"
    sys.path.insert(0, str(repo_scripts))
    from _sql_env import connect  # local import so dry-run/tests don't need the driver

    conn = connect(resolve_connection_string())
    written = 0
    try:
        conn.autocommit = False
        upsert = (
            f"UPDATE [{schema}].[{table}] SET "
            f"[{content_col}] = ?, [{emb_col}] = ?, "
            f"metadata = ?, updated_at = sysutcdatetime() "
            f"WHERE [{id_col}] = ?;"
            f"IF @@ROWCOUNT = 0 "
            f"INSERT INTO [{schema}].[{table}] "
            f"([{id_col}], [{content_col}], [{emb_col}], metadata, created_at, updated_at) "
            f"VALUES (?, ?, ?, ?, sysutcdatetime(), sysutcdatetime())"
        )
        with conn.cursor() as cur:
            for row_id, content, meta in rows:
                vec = provider.embed(content)
                meta = {
                    **meta,
                    "provider": provider.name,
                    "model": provider.model,
                    "dim": provider.dim,
                    "backfill": "vectormesh-brain",
                    "correlationId": correlation_id,
                }
                vec_lit = vector_literal(vec)
                meta_json = json.dumps(meta)
                cur.execute(
                    upsert,
                    (
                        content,
                        vec_lit,
                        meta_json,
                        row_id,
                        row_id,
                        content,
                        vec_lit,
                        meta_json,
                    ),
                )
                written += 1
                if written % 50 == 0:
                    conn.commit()
                    _log("INFO", f"committed {written}/{len(rows)}", correlation_id)
        conn.commit()
    except (
        Exception
    ) as exc:  # noqa: BLE001 - re-raise after rollback (no silent failure)
        conn.rollback()
        _log(
            "ERROR",
            f"backfill failed, rolled back: {exc}",
            correlation_id,
            written=written,
        )
        raise
    finally:
        conn.close()

    _log(
        "INFO",
        "backfill complete",
        correlation_id,
        written=written,
        provider=provider.name,
    )
    return 0


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(description="Backfill VectorMesh pgvector embeddings.")
    p.add_argument(
        "--apply", action="store_true", help="persist rows (default: dry-run)"
    )
    p.add_argument(
        "--allow-deterministic",
        action="store_true",
        help="permit the offline deterministic embedding fallback when no model is configured",
    )
    p.add_argument(
        "--globs",
        nargs="+",
        default=["docs/**/*.md"],
        help="corpus glob(s) relative to --repo-root (default: docs/**/*.md)",
    )
    p.add_argument("--repo-root", default=".", help="repository root (default: cwd)")
    p.add_argument("--dim", type=int, default=DEFAULT_DIM, help="embedding dimension")
    p.add_argument("--schema", default=DEFAULT_SCHEMA)
    p.add_argument("--table", default=DEFAULT_TABLE)
    p.add_argument("--max-chars", type=int, default=2000, help="max chars per chunk")
    p.add_argument("--limit", type=int, default=None, help="cap total chunks")
    p.add_argument("--correlation-id", default=None)
    return p


def main(argv: Optional[Sequence[str]] = None) -> int:
    args = build_parser().parse_args(argv)
    return run(args)


if __name__ == "__main__":
    raise SystemExit(main())
