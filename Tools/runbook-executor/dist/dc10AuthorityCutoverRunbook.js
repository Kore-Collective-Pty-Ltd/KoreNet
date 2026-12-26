"use strict";
Object.defineProperty(exports, "__esModule", { value: true });
exports.DC10_AUTHORITY_CUTOVER_RUNBOOK_ID = void 0;
exports.prepareDc10AuthorityCutover = prepareDc10AuthorityCutover;
const node_crypto_1 = require("node:crypto");
const yaml_1 = require("yaml");
const zod_1 = require("zod");
exports.DC10_AUTHORITY_CUTOVER_RUNBOOK_ID = 'RB-DC10-AUTHORITY-CUTOVER-001';
const digest = (content) => (0, node_crypto_1.createHash)('sha256').update(content).digest('hex');
const allowedDomains = zod_1.z.enum(['PAYMENT_LIFECYCLE', 'SETTLEMENT_STATE', 'LEDGER_ENTRIES', 'RECONCILIATION_STATE']);
const proofSchema = zod_1.z.object({
    tenantId: zod_1.z.string().uuid(),
    correlationId: zod_1.z.string().uuid(),
    verdict: zod_1.z.literal('PASS'),
    writeQuiesced: zod_1.z.literal(true),
    settleWindowSeconds: zod_1.z.number().int().min(60),
    inFlightMutations: zod_1.z.literal(0),
    rollbackVerified: zod_1.z.literal(true),
    backupVerified: zod_1.z.literal(true),
    phase2SeveranceEvidenceId: zod_1.z.string().min(1),
    domains: zod_1.z.array(zod_1.z.object({
        domain: allowedDomains,
        driftRows: zod_1.z.literal(0),
        unresolvedDifferences: zod_1.z.literal(0),
        financialReconciliationPassed: zod_1.z.literal(true),
        writerAuthority: zod_1.z.literal('SQL:korenet-sql'),
    }).strict()).min(1),
}).strict();
function prepareDc10AuthorityCutover(input) {
    zod_1.z.string().uuid().parse(input.tenantId);
    zod_1.z.string().uuid().parse(input.correlationId);
    if (digest(input.registryYaml) !== input.expectedRegistrySha256
        || digest(input.reconciliationJson) !== input.dc9ReproofSha256) {
        throw new Error('DC10 registry or reconciliation evidence hash mismatch');
    }
    const requested = zod_1.z.array(allowedDomains).min(1).parse(input.domains);
    if (new Set(requested).size !== requested.length)
        throw new Error('DC10 duplicate requested domain');
    const proof = proofSchema.parse(JSON.parse(input.reconciliationJson));
    if (proof.tenantId !== input.tenantId || proof.correlationId !== input.correlationId) {
        throw new Error('DC10 evidence tenant or correlation mismatch');
    }
    const proven = proof.domains.map(item => item.domain);
    if (new Set(proven).size !== proven.length || proven.length !== requested.length
        || requested.some(domain => !proven.includes(domain))) {
        throw new Error('DC10 evidence domain coverage mismatch');
    }
    const document = (0, yaml_1.parseDocument)(input.registryYaml, { uniqueKeys: true });
    if (document.errors.length)
        throw new Error('DC10 authority registry YAML is invalid');
    const domains = document.get('domains', true);
    if (!(0, yaml_1.isSeq)(domains))
        throw new Error('DC10 registry domains must be a sequence');
    const seen = new Set();
    const changedDomains = [];
    for (const node of domains.items) {
        if (!(0, yaml_1.isMap)(node))
            throw new Error('DC10 registry domain must be a mapping');
        const domain = zod_1.z.string().min(1).parse(node.get('domain'));
        if (seen.has(domain))
            throw new Error('DC10 duplicate registry domain');
        seen.add(domain);
        if (!requested.some(item => item === domain))
            continue;
        if (node.get('targetAuthority') !== 'SQL:korenet-sql')
            throw new Error('DC10 target authority mismatch');
        const current = node.get('currentAuthority');
        if (current === 'SQL:korenet-sql' && node.get('migrationRequired') === false)
            continue;
        if (current !== 'POSTGRESQL:korenetprog' || node.get('migrationRequired') !== true) {
            throw new Error('DC10 unexpected source authority or migration state');
        }
        node.set('currentAuthority', 'SQL:korenet-sql');
        node.set('migrationRequired', false);
        changedDomains.push(domain);
    }
    if (requested.some(domain => !seen.has(domain)))
        throw new Error('DC10 requested domain is missing');
    const registryYaml = changedDomains.length ? document.toString() : input.registryYaml;
    return {
        runbookId: exports.DC10_AUTHORITY_CUTOVER_RUNBOOK_ID,
        correlationId: input.correlationId, tenantId: input.tenantId,
        eventType: 'DC10_AUTHORITY_CUTOVER_PREPARED', timestampUtc: new Date().toISOString(),
        status: changedDomains.length ? 'PREPARED' : 'ALREADY_DECLARED_SQL',
        sourceSha256: input.expectedRegistrySha256, targetSha256: digest(registryYaml),
        changedDomains, registryYaml, authorityCutover: false, executionEnabled: false,
    };
}
//# sourceMappingURL=dc10AuthorityCutoverRunbook.js.map