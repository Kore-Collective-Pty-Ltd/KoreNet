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
  const cols = await q(conn,"SELECT COLUMN_NAME FROM INFORMATION_SCHEMA.COLUMNS WHERE TABLE_SCHEMA='settlement' AND TABLE_NAME='coreledger_bank_dispatches' ORDER BY ORDINAL_POSITION");
  console.log('CLD_COLS', cols.map(c=>c.COLUMN_NAME).join(','));
  const like = '%0C1C0ECF67EF4BCB%';
  const rows = await q(conn,"SELECT TOP 10 * FROM settlement.coreledger_bank_dispatches");
  console.log('CLD_SAMPLE_COUNT', rows.length);
  console.log(JSON.stringify(rows.slice(0,3)).slice(0,3000));
  const dh = await q(conn,"SELECT COLUMN_NAME FROM INFORMATION_SCHEMA.COLUMNS WHERE TABLE_SCHEMA='persistence' AND TABLE_NAME='dispatch_history' ORDER BY ORDINAL_POSITION");
  console.log('DH_COLS', dh.map(c=>c.COLUMN_NAME).join(','));
  const dhr = await q(conn,"SELECT TOP 10 * FROM persistence.dispatch_history ORDER BY 1 DESC");
  console.log('DH_SAMPLE', JSON.stringify(dhr).slice(0,3000));
  conn.close();
})().catch(e=>{console.error('FAIL',e&&e.message?e.message:e);process.exit(1)});
