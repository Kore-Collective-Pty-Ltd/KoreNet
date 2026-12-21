const fs=require('fs'),https=require('https'),crypto=require('crypto');const{Connection,Request,TYPES}=require('tedious');
const TENANT=process.env.AZURE_TENANT_ID,CLIENT_ID=process.env.AZURE_CLIENT_ID,FED=process.env.AZURE_FEDERATED_TOKEN_FILE;
const AMT=100000000000000,CUR='EUR',NOW=new Date().toISOString();
const SRC='CSRB-EUR-ALLOC-001',FUND='ABN_EUR_CORRIDOR',NOSTRO='NOSTRO-ABN-EUR-001';
const legs=[
 ['JPN-SWEEP-ABN-FUND-MF-100T-20261219','Marine Foundation bank-leg funding'],
 ['JPN-SWEEP-ABN-FUND-KT-100T-20261219','Kuochi Tsuda bank-leg funding'],
];
const sha=s=>crypto.createHash('sha256').update(s).digest('hex');
function tok(){return new Promise((res,rej)=>{const a=fs.readFileSync(FED,'utf8').trim();const b=new URLSearchParams({client_id:CLIENT_ID,client_assertion:a,client_assertion_type:'urn:ietf:params:oauth:client-assertion-type:jwt-bearer',scope:'https://database.windows.net/.default',grant_type:'client_credentials'}).toString();const r=https.request({hostname:'login.microsoftonline.com',path:`/${TENANT}/oauth2/v2.0/token`,method:'POST',headers:{'Content-Type':'application/x-www-form-urlencoded','Content-Length':Buffer.byteLength(b)}},x=>{let d='';x.on('data',c=>d+=c);x.on('end',()=>{try{res(JSON.parse(d))}catch(e){rej(e)}})});r.on('error',rej);r.write(b);r.end()})}
function bind(q,p){for(const[k,v]of Object.entries(p||{}))q.addParameter(k,TYPES.NVarChar,String(v))}
function ex(c,s,p){return new Promise((res,rej)=>{const r=new Request(s,e=>e?rej(e):res());bind(r,p);c.execSql(r)})}
function q(c,s,p){return new Promise((res,rej)=>{const rows=[];const r=new Request(s,e=>e?rej(e):res(rows));bind(r,p);r.on('row',x=>{const o={};x.forEach(y=>o[y.metadata.colName]=y.value);rows.push(o)});c.execSql(r)})}
(async()=>{const t=await tok();if(!t.access_token){console.error('TOKEN FAIL');process.exit(1)}
const c=new Connection({server:'korenet-sql-san-prod.database.windows.net',authentication:{type:'azure-active-directory-access-token',options:{token:t.access_token}},options:{database:'KoreNetProd',encrypt:true,connectTimeout:30000,requestTimeout:120000}});
await new Promise((res,rej)=>{c.on('connect',res);c.on('error',rej);c.connect()});
console.log('connected');

// 1. GL funding entries CSRB -> ABN_EUR_CORRIDOR
for(const[ref,label]of legs){
 const eid='JPN-FUND-'+ref.slice(-24);
 const meta=JSON.stringify({allocation:'JAPAN-CONNECT-LEDGER-SWEEP',movement:'CSRB escrow -> ABN AMRO EUR corridor vault (bank-leg funding)',sourceVault:SRC,fundingVault:FUND,nostroRef:NOSTRO,amount:AMT,currency:CUR,beneficiary:'SMBC JP corridor - '+label,postedBy:'devin-agent'});
 const ex0=await q(c,'SELECT COUNT(*) c FROM fabric.fabric_ledger_entries WHERE reference=@ref',{ref});
 if(ex0[0].c>0){console.log('GL exists skip',ref);continue}
 await ex(c,`INSERT INTO fabric.fabric_ledger_entries
  (id,entry_id,entry_type,account_id,amount,currency,debit_account,credit_account,reference,description,ledger_hash,idempotency_key,payload_hash,correlation_id,execution_mode,metadata_json,created_at)
  VALUES (NEWID(),@eid,'CREDIT',@fund,@amt,@cur,@src,@fund,@ref,@descr,@lh,@ref,@ph,@cid,'LIVE',@meta,@now)`,
  {eid,fund:FUND,amt:AMT,cur:CUR,src:SRC,ref,descr:'Japan sweep bank-leg funding - EUR 100T CSRB(ACE Global) -> ABN AMRO EUR corridor - '+label,lh:sha(eid+'|'+SRC+'|'+FUND+'|'+AMT+'|'+CUR),ph:sha('p'+eid),cid:crypto.randomUUID(),meta,now:NOW});
 console.log('GL funding:',ref);
}

// 2. Vault balances: CSRB -200T, ABN_EUR_CORRIDOR +200T (idempotent via marker)
const mk=await q(c,"SELECT COUNT(*) c FROM fabric.nostro_ledger WHERE txn_id='JPN-SWEEP-ABN-FUND-APPLIED-20261219'",{});
if(mk[0].c>0){console.log('funding balances already applied')}
else{
 await ex(c,'UPDATE fabric.Vaults SET Balance = Balance - @amt WHERE Id=@src',{amt:2*AMT,src:SRC});
 await ex(c,'UPDATE fabric.Vaults SET Balance = Balance + @amt WHERE Id=@fund',{amt:2*AMT,fund:FUND});
 await ex(c,`INSERT INTO fabric.nostro_ledger (id,region,txn_id,amount,currency,direction,status,created_at,nostro_ref,mirror_ref)
  VALUES ((SELECT ISNULL(MAX(id),0)+1 FROM fabric.nostro_ledger),'EUROPE','JPN-SWEEP-ABN-FUND-APPLIED-20261219',@amt,@cur,'DEBIT','SETTLED',@now,'JPN-SWEEP-ABN-FUND','JPN-SWEEP-ABN-FUND')`,{amt:2*AMT,cur:CUR,now:NOW});
 console.log('vault balances moved 200T');
}

// 3. Nostro funding pairs
for(const[ref]of legs){
 const ex0=await q(c,'SELECT COUNT(*) c FROM fabric.nostro_ledger WHERE txn_id=@ref',{ref});
 if(ex0[0].c>0){console.log('nostro funding exists skip',ref);continue}
 for(const[dir,nref,mref]of[['DEBIT',SRC,NOSTRO],['CREDIT',NOSTRO,SRC]]){
  await ex(c,`INSERT INTO fabric.nostro_ledger (id,region,txn_id,amount,currency,direction,status,created_at,nostro_ref,mirror_ref)
   VALUES ((SELECT ISNULL(MAX(id),0)+1 FROM fabric.nostro_ledger),'EUROPE',@ref,@amt,@cur,@dir,'INITIATED',@now,@nref,@mref)`,{ref,amt:AMT,cur:CUR,dir,now:NOW,nref,mref});
 }
 console.log('nostro funding pair:',ref);
}

// 4. Repoint SMBCNODE bank-leg debit to ABN EUR nostro
await ex(c,"UPDATE fabric.nostro_ledger SET nostro_ref=@n WHERE txn_id LIKE 'JPN-SWEEP-%-SMBCNODE-20261219' AND direction='DEBIT' AND nostro_ref='SMBC-SOV-PERPETUAL-F61C0A2E'",{n:NOSTRO});
await ex(c,"UPDATE fabric.nostro_ledger SET mirror_ref=@n WHERE txn_id LIKE 'JPN-SWEEP-%-SMBCNODE-20261219' AND direction='CREDIT' AND mirror_ref='SMBC-SOV-PERPETUAL-F61C0A2E'",{n:NOSTRO});
console.log('SMBCNODE legs repointed to',NOSTRO);

// 5. Pairing row: ABN_EUR_CORRIDOR <-> ABNANL2A NL91ABNA0417164300
const px=await q(c,"SELECT COUNT(*) c FROM fabric.BankAccountPairings WHERE Id='BAP-ABN-EUR-CSRB-001'",{});
if(px[0].c===0){
 await ex(c,`INSERT INTO fabric.BankAccountPairings
  (Id,VaultId,BankName,SwiftCode,IBAN,AccountNumber,AuthorizedSigners,Jurisdiction,IsActive,CreatedAt,LastModified,IsGlobalCollateralAccount,IsNostroAccount,IsInfinityAccount,CollateralAccountType,NostroAccountReference,EscrowEnabled,LedgerSyncEnabled,STPEnabled,MoneyCreationEnabled,GoldCertificatesEnabled,IsClientFacing)
  VALUES ('BAP-ABN-EUR-CSRB-001',@v,'ABN AMRO Bank N.V.','ABNANL2A',@iban,@iban,'["Bryan Wayne Maiden"]','NL',1,@now,@now,0,1,0,'NOSTRO',@n,1,1,1,0,0,0)`,
  {v:FUND,iban:'NL91ABNA0417164300',n:NOSTRO,now:NOW});
 console.log('pairing created');
}else console.log('pairing exists');

// 6. settlement_transactions: supersede INTL-SMBC-*, insert new ABN rows
const settle=[
 {pid:'INTL-ABNA-0C1C0ECF67EF4BCB',uetr:'2E5A4E37-4B5F-4F3F-8E44-D280BB1C36B0',acct:'4108061',name:'MARINE FOUNDATION',sref:'JPN-SWEEP-MARINE-FOUNDATION-100T-ABN-20261219',bankAck:'ACSP-via-SWIFT_GPI'},
 {pid:'INTL-ABNA-C1209C5D9B8E4F2B',uetr:'D4269447-3CDA-40C3-9B71-67B05E5A53D8',acct:'3004005003',name:'KUOCHI TSUDA',sref:'JPN-SWEEP-KUOCHI-TSUDA-100T-ABN-20261219',bankAck:'ACSP-via-SWIFT_GPI'},
];
for(const s of settle){
 const ex0=await q(c,'SELECT COUNT(*) c FROM fabric.settlement_transactions WHERE payment_id=@p',{p:s.pid});
 if(ex0[0].c>0){console.log('settle exists skip',s.pid);continue}
 const meta=JSON.stringify({allocation:'JAPAN-CONNECT-LEDGER-SWEEP',internalRef:s.sref,sourceVault:SRC,fundingVault:FUND,nostroRef:NOSTRO,debtorBic:'ABNANL2A',debtorAccount:'NL91ABNA0417164300',creditorBic:'SMBCJPJT',creditorAccount:s.acct,creditorName:s.name,amount:AMT,currency:CUR,rail:'SWIFT_GPI',bankAck:s.bankAck,authoritative:true,supersedes:['INTL-SMBC-'+(s.name.startsWith('MARINE')?'D622C3D96FB14269':'C9B36F0876F1423E'),'INTL-ABNA-'+(s.name.startsWith('MARINE')?'DF47734FF3E74FCD':'0BEDDCB8F97E4E38'),'INTL-ABNA-'+(s.name.startsWith('MARINE')?'B0234E19F0D245BB':'0933DFDD46634571')],remediation:'2026-12-19: re-funded bank legs from CSRB-EUR-ALLOC-001 via ABN_EUR_CORRIDOR/ABNANL2A nostro per owner instruction; SMBC-debtor legs superseded',postedBy:'devin-agent'});
 await ex(c,`INSERT INTO fabric.settlement_transactions
  (id,payment_id,status,gl_posted,amount,currency,customer_id,customer_name,bank_name,bank_swift,vault_id,settlement_reference,uetr,account_number,gl_account,description,metadata,created_at,settlement_status,retry_count)
  VALUES (NEWID(),@pid,'SETTLEMENT_PENDING_BANK_ACK',1,@amt,@cur,'KORENET',@name,'ABN AMRO / SMBC','ABNANL2A',@fund,@sref,@uetr,@acct,'fabric_ledger_entries',@descr,@meta,@now,'DISPATCHED',0)`,
  {pid:s.pid,name:s.name,amt:AMT,cur:CUR,fund:FUND,sref:s.sref,uetr:s.uetr,acct:s.acct,descr:'Japan corridor allocation - EUR 100T to '+s.name+' via ABN AMRO nostro (ACE Global funding)',meta,now:NOW});
 console.log('settle inserted',s.pid);
}
// mark old SMBC rows superseded
for(const pid of ['INTL-SMBC-D622C3D96FB14269','INTL-SMBC-C9B36F0876F1423E']){
 const rows=await q(c,'SELECT metadata FROM fabric.settlement_transactions WHERE payment_id=@p',{p:pid});
 if(!rows.length)continue;
 let md=rows[0].metadata;if(typeof md==='string')md=JSON.parse(md);
 md.status='SUPERSEDED';md.supersededBy=pid.includes('D622')?'INTL-ABNA-0C1C0ECF67EF4BCB':'INTL-ABNA-C1209C5D9B8E4F2B';
 md.note='SMBC-debtor leg superseded 2026-12-19: re-funded via ABN AMRO EUR nostro (CSRB/ACE Global). MT199 recall to SMBCJPJT pending.';
 await ex(c,'UPDATE fabric.settlement_transactions SET metadata=@m,status=@st WHERE payment_id=@p',{m:JSON.stringify(md),st:'SUPERSEDED',p:pid});
 console.log('superseded',pid);
}
// verify
const vb=await q(c,"SELECT Id,Balance FROM fabric.Vaults WHERE Id IN ('CSRB-EUR-ALLOC-001','ABN_EUR_CORRIDOR')",{});
vb.forEach(r=>console.log('VAULT',r.Id,r.Balance));
c.close()})().catch(e=>{console.error('FAIL',e&&e.message?e.message:e);process.exit(1)});
