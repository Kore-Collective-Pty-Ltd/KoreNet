"use strict";
Object.defineProperty(exports, "__esModule", { value: true });
exports.ledgerFreezeIssuerKeySchema = exports.ISSUER_KEY_RESERVATION_PARTITION = exports.ISSUER_KEY_NAME = exports.LEDGER_FREEZE_ISSUER_KEY_ID = void 0;
exports.dispatchLedgerFreezeIssuerKeyRunbook = dispatchLedgerFreezeIssuerKeyRunbook;
const node_crypto_1 = require("node:crypto");
const identity_1 = require("@azure/identity");
const keyvault_keys_1 = require("@azure/keyvault-keys");
const data_tables_1 = require("@azure/data-tables");
const zod_1 = require("zod");
exports.LEDGER_FREEZE_ISSUER_KEY_ID = 'RB-LEDGER-FREEZE-ISSUER-KEY-PROVISION-001';
exports.ISSUER_KEY_NAME = 'lf-evidence-sacbliquidityops';
exports.ISSUER_KEY_RESERVATION_PARTITION = 'ledger-freeze-issuer-key-v1';
const vaultUrl = 'https://koreconfigsa.vault.azure.net';
const tenantId = 'c44685be-fd01-4433-a3b6-c46d3e11b82c';
const issuer = 'sacbliquidityops@korenet.cloud';
exports.ledgerFreezeIssuerKeySchema = zod_1.z.object({
    tenantId: zod_1.z.literal(tenantId), issuer: zod_1.z.literal(issuer), provisioningId: zod_1.z.string().uuid(),
    execute: zod_1.z.boolean().default(false),
    executionIntentObject: zod_1.z.object({
        runbookId: zod_1.z.literal(exports.LEDGER_FREEZE_ISSUER_KEY_ID),
        requestedAction: zod_1.z.literal('PROVISION_DISABLED_EVIDENCE_KEY'),
        registryMutation: zod_1.z.literal(false), roleGrants: zod_1.z.literal(false),
    }).strict(),
}).strict();
function statusCode(error) {
    return typeof error === 'object' && error !== null && 'statusCode' in error
        && typeof error.statusCode === 'number' ? error.statusCode : undefined;
}
function publicBinding(key, provisioningId) {
    const material = key.key;
    if (!material?.n || !material.e || material.kty !== 'RSA' || key.name !== exports.ISSUER_KEY_NAME
        || !key.id?.startsWith(`${vaultUrl}/keys/${exports.ISSUER_KEY_NAME}/`)
        || !/^[a-f0-9]{32}$/.test(key.id.split('/').at(-1) ?? '')
        || key.properties.version !== key.id.split('/').at(-1)
        || key.properties.enabled !== false || key.properties.exportable !== false
        || key.properties.tags?.provisioningId !== provisioningId
        || key.properties.tags?.purpose !== 'ledger-freeze-evidence-only'
        || key.properties.tags?.issuer !== issuer
        || material.keyOps?.length !== 2 || !material.keyOps.includes('sign') || !material.keyOps.includes('verify'))
        throw new Error('Dedicated key properties or ownership markers differ');
    const publicKey = (0, node_crypto_1.createPublicKey)({ format: 'jwk', key: {
            kty: 'RSA', n: Buffer.from(material.n).toString('base64url'), e: Buffer.from(material.e).toString('base64url'),
        } });
    if (publicKey.asymmetricKeyDetails?.modulusLength !== 3072)
        throw new Error('RSA-3072 required');
    return { keyId: key.id,
        publicKeyFingerprintSha256: (0, node_crypto_1.createHash)('sha256').update(publicKey.export({ format: 'der', type: 'spki' })).digest('hex'),
        keyEnabled: false, identityBindingVerified: false, issuerEnrolled: false,
        signingAuthorityGranted: false, signatureChallengeVerified: false };
}
async function dispatchLedgerFreezeIssuerKeyRunbook(input, correlationId, dependencies) {
    zod_1.z.string().uuid().parse(correlationId);
    let outcome = 'NOT_STARTED';
    try {
        const request = exports.ledgerFreezeIssuerKeySchema.parse(input);
        if (dependencies.env.EXECUTOR_TENANT_ID !== tenantId)
            throw new Error('Executor tenant mismatch');
        const common = { runbookId: exports.LEDGER_FREEZE_ISSUER_KEY_ID, correlationId, tenantId, issuer,
            vaultUrl, keyName: exports.ISSUER_KEY_NAME, provisioningId: request.provisioningId,
            registryMutation: false, roleGrants: false, executionSigningAuthorized: false };
        const result = (detail) => ({ status: 'COMPLETED', exitCode: 0, stderrTail: '',
            stdoutTail: JSON.stringify({ ...common, ...detail }) });
        if (!request.execute)
            return result({ status: 'PLAN_ONLY', keyCreated: false, keyInspected: false });
        const endpoint = new URL(zod_1.z.string().url().parse(dependencies.env.KORENET_APPROVAL_NONCE_TABLE_ENDPOINT));
        if (endpoint.protocol !== 'https:' || !/^[a-z0-9]+\.table\.core\.windows\.net$/.test(endpoint.hostname)
            || endpoint.username || endpoint.password || endpoint.port || endpoint.search || endpoint.hash || endpoint.pathname !== '/')
            throw new Error('Approved Azure Table endpoint required');
        const tableName = zod_1.z.string().regex(/^[A-Za-z][A-Za-z0-9]{2,62}$/)
            .parse(dependencies.env.KORENET_APPROVAL_NONCE_TABLE_NAME);
        const credential = new identity_1.DefaultAzureCredential({ tenantId });
        const keys = dependencies.keys ?? new keyvault_keys_1.KeyClient(vaultUrl, credential, { retryOptions: { maxRetries: 0 } });
        const reservations = dependencies.reservations ?? new data_tables_1.TableClient(endpoint.origin, tableName, credential, { retryOptions: { maxRetries: 0 } });
        let existing;
        try {
            existing = await keys.getKey(exports.ISSUER_KEY_NAME);
        }
        catch (error) {
            if (statusCode(error) !== 404)
                throw error;
        }
        const verifyVersion = async (key) => {
            const binding = publicBinding(key, request.provisioningId);
            let versions = 0;
            for await (const version of keys.listPropertiesOfKeyVersions(exports.ISSUER_KEY_NAME)) {
                if (++versions > 1 || version.id !== key.id)
                    throw new Error('Unexpected additional key version');
            }
            if (versions !== 1)
                throw new Error('Key version cannot be reconciled');
            return binding;
        };
        if (existing)
            return result({ status: 'EXISTING_DISABLED_KEY_VERIFIED', keyCreated: false,
                ...await verifyVersion(existing) });
        let deleted = false;
        try {
            await keys.getDeletedKey(exports.ISSUER_KEY_NAME);
            deleted = true;
        }
        catch (error) {
            if (statusCode(error) !== 404)
                throw error;
        }
        if (deleted)
            throw new Error('Soft-deleted key requires separate recovery');
        outcome = 'RESERVATION_UNKNOWN';
        await reservations.createEntity({ partitionKey: exports.ISSUER_KEY_RESERVATION_PARTITION, rowKey: `${tenantId}:${exports.ISSUER_KEY_NAME}`,
            tenantId, provisioningId: request.provisioningId, correlationId, createdAtUtc: new Date().toISOString(),
            purpose: 'ledger-freeze-evidence-only' });
        outcome = 'KEY_CREATION_UNKNOWN';
        const created = await keys.createRsaKey(exports.ISSUER_KEY_NAME, {
            keySize: 3072, keyOps: ['sign', 'verify'], enabled: false, exportable: false,
            tags: { provisioningId: request.provisioningId, issuer, purpose: 'ledger-freeze-evidence-only' },
        });
        const createdBinding = publicBinding(created, request.provisioningId);
        const observed = await keys.getKey(exports.ISSUER_KEY_NAME, { version: created.properties.version });
        const observedBinding = await verifyVersion(observed);
        if (createdBinding.keyId !== observedBinding.keyId
            || createdBinding.publicKeyFingerprintSha256 !== observedBinding.publicKeyFingerprintSha256)
            throw new Error('Key readback differs');
        return result({ status: 'DISABLED_KEY_PROVISIONED', keyCreated: true, ...observedBinding });
    }
    catch {
        await dependencies.reportFailure({ correlationId, causationId: correlationId, tenantId,
            timestampUtc: new Date().toISOString(), source: 'ledger-freeze-issuer-key', severity: 'HIGH',
            eventType: 'LEDGER_FREEZE_ISSUER_KEY_PROVISION_FAILED', outcome });
        throw new Error(`Issuer key provisioning ${outcome}; reconcile before retry; correlationId=${correlationId}`);
    }
}
//# sourceMappingURL=ledgerFreezeIssuerKeyRunbook.js.map