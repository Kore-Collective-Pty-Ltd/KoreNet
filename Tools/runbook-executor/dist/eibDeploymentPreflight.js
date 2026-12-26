"use strict";
Object.defineProperty(exports, "__esModule", { value: true });
exports.validateEibDeploymentPreflight = validateEibDeploymentPreflight;
const node_crypto_1 = require("node:crypto");
const yaml_1 = require("yaml");
const zod_1 = require("zod");
const eibDeploymentProposal_1 = require("./eibDeploymentProposal");
const TENANT_ID = 'c44685be-fd01-4433-a3b6-c46d3e11b82c';
const uuid = zod_1.z.string().uuid();
const name = zod_1.z.string().min(1).max(253);
const metadata = zod_1.z.object({
    name, namespace: name, annotations: zod_1.z.record(zod_1.z.string()).optional(),
    labels: zod_1.z.record(zod_1.z.string()).optional(),
});
const serviceAccountSchema = zod_1.z.object({
    apiVersion: zod_1.z.literal('v1'), kind: zod_1.z.literal('ServiceAccount'), metadata,
}).strict();
const providerSchema = zod_1.z.object({
    apiVersion: zod_1.z.literal('secrets-store.csi.x-k8s.io/v1'),
    kind: zod_1.z.literal('SecretProviderClass'), metadata,
    spec: zod_1.z.object({
        provider: zod_1.z.string(),
        parameters: zod_1.z.object({
            clientID: zod_1.z.string().optional(), tenantId: zod_1.z.string().optional(),
            keyvaultName: name, objects: zod_1.z.string().min(1).max(131072),
            usePodIdentity: zod_1.z.string().optional(), useVMManagedIdentity: zod_1.z.string().optional(),
            userAssignedIdentityID: zod_1.z.string().optional(), useWorkloadIdentity: zod_1.z.string().optional(),
            cloudName: zod_1.z.string().optional(),
        }).strict(),
        secretObjects: zod_1.z.array(zod_1.z.object({
            secretName: name, type: zod_1.z.literal('Opaque'),
            data: zod_1.z.array(zod_1.z.object({ key: name, objectName: name }).strict()).min(1).max(256),
        }).strict()).max(256).optional(),
    }).strict(),
}).strict();
const inputSchema = zod_1.z.object({
    correlationId: uuid, image: zod_1.z.string(), serviceAccount: zod_1.z.string(),
    secretProviderClass: zod_1.z.string(), serviceBusNamespace: zod_1.z.string(),
    credentialReferences: zod_1.z.object(Object.fromEntries(eibDeploymentProposal_1.EIB_CREDENTIAL_SETTINGS.map((setting) => [setting, zod_1.z.object({ name: zod_1.z.string(), key: zod_1.z.string() }).strict()]))).strict(),
}).strict();
const declarationSchema = zod_1.z.object({
    objectName: name, objectAlias: name.optional(),
    objectType: zod_1.z.enum(['secret', 'key', 'cert']), objectVersion: zod_1.z.string().optional(),
}).strict();
function parseYaml(text) {
    const document = (0, yaml_1.parseDocument)(text, { uniqueKeys: true });
    if (document.errors.length || document.warnings.length)
        throw new Error('CSI_OBJECTS_INVALID');
    return document.toJS({ maxAliasCount: 0 });
}
function declarations(text) {
    const outer = zod_1.z.object({ array: zod_1.z.array(zod_1.z.string().min(1).max(16384)).min(1).max(256) })
        .strict().parse(parseYaml(text));
    return outer.array.map((entry) => declarationSchema.parse(parseYaml(entry)));
}
function validateEibDeploymentPreflight(input, serviceAccount, secretProviderClass) {
    const findings = [];
    const fallbackCorrelation = (0, node_crypto_1.randomUUID)();
    const checkedAt = new Date().toISOString();
    let proposal;
    let validatedInput;
    const result = () => ({
        correlationId: proposal?.correlationId ?? fallbackCorrelation,
        causationId: proposal?.causationId ?? fallbackCorrelation,
        timestampUtc: proposal?.timestampUtc ?? checkedAt,
        eventType: proposal?.eventType ?? 'eib.metadata_preflight.rejected',
        status: findings.length === 0 ? 'METADATA_REFERENCES_VERIFIED' : 'NOT_VERIFIED',
        metadataReferencesVerified: findings.length === 0,
        proposalOnly: true,
        registered: false,
        executable: false,
        executionAttempted: false,
        bankAuthenticationVerified: false,
        secretExistenceVerified: false,
        accessRightsVerified: false,
        bankConfigurationEnabledVerified: false,
        federationVerified: false,
        bankReadinessVerified: false,
        findings,
    });
    try {
        validatedInput = inputSchema.parse(input);
        proposal = (0, eibDeploymentProposal_1.prepareEibDeploymentProposal)(validatedInput);
    }
    catch {
        findings.push({ code: 'INPUT_INVALID' });
        return result();
    }
    let account;
    let provider;
    try {
        account = serviceAccountSchema.parse(serviceAccount);
    }
    catch {
        findings.push({ code: 'SERVICE_ACCOUNT_METADATA_INVALID' });
        return result();
    }
    try {
        provider = providerSchema.parse(secretProviderClass);
    }
    catch {
        findings.push({ code: 'SPC_METADATA_INVALID' });
        return result();
    }
    if (account.metadata.namespace !== 'default' || account.metadata.name !== validatedInput.serviceAccount) {
        findings.push({ code: 'SERVICE_ACCOUNT_REFERENCE_MISMATCH' });
    }
    if (provider.metadata.namespace !== 'default' || provider.metadata.name !== validatedInput.secretProviderClass) {
        findings.push({ code: 'SPC_REFERENCE_MISMATCH' });
    }
    const parameters = provider.spec.parameters;
    const annotations = account.metadata.annotations;
    const clientId = annotations?.['azure.workload.identity/client-id'];
    if (!uuid.safeParse(clientId).success || !uuid.safeParse(parameters.clientID).success) {
        findings.push({ code: 'WORKLOAD_IDENTITY_CLIENT_ID_INVALID' });
    }
    else if (clientId?.toLowerCase() !== parameters.clientID?.toLowerCase()) {
        findings.push({ code: 'WORKLOAD_IDENTITY_CLIENT_ID_MISMATCH' });
    }
    const accountTenant = annotations?.['azure.workload.identity/tenant-id'];
    if (parameters.tenantId?.toLowerCase() !== TENANT_ID
        || (accountTenant !== undefined && accountTenant.toLowerCase() !== TENANT_ID)) {
        findings.push({ code: 'TENANT_MISMATCH' });
    }
    if (provider.spec.provider !== 'azure')
        findings.push({ code: 'AZURE_PROVIDER_REQUIRED' });
    if ((parameters.usePodIdentity !== undefined && parameters.usePodIdentity !== 'false')
        || (parameters.useVMManagedIdentity !== undefined && parameters.useVMManagedIdentity !== 'false')
        || (parameters.userAssignedIdentityID !== undefined && parameters.userAssignedIdentityID !== '')
        || (parameters.useWorkloadIdentity !== undefined && parameters.useWorkloadIdentity !== 'true')
        || Object.keys(annotations ?? {}).some((key) => key.startsWith('aadpodidbinding'))
        || Object.keys(account.metadata.labels ?? {}).some((key) => key.startsWith('aadpodidbinding'))) {
        findings.push({ code: 'LEGACY_OR_UNSUPPORTED_IDENTITY' });
    }
    let objects;
    try {
        objects = declarations(parameters.objects);
    }
    catch {
        findings.push({ code: 'CSI_OBJECTS_INVALID' });
        return result();
    }
    const mountedNames = new Set();
    const mountedTypes = new Map();
    const sourceObjects = new Set();
    for (const object of objects) {
        const mountedName = object.objectAlias ?? object.objectName;
        const source = JSON.stringify([object.objectType, object.objectName]);
        if (mountedNames.has(mountedName) || sourceObjects.has(source)) {
            findings.push({ code: 'CSI_OBJECT_DECLARATION_DUPLICATE' });
        }
        mountedNames.add(mountedName);
        mountedTypes.set(mountedName, object.objectType);
        sourceObjects.add(source);
    }
    const syncedSecrets = new Set();
    const mappings = new Map();
    const mappingObjects = new Map();
    for (const secret of provider.spec.secretObjects ?? []) {
        if (syncedSecrets.has(secret.secretName))
            findings.push({ code: 'CSI_SYNC_MAPPING_DUPLICATE' });
        syncedSecrets.add(secret.secretName);
        for (const mapping of secret.data) {
            const reference = JSON.stringify([secret.secretName, mapping.key]);
            const count = (mappings.get(reference) ?? 0) + 1;
            mappings.set(reference, count);
            mappingObjects.set(reference, mapping.objectName);
            if (count > 1)
                findings.push({ code: 'CSI_SYNC_MAPPING_DUPLICATE' });
            if (!mountedNames.has(mapping.objectName))
                findings.push({ code: 'CSI_OBJECT_DECLARATION_MISSING' });
        }
    }
    for (const setting of eibDeploymentProposal_1.EIB_CREDENTIAL_SETTINGS) {
        const reference = validatedInput.credentialReferences[setting];
        if (!mappings.has(JSON.stringify([reference.name, reference.key]))) {
            findings.push({ code: 'CSI_REFERENCE_NOT_VERIFIED_OTHER_HYDRATION_EVIDENCE_REQUIRED', setting });
        }
        else {
            const objectName = mappingObjects.get(JSON.stringify([reference.name, reference.key]));
            if (objectName && mountedTypes.has(objectName) && mountedTypes.get(objectName) !== 'secret') {
                findings.push({ code: 'CSI_CREDENTIAL_OBJECT_TYPE_UNSUPPORTED', setting });
            }
        }
    }
    return result();
}
//# sourceMappingURL=eibDeploymentPreflight.js.map