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