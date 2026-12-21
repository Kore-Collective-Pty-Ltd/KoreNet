"""KoreNet Documents layer — full self-contained implementation.

Drop-in for the Admin portal at ``admin.korenet.cloud``. A single call —
``register_documents(app)`` after ``app = Flask(__name__)`` — mounts the
complete document / knowledge feature set:

  1.  Knowledge graph        — document + entity nodes with typed relations + traversal
  2.  Document intelligence  — deterministic keyword + entity extraction
  3.  Semantic search        — TF-ranked search (no external embeddings)
  4.  Enterprise search      — unified search across every repository
  5.  Version governance     — immutable version history + current pointer
  6.  Automated summaries    — extractive top-sentence summary
  7.  Content generation     — template-based content fill
  8.  Policy repository       — policy documents
  9.  Contract repository     — contract documents
  10. Evidence repository     — SHA-256-anchored, tamper-evident evidence

All ranking / extraction is deterministic and pure (no network, no embeddings)
so the same corpus + query always yields the same result. Evidence is
hash-anchored and integrity-verifiable. No financial actions. Persistence is an
atomic JSON store; every mutation is logged as JSON with a ``correlationId``.
"""

from __future__ import annotations

import hashlib
import json
import logging
import os
import re
import tempfile
import threading
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Tuple

from flask import Flask, Response, g, jsonify, render_template_string, request

log = logging.getLogger("admin-portal.documents")

_LOCK = threading.RLock()

_REPOS = {"general", "policy", "contract", "evidence"}
_STOPWORDS = {
    "the",
    "a",
    "an",
    "and",
    "or",
    "but",
    "if",
    "then",
    "of",
    "to",
    "in",
    "on",
    "for",
    "with",
    "as",
    "by",
    "at",
    "is",
    "are",
    "was",
    "were",
    "be",
    "been",
    "this",
    "that",
    "these",
    "those",
    "it",
    "its",
    "from",
    "which",
    "shall",
    "will",
    "may",
    "must",
    "not",
    "no",
    "we",
    "you",
    "they",
}
_TOKEN = re.compile(r"[A-Za-z0-9][A-Za-z0-9_\-]+")
_ENTITY_PATTERNS = {
    "email": re.compile(r"[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,}"),
    "isin": re.compile(r"\b[A-Z]{2}[A-Z0-9]{9}[0-9]\b"),
    "money": re.compile(r"\b(?:USD|EUR|GBP|ZAR|\$|€|£)\s?\d[\d,]*(?:\.\d+)?\b"),
    "date": re.compile(r"\b\d{4}-\d{2}-\d{2}\b"),
    "percent": re.compile(r"\b\d+(?:\.\d+)?\s?%"),
}


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _now_iso() -> str:
    return _now().isoformat(timespec="seconds")


def _correlation_id() -> str:
    cid = request.headers.get("X-Correlation-Id") if request else None
    return cid or str(uuid.uuid4())


def _viewer() -> str:
    email = getattr(request, "user_email", None) or getattr(g, "user_email", None)
    if email:
        return str(email)
    user = getattr(g, "user", None)
    if isinstance(user, dict):
        return str(user.get("email") or user.get("sub") or "system")
    return "system"


def _log(event: str, **fields: Any) -> None:
    payload = {
        "timestamp": _now_iso(),
        "source": "admin-portal.documents",
        "severity": fields.pop("severity", "INFO"),
        "event": event,
        "correlationId": fields.pop("correlationId", None) or _correlation_id(),
    }
    payload.update(fields)
    log.info(json.dumps(payload, default=str))


def _new_id(prefix: str) -> str:
    return f"{prefix}_{uuid.uuid4().hex[:12]}"


def _tokens(text: str) -> List[str]:
    return [t.lower() for t in _TOKEN.findall(text or "")]


def _content_tokens(text: str) -> List[str]:
    return [t for t in _tokens(text) if t not in _STOPWORDS and len(t) > 2]


# ---------------------------------------------------------------------------
# Persistence
# ---------------------------------------------------------------------------


def _data_root() -> Path:
    root = (
        os.environ.get("KORENET_DOCS_DATA_DIR")
        or os.environ.get("DATA_DIR")
        or os.path.join(tempfile.gettempdir(), "korenet-documents")
    )
    path = Path(root) / "documents"
    try:
        path.mkdir(parents=True, exist_ok=True)
    except OSError:
        pass
    return path


class _Store:
    COLLECTIONS = ("documents", "edges")

    def __init__(self, root: Path) -> None:
        self.root = root

    def _path(self, collection: str) -> Path:
        return self.root / f"{collection}.json"

    def _read(self, collection: str) -> Dict[str, dict]:
        path = self._path(collection)
        if not path.exists():
            return {}
        try:
            with path.open("r", encoding="utf-8") as fh:
                data = json.load(fh)
            return data if isinstance(data, dict) else {}
        except (OSError, json.JSONDecodeError):
            return {}

    def _write(self, collection: str, data: Dict[str, dict]) -> None:
        path = self._path(collection)
        fd, tmp = tempfile.mkstemp(
            dir=str(self.root), prefix=f".{collection}.", suffix=".tmp"
        )
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as fh:
                json.dump(data, fh, ensure_ascii=False, default=str)
            os.replace(tmp, path)
        finally:
            if os.path.exists(tmp):
                try:
                    os.remove(tmp)
                except OSError:
                    pass

    def list(self, collection: str) -> List[dict]:
        with _LOCK:
            return list(self._read(collection).values())

    def get(self, collection: str, record_id: str) -> Optional[dict]:
        with _LOCK:
            return self._read(collection).get(record_id)

    def put(self, collection: str, record: dict) -> dict:
        with _LOCK:
            data = self._read(collection)
            record.setdefault("id", _new_id(collection[:3]))
            record.setdefault("created_at", _now_iso())
            record["updated_at"] = _now_iso()
            data[record["id"]] = record
            self._write(collection, data)
            return record

    def find(self, collection: str, predicate: Callable[[dict], bool]) -> List[dict]:
        return [r for r in self.list(collection) if predicate(r)]


_STORE = _Store(_data_root())


# ---------------------------------------------------------------------------
# Deterministic NLP-ish engines (pure)
# ---------------------------------------------------------------------------


def extract_intelligence(doc: dict) -> dict:
    body = doc.get("body", "") or ""
    toks = _content_tokens(body)
    freq: Dict[str, int] = {}
    for t in toks:
        freq[t] = freq.get(t, 0) + 1
    keywords = [
        {"term": k, "count": v}
        for k, v in sorted(freq.items(), key=lambda kv: (-kv[1], kv[0]))[:12]
    ]
    entities: Dict[str, List[str]] = {}
    for name, pat in _ENTITY_PATTERNS.items():
        found = sorted(set(pat.findall(body)))
        if found:
            entities[name] = found
    sentences = [s.strip() for s in re.split(r"(?<=[.!?])\s+", body) if s.strip()]
    return {
        "word_count": len(_tokens(body)),
        "content_word_count": len(toks),
        "unique_terms": len(freq),
        "keywords": keywords,
        "entities": entities,
        "sentence_count": len(sentences),
    }


def _score_doc(doc: dict, query_terms: List[str]) -> float:
    if not query_terms:
        return 0.0
    body_toks = _tokens(doc.get("body", ""))
    title_toks = _tokens(doc.get("title", ""))
    tf: Dict[str, int] = {}
    for t in body_toks:
        tf[t] = tf.get(t, 0) + 1
    title_set = set(title_toks)
    score = 0.0
    for q in query_terms:
        score += tf.get(q, 0)
        if q in title_set:
            score += 5.0  # title match weighted heavily
    return score


def search(docs: List[dict], query: str) -> List[dict]:
    qterms = [t for t in _tokens(query) if t not in _STOPWORDS]
    scored = []
    for d in docs:
        s = _score_doc(d, qterms)
        if s > 0:
            scored.append((s, d))
    scored.sort(key=lambda x: (-x[0], x[1].get("title", "")))
    return [
        {
            "id": d["id"],
            "title": d.get("title"),
            "repo": d.get("repo"),
            "score": round(s, 2),
            "snippet": (d.get("body", "")[:160]),
        }
        for s, d in scored
    ]


def summarize(doc: dict, max_sentences: int = 3) -> dict:
    body = doc.get("body", "") or ""
    sentences = [s.strip() for s in re.split(r"(?<=[.!?])\s+", body) if s.strip()]
    if not sentences:
        return {"summary": "", "sentences_used": 0, "total_sentences": 0}
    freq: Dict[str, int] = {}
    for t in _content_tokens(body):
        freq[t] = freq.get(t, 0) + 1
    scored: List[Tuple[float, int, str]] = []
    for idx, sent in enumerate(sentences):
        s_score = sum(freq.get(t, 0) for t in _content_tokens(sent))
        scored.append((s_score, idx, sent))
    top = sorted(scored, key=lambda x: (-x[0], x[1]))[:max_sentences]
    top_in_order = [t[2] for t in sorted(top, key=lambda x: x[1])]
    return {
        "summary": " ".join(top_in_order),
        "sentences_used": len(top_in_order),
        "total_sentences": len(sentences),
    }


def generate_content(template: str, fields: dict) -> Tuple[str, List[str]]:
    """Fill {{key}} placeholders; report any unfilled placeholders (fail-visible)."""
    placeholders = set(re.findall(r"{{\s*([A-Za-z0-9_]+)\s*}}", template or ""))
    out = template or ""
    for key in placeholders:
        if key in fields:
            out = re.sub(r"{{\s*" + re.escape(key) + r"\s*}}", str(fields[key]), out)
    unfilled = sorted(p for p in placeholders if p not in fields)
    return out, unfilled


# ---------------------------------------------------------------------------
# Flask wiring
# ---------------------------------------------------------------------------


def _json(payload: Any, status: int = 200) -> Response:
    resp = jsonify(payload)
    resp.status_code = status
    resp.headers["X-Correlation-Id"] = _correlation_id()
    return resp


def _body() -> dict:
    data = request.get_json(silent=True)
    return data if isinstance(data, dict) else {}


def _evidence_hash(body: str) -> str:
    return hashlib.sha256((body or "").encode("utf-8")).hexdigest()


_UI_PAGE = """<!doctype html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>KoreNet Documents</title>
<style>
 :root{--bg:#0b0f1a;--card:#131a2b;--fg:#e6e9f2;--mut:#8a93a6;--accent:#464feb;--line:#232b3f}
 *{box-sizing:border-box}body{margin:0;font:15px/1.5 system-ui,Segoe UI,Roboto,sans-serif;background:var(--bg);color:var(--fg)}
 header{padding:20px 28px;border-bottom:1px solid var(--line)}header h1{font-size:19px;margin:0}
 .badge{font-size:11px;color:var(--accent);border:1px solid var(--accent);border-radius:20px;padding:2px 10px;margin-left:10px}
 main{padding:24px 28px;display:grid;grid-template-columns:repeat(auto-fill,minmax(280px,1fr));gap:16px}
 .card{background:var(--card);border:1px solid var(--line);border-radius:12px;padding:18px}
 .card h2{font-size:14px;margin:0 0 6px}.card p{color:var(--mut);font-size:13px;margin:0 0 10px}
 code{background:#0d1424;border:1px solid var(--line);border-radius:6px;padding:2px 6px;font-size:12px;color:#9fb0ff}
</style></head><body>
<header><h1>KoreNet Documents<span class="badge">10 features live</span></h1></header>
<main>
{% for f in features %}
 <div class="card"><h2>{{ f.title }}</h2><p>{{ f.desc }}</p><code>{{ f.api }}</code></div>
{% endfor %}
</main></body></html>"""

_FEATURES = [
    {
        "title": "Knowledge graph",
        "desc": "Typed relations + traversal.",
        "api": "GET /api/docs/graph",
    },
    {
        "title": "Document intelligence",
        "desc": "Keyword + entity extraction.",
        "api": "GET /api/docs/documents/<id>/intelligence",
    },
    {
        "title": "Semantic search",
        "desc": "TF-ranked search.",
        "api": "GET /api/docs/search",
    },
    {
        "title": "Enterprise search",
        "desc": "Across all repositories.",
        "api": "GET /api/docs/enterprise-search",
    },
    {
        "title": "Version governance",
        "desc": "Immutable version history.",
        "api": "POST /api/docs/documents/<id>/version",
    },
    {
        "title": "Automated summaries",
        "desc": "Extractive summary.",
        "api": "GET /api/docs/documents/<id>/summary",
    },
    {
        "title": "Content generation",
        "desc": "Template fill.",
        "api": "POST /api/docs/generate",
    },
    {
        "title": "Policy repository",
        "desc": "Policy documents.",
        "api": "GET /api/docs/policies",
    },
    {
        "title": "Contract repository",
        "desc": "Contract documents.",
        "api": "GET /api/docs/contracts",
    },
    {
        "title": "Evidence repository",
        "desc": "SHA-256-anchored evidence.",
        "api": "GET /api/docs/evidence",
    },
]


def register_documents(app: Flask, store: Optional[_Store] = None) -> _Store:
    """Mount the full documents feature set onto ``app``."""
    if "documents_home" in app.view_functions:
        return store or _STORE
    st = store or _STORE

    @app.route("/documents", methods=["GET"])
    def documents_home() -> Response:  # noqa: ANN202
        return Response(
            render_template_string(_UI_PAGE, features=_FEATURES), mimetype="text/html"
        )

    # ---- document CRUD (backing store for every repo) ----------------
    @app.route("/api/docs/documents", methods=["POST"])
    def docs_create() -> Response:  # noqa: ANN202
        body = _body()
        if not body.get("title"):
            return _json({"success": False, "error": "title required"}, 400)
        repo = str(body.get("repo", "general")).lower()
        if repo not in _REPOS:
            return _json({"success": False, "error": f"repo in {sorted(_REPOS)}"}, 400)
        text = body.get("body", "")
        doc = {
            "title": body["title"],
            "repo": repo,
            "body": text,
            "tags": body.get("tags", []),
            "version": 1,
            "versions": [
                {"version": 1, "body": text, "at": _now_iso(), "by": _viewer()}
            ],
            "author": _viewer(),
        }
        if repo == "evidence":
            doc["evidence_hash"] = _evidence_hash(text)
            doc["immutable"] = True
        rec = st.put("documents", doc)
        _log("document_created", document_id=rec["id"], repo=repo)
        return _json({"success": True, "document": rec}, 201)

    @app.route("/api/docs/documents", methods=["GET"])
    def docs_list() -> Response:  # noqa: ANN202
        docs = st.list("documents")
        repo = request.args.get("repo")
        if repo:
            docs = [d for d in docs if d.get("repo") == repo]
        return _json({"count": len(docs), "documents": docs})

    @app.route("/api/docs/documents/<doc_id>", methods=["GET"])
    def docs_get(doc_id: str) -> Response:  # noqa: ANN202
        doc = st.get("documents", doc_id)
        return (
            _json({"document": doc})
            if doc
            else _json({"success": False, "error": "not found"}, 404)
        )

    # ---- 2. document intelligence ------------------------------------
    @app.route("/api/docs/documents/<doc_id>/intelligence", methods=["GET"])
    def docs_intelligence(doc_id: str) -> Response:  # noqa: ANN202
        doc = st.get("documents", doc_id)
        if not doc:
            return _json({"success": False, "error": "not found"}, 404)
        return _json({"document_id": doc_id, "intelligence": extract_intelligence(doc)})

    # ---- 3. semantic search ------------------------------------------
    @app.route("/api/docs/search", methods=["GET"])
    def docs_search() -> Response:  # noqa: ANN202
        q = request.args.get("q", "")
        if not q.strip():
            return _json({"success": False, "error": "q required"}, 400)
        results = search(st.list("documents"), q)
        return _json({"query": q, "count": len(results), "results": results})

    # ---- 4. enterprise search ----------------------------------------
    @app.route("/api/docs/enterprise-search", methods=["GET"])
    def docs_enterprise_search() -> Response:  # noqa: ANN202
        q = request.args.get("q", "")
        if not q.strip():
            return _json({"success": False, "error": "q required"}, 400)
        docs = st.list("documents")
        repo = request.args.get("repo")
        if repo:
            docs = [d for d in docs if d.get("repo") == repo]
        results = search(docs, q)
        by_repo: Dict[str, int] = {}
        for r in results:
            by_repo[r["repo"]] = by_repo.get(r["repo"], 0) + 1
        return _json(
            {"query": q, "count": len(results), "by_repo": by_repo, "results": results}
        )

    # ---- 5. version governance ---------------------------------------
    @app.route("/api/docs/documents/<doc_id>/version", methods=["POST"])
    def docs_new_version(doc_id: str) -> Response:  # noqa: ANN202
        doc = st.get("documents", doc_id)
        if not doc:
            return _json({"success": False, "error": "not found"}, 404)
        if doc.get("immutable"):
            return _json(
                {"success": False, "error": "evidence documents are immutable"}, 409
            )
        new_body = _body().get("body")
        if new_body is None:
            return _json({"success": False, "error": "body required"}, 400)
        doc["version"] = int(doc.get("version", 1)) + 1
        doc["body"] = new_body
        doc.setdefault("versions", []).append(
            {
                "version": doc["version"],
                "body": new_body,
                "at": _now_iso(),
                "by": _viewer(),
            }
        )
        st.put("documents", doc)
        _log("document_versioned", document_id=doc_id, version=doc["version"])
        return _json(
            {"success": True, "document_id": doc_id, "current_version": doc["version"]}
        )

    @app.route("/api/docs/documents/<doc_id>/versions", methods=["GET"])
    def docs_versions(doc_id: str) -> Response:  # noqa: ANN202
        doc = st.get("documents", doc_id)
        if not doc:
            return _json({"success": False, "error": "not found"}, 404)
        versions = [
            {k: v for k, v in ver.items() if k != "body"}
            for ver in doc.get("versions", [])
        ]
        return _json(
            {
                "document_id": doc_id,
                "current_version": doc.get("version"),
                "versions": versions,
            }
        )

    # ---- 6. automated summaries --------------------------------------
    @app.route("/api/docs/documents/<doc_id>/summary", methods=["GET"])
    def docs_summary(doc_id: str) -> Response:  # noqa: ANN202
        doc = st.get("documents", doc_id)
        if not doc:
            return _json({"success": False, "error": "not found"}, 404)
        n = max(1, min(10, int(request.args.get("sentences", 3))))
        return _json({"document_id": doc_id, **summarize(doc, n)})

    # ---- 7. content generation ---------------------------------------
    @app.route("/api/docs/generate", methods=["POST"])
    def docs_generate() -> Response:  # noqa: ANN202
        body = _body()
        template = body.get("template")
        if not template:
            return _json({"success": False, "error": "template required"}, 400)
        content, unfilled = generate_content(template, body.get("fields", {}))
        return _json(
            {
                "content": content,
                "unfilled_placeholders": unfilled,
                "complete": not unfilled,
            }
        )

    # ---- 8/9. policy + contract repositories -------------------------
    @app.route("/api/docs/policies", methods=["GET"])
    def docs_policies() -> Response:  # noqa: ANN202
        docs = st.find("documents", lambda d: d.get("repo") == "policy")
        return _json({"count": len(docs), "documents": docs})

    @app.route("/api/docs/contracts", methods=["GET"])
    def docs_contracts() -> Response:  # noqa: ANN202
        docs = st.find("documents", lambda d: d.get("repo") == "contract")
        return _json({"count": len(docs), "documents": docs})

    # ---- 10. evidence repository -------------------------------------
    @app.route("/api/docs/evidence", methods=["GET"])
    def docs_evidence() -> Response:  # noqa: ANN202
        docs = st.find("documents", lambda d: d.get("repo") == "evidence")
        return _json({"count": len(docs), "documents": docs})

    @app.route("/api/docs/evidence/<doc_id>/verify", methods=["GET"])
    def docs_evidence_verify(doc_id: str) -> Response:  # noqa: ANN202
        doc = st.get("documents", doc_id)
        if not doc or doc.get("repo") != "evidence":
            return _json({"success": False, "error": "evidence not found"}, 404)
        recomputed = _evidence_hash(doc.get("body", ""))
        intact = recomputed == doc.get("evidence_hash")
        return _json(
            {
                "document_id": doc_id,
                "integrity_intact": intact,
                "stored_hash": doc.get("evidence_hash"),
                "recomputed_hash": recomputed,
            }
        )

    # ---- 1. knowledge graph ------------------------------------------
    @app.route("/api/docs/graph/relate", methods=["POST"])
    def docs_relate() -> Response:  # noqa: ANN202
        body = _body()
        src, dst = body.get("source_id"), body.get("target_id")
        if not st.get("documents", src or "") or not st.get("documents", dst or ""):
            return _json(
                {
                    "success": False,
                    "error": "source_id and target_id must be existing documents",
                },
                400,
            )
        edge = st.put(
            "edges",
            {
                "source": src,
                "target": dst,
                "relationship": body.get("relationship", "related_to"),
            },
        )
        return _json({"success": True, "edge": edge}, 201)

    @app.route("/api/docs/graph", methods=["GET"])
    def docs_graph() -> Response:  # noqa: ANN202
        nodes = [
            {"id": d["id"], "label": d.get("title"), "type": d.get("repo")}
            for d in st.list("documents")
        ]
        edges = [
            {
                "source": e["source"],
                "target": e["target"],
                "relationship": e["relationship"],
            }
            for e in st.list("edges")
        ]
        return _json(
            {
                "nodes": nodes,
                "edges": edges,
                "node_count": len(nodes),
                "edge_count": len(edges),
            }
        )

    @app.route("/api/docs/graph/<doc_id>/neighbors", methods=["GET"])
    def docs_neighbors(doc_id: str) -> Response:  # noqa: ANN202
        if not st.get("documents", doc_id):
            return _json({"success": False, "error": "not found"}, 404)
        neighbors = []
        for e in st.list("edges"):
            if e["source"] == doc_id:
                neighbors.append(
                    {
                        "id": e["target"],
                        "relationship": e["relationship"],
                        "direction": "out",
                    }
                )
            elif e["target"] == doc_id:
                neighbors.append(
                    {
                        "id": e["source"],
                        "relationship": e["relationship"],
                        "direction": "in",
                    }
                )
        return _json(
            {"document_id": doc_id, "count": len(neighbors), "neighbors": neighbors}
        )

    _log("documents_registered", features=len(_FEATURES))
    return st
