"use strict";
Object.defineProperty(exports, "__esModule", { value: true });
exports.backupEvidenceRequestSchema = exports.REQUIRED_TABLES = void 0;
exports.buildTeamsRestoreEvidence = buildTeamsRestoreEvidence;
const node_crypto_1 = require("node:crypto");
const sqlFacade_1 = require("./sqlFacade");
const zod_1 = require("zod");
/**
 * Produces the restore evidence RB-TEAMS-R1-REVIEW-RELEASE-001 requires by checking a
 * restored copy. It never performs a backup or restore and never reads row contents.
 */
exports.REQUIRED_TABLES = ['teams.teams_case', 'teams.teams_approval',
    'teams.teams_approval_decision', 'teams.teams_audit_log'];
exports.backupEvidenceRequestSchema = zod_1.z.object({
    sourceHost: zod_1.z.string().regex(/^[a-z0-9-]+\.database\.windows\.net$/),
    restoredHost: zod_1.z.string().regex(/^[a-z0-9-]+\.database\.windows\.net$/),
    sourceSha: zod_1.z.string().regex(/^[a-f0-9]{40}$/),
    evidenceId: zod_1.z.string().regex(/^[A-Za-z0-9][A-Za-z0-9._:-]{0,127}$/),
}).strict().refine(request => request.sourceHost !== request.restoredHost, 'Restore evidence must be validated against a separate restored server');
const defaults = {
    database: restoredHost => {
        const raw = process.env['TEAMS_RESTORE_VERIFY_DATABASE_URL'];
        if (!raw)
            throw new Error('TEAMS_RESTORE_VERIFY_DATABASE_URL is not configured');
        let url;
        try {
            url = new URL(raw);
        }
        catch {
            throw new Error('Invalid restored-database projection');
        }
        if (!['mssql:', 'sqlserver:'].includes(url.protocol) || url.hostname !== restoredHost
            || url.pathname !== '/KoreNetProd' || url.search || url.hash || !url.username)
            throw new Error('Restored-database projection does not match the supplied restored host/database');
        return new sqlFacade_1.Client({ host: url.hostname, port: Number(url.port || '1433'), database: 'KoreNetProd',
            user: decodeURIComponent(url.username), password: decodeURIComponent(url.password),
            ssl: { rejectUnauthorized: true }, connectionTimeoutMillis: 10000, statement_timeout: 60000 });
    },
    now: () => new Date(),
};
async function buildTeamsRestoreEvidence(input, dependencies = defaults) {
    const request = exports.backupEvidenceRequestSchema.parse(input);
    const database = dependencies.database(request.restoredHost);
    const tableCounts = {};
    try {
        await database.connect();
        await database.query('BEGIN READ ONLY');
        const identity = (await database.query(`SELECT DB_NAME() AS database, CASE WHEN CONNECTIONPROPERTY('client_net_address') IS NOT NULL THEN 1 ELSE 0 END AS remote`)).rows[0];
        if (identity?.['database'] !== 'KoreNetProd')
            throw new Error('Restored server does not expose the expected database');
        for (const table of exports.REQUIRED_TABLES) {
            const present = (await database.query(`SELECT CASE WHEN OBJECT_ID(@p1, 'U') IS NOT NULL THEN 1 ELSE 0 END AS present`, [table])).rows[0];
            if (present?.['present'] !== 1)
                throw new Error(`Restored copy is missing ${table}`);
            const counted = (await database.query(`SELECT CAST(COUNT(*) AS int) AS rows FROM ${table}`)).rows[0];
            tableCounts[table] = zod_1.z.number().int().nonnegative().parse(counted?.['rows']);
        }
        await database.query('ROLLBACK');
    }
    finally {
        await database.end();
    }
    const evidence = {
        database: 'KoreNetProd',
        host: request.sourceHost,
        restoreVerified: true,
        verifiedAtUtc: dependencies.now().toISOString(),
        sourceSha: request.sourceSha,
        evidenceId: request.evidenceId,
    };
    const serialized = JSON.stringify(evidence, null, 2);
    return { evidence, serialized, sha256: (0, node_crypto_1.createHash)('sha256').update(serialized, 'utf8').digest('hex'),
        restoredHost: request.restoredHost, tableCounts };
}
if (require.main === module) {
    const [sourceHost, restoredHost, sourceSha, evidenceId] = process.argv.slice(2);
    buildTeamsRestoreEvidence({ sourceHost, restoredHost, sourceSha, evidenceId })
        .then(result => {
        process.stdout.write(`${result.serialized}\n`);
        process.stderr.write(`backupEvidenceSha256=${result.sha256}\n`);
        process.stderr.write(`restoredHost=${result.restoredHost} counts=${JSON.stringify(result.tableCounts)}\n`);
    })
        .catch((error) => {
        process.stderr.write(`Restore evidence NOT produced: ${error instanceof Error ? error.message : 'unknown error'}\n`);
        process.exitCode = 1;
    });
}
//# sourceMappingURL=teamsReviewBackupEvidence.js.map