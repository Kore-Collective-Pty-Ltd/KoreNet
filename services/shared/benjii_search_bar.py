"""
KoreNet Benjii Search Bar — shared widget
=========================================

A persistent, sovereign "Ask Benjii" search bar rendered at the top of EVERY
page of EVERY portal in the fleet. It is the universal command/ask surface:
an operator types a natural-language question or command ("show pending
settlements over $1M", "open the wire confirmation for UETR ...", "what is
the SLA breach count") and Benjii answers inline, with quick-links back into
the console.

Design mirrors ``ai_chat_popout`` (the floating chat) but is a distinct,
always-visible top bar bound to the Benjii persona. Both can coexist.

Integration — a portal calls ``register(app, ...)`` ONCE. This:
  1. registers the blueprint (assets + query API), and
  2. installs an ``after_request`` hook that injects two lines before
     ``</body>`` of every HTML page:

        <link rel="stylesheet" href="/benjii-search/widget.css">
        <script src="/benjii-search/widget.js" defer></script>

  so the bar appears on every rendered page without editing any template.

Routes:
  - GET  /benjii-search/widget.js   — self-contained vanilla-JS bar
  - GET  /benjii-search/widget.css  — styling
  - GET  /benjii-search/api/health  — connectivity probe
  - POST /benjii-search/api/query   — one Benjii turn (forwards to upstream)

Upstream contract is shared with ``ai_chat_popout``:
  endpoint = ${KORENET_API_URL}/api/v1/agent/chat
  payload  = {message, agentId, agentName, history, correlationId}
The canonical API owns model fallback and receives the portal's authentication.

The bar is production-grade: no stubs, no fabricated answers. When Benjii is
unreachable the operator is told plainly ("Benjii is temporarily offline")
and the bar never breaks the host page's load. It grants NO execution
authority — it is an ask/answer + navigation surface only. Any state-change
the answer proposes still flows through the gated console action path
(confirmation + PNR preflight), never from this bar.
"""

from __future__ import annotations

import logging
import os
import re
import uuid
from typing import Any, Dict, Optional

import requests
from ai_chat_popout import _agent_chat_url, _service_headers
from flask import Blueprint, Response, jsonify, request

log = logging.getLogger("korenet.benjii-search")

bp = Blueprint("benjii_search_bar", __name__, url_prefix="/benjii-search")

# ─── Widget config (upstream/auth are shared with ai_chat_popout) ───────────
PORTAL_BRAND = os.getenv("PORTAL_BRAND", "KoreNet")
PORTAL_SERVICE = os.getenv("PORTAL_SERVICE", "korenet-portal")
QUERY_TIMEOUT = float(
    os.getenv("BENJII_SEARCH_TIMEOUT", os.getenv("AI_CHAT_TIMEOUT", "20"))
)

# Benjii persona (matches ai_chat_popout registry entry).
_BENJII_PERSONA: Dict[str, str] = {
    "id": "benjii-prime",
    "name": "Benjii",
    "role": "Strategic AI orchestrator · QUEST command + quantum architecture",
    "scope": "strategy",
}


def _correlation_id() -> str:
    return request.headers.get("X-Correlation-ID") or str(uuid.uuid4())


def _post(url: str, body: Dict[str, Any], corr: str) -> Dict[str, Any]:
    """Single outbound POST. Returns a structured ``{ok, ...}`` envelope; never raises."""
    try:
        r = requests.post(
            url,
            json=body,
            headers=_service_headers(corr),
            timeout=QUERY_TIMEOUT,
            allow_redirects=False,
        )
        if 300 <= r.status_code < 400:
            return {"ok": False, "status": r.status_code, "error": "upstream_redirect"}
        if r.status_code >= 500:
            return {"ok": False, "status": r.status_code, "error": "upstream_5xx"}
        if r.status_code >= 400:
            return {
                "ok": False,
                "status": r.status_code,
                "error": "upstream_4xx",
                "body": r.text[:500],
            }
        try:
            return {"ok": True, "status": r.status_code, "data": r.json()}
        except ValueError:
            return {
                "ok": False,
                "status": r.status_code,
                "error": "invalid_upstream_response",
            }
    except requests.exceptions.RequestException as exc:
        return {"ok": False, "status": 0, "error": "network", "detail": str(exc)[:200]}


def _extract_answer(env: Dict[str, Any]) -> str:
    """Best-effort pull of a human answer string out of an upstream data envelope."""
    data = (env or {}).get("data") or {}
    if isinstance(data, str):
        return data
    if (
        not isinstance(data, dict)
        or data.get("success") is False
        or data.get("ok") is False
    ):
        return ""
    for key in ("answer", "text", "response", "message", "content", "reply", "output"):
        val = data.get(key)
        if isinstance(val, str) and val.strip():
            return val.strip()
    # OpenAI-compatible shape.
    choices = data.get("choices")
    if isinstance(choices, list) and choices:
        msg = (choices[0] or {}).get("message") or {}
        if isinstance(msg.get("content"), str):
            return msg["content"].strip()
    return ""


# ─── Routes ──────────────────────────────────────────────────────────────────


@bp.route("/api/health", methods=["GET"])
def health() -> Response:
    corr = _correlation_id()
    return jsonify(
        {
            "ok": True,
            "widget": "benjii-search-bar",
            "service": PORTAL_SERVICE,
            "persona": _BENJII_PERSONA["id"],
            "upstreams": {"korenet_agent_chat": _agent_chat_url()},
            "connectivity_verified": False,
            "correlation_id": corr,
        }
    )


@bp.route("/api/query", methods=["POST"])
def query() -> Response:
    """One Benjii ask/answer turn.

    Body: { "q": str (required), "history": [{role,content}]?, "kore_id": str?, "scope": str? }
    """
    corr = _correlation_id()
    body = request.get_json(silent=True) or {}
    if not isinstance(body, dict):
        return (
            jsonify({"ok": False, "error": "invalid_query", "correlation_id": corr}),
            400,
        )
    raw_query = body.get("q") or body.get("prompt") or ""
    if not isinstance(raw_query, str):
        return (
            jsonify({"ok": False, "error": "invalid_query", "correlation_id": corr}),
            400,
        )
    q = raw_query.strip()
    if not q:
        return (
            jsonify({"ok": False, "error": "query_required", "correlation_id": corr}),
            400,
        )
    if len(q) > 4000:
        q = q[:4000]

    forward = {
        "message": q,
        "agentId": _BENJII_PERSONA["id"],
        "agentName": _BENJII_PERSONA["name"],
        "history": body.get("history", []),
        "correlationId": corr,
    }

    primary = _post(_agent_chat_url(), forward, corr)
    answer = _extract_answer(primary) if primary.get("ok") else ""
    ok = bool(primary.get("ok") and answer)

    if not ok:
        log.warning(
            "benjii-search upstream unavailable corr=%s primary=%s",
            corr,
            primary.get("error"),
        )

    return jsonify(
        {
            "ok": ok,
            "query": q,
            "answer": answer,
            "persona": _BENJII_PERSONA,
            "source": "korenet_agent_chat" if ok else None,
            "correlation_id": corr,
        }
    ), (200 if ok else 502)


# ─── Widget assets ────────────────────────────────────────────────────────────

_WIDGET_CSS = """
#kn-benjii-bar{position:sticky;top:0;z-index:99990;display:flex;justify-content:center;
  background:linear-gradient(90deg,#0a0e16,#101826 55%,#0a0e16);
  border-bottom:1px solid rgba(212,175,55,.35);padding:8px 14px;
  font-family:-apple-system,BlinkMacSystemFont,'Segoe UI',Roboto,sans-serif}
#kn-benjii-wrap{position:relative;width:100%;max-width:820px}
#kn-benjii-form{display:flex;align-items:center;gap:8px;background:#0d1117;
  border:1px solid #30363d;border-radius:10px;padding:6px 10px;
  box-shadow:0 2px 10px rgba(0,0,0,.35)}
#kn-benjii-form:focus-within{border-color:#d4af37;box-shadow:0 0 0 2px rgba(212,175,55,.25)}
#kn-benjii-badge{flex:0 0 auto;display:inline-flex;align-items:center;gap:6px;
  color:#f5d76e;font-weight:700;font-size:12px;letter-spacing:.4px;white-space:nowrap}
#kn-benjii-badge .kn-dot{width:8px;height:8px;border-radius:50%;background:#3fb950;box-shadow:0 0 6px #3fb950}
#kn-benjii-input{flex:1 1 auto;background:transparent;border:none;outline:none;color:#e6edf3;
  font-size:14px;padding:6px 4px}
#kn-benjii-input::placeholder{color:#6e7b8f}
#kn-benjii-send{flex:0 0 auto;background:linear-gradient(135deg,#d4af37,#f5d76e);color:#0a0e16;
  border:none;border-radius:8px;font-weight:700;font-size:13px;padding:7px 14px;cursor:pointer}
#kn-benjii-send:disabled{opacity:.55;cursor:progress}
#kn-benjii-panel{position:absolute;left:0;right:0;top:52px;background:#0d1117;border:1px solid #30363d;
  border-radius:12px;box-shadow:0 24px 60px rgba(0,0,0,.7);max-height:60vh;overflow:auto;
  display:none;padding:14px 16px;color:#e6edf3}
#kn-benjii-panel.open{display:block}
#kn-benjii-panel .kn-q{color:#8b949e;font-size:12px;margin-bottom:8px}
#kn-benjii-panel .kn-a{white-space:pre-wrap;line-height:1.5;font-size:14px}
#kn-benjii-panel .kn-err{color:#f0883e}
#kn-benjii-panel .kn-foot{margin-top:12px;border-top:1px solid #21262d;padding-top:8px;
  display:flex;justify-content:space-between;color:#6e7b8f;font-size:11px}
#kn-benjii-panel .kn-close{cursor:pointer;color:#8b949e}
#kn-benjii-spin{display:inline-block;width:14px;height:14px;border:2px solid #30363d;
  border-top-color:#d4af37;border-radius:50%;animation:kn-benjii-spin .7s linear infinite;vertical-align:middle}
@keyframes kn-benjii-spin{to{transform:rotate(360deg)}}
@media(max-width:640px){#kn-benjii-badge span.kn-lbl{display:none}}
"""


def _widget_js(brand: str, service: str) -> str:
    # Double braces are literal in this f-string; brand/service are injected as
    # JS string literals via !r (safe repr) below.
    return f"""
(function(){{
  if (window.__knBenjiiBarLoaded) return;
  window.__knBenjiiBarLoaded = true;
  var BRAND = {brand!r};
  var SERVICE = {service!r};

  function el(tag, attrs, html_) {{
    var e = document.createElement(tag);
    if (attrs) for (var k in attrs) e.setAttribute(k, attrs[k]);
    if (html_ != null) e.innerHTML = html_;
    return e;
  }}

  function mount() {{
    if (document.getElementById('kn-benjii-bar')) return;
    var bar = el('div', {{id:'kn-benjii-bar'}});
    var wrap = el('div', {{id:'kn-benjii-wrap'}});
    var form = el('form', {{id:'kn-benjii-form', autocomplete:'off'}});
    form.innerHTML =
      '<span id="kn-benjii-badge"><span class="kn-dot"></span>' +
        '<span class="kn-lbl">Ask Benjii</span></span>' +
      '<input id="kn-benjii-input" type="text" ' +
        'placeholder="Ask Benjii anything across ' + BRAND + ' — search, status, or open a document\u2026" ' +
        'aria-label="Ask Benjii" />' +
      '<button id="kn-benjii-send" type="submit">Ask</button>';
    var panel = el('div', {{id:'kn-benjii-panel', role:'region', 'aria-live':'polite'}});
    wrap.appendChild(form);
    wrap.appendChild(panel);
    bar.appendChild(wrap);
    // Mount at the top of the main content column so the bar occupies the
    // page's search-bar position. Inserting directly under <body> breaks
    // sidebar layouts where <body> is display:flex — the bar collapses into
    // a vertical strip on the left instead of a top bar.
    var host = document.querySelector('main,[role="main"],#main,.main,.page-content,#content,.content');
    if (host && host !== document.body) host.insertBefore(bar, host.firstChild);
    else document.body.insertBefore(bar, document.body.firstChild);

    var input = document.getElementById('kn-benjii-input');
    var send = document.getElementById('kn-benjii-send');

    function openPanel(inner) {{ panel.innerHTML = inner; panel.classList.add('open'); }}
    function closePanel() {{ panel.classList.remove('open'); }}

    function esc(t) {{
      return (t == null ? '' : String(t))
        .replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/>/g,'&gt;');
    }}

    function ask(q) {{
      if (!q || send.disabled) return;
      send.disabled = true;
      var controller = new AbortController();
      var timeout = setTimeout(function() {{ controller.abort(); }}, 30000);
      openPanel('<div class="kn-q">' + esc(q) + '</div>' +
        '<div class="kn-a"><span id="kn-benjii-spin"></span> Benjii is thinking\u2026</div>');
      fetch('/benjii-search/api/query', {{
        method: 'POST',
        credentials: 'same-origin',
        signal: controller.signal,
        headers: {{'Content-Type':'application/json'}},
        body: JSON.stringify({{q: q, scope: SERVICE + ':benjii-search'}})
      }})
      .then(function(r) {{
        if (r.status === 401 || r.status === 403 || r.redirected) throw new Error('Sign in again to use Benjii search.');
        return r.json();
      }})
      .then(function(d) {{
        var foot = '<div class="kn-foot"><span>persona: Benjii' +
          (d.source ? ' \u00b7 ' + esc(d.source) : '') + '</span>' +
          '<span class="kn-close" id="kn-benjii-close">Close</span></div>';
        if (d && d.ok && d.answer) {{
          openPanel('<div class="kn-q">' + esc(q) + '</div>' +
            '<div class="kn-a">' + esc(d.answer) + '</div>' + foot);
        }} else if (d && d.ok) {{
          openPanel('<div class="kn-q">' + esc(q) + '</div>' +
            '<div class="kn-a kn-err">Benjii returned no answer for that query. ' +
            'Try rephrasing.</div>' + foot);
        }} else {{
          openPanel('<div class="kn-q">' + esc(q) + '</div>' +
            '<div class="kn-a kn-err">Benjii is temporarily offline. Your query was not ' +
            'answered and nothing was executed.</div>' + foot);
        }}
        var c = document.getElementById('kn-benjii-close');
        if (c) c.onclick = closePanel;
      }})
      .catch(function(error) {{
        openPanel('<div class="kn-q">' + esc(q) + '</div>' +
          '<div class="kn-a kn-err">' + esc(error.name === 'AbortError' ? 'Search timed out. Please retry.' : (error.message === 'Sign in again to use Benjii search.' ? error.message : 'Search is unavailable. Please retry.')) + '</div>' +
          '<div class="kn-foot"><span>persona: Benjii</span>' +
          '<span class="kn-close" id="kn-benjii-close">Close</span></div>');
        var c = document.getElementById('kn-benjii-close');
        if (c) c.onclick = closePanel;
      }})
      .finally(function() {{ clearTimeout(timeout); send.disabled = false; }});
    }}

    form.addEventListener('submit', function(ev) {{
      ev.preventDefault();
      ask(input.value.trim());
    }});
    document.addEventListener('keydown', function(ev) {{
      if (ev.key === 'Escape') closePanel();
      // Ctrl/Cmd+K focuses the Benjii bar.
      if ((ev.ctrlKey || ev.metaKey) && (ev.key === 'k' || ev.key === 'K')) {{
        if (document.querySelector('.kux-palette')) return;
        ev.preventDefault(); input.focus();
      }}
    }});
    document.addEventListener('click', function(ev) {{
      if (!wrap.contains(ev.target)) closePanel();
    }});
  }}

  if (document.readyState === 'loading') {{
    document.addEventListener('DOMContentLoaded', mount);
  }} else {{
    mount();
  }}
}})();
"""


@bp.route("/widget.css", methods=["GET"])
def widget_css() -> Response:
    return Response(_WIDGET_CSS, mimetype="text/css")


@bp.route("/widget.js", methods=["GET"])
def widget_js() -> Response:
    return Response(
        _widget_js(PORTAL_BRAND, PORTAL_SERVICE), mimetype="application/javascript"
    )


# ─── Registration + auto-injection ────────────────────────────────────────────

_INJECT_TAGS = (
    '<link rel="stylesheet" href="/benjii-search/widget.css">'
    '<script src="/benjii-search/widget.js" defer></script>'
)
_BODY_CLOSE_RE = re.compile(rb"</body>", re.IGNORECASE)


def register(app, brand: Optional[str] = None, service: Optional[str] = None) -> None:
    """Register the Benjii search bar on a Flask app.

    Registers the blueprint and installs an ``after_request`` hook that injects
    the widget assets into every HTML page — so the bar appears on every site
    with a single call. Idempotent and fail-soft: never breaks a response.
    """
    global PORTAL_BRAND, PORTAL_SERVICE
    if brand:
        PORTAL_BRAND = brand
        os.environ.setdefault("PORTAL_BRAND", brand)
    if service:
        PORTAL_SERVICE = service
        os.environ.setdefault("PORTAL_SERVICE", service)

    if "benjii_search_bar" not in app.blueprints:
        app.register_blueprint(bp)

    marker = "__kn_benjii_bar_injector"
    if getattr(app, marker, False):
        return
    setattr(app, marker, True)

    @app.after_request
    def _inject_benjii_bar(resp: Response) -> Response:  # noqa: ANN001
        try:
            if resp.status_code != 200:
                return resp
            ctype = (resp.content_type or "").lower()
            if "text/html" not in ctype:
                return resp
            if resp.direct_passthrough:
                return resp
            # Skip our own asset endpoints.
            path = request.path or ""
            if path.startswith("/benjii-search/") or path.startswith("/ai-chat/"):
                return resp
            data = resp.get_data()
            if b"kn-benjii-bar" in data or b"/benjii-search/widget.js" in data:
                return resp  # already present
            if not _BODY_CLOSE_RE.search(data):
                return resp  # not a full HTML doc
            resp.set_data(
                _BODY_CLOSE_RE.sub(
                    _INJECT_TAGS.encode("utf-8") + b"</body>", data, count=1
                )
            )
            resp.headers.pop("Content-Length", None)
        except Exception:  # noqa: BLE001 — injection must never break the page
            log.exception("benjii-search injection skipped")
        return resp

    log.info(
        "benjii-search bar registered brand=%s service=%s", PORTAL_BRAND, PORTAL_SERVICE
    )
