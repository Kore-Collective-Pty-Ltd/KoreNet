const mod = require('/app/dist/executorPersistenceSql.js');
console.log(Object.keys(mod));
const cfg = mod.executorSqlConfig(process.env);
console.log('server:', cfg.server, 'db:', cfg.database, 'auth:', cfg.authentication && cfg.authentication.type);
const mssql = require('/app/node_modules/mssql');
const pool = new mssql.ConnectionPool(cfg);
pool.on('error', e => console.log('POOL ERR:', e.message));
(async () => {
  const t = Date.now();
  try {
    await pool.connect();
    console.log('connect OK', Date.now()-t);
    const r = await pool.request().query('SELECT 1 AS one');
    console.log('query:', JSON.stringify(r.recordset));
  } catch(e) {
    console.log('FAIL', Date.now()-t, e.name, String(e.message||e).slice(0,500));
  }
  process.exit(0);
})();
