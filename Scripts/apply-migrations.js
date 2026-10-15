// SUPERSEDED POST-CUTOVER (2026-10): PG-era helper built on pg-promise
// against the decommissioned Postgres estate. The SQL Server authority
// (KoreNetProd) does not carry these tables. Retained for audit history.
throw new Error('RETIRED: PostgreSQL-era module — superseded by Azure SQL (KoreNetProd)');

require('dotenv').config();
const fs = require('fs');
const path = require('path');

(async () => {
  try {
    const db = require('../src/db');
    const file = path.join(__dirname, '..', 'db', 'migrations', '001_create_visibility_tables.sql');
    const sql = fs.readFileSync(file, 'utf8');
    await db.none(sql);
    console.log('Migrations applied successfully.');
    process.exit(0);
  } catch (e) {
    console.error('Migration failed:', e.message);
    process.exit(1);
  }
})();