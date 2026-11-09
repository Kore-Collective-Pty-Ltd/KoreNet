const sql=require("mssql");
const {DefaultAzureCredential}=require("@azure/identity");
(async()=>{
const cred=new DefaultAzureCredential();
const t=await cred.getToken("https://database.windows.net/.default");
const p=await sql.connect({server:"korenet-sql-san-prod.database.windows.net",database:"KoreNetProd",options:{encrypt:true},authentication:{type:"azure-active-directory-access-token",options:{token:t.token}}});
const cols=await p.request().query("SELECT c.name FROM sys.columns c JOIN sys.tables t ON c.object_id=t.object_id JOIN sys.schemas s ON t.schema_id=s.schema_id WHERE s.name='fabric' AND t.name='execution_log'");
console.log("COLS",JSON.stringify(cols.recordset));
const r=await p.request().query("SELECT TOP 3 * FROM fabric.execution_log ORDER BY 1 DESC");
console.log(JSON.stringify(r.recordset).slice(0,3000));
await p.close();})().catch(e=>console.log("ERR",e.message))
