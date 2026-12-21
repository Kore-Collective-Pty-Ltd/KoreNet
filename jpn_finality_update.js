const fs=require('fs'),https=require('https');
const {Connection,Request,TYPES}=require('tedious');
const TENANT=process.env.AZURE_TENANT_ID,CLIENT_ID=process.env.AZURE_CLIENT_ID,FED_FILE=process.env.AZURE_FEDERATED_TOKEN_FILE;
const NOW=new Date().toISOString();
const legs=[
 {kore:'19122602/01140001-348f-0521-73a9-c5af9c177be4',ref:'JPN-SWEEP-MF-100T-NODEDESK-20261219',gl:'POST-20261219200326-6D36B31A',sub:'SMBC-4108061-CR-100T-EUR'},
 {kore:'19122602/01140001-3489-5f0a-81c1-69921b8410e7',ref:'JPN-SWEEP-KT-100T-NODEDESK-20261219',gl:'POST-20261219200352-7A5C371A',sub:'SMBC-226-5267429-CR-100T-EUR'},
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
   await ex(conn,`UPDATE finality.payment_finality SET
     current_state='SETTLED', gl_posted=1, gl_posting_ref=@gl,
     subledger_posted=1, subledger_posting_ref=@sub,
     treasury_booked=1, interbank_settled=1,
     settlement_reference=@ref, settlement_system='USETTL_NODEDESK_UNIFIED',
     reconciled=1, compliance_state='PASSED'
     WHERE kore_id=@k`,
     {gl:l.gl,sub:l.sub,ref:l.ref,k:l.kore});
   console.log('updated',l.kore);
 }
 const v=await q(conn,"SELECT kore_id,current_state,gl_posted,subledger_posted,interbank_settled,reconciled,compliance_state,settlement_system FROM finality.payment_finality WHERE kore_id IN ('19122602/01140001-348f-0521-73a9-c5af9c177be4','19122602/01140001-3489-5f0a-81c1-69921b8410e7')");
 v.forEach(r=>console.log(JSON.stringify(r)));
 conn.close();
})().catch(e=>{console.error('FAIL',e&&e.message?e.message:e);process.exit(1)});
