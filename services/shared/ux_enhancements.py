"""KoreNet portal UX enhancement layer — shared, self-contained injector.

Drop-in for any KoreNet Flask portal/dashboard (admin, superadmin, swift, ncd,
crm, verification, …). One call — ``register_ux(app, service_name=...)`` right
after ``app = Flask(__name__)`` — gives that portal the full client-side UX
layer with zero template changes:

  * Command palette + search launcher (⌘K / /) indexing the page's own nav
  * Dark / light / system theming (self-contained tokens, anti-FOUC)
  * Keyboard shortcut cheat sheet (?)
  * In-app notification bell, contextual help drawer, favorites/bookmarks
  * Toast queue (aria-live), global progress bar, skeletons, empty states
  * Relative-time rendering, print stylesheet
  * WCAG: skip-link, focus-visible, reduced-motion, focus-trap on overlays

How it works — the module:
  1. Serves the CSS + JS from in-process routes (``/static/kore-ux.css`` /
     ``/static/kore-ux.js``) so nothing extra is needed in the image.
  2. Injects the ``<link>`` + ``<script>`` into every ``text/html`` response
     via an ``after_request`` hook (works regardless of how the portal renders
     its HTML — ``render_template`` or ``render_template_string``).
  3. Mounts graceful, viewer-scoped ``/api/portal/*`` JSON endpoints
     (help, changelog, favorites, notifications, search). Missing data simply
     degrades to empty — the client never errors.

Self-contained: defines its own ``--kore-ux-*`` design tokens with concrete
fallback colors, so it renders correctly on any portal without depending on
that portal's CSS. Fail-safe: a store/feed error degrades a feature to empty,
never 500s the page. No external dependencies.
"""

from __future__ import annotations

import json
import importlib.util
import os
import re
import tempfile
import threading
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable, Optional

from flask import Flask, Response, jsonify, request, send_file  # type: ignore

_LOCK = threading.Lock()
_SAFE_KEY = re.compile(r"[^A-Za-z0-9_.@-]+")


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


# ---------------------------------------------------------------------------
# Viewer identity + atomic per-viewer JSON store (favorites + read-state)
# ---------------------------------------------------------------------------
def _viewer_key() -> str:
    email = getattr(request, "user_email", None)
    if email:
        return "u_" + _SAFE_KEY.sub("_", str(email))
    # korenet_auth stashes the token subject in the session cookie; fall back
    # to a stable per-session anon bucket if there's no authenticated email.
    return "public"


class _JsonStore:
    def __init__(self, root: Path) -> None:
        self.root = root
        try:
            self.root.mkdir(parents=True, exist_ok=True)
        except OSError:
            pass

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
        path = self._path(viewer)
        with _LOCK:
            try:
                fd, tmp = tempfile.mkstemp(dir=str(self.root), suffix=".tmp")
                with os.fdopen(fd, "w", encoding="utf-8") as fh:
                    json.dump(data, fh, ensure_ascii=False, indent=2)
                os.replace(tmp, path)
            except OSError:
                pass


_DEFAULT_HELP = [
    {
        "title": "Getting around",
        "body_html": (
            "<p>Press <strong>⌘K</strong> (or <strong>/</strong>) to search and run "
            "actions, <strong>?</strong> for keyboard shortcuts, and the "
            "<strong>◐</strong> button to switch light/dark themes. Star any card "
            "to add it to your favorites.</p>"
        ),
    }
]

_DEFAULT_CHANGELOG = [
    {
        "id": "2026-07-15-ux",
        "date": "2026-07-15",
        "title": "New experience layer",
        "body_html": (
            "<p>Command palette, search, dark mode, in-app notifications, "
            "contextual help, favorites, keyboard shortcuts and a fully "
            "accessible, print-ready UI — now across every KoreNet portal.</p>"
        ),
    }
]


def register_ux(
    app: Flask,
    *,
    service_name: str = "KoreNet Portal",
    data_dir: Optional[str] = None,
    help_articles: Optional[list] = None,
    changelog: Optional[list] = None,
    search_provider: Optional[Callable[[str, int], list]] = None,
    notification_provider: Optional[Callable[[], list]] = None,
    enable_benjii_search: bool = True,
) -> None:
    """Wire the UX layer into ``app``. Idempotent per app instance.

    Optional hooks let a portal enrich the generic layer with its own data:
      * ``search_provider(query, limit) -> [{group,title,subtitle,href,icon}]``
      * ``notification_provider() -> [{id,severity,title,body,timestamp}]``
    Both are wrapped in try/except so a provider error degrades to empty.
    """
    if getattr(app, "_kore_ux_registered", False):
        return
    app._kore_ux_registered = True  # type: ignore[attr-defined]

    if enable_benjii_search and "benjii_search_bar" not in app.blueprints:
        module_path = Path(__file__).with_name("benjii_search_bar.py")
        spec = importlib.util.spec_from_file_location("kore_ux_benjii_search", module_path)
        if spec is None or spec.loader is None:
            raise RuntimeError("Benjii search module could not be loaded")
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        module.register(app, service=service_name)
        app.extensions["kore_ux_benjii_search"] = module

    store_root = Path(data_dir or os.environ.get("KORE_UX_DATA_DIR", "/tmp/kore-ux"))
    store = _JsonStore(store_root)
    help_content = help_articles or _DEFAULT_HELP
    changelog_content = changelog or _DEFAULT_CHANGELOG

    # -- asset routes -------------------------------------------------------
    @app.route("/static/kore-ux.css")
    @app.route("/benjii-search/widget.css")
    def _kore_ux_css():  # pragma: no cover - static bytes
        if request.path.startswith("/benjii-search/") and "benjii_search_bar" in app.blueprints:
            return app.view_functions["benjii_search_bar.widget_css"]()
        return Response(_CSS, mimetype="text/css",
                        headers={"Cache-Control": "public, max-age=3600"})

    @app.route("/static/kore-ux.js")
    @app.route("/benjii-search/widget.js")
    def _kore_ux_js():  # pragma: no cover - static bytes
        if request.path.startswith("/benjii-search/") and "benjii_search_bar" in app.blueprints:
            return app.view_functions["benjii_search_bar.widget_js"]()
        return Response(_JS, mimetype="application/javascript",
                        headers={"Cache-Control": "public, max-age=3600"})

    # -- HTML injection -----------------------------------------------------
    _TAG = (
        '<link rel="stylesheet" href="/static/kore-ux.css">'
        '<script>(function(){try{var p=localStorage.getItem("kore-theme");'
        'if(!p){var m=document.cookie.match(/(?:^|; )kore_theme=([^;]+)/);'
        'p=m?decodeURIComponent(m[1]):"system";}'
        'var e=p==="system"?(window.matchMedia("(prefers-color-scheme: dark)").matches?"dark":"light"):p;'
        'document.documentElement.setAttribute("data-theme",e);'
        'document.documentElement.setAttribute("data-theme-pref",p);}catch(e){}})();</script>'
        '<script src="/static/kore-ux.js" defer></script>'
    )
    _TAG_BYTES = _TAG.encode("utf-8")
    _ESTATE_PROFILE_BYTES = "<details data-omega-estate-profile=\"omega-supreme-estate-v1\" style=\"margin:12px 0;padding:10px 14px;border:1px solid #b89352;border-radius:8px;background:#111827;color:#f0e8d8;line-height:1.5;font-size:13px;max-width:100%;overflow-wrap:anywhere\"><summary style=\"cursor:pointer;color:#e6c487;font-weight:650\">Omega Supreme Quantum Nexus Totality / OmniFinal / Infinity Prime+++ — target profile</summary><p style=\"margin:8px 0\">Omega111 Apex Elite Supreme Totality · Omega777 Full Master Sovereign · Primeval Grandmaster · Omega Supreme Quantum Nexus Totality · OmniFinal</p><p style=\"margin:8px 0\">OneKore · KoreOne · Passport · Symbolic · Universal · Omniversal · World Expert · Advanced Enterprise · Eternal Supreme Celestial Quantum Transcendental</p><p style=\"margin:8px 0\">Assurance focus: resource-scoped authorization, source provenance, signed release and independent runtime evidence.</p><p style=\"margin:8px 0\">Configured design scope only. GAPA, KIP, PCI DSS, ISO 27001, MQSGA and Full Sovereign Certified: not assessed. GT-0: gated target, not verified. Runtime, authority and finality require independent evidence.</p></details>".encode("utf-8")

    @app.after_request
    def _kore_ux_inject(resp: Response):  # pragma: no cover - exercised via HTTP
        try:
            ctype = (resp.content_type or "").lower()
            if "text/html" not in ctype or resp.direct_passthrough:
                return resp
            body = resp.get_data()
            if b"</body>" not in body or b"/static/kore-ux.js" in body:
                return resp
            estate_profile = (
                _ESTATE_PROFILE_BYTES
                if 200 <= resp.status_code < 300 and b'data-omega-estate-profile' not in body
                else b""
            )
            resp.set_data(body.replace(b"</body>", estate_profile + _TAG_BYTES + b"</body>", 1))
        except Exception:
            pass
        return resp

    # -- graceful JSON API --------------------------------------------------
    @app.route("/api/portal/search")
    @app.route("/benjii-search/api/query", methods=["GET", "POST"])
    def _kore_ux_search():
        if request.method == "POST":
            if "benjii_search_bar" in app.blueprints:
                return app.view_functions["benjii_search_bar.query"]()
            return jsonify({"ok": False, "error": "benjii_search_unavailable"}), 503
        q = (request.args.get("q") or "").strip()
        try:
            limit = int(request.args.get("limit", 8))
        except (TypeError, ValueError):
            limit = 8
        limit = max(1, min(limit, 50))
        if len(q) < 2 or not search_provider:
            return jsonify({"results": [], "provider_available": search_provider is not None})
        try:
            return jsonify({"results": list(search_provider(q, limit))[:limit]})
        except Exception:
            app.logger.exception("Portal search provider failed")
            return jsonify({"results": [], "error": "search_unavailable"}), 503

    def _notifications() -> list:
        if notification_provider:
            try:
                return list(notification_provider())
            except Exception:
                return []
        return [{
            "id": "welcome", "severity": "info",
            "title": f"Welcome to {service_name}",
            "body": "Press ⌘K to search, ? for shortcuts.",
            "timestamp": _now_iso(),
        }]

    @app.route("/api/portal/notifications")
    def _kore_ux_notifs():
        viewer = _viewer_key()
        read_ids = set(store.read(viewer).get("read_ids", []))
        items = _notifications()
        for it in items:
            it["read"] = it.get("id") in read_ids
        if request.args.get("unread_only"):
            items = [it for it in items if not it["read"]]
        return jsonify({"notifications": items})

    @app.route("/api/portal/notifications/read", methods=["POST"])
    def _kore_ux_notifs_read():
        viewer = _viewer_key()
        payload = request.get_json(silent=True) or {}
        data = store.read(viewer)
        read_ids = set(data.get("read_ids", []))
        if payload.get("all"):
            for it in _notifications():
                read_ids.add(it.get("id"))
        elif payload.get("id"):
            read_ids.add(str(payload["id"]))
        data["read_ids"] = sorted(x for x in read_ids if x)
        store.write(viewer, data)
        return jsonify({"ok": True})

    @app.route("/api/portal/favorites", methods=["GET", "POST", "DELETE"])
    def _kore_ux_favorites():
        viewer = _viewer_key()
        data = store.read(viewer)
        if request.method == "GET":
            return jsonify({"favorites": data.get("favorites", [])})
        payload = request.get_json(silent=True) or {}
        fid = str(payload.get("id") or "").strip()
        if not fid:
            return jsonify({"ok": False, "error": "id_required"}), 400
        favs = [f for f in data.get("favorites", []) if f.get("id") != fid]
        if request.method == "POST":
            favs.insert(0, {
                "id": fid,
                "title": str(payload.get("title") or fid)[:200],
                "href": str(payload.get("href") or "")[:500],
                "added": _now_iso(),
            })
        data["favorites"] = favs[:100]
        store.write(viewer, data)
        return jsonify({"ok": True, "favorites": data["favorites"]})

    @app.route("/api/portal/help")
    def _kore_ux_help():
        return jsonify({"articles": help_content})

    @app.route("/api/portal/changelog")
    def _kore_ux_changelog():
        return jsonify({"entries": changelog_content})


# ---------------------------------------------------------------------------
# Embedded assets (self-contained; served by the routes above)
# ---------------------------------------------------------------------------
_CSS = r"""
:root{
  --kux-navy:#0A1A3A;--kux-navy2:#0F2352;--kux-gold:#C9A227;--kux-gold2:#E6BE43;
  --kux-surface:#ffffff;--kux-elevated:#ffffff;--kux-border:rgba(10,26,58,.15);
  --kux-text:#1B1B1B;--kux-muted:#5b5b5b;--kux-overlay:rgba(10,26,58,.55);
  --kux-shadow:0 10px 40px rgba(10,26,58,.22);--kux-radius:8px;
  --kux-ok:#1D6A3C;--kux-danger:#8B1A1A;
}
html[data-theme="dark"]{
  --kux-surface:#161f2e;--kux-elevated:#1d283a;--kux-border:rgba(230,190,67,.18);
  --kux-text:#e8ecf3;--kux-muted:#9fb0c9;--kux-overlay:rgba(0,0,0,.66);
  --kux-shadow:0 10px 44px rgba(0,0,0,.55);--kux-ok:#3ecf7a;--kux-danger:#e26868;
}
html[data-theme="dark"]{filter:none;}
html[data-theme="dark"] body{background:#10161f !important;color:#e8ecf3;}
.kux-skip{position:absolute;left:-9999px;top:0;z-index:100000;background:var(--kux-navy);color:var(--kux-gold);padding:10px 16px;border:2px solid var(--kux-gold);border-radius:0 0 6px 0;font:600 13px system-ui;}
.kux-skip:focus{left:0;}
a:focus-visible,button:focus-visible,input:focus-visible,select:focus-visible,textarea:focus-visible,[tabindex]:focus-visible{outline:3px solid var(--kux-gold2);outline-offset:2px;border-radius:3px;}
.kux-toolbar{display:inline-flex;align-items:center;gap:8px;vertical-align:middle;}
.kux-ibtn{position:relative;display:inline-flex;align-items:center;justify-content:center;width:34px;height:34px;padding:0;background:rgba(201,162,39,.14);border:1px solid var(--kux-gold);border-radius:6px;color:var(--kux-gold);cursor:pointer;font-size:15px;line-height:1;}
.kux-ibtn:hover{background:rgba(201,162,39,.26);}
.kux-badge{position:absolute;top:-6px;right:-6px;min-width:17px;height:17px;padding:0 4px;background:var(--kux-danger);color:#fff;border-radius:99px;font:700 10px/17px system-ui;display:none;text-align:center;}
.kux-badge.show{display:inline-block;}
.kux-search{display:inline-flex;align-items:center;gap:8px;min-width:170px;padding:7px 12px;background:rgba(127,127,127,.12);border:1px solid var(--kux-gold);border-radius:6px;color:inherit;cursor:text;font:500 12px system-ui;}
.kux-search .kux-kbd{margin-left:auto;font-size:10px;padding:1px 6px;border:1px solid var(--kux-border);border-radius:4px;opacity:.8;}
.kux-progress{position:fixed;top:0;left:0;height:3px;width:0;background:linear-gradient(90deg,var(--kux-gold),var(--kux-gold2));z-index:100001;opacity:0;transition:width .2s ease,opacity .3s ease;box-shadow:0 0 8px rgba(230,190,67,.7);}
.kux-progress.active{opacity:1;}
.kux-overlay{position:fixed;inset:0;background:var(--kux-overlay);z-index:99998;display:none;}
.kux-overlay.open{display:block;}
.kux-palette{position:fixed;top:12vh;left:50%;transform:translateX(-50%);width:min(640px,92vw);max-height:70vh;background:var(--kux-elevated);color:var(--kux-text);border:1px solid var(--kux-gold);border-radius:var(--kux-radius);box-shadow:var(--kux-shadow);z-index:99999;display:none;flex-direction:column;overflow:hidden;}
.kux-palette.open{display:flex;}
.kux-palette input{border:none;border-bottom:2px solid var(--kux-gold);border-radius:0;padding:16px 18px;font-size:16px;width:100%;background:transparent;color:var(--kux-text);box-sizing:border-box;}
.kux-palette input:focus{outline:none;}
.kux-results{overflow-y:auto;padding:6px 0;}
.kux-grp{padding:8px 18px 4px;font:700 10px system-ui;letter-spacing:1.5px;text-transform:uppercase;color:var(--kux-muted);}
.kux-res{display:flex;align-items:center;gap:12px;padding:10px 18px;cursor:pointer;font-size:14px;border-left:3px solid transparent;}
.kux-res:hover,.kux-res.active{background:rgba(201,162,39,.14);border-left-color:var(--kux-gold);}
.kux-res .kux-ico{width:20px;text-align:center;}
.kux-res .kux-t{font-weight:600;}
.kux-res .kux-s{font-size:12px;color:var(--kux-muted);}
.kux-res mark{background:var(--kux-gold2);color:var(--kux-navy);border-radius:2px;}
.kux-empty{padding:26px 18px;text-align:center;color:var(--kux-muted);font-size:14px;}
.kux-foot{border-top:1px solid var(--kux-border);padding:7px 16px;font-size:11px;color:var(--kux-muted);display:flex;gap:16px;}
.kux-kbdkey{display:inline-block;padding:2px 7px;border:1px solid var(--kux-border);border-bottom-width:2px;border-radius:4px;font:12px ui-monospace,monospace;}
.kux-drawer{position:fixed;top:0;right:0;height:100vh;width:min(420px,96vw);background:var(--kux-elevated);color:var(--kux-text);border-left:1px solid var(--kux-gold);box-shadow:var(--kux-shadow);z-index:99999;transform:translateX(100%);transition:transform .25s ease;display:flex;flex-direction:column;}
.kux-drawer.open{transform:translateX(0);}
.kux-dhead{display:flex;align-items:center;gap:10px;padding:16px 18px;border-bottom:2px solid var(--kux-gold);}
.kux-dhead h3{margin:0;font-size:16px;flex:1;}
.kux-dbody{overflow-y:auto;padding:8px 0;flex:1;}
.kux-dfoot{border-top:1px solid var(--kux-border);padding:10px 16px;display:flex;gap:10px;justify-content:flex-end;}
.kux-x{width:30px;height:30px;padding:0;font-size:16px;line-height:1;background:var(--kux-navy);color:var(--kux-gold);border:1px solid var(--kux-gold);border-radius:6px;cursor:pointer;}
.kux-notif{display:flex;gap:10px;padding:12px 18px;border-bottom:1px solid var(--kux-border);}
.kux-notif.unread{background:rgba(201,162,39,.10);}
.kux-notif .kux-dot{width:8px;height:8px;margin-top:6px;border-radius:99px;background:var(--kux-gold);flex-shrink:0;visibility:hidden;}
.kux-notif.unread .kux-dot{visibility:visible;}
.kux-nt{font-weight:600;font-size:13.5px;}
.kux-nx{font-size:12.5px;color:var(--kux-muted);margin-top:2px;}
.kux-ntime{font-size:11px;color:var(--kux-muted);margin-top:4px;}
.kux-sev{display:inline-block;font:700 10px system-ui;letter-spacing:1px;padding:1px 6px;border-radius:3px;text-transform:uppercase;}
.kux-sev.critical{background:rgba(139,26,26,.16);color:var(--kux-danger);}
.kux-sev.high{background:rgba(201,120,20,.16);color:#b5651d;}
.kux-sev.info{background:rgba(29,106,60,.14);color:var(--kux-ok);}
.kux-art{padding:14px 18px;border-bottom:1px solid var(--kux-border);}
.kux-art h4{margin:0 0 6px;font-size:14px;}
.kux-art p{margin:0 0 8px;font-size:13px;line-height:1.5;}
.kux-toasts{position:fixed;bottom:20px;right:20px;z-index:100002;display:flex;flex-direction:column;gap:10px;max-width:min(380px,92vw);}
.kux-toast{background:var(--kux-navy);color:#F7F1DF;border:1px solid var(--kux-gold);border-left-width:4px;border-radius:6px;padding:12px 14px;font-size:13px;box-shadow:var(--kux-shadow);display:flex;gap:10px;align-items:flex-start;animation:kuxin .22s ease;}
.kux-toast.success{border-left-color:var(--kux-ok);}
.kux-toast.error{border-left-color:var(--kux-danger);}
.kux-toast .kux-tb{flex:1;}
.kux-toast button{background:transparent;border:none;color:#F7F1DF;cursor:pointer;font-size:15px;padding:0 2px;}
@keyframes kuxin{from{opacity:0;transform:translateX(30px);}to{opacity:1;transform:translateX(0);}}
.kux-toast.leaving{opacity:0;transform:translateX(30px);transition:all .2s ease;}
.kux-skel{position:relative;overflow:hidden;background:rgba(127,127,127,.14);border-radius:4px;min-height:14px;margin:8px 18px;}
.kux-skel::after{content:"";position:absolute;inset:0;transform:translateX(-100%);background:linear-gradient(90deg,transparent,rgba(255,255,255,.35),transparent);animation:kuxsh 1.3s infinite;}
.kux-skel.block{height:80px;}
@keyframes kuxsh{100%{transform:translateX(100%);}}
.kux-cheat{position:fixed;top:50%;left:50%;transform:translate(-50%,-50%);width:min(520px,92vw);background:var(--kux-elevated);color:var(--kux-text);border:1px solid var(--kux-gold);border-radius:var(--kux-radius);box-shadow:var(--kux-shadow);z-index:99999;display:none;padding:22px 26px;}
.kux-cheat.open{display:block;}
.kux-cheat h3{margin:0 0 14px;border-bottom:2px solid var(--kux-gold);padding-bottom:6px;}
.kux-cheat dl{display:grid;grid-template-columns:auto 1fr;gap:10px 18px;margin:0;}
.kux-cheat dt{text-align:right;}
.kux-cheat dd{margin:0;color:var(--kux-muted);}
.kux-fav{background:transparent;border:none;color:var(--kux-muted);cursor:pointer;font-size:18px;padding:2px 6px;line-height:1;}
.kux-fav:hover,.kux-fav.active{color:var(--kux-gold);}
time[data-kux-time]{cursor:help;border-bottom:1px dotted var(--kux-muted);}
@media(prefers-reduced-motion:reduce){.kux-skel::after,.kux-toast,.kux-drawer,.kux-progress{animation:none!important;transition:none!important;}}
@media print{.kux-toolbar,.kux-toasts,.kux-progress,.kux-overlay,.kux-palette,.kux-drawer,.kux-cheat,.kux-skip,.kux-fav{display:none!important;}}
"""

_JS = r"""
(function(){"use strict";
if(window.__koreUxLoaded)return;window.__koreUxLoaded=true;
var API="/api/portal";var rm=window.matchMedia("(prefers-reduced-motion: reduce)").matches;
function h(t,a,c){var e=document.createElement(t);if(a)Object.keys(a).forEach(function(k){if(k==="class")e.className=a[k];else if(k==="text")e.textContent=a[k];else if(k==="html")e.innerHTML=a[k];else if(k.slice(0,2)==="on"&&typeof a[k]==="function")e.addEventListener(k.slice(2).toLowerCase(),a[k]);else if(a[k]!=null)e.setAttribute(k,a[k]);});(c||[]).forEach(function(x){if(x==null)return;e.appendChild(typeof x==="string"?document.createTextNode(x):x);});return e;}
function esc(s){var d=document.createElement("div");d.textContent=s==null?"":String(s);return d.innerHTML;}
function hl(t,q){if(!q)return esc(t);var i=String(t).toLowerCase().indexOf(q.toLowerCase());if(i<0)return esc(t);return esc(t.slice(0,i))+"<mark>"+esc(t.slice(i,i+q.length))+"</mark>"+esc(t.slice(i+q.length));}
function deb(fn,ms){var t;return function(){var a=arguments,s=this;clearTimeout(t);t=setTimeout(function(){fn.apply(s,a);},ms);};}
function setCookie(n,v){var d=new Date();d.setTime(d.getTime()+31536e6);document.cookie=n+"="+encodeURIComponent(v)+";expires="+d.toUTCString()+";path=/;SameSite=Lax;Secure";}
function api(p,o){return fetch(API+p,Object.assign({credentials:"same-origin",headers:{"Accept":"application/json"}},o||{})).then(function(r){if(!r.ok)throw new Error(r.status);return r.json();});}
var overlay,toasts,prog={el:null,t:null,v:0},openLayer=null,lastFocus=null;
function pstart(){if(!prog.el)return;prog.v=8;prog.el.classList.add("active");prog.el.style.width="8%";clearInterval(prog.t);prog.t=setInterval(function(){prog.v=Math.min(prog.v+Math.random()*12,90);prog.el.style.width=prog.v+"%";},240);}
function pdone(){if(!prog.el)return;clearInterval(prog.t);prog.el.style.width="100%";setTimeout(function(){prog.el.classList.remove("active");prog.el.style.width="0";},260);}
function toast(msg,o){o=o||{};if(!toasts)return;var k=o.kind||"info";var el=h("div",{class:"kux-toast "+k,role:k==="error"?"alert":"status"},[h("div",{class:"kux-tb",text:msg}),h("button",{type:"button","aria-label":"Dismiss",text:"×",onclick:function(){rem();}})]);toasts.appendChild(el);var tm=setTimeout(rem,o.duration||(k==="error"?8000:5000));function rem(){clearTimeout(tm);if(!el.parentNode)return;el.classList.add("leaving");setTimeout(function(){if(el.parentNode)el.parentNode.removeChild(el);},rm?0:220);}}
window.KoreToast=toast;
function trap(c){lastFocus=document.activeElement;var sel='a[href],button:not([disabled]),input,select,textarea,[tabindex]:not([tabindex="-1"])';function k(e){if(e.key!=="Tab")return;var it=Array.prototype.filter.call(c.querySelectorAll(sel),function(n){return n.offsetParent!==null;});if(!it.length)return;var f=it[0],l=it[it.length-1];if(e.shiftKey&&document.activeElement===f){e.preventDefault();l.focus();}else if(!e.shiftKey&&document.activeElement===l){e.preventDefault();f.focus();}}c.addEventListener("keydown",k);return function(){c.removeEventListener("keydown",k);};}
function restore(){if(lastFocus&&lastFocus.focus)try{lastFocus.focus();}catch(e){}}
function showOv(){if(overlay)overlay.classList.add("open");}function hideOv(){if(overlay&&!openLayer)overlay.classList.remove("open");}
var pal={},cmds=[];
function buildCmds(){var nav=document.querySelector("nav")||document.querySelector("header");if(nav)Array.prototype.forEach.call(nav.querySelectorAll("a[href]"),function(a){var l=a.textContent.trim();if(l&&l.length<48)cmds.push({type:"Navigate",title:l,sub:a.getAttribute("href"),href:a.getAttribute("href"),icon:"→"});});cmds.push({type:"Action",title:"Toggle dark / light theme",icon:"◐",run:cycle},{type:"Action",title:"Open notifications",icon:"🔔",run:function(){openD("notifications");}},{type:"Action",title:"Open help",icon:"❓",run:function(){openD("help");}},{type:"Action",title:"Keyboard shortcuts",icon:"⌨",run:openCheat},{type:"Action",title:"Print this page",icon:"🖨",run:function(){window.print();}});}
function openP(){if(!pal.root)return;openLayer={close:closeP};showOv();pal.root.classList.add("open");pal.input.value="";render(cmds.slice(0,8),"");pal.rel=trap(pal.root);setTimeout(function(){pal.input.focus();},10);}
function closeP(){if(!pal.root)return;searchVersion++;if(searchController)searchController.abort();pal.root.classList.remove("open");openLayer=null;hideOv();if(pal.rel)pal.rel();restore();}
function render(items,q){pal.results.innerHTML="";pal.ai=-1;pal.flat=[];if(!items.length){pal.results.appendChild(h("div",{class:"kux-empty",text:q?'No matches for "'+q+'"':"Type to search…"}));return;}var g={};items.forEach(function(x){(g[x.type]=g[x.type]||[]).push(x);});var flat=[];Object.keys(g).forEach(function(k){pal.results.appendChild(h("div",{class:"kux-grp",text:k}));g[k].forEach(function(x){var r=h("div",{class:"kux-res",role:"option",onclick:function(){run(x);}},[h("span",{class:"kux-ico",text:x.icon||"•"}),h("div",{},[h("div",{class:"kux-t",html:hl(x.title,q)}),x.sub?h("div",{class:"kux-s",html:hl(x.sub,q)}):null])]);r._i=x;flat.push(r);pal.results.appendChild(r);});});pal.flat=flat;}
function run(x){closeP();if(typeof x.run==="function")x.run();else if(x.href){pstart();window.location.href=x.href;}}
var searchVersion=0,searchController=null;
var searchRemote=deb(function(q,version,loc){if(version!==searchVersion||!q)return;var controller=new AbortController();searchController=controller;var timer=setTimeout(function(){controller.abort();},8000);api("/search?q="+encodeURIComponent(q),{signal:controller.signal}).then(function(d){if(version!==searchVersion)return;if(!Array.isArray(d.results))throw new Error("Invalid search response");var recs=d.results.filter(function(r){return r&&typeof r.title==="string"&&typeof r.href==="string"&&/^\/(?!\/)/.test(r.href);}).map(function(r){return{type:r.group||"Records",title:r.title,sub:r.subtitle,href:r.href,icon:r.icon||"▪"};});render(loc.concat(recs),q);}).catch(function(){if(version!==searchVersion)return;render(loc,q);pal.results.appendChild(h("div",{class:"kux-empty",role:"status",text:"Search unavailable. Page links remain available."}));}).finally(function(){clearTimeout(timer);});},160);
function search(q){var version=++searchVersion;if(searchController)searchController.abort();var loc=q?cmds.filter(function(c){return c.title.toLowerCase().indexOf(q.toLowerCase())>=0;}):cmds.slice(0,8);render(loc,q);searchRemote(q,version,loc);}
function palKey(e){if(!pal.flat)return;if(e.key==="ArrowDown"||e.key==="ArrowUp"){e.preventDefault();var d=e.key==="ArrowDown"?1:-1;pal.ai=Math.max(0,Math.min(pal.flat.length-1,pal.ai+d));pal.flat.forEach(function(r,i){r.classList.toggle("active",i===pal.ai);if(i===pal.ai)r.scrollIntoView({block:"nearest"});});}else if(e.key==="Enter"){e.preventDefault();var r=pal.flat[pal.ai]||pal.flat[0];if(r&&r._i)run(r._i);}}
var dr={};
function openD(kind){if(!dr.el)return;openLayer={close:closeD};showOv();dr.el.classList.add("open");dr.rel=trap(dr.el);if(kind==="notifications")loadN();else loadH();setTimeout(function(){dr.close.focus();},10);}
function closeD(){if(!dr.el)return;dr.el.classList.remove("open");openLayer=null;hideOv();if(dr.rel)dr.rel();restore();}
var badge;
function refreshBadge(){api("/notifications?unread_only=1").then(function(d){var n=(d.notifications||[]).length;if(!badge)return;badge.textContent=n>99?"99+":String(n);badge.classList.toggle("show",n>0);}).catch(function(){});}
function empty(ic,t,x){return h("div",{class:"kux-empty"},[h("div",{style:"font-size:38px;opacity:.5",text:ic}),h("div",{style:"font-weight:600;margin:8px 0 4px",text:t}),h("div",{text:x})]);}
function loadN(){dr.title.textContent="Notifications";dr.body.innerHTML="";for(var i=0;i<3;i++)dr.body.appendChild(h("div",{class:"kux-skel"}));dr.foot.innerHTML="";api("/notifications").then(function(d){dr.body.innerHTML="";var l=d.notifications||[];if(!l.length){dr.body.appendChild(empty("🔔","All caught up","No notifications."));return;}l.forEach(function(n){dr.body.appendChild(h("div",{class:"kux-notif "+(n.read?"":"unread")},[h("div",{class:"kux-dot"}),h("div",{},[h("div",{class:"kux-nt"},[n.severity?h("span",{class:"kux-sev "+n.severity,text:n.severity}):null,document.createTextNode(" "+(n.title||""))]),h("div",{class:"kux-nx",text:n.body||""}),h("time",{class:"kux-ntime","data-kux-time":n.timestamp||"",datetime:n.timestamp||""},[n.timestamp||""])])]));});rel(dr.body);dr.foot.appendChild(h("button",{class:"kux-x",style:"width:auto;padding:6px 12px",type:"button",text:"Mark all read",onclick:function(){api("/notifications/read",{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify({all:true})}).then(function(){loadN();refreshBadge();toast("All marked read",{kind:"success"});}).catch(function(){toast("Update failed",{kind:"error"});});}}));}).catch(function(){dr.body.innerHTML="";dr.body.appendChild(empty("⚠","Unavailable","Notifications are temporarily unavailable."));});}
function loadH(){dr.title.textContent="Help";dr.body.innerHTML="";for(var i=0;i<2;i++)dr.body.appendChild(h("div",{class:"kux-skel block"}));dr.foot.innerHTML="";api("/help?key="+encodeURIComponent(location.pathname)).then(function(d){dr.body.innerHTML="";var a=d.articles||[];if(!a.length){dr.body.appendChild(empty("❓","No help","No contextual help here."));return;}a.forEach(function(x){var art=h("div",{class:"kux-art"},[h("h4",{text:x.title})]);var f=h("div");f.innerHTML=x.body_html||"";art.appendChild(f);dr.body.appendChild(art);});}).catch(function(){dr.body.innerHTML="";dr.body.appendChild(empty("⚠","Unavailable","Help is temporarily unavailable."));});}
function initFav(){api("/favorites").then(function(d){var ids={};(d.favorites||[]).forEach(function(f){ids[f.id]=true;});Array.prototype.forEach.call(document.querySelectorAll("[data-fav-id]"),function(host){var id=host.getAttribute("data-fav-id"),ti=host.getAttribute("data-fav-title")||id,hr=host.getAttribute("data-fav-href")||location.pathname;var st=h("button",{class:"kux-fav"+(ids[id]?" active":""),type:"button","aria-pressed":ids[id]?"true":"false","aria-label":"Toggle favorite",text:ids[id]?"★":"☆"});st.addEventListener("click",function(){var on=st.classList.contains("active");api("/favorites",{method:on?"DELETE":"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify({id:id,title:ti,href:hr})}).then(function(){st.classList.toggle("active");var o=st.classList.contains("active");st.textContent=o?"★":"☆";st.setAttribute("aria-pressed",o?"true":"false");toast(o?"Added to favorites":"Removed from favorites",{kind:"success"});}).catch(function(){toast("Update failed",{kind:"error"});});});host.appendChild(st);});}).catch(function(){});}
function applyTheme(m){var e=m==="system"?(window.matchMedia("(prefers-color-scheme: dark)").matches?"dark":"light"):m;document.documentElement.setAttribute("data-theme",e);document.documentElement.setAttribute("data-theme-pref",m);}
function cycle(){var o=["light","dark","system"];var c=document.documentElement.getAttribute("data-theme-pref")||"system";var n=o[(o.indexOf(c)+1)%o.length];try{localStorage.setItem("kore-theme",n);}catch(e){}setCookie("kore_theme",n);applyTheme(n);toast("Theme: "+n,{kind:"info",duration:1500});}
function rel(root){Array.prototype.forEach.call((root||document).querySelectorAll("time[data-kux-time]"),function(t){var raw=t.getAttribute("data-kux-time")||t.getAttribute("datetime");if(!raw)return;var d=new Date(raw);if(isNaN(d.getTime()))return;var s=(Date.now()-d.getTime())/1000,r;if(s<60)r="just now";else if(s<3600)r=Math.floor(s/60)+"m ago";else if(s<86400)r=Math.floor(s/3600)+"h ago";else if(s<2592e3)r=Math.floor(s/86400)+"d ago";else r=d.toLocaleDateString();t.textContent=r;t.setAttribute("title",d.toLocaleString());});}
var cheat,cheatRel;
function openCheat(){if(!cheat)return;openLayer={close:closeCheat};showOv();cheat.classList.add("open");cheatRel=trap(cheat);var b=cheat.querySelector("button");if(b)setTimeout(function(){b.focus();},10);}
function closeCheat(){if(!cheat)return;cheat.classList.remove("open");openLayer=null;hideOv();if(cheatRel)cheatRel();restore();}
function typing(e){var t=e.target;return t&&(t.tagName==="INPUT"||t.tagName==="TEXTAREA"||t.tagName==="SELECT"||t.isContentEditable);}
document.addEventListener("keydown",function(e){if((e.metaKey||e.ctrlKey)&&(e.key==="k"||e.key==="K")){e.preventDefault();openP();return;}if(e.key==="Escape"&&openLayer){e.preventDefault();openLayer.close();return;}if(typing(e))return;if(e.key==="/"){e.preventDefault();openP();}else if(e.key==="?"){e.preventDefault();openCheat();}});
document.addEventListener("click",function(e){var a=e.target.closest&&e.target.closest("a[href]");if(!a)return;var hr=a.getAttribute("href");if(!hr||hr[0]==="#"||a.target==="_blank"||hr.indexOf("javascript:")===0)return;if(a.hostname&&a.hostname!==location.hostname)return;pstart();});
window.addEventListener("pageshow",pdone);
function build(){overlay=h("div",{class:"kux-overlay","aria-hidden":"true",onclick:function(){if(openLayer)openLayer.close();}});toasts=h("div",{class:"kux-toasts",role:"region","aria-live":"polite","aria-label":"Notifications"});prog.el=h("div",{class:"kux-progress",role:"progressbar"});
pal.input=h("input",{type:"text",placeholder:"Search and run actions…",autocomplete:"off",spellcheck:"false","aria-label":"Command palette"});pal.input.addEventListener("input",function(){search(pal.input.value.trim());});pal.input.addEventListener("keydown",palKey);pal.results=h("div",{class:"kux-results",role:"listbox"});pal.root=h("div",{class:"kux-palette",role:"dialog","aria-modal":"true","aria-label":"Command palette"},[pal.input,pal.results,h("div",{class:"kux-foot"},[h("span",{html:"<span class='kux-kbdkey'>↑</span> <span class='kux-kbdkey'>↓</span> navigate"}),h("span",{html:"<span class='kux-kbdkey'>↵</span> open"}),h("span",{html:"<span class='kux-kbdkey'>esc</span> close"})])]);
dr.title=h("h3",{text:"Notifications"});dr.close=h("button",{class:"kux-x",type:"button","aria-label":"Close",text:"×",onclick:closeD});dr.body=h("div",{class:"kux-dbody"});dr.foot=h("div",{class:"kux-dfoot"});dr.el=h("div",{class:"kux-drawer",role:"dialog","aria-modal":"true","aria-label":"Panel"},[h("div",{class:"kux-dhead"},[dr.title,dr.close]),dr.body,dr.foot]);
cheat=h("div",{class:"kux-cheat",role:"dialog","aria-modal":"true","aria-label":"Keyboard shortcuts"},[h("h3",{text:"Keyboard shortcuts"}),h("dl",{},[h("dt",{html:"<span class='kux-kbdkey'>⌘</span>/<span class='kux-kbdkey'>Ctrl</span> <span class='kux-kbdkey'>K</span>"}),h("dd",{text:"Command palette"}),h("dt",{html:"<span class='kux-kbdkey'>/</span>"}),h("dd",{text:"Search"}),h("dt",{html:"<span class='kux-kbdkey'>?</span>"}),h("dd",{text:"This cheat sheet"}),h("dt",{html:"<span class='kux-kbdkey'>esc</span>"}),h("dd",{text:"Close overlay"})]),h("div",{style:"text-align:right;margin-top:16px"},[h("button",{class:"kux-x",style:"width:auto;padding:6px 14px",type:"button",text:"Close",onclick:closeCheat})])]);
var root=h("div");[overlay,pal.root,dr.el,cheat,toasts,prog.el].forEach(function(n){root.appendChild(n);});document.body.appendChild(root);
var main=document.querySelector("main")||document.querySelector('[role="main"]');if(main&&!main.id)main.id="kux-main";document.body.insertBefore(h("a",{class:"kux-skip",href:"#"+(main?main.id:"kux-main"),text:"Skip to main content"}),document.body.firstChild);}
function toolbar(){var nav=document.querySelector("nav");if(!nav){nav=document.querySelector("header");}if(!nav)return;var sb=h("button",{class:"kux-search",type:"button","aria-label":"Search",onclick:openP},[h("span",{text:"🔍"}),h("span",{text:"Search"}),h("span",{class:"kux-kbd",text:(navigator.platform.indexOf("Mac")>=0?"⌘K":"Ctrl K")})]);badge=h("span",{class:"kux-badge",text:"0"});var bell=h("button",{class:"kux-ibtn",type:"button",title:"Notifications","aria-label":"Notifications",onclick:function(){openD("notifications");}},[document.createTextNode("🔔"),badge]);var help=h("button",{class:"kux-ibtn",type:"button",title:"Help","aria-label":"Help",onclick:function(){openD("help");}},[document.createTextNode("❓")]);var th=h("button",{class:"kux-ibtn",type:"button",title:"Toggle theme","aria-label":"Toggle theme",onclick:cycle},[document.createTextNode("◐")]);var tb=h("div",{class:"kux-toolbar"},[sb,bell,help,th]);nav.appendChild(tb);}
function init(){build();toolbar();buildCmds();rel(document);initFav();refreshBadge();setInterval(refreshBadge,60000);}
if(document.readyState==="loading")document.addEventListener("DOMContentLoaded",init);else init();
})();
"""
