"use strict";
Object.defineProperty(exports, "__esModule", { value: true });
exports.GLOBAL_VAULT_PAIR_MIRROR_RUNBOOK_ID = void 0;
exports.executeGlobalVaultPairMirrorRunbook = executeGlobalVaultPairMirrorRunbook;
const node_crypto_1 = require("node:crypto");
exports.GLOBAL_VAULT_PAIR_MIRROR_RUNBOOK_ID = 'RB-GLOBAL-VAULT-PAIR-MIRROR-001';
const FORBIDDEN_ACTION_KEYS = new Set([
    'releaseFunds',
    'dissolvePairings',
    'reinstatePairings',
    'syncMasterVault',
    'executePayment',
    'executeSettlement',
]);
function requiredString(value, name) {
    if (typeof value !== 'string' || value.trim().length === 0) {
        throw new Error(`Missing required parameter: ${name}`);
    }
    return value.trim();
}
function requiredObject(value, name) {
    if (typeof value !== 'object' || value === null || Array.isArray(value)) {
        throw new Error(`Missing required parameter object: ${name}`);
    }
    return value;
}
function assertSha256(value, name) {
    if (!/^[a-f0-9]{64}$/.test(value)) {
        throw new Error(`${name} must be a lowercase SHA-256 digest`);
    }
}
function validateTarget(value, index) {
    const target = requiredObject(value, `targets[${index}]`);
    const currency = requiredString(target['currency'], `targets[${index}].currency`).toUpperCase();
    if (!/^[A-Z]{3}$/.test(currency)) {
        throw new Error(`targets[${index}].currency must be an ISO 4217 alpha-3 code`);
    }
    const bankBalanceMinor = requiredString(target['bankBalanceMinor'], `targets[${index}].bankBalanceMinor`);
    if (!/^(?:0|[1-9]\d*)$/.test(bankBalanceMinor)) {
        throw new Error(`targets[${index}].bankBalanceMinor must be a non-negative integer string`);
    }
    const bankBalanceAsOf = requiredString(target['bankBalanceAsOf'], `targets[${index}].bankBalanceAsOf`);
    if (Number.isNaN(Date.parse(bankBalanceAsOf))) {
        throw new Error(`targets[${index}].bankBalanceAsOf must be an ISO-8601 timestamp`);
    }
    return {
        vaultId: requiredString(target['vaultId'], `targets[${index}].vaultId`),
        bankAccountId: requiredString(target['bankAccountId'], `targets[${index}].bankAccountId`),
        epochId: requiredString(target['epochId'], `targets[${index}].epochId`),
        currency,
        bankBalanceMinor,
        bankBalanceAsOf,
    };
}
function executeGlobalVaultPairMirrorRunbook(options) {
    const { parameters, correlationId } = options;
    for (const key of FORBIDDEN_ACTION_KEYS) {
        if (key in parameters) {
            throw new Error(`Forbidden pair/mirror parameter: ${key}`);
        }
    }
    const intent = requiredObject(parameters['executionIntentObject'], 'executionIntentObject');
    if (intent['runbookId'] !== exports.GLOBAL_VAULT_PAIR_MIRROR_RUNBOOK_ID) {
        throw new Error(`executionIntentObject.runbookId must be ${exports.GLOBAL_VAULT_PAIR_MIRROR_RUNBOOK_ID}`);
    }
    if (intent['requestedAction'] !== 'PAIR_AND_MIRROR_DIGEST_PINNED_VAULT_INVENTORY') {
        throw new Error('executionIntentObject.requestedAction must be PAIR_AND_MIRROR_DIGEST_PINNED_VAULT_INVENTORY');
    }
    const inventoryPath = requiredString(parameters['inventoryPath'], 'inventoryPath');
    const inventorySha256 = requiredString(parameters['inventorySha256'], 'inventorySha256');
    assertSha256(inventorySha256, 'inventorySha256');
    if (!Array.isArray(parameters['targets']) || parameters['targets'].length === 0) {
        throw new Error('targets must be a non-empty array observed from the digest-pinned inventory');
    }
    const targets = parameters['targets'].map(validateTarget);
    const identities = new Set();
    for (const target of targets) {
        const identity = `${target.vaultId}|${target.bankAccountId}`;
        if (identities.has(identity)) {
            throw new Error(`Duplicate vault/account target: ${identity}`);
        }
        identities.add(identity);
    }
    const pairAdapter = requiredObject(parameters['pairAdapter'], 'pairAdapter');
    const mirrorAdapter = requiredObject(parameters['mirrorAdapter'], 'mirrorAdapter');
    const pairAdapterKind = requiredString(pairAdapter['kind'], 'pairAdapter.kind');
    const mirrorAdapterKind = requiredString(mirrorAdapter['kind'], 'mirrorAdapter.kind');
    const pairAdapterReady = pairAdapterKind === 'AUTHENTICATED_INTERNAL_API' && pairAdapter['ready'] === true;
    const mirrorAdapterReady = mirrorAdapterKind === 'MTLS_GRPC_BANK_VAULT_MIRROR' && mirrorAdapter['ready'] === true;
    const blockers = [];
    if (!pairAdapterReady) {
        blockers.push('A credentialed internal pairing adapter is required; anonymous and sovereign-override soft-pass endpoints are forbidden.');
    }
    if (!mirrorAdapterReady) {
        blockers.push('An mTLS BankVaultMirrorGrpcService adapter with persisted-state verification is required.');
    }
    const plan = {
        runbookId: exports.GLOBAL_VAULT_PAIR_MIRROR_RUNBOOK_ID,
        inventoryPath,
        inventorySha256,
        targets,
        pairAdapterKind,
        mirrorAdapterKind,
    };
    const planSha256 = (0, node_crypto_1.createHash)('sha256').update(JSON.stringify(plan)).digest('hex');
    return {
        status: 'COMPLETED',
        runbookId: exports.GLOBAL_VAULT_PAIR_MIRROR_RUNBOOK_ID,
        correlationId,
        executedAt: new Date().toISOString(),
        executionStatus: !pairAdapterReady
            ? 'BLOCKED_MISSING_CREDENTIALED_PAIR_ADAPTER'
            : !mirrorAdapterReady
                ? 'BLOCKED_MISSING_CREDENTIALED_MIRROR_ADAPTER'
                : 'PAIR_MIRROR_PLAN_VALIDATED',
        inventory: { path: inventoryPath, sha256: inventorySha256, targetCount: targets.length },
        targets,
        planSha256,
        pairingsWritten: false,
        mirrorsWritten: false,
        fundsReleased: false,
        pairingsDissolved: false,
        paymentOrSettlementTriggered: false,
        blockers,
    };
}
//# sourceMappingURL=globalVaultPairMirrorRunbook.js.map