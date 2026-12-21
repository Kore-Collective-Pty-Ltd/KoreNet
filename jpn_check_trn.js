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
  const trns=['19122602/01140001-348f-0521-73a9-c5af9c177be4','19122602/01140001-3489-5f0a-81c1-69921b8410e7'];
  // find tables containing TRN
  const tabs = await q(conn,"SELECT TABLE_SCHEMA,TABLE_NAME,COLUMN_NAME FROM INFORMATION_SCHEMA.COLUMNS WHERE COLUMN_NAME IN ('trn','kore_id','reference','transaction_id','txn_id') ORDER BY 1,2");
  const seen=new Set();
  for (const t of tabs) {
    const key=t.TABLE_SCHEMA+'.'+t.TABLE_NAME;
    if(seen.has(key)) continue; seen.add(key);
    try{
      const rows=await q(conn,`SELECT TOP 3 * FROM [${t.TABLE_SCHEMA}].[${t.TABLE_NAME}] WHERE CAST([${t.COLUMN_NAME}] AS NVARCHAR(200)) IN (@a,@b)`,{a:trns[0],b:trns[1]});
      if(rows.length) console.log('HIT',key,'col',t.COLUMN_NAME,JSON.stringify(rows).slice(0,1200));
    }catch(e){}
  }
  console.log('scan done, tables:',seen.size);
  conn.close();
})().catch(e=>{console.error('FAIL',e&&e.message?e.message:e);process.exit(1)});
