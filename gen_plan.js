const fs=require('fs');
const K='C:/Code/KoreNetFinal/KoreNet/';
const plan=JSON.parse(fs.readFileSync(K+'plan.json','utf8'));
const vaults=JSON.parse(fs.readFileSync(K+'all_vaults.json','utf8'));
const vmap=new Map(vaults.map(v=>[v.Id,v.Currency]));
const bindings=JSON.parse(fs.readFileSync(K+'bindings_p1.json','utf8'));
const have=new Set(bindings.map(b=>b.node_id+'|'+b.vault_id+'|'+b.currency));
const PERMS='["READ_LEDGER", "READ_BALANCE", "RECONCILE", "PUBLISH_LEDGER_EVENT"]';
const POL='{"evidence": "UNVERIFIED_AT_BANK", "policy": "FAIL_CLOSED"}';
const stmts=[],envs=[],summary=[];
for(const o of plan){
  const slug=o.bank.toLowerCase();
  const bankId=o.bic||o.bank;
  const cands=[[o.vault,vmap.get(o.vault)||'ZAR','primary'],['LISAZAJJ_CORRIDOR','ZAR','mirror']];
  for(const c of cands){
    const vid=c[0],cur=c[1];
    if(have.has(o.nodeId+'|'+vid+'|'+cur))continue;
    const sc=vid.toLowerCase().replace(/[^a-z0-9]+/g,'-').replace(/^-|-$/g,'');
    const q=s=>"'"+String(s).replace(/'/g,"''")+"'";
    stmts.push("IF NOT EXISTS (SELECT 1 FROM railsync.bank_vault_binding WHERE node_id="+q(o.nodeId)+" AND vault_id="+q(vid)+" AND currency="+q(cur)+") INSERT INTO railsync.bank_vault_binding (binding_id,node_id,bank_id,vault_id,account_context,currency,environment,ledger_reference,shadow_reference,settlement_context,permissions,reconciliation_policy,granted_at) VALUES (NEWID(),"+q(o.nodeId)+","+q(bankId)+","+q(vid)+",NULL,"+q(cur)+",'production',"+q(vid)+","+q(slug+"-supernode-inbox")+","+q(sc)+","+q(PERMS)+","+q(POL)+",SYSUTCDATETIME());");
  }
  if(o.endpoint){
    envs.push('kubectl set env deploy/'+o.dep+' -n '+o.ns+' FNB_VAULT_REFERENCE='+o.vault+' FNB_API_BASE='+o.endpoint+' FNB_ENDPOINT_ENVIRONMENT=production');
  }else{
    envs.push('kubectl set env deploy/'+o.dep+' -n '+o.ns+' FNB_VAULT_REFERENCE='+o.vault);
  }
  summary.push(o.dep+' | '+o.nodeId+' | '+o.vault+' | '+(o.endpoint||'NONE'));
}
fs.writeFileSync(K+'bind_inserts.sql',stmts.join('\n'));
fs.writeFileSync(K+'set_envs.sh',envs.join('\n')+'\n');
fs.writeFileSync(K+'plan_summary.txt',summary.join('\n'));
console.log('inserts:',stmts.length,'envs:',envs.length);
