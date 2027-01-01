import React,{useEffect,useState} from "react";
import {createRoot} from "react-dom/client";
import {standards,capabilities,domains,validateSnapshot,domainObservations,editionOverlays,assuranceTargets,trainingTarget,resolveCombinedProfile,resolveRolloutScope,validateExecutionRead} from "./catalog.mjs";
import omega7777 from "./omega7777-profile.json";
import "./style.css";

const campaigns=[{name:"ESSL",code:"ESSL",description:"Scenario modeling, assumptions, risk overlays and simulation evidence."},{name:"ALIE",code:"ALIE",description:"Liquidity intelligence, forecasting and independently reconciled funding indicators."},{name:"Reality Creation Engine",code:"RCE",description:"Objectives, hypotheses, interventions, dependencies and measurable outcomes."},{name:"Control Tower",code:"CONTROL",description:"Unified campaign lifecycle, mission delivery, approvals and evidence."}];
const color=s=>s==="RESPONSE_RECEIVED"?"observed":s==="UNAVAILABLE"||s==="ERROR"?"bad":"muted";
function SourceTable({data}){
  return <div className="table"><div className="th"><span>Control-plane source</span><span>Reported state</span></div>{data.length?data.map(s=><div className="tr" key={s.name}><span>{s.name}{s.evidenceDigest&&<small title={s.evidenceDigest}> · evidence digest</small>}</span><span className={"state "+color(s.status)}>{s.status}</span></div>):<div className="tr">No source observations available.</div>}</div>
}
function CombinedProfilePanel(){
  const[identifier,setIdentifier]=useState("ACTIONS777");
  const selected=resolveCombinedProfile(omega7777,identifier);
  const isExpanded=selected.id===omega7777.expanded.id;
  return <section aria-labelledby="combined-title">
    <h2 id="combined-title">Omega7777 combined profile</h2>
    <div className="empty">
      <label htmlFor="combined-profile-select">Target profile</label>{" "}
      <select id="combined-profile-select" className="navSearch" value={identifier} onChange={e=>setIdentifier(e.target.value)}>
        <option value="OMEGA7777">Omega7777</option><option value="SKILLS777">Skills777</option><option value="TIERS777">Tiers777</option><option value="ACTIONS777">Actions777</option>
      </select>
      <p>{selected.id} · {selected.status}</p>
      <p>{omega7777.base.portalSurfaces.length} named portals · {omega7777.base.estateFamilies.length} estate families in scope. Runtime and certification not verified.</p>
      {omega7777.base.groups.filter(g=>!selected.members||selected.id===g.id).map(g=><details key={g.id}><summary>{g.displayName} ({g.members.length})</summary><p>{g.classification}</p><p>{g.members.join(" · ")}</p></details>)}<p>Registry reconciliation is required for exhaustive coverage, including restricted and retired members.</p>
      <details><summary>Estate families ({omega7777.base.estateFamilies.length})</summary><p>{omega7777.base.estateFamilies.map(f=>f.name).join(" · ")}</p></details>
      {isExpanded&&<><h3>Actions777 engineering acceptance targets</h3><div className="table">{selected.targets.map(t=><div className="tr" key={t.id}><div><strong>{t.name}</strong><p>{t.evidence}</p></div><span className="state muted">{t.state}</span></div>)}</div></>}
      <p>Canonical variant enumeration is required. No label grants authority or activates a variant, training run or financial operation.</p>
    </div>
  </section>;
}
function ExecutionPanel({data}){
 const e=data?.execution??validateExecutionRead(null);
 const fields=[["Delegated read",e.delegatedRead],["Delegated write",e.delegatedWrite],["Delegated execute",e.delegatedExecute],["Execution configuration",e.configuration],["Bob transport and runbook registry",e.transportAndRegistry],["Operator resource entitlement",e.operatorEntitlement],["Dedicated execution binding",e.dedicatedExecutionBinding],["PNR preflight",e.pnrPreflight],["Signed approval",e.signedApproval],["Financial execution",e.financialExecution]];
 return <section><h2>Execution & entitlements</h2><p>Scope presence and transport readiness do not authorize operations. This portal only displays the gateway's read-only evidence.</p><div className="table">{fields.map(([name,status])=><div className="tr" key={name}><strong>{name}</strong><span className="state muted">{status}</span></div>)}</div><h3>Registered operational runbooks</h3><div className="table">{e.runbooks.length?e.runbooks.map(r=><div className="tr" key={r.id}><span>{r.id}</span><span className="state muted">{r.registryExecutable?"REGISTRY EXECUTABLE":"NOT READY"}</span></div>):<p>No authenticated runbook observations.</p>}</div><p>Correlation: {data?.correlationId||"Not observed"} · Source time: {data?.observedAt||"Not observed"}</p>{e.readinessDigest&&<p>Readiness evidence digest: <code>{e.readinessDigest}</code></p>}{e.requirementsDigest&&<p>Requirements evidence digest: <code>{e.requirementsDigest}</code></p>}</section>;
}
function RolloutPanel(){
 const [kind,setKind]=useState("ESTATE"),[id,setId]=useState(""),[filter,setFilter]=useState("");
 const items=[...omega7777.base.estateFamilies,...omega7777.base.portalSurfaces];
 const uniqueItems=items.filter((x,i)=>items.findIndex(y=>y.id===x.id)===i&&items.filter(y=>y.id===x.id).length===1);
 let plan=null;try{plan=resolveRolloutScope(omega7777,"ACTIONS777",{kind,id});}catch{}
 return <section><h2>Actions777 rollout</h2><div className="empty"><label htmlFor="rollout-scope">Scope </label><select id="rollout-scope" className="navSearch" value={kind} onChange={e=>setKind(e.target.value)}><option value="ESTATE">All estates and fleets</option><option value="ITEM">Single declared item</option></select>{kind==="ITEM"&&<select aria-label="Rollout target" className="navSearch" value={id} onChange={e=>setId(e.target.value)}><option value="">Select a target</option>{uniqueItems.map(i=><option value={i.id} key={i.id}>{i.name}</option>)}</select>}<p>Target catalogue only — no runtime enumeration, dispatch, entitlement, certification or deployment is inferred.</p><input className="navSearch" aria-label="Filter rollout targets" placeholder="Find estate family or portal" value={filter} onChange={e=>setFilter(e.target.value)}/><p>{plan?plan.targets.length+" declared entries in scope":"Select a specific item"}</p><div className="table">{plan?.targets.filter(t=>t.name.toLowerCase().includes(filter.toLowerCase())).map((t,i)=><div className="tr" key={t.id+":"+i}><strong>{t.name}</strong><span className="state muted">{t.state}</span></div>)}</div></div></section>;
}
function App(){
  const[tab,setTab]=useState("overview"),[filter,setFilter]=useState(""),[data,setData]=useState(null),[error,setError]=useState(""),[busy,setBusy]=useState(false),[stamp,setStamp]=useState("");
  async function refresh(){setBusy(true);setError("");try{
    const response=await fetch("/api/control-tower/snapshot",{credentials:"include",headers:{Accept:"application/json"},cache:"no-store"});
    if(!response.ok)throw Error("Source unavailable: HTTP "+response.status);
    setData(validateSnapshot(await response.json()));setStamp(new Date().toISOString());
  }catch(e){setData(null);setStamp("");setError(e.message)}finally{setBusy(false)}}
  useEffect(()=>{refresh()},[]);
  const selected=domains.find(d=>d.id===tab),nav=domains.filter(d=>d.name.toLowerCase().includes(filter.toLowerCase())),sections=data?.sections??[],missing=data?.convergence?.missing??[];
  return <div className="app"><aside><div className="logo"><span className="mark">Ω</span><div><strong>KORENET</strong><small>ONEKORE · KOREONE</small></div></div>
    <div className="sideLabel">CONTROL TOWER</div><button className={tab==="overview"?"active":""} aria-current={tab==="overview"?"page":undefined} onClick={()=>setTab("overview")}>Overview</button>
    <button className={tab==="signals"?"active":""} aria-current={tab==="signals"?"page":undefined} onClick={()=>setTab("signals")}>Live Signals</button>
    <button className={tab==="execution"?"active":""} onClick={()=>setTab("execution")}>Execution & Entitlements</button><button className={tab==="rollout"?"active":""} onClick={()=>setTab("rollout")}>Estate Rollout</button><input className="navSearch" aria-label="Search command domains" placeholder="Find command…" value={filter} onChange={e=>setFilter(e.target.value)}/>
    <nav aria-label="Command domains">{nav.map(d=><button key={d.id} className={tab===d.id?"active":""} aria-current={tab===d.id?"page":undefined} onClick={()=>setTab(d.id)}>{d.name}</button>)}</nav>
    <div className="sideFoot">OMEGA SUPREME / OMNIFINAL<br/>Evidence-gated operations</div></aside>
    <main><header><div><div className="eyebrow">OMEGA7777 · QUANTUM NEXUS TOTALITY</div><h1>Control Tower <span className="accent">/ {selected?.name??(tab==="signals"?"Live Signals":tab==="execution"?"Execution & Entitlements":tab==="rollout"?"Estate Rollout":"Overview")}</span></h1><p>Universal · Omniversal · World Expert · Advanced Enterprise</p></div><div className="headerRight"><span className="pill">{data?"SNAPSHOT RECEIVED":"NOT VERIFIED"}</span><button className="refresh" onClick={refresh} disabled={busy}>{busy?"Checking…":"↻ Refresh"}</button></div></header>
    {error&&<div role="alert" className="error">Live gateway observations unavailable: {error}. No substitute data shown.</div>}
    {tab==="overview"?<><div className="kpis"><article><label>Command domains</label><strong>{domains.length}</strong><small>Configured catalogue</small></article><article><label>Reported sources</label><strong>{data?sections.filter(s=>s.status==="RESPONSE_RECEIVED").length:"—"}</strong><small>Not a readiness assessment</small></article><article><label>Unavailable sources</label><strong>{data?sections.filter(s=>s.status!=="RESPONSE_RECEIVED").length:"—"}</strong><small>Never inferred as PASS</small></article><article><label>Missing MCP registrations</label><strong>{data?.convergence?missing.length:"—"}</strong><small>Catalogue parity only</small></article></div>
    <CombinedProfilePanel/><h2>Unified standards</h2><div className="standards">{standards.map(s=><article key={s.id}><div className="tier">{s.name}</div><h3>{s.edition}</h3><p>{s.scope}</p></article>)}</div>
    <h2>Edition overlays and assurance targets</h2><div className="empty"><p>{editionOverlays.join(" · ")}</p><p>{assuranceTargets.join(" · ")} — not assessed.</p><p>Training: {trainingTarget.target} · {trainingTarget.status}. Target profile is not certification or permission.</p></div><h2>Capability catalogue</h2><div className="capabilities">{capabilities.map(c=><article key={c.id}><h3>{c.name}</h3><p>{c.scope}</p></article>)}</div>
    <h2>Command domains</h2><div className="domainGrid">{domains.map(d=><button className="domain" key={d.id} onClick={()=>setTab(d.id)}><strong>{d.name}</strong><span>{d.scope}</span></button>)}</div>
    </>:tab==="execution"?<ExecutionPanel data={data}/>:tab==="rollout"?<RolloutPanel/>:tab==="signals"?<><h2>Gateway source observations</h2><SourceTable data={sections}/><h2>Missing registrations</h2><div className="tags">{data?.convergence?(missing.length?missing.map(x=><span className="tag" key={x}>{x}</span>):"None reported in snapshot"):"Not verified"}</div></>:selected?<><article className="empty"><h2>{selected.name}</h2><p>{selected.scope}</p><p>Catalogue configured; execution and certification are not asserted. Related observations are informational and do not establish capability readiness.</p></article>
    {selected.id==="campaigns"&&<><h2>Campaign architecture</h2><div className="campaigns">{campaigns.map(c=><article key={c.code}><span className="tag">{c.code}</span><h3>{c.name}</h3><p>{c.description}</p><small>Configured lane · lifecycle unverified</small></article>)}</div></>}
    <h2>Related source observations</h2><SourceTable data={domainObservations(selected,data)}/>
    {selected.id==="omnifinal"&&<div className="empty finality"><h2>Independent assurance</h2><p>Chain commitments, bank authorization, posting, authenticated receipts and ledger reconciliation require separate evidence. No source-health response or local record establishes a settled transfer or available balance.</p></div>}
    {selected.id==="koreone"&&<div className="empty"><p>Internal credential visibility is distinct from statutory identity documents, international recognition and legal diplomatic status.</p></div>}
    </>:null}<footer>Snapshot received by browser: {stamp||"not available"} · Standards are design scope, not verified certification · No payment execution</footer></main></div>;
}
createRoot(document.getElementById("root")).render(<App/>);
