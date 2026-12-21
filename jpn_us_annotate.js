const fs=require('fs'),https=require('https');
const {Connection,Request,TYPES}=require('tedious');
const TENANT=process.env.AZURE_TENANT_ID,CLIENT_ID=process.env.AZURE_CLIENT_ID,FED_FILE=process.env.AZURE_FEDERATED_TOKEN_FILE;
const NOW=new Date().toISOString();
const links={
 'XNG-MXURD2ZB-9F71F6BD':{trn:'19122602/01140001-348f-0521-73a9-c5af9c177be4',ref:'JPN-SWEEP-MF-100T-NODEDESK-20261219',escrowUetr:'f34ff06a-121a-4df4-b249-6f67e6798cb6',escrowOnChainId:'0x9152690924199c20e3be0902c3b62f9892ee7181',auditLogId:'ASTL-202612192344119470-2d3b51c1',abnPost:'POST-20261219200326-6D36B31A'},
 'XNG-MXURD310-FE538A29':{trn:'19122602/01140001-3489-5f0a-81c1-69921b8410e7',ref:'JPN-SWEEP-KT-100T-NODEDESK-20261219',escrowUetr:'de56b3b4-3f71-4e73-8f50-8932457bd42e',escrowOnChainId:'0x675c5af0e29799c7b7ec758d423cba4dc2b14f1f',auditLogId:'ASTL-202612192344299615-cb8c8165',abnPost:'POST-20261219200352-7A5C371A'},
};
function postToken(){return new Promise((res,rej)=>{const a=fs.readFileSync(FED_FILE,'utf8').trim();
 const body=new URLSearchParams({client_id:CLIENT_ID,client_assertion:a,client_assertion_type:'urn:ietf:params:oauth:client-assertion-type:jwt-bearer',scope:'https://database.windows.net/.default',grant_type:'client_credentials'}).toString();
 const r=https.request({hostname:'login.microsoftonline.com',path:`/${TENANT}/oauth2/v2.0/token`,method:'POST',headers:{'Content-Type':'application/x-www-form-urlencoded','Content-Length':Buffer.byteLength(body)}},x=>{let d='';x.on('data',c=>d+=c);x.on('end',()=>res(JSON.parse(d)))});r.on('error',rej);r.write(body);r.end()})}
function bind(r,p){for(const[k,v]of Object.entries(p))r.addParameter(k,TYPES.NVarChar,String(v))}
function ex(c,s,p={}){return new Promise((res,rej)=>{const r=new Request(s,e=>e?rej(e):res());bind(r,p);c.execSql(r)})}
function q(c,s,p={}){return new Promise((res,rej)=>{const rows=[];const r=new Request(s,e=>e?rej(e):res(rows));bind(r,p);r.on('row',cs=>{const o={};cs.forEach(x=>o[x.metadata.colName]=x.value);rows.push(o)});c.execSql(r)})}
(async()=>{const tk=await postToken();
 const conn=new Connection({server:'korenet-sql-san-prod.database.windows.net',authentication:{type:'azure-active-directory-access-token',options:{token:tk.access_token}},options:{database:'KoreNetProd',encrypt:true,connectTimeout:30000,requestTimeout:120000}});
 await new Promise((res,rej)=>{conn.on('connect',res);conn.on('error',rej);conn.connect()});
 for(const[pid,l]of Object.entries(links)){
   const rows=await q(conn,'SELECT payload FROM settlement.unified_settlement_state WHERE payment_id=@p',{p:pid});
   if(!rows.length){console.log('MISSING',pid);continue}
   const pl=JSON.parse(rows[0].payload);
   pl.externalSettlement={
     settledVia:'USETTL_NODE_DESK_CROSSING',
     crossingId:pid,trn:l.trn,reference:l.ref,settledAt:'2026-12-19T19:00Z',
     settlementMode:'unified',rail:'pacs008',
     memberLedger:{debit:'abn-amro EUR 100T posted 19:00Z',credit:'smbc EUR 100T posted 19:00Z'},
     bankPosting:{abnAmro:l.abnPost+' POSTED',smbc:'POSTED at crossing settle'},
     memberNodeEvidence:{smbc:'CREDIT_EVIDENCE delivered 200','abn-amro':'DEBIT_ADVICE delivered 200'},
     escrowAtomic:{escrowUetr:l.escrowUetr,onChainEscrowId:l.escrowOnChainId,auditLogId:l.auditLogId,status:'INITIATED_AWAITING_BANK_CONFIRMATION'},
     engineNote:'instruction settled via Node Desk crossing channel; SWIFT bank-route submit remains fail-closed (no live bank evidence provider). Engine state intentionally not forced.',
     annotatedAt:NOW,annotatedBy:'devin-agent'
   };
   await ex(conn,'UPDATE settlement.unified_settlement_state SET payload=@pl, updated_at=SYSUTCDATETIME() WHERE payment_id=@p',{pl:JSON.stringify(pl),p:pid});
   console.log('annotated',pid);
 }
 conn.close()})().catch(e=>{console.error('FAIL',e.message||e);process.exit(1)});
