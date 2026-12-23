"use strict";
Object.defineProperty(exports, "__esModule", { value: true });
exports.validateDc10FinalSyncReport = validateDc10FinalSyncReport;
exports.runDc10FinalSync = runDc10FinalSync;
const node_child_process_1 = require("node:child_process");
const node_path_1 = require("node:path");
const node_crypto_1 = require("node:crypto");
const zod_1 = require("zod");
const domain = zod_1.z.enum(['PAYMENT_LIFECYCLE', 'SETTLEMENT_STATE', 'LEDGER_ENTRIES', 'RECONCILIATION_STATE']);
const mappedTables = {
    PAYMENT_LIFECYCLE: ['railsync.canonical_payment->payments.payment_instructions',
        'public.EscrowSettlements->payments.payment_instructions'],
    SETTLEMENT_STATE: ['settlement.inward_statements->settlement.bank_statements',
        'settlement.inward_statement_entries->settlement.bank_statement_entries',
        'settlement.bank_ack->settlement.bank_acknowledgements',
        'settlement.inward_confirmations->settlement.bank_acknowledgements',
        'settlement.payment->settlement.settlements'],
    LEDGER_ENTRIES: ['ledger.ledger_accounts->ledger.accounts'],
    RECONCILIATION_STATE: ['railsync.reconciliation_break->reconciliation.breaks'],
};
const hash = zod_1.z.string().regex(/^[a-f0-9]{64}$/);
const inputSchema = zod_1.z.object({
    domain, correlationId: zod_1.z.string().uuid(), idempotencyKey: zod_1.z.string().min(1).max(128),
    backupEvidenceSha256: hash, schemaReadinessEvidenceSha256: hash,
    execute: zod_1.z.boolean().default(false),
}).strict();
const reportSchema = zod_1.z.object({
    runbookId: zod_1.z.literal('RB-PG-TO-SQL-MIGRATION-001'), correlationId: zod_1.z.string().uuid(),
    execute: zod_1.z.boolean(), status: zod_1.z.enum(['PLAN', 'APPLIED']),
    backupEvidenceSha256: hash, schemaReadinessEvidenceSha256: hash,
    tables: zod_1.z.array(zod_1.z.object({
        source: zod_1.z.string().min(1), target: zod_1.z.string().min(1),
        exceptions: zod_1.z.array(zod_1.z.unknown()).optional(),
    }).passthrough()).min(1),
    exceptions: zod_1.z.array(zod_1.z.unknown()), blockedTables: zod_1.z.array(zod_1.z.string()),
    reconciliation: zod_1.z.record(zod_1.z.object({ match: zod_1.z.literal(true), expectedExclusion: zod_1.z.boolean().optional() }).passthrough()),
    reconciliationSummary: zod_1.z.object({
        result: zod_1.z.literal('PASS'), tablesChecked: zod_1.z.number().int().positive(), matched: zod_1.z.number().int().positive(),
        mismatched: zod_1.z.array(zod_1.z.string()), expectedExclusions: zod_1.z.array(zod_1.z.string()),
    }).passthrough(),
}).passthrough();
function validateDc10FinalSyncReport(raw, requested) {
    const input = inputSchema.parse(requested);
    const report = reportSchema.parse(JSON.parse(raw));
    if (report.correlationId !== input.correlationId || report.execute !== input.execute
        || report.status !== (input.execute ? 'APPLIED' : 'PLAN')
        || report.backupEvidenceSha256 !== input.backupEvidenceSha256
        || report.schemaReadinessEvidenceSha256 !== input.schemaReadinessEvidenceSha256) {
        throw new Error('DC10 final-sync evidence context mismatch');
    }
    const summary = report.reconciliationSummary;
    const keys = report.tables.map(table => `${table.source}->${table.target}`);
    const expected = mappedTables[input.domain];
    if (report.exceptions.length || report.blockedTables.length || summary.expectedExclusions.length
        || summary.mismatched.length || report.tables.some(table => table.exceptions?.length)
        || Object.values(report.reconciliation).some(item => item.expectedExclusion)
        || new Set(keys).size !== keys.length || summary.tablesChecked !== keys.length || summary.matched !== keys.length
        || Object.keys(report.reconciliation).length !== keys.length
        || keys.length !== expected.length || expected.some(key => !keys.includes(key))
        || keys.some(key => !report.reconciliation[key])) {
        throw new Error('DC10 final-sync contains exclusions, exceptions or incomplete reconciliation');
    }
    return { correlationId: input.correlationId, domain: input.domain, status: report.status,
        evidenceSha256: (0, node_crypto_1.createHash)('sha256').update(raw).digest('hex'), tablesChecked: keys.length,
        copyReconciled: true, financialReproofVerified: false, authorityCutover: false };
}
function runDc10FinalSync(requested, runtime, runner = node_child_process_1.spawnSync) {
    const input = inputSchema.parse(requested);
    zod_1.z.string().min(1).parse(runtime.python);
    zod_1.z.string().min(1).parse(runtime.repoRoot);
    const parameters = { ...input, executionIntentObject: {
            runbookId: 'RB-PG-TO-SQL-MIGRATION-001', requestedAction: 'MIGRATE_POSTGRES_TO_SQL',
            verificationOnly: false, movesMoney: false,
        } };
    const result = runner(runtime.python, [(0, node_path_1.resolve)(runtime.repoRoot, 'retired/pg-scripts/rb_pg_to_sql_migration_001.py')], {
        shell: false, encoding: 'utf8', timeout: 1800000, maxBuffer: 8 * 1024 * 1024,
        env: { ...runtime.env, KORENET_RUNBOOK_PARAMETERS: JSON.stringify(parameters),
            KORENET_CORRELATION_ID: input.correlationId },
    });
    if (result.error || result.status !== 0) {
        throw new Error('DC10 final-sync outcome unresolved; reconcile before retry; raw subprocess output withheld');
    }
    return validateDc10FinalSyncReport(String(result.stdout), input);
}
//# sourceMappingURL=dc10FinalSync.js.map