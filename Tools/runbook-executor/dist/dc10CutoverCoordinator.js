"use strict";
Object.defineProperty(exports, "__esModule", { value: true });
exports.coordinateDc10Cutover = coordinateDc10Cutover;
exports.dc10HttpsControls = dc10HttpsControls;
const node_crypto_1 = require("node:crypto");
const zod_1 = require("zod");
const dc10AuthorityCutoverRunbook_1 = require("./dc10AuthorityCutoverRunbook");
const domain = zod_1.z.enum(['PAYMENT_LIFECYCLE', 'SETTLEMENT_STATE', 'LEDGER_ENTRIES', 'RECONCILIATION_STATE']);
const hash = zod_1.z.string().regex(/^[a-f0-9]{64}$/);
const parameters = zod_1.z.object({
    tenantId: zod_1.z.string().uuid(), correlationId: zod_1.z.string().uuid(),
    idempotencyKey: zod_1.z.string().min(1).max(128),
    domains: zod_1.z.array(domain).min(1), burnInMinutes: zod_1.z.number().int().min(30).max(1440),
    backupEvidenceSha256: hash, schemaReadinessEvidenceSha256: hash,
    phase2SeveranceEvidenceId: zod_1.z.string().min(1), expectedRegistrySha256: hash,
}).strict();
const evidenceSchema = zod_1.z.object({
    tenantId: zod_1.z.string().uuid(), correlationId: zod_1.z.string().uuid(),
    phase: zod_1.z.string(), status: zod_1.z.literal('PASS'),
    domains: zod_1.z.array(domain).min(1), evidenceSha256: hash,
    details: zod_1.z.record(zod_1.z.unknown()),
}).strict();
function requireTrue(value, label) {
    if (value !== true)
        throw new Error(`DC10 ${label} not verified`);
}
function requireZero(value, label) {
    if (value !== 0)
        throw new Error(`DC10 ${label} is not zero`);
}
async function coordinateDc10Cutover(raw, confirmationPhrase, controls, mode = 'cutover') {
    const input = parameters.parse(raw);
    if (new Set(input.domains).size !== input.domains.length)
        throw new Error('DC10 duplicate domain');
    if (confirmationPhrase !== `CONFIRM RUNBOOK EXECUTION: ${dc10AuthorityCutoverRunbook_1.DC10_AUTHORITY_CUTOVER_RUNBOOK_ID}`) {
        throw new Error('DC10 confirmation mismatch');
    }
    const evidence = [];
    const phases = mode === 'cutover'
        ? ['validate', 'stage-rollback', 'freeze', 'final-sync', 'reconcile', 'flip', 'burn-in']
        : ['validate', 'rollback-freeze', 'reverse-sync', 'reconcile', 'restore-authority', 'resume-postgres'];
    let attemptedPhase = 'validate';
    try {
        for (const phase of phases) {
            attemptedPhase = phase;
            await controls.audit({ eventType: 'DC10_PHASE_REQUESTED', phase, mode,
                correlationId: input.correlationId, tenantId: input.tenantId, timestampUtc: new Date().toISOString() });
            const record = evidenceSchema.parse(await controls.invoke(phase, input, evidence, mode));
            if (record.phase !== phase || record.tenantId !== input.tenantId || record.correlationId !== input.correlationId
                || new Set(record.domains).size !== input.domains.length || record.domains.length !== input.domains.length
                || input.domains.some(item => !record.domains.includes(item)))
                throw new Error('DC10 evidence binding mismatch');
            const details = record.details;
            if (phase === 'validate') {
                for (const key of ['authorizationVerified', 'pnrAllowed', 'killSwitchClear', 'backupVerified',
                    'schemaVerified', 'phase2Verified', 'exclusiveLeaseHeld', 'durableCheckpointVerified'])
                    requireTrue(details[key], key);
            }
            if (phase === 'stage-rollback')
                requireTrue(details['rollbackVerified'], 'rollback');
            if (phase === 'freeze' || phase === 'rollback-freeze') {
                requireTrue(details['allWritersQuiesced'], 'writer freeze');
                requireZero(details['inFlightMutations'], 'in-flight mutations');
                if (typeof details['settleWindowSeconds'] !== 'number' || details['settleWindowSeconds'] < 60) {
                    throw new Error('DC10 settle window not observed');
                }
            }
            if (['final-sync', 'reverse-sync', 'reconcile'].includes(phase)) {
                requireZero(details['driftRows'], 'drift');
                requireZero(details['unresolvedDifferences'], 'differences');
                requireTrue(details['financialReconciliationPassed'], 'financial reconciliation');
            }
            if (phase === 'flip' || phase === 'restore-authority') {
                const expected = phase === 'flip' ? 'SQL:korenet-sql' : 'POSTGRESQL:korenetprog';
                if (details['writerAuthority'] !== expected)
                    throw new Error('DC10 writer authority mismatch');
                requireTrue(details['registryCompareAndSwapVerified'], 'registry compare-and-swap');
            }
            if (phase === 'burn-in') {
                if (typeof details['observedSeconds'] !== 'number' || details['observedSeconds'] < input.burnInMinutes * 60) {
                    throw new Error('DC10 burn-in duration not observed');
                }
                requireZero(details['dataLossFindings'], 'data loss');
                requireTrue(details['postgresReadOnly'], 'PostgreSQL read-only');
                requireTrue(details['rollbackVerified'], 'rollback');
            }
            if (phase === 'resume-postgres')
                requireTrue(details['allWritersResumed'], 'writer resume');
            evidence.push(record);
            await controls.audit({ eventType: 'DC10_PHASE_VERIFIED', phase, mode, evidenceSha256: record.evidenceSha256,
                correlationId: input.correlationId, tenantId: input.tenantId, timestampUtc: new Date().toISOString() });
        }
        return { status: mode === 'cutover' ? 'CUTOVER_VERIFIED' : 'ROLLBACK_VERIFIED', evidence };
    }
    catch (error) {
        await controls.audit({ eventType: 'DC10_EXECUTION_UNRESOLVED', severity: 'CRITICAL', phase: attemptedPhase, mode,
            correlationId: input.correlationId, tenantId: input.tenantId, timestampUtc: new Date().toISOString(),
            automaticRetry: false, automaticUnfreeze: false });
        throw error;
    }
}
function dc10HttpsControls(input) {
    const endpoint = new URL(input.endpoint);
    if (endpoint.protocol !== 'https:' || endpoint.username || endpoint.password || endpoint.search || endpoint.hash) {
        throw new Error('DC10 requires a credential-free HTTPS control endpoint');
    }
    if (!input.authorization || !Object.keys(input.approvalEnvelope).length)
        throw new Error('DC10 authorization is required');
    const transport = input.transport ?? fetch;
    return {
        audit: input.audit,
        async invoke(phase, parameters, prior, mode) {
            const body = JSON.stringify({ runbookId: dc10AuthorityCutoverRunbook_1.DC10_AUTHORITY_CUTOVER_RUNBOOK_ID, phase, mode, parameters,
                priorEvidence: prior, approvalEnvelope: input.approvalEnvelope });
            const response = await transport(endpoint, {
                method: 'POST', redirect: 'error', signal: AbortSignal.timeout(120000),
                headers: { Authorization: input.authorization, 'Content-Type': 'application/json',
                    'X-Correlation-ID': parameters.correlationId, 'X-Tenant-ID': parameters.tenantId,
                    'Idempotency-Key': (0, node_crypto_1.createHash)('sha256').update(`${parameters.tenantId}:${parameters.idempotencyKey}:${mode}:${phase}`).digest('hex') },
                body,
            });
            if (!response.ok)
                throw new Error(`DC10 control phase failed with HTTP ${response.status}; outcome requires reconciliation`);
            return response.json();
        },
    };
}
//# sourceMappingURL=dc10CutoverCoordinator.js.map