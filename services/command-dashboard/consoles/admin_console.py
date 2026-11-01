"""Admin / SuperAdmin console: read-only users, sessions, roles, config posture and feature flags.

Every view is restricted to the ``admin`` / ``superadmin`` portal roles (``portal_admin`` is
granted to any signed-in @korenet.cloud user and is deliberately not enough). Data comes from
the portal session, the ``korenet_auth`` role model, this process's configuration (presence
only, never values) and KoreNet.API (``/api/v1/admin/*``, ``/api/v1/usermanagement/m365/status``
and the FastAPI feature-flag dashboard behind the KoreNet.API gateway). Nothing here changes
roles: a role change is proposed as a Workflow Fabric governed run through the existing
``/api/workflow-fabric/runs`` proxy, and only when an RBAC action is registered there.
"""

from __future__ import annotations

import hashlib
import hmac
import logging
import os
import re
import secrets
import time
import uuid
from typing import Callable, Dict, List, Optional

import requests
from flask import Flask, Response, g, jsonify, request, session
from korenet_api_proxy import _lick_key_bytes, lick_headers
from workflow_fabric import actor_assertion

import korenet_auth

log = logging.getLogger("korenet.admin_console")

NAV = [("Administration", "Admin Console", "/admin-console")]

ADMIN_ROLES = ("admin", "superadmin")
RBAC_ACTION_ENV = "ADMIN_RBAC_CHANGE_ACTION_KEY"
_LICK_KEY_ENVS = (
    "LICK__HmacKey",
    "UNIVERSAL_LICK_HMAC_KEY",
    "KORE_LICK_HMAC_KEY",
    "LICK_HMAC_KEY",
)
_CORRELATION = re.compile(r"^[A-Za-z0-9._:-]{8,128}$")
_ACTION_KEY = re.compile(r"^[a-z0-9][a-z0-9.\-]{2,127}$")

# Read-only KoreNet.API paths this console may call (GET only).
UPSTREAM_PATHS: Dict[str, str] = {
    "users": "/api/v1/admin/users",
    "console-profile": "/api/v1/admin/console",
    "security-rights": "/api/v1/admin/security/rights",
    "m365-status": "/api/v1/usermanagement/m365/status",
    "feature-flags": "/api/v1/feature-flags/dashboard",
}

# Configuration this dashboard depends on, reported as configured/missing only.
CONFIG_POSTURE: List[Dict[str, object]] = [
    {
        "area": "Portal session",
        "any_of": ["AUTH_SESSION_SECRET", "KORENET_SIGNING_KEY", "KORENET_JWT_SECRET"],
    },
    {
        "area": "M365 / Entra sign-in tenant",
        "any_of": [
            "AZURE_TENANT_ID",
            "AzureAd__TenantId",
            "MicrosoftGraph__TenantId",
            "GRAPH_TENANT_ID",
            "M365_TENANT_ID",
        ],
    },
    {
        "area": "M365 / Entra sign-in client",
        "any_of": [
            "AZURE_CLIENT_ID",
            "AzureAd__ClientId",
            "MicrosoftGraph__ClientId",
            "GRAPH_CLIENT_ID",
            "M365_CLIENT_ID",
        ],
    },
    {
        "area": "M365 / Entra sign-in secret",
        "any_of": [
            "AZURE_CLIENT_SECRET",
            "AzureAd__ClientSecret",
            "MicrosoftGraph__ClientSecret",
            "GRAPH_CLIENT_SECRET",
            "M365_CLIENT_SECRET",
        ],
    },
    {"area": "Portal JWT validation", "any_of": ["KORENET_JWT_SECRET"]},
    {"area": "Service-to-service key", "any_of": ["KORENET_SERVICE_SECRET"]},
    {"area": "Superadmin allow-list", "any_of": ["AUTH_SUPERADMIN_EMAILS"]},
    {"area": "KoreNet.API base URL", "any_of": ["KORENET_API_URL"]},
    {"area": "KoreNet.API bearer", "any_of": ["KORENET_BEARER_TOKEN"]},
    {"area": "KoreNet.API LICK key", "any_of": list(_LICK_KEY_ENVS)},
    {"area": "Workflow Fabric URL", "any_of": ["WORKFLOW_FABRIC_URL"]},
    {"area": "Workflow Fabric LICK key", "any_of": ["WORKFLOW_FABRIC_LICK_KEY"]},
    {"area": "RBAC change governed action", "any_of": [RBAC_ACTION_ENV]},
]

# Non-secret mode switches read by app.py at startup.
PROCESS_FLAGS = [
    "BLOCKCHAIN_MODE",
    "OMEGA_ULTRA_MODE",
    "OMEGA_ULTRA_VARIANT",
    "OMEGA_ULTRA_SOVEREIGN_ENABLED",
    "AUTH_ALLOW_ALL_M365_USERS",
    "AUTH_REQUIRE_M365_DOMAIN",
    "KORENET_API_PROXY_DISABLED",
]


def _env(name: str) -> str:
    return os.environ.get(name, "").strip()


def _current_user() -> Optional[dict]:
    return getattr(g, "_auth_user", None) or session.get("user")


def _correlation() -> str:
    value = request.headers.get("X-Correlation-Id", "")
    return value if _CORRELATION.match(value) else str(uuid.uuid4())


def _audit(event: str, user: Optional[dict], correlation: str, **fields) -> None:
    log.info(
        "%s",
        {
            "event": f"admin_console.{event}",
            "actor": (user or {}).get("email") or (user or {}).get("sub"),
            "correlationId": correlation,
            **fields,
        },
    )


def _json(payload: dict, status: int, correlation: str) -> Response:
    resp = jsonify({**payload, "correlationId": correlation})
    resp.status_code = status
    resp.headers["X-Correlation-Id"] = correlation
    resp.headers["Cache-Control"] = "no-store"
    return resp


def _gate():
    """Return (user, correlation, error_response). error_response is None when allowed."""
    correlation = _correlation()
    user = _current_user()
    if not user:
        return None, correlation, _json({"error": "unauthorized"}, 401, correlation)
    roles = set(user.get("roles") or [])
    if not roles.intersection(ADMIN_ROLES):
        _audit("forbidden", user, correlation, path=request.path)
        return (
            user,
            correlation,
            _json(
                {"error": "forbidden", "required_roles": list(ADMIN_ROLES)},
                403,
                correlation,
            ),
        )
    return user, correlation, None


def sign_kore_lick(
    key: bytes,
    method: str,
    path_and_query: str,
    timestamp: str,
    nonce: str,
    body: bytes,
    actor: str,
) -> str:
    """Same canonical form as ``workflow_fabric.sign``, keyed with KoreNet.API LICK key bytes."""
    canonical = "\n".join(
        [
            method.upper(),
            path_and_query,
            timestamp,
            nonce,
            hashlib.sha256(body).hexdigest(),
            actor,
        ]
    )
    return hmac.new(key, canonical.encode(), hashlib.sha256).hexdigest()


def missing_upstream_config() -> List[str]:
    missing = []
    if not _env("KORENET_API_URL"):
        missing.append("KORENET_API_URL")
    if not _env("KORENET_BEARER_TOKEN"):
        missing.append("KORENET_BEARER_TOKEN")
    if _lick_key_bytes() is None:
        missing.append(" or ".join(_LICK_KEY_ENVS))
    return missing


def _api_root() -> str:
    base = _env("KORENET_API_URL").rstrip("/")
    return base[: -len("/api/v1")] if base.endswith("/api/v1") else base


def register(
    app: Flask,
    page: Callable[[str, str, str], str],
    http: Optional[requests.Session] = None,
) -> None:
    client = http or requests.Session()

    @app.route("/admin-console")
    def admin_console_page():  # noqa: ANN202
        user, correlation, denied = _gate()
        if denied is not None:
            body = (
                '<div class="page-header">Admin Console</div>'
                "<p>Sign in with an <code>admin</code> or <code>superadmin</code> role to use this console.</p>"
            )
            return page("Admin Console", "/admin-console", body), denied.status_code
        _audit("page.viewed", user, correlation)
        return page("Admin Console", "/admin-console", _BODY)

    @app.route("/api/admin-console/me")
    def admin_console_me():  # noqa: ANN202
        user, correlation, denied = _gate()
        if denied is not None:
            return denied
        expires = None
        lifetime = app.config.get("PERMANENT_SESSION_LIFETIME")
        if lifetime is not None and getattr(session, "permanent", False):
            expires = (
                f"sliding, {int(lifetime.total_seconds() // 3600)}h after last request"
            )
        return _json(
            {
                "sub": user.get("sub"),
                "name": user.get("name"),
                "email": user.get("email"),
                "authMethod": user.get("auth_method")
                or getattr(g, "_auth_method", None),
                "tenant": user.get("tenant"),
                "roles": sorted(user.get("roles") or []),
                "sessionExpiry": expires,
            },
            200,
            correlation,
        )

    @app.route("/api/admin-console/sessions")
    def admin_console_sessions():  # noqa: ANN202
        _user, correlation, denied = _gate()
        if denied is not None:
            return denied
        return _json(
            {
                "error": "activation_required",
                "detail": "Portal sessions are signed client-side Flask cookies (korenet_auth.register_auth); "
                "there is no server-side session store to enumerate or revoke sessions. "
                "Listing other users' sessions requires a server-side session store on MSSQL/Azure SQL.",
                "dependency": "server-side portal session store (not implemented)",
            },
            503,
            correlation,
        )

    @app.route("/api/admin-console/auth-model")
    def admin_console_auth_model():  # noqa: ANN202
        _user, correlation, denied = _gate()
        if denied is not None:
            return denied
        allow_all = korenet_auth._truthy(_env("AUTH_ALLOW_ALL_M365_USERS") or "true")
        return _json(
            {
                "source": "services/command-dashboard/korenet_auth.py",
                "superadminRoles": list(korenet_auth._SUPERADMIN_ROLES),
                "portalRoles": list(korenet_auth._PORTAL_ROLES),
                "m365UserRoles": list(korenet_auth._M365_USER_ROLES),
                "superadminEmails": sorted(korenet_auth._superadmin_emails_from_env()),
                "allowAllM365Users": allow_all,
                "requiredDomain": (
                    None if allow_all else (_env("AUTH_REQUIRE_M365_DOMAIN") or None)
                ),
                "rules": [
                    "Emails in AUTH_SUPERADMIN_EMAILS / AUTH_SUPERADMIN_EXTRA_EMAILS get admin, superadmin, portal_admin.",
                    "Other M365 sign-ins and @korenet.cloud users get portal_admin only.",
                    "M365 / AAD JWT sign-ins also get m365_user.",
                    "KoreNet JWT sign-ins keep the roles claim as issued.",
                ],
            },
            200,
            correlation,
        )

    @app.route("/api/admin-console/config-posture")
    def admin_console_config_posture():  # noqa: ANN202
        _user, correlation, denied = _gate()
        if denied is not None:
            return denied
        items = []
        for entry in CONFIG_POSTURE:
            names = list(entry["any_of"])  # type: ignore[arg-type]
            present = [n for n in names if _env(n)]
            items.append(
                {
                    "area": entry["area"],
                    "status": "configured" if present else "missing",
                    "configuredBy": present[0] if present else None,
                    "acceptedVariables": names,
                }
            )
        flags = [
            {"name": n, "value": _env(n) or None, "set": bool(_env(n))}
            for n in PROCESS_FLAGS
        ]
        return _json({"items": items, "processFlags": flags}, 200, correlation)

    @app.route("/api/admin-console/rbac-proposal")
    def admin_console_rbac_proposal():  # noqa: ANN202
        _user, correlation, denied = _gate()
        if denied is not None:
            return denied
        key = _env(RBAC_ACTION_ENV)
        if not key:
            return _json(
                {
                    "enabled": False,
                    "actionKey": None,
                    "reason": f"No RBAC change action is registered in Workflow Fabric (built-ins: "
                    f"ops.service.probe, ops.notice.publish, governance.attestation.record). "
                    f"Adding one is an AI-governance change that needs owner approval; once it exists, "
                    f"set {RBAC_ACTION_ENV} to its key.",
                },
                200,
                correlation,
            )
        if not _ACTION_KEY.match(key):
            return _json(
                {
                    "enabled": False,
                    "actionKey": None,
                    "reason": f"{RBAC_ACTION_ENV} is not a valid Workflow Fabric action key.",
                },
                200,
                correlation,
            )
        return _json(
            {
                "enabled": True,
                "actionKey": key,
                "reason": "Proposals start a governed run; the fabric enforces approvals before any change.",
            },
            200,
            correlation,
        )

    @app.route("/api/admin-console/upstream/<path:name>")
    def admin_console_upstream(name: str):  # noqa: ANN202
        user, correlation, denied = _gate()
        if denied is not None:
            return denied
        path = UPSTREAM_PATHS.get(name)
        if path is None:
            return _json({"error": "not_found"}, 404, correlation)
        missing = missing_upstream_config()
        if missing:
            _audit("upstream.activation_required", user, correlation, upstream=name)
            return _json(
                {
                    "error": "activation_required",
                    "detail": "KoreNet.API is not configured for the admin console: set "
                    + ", ".join(missing),
                    "missing": missing,
                },
                503,
                correlation,
            )
        key = _lick_key_bytes() or b""
        ts = str(int(time.time()))
        nonce = secrets.token_hex(16)
        actor = actor_assertion(user)
        headers = {
            "Accept": "application/json",
            "Authorization": f"Bearer {_env('KORENET_BEARER_TOKEN')}",
            "X-Correlation-Id": correlation,
            "X-Kore-LICK-Signature": sign_kore_lick(
                key, "GET", path, ts, nonce, b"", actor
            ),
            "X-Kore-LICK-Timestamp": ts,
            "X-Kore-LICK-Nonce": nonce,
            "X-Kore-Actor": actor,
            "x-lick-nonce": nonce,
        }
        headers.update(lick_headers(None))
        try:
            upstream = client.request(
                "GET", _api_root() + path, headers=headers, timeout=15
            )
        except requests.RequestException as exc:
            _audit(
                "upstream.unreachable",
                user,
                correlation,
                upstream=name,
                error=type(exc).__name__,
            )
            return _json(
                {"error": "upstream_unreachable", "upstream": "KoreNet.API"},
                502,
                correlation,
            )
        _audit(
            "upstream.called",
            user,
            correlation,
            upstream=name,
            status=upstream.status_code,
        )
        resp = Response(
            upstream.content, status=upstream.status_code, mimetype="application/json"
        )
        resp.headers["X-Correlation-Id"] = correlation
        resp.headers["Cache-Control"] = "no-store"
        return resp


_BODY = r"""
<style>
.ac-grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(220px,1fr));gap:12px;margin-bottom:14px}
.ac-card{background:rgba(255,255,255,.04);border:1px solid rgba(255,255,255,.1);border-radius:8px;padding:12px}
.ac-sec{margin:22px 0 8px;font-weight:600}
.ac-t{width:100%;border-collapse:collapse;font-size:13px}
.ac-t th,.ac-t td{border-bottom:1px solid rgba(255,255,255,.08);padding:6px;text-align:left;vertical-align:top}
.ac-ok{color:#3fb950}.ac-err{color:#f85149}.ac-muted{color:#8b949e}
.ac-btn{padding:6px 12px;border-radius:6px;border:1px solid #30363d;background:#21262d;color:#e6edf3;cursor:pointer}
.ac-btn[disabled]{opacity:.5;cursor:not-allowed}
.ac-form input,.ac-form select,.ac-form textarea{width:100%;margin:4px 0 10px;padding:6px;background:#0d1117;color:#e6edf3;border:1px solid #30363d;border-radius:6px}
</style>
<div class="page-header">Admin Console <span class="ac-muted">read-only</span></div>
<div id="ac-banner"></div>
<div class="ac-sec">Your session</div><div id="ac-me" class="ac-grid"></div>
<div class="ac-sec">Portal sessions</div><div id="ac-sessions"></div>
<div class="ac-sec">Portal users (KoreNet.API /api/v1/admin/users)</div>
<table class="ac-t"><thead><tr><th>Username</th><th>Email</th><th>Role / permissions</th><th>Status</th><th>MFA</th><th>Last login</th></tr></thead><tbody id="ac-users"></tbody></table>
<div class="ac-sec">Portal role model (korenet_auth)</div><div id="ac-model"></div>
<div class="ac-sec">API roles and permissions (KoreNet.API /api/v1/admin/security/rights)</div>
<table class="ac-t"><thead><tr><th>Role</th><th>Description</th><th>Permissions</th></tr></thead><tbody id="ac-roles"></tbody></table>
<div class="ac-sec">Service configuration posture (this dashboard; presence only)</div>
<table class="ac-t"><thead><tr><th>Area</th><th>Status</th><th>Set by</th><th>Accepted variables</th></tr></thead><tbody id="ac-config"></tbody></table>
<div class="ac-sec">KoreNet.API posture</div><div id="ac-api" class="ac-grid"></div>
<div class="ac-sec">Feature flags</div><div id="ac-flags"></div>
<div class="ac-sec">Propose role change (Workflow Fabric governed run)</div>
<div class="ac-card ac-form">
<div id="ac-rbac-reason" class="ac-muted"></div>
<label>Subject (user email or id)</label><input id="ac-rbac-subject" maxlength="256">
<label>Change</label><select id="ac-rbac-op"><option value="grant">grant</option><option value="revoke">revoke</option></select>
<label>Role</label><input id="ac-rbac-role" maxlength="64">
<label>Justification</label><textarea id="ac-rbac-why" maxlength="2000"></textarea>
<button id="ac-rbac-submit" class="ac-btn" disabled>Submit for approval</button> <span id="ac-rbac-msg"></span>
</div>
<script>
(function(){
const esc=s=>String(s??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const uid=()=>crypto.randomUUID();
const $=id=>document.getElementById(id);
async function call(url,opts={}){
  const h={'X-Correlation-Id':uid()};
  if(opts.body!==undefined){h['Content-Type']='application/json';}
  if(opts.idem){h['Idempotency-Key']=opts.idem;}
  const r=await fetch(url,{method:opts.body!==undefined?'POST':'GET',headers:h,body:opts.body!==undefined?JSON.stringify(opts.body):undefined,credentials:'same-origin'});
  let j=null;try{j=await r.json();}catch(e){}
  if(!r.ok){const e=new Error((j&&(j.detail||j.error))||('HTTP '+r.status));e.status=r.status;e.body=j;throw e;}
  return j;
}
const fail=e=>'<div class="ac-card ac-err">'+esc(e.status===503?'activation_required: ':'')+esc(e.message)+'</div>';
const kv=(k,v)=>'<div class="ac-card">'+esc(k)+'<div><b>'+esc(Array.isArray(v)?v.join(', '):(v===null||v===undefined?'—':v))+'</b></div></div>';
async function section(fn,target,isRow,cols){try{await fn();}catch(e){$(target).innerHTML=isRow?'<tr><td colspan="'+cols+'">'+fail(e)+'</td></tr>':fail(e);}}
const loads=[
  ()=>section(async()=>{const m=await call('/api/admin-console/me');$('ac-me').innerHTML=kv('Name',m.name)+kv('Email',m.email)+kv('Auth method',m.authMethod)+kv('Tenant',m.tenant)+kv('Roles',m.roles)+kv('Session expiry',m.sessionExpiry);},'ac-me'),
  ()=>section(async()=>{await call('/api/admin-console/sessions');},'ac-sessions'),
  ()=>section(async()=>{const u=(await call('/api/admin-console/upstream/users')).users||[];
    $('ac-users').innerHTML=u.length?u.map(x=>'<tr><td>'+esc(x.username)+'</td><td>'+esc(x.email)+'</td><td>'+esc(x.role)+'<br><small class="ac-muted">'+esc((x.permissions||[]).join(', '))+'</small></td><td>'+esc(x.status)+'</td><td>'+(x.mfaEnabled?'yes':'no')+'</td><td>'+esc(x.lastLogin)+'</td></tr>').join(''):'<tr><td colspan="6" class="ac-muted">KoreNet.API returned no users (it also returns an empty list when its database is unreachable).</td></tr>';},'ac-users',true,6),
  ()=>section(async()=>{const m=await call('/api/admin-console/auth-model');
    $('ac-model').innerHTML='<div class="ac-grid">'+kv('Superadmin roles',m.superadminRoles)+kv('Portal roles',m.portalRoles)+kv('M365 user roles',m.m365UserRoles)+kv('Superadmin emails',m.superadminEmails.length?m.superadminEmails:['none configured'])+kv('All M365 users allowed',String(m.allowAllM365Users))+kv('Required domain',m.requiredDomain)+'</div><ul>'+m.rules.map(r=>'<li>'+esc(r)+'</li>').join('')+'</ul>';},'ac-model'),
  ()=>section(async()=>{const s=await call('/api/admin-console/upstream/security-rights');const rs=s.roles||[];
    $('ac-roles').innerHTML=rs.length?rs.map(r=>'<tr><td><code>'+esc(r.id)+'</code><br>'+esc(r.name)+'</td><td>'+esc(r.description)+'</td><td>'+esc((r.permissions||[]).join(', '))+'</td></tr>').join(''):'<tr><td colspan="3" class="ac-muted">No roles returned.</td></tr>';},'ac-roles',true,3),
  ()=>section(async()=>{const c=await call('/api/admin-console/config-posture');
    $('ac-config').innerHTML=c.items.map(i=>'<tr><td>'+esc(i.area)+'</td><td class="'+(i.status==='configured'?'ac-ok':'ac-err')+'">'+esc(i.status)+'</td><td><code>'+esc(i.configuredBy)+'</code></td><td><small>'+esc(i.acceptedVariables.join(', '))+'</small></td></tr>').join('');
    $('ac-flags').innerHTML='<div class="ac-grid">'+c.processFlags.map(f=>kv(f.name,f.set?f.value:'unset')).join('')+'</div><div id="ac-flags-api"></div>';
    await section(async()=>{const d=await call('/api/admin-console/upstream/feature-flags');$('ac-flags-api').innerHTML='<div class="ac-grid">'+kv('Tenant flags (total)',d.total_flags)+kv('Enabled',d.enabled)+kv('Rollout',d.rollout)+kv('Evaluations',d.total_evaluations)+kv('Initialized',d.initialized_at)+'</div>';},'ac-flags-api');},'ac-config',true,4),
  ()=>section(async()=>{const p=await call('/api/admin-console/upstream/console-profile');let m={};try{m=await call('/api/admin-console/upstream/m365-status');}catch(e){m={configured:'error: '+e.message};}
    $('ac-api').innerHTML=kv('Console tier',p.consoleTier)+kv('Zero trust enforced',String(p.zeroTrustEnforced))+kv('M365 certification',String(p.m365CertificationEnabled))+kv('Auth layers',p.authLayers)+kv('Graph configured',String(m.configured))+kv('Graph tenant',m.tenantId);},'ac-api'),
];
let rbacKey=null,pendingIdem=null;
async function loadRbac(){
  const cfg=await call('/api/admin-console/rbac-proposal');const btn=$('ac-rbac-submit');
  if(!cfg.enabled){$('ac-rbac-reason').textContent='Disabled: '+cfg.reason;btn.disabled=true;return;}
  let a=null;
  try{a=(await call('/api/workflow-fabric/actions')).find(x=>x.key===cfg.actionKey);}catch(e){$('ac-rbac-reason').textContent='Disabled: Workflow Fabric unavailable ('+e.message+').';btn.disabled=true;return;}
  const d=(a&&a.descriptor)||{};
  if(!a||!a.enabled||!a.registered){$('ac-rbac-reason').textContent='Disabled: action '+cfg.actionKey+' is not registered and enabled in Workflow Fabric.';btn.disabled=true;return;}
  if(!(d.requiredApprovals>=1)){$('ac-rbac-reason').textContent='Disabled: action '+cfg.actionKey+' requires no approval; RBAC proposals must be approval-gated.';btn.disabled=true;return;}
  rbacKey=cfg.actionKey;$('ac-rbac-reason').textContent='Submits '+rbacKey+' as a governed run ('+d.requiredApprovals+' approval(s) required). Nothing changes until it is approved.';btn.disabled=false;
}
$('ac-rbac-submit').addEventListener('click',async()=>{
  const msg=$('ac-rbac-msg');
  try{
    if(!rbacKey){throw new Error('No governed RBAC action available.');}
    const params={subject:$('ac-rbac-subject').value.trim(),operation:$('ac-rbac-op').value,role:$('ac-rbac-role').value.trim()};
    if(!params.subject||!params.role){throw new Error('Subject and role are required.');}
    pendingIdem=pendingIdem||uid();
    const r=await call('/api/workflow-fabric/runs',{body:{actionKey:rbacKey,parameters:params,reason:$('ac-rbac-why').value||null},idem:pendingIdem});
    pendingIdem=null;
    msg.innerHTML='<span class="ac-ok">Run '+esc(r.id)+' · '+esc(r.status)+' (track it in Workflow Fabric)</span>';
  }catch(e){msg.innerHTML='<span class="ac-err">'+esc(e.message)+'</span>';}
});
['ac-rbac-subject','ac-rbac-op','ac-rbac-role','ac-rbac-why'].forEach(id=>$(id).addEventListener('input',()=>{pendingIdem=null;}));
loads.forEach(f=>f());
loadRbac().catch(e=>{$('ac-rbac-reason').textContent='Disabled: '+e.message;});
})();
</script>
"""
