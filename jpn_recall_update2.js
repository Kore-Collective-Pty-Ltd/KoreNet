const fs=require('fs'),https=require('https');const{Connection,Request,TYPES}=require('tedious');
const TENANT=process.env.AZURE_TENANT_ID,CLIENT_ID=process.env.AZURE_CLIENT_ID,FED=process.env.AZURE_FEDERATED_TOKEN_FILE;
const recalls={
 'INTL-SMBC-D622C3D96FB14269':{mt199RecallId:'MT199-RECALL-MF-20261219-001',swiftMessageId:'19122603/01140001-348e-7d30-3e33-adc73fcdbc0a',tx:'TX-202612191529026998'},
 'INTL-SMBC-C9B36F0876F1423E':{mt199RecallId:'MT199-RECALL-KT-20261219-001',swiftMessageId:'19122603/01140001-3488-85d6-1d9a-81f93b15ce53',tx:'TX-202612191529033198'},
};
function tok(){return new Promise((res,rej)=>{const a=fs.readFileSync(FED,'utf8').trim();const b=new URLSearchParams({client_id:CLIENT_ID,client_assertion:a,client_assertion_type:'urn:ietf:params:oauth:client-assertion-type:jwt-bearer',scope:'https://database.windows.net/.default',grant_type:'client_credentials'}).toString();const r=https.request({hostname:'login.microsoftonline.com',path:`/${TENANT}/oauth2/v2.0/token`,method:'POST',headers:{'Content-Type':'application/x-www-form-urlencoded','Content-Length':Buffer.byteLength(b)}},x=>{let d='';x.on('data',c=>d+=c);x.on('end',()=>res(JSON.parse(d)))});r.on('error',rej);r.write(b);r.end()})}
function bind(q,p){for(const[k,v]of Object.entries(p||{}))q.addParameter(k,TYPES.NVarChar,String(v))}
function ex(c,s,p){return new Promise((res,rej)=>{const r=new Request(s,e=>e?rej(e):res());bind(r,p);c.execSql(r)})}
function q(c,s,p){return new Promise((res,rej)=>{const rows=[];const r=new Request(s,e=>e?rej(e):res(rows));bind(r,p);r.on('row',x=>{const o={};x.forEach(y=>o[y.metadata.colName]=y.value);rows.push(o)});c.execSql(r)})}
(async()=>{const t=await tok();const c=new Connection({server:'korenet-sql-san-prod.database.windows.net',authentication:{type:'azure-active-directory-access-token',options:{token:t.access_token}},options:{database:'KoreNetProd',encrypt:true}});
await new Promise((res,rej)=>{c.on('connect',res);c.on('error',rej);c.connect()});
for(const[pid,rec]of Object.entries(recalls)){
 const rows=await q(c,'SELECT metadata FROM fabric.settlement_transactions WHERE payment_id=@p',{p:pid});
 if(!rows.length){console.log('MISSING',pid);continue}
 let md=rows[0].metadata;if(typeof md==='string')md=JSON.parse(md);
 md.mt199Recall={...md.mt199Recall,status:'TRANSMITTED',swiftMessageId:rec.swiftMessageId,transmittedAt:'2026-12-19T15:29:18Z',note:'MT199 cancellation notice transmitted via SWIFT notice channel; awaiting ABN AMRO RJCT/ACCC confirmation'};
 await ex(c,'UPDATE fabric.settlement_transactions SET metadata=@m WHERE payment_id=@p',{m:JSON.stringify(md),p:pid});
 console.log('UPDATED',pid,'->',rec.swiftMessageId);
}
c.close()})().catch(e=>{console.error('FAIL',e.message||e);process.exit(1)});
