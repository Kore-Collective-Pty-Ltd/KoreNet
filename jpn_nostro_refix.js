const fs=require('fs'),https=require('https');const{Connection,Request,TYPES}=require('tedious');
const TENANT=process.env.AZURE_TENANT_ID,CLIENT_ID=process.env.AZURE_CLIENT_ID,FED=process.env.AZURE_FEDERATED_TOKEN_FILE;
const OLD='CSRB-EUR-ALLOC-001', NEW='SMBC-SOV-PERPETUAL-F61C0A2E';
const TXNS=['JPN-SWEEP-MARINE-FOUNDATION-100T-SMBCNODE-20261219','JPN-SWEEP-KUOCHI-TSUDA-100T-SMBCNODE-20261219'];
function tok(){return new Promise((res,rej)=>{const a=fs.readFileSync(FED,'utf8').trim();const b=new URLSearchParams({client_id:CLIENT_ID,client_assertion:a,client_assertion_type:'urn:ietf:params:oauth:client-assertion-type:jwt-bearer',scope:'https://database.windows.net/.default',grant_type:'client_credentials'}).toString();const r=https.request({hostname:'login.microsoftonline.com',path:`/${TENANT}/oauth2/v2.0/token`,method:'POST',headers:{'Content-Type':'application/x-www-form-urlencoded','Content-Length':Buffer.byteLength(b)}},x=>{let d='';x.on('data',c=>d+=c);x.on('end',()=>res(JSON.parse(d)))});r.on('error',rej);r.write(b);r.end()})}
function bind(q,p){for(const[k,v]of Object.entries(p||{}))q.addParameter(k,TYPES.NVarChar,String(v))}
function ex(c,s,p){return new Promise((res,rej)=>{const r=new Request(s,e=>e?rej(e):res());bind(r,p);c.execSql(r)})}
function q(c,s,p){return new Promise((res,rej)=>{const rows=[];const r=new Request(s,e=>e?rej(e):res(rows));bind(r,p);r.on('row',x=>{const o={};x.forEach(y=>o[y.metadata.colName]=y.value);rows.push(o)});c.execSql(r)})}
(async()=>{const t=await tok();const c=new Connection({server:'korenet-sql-san-prod.database.windows.net',authentication:{type:'azure-active-directory-access-token',options:{token:t.access_token}},options:{database:'KoreNetProd',encrypt:true}});
await new Promise((res,rej)=>{c.on('connect',res);c.on('error',rej);c.connect()});
for(const tx of TXNS){
 const n=await ex(c,"UPDATE fabric.nostro_ledger SET nostro_ref=@new WHERE txn_id=@tx AND direction='DEBIT' AND nostro_ref=@old",{tx,old:OLD,new:NEW});
 const m=await ex(c,"UPDATE fabric.nostro_ledger SET mirror_ref=@new WHERE txn_id=@tx AND direction='CREDIT' AND mirror_ref=@old",{tx,old:OLD,new:NEW});
 console.log(tx,'debit-ref rows:',JSON.stringify(n),'credit-mirror rows:',JSON.stringify(m));
}
const rows=await q(c,"SELECT txn_id,direction,status,nostro_ref,mirror_ref FROM fabric.nostro_ledger WHERE txn_id LIKE 'JPN-SWEEP%' ORDER BY txn_id,direction");
rows.forEach(r=>console.log(JSON.stringify(r)));
c.close()})().catch(e=>{console.error('FAIL',e.message||e);process.exit(1)});
