"""Cards, vaults, crypto and capital-markets desks (OMEGA777 section 11, workstreams 14-16).

Read-only. The browser calls ``/api/assets-desks/<source>/<path>``; this proxy requires a
portal session with an admin role, allow-lists GET paths per upstream, LICK-signs each
call (same canonical form as ``workflow_fabric.sign``) and tags it with X-Correlation-Id.
No route here moves money, writes vault state, signs transfers or changes card state.
"""

from __future__ import annotations

import logging
import os
import re
import secrets
import time
import uuid
from typing import Callable, Dict, List, Optional, Pattern, Tuple

import requests
from flask import Flask, Response, g, jsonify, request, session
from workflow_fabric import actor_assertion, sign

NAV = [("Operations", "Assets Desks", "/assets-desks")]

LOGGER = logging.getLogger("korenet.command_dashboard.assets_desks")
READ_ROLES = frozenset({"admin", "superadmin", "portal_admin"})
LICK_KEY_ENV = "ASSETS_DESKS_LICK_KEY"
_CORRELATION = re.compile(r"^[A-Za-z0-9._:-]{8,128}$")
_ID = r"[A-Za-z0-9._:\-]{1,128}"


class Source:
    def __init__(
        self,
        key: str,
        label: str,
        url_env: str,
        paths: List[Tuple[str, Optional[str]]],
        query: Dict[str, Pattern[str]],
    ) -> None:
        self.key = key
        self.label = label
        self.url_env = url_env
        # (path regex, extra env var the path needs, e.g. a bearer token)
        self.paths = [(re.compile(f"^(?:{p})$"), need) for p, need in paths]
        self.query = query

    def base(self) -> str:
        raw = os.getenv(self.url_env, "").strip().rstrip("/")
        if raw.endswith("/api/v1"):
            raw = raw[: -len("/api/v1")]
        return raw

    def match(self, sub: str) -> Tuple[bool, Optional[str]]:
        for rx, need in self.paths:
            if rx.match(sub):
                return True, need
        return False, None


_INT = re.compile(r"^[0-9]{1,4}$")
_TEXT = re.compile(r"^[A-Za-z0-9 ._@\-]{1,64}$")

SOURCES: Dict[str, Source] = {
    s.key: s
    for s in (
        Source(
            "cardportal",
            "CardManagementPortal.Module",
            "CARDPORTAL_URL",
            [
                (r"health/ready|health/(omniversal|dlt|payments)", None),
                (
                    r"api/ecosystem-control/(overview|gaps|project-inventory)",
                    "KORENET_BEARER_TOKEN",
                ),
            ],
            {"probe": re.compile(r"^(true|false)$")},
        ),
        Source(
            "korenet_api",
            "KoreNet.API",
            "KORENET_API_URL",
            [
                (r"api/v1/vaults", None),
                (r"api/v1/vault-ecosystem/readiness", None),
                (r"api/korechain/(metrics|readiness)", None),
                (r"api/korechain/audit/events", None),
                (r"api/v1/treasury/crypto/readiness", None),
            ],
            {
                "page": _INT,
                "pageSize": _INT,
                "limit": _INT,
                "currency": re.compile(r"^[A-Za-z]{3,5}$"),
                "owner": _TEXT,
            },
        ),
        Source(
            "korebridge",
            "KoreBridge.Module",
            "KOREBRIDGE_URL",
            [(r"health/ready|api/v1/sovereign-stack/status", None)],
            {},
        ),
        Source(
            "korechain_settlement",
            "services/korechain-settlement",
            "KORECHAIN_SETTLEMENT_URL",
            [(rf"readyz|api/v1/assets/{_ID}|api/v1/swaps/{_ID}", None)],
            {},
        ),
        Source(
            "korecustody",
            "services/korecustody",
            "KORECUSTODY_URL",
            [(rf"readyz|api/v1/(accounts|assets|instructions)/{_ID}", None)],
            {},
        ),
        Source(
            "tier_one",
            "services/tier-one-trading",
            "TIER_ONE_TRADING_URL",
            [
                (r"readyz|api/panels", None),
                (r"api/workspace/position-notes", "KORENET_SERVICE_SECRET"),
            ],
            {},
        ),
    )
}

# Operator actions that would change state. None has a governed Workflow Fabric action
# (registered actions: ops.service.probe, ops.notice.publish, governance.attestation.record),
# so the console shows them disabled with the reason instead of executing them.
DISABLED_ACTIONS = [
    {
        "label": "Freeze / unfreeze card",
        "reason": "No governed Workflow Fabric action for card state; korecard-issuing commands are not exposed here.",
    },
    {
        "label": "Vault transfer / ledger deposit",
        "reason": "Vault writes are gated financial execution (AGENTS.md); not available from the portal.",
    },
    {
        "label": "Bridge transfer / rebalance",
        "reason": "Money movement; KoreBridge POST routes are not proxied.",
    },
    {
        "label": "Sign blockchain transaction",
        "reason": "Blockchain transfer signing is prohibited for portal consoles.",
    },
    {
        "label": "Custody settlement instruction",
        "reason": "Settlement is gated (korecustody RB-CUSTODY runbooks); no governed portal action.",
    },
]


def _current_user() -> Optional[dict]:
    return getattr(g, "_auth_user", None) or session.get("user")


def _activation(detail: str, missing: List[str]):
    return (
        jsonify({"error": "activation_required", "detail": detail, "missing": missing}),
        503,
    )


def _source_status() -> List[dict]:
    rows = []
    for s in SOURCES.values():
        needs = sorted({need for _, need in s.paths if need})
        missing = [s.url_env] if not s.base() else []
        if not os.getenv(LICK_KEY_ENV, "").strip():
            missing.append(LICK_KEY_ENV)
        rows.append(
            {
                "key": s.key,
                "label": s.label,
                "urlEnv": s.url_env,
                "configured": not missing,
                "missing": missing,
                "optionalForSomePaths": [
                    n for n in needs if not os.getenv(n, "").strip()
                ],
            }
        )
    return rows


def register(
    app: Flask,
    page: Callable[[str, str, str], str],
    http: Optional[requests.Session] = None,
) -> None:
    client = http or requests.Session()

    def _authorize():
        user = _current_user()
        if not user:
            return None, (jsonify({"error": "unauthorized"}), 401)
        if not (user.get("email") or user.get("sub")):
            return None, (
                jsonify({"error": "unauthorized", "detail": "session has no subject"}),
                401,
            )
        if not set(user.get("roles") or []) & READ_ROLES:
            return None, (
                jsonify({"error": "forbidden", "required_roles": sorted(READ_ROLES)}),
                403,
            )
        return user, None

    @app.route("/assets-desks")
    def assets_desks_page():  # noqa: ANN202
        return page("Assets Desks", "/assets-desks", _BODY)

    @app.route("/api/assets-desks/sources")
    def assets_desks_sources():  # noqa: ANN202
        _, err = _authorize()
        if err:
            return err
        return jsonify(
            {
                "sources": _source_status(),
                "disabledActions": DISABLED_ACTIONS,
                "executionMode": "read-only",
            }
        )

    @app.route("/api/assets-desks/<source>/<path:sub>", methods=["GET"])
    def assets_desks_proxy(source: str, sub: str):  # noqa: ANN202
        user, err = _authorize()
        if err:
            return err
        src = SOURCES.get(source)
        if src is None:
            return jsonify({"error": "not_found"}), 404
        allowed, need = src.match(sub)
        if not allowed:
            return jsonify({"error": "not_found"}), 404
        params = []
        for name, value in request.args.items(multi=True):
            rx = src.query.get(name)
            if rx is None or not rx.match(value):
                return jsonify({"error": "bad_query", "parameter": name}), 400
            params.append((name, value))

        base = src.base()
        key = os.getenv(LICK_KEY_ENV, "").strip()
        missing = [n for n, v in ((src.url_env, base), (LICK_KEY_ENV, key)) if not v]
        if need and not os.getenv(need, "").strip():
            missing.append(need)
        if missing:
            return _activation(
                f"{src.label}: set {', '.join(missing)} (Key Vault / Workload Identity reference)",
                missing,
            )

        correlation = request.headers.get("X-Correlation-Id", "")
        if not _CORRELATION.match(correlation):
            correlation = str(uuid.uuid4())
        query = "&".join(f"{n}={requests.utils.quote(v)}" for n, v in params)
        path = f"/{sub}" + (f"?{query}" if query else "")
        ts = str(int(time.time()))
        nonce = secrets.token_hex(16)
        actor = actor_assertion(user)
        headers = {
            "Accept": "application/json",
            "X-Kore-LICK-Signature": sign(key, "GET", path, ts, nonce, b"", actor),
            "X-Kore-LICK-Timestamp": ts,
            "X-Kore-LICK-Nonce": nonce,
            "X-Kore-Actor": actor,
            "X-Correlation-Id": correlation,
        }
        if need == "KORENET_BEARER_TOKEN":
            headers["Authorization"] = f"Bearer {os.environ[need].strip()}"
        elif need == "KORENET_SERVICE_SECRET":
            headers["X-KoreNet-Service-Key"] = os.environ[need].strip()
        try:
            upstream = client.request("GET", base + path, headers=headers, timeout=10)
        except requests.RequestException as exc:
            LOGGER.warning(
                "assets_desks upstream unreachable source=%s correlationId=%s error=%s",
                source,
                correlation,
                type(exc).__name__,
            )
            return (
                jsonify(
                    {
                        "error": "upstream_unreachable",
                        "source": src.label,
                        "correlationId": correlation,
                    }
                ),
                502,
            )
        LOGGER.info(
            "assets_desks read source=%s path=%s status=%s correlationId=%s",
            source,
            sub,
            upstream.status_code,
            correlation,
        )
        resp = Response(
            upstream.content, status=upstream.status_code, mimetype="application/json"
        )
        resp.headers["X-Correlation-Id"] = correlation
        return resp


_BODY = r"""
<style>
.ad-grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(220px,1fr));gap:12px;margin-bottom:16px}
.ad-card{background:rgba(255,255,255,.04);border:1px solid rgba(255,255,255,.1);border-radius:8px;padding:12px;overflow-wrap:anywhere}
.ad-sec{margin:22px 0 8px;font-weight:600}
.ad-t{width:100%;border-collapse:collapse;font-size:13px}
.ad-t th,.ad-t td{border-bottom:1px solid rgba(255,255,255,.08);padding:6px 8px;text-align:left;vertical-align:top}
.ad-err{color:#ff8080}.ad-ok{color:#7fd98a}.ad-muted{opacity:.7;font-size:12px}
.ad-card pre{white-space:pre-wrap;font-size:11px;max-height:260px;overflow:auto;margin:6px 0 0}
.ad-btn{padding:4px 10px;border-radius:4px;border:1px solid #4a90d9;background:transparent;color:inherit;cursor:pointer}
.ad-btn[disabled]{opacity:.45;cursor:not-allowed}
.ad-in{padding:5px;background:rgba(0,0,0,.25);color:inherit;border:1px solid rgba(255,255,255,.15);border-radius:4px}
</style>
<div class="ad-card ad-muted">Read-only. Balances below are as recorded by the source system; they are not bank confirmations or settlement finality. Every read is LICK-signed and correlation-tagged.</div>
<div id="ad-banner"></div>

<div class="ad-sec">Activation dependencies</div>
<div class="ad-grid" id="ad-sources"></div>

<div class="ad-sec">Cards &mdash; CardManagementPortal.Module</div>
<div class="ad-grid" id="ad-cards"></div>

<div class="ad-sec">Vault state &mdash; KoreNet.API /api/v1/vaults</div>
<div class="ad-card"><input class="ad-in" id="ad-vccy" placeholder="Currency (e.g. ZAR)"> <input class="ad-in" id="ad-vowner" placeholder="Owner contains"> <button class="ad-btn" id="ad-vload">Load</button> <span id="ad-vmsg"></span></div>
<table class="ad-t"><thead><tr><th>Vault</th><th>Name</th><th>Owner</th><th>Recorded balance</th><th>Cards</th><th>Wallets</th><th>Created</th></tr></thead><tbody id="ad-vaults"></tbody></table>
<div id="ad-vshadow" class="ad-muted"></div>

<div class="ad-sec">Crypto, bridge &amp; chain-index health</div>
<div class="ad-grid" id="ad-chain"></div>

<div class="ad-sec">Capital markets &mdash; custody &amp; trading</div>
<div class="ad-grid" id="ad-cm"></div>
<div class="ad-card"><input class="ad-in" id="ad-cacct" placeholder="Custody account id"> <button class="ad-btn" id="ad-cload">Look up holdings</button><div id="ad-cout"></div></div>

<div class="ad-sec">Operator actions</div>
<table class="ad-t"><thead><tr><th>Action</th><th>Status</th></tr></thead><tbody id="ad-actions"></tbody></table>

<script>
(function(){
const API='/api/assets-desks/';
const esc=s=>String(s??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
async function call(path){
  const r=await fetch(API+path,{headers:{'X-Correlation-Id':crypto.randomUUID()},credentials:'same-origin'});
  let j=null;try{j=await r.json();}catch(e){}
  if(!r.ok){const e=new Error((j&&(j.detail||j.error))||('HTTP '+r.status));e.status=r.status;e.body=j;throw e;}
  return j;
}
function tile(title,state,body){return '<div class="ad-card"><b>'+esc(title)+'</b><div class="'+(state==='ok'?'ad-ok':'ad-err')+'">'+esc(state==='ok'?'reachable':state)+'</div>'+(body||'')+'</div>';}
async function panel(el,title,path){
  const box=document.getElementById(el);
  const id='ad-'+Math.random().toString(36).slice(2);
  box.insertAdjacentHTML('beforeend','<div id="'+id+'">'+tile(title,'loading')+'</div>');
  let html;
  try{const j=await call(path);html=tile(title,'ok',koreRender(j)+'<details class="kr-raw"><summary>raw payload</summary><pre>'+esc(JSON.stringify(j,null,2))+'</pre></details>');}
  catch(e){html=tile(title,(e.status===503&&e.body&&e.body.error==='activation_required')?'activation_required':(e.status===502?'unreachable':'HTTP '+(e.status||'?')),'<div class="ad-muted">'+esc(e.message)+'</div>');}
  document.getElementById(id).outerHTML=html;
}
async function loadSources(){
  const s=await call('sources');
  document.getElementById('ad-sources').innerHTML=s.sources.map(x=>tile(x.label,x.configured?'ok':'activation_required',
    '<div class="ad-muted">'+(x.configured?'configured via '+esc(x.urlEnv):'missing: '+esc(x.missing.join(', ')))+
    (x.optionalForSomePaths.length?'<br>some views also need: '+esc(x.optionalForSomePaths.join(', ')):'')+'</div>')).join('');
  document.getElementById('ad-actions').innerHTML=s.disabledActions.map(a=>'<tr><td><button class="ad-btn" disabled>'+esc(a.label)+'</button></td><td class="ad-muted">Disabled: '+esc(a.reason)+'</td></tr>').join('');
}
async function loadVaults(){
  const q=new URLSearchParams({page:'1',pageSize:'100'});
  const c=document.getElementById('ad-vccy').value.trim(),o=document.getElementById('ad-vowner').value.trim();
  if(c)q.set('currency',c);if(o)q.set('owner',o);
  const msg=document.getElementById('ad-vmsg'),tb=document.getElementById('ad-vaults');
  try{
    const j=await call('korenet_api/api/v1/vaults?'+q.toString());
    const vs=j.vaults||j.Vaults||[];
    msg.innerHTML='<span class="ad-ok">'+esc(j.totalCount??vs.length)+' vault(s)</span>';
    tb.innerHTML=vs.length?vs.map(v=>'<tr><td><code>'+esc(v.vaultId)+'</code></td><td>'+esc(v.vaultName)+'</td><td>'+esc(v.owner)+'</td><td>'+esc(v.balance)+' '+esc(v.currency)+'</td><td>'+esc((v.issuedCards||[]).length)+'</td><td>'+esc((v.pairedWallets||[]).length)+'</td><td>'+esc(v.createdAt)+'</td></tr>').join(''):'<tr><td colspan="7">No vaults returned.</td></tr>';
    document.getElementById('ad-vshadow').textContent=j.omegaFinalShadow?('OmegaFinal shadow: '+JSON.stringify(j.omegaFinalShadow)):'';
  }catch(e){msg.innerHTML='<span class="ad-err">'+esc(e.message)+'</span>';tb.innerHTML='';}
}
async function lookupCustody(){
  const id=document.getElementById('ad-cacct').value.trim(),out=document.getElementById('ad-cout');
  if(!/^[A-Za-z0-9._:\-]{1,128}$/.test(id)){out.innerHTML='<span class="ad-err">Enter a valid account id.</span>';return;}
  try{const j=await call('korecustody/api/v1/accounts/'+encodeURIComponent(id));out.innerHTML=koreRender(j)+'<details class="kr-raw"><summary>raw payload</summary><pre>'+esc(JSON.stringify(j,null,2))+'</pre></details>';}
  catch(e){out.innerHTML='<span class="ad-err">'+esc(e.message)+'</span>';}
}
document.getElementById('ad-vload').addEventListener('click',loadVaults);
document.getElementById('ad-cload').addEventListener('click',lookupCustody);
(async()=>{
  try{await loadSources();}catch(e){document.getElementById('ad-banner').innerHTML='<div class="ad-card ad-err">'+esc(e.message)+'</div>';return;}
  panel('ad-cards','Card portal readiness','cardportal/health/ready');
  panel('ad-cards','Card payments surface','cardportal/health/payments');
  panel('ad-cards','Card ecosystem overview','cardportal/api/ecosystem-control/overview');
  panel('ad-cards','KCM project inventory','cardportal/api/ecosystem-control/project-inventory');
  loadVaults();
  panel('ad-chain','Vault ecosystem readiness','korenet_api/api/v1/vault-ecosystem/readiness');
  panel('ad-chain','KoreChain metrics','korenet_api/api/korechain/metrics');
  panel('ad-chain','KoreChain audit events','korenet_api/api/korechain/audit/events?limit=20');
  panel('ad-chain','Treasury crypto readiness','korenet_api/api/v1/treasury/crypto/readiness');
  panel('ad-chain','DLT surface (ULL/UAL/KoreLedger/KoreChain)','cardportal/health/dlt');
  panel('ad-chain','KoreBridge sovereign stack','korebridge/api/v1/sovereign-stack/status');
  panel('ad-chain','KoreChain settlement','korechain_settlement/readyz');
  panel('ad-cm','KoreCustody','korecustody/readyz');
  panel('ad-cm','Tier One Trading readiness','tier_one/readyz');
  panel('ad-cm','Tier One panels','tier_one/api/panels');
  panel('ad-cm','Position notes (operator workspace, not booked positions)','tier_one/api/workspace/position-notes');
})();
})();
</script>
"""
