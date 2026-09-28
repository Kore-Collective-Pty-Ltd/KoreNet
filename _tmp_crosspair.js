const {Client}=require("pg");
const c=new Client({connectionString:process.env.POSTGRES_CONNECTION_STRING});
c.connect().then(async()=>{
await c.query("BEGIN");
// Citi-side vault (USD nostro 3601012345 lives in VAULT-KORE-TREASURY-USD) pairs
// with Investec nostro; Investec OMEGA777 vault pairs back with Citi nostro.
const pairs=[
 ["PAIR-OMG777-CITI-X-INV-58486","OMEGA777-NOSTRO-IVESZAJJ-ZAR","Citibank, N.A.","CITIUS33","50023258486","NOSTRO-OMEGA777-CITI-AT-INV-ZAR"],
 ["PAIR-OMG777-INV-X-CITI-01234","VAULT-KORE-TREASURY-USD","Investec Bank Limited","IVESZAJJ","1000112345","NOSTRO-INVESTEC-ZAR-001"],
 ["PAIR-OMG777-INVOWN-X-CITI-5","OMEGA777-NOSTRO-IVESZAJJ-OWN-ZAR","Citibank, N.A.","CITIUS33","3601012345","NOSTRO-CITI-USD-001"],
];
for(const p of pairs){
 await c.query(`INSERT INTO public."BankAccountPairings"
   ("Id","VaultId","BankName","SwiftCode","AccountNumber","IsActive","IsNostroAccount",
    "LedgerSyncEnabled","STPEnabled","Jurisdiction","CreatedAt","LastModified","NostroAccountReference")
  VALUES ($1,$2,$3,$4,$5,true,true,true,false,'ZA',now(),now(),$6) ON CONFLICT DO NOTHING`,p);
}
await c.query("COMMIT");
const v=await c.query(`SELECT count(*) omega_vaults FROM public.vaults WHERE id LIKE 'OMEGA777%'`);
const n=await c.query(`SELECT count(*) nodes FROM railsync.bank_agent_node WHERE node_id LIKE '%.production.southafricanorth'`);
const b=await c.query(`SELECT count(*) bindings FROM railsync.bank_vault_binding WHERE vault_id LIKE 'OMEGA777%'`);
const l=await c.query(`SELECT count(*) ledger FROM ledger.ledger_accounts WHERE account_id LIKE 'LEDGER-%'`);
const m=await c.query(`SELECT metadata->'mergedNostroVaults' m FROM ledger.ledger_accounts WHERE account_id='KORENET-MASTER-ZAR'`);
console.log("omega vaults:",v.rows[0].omega_vaults,"| nodes:",n.rows[0].nodes,"| bindings:",b.rows[0].bindings,"| ledger accts:",l.rows[0].ledger);
console.log("master merged:",m.rows[0]&&m.rows[0].m?JSON.parse(m.rows[0].m).length+" vaults":"none");
return c.end()}).catch(async e=>{console.log("ERR",e.message);try{await c.query("ROLLBACK")}catch(_){};process.exit(1)})
