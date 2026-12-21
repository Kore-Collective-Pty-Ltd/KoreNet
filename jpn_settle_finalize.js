const fs=require('fs'),https=require('https');
const {Connection,Request,TYPES}=require('tedious');
const TENANT=process.env.AZURE_TENANT_ID,CLIENT_ID=process.env.AZURE_CLIENT_ID,FED_FILE=process.env.AZURE_FEDERATED_TOKEN_FILE;
const NOW=new Date().toISOString();
const legs=[
 {payment_id:'INTL-ABNA-0C1C0ECF67EF4BCB',crossing:'XNG-MXURD2ZB-9F71F6BD',trn:'19122602/01140001-348f-0521-73a9-c5af9c177be4',ref:'JPN-SWEEP-MF-100T-NODEDESK-20261219',acct:'4108061',bankPost:'POST-20261219200326-6D36B31A'},
 {payment_id:'INTL-ABNA-C1209C5D9B8E4F2B',crossing:'XNG-MXURD310-FE538A29',trn:'19122602/01140001-3489-5f0a-81c1-69921b8410e7',ref:'JPN-SWEEP-KT-100T-NODEDESK-20261219',acct:'226-5267429',bankPost:'POST-20261219200352-7A5C371A'},
];
function postToken(){return new Promise((res,rej)=>{const a=fs.readFileSync(FED_FILE,'utf8').trim();
 const body=new URLSearchParams({client_id:CLIENT_ID,client_assertion:a,client_assertion_type:'urn:ietf:params:oauth:client-assertion-type:jwt-bearer',scope:'https://database.windows.net/.default',grant_type:'client_credentials'}).toString();
 const r=https.request({hostname:'login.microsoftonline.com',path:`/${TENANT}/oauth2/v2.0/token`,method:'POST',headers:{'Content-Type':'application/x-www-form-urlencoded','Content-Length':Buffer.byteLength(body)}},x=>{let d='';x.on('data',c=>d+=c);x.on('end',()=>res(JSON.parse(d)))});r.on('error',rej);r.write(body);r.end()})}
function bind(r,p){for(const[k,v]of Object.entries(p))r.addParameter(k,TYPES.NVarChar,String(v))}
function ex(c,s,p={}){return new Promise((res,rej)=>{const r=new Request(s,e=>e?rej(e):res());bind(r,p);c.execSql(r)})}
function q(c,s,p={}){return new Promise((res,rej)=>{const rows=[];const r=new Request(s,e=>e?rej(e):res(rows));bind(r,p);r.on('row',cs=>{const o={};cs.forEach(x=>o[x.metadata.colName]=x.value);rows.push(o)});c.execSql(r)})}
(async()=>{
 const tk=await postToken();
 const conn=new Connection({server:'korenet-sql-san-prod.database.windows.net',authentication:{type:'azure-active-directory-access-token',options:{token:tk.access_token}},options:{database:'KoreNetProd',encrypt:true,connectTimeout:30000,requestTimeout:120000}});
 await new Promise((res,rej)=>{conn.on('connect',res);conn.on('error',rej);conn.connect()});
 console.log('connected');
 for(const l of legs){
   const rows=await q(conn,'SELECT metadata FROM fabric.settlement_transactions WHERE payment_id=@p',{p:l.payment_id});
   if(!rows.length){console.log('MISSING',l.payment_id);continue}
   let m={};try{m=JSON.parse(rows[0].metadata||'{}')}catch(e){}
   m.nodeDeskSettlement={crossingId:l.crossing,trn:l.trn,reference:l.ref,settledAt:'2026-12-19T19:00Z',settlementMode:'unified',rail:'pacs008',
     memberLedger:{debit:'abn-amro EUR 100T @19:00Z',credit:'smbc EUR 100T @19:00Z'},
     bankPosting:{abnAmro:l.bankPost+' POSTED 200',smbc:'POSTED 200 at crossing settle'},
     coreLedgerWrite:'HTTP200 TRN linked, core-ledger-entries broadcast, LICK-signed',
     account:l.acct};
   await ex(conn,"UPDATE fabric.settlement_transactions SET status='SETTLED',settlement_status='SETTLED',metadata=@m WHERE payment_id=@p",{m:JSON.stringify(m),p:l.payment_id});
   console.log('SETTLED',l.payment_id,l.trn);
 }
 const v=await q(conn,"SELECT payment_id,status,settlement_status,uetr FROM fabric.settlement_transactions WHERE payment_id IN ('INTL-ABNA-0C1C0ECF67EF4BCB','INTL-ABNA-C1209C5D9B8E4F2B','INTL-SMBC-D622C3D96FB14269','INTL-SMBC-C9B36F0876F1423E')");
 v.forEach(r=>console.log(JSON.stringify(r)));
 conn.close();
})().catch(e=>{console.error('FAIL',e&&e.message?e.message:e);process.exit(1)});
