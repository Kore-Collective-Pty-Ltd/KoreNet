"""AILE single-page shell — real views bound to /api/v1/* engine endpoints."""

TEMPLATE = """<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>KoreNet AILE — AI Liquidity Engine</title>
<style>
*{margin:0;padding:0;box-sizing:border-box}
body{background:#050810;color:#e6edf3;font-family:'Segoe UI',system-ui,sans-serif;min-height:100vh;display:flex;flex-direction:column}
.topbar{background:#0d1117;border-bottom:1px solid #21262d;padding:0 20px;height:52px;display:flex;align-items:center;justify-content:space-between;position:sticky;top:0;z-index:100}
.logo{font-size:16px;font-weight:800;color:#0ea5e9;letter-spacing:1px}
.logo span{color:#ffd700}
.badge{font-size:9px;padding:2px 8px;border-radius:10px;font-weight:700;letter-spacing:.5px}
.badge-live{background:#0d2818;color:#3fb950;border:1px solid #1b4332}
.topbar-right{display:flex;align-items:center;gap:14px;font-size:11px;color:#8b949e}
#live-clock{color:#0ea5e9;font-weight:700;font-size:12px;font-variant-numeric:tabular-nums}
.layout{display:flex;flex:1;min-height:0}
.sidebar{width:200px;background:#0d1117;border-right:1px solid #21262d;padding:12px 0;flex-shrink:0;overflow-y:auto;height:calc(100vh - 52px);position:sticky;top:52px}
.sidebar a{display:block;padding:7px 16px;font-size:12px;color:#8b949e;text-decoration:none;transition:all .15s}
.sidebar a:hover,.sidebar a.active{color:#0ea5e9;background:#001628;border-left:2px solid #0ea5e9;padding-left:14px}
.sidebar .section{padding:8px 16px 4px;font-size:9px;color:#444;font-weight:700;letter-spacing:1px;text-transform:uppercase}
.main{flex:1;padding:20px;overflow-y:auto}
.stats-row{display:grid;grid-template-columns:repeat(auto-fill,minmax(160px,1fr));gap:12px;margin-bottom:20px}
.stat-card{background:#0d1117;border:1px solid #21262d;border-radius:10px;padding:14px;position:relative;overflow:hidden}
.stat-card::before{content:'';position:absolute;top:0;left:0;right:0;height:2px;background:linear-gradient(90deg,#0ea5e9,#38bdf8)}
.label{font-size:10px;color:#8b949e;margin-bottom:4px;font-weight:600;letter-spacing:.5px;text-transform:uppercase}
.value{font-size:22px;font-weight:800;color:#e6edf3;line-height:1.1}
.value.blue{color:#0ea5e9}.value.green{color:#3fb950}.value.gold{color:#ffd700}.value.red{color:#f85149}.value.purple{color:#a78bfa}
.sub{font-size:10px;color:#8b949e;margin-top:2px}
.grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(420px,1fr));gap:16px}
.card{background:#0d1117;border:1px solid #21262d;border-radius:10px;padding:18px;margin-bottom:16px}
.card h2{font-size:13px;font-weight:700;color:#e6edf3;margin-bottom:14px;display:flex;align-items:center;gap:8px;flex-wrap:wrap}
table{width:100%;border-collapse:collapse;font-size:12px}
th{text-align:left;padding:8px 10px;color:#8b949e;font-weight:600;font-size:10px;border-bottom:1px solid #21262d;text-transform:uppercase;letter-spacing:.5px}
td{padding:8px 10px;border-bottom:1px solid #161b22;color:#c9d1d9;word-break:break-word}
tr:last-child td{border-bottom:none}
tr:hover td{background:#0a0f1a}
.dot{display:inline-block;width:7px;height:7px;border-radius:50%;margin-right:6px}
.dot-green{background:#3fb950}.dot-yellow{background:#e3b341}.dot-red{background:#f85149}
input,select,textarea{background:#0a0f1a;border:1px solid #21262d;color:#e6edf3;border-radius:6px;padding:7px 10px;font-size:12px;width:100%;margin-bottom:8px;font-family:inherit}
input:focus,select:focus,textarea:focus{outline:none;border-color:#0ea5e9}
button,.btn{background:#0a2a4a;color:#0ea5e9;border:1px solid #0ea5e9;border-radius:6px;padding:7px 16px;font-size:12px;font-weight:600;cursor:pointer;transition:all .15s}
button:hover,.btn:hover{background:#0ea5e9;color:#050810}
.btn-sm{padding:3px 10px;font-size:11px}
.btn-danger{background:#2a0a0a;color:#f85149;border-color:#f85149}
.btn-danger:hover{background:#f85149;color:#050810}
.btn-gold{background:#1a1a00;color:#ffd700;border-color:#ffd700}
.btn-gold:hover{background:#ffd700;color:#050810}
.form-row{display:grid;grid-template-columns:repeat(auto-fit,minmax(140px,1fr));gap:8px}
.fgroup{margin-bottom:12px}
.fgroup label{font-size:10px;color:#8b949e;font-weight:600;letter-spacing:.5px;text-transform:uppercase;display:block;margin-bottom:4px}
.degraded{background:#1a1000;border:1px solid #2a2000;border-radius:8px;padding:10px 14px;font-size:11px;color:#ffd700;margin-bottom:12px}
pre.raw{background:#0a0f1a;border:1px solid #161b22;border-radius:8px;padding:12px;font-size:11px;color:#8ab4f8;overflow-x:auto;max-height:380px;overflow-y:auto}
.pill{font-size:9px;padding:2px 8px;border-radius:10px;font-weight:700}
.pill-ok{background:#0d2818;color:#3fb950;border:1px solid #1b4332}
.pill-bad{background:#1a0808;color:#f85149;border:1px solid #2a0a0a}
.pill-warn{background:#1a1000;color:#ffd700;border:1px solid #2a2000}
.rec-card{border-left:3px solid #0ea5e9;background:#0a0f1a;border-radius:6px;padding:12px;margin-bottom:10px}
.rec-card .rc-head{display:flex;justify-content:space-between;align-items:center;margin-bottom:6px}
.rec-card .rc-actions{margin-top:8px;display:flex;gap:8px}
#toast-container{position:fixed;bottom:20px;right:20px;z-index:9999;display:flex;flex-direction:column;gap:8px}
.toast{padding:10px 16px;border-radius:8px;font-size:12px;font-weight:600;animation:fadeIn .3s ease;min-width:220px;max-width:420px}
.t-ok{background:#0d2818;color:#3fb950;border:1px solid #1b4332}
.t-warn{background:#1a1000;color:#ffd700;border:1px solid #2a2000}
.t-err{background:#1a0808;color:#f85149;border:1px solid #2a0a0a}
@keyframes fadeIn{from{opacity:0;transform:translateY(8px)}to{opacity:1}}
.spin{color:#8b949e;font-size:11px;font-style:italic}
.mono{font-family:ui-monospace,Consolas,monospace;font-size:11px}
h1.pagetitle{font-size:18px;font-weight:800;color:#e6edf3;margin-bottom:4px}
.pagesub{font-size:11px;color:#8b949e;margin-bottom:18px}
</style>
</head>
<body>
<div class="topbar">
  <div style="display:flex;align-items:center;gap:12px">
    <div class="logo">KORENET <span>AILE</span></div>
    <span class="badge badge-live">LIVE DATA</span>
  </div>
  <div class="topbar-right">
    <span id="src-status" class="spin">sources…</span>
    <span id="live-clock"></span>
  </div>
</div>
<div class="layout">
<div class="sidebar">
  <div class="section">Dashboard</div>
  <a href="/" data-nav>AILE Hub</a>
  <div class="section">Liquidity</div>
  <a href="/allocations" data-nav>AI Allocations</a>
  <a href="/pools" data-nav>Liquidity Pools</a>
  <a href="/flows" data-nav>Flow Analytics</a>
  <a href="/intraday" data-nav>Intraday Liquidity</a>
  <div class="section">AI Engine</div>
  <a href="/recommendations" data-nav>Recommendations</a>
  <a href="/models" data-nav>AI Models</a>
  <a href="/inference" data-nav>Inference Engine</a>
  <div class="section">Portfolio</div>
  <a href="/optimization" data-nav>Optimization</a>
  <a href="/rebalancing" data-nav>Rebalancing</a>
  <a href="/portfolio" data-nav>Portfolio View</a>
  <div class="section">Risk</div>
  <a href="/risk-score" data-nav>Risk Scoring</a>
  <a href="/alerts" data-nav>AI Alerts</a>
  <div class="section">Operations</div>
  <a href="/reporting" data-nav>Reporting</a>
  <a href="/audit" data-nav>Audit</a>
</div>
<div class="main" id="main"><div class="spin">Loading…</div></div>
</div>
<div id="toast-container"></div>
<script>
'use strict';
const $=s=>document.querySelector(s);
const esc=s=>String(s==null?'':s).replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
function toast(m,t='ok'){const c=$('#toast-container');const d=document.createElement('div');d.className='toast t-'+t;d.textContent=m;c.appendChild(d);setTimeout(()=>d.remove(),5000);}
async function api(path,opts){const r=await fetch(path,{headers:{'Content-Type':'application/json'},...opts});let b=null;try{b=await r.json()}catch(e){}return{status:r.status,body:b};}
async function post(path,body){const r=await api(path,{method:'POST',body:JSON.stringify(body||{})});if(r.status<300){toast('OK '+r.status,'ok')}else{toast('Failed '+r.status+': '+JSON.stringify(r.body).slice(0,180),'err')}return r;}
function kv(o){if(!o||typeof o!=='object')return'';return Object.entries(o).map(([k,v])=>'<tr><td style="color:#8b949e">'+esc(k)+'</td><td class="mono">'+esc(typeof v==='object'?JSON.stringify(v):v)+'</td></tr>').join('');}
function tbl(rows,cols){if(!rows||!rows.length)return'<div class="spin">no rows</div>';cols=cols||Object.keys(rows[0]);return'<table><tr>'+cols.map(c=>'<th>'+esc(c)+'</th>').join('')+'</tr>'+rows.map(r=>'<tr>'+cols.map(c=>'<td class="mono">'+esc(typeof r[c]==='object'?JSON.stringify(r[c]):r[c])+'</td>').join('')+'</tr>').join('')+'</table>';}
function raw(o){return'<pre class="raw">'+esc(JSON.stringify(o,null,2))+'</pre>';}
function degraded(d){if(!d||!Object.keys(d).length)return'';return Object.entries(d).map(([s,b])=>'<div class="degraded">⚠ '+esc(s)+' degraded: '+esc(JSON.stringify(b).slice(0,200))+'</div>').join('');}
function stat(l,v,cls,sub){return'<div class="stat-card"><div class="label">'+esc(l)+'</div><div class="value '+(cls||'')+'">'+esc(v)+'</div>'+(sub?'<div class="sub">'+esc(sub)+'</div>':'')+'</div>';}
function card(t,inner){return'<div class="card"><h2>'+esc(t)+'</h2>'+inner+'</div>';}
function fm(fields,btn,fn){const f=fields.map(([id,l,ph])=>'<div class="fgroup"><label>'+esc(l)+'</label><input id="'+id+'" placeholder="'+esc(ph||'')+'"></div>').join('');return f+'<button onclick="'+fn+'">'+esc(btn)+'</button>';}
function val(id){const e=document.getElementById(id);return e?e.value.trim():'';}

async function loadSources(){const r=await api('/api/v1/sources');if(r.body&&r.body.sources){const el=$('#src-status');const ok=Object.values(r.body.sources).filter(s=>s.ok).length;const n=Object.keys(r.body.sources).length;el.innerHTML='<span class="dot '+(ok===n?'dot-green':ok?'dot-yellow':'dot-red')+'"></span>'+ok+'/'+n+' sources';el.className='';}return r.body;}

const V={};
/* ---------------- HUB ---------------- */
V['/']={title:'AILE Hub',sub:'Live aggregated liquidity estate — treasury foundation, intelligence engines, omega risk surfaces',
render:async()=>{const[h,s]=await Promise.all([api('/api/v1/hub'),api('/api/v1/sources')]);const b=h.body||{};const src=s.body?s.body.sources:{};
let out=degraded(b.degraded);
out+='<div class="stats-row">'+stat('Treasury sources',Object.values(src).filter(x=>x.ok).length+'/'+Object.keys(src).length,'blue')+stat('Accounts',(b.cash_position||{}).account_count??'—','green')+stat('Reserve pools',(b.reserves||{}).pool_count??'—','purple')+stat('Policies',(b.policies||{}).count??'—','gold')+stat('Corridors',b.count??((b.corridors||[]).length||'—'),'blue')+'</div>';
out+='<div class="grid">';
out+=card('Cash position','<table>'+kv((b.cash_position||{}))+'</table>');
out+=card('Funding hierarchy','<table>'+kv((b.funding_hierarchy||{}))+'</table>');
out+=card('Corridor snapshot',tbl((b.corridors||[]).map(c=>typeof c==='object'?c:{corridor:c})));
out+=card('Source status','<table>'+Object.entries(src).map(([n,r])=>'<tr><td>'+esc(n)+'</td><td>'+(r.ok?'<span class="pill pill-ok">UP</span>':'<span class="pill pill-bad">'+esc(r.status)+'</span>')+'</td><td class="mono" style="font-size:10px">'+esc(r.base)+'</td></tr>').join('')+'</table>');
out+='</div>';return out;}};

/* ---------------- ALLOCATIONS ---------------- */
V['/allocations']={title:'AI Allocations',sub:'Entities, accounts and balances on the treasury foundation plane',
render:async()=>{const[b,p]=await Promise.all([api('/api/v1/positions'),api('/api/v1/pools')]);const d=b.body||{};const pd=p.body||{};
let out=degraded(d.degraded)+degraded(pd.degraded);
out+='<div class="grid">';
out+=card('Entities',tbl(pd.entities||[])+'<div style="margin-top:14px">'+fm([['e_id','Entity ID','KID-ENT-…'],['e_name','Name'],['e_jur','Jurisdiction'],['e_tier','Governance tier','STANDARD']],'Register entity',"post('/api/v1/entities',{entity_id:val('e_id'),name:val('e_name'),jurisdiction:val('e_jur'),governance_tier:val('e_tier')||'STANDARD'}).then(render)")+'</div>');
out+=card('Accounts',tbl(d.accounts||[])+'<div style="margin-top:14px">'+fm([['a_kid','Kore ID','KID-ACC-…'],['a_ent','Entity ID'],['a_dom','Domain','TREASURY_CORE'],['a_ccy','Currency','USD'],['a_bal','Opening balance','0']],'Register account',"post('/api/v1/accounts',{kore_id:val('a_kid'),entity_id:val('a_ent'),domain:val('a_dom')||'TREASURY_CORE',currency:val('a_ccy')||'USD',opening_balance:val('a_bal')||'0'}).then(render)")+'</div>');
out+=card('Set account balance',fm([['sb_id','Kore ID'],['sb_amt','Balance']],'Set balance',"post('/api/v1/accounts/'+val('sb_id')+'/balance',{balance:val('sb_amt')}).then(render)"));
out+=card('Consolidation',raw(d.consolidation||d));
out+='</div>';return out;}};

/* ---------------- POOLS ---------------- */
V['/pools']={title:'Liquidity Pools',sub:'Reserve pools, targets, floors and policy limits — allocate and release live',
render:async()=>{const r=await api('/api/v1/pools');const d=r.body||{};
let out=degraded(d.degraded);
const pools=(d.pools||[]).map(p=>({...p,_act:'<button class="btn-sm" onclick="poolAct(\\''+esc(p.pool_id||p.id||'')+'\\',\\'allocate\\')">Allocate</button> <button class="btn-sm btn-danger" onclick="poolAct(\\''+esc(p.pool_id||p.id||'')+'\\',\\'release\\')">Release</button>'}));
out+='<div class="stats-row">'+stat('Pools',d.count??(d.pools||[]).length,'purple')+stat('Shortfalls',(d.shortfalls||[]).length,(d.shortfalls||[]).length?'red':'green')+stat('Policies',(d.policies||[]).length,'gold')+'</div>';
out+=card('Reserve pools','<table><tr>'+Object.keys(pools[0]||{pool_id:'',currency:'',target:'',balance:'',_act:''}).map(c=>'<th>'+esc(c)+'</th>').join('')+'</tr>'+(pools.length?pools.map(p=>'<tr>'+Object.values(p).map(v=>String(v).startsWith('<button')?'<td>'+v+'</td>':'<td class="mono">'+esc(typeof v==='object'?JSON.stringify(v):v)+'</td>').join('')+'</tr>').join(''):'<tr><td colspan=6 class="spin">no pools defined — create one below</td></tr>')+'</table>');
if(d.shortfalls&&d.shortfalls.length)out+=card('Shortfalls',tbl(d.shortfalls));
out+='<div class="grid">';
out+=card('Define pool',fm([['p_id','Pool ID'],['p_ccy','Currency','USD'],['p_st','Scope type','entity'],['p_sk','Scope key'],['p_tg','Target'],['p_fl','Floor','0'],['p_ob','Opening balance','0']],'Create pool',"post('/api/v1/pools',{pool_id:val('p_id'),currency:val('p_ccy')||'USD',scope_type:val('p_st')||'entity',scope_key:val('p_sk'),target:val('p_tg')||'0',floor:val('p_fl')||'0',opening_balance:val('p_ob')||'0'}).then(render)"));
out+=card('Policies',tbl(d.policies||[])+'<div style="margin-top:14px">'+fm([['pl_lt','Limit type','corridor_cap'],['pl_sc','Scope'],['pl_ccy','Currency','USD'],['pl_th','Threshold']],'Create policy',"post('/api/v1/policies',{limit_type:val('pl_lt'),scope:val('pl_sc'),currency:val('pl_ccy')||'USD',threshold:val('pl_th')}).then(render)")+'</div>');
out+='</div>';return out;}};
window.poolAct=async(pid,op)=>{const amt=prompt('Amount to '+op+' for pool '+pid);if(!amt)return;const r=await post('/api/v1/pools/'+encodeURIComponent(pid)+'/'+op,{amount:amt});if(r.status<300)render();};

/* ---------------- FLOWS ---------------- */
V['/flows']={title:'Flow Analytics',sub:'Corridor utilization, funding gaps and the sovereign funding waterfall',
render:async()=>{const r=await api('/api/v1/flows');const d=r.body||{};
let out=degraded(d.degraded);
out+='<div class="grid">';
out+=card('Corridors',tbl((d.corridors||[]).map(c=>typeof c==='object'?c:{corridor:c}))+'<div style="margin-top:14px"><div class="form-row"><div class="fgroup"><label>Corridor</label><input id="c_id"></div><div class="fgroup"><label>Currency</label><input id="c_ccy" placeholder="USD"></div><div class="fgroup"><label>Amount / Limit</label><input id="c_amt"></div></div><button class="btn-sm" onclick="post(\'/api/v1/corridors/record\',{corridor:val(\'c_id\'),currency:val(\'c_ccy\')||\'USD\',amount:val(\'c_amt\')}).then(render)">Record movement</button> <button class="btn-sm btn-gold" onclick="post(\'/api/v1/corridors/limit\',{corridor:val(\'c_id\'),currency:val(\'c_ccy\')||\'USD\',limit:val(\'c_amt\')}).then(render)">Set limit</button></div>');
out+=card('Funding gaps',raw(d.gaps||d.funding_gaps||d));
out+=card('Funding waterfall order',raw(d.order||d.funding_order||d));
out+='</div>';return out;}};

/* ---------------- INTRADAY ---------------- */
V['/intraday']={title:'Intraday Liquidity',sub:'Coverage, concentration and early-warning evaluation',
render:async()=>{const r=await api('/api/v1/intraday');const d=r.body||{};
let out=degraded(d.degraded);
out+='<div class="grid">';
out+=card('Liquidity coverage',raw(d));
out+=card('Buffer recommend','<div class="fgroup"><label>Currency</label><input id="b_ccy" value="USD"></div><div class="fgroup"><label>Scope</label><input id="b_sc" placeholder="entity / corridor"></div><div class="fgroup"><label>Opening balance</label><input id="b_op" value="0"></div><div class="fgroup"><label>Events (JSON array)</label><textarea id="b_ev" rows="3" placeholder=\'[{"amount":"-50000","ts":"10:00"}]\'></textarea></div><button onclick="post(\'/api/v1/intelligence/buffer\',{currency:val(\'b_ccy\')||\'USD\',scope:val(\'b_sc\')||\'global\',opening:val(\'b_op\')||\'0\',events:JSON.parse(val(\'b_ev\')||\'[]\')})">Recommend buffer</button><div id="b_res"></div>');
out+=card('Early warning','<div class="fgroup"><label>Currency</label><input id="w_ccy" value="USD"></div><div class="fgroup"><label>Opening</label><input id="w_op" value="0"></div><div class="fgroup"><label>Floor</label><input id="w_fl" value="0"></div><div class="fgroup"><label>Events (JSON)</label><textarea id="w_ev" rows="3"></textarea></div><button onclick="post(\'/api/v1/intelligence/early-warning\',{currency:val(\'w_ccy\')||\'USD\',opening:val(\'w_op\')||\'0\',floor:val(\'w_fl\')||\'0\',events:JSON.parse(val(\'w_ev\')||\'[]\')}).then(r=>{document.getElementById(\'w_res\').innerHTML=raw(r.body)})">Evaluate</button><div id="w_res"></div>');
out+='</div>';return out;}};

/* ---------------- RECOMMENDATIONS ---------------- */
V['/recommendations']={title:'Recommendations',sub:'AI-synthesized allocation proposals — execute through real upstream write surfaces',
render:async()=>{const r=await api('/api/v1/recommendations');const d=r.body||{};
let out=degraded(d.degraded);
out+='<button onclick="post(\'/api/v1/recommendations/generate\',{}).then(render)" style="margin-bottom:16px">⚙ Generate from live estate</button>';
const recs=d.local_recommendations||[];
out+=card('Synthesized recommendations ('+recs.length+')',recs.length?recs.map(x=>'<div class="rec-card"><div class="rc-head"><b>'+esc(x.id)+' · '+esc(x.action)+'</b><span class="pill '+(x.state==='executed'?'pill-ok':x.state==='dismissed'?'pill-bad':'pill-warn')+'">'+esc(x.state)+'</span></div><div style="font-size:11px;color:#8b949e">'+esc(x.rationale)+'</div><div class="mono" style="font-size:10px;color:#5a7a9e;margin-top:4px">'+esc(JSON.stringify(x.target))+' → '+esc(JSON.stringify(x.params))+'</div>'+(x.state==='proposed'?'<div class="rc-actions"><button class="btn-sm" onclick="recAct(\''+x.id+'\',\'execute\')">Execute</button><button class="btn-sm btn-danger" onclick="recAct(\''+x.id+'\',\'dismiss\')">Dismiss</button></div>':'')+(x.result?'<div class="mono" style="font-size:10px;margin-top:6px;color:#3fb950">'+esc(JSON.stringify(x.result).slice(0,200))+'</div>':'')+'</div>').join(''):'<div class="spin">none — click Generate</div>');
out+=card('Omega-10 proposals',raw(d.proposals||[]));return out;}};
window.recAct=async(id,op)=>{const r=await post('/api/v1/recommendations/'+id+'/'+op,{});render();};

/* ---------------- MODELS ---------------- */
V['/models']={title:'AI Models',sub:'Engine reports from the omega intelligence layer',
render:async()=>{const r=await api('/api/v1/models');const d=r.body||{};
return degraded(d.degraded)+'<div class="grid">'+card('Treasury OS report',raw(d))+card('Efficiency report',raw(d.efficiency||{}))+'</div>';}};

/* ---------------- INFERENCE ---------------- */
V['/inference']={title:'Inference Engine',sub:'Run analysis cycles against the live intelligence engines',
render:async()=>{
let out='<div class="grid">';
out+=card('Omega-10 TOS analyze','<div class="fgroup"><label>Body (JSON)</label><textarea id="an_tos" rows="4" placeholder=\'{"scope":"full"}\'></textarea></div><button onclick="post(\'/api/v1/analyze/tos\',JSON.parse(val(\'an_tos\')||\'{}\')).then(r=>document.getElementById(\'an_tos_r\').innerHTML=raw(r.body))">Run TOS analyze</button><div id="an_tos_r"></div>');
out+=card('Omega-30 liquidity analyze','<div class="fgroup"><label>Body (JSON)</label><textarea id="an_liq" rows="4"></textarea></div><button onclick="post(\'/api/v1/analyze/liqrisk\',JSON.parse(val(\'an_liq\')||\'{}\')).then(r=>document.getElementById(\'an_liq_r\').innerHTML=raw(r.body))">Run liquidity analyze</button><div id="an_liq_r"></div>');
out+=card('Omega-20 efficiency analyze','<div class="fgroup"><label>Body (JSON)</label><textarea id="an_eff" rows="4"></textarea></div><button onclick="post(\'/api/v1/analyze/eff\',JSON.parse(val(\'an_eff\')||\'{}\')).then(r=>document.getElementById(\'an_eff_r\').innerHTML=raw(r.body))">Run efficiency analyze</button><div id="an_eff_r"></div>');
out+=card('Funding assess','<div class="form-row"><div class="fgroup"><label>Currency</label><input id="fa_ccy" value="USD"></div><div class="fgroup"><label>Pool</label><input id="fa_pool" value="0"></div></div><div class="fgroup"><label>Balances (JSON)</label><textarea id="fa_bal" rows="2">{}</textarea></div><div class="fgroup"><label>Obligations (JSON)</label><textarea id="fa_obl" rows="2">{}</textarea></div><button onclick="post(\'/api/v1/intelligence/funding-assess\',{currency:val(\'fa_ccy\')||\'USD\',pool:val(\'fa_pool\')||\'0\',balances:JSON.parse(val(\'fa_bal\')||\'{}\'),obligations:JSON.parse(val(\'fa_obl\')||\'{}\')}).then(r=>document.getElementById(\'fa_r\').innerHTML=raw(r.body))">Assess funding</button><div id="fa_r"></div>');
out+=card('Cash predict','<div class="form-row"><div class="fgroup"><label>Currency</label><input id="pr_ccy" value="USD"></div><div class="fgroup"><label>Horizon days</label><input id="pr_hz" value="7"></div></div><div class="fgroup"><label>History (JSON array)</label><textarea id="pr_h" rows="3">[]</textarea></div><button onclick="post(\'/api/v1/intelligence/predict\',{currency:val(\'pr_ccy\')||\'USD\',horizon_days:parseInt(val(\'pr_hz\'))||7,history:JSON.parse(val(\'pr_h\')||\'[]\')}).then(r=>document.getElementById(\'pr_r\').innerHTML=raw(r.body))">Predict</button><div id="pr_r"></div>');
out+=card('Cost analyze','<div class="form-row"><div class="fgroup"><label>Currency</label><input id="co_ccy" value="USD"></div><div class="fgroup"><label>Idle cash</label><input id="co_idle" value="0"></div><div class="fgroup"><label>Borrowed</label><input id="co_bor" value="0"></div><div class="fgroup"><label>Days</label><input id="co_d" value="1"></div></div><button onclick="post(\'/api/v1/intelligence/cost\',{currency:val(\'co_ccy\')||\'USD\',idle_cash:val(\'co_idle\')||\'0\',borrowed:val(\'co_bor\')||\'0\',days:parseInt(val(\'co_d\'))||1}).then(r=>document.getElementById(\'co_r\').innerHTML=raw(r.body))">Analyze cost</button><div id="co_r"></div>');
out+='</div>';return out;}};

/* ---------------- OPTIMIZATION ---------------- */
V['/optimization']={title:'Optimization',sub:'Funding plans and policy evaluation against live state',
render:async()=>{
let out='<div class="grid">';
out+=card('Funding plan','<div class="fgroup"><label>Need</label><input id="fp_need" placeholder="500000"></div><div class="fgroup"><label>Sources (JSON — [{domain,account_id,available,floor}])</label><textarea id="fp_src" rows="4">[]</textarea></div><div class="fgroup"><label><input type="checkbox" id="fp_part" style="width:auto"> Allow partial</label></div><button onclick="post(\'/api/v1/funding/plan\',{need:val(\'fp_need\')||\'0\',sources:JSON.parse(val(\'fp_src\')||\'[]\'),allow_partial:document.getElementById(\'fp_part\').checked}).then(r=>document.getElementById(\'fp_r\').innerHTML=raw(r.body))">Compute plan</button><div id="fp_r"></div>');
out+=card('Entity funding plan','<div class="form-row"><div class="fgroup"><label>Need</label><input id="fe_need"></div><div class="fgroup"><label>Currency</label><input id="fe_ccy" value="USD"></div><div class="fgroup"><label>Entity ID (optional)</label><input id="fe_ent"></div></div><button onclick="post(\'/api/v1/funding/plan-entity\',{need:val(\'fe_need\')||\'0\',currency:val(\'fe_ccy\')||\'USD\',entity_id:val(\'fe_ent\')||null}).then(r=>document.getElementById(\'fe_r\').innerHTML=raw(r.body))">Plan for entity</button><div id="fe_r"></div>');
out+=card('Policy evaluate','<div class="form-row"><div class="fgroup"><label>Amount</label><input id="pe_amt"></div><div class="fgroup"><label>Currency</label><input id="pe_ccy" value="USD"></div><div class="fgroup"><label>Purpose</label><input id="pe_pur"></div><div class="fgroup"><label>Corridor</label><input id="pe_cor"></div></div><button onclick="post(\'/api/v1/policies/evaluate\',{amount:val(\'pe_amt\')||\'0\',currency:val(\'pe_ccy\')||\'USD\',purpose:val(\'pe_pur\')||null,corridor:val(\'pe_cor\')||null}).then(r=>document.getElementById(\'pe_r\').innerHTML=raw(r.body))">Evaluate</button><div id="pe_r"></div>');
out+='</div>';return out;}};

/* ---------------- REBALANCING ---------------- */
V['/rebalancing']={title:'Rebalancing',sub:'Move liquidity between pools and corridors — audited writes',
render:async()=>{const r=await api('/api/v1/pools');const d=r.body||{};
let out=degraded(d.degraded);
const pools=d.pools||[];
out+=card('Live pools',tbl(pools));
out+='<div class="grid">';
out+=card('Allocate into pool','<div class="form-row"><div class="fgroup"><label>Pool</label><select id="rb_pa">'+pools.map(p=>'<option>'+esc(p.pool_id||p.id)+'</option>').join('')+'</select></div><div class="fgroup"><label>Amount</label><input id="rb_amt"></div></div><button onclick="post(\'/api/v1/pools/\'+val(\'rb_pa\')+\'/allocate\',{amount:val(\'rb_amt\')}).then(render)">Allocate</button>');
out+=card('Release from pool','<div class="form-row"><div class="fgroup"><label>Pool</label><select id="rb_pr">'+pools.map(p=>'<option>'+esc(p.pool_id||p.id)+'</option>').join('')+'</select></div><div class="fgroup"><label>Amount</label><input id="rb_ramt"></div></div><button class="btn-danger" onclick="post(\'/api/v1/pools/\'+val(\'rb_pr\')+\'/release\',{amount:val(\'rb_ramt\')}).then(render)">Release</button>');
out+='</div>';return out;}};

/* ---------------- PORTFOLIO ---------------- */
V['/portfolio']={title:'Portfolio View',sub:'Consolidated positions across entities, domains and currencies',
render:async()=>{const r=await api('/api/v1/positions');const d=r.body||{};
return degraded(d.degraded)+'<div class="grid">'+card('Positions (omega10)',raw(d.positions||d))+card('Consolidation (foundation)',raw(d.consolidation||{}))+card('Accounts',tbl(d.accounts||[]))+'</div>';}};

/* ---------------- RISK ---------------- */
V['/risk-score']={title:'Risk Scoring',sub:'Omega-30 liquidity risk, concentration and efficiency posture',
render:async()=>{const r=await api('/api/v1/risk');const d=r.body||{};
return degraded(d.degraded)+'<div class="grid">'+card('Liquidity risk report',raw(d))+card('Concentration',raw(d.concentration||d.concentrations||{}))+'</div>';}};

/* ---------------- ALERTS ---------------- */
V['/alerts']={title:'AI Alerts',sub:'Early-warning evaluation and breach detection',
render:async()=>{
let out='<div class="grid">';
out+=card('Early-warning scan','<div class="form-row"><div class="fgroup"><label>Currency</label><input id="al_ccy" value="USD"></div><div class="fgroup"><label>Opening</label><input id="al_op" value="0"></div><div class="fgroup"><label>Floor</label><input id="al_fl" value="0"></div></div><div class="fgroup"><label>Events JSON</label><textarea id="al_ev" rows="3">[]</textarea></div><button onclick="post(\'/api/v1/intelligence/early-warning\',{currency:val(\'al_ccy\')||\'USD\',opening:val(\'al_op\')||\'0\',floor:val(\'al_fl\')||\'0\',events:JSON.parse(val(\'al_ev\')||\'[]\')}).then(r=>document.getElementById(\'al_r\').innerHTML=raw(r.body))">Evaluate alerts</button><div id="al_r"></div>');
out+=card('Omega-30 breaches','<div class="fgroup"><label>Body (JSON)</label><textarea id="br_b" rows="3">{}</textarea></div><button onclick="post(\'/api/v1/analyze/liqrisk:breaches\',JSON.parse(val(\'br_b\')||\'{}\')).then(r=>document.getElementById(\'br_r\').innerHTML=raw(r.body))">Detect breaches</button><div id="br_r"></div>');
out+='</div>';return out;}};

/* ---------------- REPORTING ---------------- */
V['/reporting']={title:'Reporting',sub:'Analysis history and estate reports',
render:async()=>{const[h,m]=await Promise.all([api('/api/v1/history'),api('/api/v1/models')]);
return degraded((m.body||{}).degraded)+'<div class="grid">'+card('TOS analysis history',raw(h.body))+card('Engine reports',raw(m.body))+'</div>';}};

/* ---------------- AUDIT ---------------- */
V['/audit']={title:'Audit',sub:'Every upstream call this dashboard has made — reads and writes',
render:async()=>{const r=await api('/api/v1/audit');const d=r.body||{};
const rows=(d.entries||[]).map(e=>({ts:(e.ts||'').slice(11,19),actor:e.actor,action:e.action,source:e.source,method:e.method,path:e.path,status:e.status}));
return card('Call ledger ('+(d.count||0)+')',tbl(rows))+card('Raw trail',raw(d.entries||[]));}};

/* ---------------- router ---------------- */
async function render(){
  const path=location.pathname;
  document.querySelectorAll('[data-nav]').forEach(a=>a.classList.toggle('active',a.getAttribute('href')===path));
  const v=V[path]||V['/'];
  const main=$('#main');
  try{const html=await v.render();main.innerHTML='<h1 class="pagetitle">'+esc(v.title)+'</h1><div class="pagesub">'+esc(v.sub)+'</div>'+html;}
  catch(e){main.innerHTML='<div class="degraded">View error: '+esc(e.message)+'</div>';}
}
document.querySelectorAll('[data-nav]').forEach(a=>a.addEventListener('click',e=>{e.preventDefault();history.pushState(null,'',a.getAttribute('href'));render();}));
window.addEventListener('popstate',render);
function updateClock(){const n=new Date();document.getElementById('live-clock').textContent=n.toUTCString().slice(17,25)+' UTC';}
setInterval(updateClock,1000);updateClock();
loadSources();render();
</script>
</body>
</html>"""


def render_shell() -> str:
    return TEMPLATE
