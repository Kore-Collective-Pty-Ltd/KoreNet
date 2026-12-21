const fs=require('fs'),https=require('https');
const {Connection,Request,TYPES}=require('tedious');
const TENANT=process.env.AZURE_TENANT_ID,CLIENT_ID=process.env.AZURE_CLIENT_ID,FED_FILE=process.env.AZURE_FEDERATED_TOKEN_FILE;
function postToken(){return new Promise((res,rej)=>{const a=fs.readFileSync(FED_FILE,'utf8').trim();
 const body=new URLSearchParams({client_id:CLIENT_ID,client_assertion:a,client_assertion_type:'urn:ietf:params:oauth:client-assertion-type:jwt-bearer',scope:'https://database.windows.net/.default',grant_type:'client_credentials'}).toString();
 const r=https.request({hostname:'login.microsoftonline.com',path:`/${TENANT}/oauth2/v2.0/token`,method:'POST',headers:{'Content-Type':'application/x-www-form-urlencoded','Content-Length':Buffer.byteLength(body)}},x=>{let d='';x.on('data',c=>d+=c);x.on('end',()=>res(JSON.parse(d)))});r.on('error',rej);r.write(body);r.end()})}
function q(c,s,p={}){return new Promise((res,rej)=>{const rows=[];const r=new Request(s,e=>e?rej(e):res(rows));for(const[k,v]of Object.entries(p))r.addParameter(k,TYPES.NVarChar,String(v));r.on('row',cs=>{const o={};cs.forEach(x=>o[x.metadata.colName]=x.value);rows.push(o)});c.execSql(r)})}
(async()=>{const tk=await postToken();
 const conn=new Connection({server:'korenet-sql-san-prod.database.windows.net',authentication:{type:'azure-active-directory-access-token',options:{token:tk.access_token}},options:{database:'KoreNetProd',encrypt:true,connectTimeout:30000,requestTimeout:120000}});
 await new Promise((res,rej)=>{conn.on('connect',res);conn.on('error',rej);conn.connect()});
 const cols=await q(conn,"SELECT c.name FROM sys.columns c JOIN sys.tables t ON c.object_id=t.object_id JOIN sys.schemas s ON t.schema_id=s.schema_id WHERE s.name='settlement' AND t.name='unified_settlement_state'");
 console.log(cols.map(x=>x.name).join(','));
 const rows=await q(conn,"SELECT * FROM settlement.unified_settlement_state WHERE payment_id IN ('XNG-MXURD2ZB-9F71F6BD','XNG-MXURD310-FE538A29')");
 rows.forEach(r=>{for(const[k,v]of Object.entries(r))console.log(k,'=',String(v).slice(0,200));console.log('---')});
 conn.close()})().catch(e=>{console.error('FAIL',e.message||e);process.exit(1)});
