const fs=require('fs'),https=require('https');const{Connection,Request,TYPES}=require('tedious');
const TENANT=process.env.AZURE_TENANT_ID,CLIENT_ID=process.env.AZURE_CLIENT_ID,FED=process.env.AZURE_FEDERATED_TOKEN_FILE;
function tok(){return new Promise((res,rej)=>{const a=fs.readFileSync(FED,'utf8').trim();const b=new URLSearchParams({client_id:CLIENT_ID,client_assertion:a,client_assertion_type:'urn:ietf:params:oauth:client-assertion-type:jwt-bearer',scope:'https://database.windows.net/.default',grant_type:'client_credentials'}).toString();const r=https.request({hostname:'login.microsoftonline.com',path:`/${TENANT}/oauth2/v2.0/token`,method:'POST',headers:{'Content-Type':'application/x-www-form-urlencoded','Content-Length':Buffer.byteLength(b)}},x=>{let d='';x.on('data',c=>d+=c);x.on('end',()=>res(JSON.parse(d)))});r.on('error',rej);r.write(b);r.end()})}
function bind(q,p){for(const[k,v]of Object.entries(p||{}))q.addParameter(k,TYPES.NVarChar,String(v))}
function q(c,s,p){return new Promise((res,rej)=>{const rows=[];const r=new Request(s,e=>e?rej(e):res(rows));bind(r,p);r.on('row',x=>{const o={};x.forEach(y=>o[y.metadata.colName]=y.value);rows.push(o)});c.execSql(r)})}
(async()=>{const t=await tok();const c=new Connection({server:'korenet-sql-san-prod.database.windows.net',authentication:{type:'azure-active-directory-access-token',options:{token:t.access_token}},options:{database:'KoreNetProd',encrypt:true}});
await new Promise((res,rej)=>{c.on('connect',res);c.on('error',rej);c.connect()});
const a=await q(c,"SELECT nostro_account_id,vault_id,bank_name,swift_code,account_number,currency,current_balance,status FROM fabric.nostro_accounts WHERE account_number LIKE '%ABNA%' OR swift_code='ABNANL2A' OR bank_name LIKE '%ABN%' OR nostro_account_id LIKE '%ABN%'");
a.forEach(r=>console.log('NOSTRO',JSON.stringify(r)));
const b=await q(c,"SELECT id,vault_id,role,account_name,bank_name,swift_code,account_number,currency,available_balance FROM fabric.linked_bank_accounts WHERE account_number='NL91ABNA0417164300' OR swift_code='ABNANL2A'");
b.forEach(r=>console.log('LBA',JSON.stringify(r)));
const v=await q(c,"SELECT vault_id,name,currency,balance FROM fabric.Vaults WHERE vault_id LIKE '%ABN%' OR name LIKE '%ABN%' OR name LIKE '%ACE%' OR vault_id LIKE '%CSRB%'");
v.forEach(r=>console.log('VAULT',JSON.stringify(r)));
c.close()})().catch(e=>{console.error('FAIL',e.message||e);process.exit(1)});
