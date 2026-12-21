"""
KoreNet Sovereign AI Chat Popout — shared widget
=================================================

Embeddable floating chat panel that surfaces the full KoreNet persona + fleet
agent roster (Sovereign Cloud, KoreNet Prime, Sentinel, Hachiko, KMA, UMA,
MASS, QUEST, Fleet Intel, Admiral Togo, Captain Benton, Lord Vader, etc.)
inside every portal in the fleet (banking, admin, superadmin, wise, cards,
command, payments, crypto, unified, one, vault, vaults, auth, authenticate,
accounts, exchange, dex, crm, ncd, portal, tenant, bank, benjii, verify,
swift).

Each portal registers the blueprint and injects two lines into the bottom
of its HTML <body>:

    <link rel="stylesheet" href="/ai-chat/widget.css">
    <script src="/ai-chat/widget.js" defer></script>

The widget is fully self-contained vanilla JS + CSS. No build step. No
external CDN. Pure client-side rendering.

Backend behaviour:
  - GET  /ai-chat/widget.js        — the embedded widget
  - GET  /ai-chat/widget.css       — widget styling
  - GET  /ai-chat/api/personas     — list of personas + fleet agents
  - GET  /ai-chat/api/health       — connectivity probe
  - POST /ai-chat/api/chat         — chat turn (proxies to /api/v1/agent/chat)

The widget falls back gracefully when the upstream is unavailable — it
renders the menu and an informative error inline; it never breaks the
host page's load.

Error-tolerance:
  - All upstream calls wrapped in try/except — return structured error,
    never raise.
  - Widget JS catches network errors and shows "AI temporarily offline".
  - Personas list ships in JS so the menu always loads, even if API down.

This is production-grade: no stubs, no simulations, no fallbacks that
fabricate data. When the AI is unreachable the user is told plainly.
"""

from __future__ import annotations

import json
import logging
import os
import uuid
from typing import Any, Dict, List, Optional

import requests
from flask import Blueprint, Response, current_app, jsonify, request

log = logging.getLogger("korenet.ai-chat-popout")

bp = Blueprint("ai_chat_popout", __name__, url_prefix="/ai-chat")


# ────────────────────────────────────────────────────────────────────────────
# Persona + Fleet Agent registry
#
# Sourced from AGENTS.md + .github/agents/*.agent.md.  Personas are the
# user-facing personality presets; fleet agents are the operational MCP
# agents with declared tool scopes.
# ────────────────────────────────────────────────────────────────────────────

PERSONAS: List[Dict[str, str]] = [
    {
        "id": "sovereign-cloud",
        "name": "Sovereign Cloud",
        "role": "Apex agent · full-stack engineering + Pan-African AI + Azure mastery",
        "scope": "global",
    },
    {
        "id": "copilot-prime",
        "name": "KoreNet Prime",
        "role": "Autonomous software engineering · full KoreNet sovereign stack",
        "scope": "global",
    },
    {
        "id": "korenet-fleet",
        "name": "KoreNet Fleet Intel",
        "role": "Operational SITREP + settlement observability",
        "scope": "ops",
    },
    {
        "id": "admiral-togo",
        "name": "Admiral Togo",
        "role": "Fleet commander · payment routing + multi-rail settlement",
        "scope": "payments",
    },
    {
        "id": "ananzi",
        "name": "Ananzi",
        "role": "Chaos engineer · resilience testing + failure injection",
        "scope": "resilience",
    },
    {
        "id": "benjii-prime",
        "name": "Benjii Prime",
        "role": "Strategic AI orchestrator · QUEST command + quantum architecture",
        "scope": "strategy",
    },
    {
        "id": "bob-the-builder",
        "name": "Bob The Builder",
        "role": "Infrastructure architect · AKS, ACR, security hardening",
        "scope": "infra",
    },
    {
        "id": "bryan-fury",
        "name": "Bryan Fury",
        "role": "World-class architect · zero-downtime + global payments",
        "scope": "architecture",
    },
    {
        "id": "captain-balto",
        "name": "Captain Balto",
        "role": "Arctic expedition commander · frontier treasury, OOT routing",
        "scope": "frontier",
    },
    {
        "id": "captain-benton",
        "name": "Captain Benton",
        "role": "Tactical ops · real-time monitoring + anomaly detection",
        "scope": "ops",
    },
    {
        "id": "eternal-dragon-kingdom",
        "name": "Eternal Dragon Kingdom",
        "role": "Sovereign dominion · Royal Treasury + Dragon Vaults",
        "scope": "treasury",
    },
    {
        "id": "frontliners",
        "name": "Frontliners",
        "role": "First-response squad · support triage + bank escalations",
        "scope": "support",
    },
    {
        "id": "hachiko",
        "name": "Hachiko",
        "role": "Watchdog · persistent monitoring + service uptime surveillance",
        "scope": "monitoring",
    },
    {
        "id": "hardkore-team",
        "name": "HardKore Team",
        "role": "Tiger team · major incident bridge + RCA",
        "scope": "incident",
    },
    {
        "id": "inspector-gadget",
        "name": "Inspector Gadget",
        "role": "Audit & compliance coordinator · evidence packs + risk signals",
        "scope": "compliance",
    },
    {
        "id": "king-kong",
        "name": "King Kong",
        "role": "Bulk batch processing · high-volume transaction ops",
        "scope": "batch",
    },
    {
        "id": "koremesh",
        "name": "KoreMesh",
        "role": "Mesh networking · service discovery + inter-corridor routing",
        "scope": "networking",
    },
    {
        "id": "lex",
        "name": "Lex",
        "role": "Legal & compliance intelligence · PCI-DSS, GDPR, digital forensics",
        "scope": "legal",
    },
    {
        "id": "livinci-codex",
        "name": "LiVinci Codex",
        "role": "AI/ML orchestrator · MLflow registry + Kafka + GPU fleets",
        "scope": "ml",
    },
    {
        "id": "lord-vader",
        "name": "Lord Vader",
        "role": "Banking ops commander · fiat/crypto + nostro management",
        "scope": "banking",
    },
    {
        "id": "mass",
        "name": "MASS",
        "role": "Multi-Agent Surveillance System · intelligence correlation",
        "scope": "surveillance",
    },
    {
        "id": "quantum-satellite-mesh",
        "name": "Quantum Satellite Mesh",
        "role": "Out-of-band relay · QRC key exchange + disaster continuity",
        "scope": "comms",
    },
    {
        "id": "sentinel",
        "name": "Sentinel",
        "role": "AI guardian · threat detection + blockchain monitoring",
        "scope": "security",
    },
    {
        "id": "the-commander",
        "name": "The Commander",
        "role": "Sovereign ops commander · tactical fleet orchestration",
        "scope": "command",
    },
    {
        "id": "the-dominatrix",
        "name": "The Dominatrix",
        "role": "Compliance enforcer · PCI-DSS 4.0, GDPR, Basel III, MiFID II",
        "scope": "compliance",
    },
    {
        "id": "the-jurist",
        "name": "The Jurist",
        "role": "Legal authority · transaction validation + cross-border",
        "scope": "legal",
    },
    {
        "id": "the-oracle",
        "name": "The Oracle",
        "role": "Predictive analytics · ML risk forecasting + routing optimisation",
        "scope": "analytics",
    },
    {
        "id": "the-scribe",
        "name": "The Scribe",
        "role": "Keeper of records · immutable audit trails + evidence packs",
        "scope": "audit",
    },
    {
        "id": "the-tart",
        "name": "The Tart",
        "role": "Sharp data intelligence · real-time payment analytics",
        "scope": "analytics",
    },
]


# ────────────────────────────────────────────────────────────────────────────
# Configuration (env-driven, no defaults that would mask config errors)
# ────────────────────────────────────────────────────────────────────────────

# Canonical KoreNet API. This endpoint owns Foundry/Azure OpenAI fallback logic.
KORENET_API_URL = os.getenv(
    "KORENET_API_URL", "http://korenet-api.default.svc.cluster.local:8080"
)
# Brand for the floating button
PORTAL_BRAND = os.getenv("PORTAL_BRAND", "KoreNet")
# Service identifier so backend can attribute the chat turn
PORTAL_SERVICE = os.getenv("PORTAL_SERVICE", "korenet-portal")

# How long to wait on an upstream chat call before giving up.
CHAT_TIMEOUT = float(os.getenv("AI_CHAT_TIMEOUT", "20"))


def _correlation_id() -> str:
    return request.headers.get("X-Correlation-ID") or str(uuid.uuid4())


def _agent_chat_url() -> str:
    base = KORENET_API_URL.rstrip("/")
    if base.endswith("/api/v1"):
        return f"{base}/agent/chat"
    return f"{base}/api/v1/agent/chat"


def _service_headers(corr: str) -> Dict[str, str]:
    headers = {
        "X-Correlation-ID": corr,
        "X-Source": PORTAL_SERVICE,
        "Content-Type": "application/json",
        "Accept": "application/json",
    }
    incoming_bearer = request.headers.get("Authorization", "").strip()
    cookie_bearer = request.cookies.get("korenet_auth", "").strip()
    configured_bearer = os.getenv("KORENET_BEARER_TOKEN", "").strip()
    if incoming_bearer.startswith("Bearer "):
        headers["Authorization"] = incoming_bearer
    elif cookie_bearer:
        headers["Authorization"] = f"Bearer {cookie_bearer}"
    elif configured_bearer:
        headers["Authorization"] = f"Bearer {configured_bearer}"
    service_key = (
        os.getenv("KORENET_SERVICE_SECRET", "").strip()
        or os.getenv("KORENET_SERVICE_KEY", "").strip()
    )
    if service_key:
        headers["X-KoreNet-Service-Key"] = service_key
    return headers


def _post(url: str, body: Dict[str, Any], corr: str) -> Dict[str, Any]:
    """Single outbound POST. Returns structured `{ok, ...}` envelope."""
    try:
        r = requests.post(
            url,
            json=body,
            headers=_service_headers(corr),
            timeout=CHAT_TIMEOUT,
        )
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
            return {"ok": True, "status": r.status_code, "data": {"text": r.text}}
    except requests.exceptions.RequestException as exc:
        return {"ok": False, "status": 0, "error": "network", "detail": str(exc)[:200]}


# ────────────────────────────────────────────────────────────────────────────
# Routes
# ────────────────────────────────────────────────────────────────────────────


@bp.route("/api/personas", methods=["GET"])
def personas():
    return jsonify({"personas": PERSONAS, "count": len(PERSONAS)})


@bp.route("/api/health", methods=["GET"])
def health():
    corr = _correlation_id()
    res = {
        "ok": True,
        "service": PORTAL_SERVICE,
        "personas_loaded": len(PERSONAS),
        "upstreams": {"korenet_agent_chat": _agent_chat_url()},
        "correlation_id": corr,
    }
    return jsonify(res)


@bp.route("/api/chat", methods=["POST"])
def chat():
    """One chat turn.

    Body: {
      "prompt": str,            # required
      "persona": str?,          # persona id (defaults to "sovereign-cloud")
      "history": [{role,content}],
      "kore_id": str?,          # caller's KoreID if known
      "scope": str?             # e.g. "banking", "payments"
    }
    """
    corr = _correlation_id()
    body = request.get_json(silent=True) or {}
    prompt = (body.get("prompt") or "").strip()
    if not prompt:
        return (
            jsonify({"ok": False, "error": "prompt_required", "correlation_id": corr}),
            400,
        )

    persona_id = body.get("persona") or "sovereign-cloud"
    if persona_id in {"benjii", "general-benjii"}:
        persona_id = "benjii-prime"
    persona = next((p for p in PERSONAS if p["id"] == persona_id), PERSONAS[0])

    forward = {
        "message": prompt,
        "agentId": persona["id"],
        "agentName": persona["name"],
        "model": body.get("model") or "",
        "history": body.get("history", []),
        "correlationId": corr,
    }

    primary = _post(_agent_chat_url(), forward, corr)

    return jsonify(
        {
            "ok": bool(primary.get("ok")),
            "primary": primary,
            "secondary": None,
            "persona": persona,
            "correlation_id": corr,
        }
    )


# ────────────────────────────────────────────────────────────────────────────
# Widget assets
# ────────────────────────────────────────────────────────────────────────────


_WIDGET_CSS = """
.korenet-ai-toggle{position:fixed;right:24px;bottom:24px;width:64px;height:64px;border-radius:50%;
  background:linear-gradient(135deg,#d4af37,#f5d76e);color:#0a0e16;border:none;cursor:pointer;z-index:99998;
  box-shadow:0 12px 36px rgba(0,0,0,.55),0 0 0 2px rgba(212,175,55,.35);display:flex;align-items:center;
  justify-content:center;font-family:-apple-system,BlinkMacSystemFont,"Segoe UI",Roboto,sans-serif;
  font-weight:700;font-size:22px;transition:transform .15s ease}
.korenet-ai-toggle:hover{transform:translateY(-2px) scale(1.04)}
.korenet-ai-panel{position:fixed;right:24px;bottom:104px;width:420px;height:620px;max-height:80vh;
  background:#0d1117;color:#e6edf3;border:1px solid #30363d;border-radius:14px;
  box-shadow:0 24px 60px rgba(0,0,0,.7);display:none;flex-direction:column;overflow:hidden;z-index:99999;
  font-family:-apple-system,BlinkMacSystemFont,"Segoe UI",Roboto,sans-serif}
.korenet-ai-panel.open{display:flex}
.korenet-ai-header{background:linear-gradient(135deg,#161b22,#0d1117);padding:14px 18px;
  border-bottom:1px solid #30363d;display:flex;align-items:center;justify-content:space-between}
.korenet-ai-header h3{font-size:14px;margin:0;color:#d4af37;letter-spacing:1px;font-weight:700}
.korenet-ai-header .sub{font-size:10px;color:#8b949e;margin-top:2px;letter-spacing:.5px}
.korenet-ai-header button{background:transparent;border:none;color:#8b949e;font-size:22px;cursor:pointer;
  padding:0;line-height:1}
.korenet-ai-persona{padding:10px 14px;border-bottom:1px solid #30363d;background:#0a0e16}
.korenet-ai-persona select{width:100%;background:#161b22;color:#e6edf3;border:1px solid #30363d;
  padding:8px 10px;border-radius:6px;font-size:12px;font-family:inherit}
.korenet-ai-persona .role{margin-top:6px;color:#8b949e;font-size:11px;font-style:italic}
.korenet-ai-messages{flex:1;overflow-y:auto;padding:14px;background:#0a0e16}
.korenet-ai-msg{margin-bottom:12px;font-size:13px;line-height:1.5}
.korenet-ai-msg.user{text-align:right}
.korenet-ai-msg.user .body{display:inline-block;background:linear-gradient(135deg,#d4af37,#bf9b30);
  color:#0a0e16;padding:8px 12px;border-radius:14px 14px 4px 14px;max-width:80%;text-align:left;font-weight:500}
.korenet-ai-msg.ai .body{display:inline-block;background:#161b22;color:#e6edf3;padding:8px 12px;
  border-radius:14px 14px 14px 4px;max-width:90%;border:1px solid #30363d}
.korenet-ai-msg.error .body{background:#2a1518;color:#f87171;border:1px solid #6b2329}
.korenet-ai-msg.system .body{background:transparent;color:#8b949e;font-size:11px;font-style:italic;text-align:center;display:block}
.korenet-ai-input{padding:12px 14px;border-top:1px solid #30363d;background:#0d1117;display:flex;gap:8px}
.korenet-ai-input input{flex:1;background:#161b22;color:#e6edf3;border:1px solid #30363d;padding:9px 12px;
  border-radius:6px;font-size:13px;font-family:inherit}
.korenet-ai-input input:focus{outline:none;border-color:#d4af37}
.korenet-ai-input button{background:linear-gradient(135deg,#d4af37,#bf9b30);color:#0a0e16;border:none;
  padding:9px 16px;border-radius:6px;font-weight:600;cursor:pointer;font-size:13px;font-family:inherit}
.korenet-ai-input button:disabled{opacity:.5;cursor:not-allowed}
.korenet-ai-typing{padding:8px 14px;color:#8b949e;font-size:11px;font-style:italic;display:none}
.korenet-ai-typing.show{display:block}
@media (max-width:600px){.korenet-ai-panel{right:8px;left:8px;width:auto;bottom:88px;height:70vh}
  .korenet-ai-toggle{right:14px;bottom:14px}}
"""


def _current_brand_service() -> tuple[str, str]:
    """Resolve the brand + service for the active Flask app.

    Each portal calls :func:`register` with its own brand/service. That
    function stores them on ``app.config`` so that this widget JS endpoint
    can resolve them per-request, even when the same shared blueprint is
    mounted on multiple apps in the same process. Falls back to the
    module-level globals (which are themselves env-driven) when no Flask
    app context is available.
    """
    try:
        cfg = current_app.config
        brand = cfg.get("PORTAL_BRAND") or PORTAL_BRAND
        service = cfg.get("PORTAL_SERVICE") or PORTAL_SERVICE
    except RuntimeError:
        brand, service = PORTAL_BRAND, PORTAL_SERVICE
    return brand, service


def _widget_js() -> str:
    personas_json = json.dumps(PERSONAS)
    brand, service = _current_brand_service()
    # json.dumps gives a safely-escaped JS string literal (handles quotes,
    # backslashes, control chars). Belt-and-braces against env-injected
    # HTML or quote characters.
    brand_js = json.dumps(brand)
    service_js = json.dumps(service)
    return f"""
(function(){{
  if(window.__KORENET_AI_CHAT_LOADED__) return;
  window.__KORENET_AI_CHAT_LOADED__ = true;
  var PERSONAS = {personas_json};
  var BRAND = {brand_js};
  var SERVICE = {service_js};
  function escHtml(s){{
    return String(s).replace(/[&<>"']/g, function(c){{
      return {{'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}}[c];
    }});
  }}
  var BRAND_HTML = escHtml(BRAND);
  var history = [];
  var current = PERSONAS[0];

  function el(tag, cls, txt){{
    var e = document.createElement(tag);
    if(cls) e.className = cls;
    if(txt!=null) e.textContent = txt;
    return e;
  }}

  function addMsg(kind, text){{
    var msgs = document.getElementById('korenet-ai-messages');
    if(!msgs) return;
    var w = el('div', 'korenet-ai-msg ' + kind);
    var b = el('div', 'body', text);
    w.appendChild(b);
    msgs.appendChild(w);
    msgs.scrollTop = msgs.scrollHeight;
  }}

  function setTyping(on){{
    var t = document.getElementById('korenet-ai-typing');
    if(!t) return;
    t.classList.toggle('show', on);
  }}

  function changePersona(id){{
    current = PERSONAS.find(function(p){{ return p.id === id; }}) || PERSONAS[0];
    var roleEl = document.getElementById('korenet-ai-role');
    if(roleEl) roleEl.textContent = current.role;
    addMsg('system', 'Persona: ' + current.name);
  }}

  function send(){{
    var inp = document.getElementById('korenet-ai-input');
    var btn = document.getElementById('korenet-ai-send');
    if(!inp) return;
    var txt = inp.value.trim();
    if(!txt) return;
    inp.value = '';
    btn.disabled = true;
    addMsg('user', txt);
    history.push({{role:'user', content: txt}});
    setTyping(true);

    fetch('/ai-chat/api/chat', {{
      method: 'POST',
      headers: {{ 'Content-Type': 'application/json', 'Accept': 'application/json' }},
      body: JSON.stringify({{
        prompt: txt,
        persona: current.id,
        history: history.slice(-20),
        scope: SERVICE
      }})
    }}).then(function(r){{
        if(r.status === 401) throw new Error('session-expired');
        return r.json();
      }})
      .then(function(j){{
        setTyping(false);
        btn.disabled = false;
        if(!j || !j.ok){{
          addMsg('error', 'AI temporarily unavailable — your menu still works. (' + (j && (j.primary && j.primary.error) || 'no-response') + ')');
          return;
        }}
        var t = '';
        try{{
          var pd = (j.primary && j.primary.data) || (j.secondary && j.secondary.data) || {{}};
          t = pd.reply || pd.text || pd.message || pd.completion || pd.content || JSON.stringify(pd).slice(0,400);
        }}catch(_){{ t = '(unparseable response)'; }}
        addMsg('ai', t);
        history.push({{role:'assistant', content: t}});
      }})
      .catch(function(err){{
        setTyping(false);
        btn.disabled = false;
        if(err && err.message === 'session-expired'){{
          addMsg('error', 'Your session expired. Sign in again, then retry your message.');
        }} else {{
          addMsg('error', 'AI offline (' + (err && err.message || 'network') + '). Menu still works.');
        }}
      }});
  }}

  function build(){{
    var toggle = el('button', 'korenet-ai-toggle', 'AI');
    toggle.title = 'Sovereign AI assistant';
    toggle.setAttribute('aria-label','Open AI assistant');
    document.body.appendChild(toggle);

    var panel = document.createElement('div');
    panel.className = 'korenet-ai-panel';
    panel.id = 'korenet-ai-panel';
    panel.innerHTML = ''
      + '<div class="korenet-ai-header">'
      +   '<div>'
      +     '<h3>' + escHtml(BRAND.toUpperCase()) + ' · SOVEREIGN AI</h3>'
      +     '<div class="sub">' + PERSONAS.length + ' personas · fleet-wide</div>'
      +   '</div>'
      +   '<button id="korenet-ai-close" aria-label="Close">×</button>'
      + '</div>'
      + '<div class="korenet-ai-persona">'
      +   '<select id="korenet-ai-persona-select"></select>'
      +   '<div class="role" id="korenet-ai-role"></div>'
      + '</div>'
      + '<div class="korenet-ai-messages" id="korenet-ai-messages"></div>'
      + '<div class="korenet-ai-typing" id="korenet-ai-typing">…thinking</div>'
      + '<div class="korenet-ai-input">'
      +   '<input id="korenet-ai-input" placeholder="Ask ' + BRAND_HTML + '…" autocomplete="off" />'
      +   '<button id="korenet-ai-send">Send</button>'
      + '</div>';
    document.body.appendChild(panel);

    var sel = document.getElementById('korenet-ai-persona-select');
    PERSONAS.forEach(function(p){{
      var o = document.createElement('option');
      o.value = p.id;
      o.textContent = p.name + ' — ' + (p.scope || 'general');
      sel.appendChild(o);
    }});
    sel.value = current.id;
    document.getElementById('korenet-ai-role').textContent = current.role;
    sel.addEventListener('change', function(){{ changePersona(sel.value); }});

    toggle.addEventListener('click', function(){{
      panel.classList.toggle('open');
    }});
    document.getElementById('korenet-ai-close').addEventListener('click', function(){{
      panel.classList.remove('open');
    }});
    document.getElementById('korenet-ai-send').addEventListener('click', send);
    document.getElementById('korenet-ai-input').addEventListener('keydown', function(e){{
      if(e.key === 'Enter') send();
    }});

    addMsg('system', BRAND + ' AI ready. ' + PERSONAS.length + ' personas + fleet agents available.');
  }}

  if(document.readyState === 'loading'){{
    document.addEventListener('DOMContentLoaded', build);
  }} else {{
    build();
  }}
}})();
"""


@bp.route("/widget.css", methods=["GET"])
def widget_css():
    return Response(_WIDGET_CSS, mimetype="text/css")


@bp.route("/widget.js", methods=["GET"])
def widget_js():
    return Response(_widget_js(), mimetype="application/javascript")


# Inline snippet — what each portal injects right before </body>:
INJECT_SNIPPET = (
    '<link rel="stylesheet" href="/ai-chat/widget.css">'
    '<script src="/ai-chat/widget.js" defer></script>'
)


def register(app, brand: Optional[str] = None, service: Optional[str] = None) -> None:
    """Register the popout on a Flask app.

    Call once during portal startup:

        from ai_chat_popout import register as register_ai_chat
        register_ai_chat(app, brand="Banking", service="banking-portal")

    Brand + service are stored on ``app.config`` (read per-request by the
    widget JS endpoint) and ALSO mutated on the module globals + os.environ
    as a belt-and-braces fallback for code paths that read those.

    Idempotent — calling twice on the same app is safe.
    """
    global PORTAL_BRAND, PORTAL_SERVICE
    if brand:
        os.environ["PORTAL_BRAND"] = brand
        PORTAL_BRAND = brand
        app.config["PORTAL_BRAND"] = brand
    else:
        app.config.setdefault("PORTAL_BRAND", PORTAL_BRAND)
    if service:
        os.environ["PORTAL_SERVICE"] = service
        PORTAL_SERVICE = service
        app.config["PORTAL_SERVICE"] = service
    else:
        app.config.setdefault("PORTAL_SERVICE", PORTAL_SERVICE)
    # Flask refuses to register the same blueprint twice on one app — make
    # this call idempotent so portals that import bp directly AND call
    # register() don't crash on the second call.
    if "ai_chat_popout" not in app.blueprints:
        app.register_blueprint(bp)
    log.info(
        "ai_chat_popout_registered",
        extra={
            "brand": app.config.get("PORTAL_BRAND"),
            "service": app.config.get("PORTAL_SERVICE"),
            "personas": len(PERSONAS),
        },
    )


__all__ = ["bp", "register", "PERSONAS", "INJECT_SNIPPET"]
