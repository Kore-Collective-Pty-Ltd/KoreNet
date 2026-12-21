const fs = require('fs');
const https = require('https');
const { Connection, Request, TYPES } = require('tedious');
const TENANT = process.env.AZURE_TENANT_ID, CLIENT_ID = process.env.AZURE_CLIENT_ID, FED_FILE = process.env.AZURE_FEDERATED_TOKEN_FILE;
function postToken(){return new Promise((resolve,reject)=>{const assertion=fs.readFileSync(FED_FILE,'utf8').trim();const body=new URLSearchParams({client_id:CLIENT_ID,client_assertion:assertion,client_assertion_type:'urn:ietf:params:oauth:client-assertion-type:jwt-bearer',scope:'https://database.windows.net/.default',grant_type:'client_credentials'}).toString();const req=https.request({hostname:'login.microsoftonline.com',path:`/${TENANT}/oauth2/v2.0/token`,method:'POST',headers:{'Content-Type':'application/x-www-form-urlencoded','Content-Length':Buffer.byteLength(body)}},res=>{let d='';res.on('data',c=>d+=c);res.on('end',()=>{try{resolve(JSON.parse(d))}catch(e){reject(e)}})});req.on('error',reject);req.write(body);req.end();});}
function bind(req,p){for(const[k,v]of Object.entries(p))req.addParameter(k,TYPES.NVarChar,String(v));}
function q(conn,sql,p={}){return new Promise((res,rej)=>{const rows=[];const r=new Request(sql,e=>e?rej(e):res(rows));bind(r,p);r.on('row',c=>{const o={};c.forEach(x=>o[x.metadata.colName]=x.value);rows.push(o)});conn.execSql(r)})}
(async()=>{
  const tk=await postToken();
  const conn=new Connection({server:'korenet-sql-san-prod.database.windows.net',authentication:{type:'azure-active-directory-access-token',options:{token:tk.access_token}},options:{database:'KoreNetProd',encrypt:true,connectTimeout:30000,requestTimeout:120000}});
  await new Promise((res,rej)=>{conn.on('connect',res);conn.on('error',rej);conn.connect()});
  const rows = await q(conn,"SELECT payment_id, payload FROM settlement.unified_settlement_state WHERE payment_id IN ('XNG-MXURD2ZB-9F71F6BD','XNG-MXURD310-FE538A29','INTL-ABNA-0C1C0ECF67EF4BCB','INTL-ABNA-C1209C5D9B8E4F2B')");
  for (const r of rows) {
    const p = JSON.parse(r.payload);
    console.log('=====', r.payment_id);
    console.log('state=', p.state, '| route=', JSON.stringify(p.route), '| suspended=', JSON.stringify(p.suspended), '| pending_auth=', p.pending_auth, '| ext_refs=', p.external_refs);
  }
  conn.close();
})().catch(e=>{console.error('FAIL',e&&e.message?e.message:e);process.exit(1)});
