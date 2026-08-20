const panelButtons=[...document.querySelectorAll('[data-panel]')];
const panelTitle=document.getElementById('panelTitle');
const panelState=document.getElementById('panelState');
const panelData=document.getElementById('panelData');
const proposalWorkspace=document.getElementById('proposalWorkspace');
const correlationValue=document.getElementById('correlationValue');
let activePanel='markets';

function renderValue(value){
  if(Array.isArray(value)&&value.length&&value.every(item=>item&&typeof item==='object'&&!Array.isArray(item))){
    const columns=[...new Set(value.flatMap(Object.keys))];
    return `<table><thead><tr>${columns.map(c=>`<th>${escapeHtml(c)}</th>`).join('')}</tr></thead><tbody>${value.map(row=>`<tr>${columns.map(c=>`<td>${escapeHtml(row[c]??'')}</td>`).join('')}</tr>`).join('')}</tbody></table>`;
  }
  if(value&&typeof value==='object'){
    const records=value.records||value.items||value.data;
    if(Array.isArray(records))return renderValue(records);
  }
  return `<pre class="json-view">${escapeHtml(JSON.stringify(value,null,2))}</pre>`;
}
function escapeHtml(value){return String(value).replace(/[&<>'"]/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;',"'":'&#39;','"':'&quot;'}[c]));}
async function loadPanel(){
  panelState.hidden=false;panelState.className='panel-state';panelState.innerHTML='<div class="loading-line"></div><p>Loading verified upstream records</p>';panelData.hidden=true;proposalWorkspace.hidden=activePanel!=='mint-proposals'&&activePanel!=='settlement';
  try{
    const response=await fetch(`/api/panels/${encodeURIComponent(activePanel)}`,{headers:{Accept:'application/json'}});const body=await response.json();correlationValue.textContent=body.correlationId||'Unavailable';
    if(!response.ok){throw new Error(body.reason||body.error||'UPSTREAM_UNAVAILABLE');}
    panelState.hidden=true;panelData.hidden=false;panelData.innerHTML=renderValue(body.data);
  }catch(error){panelState.classList.add('unavailable');panelState.innerHTML=`<strong>Panel unavailable</strong><p>${escapeHtml(error.message)}</p>`;}
}
panelButtons.forEach(button=>button.addEventListener('click',()=>{panelButtons.forEach(item=>item.classList.remove('active'));button.classList.add('active');activePanel=button.dataset.panel;panelTitle.textContent=button.textContent.trim().replace(/^\d+/,'').trim();loadPanel();}));
document.getElementById('refreshPanel').addEventListener('click',loadPanel);
document.getElementById('proposalForm').addEventListener('submit',async event=>{event.preventDefault();const form=event.currentTarget;const action=document.getElementById('proposalAction').value;const payload=Object.fromEntries(new FormData(form));const target=document.getElementById('proposalResult');target.hidden=false;target.textContent='Submitting approval proposal';try{const response=await fetch(`/api/proposals/${encodeURIComponent(action)}`,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(payload)});const body=await response.json();if(!response.ok)throw new Error(body.error||'PROPOSAL_FAILED');target.textContent=`${body.status} · ${body.proposalId} · not executed`;correlationValue.textContent=body.correlationId;}catch(error){target.textContent=`Proposal rejected · ${error.message}`;}});
fetch('/readyz').then(r=>r.json()).then(body=>{const configured=Array.isArray(body.configuredPanels)?body.configuredPanels.length:0;const ready=body.ready===true||body.status==='healthy';document.getElementById('systemState').textContent=ready?`${configured}/${panelButtons.length} upstreams configured`:'Service unavailable';}).catch(()=>{document.getElementById('systemState').textContent='Readiness unavailable';});
loadPanel();
