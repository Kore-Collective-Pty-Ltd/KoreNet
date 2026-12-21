const fs = require('fs');
const https = require('https');
const { Connection, Request, TYPES } = require('tedious');
const TENANT = process.env.AZURE_TENANT_ID, CLIENT_ID = process.env.AZURE_CLIENT_ID, FED_FILE = process.env.AZURE_FEDERATED_TOKEN_FILE;
const recalls = {
  'INTL-SMBC-D622C3D96FB14269': { mt199RecallId:'MT199-RECALL-MF-20261219-001', transactionId:'TX-202612191529026998', receiverBic:'ABNANL2AXXX', status:'COMMITTED' },
  'INTL-SMBC-C9B36F0876F1423E': { mt199RecallId:'MT199-RECALL-KT-20261219-001', transactionId:'TX-202612191529033198', receiverBic:'ABNANL2AXXX', status:'COMMITTED' },
};
function postToken(){return new Promise((resolve,reject)=>{const a=fs.readFileSync(FED_FILE,'utf8').trim();const body=new URLSearchParams({client_id:CLIENT_ID,client_assertion:a,client_assertion_type:'urn:ietf:params:oauth:client-assertion-type:jwt-bearer',scope:'https://database.windows.net/.default',grant_type:'client_credentials'}).toString();const r=https.request({hostname:'login.microsoftonline.com',path:`/${TENANT}/oauth2/v2.0/token`,method:'POST',headers:{'Content-Type':'application/x-www-form-urlencoded','Content-Length':Buffer.byteLength(body)}},res=>{let d='';res.on('data',c=>d+=c);res.on('end',()=>{try{resolve(JSON.parse(d))}catch(e){reject(e)}})});r.on('error',reject);r.write(body);r.end()})}
function bind(req,p){for(const[k,v]of Object.entries(p))req.addParameter(k,TYPES.NVarChar,String(v));}
function ex(conn,sql,p={}){return new Promise((res,rej)=>{const r=new Request(sql,e=>e?rej(e):res());bind(r,p);conn.execSql(r)})}
function q(conn,sql,p={}){return new Promise((res,rej)=>{const rows=[];const r=new Request(sql,e=>e?rej(e):res(rows));bind(r,p);r.on('row',c=>{const o={};c.forEach(x=>o[x.metadata.colName]=x.value);rows.push(o)});conn.execSql(r)})}
(async()=>{
  const tk=await postToken();
  const conn=new Connection({server:'korenet-sql-san-prod.database.windows.net',authentication:{type:'azure-active-directory-access-token',options:{token:tk.access_token}},options:{database:'KoreNetProd',encrypt:true,connectTimeout:30000,requestTimeout:120000}});
  await new Promise((res,rej)=>{conn.on('connect',res);conn.on('error',rej);conn.connect()});
  console.log('connected');
  for(const[pid,rec]of Object.entries(recalls)){
    const rows=await q(conn,'SELECT metadata FROM fabric.settlement_transactions WHERE payment_id=@p',{p:pid});
    if(!rows.length){console.log('MISSING',pid);continue;}
    let md=rows[0].metadata; if(typeof md==='string')md=JSON.parse(md);
    md.mt199Recall={...rec,superseded:md.supersededDispatches?md.supersededDispatches.map(s=>s.rail_payment_id||s.payment_id||s):[],sentAt:new Date().toISOString(),note:'MT199 cancellation notice committed to SWIFT notice channel; awaiting ABN AMRO RJCT/ACCC confirmation'};
    await ex(conn,'UPDATE fabric.settlement_transactions SET metadata=@m WHERE payment_id=@p',{m:JSON.stringify(md),p:pid});
    console.log('UPDATED',pid);
  }
  const v=await q(conn,"SELECT payment_id,status,metadata FROM fabric.settlement_transactions WHERE payment_id IN ('INTL-SMBC-D622C3D96FB14269','INTL-SMBC-C9B36F0876F1423E')");
  for(const r of v){const md=typeof r.metadata==='string'?JSON.parse(r.metadata):r.metadata;console.log(r.payment_id,r.status,'->',md.mt199Recall&&md.mt199Recall.mt199RecallId)}
  conn.close();
})().catch(e=>{console.error('FAIL',e&&e.message?e.message:e);process.exit(1)});
