"""KoreNet Wise Portal — omega-777 site shell (wise.korenet.cloud).

Implements the siteUpdates contract from the wise-omega-777 production
release package:

  * Simple mode: SEND / TRACK / FIX / MORE
  * Admin mode: full sidebar — send, sendControls, paymentRails,
    currencies, funding, repair, monitor, certification
  * Responsive posture:
        desktop — persistent Simple/Admin shell with full Admin sidebar
        tablet  — collapsible Admin navigation
        mobile  — drawer navigation with ADMIN / DIAGNOSE / SIMPLE actions

Everything here is a *surface*: navigation, configuration display, and
validation wiring. Nothing in this module executes payments, moves funds,
or mutates provider state — governed actions link out to the platform's
approved automation paths. Locked controls (e.g. Evidence Capture LOCKED)
render as locked, never as silent bypasses.

Register once, right after ``app = Flask(__name__)``:

    from omega777_site import register_omega777_site
    register_omega777_site(app)

provides:
  * GET  /api/wise/portal/site-config    — full site contract JSON
  * GET  /api/wise/portal/repair/spec    — repair engine taxonomy (AR-1..4)
  * render_shell(info, api_base)         — HTML for the "/" route
"""

from __future__ import annotations

import uuid
from typing import Any, Dict, Optional

from flask import Flask, jsonify, request  # type: ignore

SITE_VERSION = "7.7.7"
RELEASE_ID = "wise-omega-777-prod"

# ── Site contract (mirrors the omega-777 release package siteUpdates) ───────

SIMPLE_MODE = ["SEND", "TRACK", "FIX", "MORE"]

ADMIN_MODE: Dict[str, Any] = {
    "send": [
        "New Transfer",
        "Beneficiaries",
        "Quote / FX",
        "Review & Send",
        "Track / Receipts",
    ],
    "sendControls": [
        "Auto Validate",
        "Beneficiary Validate",
        "Live Quote",
        "Auto Route",
        "Reserve Funds",
        "Escrow When Required",
        "Auto Reconcile",
        "Evidence Capture LOCKED",
    ],
    "paymentRails": [
        "Wise",
        "ISO 20022",
        "SWIFT / CBPR+",
        "ACH",
        "Fedwire",
        "EFT",
        "RTGS",
        "USETTLE",
        "DLT Bridge",
        "Book Transfer",
    ],
    "currencies": ["All", "Transfer", "Balance", "Send", "Receive", "Hold"],
    "funding": [
        "Balances / Accounts",
        "Funding Sources",
        "Royal Vaults",
        "Escrow",
        "Reservations",
    ],
    "repair": [
        "Diagnose",
        "Repair Cases",
        "Webhook Recovery",
        "Safe Retry",
        "State Resync",
        "Route Recovery",
        "Reservation Recovery",
        "Ledger Check",
        "Reconciliation",
        "Exceptions",
        "Quarantine",
    ],
    "monitor": [
        "Live Transfers",
        "Wise",
        "Orchestrator",
        "Vault",
        "Escrow",
        "USETTLE",
        "EventBus",
        "KoreLedger",
        "Reconciliation",
        "Alerts",
    ],
    "certification": [
        "WISE-T01-T13",
        "CAP-001-CAP-077",
        "Evidence",
        "Retests",
        "Build / Version",
    ],
}

RESPONSIVE = {
    "desktop": "persistent Simple/Admin shell with full Admin sidebar",
    "tablet": "collapsible Admin navigation",
    "mobile": "drawer navigation with ADMIN, DIAGNOSE, SIMPLE actions",
}

# ── Repair engine taxonomy (omega-777 spec, read-only surface) ──────────────

REPAIR_ENGINE = {
    "classes": {
        "AR-1": "AUTO_SAFE",
        "AR-2": "AUTO_CONDITIONAL",
        "AR-3": "HUMAN_REQUIRED",
        "AR-4": "PROHIBITED",
    },
    "lifecycle": [
        "DETECT",
        "DIAGNOSE",
        "CLASSIFY",
        "REPAIR",
        "VERIFY",
        "RETEST",
        "EVIDENCE",
        "PASS_ELIGIBLE",
    ],
    "autoSafeActions": [
        "refresh currency catalogue",
        "refresh profile/corridor availability",
        "renew expired quote",
        "reload authoritative configuration",
        "recover provider status",
        "deduplicate event",
        "replay idempotent EventBus event",
        "rerun monitoring probe",
        "rerun reconciliation",
        "rerun certification test",
    ],
    "conditionalActions": [
        "safe retry",
        "controlled route failover",
        "reservation release",
        "provider-state resynchronization",
        "restore authoritative vault mapping",
    ],
    "humanRequired": [
        "beneficiary correction",
        "funding-source substitution",
        "limit resolution",
        "ambiguous provider outcome",
        "unexplained ledger discrepancy",
    ],
    "prohibited": [
        "fabricate finality",
        "force reconciliation to zero",
        "manufacture ledger entries",
        "disable audit/idempotency",
        "change amount or currency automatically",
        "bypass authorization or screening",
    ],
    "repairDoesNotEqualPass": True,
}

LOCKED_PRODUCTION_INTEGRITY = {
    "evidenceCapture": True,
    "idempotencyProtection": True,
    "duplicatePaymentProtection": True,
    "externalFinalityVerification": True,
    "ledgerVerification": True,
    "zeroVarianceReconciliation": True,
    "auditTrail": True,
    "finalityRule": "externalFinalityVerified && ledgerPostingVerified "
    "&& reconciliationVariance == 0.00",
    "manualOverrideAllowed": False,
}


def site_config() -> Dict[str, Any]:
    return {
        "releaseId": RELEASE_ID,
        "version": SITE_VERSION,
        "system": "wise.korenet.cloud",
        "simpleMode": SIMPLE_MODE,
        "adminMode": ADMIN_MODE,
        "responsive": RESPONSIVE,
        "repairEngine": REPAIR_ENGINE,
        "lockedProductionIntegrity": LOCKED_PRODUCTION_INTEGRITY,
    }


def _correlation_id() -> str:
    return request.headers.get("X-Correlation-Id") or str(uuid.uuid4())


def register_omega777_site(app: Flask, url_prefix: str = "/api/wise/portal") -> None:
    if getattr(app, "_omega777_site_registered", False):
        return
    app._omega777_site_registered = True  # type: ignore[attr-defined]

    @app.route(f"{url_prefix}/site-config")
    def _site_config():
        return jsonify({**site_config(), "correlationId": _correlation_id()})

    @app.route(f"{url_prefix}/repair/spec")
    def _repair_spec():
        return jsonify(
            {
                "repairEngine": REPAIR_ENGINE,
                "lockedProductionIntegrity": LOCKED_PRODUCTION_INTEGRITY,
                "executionPath": "governed runbook-executor only; "
                "this surface never executes repairs",
                "correlationId": _correlation_id(),
            }
        )


# ── HTML shell ─────────────────────────────────────────────────────────────

_SHELL_HTML = """<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>KoreNet Wise — Omega 7.7.7</title>
<style>
:root{--bg:#050810;--panel:#0d1117;--card:#161b22;--line:#30363d;
--teal:#00b9a7;--blue:#58a6ff;--txt:#e6edf3;--dim:#8b949e;--ok:#3fb950;
--warn:#d29922;--bad:#f85149}
*{margin:0;padding:0;box-sizing:border-box}
body{font-family:system-ui,-apple-system,sans-serif;background:var(--bg);
color:var(--txt);min-height:100vh}
.topbar{display:flex;align-items:center;gap:16px;background:var(--panel);
border-bottom:1px solid var(--line);padding:12px 20px;position:sticky;top:0;z-index:30}
.topbar h1{font-size:17px;color:var(--teal);letter-spacing:2px}
.topbar .rel{font-size:11px;color:var(--dim);margin-left:auto}
.mode-toggle{display:flex;border:1px solid var(--line);border-radius:8px;overflow:hidden}
.mode-toggle button{background:transparent;border:0;color:var(--dim);
padding:7px 18px;font-size:12px;font-weight:700;letter-spacing:1px;cursor:pointer}
.mode-toggle button.active{background:var(--teal);color:#03201c}
.burger{display:none;background:transparent;border:1px solid var(--line);
color:var(--txt);border-radius:8px;padding:7px 12px;font-size:15px;cursor:pointer}
.layout{display:flex;min-height:calc(100vh - 53px)}
.sidebar{width:236px;flex:0 0 236px;background:var(--panel);
border-right:1px solid var(--line);padding:14px 0;overflow-y:auto}
.sidebar .grp{padding:4px 0}
.sidebar .grp h3{font-size:10px;letter-spacing:1.6px;color:var(--dim);
text-transform:uppercase;padding:8px 18px 4px}
.sidebar .item{display:block;width:100%;text-align:left;background:none;
border:0;border-left:3px solid transparent;color:var(--txt);font-size:13px;
padding:8px 18px;cursor:pointer}
.sidebar .item:hover{background:#1c2330}
.sidebar .item.active{border-left-color:var(--teal);background:#12241f;color:var(--teal)}
.sidebar .item .lock{font-size:10px;color:var(--warn);margin-left:6px}
.simple-nav{display:none;gap:8px;padding:10px 20px;background:var(--panel);
border-bottom:1px solid var(--line)}
.simple-nav .item{flex:1;text-align:center;background:var(--card);
border:1px solid var(--line);border-radius:10px;color:var(--txt);
font-size:14px;font-weight:700;letter-spacing:1px;padding:16px 0;cursor:pointer}
.simple-nav .item.active{border-color:var(--teal);color:var(--teal)}
.content{flex:1;padding:24px 28px;max-width:1180px}
.card{background:var(--card);border:1px solid var(--line);border-radius:10px;
padding:20px;margin-bottom:18px}
.card h2{font-size:15px;color:var(--blue);margin-bottom:10px}
.muted{color:var(--dim);font-size:13px}
.tag{display:inline-block;background:#0d2244;color:var(--blue);padding:4px 10px;
border-radius:12px;font-size:11px;margin:4px 4px 0 0}
.tag.lock{background:#2a1e07;color:var(--warn)}
.pill{display:inline-block;padding:3px 9px;border-radius:10px;font-size:11px;
font-weight:700}
.pill.ok{background:#0d2b16;color:var(--ok)}
.pill.warn{background:#2a1e07;color:var(--warn)}
.pill.info{background:#0d2244;color:var(--blue)}
ul.spec{list-style:none}
ul.spec li{padding:5px 0;border-bottom:1px dashed #21262d;font-size:13px}
ul.spec li:last-child{border-bottom:0}
.grid2{display:grid;grid-template-columns:1fr 1fr;gap:18px}
.grid3{display:grid;grid-template-columns:repeat(3,1fr);gap:14px}
input,select{background:#0d1117;border:1px solid var(--line);border-radius:8px;
color:var(--txt);padding:9px 12px;font-size:13px;width:100%}
label{display:block;font-size:11px;color:var(--dim);margin:10px 0 4px;
letter-spacing:.6px;text-transform:uppercase}
button.go{background:var(--teal);border:0;color:#03201c;font-weight:700;
padding:10px 20px;border-radius:8px;margin-top:14px;cursor:pointer;font-size:13px}
.result{margin-top:14px;font-size:13px;padding:12px;border-radius:8px;display:none}
.result.pass{display:block;background:#0d2b16;color:var(--ok)}
.result.fail{display:block;background:#2b0d10;color:var(--bad)}
.result.uncheck{display:block;background:#2a1e07;color:var(--warn)}
.result pre{margin-top:8px;font-size:11px;color:var(--dim);white-space:pre-wrap}
.drawer-mask{display:none;position:fixed;inset:0;background:rgba(0,0,0,.6);z-index:40}
/* ── responsive ───────────────────────────────────────────────── */
@media(max-width:1100px){           /* tablet: collapsible admin nav */
  .sidebar{position:fixed;left:0;top:53px;bottom:0;transform:translateX(-100%);
    transition:transform .2s;z-index:45}
  .sidebar.open{transform:none}
  .burger{display:block}
  .drawer-mask.show{display:block}
}
@media(max-width:720px){            /* mobile: drawer + simple actions */
  .grid2,.grid3{grid-template-columns:1fr}
  .content{padding:16px}
}
body.simple .sidebar{display:none}
body.simple .simple-nav{display:flex}
body.simple .burger{display:none!important}
</style>
</head>
<body>
<header class="topbar">
  <button class="burger" id="burger" aria-label="menu">&#9776;</button>
  <h1>KORENET WISE</h1>
  <div class="mode-toggle" id="modeToggle">
    <button data-mode="simple" class="active">SIMPLE</button>
    <button data-mode="admin">ADMIN</button>
    <button data-mode="diagnose">DIAGNOSE</button>
  </div>
  <span class="rel">omega-777 &middot; v{{ version }}</span>
</header>

<nav class="simple-nav" id="simpleNav"></nav>

<div class="layout">
  <aside class="sidebar" id="sidebar"></aside>
  <main class="content" id="content"></main>
</div>
<div class="drawer-mask" id="mask"></div>

<script>
const CFG = __SITE_CONFIG__;
const $ = s => document.querySelector(s);
const state = {mode:'simple', group:null, item:null, simple:'SEND'};

function el(t,c,txt){const e=document.createElement(t);if(c)e.className=c;
  if(txt!==undefined)e.textContent=txt;return e}

function buildSimple(){
  const nav=$('#simpleNav');nav.innerHTML='';
  CFG.simpleMode.forEach(k=>{
    const b=el('button','item'+(state.simple===k?' active':''),k);
    b.onclick=()=>{state.simple=k;buildSimple();render()};nav.appendChild(b)});
}

function buildSidebar(){
  const sb=$('#sidebar');sb.innerHTML='';
  Object.entries(CFG.adminMode).forEach(([g,items])=>{
    const grp=el('div','grp');
    grp.appendChild(el('h3',null,g.replace(/([A-Z])/g,' $1')));
    items.forEach(it=>{
      const locked=/LOCKED$/i.test(it);
      const b=el('button','item'+(state.group===g&&state.item===it?' active':''));
      b.innerHTML=it.replace(/ LOCKED$/,'')+(locked?'<span class="lock">&#128274;</span>':'');
      b.onclick=()=>{state.group=g;state.item=it;sb.classList.remove('open');
        $('#mask').classList.remove('show');buildSidebar();render()};
      grp.appendChild(b)});
    sb.appendChild(grp)});
}

function setMode(m){
  state.mode=m;
  document.body.classList.toggle('simple',m==='simple');
  document.querySelectorAll('#modeToggle button').forEach(b=>
    b.classList.toggle('active',b.dataset.mode===m));
  if(m==='diagnose'){document.body.classList.remove('simple');renderDiagnose();return}
  if(m==='admin'&&!state.group){state.group='send';state.item=CFG.adminMode.send[0]}
  buildSidebar();render();
}

async function fetchJSON(u,o){try{const r=await fetch(u,o);return await r.json()}
  catch(e){return{error:String(e)}}}

function li(t){const l=el('li',null,t);return l}

function card(title,...kids){const c=el('div','card');c.appendChild(el('h2',null,title));
  kids.forEach(k=>c.appendChild(k));return c}

function tag(t,cls){return el('span','tag'+(cls?' '+cls:''),t)}

async function render(){
  const c=$('#content');c.innerHTML='';
  if(state.mode==='simple')return renderSimple(c);
  return renderAdmin(c);
}

async function renderSimple(c){
  const k=state.simple;
  if(k==='SEND'){
    c.appendChild(card('Send money',
      Object.assign(el('p','muted',
        'New transfer \u2192 beneficiary \u2192 live quote \u2192 review & send. '+
        'Validation, routing, escrow and evidence capture run automatically '+
        'under locked production integrity.'),{}),
      (()=>{const d=el('div');['Auto Validate','Auto Route','Escrow When Required',
        'Evidence Capture LOCKED'].forEach(t=>d.appendChild(
        tag(t,/LOCKED/.test(t)?'lock':'')));return d})()));
  }else if(k==='TRACK'){
    c.appendChild(card('Track transfer',
      el('p','muted','Live transfer status across Wise, ISO 20022, SWIFT/CBPR+, '+
        'ACH, Fedwire, EFT, RTGS, USETTLE, DLT Bridge and Book Transfer rails.'),
      tag('/api/wise/portal + monitor surface')));
  }else if(k==='FIX'){
    const u=el('ul','spec');
    u.appendChild(li('Diagnose \u2014 identify the failure class'));
    u.appendChild(li('Safe repair \u2014 AR-1 auto-safe actions only'));
    u.appendChild(li('Escalate \u2014 AR-3 human-required items route to ops'));
    c.appendChild(card('Fix a problem',u,
      tag('repair does not equal pass','lock')));
  }else{
    c.appendChild(card('More',
      el('p','muted','Balances, funding sources, currencies, certification '+
        'evidence and settings live in ADMIN mode.'),
      tag('Switch mode \u2191')));
  }
}

async function renderAdmin(c){
  const g=state.group,it=state.item||'';
  if(g==='send'){
    c.appendChild(card('Send \u2014 '+it,
      el('p','muted','Governed transfer surface. Review & Send routes through '+
        'approved automation \u2014 this portal never executes payments directly.')));
  }else if(g==='sendControls'){
    const u=el('ul','spec');
    CFG.adminMode.sendControls.forEach(s=>{
      const locked=/LOCKED$/.test(s);
      const l=li(s.replace(/ LOCKED$/,''));
      l.appendChild(tag(locked?'LOCKED':'ENABLED',locked?'lock':''));u.appendChild(l)});
    c.appendChild(card('Send controls',u,
      el('p','muted','Locked controls cannot be disabled \u2014 evidence capture '+
        'is sealed by production integrity.')));
  }else if(g==='paymentRails'){
    const u=el('ul','spec');CFG.adminMode.paymentRails.forEach(r=>u.appendChild(li(r)));
    c.appendChild(card('Payment rails',u,
      el('p','muted','Routing requires a healthy, certified rail. No silent '+
        'fallback \u2014 controlled failover only.')));
  }else if(g==='currencies'){
    const data=await fetchJSON('/api/wise/portal/currency/spec');
    if(data.error){c.appendChild(card('Currencies',el('p','muted',data.error)));return}
    const u=el('ul','spec');
    (data.directions||[]).forEach(d=>u.appendChild(li('Direction: '+d)));
    (data.perCurrencyControls||[]).forEach(p=>u.appendChild(li(p)));
    c.appendChild(card('Currency controls \u2014 '+it,u,
      el('p','muted','Catalogues: transfer (Wise /currencies) \u00b7 balance '+
        '(profile available-currencies). Cached signed snapshot retained.')));
  }else if(g==='funding'){
    const u=el('ul','spec');CFG.adminMode.funding.forEach(f=>u.appendChild(li(f)));
    c.appendChild(card('Funding \u2014 '+it,u));
  }else if(g==='repair'){
    const spec=await fetchJSON('/api/wise/portal/repair/spec');
    const re=spec.repairEngine||{};
    const mk=(title,list,cls)=>{const u=el('ul','spec');
      (list||[]).forEach(a=>u.appendChild(li(a)));return card(title,u,tag(cls,'lock'))};
    c.appendChild(mk('Repair classes \u2014 '+it,
      Object.entries(re.classes||{}).map(([k,v])=>k+' \u2014 '+v),'gated'));
    if(it==='Diagnose'||it==='Exceptions'||it==='Quarantine'){
      c.appendChild(mk('Prohibited actions',re.prohibited,'AR-4'))}
    if(it==='Diagnose'){c.appendChild(ukCard())}
  }else if(g==='monitor'){
    const u=el('ul','spec');CFG.adminMode.monitor.forEach(m=>u.appendChild(li(m)));
    const h=await fetchJSON('/health');
    const pill=el('span','pill '+(h.status==='ok'?'ok':'warn'),
      'portal: '+(h.status||'unknown'));
    c.appendChild(card('Monitor \u2014 '+it,pill,u));
  }else if(g==='certification'){
    const u=el('ul','spec');CFG.adminMode.certification.forEach(t=>u.appendChild(li(t)));
    c.appendChild(card('Certification \u2014 '+it,u,
      el('p','muted','WISE-T01\u2013T13 and CAP-001\u2013077 results are '+
        'evidence-bound. No evidence, no pass.')));
  }
}

function ukCard(){
  const c=el('div','card');
  c.appendChild(el('h2',null,'UK local account \u2014 modulus check (GBP)'));
  c.appendChild(el('p','muted',
    'MOD10 / MOD11 / DBLAL with exceptions 1\u201314 and sort-code '+
    'substitution. Confirmation of Payee remains a separate flow.'));
  const sc=el('input');sc.placeholder='Sort code (NN-NN-NN)';sc.id='uk-sc';
  const an=el('input');an.placeholder='Account number (6\u201310 digits)';an.id='uk-an';
  const l1=el('label',null,'sort code'),l2=el('label',null,'account number');
  const go=el('button','go','Validate');
  const res=el('div','result');
  go.onclick=async()=>{
    const r=await fetchJSON('/api/wise/portal/uk/modulus-check',{method:'POST',
      headers:{'Content-Type':'application/json'},
      body:JSON.stringify({sortCode:sc.value,accountNumber:an.value})});
    res.className='result '+(r.result==='PASS'?'pass':r.result==='FAIL'?'fail':'uncheck');
    res.textContent=(r.result||'ERROR')+(r.reason?' \u2014 '+r.reason:'');
    const pre=el('pre');pre.textContent=JSON.stringify(r.checks||[],null,1);
    res.appendChild(pre)};
  c.append(l1,sc,l2,an,go,res);return c;
}

async function renderDiagnose(){
  const c=$('#content');c.innerHTML='';
  const h=await fetchJSON('/health'),r=await fetchJSON('/health/ready');
  c.appendChild(card('Diagnose',
    (()=>{const d=el('div');
      d.appendChild(el('span','pill '+(h.status==='ok'?'ok':'warn'),
        'health: '+(h.status||'?')));
      d.appendChild(document.createTextNode(' '));
      d.appendChild(el('span','pill '+(r.status==='ready'?'ok':'warn'),
        'ready: '+(r.status||'?')));
      return d})(),
    tag('correlation-aware \u00b7 evidence captured')));
  c.appendChild(ukCard());
}

$('#modeToggle').addEventListener('click',e=>{
  if(e.target.dataset&&e.target.dataset.mode)setMode(e.target.dataset.mode)});
$('#burger').onclick=()=>{$('#sidebar').classList.add('open');
  $('#mask').classList.add('show')};
$('#mask').onclick=()=>{$('#sidebar').classList.remove('open');
  $('#mask').classList.remove('show')};

buildSimple();buildSidebar();setMode('simple');
</script>
</body>
</html>"""


def render_shell(info: Optional[dict] = None, api_base: str = "") -> str:
    """Render the omega-777 shell for the "/" route."""
    import json as _json

    html = _SHELL_HTML.replace("__SITE_CONFIG__", _json.dumps(site_config()))
    return html.replace("{{ version }}", SITE_VERSION)
