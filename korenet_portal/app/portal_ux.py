"""KoreNet Tenant Portal — UX enhancement backend.

Same-origin JSON API powering the client enhancement layer
(``static/js/enhancements.js``). All endpoints are mounted under
``/api/portal`` and are viewer-scoped: every response is derived from the
tenant / operator resolved from the request session, so a viewer never sees
another tenant's records, favorites or notifications.

Persistence is a small, atomic JSON file store under ``<app>/data/portal_ux``
(favorites + notification read-state). Search and the live-notification feed
read the same real deal / settlement feeds the HTML pages use, so nothing here
is a mock — it is the existing data, re-projected for the UX layer.

Design constraints honoured:
  * No external dependencies (matches the portal's tight CSP + slim image).
  * Fail-safe: a store or feed error degrades the feature to empty, never 500s
    the page (the client already handles empty/again).
  * No user-supplied HTML is ever echoed as HTML — help/changelog bodies are
    author-controlled constants; search/notification text is escaped by the
    client via textContent.
"""

from __future__ import annotations

import json
import os
import re
import tempfile
import threading
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable, Optional

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import JSONResponse

_LOCK = threading.Lock()
_SAFE_KEY = re.compile(r"[^A-Za-z0-9_.@-]+")


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _viewer_key(request: Request, current_tenant: Callable[[Request], Any]) -> str:
    """Stable, filesystem-safe identity for the current viewer."""
    try:
        tenant = current_tenant(request)
    except Exception:  # pragma: no cover - defensive
        tenant = None
    tid = getattr(tenant, "tenant_id", None)
    if tid:
        return "tenant_" + _SAFE_KEY.sub("_", str(tid))
    op = request.session.get("operator_email") if hasattr(request, "session") else None
    if op:
        return "op_" + _SAFE_KEY.sub("_", str(op))
    return "public"


class _JsonStore:
    """Tiny atomic per-viewer JSON store (favorites + read-state).

    Fail-safe: if the configured root is not writable (e.g. read-only or
    non-root container filesystem) the store falls back to a temp directory
    and, if even that is unavailable, degrades to no-op writes. It must never
    raise from __init__ / write, so the viewer-scoped UX layer can never block
    portal startup.
    """

    def __init__(self, root: Path) -> None:
        self.root = root
        self._writable = self._ensure_dir(self.root)
        if not self._writable:
            self.root = Path(tempfile.gettempdir()) / "portal_ux"
            self._writable = self._ensure_dir(self.root)

    @staticmethod
    def _ensure_dir(path: Path) -> bool:
        try:
            path.mkdir(parents=True, exist_ok=True)
            return os.access(str(path), os.W_OK)
        except OSError:
            return False

    def _path(self, viewer: str) -> Path:
        return self.root / f"{viewer}.json"

    def read(self, viewer: str) -> dict:
        path = self._path(viewer)
        if not path.exists():
            return {"favorites": [], "read_ids": []}
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
            data.setdefault("favorites", [])
            data.setdefault("read_ids", [])
            return data
        except (OSError, json.JSONDecodeError):
            return {"favorites": [], "read_ids": []}

    def write(self, viewer: str, data: dict) -> None:
        if not self._writable:
            return
        path = self._path(viewer)
        with _LOCK:
            fd, tmp = tempfile.mkstemp(dir=str(self.root), suffix=".tmp")
            try:
                with os.fdopen(fd, "w", encoding="utf-8") as fh:
                    json.dump(data, fh, ensure_ascii=False, indent=2)
                os.replace(tmp, path)
            finally:
                if os.path.exists(tmp):
                    try:
                        os.remove(tmp)
                    except OSError:
                        pass


# ---------------------------------------------------------------------------
# Author-controlled contextual help (safe, static HTML fragments).
# Keyed by URL path prefix; the client sends the current page key.
# ---------------------------------------------------------------------------
_HELP: dict[str, list[dict[str, str]]] = {
    "/deals": [
        {
            "title": "Working with deals",
            "body_html": (
                "<p>Each row is a settlement deal scoped to your tenant. Use the "
                "search palette (<strong>⌘K</strong> / <strong>/</strong>) to jump "
                "straight to a deal by reference or beneficiary.</p>"
                "<ul><li><strong>SPENDABLE</strong> — funds are available.</li>"
                "<li><strong>PENDING</strong> — awaiting settlement finality.</li>"
                "<li>Star a deal to pin it to your favorites.</li></ul>"
            ),
        }
    ],
    "/settlements": [
        {
            "title": "Settlement feed",
            "body_html": (
                "<p>Live settlement totals and status for your corridor. Figures "
                "reconcile against the ULL finality broadcast. Amounts are exact "
                "decimal values — never rounded.</p>"
            ),
        }
    ],
    "/payments": [
        {
            "title": "Payments",
            "body_html": (
                "<p>Outbound and inbound payment instructions for your tenant. "
                "Status reflects the S.A.T.O.S.H.I settlement state machine.</p>"
            ),
        }
    ],
    "/credentials": [
        {
            "title": "Credential posture",
            "body_html": (
                "<p>Your OAuth client_credentials pair and scopes. Reveal is "
                "audited. Rotate from the <strong>Rotation</strong> workbench "
                "before a certificate reaches its expiry window.</p>"
            ),
        }
    ],
    "/certificates": [
        {
            "title": "Certificates",
            "body_html": (
                "<p>mTLS certificate chain and expiry posture. A red pill means "
                "action is required — start a rotation before expiry.</p>"
            ),
        }
    ],
    "__default__": [
        {
            "title": "Getting around",
            "body_html": (
                "<p>Press <strong>⌘K</strong> (or <strong>/</strong>) to search and "
                "run actions, <strong>?</strong> for keyboard shortcuts, and the "
                "<strong>◐</strong> button to switch light/dark themes.</p>"
            ),
        }
    ],
}

# Author-controlled product changelog (newest first).
_CHANGELOG: list[dict[str, str]] = [
    {
        "id": "2026-07-14-ux",
        "date": "2026-07-14",
        "title": "New portal experience layer",
        "body_html": (
            "<p>Command palette (⌘K), universal search, dark mode, in-app "
            "notifications, contextual help, favorites, keyboard shortcuts and "
            "a fully accessible, print-ready UI.</p>"
        ),
    }
]


def _help_for(key: str) -> list[dict[str, str]]:
    key = (key or "").split("?", 1)[0]
    for prefix, arts in _HELP.items():
        if prefix != "__default__" and key.startswith(prefix):
            return arts
    return _HELP["__default__"]


def register(
    app: FastAPI,
    *,
    current_tenant: Callable[[Request], Any],
    deals_feed: Any,
    portal_bank: Any,
    host_fn: Callable[[Request], str],
    scope_fn: Callable[[Request], Optional[str]],
    base_dir: Path,
) -> None:
    """Mount the ``/api/portal`` UX endpoints onto ``app``."""

    store = _JsonStore(base_dir / "data" / "portal_ux")

    def require_viewer(request: Request) -> None:
        if not request.session.get("tenant_id") and not request.session.get("operator_email"):
            raise HTTPException(status_code=401, detail="Authentication required")

    # ---------------------------------------------------------------- search
    @app.get("/api/portal/search")
    def portal_search(request: Request, q: str = "", limit: int = 8):
        require_viewer(request)
        query = (q or "").strip()
        if len(query) < 2:
            return JSONResponse({"results": []})
        ql = query.lower()
        host = host_fn(request)
        scope = scope_fn(request)
        results: list[dict[str, str]] = []
        # Deals (real feed, tenant/scope filtered).
        try:
            for d in deals_feed.load_deals(host, limit=None, scope=scope):
                hay = " ".join(
                    str(x) for x in (d.reference, d.beneficiary, d.bank, d.deal_id, d.currency)
                ).lower()
                if ql in hay:
                    results.append(
                        {
                            "group": "Deals",
                            "title": d.reference or d.deal_id,
                            "subtitle": f"{d.beneficiary} · {d.currency} {d.amount:,.2f} · {d.status}",
                            "href": f"/deals/{d.deal_id}",
                            "icon": "▪",
                        }
                    )
                if len(results) >= limit:
                    break
        except Exception:  # pragma: no cover - degrade to no deal results
            pass
        # Settlements (real feed).
        if len(results) < limit:
            try:
                feed = portal_bank.settlements_feed(host, limit=None, scope=scope)
                for s in feed.get("settlements", []) or []:
                    hay = " ".join(
                        str(s.get(k, "")) for k in ("beneficiary", "reference", "koreId", "bank", "currency", "status")
                    ).lower()
                    if ql in hay:
                        results.append(
                            {
                                "group": "Settlements",
                                "title": str(s.get("beneficiary") or s.get("reference") or s.get("koreId") or "Settlement"),
                                "subtitle": f"{s.get('currency', '')} {s.get('amount', '')} · {s.get('status', '')}",
                                "href": "/settlements",
                                "icon": "◇",
                            }
                        )
                    if len(results) >= limit:
                        break
            except Exception:  # pragma: no cover
                pass
        return JSONResponse({"results": results[:limit]})

    # ------------------------------------------------------- notifications
    def _live_notifications(request: Request) -> list[dict[str, Any]]:
        """Project real signals into a notification list (newest first)."""
        host = host_fn(request)
        scope = scope_fn(request)
        items: list[dict[str, Any]] = []
        try:
            feed = portal_bank.settlements_feed(host, limit=None, scope=scope)
            for s in feed.get("settlements", []) or []:
                status = str(s.get("status") or "").upper()
                if status in ("PENDING", "EXCEPTION", "HELD", "FAILED"):
                    sev = "critical" if status in ("EXCEPTION", "FAILED") else "high"
                    ident = str(s.get("koreId") or s.get("reference") or s.get("beneficiary") or "settlement")
                    items.append(
                        {
                            "id": f"settle:{ident}",
                            "severity": sev,
                            "title": f"Settlement {status.title()}",
                            "body": f"{s.get('beneficiary', '')} · {s.get('currency', '')} {s.get('amount', '')}",
                            "timestamp": str(s.get("settlement_time") or _now_iso()),
                        }
                    )
        except Exception:  # pragma: no cover
            pass
        if not items:
            items.append(
                {
                    "id": "welcome",
                    "severity": "info",
                    "title": "Welcome to the new portal",
                    "body": "Press ⌘K to search, ? for shortcuts.",
                    "timestamp": _now_iso(),
                }
            )
        return items

    @app.get("/api/portal/notifications")
    def portal_notifications(request: Request, unread_only: int = 0):
        require_viewer(request)
        viewer = _viewer_key(request, current_tenant)
        read_ids = set(store.read(viewer).get("read_ids", []))
        items = _live_notifications(request)
        for it in items:
            it["read"] = it["id"] in read_ids
        if unread_only:
            items = [it for it in items if not it["read"]]
        return JSONResponse({"notifications": items})

    @app.post("/api/portal/notifications/read")
    async def portal_notifications_read(request: Request):
        require_viewer(request)
        viewer = _viewer_key(request, current_tenant)
        try:
            payload = await request.json()
        except Exception:
            payload = {}
        data = store.read(viewer)
        read_ids = set(data.get("read_ids", []))
        if payload.get("all"):
            for it in _live_notifications(request):
                read_ids.add(it["id"])
        elif payload.get("id"):
            read_ids.add(str(payload["id"]))
        data["read_ids"] = sorted(read_ids)
        store.write(viewer, data)
        return JSONResponse({"ok": True})

    # ------------------------------------------------------------ favorites
    @app.get("/api/portal/favorites")
    def portal_favorites_list(request: Request):
        require_viewer(request)
        viewer = _viewer_key(request, current_tenant)
        return JSONResponse({"favorites": store.read(viewer).get("favorites", [])})

    @app.post("/api/portal/favorites")
    async def portal_favorites_add(request: Request):
        require_viewer(request)
        viewer = _viewer_key(request, current_tenant)
        try:
            payload = await request.json()
        except Exception:
            return JSONResponse({"ok": False, "error": "bad_request"}, status_code=400)
        fid = str(payload.get("id") or "").strip()
        if not fid:
            return JSONResponse({"ok": False, "error": "id_required"}, status_code=400)
        data = store.read(viewer)
        favs = [f for f in data.get("favorites", []) if f.get("id") != fid]
        favs.insert(
            0,
            {
                "id": fid,
                "title": str(payload.get("title") or fid)[:200],
                "href": str(payload.get("href") or "")[:500],
                "added": _now_iso(),
            },
        )
        data["favorites"] = favs[:100]
        store.write(viewer, data)
        return JSONResponse({"ok": True, "favorites": data["favorites"]})

    @app.delete("/api/portal/favorites")
    async def portal_favorites_remove(request: Request):
        require_viewer(request)
        viewer = _viewer_key(request, current_tenant)
        try:
            payload = await request.json()
        except Exception:
            return JSONResponse({"ok": False, "error": "bad_request"}, status_code=400)
        fid = str(payload.get("id") or "").strip()
        data = store.read(viewer)
        data["favorites"] = [f for f in data.get("favorites", []) if f.get("id") != fid]
        store.write(viewer, data)
        return JSONResponse({"ok": True, "favorites": data["favorites"]})

    # ----------------------------------------------------------------- help
    @app.get("/api/portal/help")
    def portal_help(request: Request, key: str = ""):
        require_viewer(request)
        return JSONResponse({"articles": _help_for(key)})

    # ------------------------------------------------------------ changelog
    @app.get("/api/portal/changelog")
    def portal_changelog(request: Request):
        require_viewer(request)
        return JSONResponse({"entries": _CHANGELOG})
