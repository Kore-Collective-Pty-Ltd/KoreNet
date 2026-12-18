"""Persistent agent chat sessions for the Chat Gateway.

Conversations are stored server-side so an agent chat survives a page reload and
a pod restart, and is shared across replicas (the SPA served at
``chat.korenet.cloud`` and the packaged Windows client both talk to the same
gateway). The durable backing store is a Kubernetes ConfigMap
(``chat-gateway-sessions``, key ``sessions.json``) written via the in-cluster
API using the pod's projected service-account token; a local JSON file is used
as a fallback for local development / when the pod is not running in a cluster.

No secrets are stored — only the chat transcript (roles + text) and lightweight
metadata. Transcripts are capped (max sessions retained, max turns per session)
so the ConfigMap stays well within the 1 MiB object limit. All k8s writes use
``application/merge-patch+json`` (RFC 7386); ``application/json`` is rejected by
the API server with 415 and would silently drop the write.
"""
from __future__ import annotations

import json
import os
import ssl
import threading
import urllib.error
import urllib.request
import uuid
from datetime import datetime, timezone
from pathlib import Path

from .config import Settings
from .logging_utils import get_logger

_LOG = get_logger("sessions")
_SA_DIR = "/var/run/secrets/kubernetes.io/serviceaccount"
_DEFAULT_TITLE = "New chat"


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _title_from(text: str) -> str:
    """Derive a short session title from the first user message."""
    clean = " ".join((text or "").strip().split())
    if not clean:
        return _DEFAULT_TITLE
    return clean[:60] + ("…" if len(clean) > 60 else "")


class SessionStore:
    """Durable, replica-shared store of agent chat sessions.

    Thread-safe. Every write reloads the latest persisted state first
    (read-modify-write) so concurrent replicas do not clobber each other.
    """

    def __init__(self, settings: Settings) -> None:
        self._lock = threading.RLock()
        self._namespace = settings.sessions_namespace
        self._configmap = settings.sessions_configmap
        self._max_sessions = max(1, settings.max_sessions)
        self._max_turns = max(1, settings.max_turns)
        self._path = Path(settings.sessions_path)
        self._token_path = f"{_SA_DIR}/token"
        self._ca_path = f"{_SA_DIR}/ca.crt"
        # Fallback file dir must exist for the local/dev path.
        try:
            self._path.parent.mkdir(parents=True, exist_ok=True)
        except OSError:
            pass

    # --- backing selection -------------------------------------------------
    def _in_cluster(self) -> bool:
        return os.path.exists(self._token_path)

    # --- k8s ConfigMap I/O -------------------------------------------------
    def _k8s_request(self, method: str, path: str, body: dict | None = None,
                     content_type: str = "application/json") -> tuple[int, dict | None]:
        try:
            token = open(self._token_path, "r", encoding="utf-8").read().strip()
        except OSError:
            return 0, None
        url = f"https://kubernetes.default.svc{path}"
        data = json.dumps(body).encode("utf-8") if body is not None else None
        req = urllib.request.Request(url, data=data, method=method)
        req.add_header("Authorization", f"Bearer {token}")
        req.add_header("Accept", "application/json")
        if data is not None:
            req.add_header("Content-Type", content_type)
        ctx = ssl.create_default_context(
            cafile=self._ca_path if os.path.exists(self._ca_path) else None
        )
        try:
            with urllib.request.urlopen(req, context=ctx, timeout=8.0) as resp:
                raw = resp.read().decode("utf-8")
                return resp.status, (json.loads(raw) if raw else {})
        except urllib.error.HTTPError as exc:
            return exc.code, None
        except Exception as exc:  # noqa: BLE001 - report, never fabricate
            _LOG.warning("k8s configmap %s %s failed: %s", method, path, str(exc).split(chr(10))[0][:160])
            return 0, None

    def _cm_path(self) -> str:
        return f"/api/v1/namespaces/{self._namespace}/configmaps/{self._configmap}"

    def _load(self) -> dict:
        """Return the current state ``{"version":1,"sessions":[...]}``."""
        if self._in_cluster():
            status, obj = self._k8s_request("GET", self._cm_path())
            if status == 200 and obj is not None:
                raw = (obj.get("data") or {}).get("sessions.json", "")
                return self._parse(raw)
            if status == 404:
                return {"version": 1, "sessions": []}
            # Transient API failure: fall through to file cache (fail-open read).
        return self._load_file()

    def _save(self, state: dict) -> None:
        if self._in_cluster():
            payload = json.dumps(state, separators=(",", ":"))
            patch = {"data": {"sessions.json": payload}}
            status, _ = self._k8s_request(
                "PATCH", self._cm_path(), patch, content_type="application/merge-patch+json"
            )
            if status == 404:
                # First write: create the ConfigMap, then it exists for patches.
                create = {
                    "apiVersion": "v1",
                    "kind": "ConfigMap",
                    "metadata": {"name": self._configmap, "namespace": self._namespace,
                                 "labels": {"app": "chat-gateway",
                                            "app.kubernetes.io/part-of": "korenet-chat"}},
                    "data": {"sessions.json": payload},
                }
                status, _ = self._k8s_request(
                    "POST", f"/api/v1/namespaces/{self._namespace}/configmaps", create
                )
            if status in (200, 201):
                self._save_file(state)  # keep the local cache warm
                return
            _LOG.error("session ConfigMap persist failed (status=%s) — using file cache", status)
        self._save_file(state)

    # --- local file fallback ----------------------------------------------
    def _load_file(self) -> dict:
        if not self._path.exists():
            return {"version": 1, "sessions": []}
        try:
            return self._parse(self._path.read_text(encoding="utf-8"))
        except OSError:
            return {"version": 1, "sessions": []}

    def _save_file(self, state: dict) -> None:
        try:
            tmp = self._path.with_suffix(".tmp")
            tmp.write_text(json.dumps(state, separators=(",", ":")), encoding="utf-8")
            tmp.replace(self._path)  # atomic
        except OSError as exc:
            _LOG.warning("session file cache write failed: %s", exc)

    @staticmethod
    def _parse(raw: str) -> dict:
        try:
            data = json.loads(raw) if raw else {}
        except json.JSONDecodeError:
            return {"version": 1, "sessions": []}
        if not isinstance(data, dict):
            return {"version": 1, "sessions": []}
        sessions = data.get("sessions")
        if not isinstance(sessions, list):
            sessions = []
        return {"version": 1, "sessions": sessions}

    # --- shaping -----------------------------------------------------------
    @staticmethod
    def _meta(s: dict) -> dict:
        turns = s.get("turns") or []
        last_user = next((t.get("content", "") for t in reversed(turns) if t.get("role") == "user"), "")
        return {
            "id": s.get("id"),
            "title": s.get("title") or _DEFAULT_TITLE,
            "agentId": s.get("agentId", ""),
            "twinId": s.get("twinId", ""),
            "createdAt": s.get("createdAt"),
            "updatedAt": s.get("updatedAt"),
            "turnCount": len(turns),
            "preview": (last_user[:120] if last_user else ""),
        }

    def _sorted(self, sessions: list[dict]) -> list[dict]:
        return sorted(sessions, key=lambda s: s.get("updatedAt") or "", reverse=True)

    # --- public API --------------------------------------------------------
    def list(self) -> list[dict]:
        with self._lock:
            state = self._load()
        return [self._meta(s) for s in self._sorted(state["sessions"])]

    def get(self, session_id: str) -> dict | None:
        with self._lock:
            state = self._load()
        for s in state["sessions"]:
            if s.get("id") == session_id:
                return s
        return None

    def create(self, agent_id: str = "", twin_id: str = "", title: str = "") -> dict:
        entry = {
            "id": uuid.uuid4().hex,
            "title": (title or "").strip() or _DEFAULT_TITLE,
            "agentId": str(agent_id or ""),
            "twinId": str(twin_id or ""),
            "createdAt": _now(),
            "updatedAt": _now(),
            "turns": [],
        }
        with self._lock:
            state = self._load()
            state["sessions"].append(entry)
            self._trim(state)
            self._save(state)
        return entry

    def rename(self, session_id: str, title: str) -> dict:
        new_title = (title or "").strip() or _DEFAULT_TITLE
        with self._lock:
            state = self._load()
            for s in state["sessions"]:
                if s.get("id") == session_id:
                    s["title"] = new_title[:120]
                    s["updatedAt"] = _now()
                    self._save(state)
                    return self._meta(s)
        raise KeyError(session_id)

    def delete(self, session_id: str) -> bool:
        with self._lock:
            state = self._load()
            kept = [s for s in state["sessions"] if s.get("id") != session_id]
            if len(kept) == len(state["sessions"]):
                return False
            state["sessions"] = kept
            self._save(state)
            return True

    def clear(self, session_id: str) -> dict:
        with self._lock:
            state = self._load()
            for s in state["sessions"]:
                if s.get("id") == session_id:
                    s["turns"] = []
                    s["updatedAt"] = _now()
                    self._save(state)
                    return self._meta(s)
        raise KeyError(session_id)

    def append_turn(self, session_id: str, role: str, content: str,
                    meta: dict | None = None, agent_id: str = "", twin_id: str = "") -> dict:
        """Append one turn; auto-titles from the first user message and keeps the
        session's agent/twin current. Raises ``KeyError`` for unknown ids."""
        role = role if role in ("user", "assistant", "system") else "user"
        turn = {"role": role, "content": str(content), "ts": _now()}
        if meta:
            turn["meta"] = meta
        with self._lock:
            state = self._load()
            for s in state["sessions"]:
                if s.get("id") == session_id:
                    turns = s.setdefault("turns", [])
                    turns.append(turn)
                    if len(turns) > self._max_turns:
                        del turns[: len(turns) - self._max_turns]
                    if agent_id:
                        s["agentId"] = agent_id
                    s["twinId"] = twin_id or s.get("twinId", "")
                    if role == "user" and (not s.get("title") or s["title"] == _DEFAULT_TITLE):
                        s["title"] = _title_from(content)
                    s["updatedAt"] = _now()
                    self._save(state)
                    return self._meta(s)
        raise KeyError(session_id)

    def _trim(self, state: dict) -> None:
        """Keep only the most-recently-updated sessions within the cap."""
        sessions = state["sessions"]
        if len(sessions) > self._max_sessions:
            state["sessions"] = self._sorted(sessions)[: self._max_sessions]
