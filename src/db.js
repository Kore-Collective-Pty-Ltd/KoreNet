// SUPERSEDED POST-CUTOVER (2026-10): PG-era helper built on pg-promise
// against the decommissioned Postgres estate. The SQL Server authority
// (KoreNetProd) does not carry these tables. Retained for audit history.
throw new Error('RETIRED: PostgreSQL-era module — superseded by Azure SQL (KoreNetProd)');

require('dotenv').config();
const pgp = require('pg-promise')({
	connect(e) { if (process.env.DB_DEBUG) console.log('DB connect:', e.cn); },
	error(err) { if (process.env.DB_DEBUG) console.error('DB error:', err); }
});

// Build connection from DATABASE_URL or DB_* parts
function buildConnection() {
	if (process.env.DATABASE_URL) {
		const ssl = process.env.DB_SSL === 'false' ? false : { rejectUnauthorized: false };
		return { connectionString: process.env.DATABASE_URL, ssl };
	}

	const host = process.env.DB_URL || 'localhost';
	const port = parseInt(process.env.DB_PORT || '5432', 10);
	const database = process.env.DB_NAME || 'postgres';
	const user = process.env.DB_USER || 'postgres';
	const password = process.env.DB_PASS || '';
	const ssl = process.env.DB_SSL === 'false' ? false :
		(process.env.DB_SSL === 'true' || process.env.AZURE_POSTGRES === '1') ?
		{ rejectUnauthorized: false } : false;

	return { host, port, database, user, password, ssl };
}

let db;
const isProduction = process.env.NODE_ENV === 'production' || process.env.KORENET_PRODUCTION === '1';

if (process.env.NO_DB === '1') {
	if (isProduction) {
		throw new Error('NO_DB=1 in-memory DB shim is forbidden in production');
	}
	db = {
		oneOrNone: async () => null,
		one: async () => ({ ok: 1 }),
		none: async () => undefined,
		result: async () => ({ rowCount: 0 }),
		tx: async (fn) => fn({ none: async () => undefined })
	};
} else {
	try {
		db = pgp(buildConnection());
	} catch (err) {
		if (isProduction) {
			throw new Error(`DB connection failed in production: ${err.message}`);
		}
		console.warn('DB connection failed, using no-op fallback (dev only):', err.message);
		db = {
			oneOrNone: async () => null,
			one: async () => ({ ok: 1 }),
			none: async () => undefined,
			result: async () => ({ rowCount: 0 }),
			tx: async (fn) => fn({ none: async () => undefined })
		};
	}
}

// Helper to check if table exists
async function tableExists(schema, table) {
	if (process.env.NO_DB === '1') return false;
	try {
		const s = schema || 'public';
		const row = await db.oneOrNone(
			`SELECT 1 FROM information_schema.tables WHERE table_schema=$1 AND table_name=$2`,
			[s, table]
		);
		return !!row;
	} catch {
		return false;
	}
}

module.exports = Object.assign(db, { pgp, tableExists });
