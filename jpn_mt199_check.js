const fs=require('fs'),https=require('https');const{Connection,Request,TYPES}=require('tedious');
const TENANT=process.env.AZURE_TENANT_ID,CLIENT_ID=process.env.AZURE_CLIENT_ID,FED=process.env.AZURE_FEDERATED_TOKEN_FILE;
function tok(){return new Promise((res,rej)=>{const a=fs.readFileSync(FED,'utf8').trim();const b=new URLSearchParams({client_id:CLIENT_ID,client_assertion:a,client_assertion_type:'urn:ietf:params:oauth:client-assertion-type:jwt-bearer',scope:'https://database.windows.net/.default',grant_type:'client_credentials'}).toString();const r=https.request({hostname:'login.microsoftonline.com',path:`/${TENANT}/oauth2/v2.0/token`,method:'POST',headers:{'Content-Type':'application/x-www-form-urlencoded','Content-Length':Buffer.byteLength(b)}},x=>{let d='';x.on('data',c=>d+=c);x.on('end',()=>res(JSON.parse(d)))});r.on('error',rej);r.write(b);r.end()})}
function bind(q,p){for(const[k,v]of Object.entries(p||{}))q.addParameter(k,TYPES.NVarChar,String(v))}
function q(conn,sql,p){return new Promise((res,rej)=>{const rows=[];const r=new Request(sql,e=>e?rej(e):res(rows));bind(r,p);r.on('row',c=>{const o={};c.forEach(x=>o[x.metadata.colName]=x.value);rows.push(o)});conn.execSql(r)})}
(async()=>{const t=await tok();const c=new Connection({server:'korenet-sql-san-prod.database.windows.net',authentication:{type:'azure-active-directory-access-token',options:{token:t.access_token}},options:{database:'KoreNetProd',encrypt:true}});
await new Promise((res,rej)=>{c.on('connect',res);c.on('error',rej);c.connect()});
const rows=await q(c,"SELECT Id,State,PreparedAt,MetadataJson FROM fabric.StagedTransactions WHERE VaultId='SWIFT-MT199-MESSAGES' AND (MetadataJson LIKE '%MT199-RECALL%' OR MetadataJson LIKE '%MT199-NUDGE%') ORDER BY PreparedAt DESC");
for(const r of rows){let m={};try{m=JSON.parse(r.MetadataJson)}catch(e){}
console.log(r.Id,r.State,r.PreparedAt,'| msg:',m.messageId,'| tx:',m.transactionId);
if(m.dispatch)console.log('   dispatch:',JSON.stringify(m.dispatch));}
c.close()})().catch(e=>{console.error('FAIL',e.message||e);process.exit(1)});
