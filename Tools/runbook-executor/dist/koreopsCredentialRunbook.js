"use strict";
Object.defineProperty(exports, "__esModule", { value: true });
exports.koreopsCredentialParametersSchema = exports.koreopsBindingReferencesSchema = exports.KOREOPS_CREDENTIAL_RUNBOOK_ID = void 0;
exports.koreopsBindingManifests = koreopsBindingManifests;
exports.dispatchKoreopsCredentialRunbook = dispatchKoreopsCredentialRunbook;
const node_crypto_1 = require("node:crypto");
const identity_1 = require("@azure/identity");
const keyvault_secrets_1 = require("@azure/keyvault-secrets");
const zod_1 = require("zod");
exports.KOREOPS_CREDENTIAL_RUNBOOK_ID = 'RB-KOREOPS-CREDENTIAL-PROVISION-001';
const vaultUrl = 'https://koreconfigsa.vault.azure.net';
const owner = 'koreops-readonly';
const versionSchema = zod_1.z.string().regex(/^[a-f0-9]{32}$/);
exports.koreopsBindingReferencesSchema = zod_1.z.object({
    issuanceId: versionSchema,
    jwtVersion: versionSchema,
    aesVersion: versionSchema,
    bearerId: versionSchema,
    bearerVersion: versionSchema,
}).strict();
function koreopsBindingManifests(input, correlationId) {
    const references = exports.koreopsBindingReferencesSchema.parse(input);
    return [
        { id: references.issuanceId, suffix: 'backend', entries: [
                { id: references.issuanceId, purpose: 'jwt-signing-key', version: references.jwtVersion },
                { id: references.issuanceId, purpose: 'aes256-key', version: references.aesVersion },
            ] },
        { id: references.bearerId, suffix: 'mcp', entries: [
                { id: references.bearerId, purpose: 'mcp-bearer', version: references.bearerVersion },
            ] },
    ].map(binding => {
        const name = `koreops-${binding.id}-${binding.suffix}`;
        return {
            apiVersion: 'secrets-store.csi.x-k8s.io/v1', kind: 'SecretProviderClass',
            metadata: { name, namespace: 'korenet-copilot', annotations: { 'korenet.cloud/correlation-id': correlationId } },
            spec: { provider: 'azure', parameters: {
                    usePodIdentity: 'false', clientID: 'ec1afaf7-4fd5-4fb3-95e4-4d1fada2ab72',
                    keyvaultName: 'koreconfigsa', tenantId: 'c44685be-fd01-4433-a3b6-c46d3e11b82c',
                    objects: 'array:\n' + binding.entries.map(entry => `  - |\n    objectName: koreops-${entry.id}-${entry.purpose}\n    objectType: secret\n    objectVersion: ${entry.version}\n    objectAlias: ${entry.purpose}\n`).join(''),
                }, secretObjects: [{ secretName: name, type: 'Opaque',
                        data: binding.entries.map(entry => ({ objectName: entry.purpose, key: entry.purpose })) }] },
        };
    });
}
exports.koreopsCredentialParametersSchema = zod_1.z.object({
    execute: zod_1.z.boolean().default(false),
    tokenLifetimeMinutes: zod_1.z.number().int().min(15).max(1440).default(60),
    renewal: zod_1.z.object({ issuanceId: versionSchema, jwtVersion: versionSchema, aesVersion: versionSchema }).strict().optional(),
    executionIntentObject: zod_1.z.object({
        runbookId: zod_1.z.literal(exports.KOREOPS_CREDENTIAL_RUNBOOK_ID),
        requestedAction: zod_1.z.enum(['PROVISION_DEDICATED_KOREOPS_CREDENTIALS', 'RENEW_KOREOPS_BEARER_ONLY']),
        movesMoney: zod_1.z.literal(false),
    }).strict(),
}).strict().refine(value => (value.executionIntentObject.requestedAction === 'RENEW_KOREOPS_BEARER_ONLY') === !!value.renewal);
function store() {
    const client = new keyvault_secrets_1.SecretClient(vaultUrl, new identity_1.DefaultAzureCredential(), {
        retryOptions: { maxRetries: 0 },
    });
    return {
        read: async (name, version) => {
            const secret = await client.getSecret(name, { version, abortSignal: AbortSignal.timeout(20000) });
            return { name: secret.name, version: secret.properties.version, value: secret.value,
                tags: secret.properties.tags, enabled: secret.properties.enabled,
                expiresOn: secret.properties.expiresOn, notBefore: secret.properties.notBefore };
        },
        find: async (correlationId) => {
            const found = [];
            for await (const properties of client.listPropertiesOfSecrets({ abortSignal: AbortSignal.timeout(20000) })) {
                if (properties.tags?.owner === owner && properties.tags?.correlationId === correlationId)
                    found.push({ name: properties.name, tags: properties.tags });
            }
            return found;
        },
        write: async (name, value, tags, expiresOn) => {
            const secret = await client.setSecret(name, value, {
                tags, enabled: true, expiresOn, contentType: 'application/vnd.korenet.koreops-credential',
                abortSignal: AbortSignal.timeout(20000),
            });
            return { name: secret.name, version: secret.properties.version, tags: secret.properties.tags };
        },
    };
}
async function dispatchKoreopsCredentialRunbook(correlationId, confirmationPhrase, runbookId, parameters, suppliedStore) {
    const parsed = exports.koreopsCredentialParametersSchema.safeParse(parameters);
    const references = [];
    const attemptedNames = [];
    const result = (ok, detail, additional = {}) => ({
        status: ok ? 'COMPLETED' : 'FAILED', exitCode: ok ? 0 : 1, stderrTail: ok ? '' : detail,
        stdoutTail: JSON.stringify({ correlationId, causationId: correlationId, timestampUtc: new Date().toISOString(),
            eventType: 'KOREOPS_CREDENTIAL_PROVISION_RESULT', runbookId, detail, vaultUrl, references,
            attemptedNames, valuesDisclosed: false, workloadsChanged: false, databaseChanged: false, ...additional }),
    });
    if (runbookId !== exports.KOREOPS_CREDENTIAL_RUNBOOK_ID || !zod_1.z.string().uuid().safeParse(correlationId).success || !parsed.success)
        return result(false, 'Invalid credential provisioning parameters');
    if (confirmationPhrase !== `CONFIRM RUNBOOK EXECUTION: ${runbookId}`)
        return result(false, 'Confirmation mismatch');
    if (!parsed.data.execute)
        return result(true, 'DRY_RUN: plan only; no random credentials generated and no Key Vault access', {
            purposes: parsed.data.renewal ? ['mcp-bearer'] : ['jwt-signing-key', 'aes256-key', 'mcp-bearer'], tokenLifetimeMinutes: parsed.data.tokenLifetimeMinutes,
        });
    try {
        const vault = suppliedStore ?? store();
        const previous = await vault.find(correlationId);
        if (previous.length)
            return result(false, 'Prior issuance exists for this correlation; reconcile recorded references before retrying; no new secrets created', {
                existingNames: previous.map(secret => secret.name),
            });
        const bearerId = (0, node_crypto_1.randomUUID)().replace(/-/g, '');
        const issuanceId = parsed.data.renewal?.issuanceId ?? bearerId;
        const now = Math.floor(Date.now() / 1000);
        const expires = now + parsed.data.tokenLifetimeMinutes * 60;
        let jwtKey;
        if (parsed.data.renewal) {
            if (!vault.read)
                throw new Error('Pinned key read unavailable');
            const name = `koreops-${issuanceId}-jwt-signing-key`;
            const saved = await vault.read(name, parsed.data.renewal.jwtVersion);
            if (saved.name !== name || saved.version !== parsed.data.renewal.jwtVersion || saved.enabled !== true ||
                saved.tags?.owner !== owner || saved.tags?.issuanceId !== issuanceId || saved.tags?.purpose !== 'jwt-signing-key' ||
                (saved.notBefore && saved.notBefore.getTime() > Date.now()) ||
                (saved.expiresOn && saved.expiresOn.getTime() <= expires * 1000) ||
                !saved.value || Buffer.from(saved.value, 'base64').length !== 64 ||
                Buffer.from(saved.value, 'base64').toString('base64') !== saved.value)
                throw new Error('Signing key metadata or value invalid');
            jwtKey = saved.value;
            references.push({ purpose: 'jwt-signing-key', name, version: saved.version }, { purpose: 'aes256-key', name: `koreops-${issuanceId}-aes256-key`, version: parsed.data.renewal.aesVersion });
        }
        else {
            jwtKey = (0, node_crypto_1.randomBytes)(64).toString('base64');
        }
        const header = Buffer.from(JSON.stringify({ alg: 'HS256', typ: 'JWT' })).toString('base64url');
        const payload = Buffer.from(JSON.stringify({
            iss: 'korenet.cloud', aud: 'api.korenet.cloud', sub: 'mcp-koreops', scope: 'koreops.read',
            iat: now, nbf: now, exp: expires, jti: (0, node_crypto_1.randomUUID)(),
        })).toString('base64url');
        const signature = (0, node_crypto_1.createHmac)('sha256', Buffer.from(jwtKey, 'utf8')).update(`${header}.${payload}`).digest('base64url');
        const issued = [
            ...(!parsed.data.renewal ? [
                { purpose: 'jwt-signing-key', value: jwtKey, expiresOn: undefined },
                { purpose: 'aes256-key', value: (0, node_crypto_1.randomBytes)(32).toString('base64'), expiresOn: undefined },
            ] : []),
            { purpose: 'mcp-bearer', value: `${header}.${payload}.${signature}`, expiresOn: new Date(expires * 1000) },
        ];
        for (const item of issued) {
            const name = `koreops-${item.purpose === 'mcp-bearer' ? bearerId : issuanceId}-${item.purpose}`;
            attemptedNames.push(name);
            const saved = await vault.write(name, item.value, { owner, correlationId, issuanceId, purpose: item.purpose }, item.expiresOn);
            if (saved.name !== name || !versionSchema.safeParse(saved.version).success)
                throw new Error('Secret version not verified');
            references.push({ purpose: item.purpose, name, version: saved.version });
        }
        const backendBinding = `koreops-${issuanceId}-backend`;
        const mcpBinding = `koreops-${bearerId}-mcp`;
        const bindingReferences = { issuanceId, bearerId,
            jwtVersion: references.find(reference => reference.purpose === 'jwt-signing-key').version,
            aesVersion: references.find(reference => reference.purpose === 'aes256-key').version,
            bearerVersion: references.find(reference => reference.purpose === 'mcp-bearer').version };
        return result(true, parsed.data.renewal ? 'Renewed bearer only; original JWT/AES versions preserved; bindings not applied' : 'Created dedicated credentials in Key Vault; bindings and authenticated verification remain separate', {
            issuanceId, bearerId, keysRotated: false, bearerExpiresAt: new Date(expires * 1000).toISOString(),
            encryptionRotation: 'No automatic rotation; preserve keys required to decrypt retained records',
            bindingReferences, bindingManifests: koreopsBindingManifests(bindingReferences, correlationId),
            rolloutReferences: {
                jwt: { name: backendBinding, key: 'jwt-signing-key' }, encryption: { name: backendBinding, key: 'aes256-key' },
                bearer: { name: mcpBinding, key: 'mcp-bearer' },
            },
            requiredCsiMounts: [backendBinding, mcpBinding].map(name => ({
                volume: { name, csi: { driver: 'secrets-store.csi.k8s.io', readOnly: true, volumeAttributes: { secretProviderClass: name } } },
                volumeMount: { name, mountPath: `/mnt/secrets-store/${name}`, readOnly: true },
            })),
            bindingStatus: 'PREPARED_NOT_APPLIED: verify CSI identity access, apply bindings and mount on respective consumers through approved runbook',
        });
    }
    catch {
        return result(false, 'Credential issuance failed or returned ambiguously; retain and reconcile attempted names; no automatic deletion or shared-key rotation');
    }
}
//# sourceMappingURL=koreopsCredentialRunbook.js.map