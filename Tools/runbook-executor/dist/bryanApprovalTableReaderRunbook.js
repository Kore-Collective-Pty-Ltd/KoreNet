"use strict";
Object.defineProperty(exports, "__esModule", { value: true });
exports.bryanTableReaderAssignmentId = exports.bryanTableReaderTarget = exports.BRYAN_APPROVAL_TABLE_READER_RUNBOOK_ID = void 0;
exports.bryanApprovalTableReaderRegistration = bryanApprovalTableReaderRegistration;
exports.bryanTableReaderSnapshot = bryanTableReaderSnapshot;
exports.createBryanTableReaderPort = createBryanTableReaderPort;
exports.dispatchBryanApprovalTableReaderRunbook = dispatchBryanApprovalTableReaderRunbook;
const node_crypto_1 = require("node:crypto");
const identity_1 = require("@azure/identity");
const uuid_1 = require("uuid");
const zod_1 = require("zod");
exports.BRYAN_APPROVAL_TABLE_READER_RUNBOOK_ID = 'RB-BRYAN-APPROVAL-TABLE-READER-001';
const subscription = '/subscriptions/5ebb02ce-71f3-409b-91d3-e33bd7352b03';
exports.bryanTableReaderTarget = {
    tenantId: 'c44685be-fd01-4433-a3b6-c46d3e11b82c',
    principalId: 'b4847d85-c1dd-47b0-8dd3-926d0b1b2038',
    principalType: 'User',
    roleDefinitionId: `${subscription}/providers/Microsoft.Authorization/roleDefinitions/76199698-9eea-4c19-bc75-cec21354c6b6`,
    scope: `${subscription}/resourceGroups/korenetprod/providers/Microsoft.Storage/storageAccounts/koreconfigsa/tableServices/default/tables/RunbookApprovalNonces`,
};
const target = exports.bryanTableReaderTarget;
exports.bryanTableReaderAssignmentId = `${target.scope}/providers/Microsoft.Authorization/roleAssignments/${(0, uuid_1.v5)(`${target.scope.toLowerCase()}|${target.principalId}|${target.roleDefinitionId.toLowerCase()}`, uuid_1.v5.URL)}`;
const assignmentSchema = zod_1.z.object({
    id: zod_1.z.string().min(1),
    properties: zod_1.z.object({
        principalId: zod_1.z.string().uuid(), principalType: zod_1.z.string(),
        roleDefinitionId: zod_1.z.string().min(1), scope: zod_1.z.string().min(1),
        condition: zod_1.z.string().nullable().optional(),
        conditionVersion: zod_1.z.string().nullable().optional(),
    }),
});
const parametersSchema = zod_1.z.object({
    execute: zod_1.z.boolean().default(false),
    observedAssignmentsSha256: zod_1.z.string().regex(/^[a-f0-9]{64}$/).optional(),
    executionIntentObject: zod_1.z.object({
        runbookId: zod_1.z.literal(exports.BRYAN_APPROVAL_TABLE_READER_RUNBOOK_ID),
        requestedAction: zod_1.z.literal('GRANT_BRYAN_APPROVAL_TABLE_READ_ONLY'),
        proposalSha256: zod_1.z.literal('0fdb9c6cd13d2331f8f15d7c8c1f7d903744ddeea8e10643740bd57fb9e2e9da'),
        tenantId: zod_1.z.literal(target.tenantId),
        principalId: zod_1.z.literal(target.principalId),
        roleDefinitionId: zod_1.z.literal(target.roleDefinitionId),
        scope: zod_1.z.literal(target.scope),
        movesMoney: zod_1.z.literal(false),
    }).strict(),
}).strict().superRefine((value, context) => {
    if (value.execute && !value.observedAssignmentsSha256) {
        context.addIssue({ code: zod_1.z.ZodIssueCode.custom, message: 'Execution requires the reviewed assignment snapshot' });
    }
});
function bryanApprovalTableReaderRegistration(env = process.env) {
    return {
        runbookId: exports.BRYAN_APPROVAL_TABLE_READER_RUNBOOK_ID,
        title: 'Bryan fixed approval-table read-only access',
        registered: true, executable: true, executionPath: 'typescript-adapter',
        disabledForExecution: env.RUNBOOK_ENABLE_BRYAN_APPROVAL_TABLE_READER !== 'true',
        eligibleOnlyAfterArming: true, executionIntentRequired: true,
        requiredParams: ['executionIntentObject'], optionalParams: ['execute', 'observedAssignmentsSha256'],
        movesMoney: false, setsCustomerVisible: false, risk: 'HIGH',
        registrationStatus: 'ACTIVE', implementationStatus: 'READY',
        specPath: `config/runbooks/${exports.BRYAN_APPROVAL_TABLE_READER_RUNBOOK_ID}.yaml`,
        approvalEnvelopeRequired: true, durableNonceRequired: true, pnrPreflightRequired: true,
        confirmationPhrase: `CONFIRM RUNBOOK EXECUTION: ${exports.BRYAN_APPROVAL_TABLE_READER_RUNBOOK_ID}`,
        note: 'Fixed human principal, built-in reader role and single Azure Table only. Dry-run default, reviewed snapshot for create, deterministic assignment ID, no widening, updates, deletes, secret access or automatic mutation retry. Effective Table data access and deployment are separate verifications.',
    };
}
const equal = (a, b) => a.toLowerCase() === b.toLowerCase();
function records(raw) {
    const parsed = zod_1.z.array(assignmentSchema).max(1000).parse(raw);
    if (new Set(parsed.map(row => row.id.toLowerCase())).size !== parsed.length)
        throw new Error('DUPLICATE_ASSIGNMENT_IDS');
    for (const row of parsed) {
        if (!equal(row.properties.scope, target.scope) ||
            !row.id.toLowerCase().startsWith(`${target.scope}/providers/Microsoft.Authorization/roleAssignments/`.toLowerCase())) {
            throw new Error('ASSIGNMENT_OUTSIDE_FIXED_SCOPE');
        }
    }
    return parsed;
}
const normalized = (row) => ({
    id: row.id.toLowerCase(), principalId: row.properties.principalId.toLowerCase(),
    principalType: row.properties.principalType, roleDefinitionId: row.properties.roleDefinitionId.toLowerCase(),
    scope: row.properties.scope.toLowerCase(), condition: row.properties.condition ?? null,
    conditionVersion: row.properties.conditionVersion ?? null,
});
function bryanTableReaderSnapshot(raw) {
    return (0, node_crypto_1.createHash)('sha256').update(JSON.stringify(records(raw).map(normalized)
        .sort((a, b) => a.id < b.id ? -1 : a.id > b.id ? 1 : 0))).digest('hex');
}
function isExact(row) {
    return equal(row.properties.principalId, target.principalId) && row.properties.principalType === 'User' &&
        equal(row.properties.roleDefinitionId, target.roleDefinitionId) && equal(row.properties.scope, target.scope) &&
        !row.properties.condition && !row.properties.conditionVersion;
}
function createBryanTableReaderPort(correlationId) {
    const credential = new identity_1.DefaultAzureCredential();
    const origin = 'https://management.azure.com';
    const assignmentsPath = `${target.scope}/providers/Microsoft.Authorization/roleAssignments`;
    const request = async (resource, method) => {
        const url = new URL(resource, origin);
        if (url.origin !== origin || url.username || url.password || url.hash)
            throw new Error('UNTRUSTED_ARM_URL');
        const token = await credential.getToken('https://management.azure.com/.default', {
            abortSignal: AbortSignal.timeout(20_000),
        });
        if (!token?.token)
            throw new Error('ARM_AUTH_UNAVAILABLE');
        const claims = JSON.parse(Buffer.from(token.token.split('.')[1] ?? '', 'base64url').toString('utf8'));
        if (claims.tid !== target.tenantId)
            throw new Error('ARM_TENANT_MISMATCH');
        const response = await fetch(url, {
            method, redirect: 'error', signal: AbortSignal.timeout(30_000),
            headers: { authorization: `Bearer ${token.token}`, 'content-type': 'application/json',
                'x-ms-client-request-id': correlationId },
            ...(method === 'PUT' ? { body: JSON.stringify({ properties: {
                        principalId: target.principalId, principalType: target.principalType, roleDefinitionId: target.roleDefinitionId,
                    } }) } : {}),
        });
        if (!response.ok || (method === 'PUT' && ![200, 201].includes(response.status))) {
            throw new Error(`ARM_${method}_HTTP_${response.status}`);
        }
        return response.json();
    };
    return {
        verifyTarget: async () => {
            const table = zod_1.z.object({ id: zod_1.z.string() }).parse(await request(`${target.scope}?api-version=2023-05-01`, 'GET'));
            if (!equal(table.id, target.scope))
                throw new Error('TABLE_TARGET_MISMATCH');
            const role = zod_1.z.object({ id: zod_1.z.string(), properties: zod_1.z.object({
                    roleName: zod_1.z.string(), type: zod_1.z.literal('BuiltInRole'),
                    permissions: zod_1.z.array(zod_1.z.object({
                        actions: zod_1.z.array(zod_1.z.string()), notActions: zod_1.z.array(zod_1.z.string()),
                        dataActions: zod_1.z.array(zod_1.z.string()), notDataActions: zod_1.z.array(zod_1.z.string()),
                    })),
                }) }).parse(await request(`${target.roleDefinitionId}?api-version=2022-04-01`, 'GET'));
            const permission = role.properties.permissions[0];
            if (!equal(role.id, target.roleDefinitionId) || role.properties.roleName !== 'Storage Table Data Reader' ||
                role.properties.permissions.length !== 1 || permission.actions.length !== 1 ||
                permission.actions[0] !== 'Microsoft.Storage/storageAccounts/tableServices/tables/read' ||
                permission.dataActions.length !== 1 ||
                permission.dataActions[0] !== 'Microsoft.Storage/storageAccounts/tableServices/tables/entities/read' ||
                permission.notActions.length || permission.notDataActions.length)
                throw new Error('READER_ROLE_DEFINITION_DRIFT');
        },
        list: async () => {
            let url = `${assignmentsPath}?api-version=2022-04-01&$filter=atScope()`;
            const seen = new Set();
            const result = [];
            for (let page = 0; page < 20; page++) {
                if (seen.has(url))
                    throw new Error('ARM_PAGINATION_LOOP');
                seen.add(url);
                const body = zod_1.z.object({ value: zod_1.z.array(assignmentSchema), nextLink: zod_1.z.string().optional() })
                    .parse(await request(url, 'GET'));
                // atScope() may include ancestors; never modify or include them in the table-scoped snapshot.
                result.push(...body.value.filter(row => equal(row.properties.scope, target.scope)));
                if (result.length > 1000)
                    throw new Error('ARM_ASSIGNMENT_LIMIT');
                if (!body.nextLink)
                    return result;
                const next = new URL(body.nextLink, origin);
                if (next.origin !== origin || next.pathname.toLowerCase() !== assignmentsPath.toLowerCase() ||
                    next.username || next.password || next.hash)
                    throw new Error('ARM_PAGINATION_UNTRUSTED');
                url = next.href;
            }
            throw new Error('ARM_PAGINATION_LIMIT');
        },
        create: () => request(`${exports.bryanTableReaderAssignmentId}?api-version=2022-04-01`, 'PUT'),
    };
}
async function dispatchBryanApprovalTableReaderRunbook(correlationId, confirmationPhrase, runbookId, parameters, port) {
    let stage = 'VALIDATE_REQUEST';
    let mutationAttempted = false;
    const event = (extra) => JSON.stringify({
        eventType: 'bryan.approval.table.reader.result', timestampUtc: new Date().toISOString(),
        source: 'runbook-executor', severity: 'HIGH', correlationId, causationId: correlationId, runbookId,
        target, assignmentId: exports.bryanTableReaderAssignmentId, stage, mutationAttempted,
        dataAccessVerified: false, executionTransportVerified: false, automaticRollbackPerformed: false, ...extra,
    });
    try {
        if (runbookId !== exports.BRYAN_APPROVAL_TABLE_READER_RUNBOOK_ID ||
            confirmationPhrase !== `CONFIRM RUNBOOK EXECUTION: ${runbookId}` ||
            !zod_1.z.string().uuid().safeParse(correlationId).success)
            throw new Error('INVALID_REQUEST');
        const parsed = parametersSchema.parse(parameters);
        const arm = port ?? createBryanTableReaderPort(correlationId);
        stage = 'VERIFY_FIXED_TARGET';
        await arm.verifyTarget();
        stage = 'READ_ASSIGNMENTS';
        const before = records(await arm.list());
        const snapshot = bryanTableReaderSnapshot(before);
        const exact = before.filter(isExact);
        if (exact.length > 1 || before.some(row => equal(row.id, exports.bryanTableReaderAssignmentId) && !isExact(row))) {
            throw new Error('ASSIGNMENT_CONFLICT');
        }
        const complete = (outcome, assignmentId) => ({
            status: 'COMPLETED', exitCode: 0, stderrTail: '',
            stdoutTail: event({ outcome, assignmentId, observedAssignmentsSha256: snapshot,
                mode: parsed.execute ? 'EXECUTE' : 'DRY_RUN', assignmentMetadataVerified: Boolean(assignmentId) }),
        });
        if (!parsed.execute)
            return complete(exact.length ? 'ALREADY_PRESENT' : 'WOULD_CREATE', exact[0]?.id);
        if (exact.length)
            return complete('ALREADY_PRESENT', exact[0].id);
        if (parsed.observedAssignmentsSha256 !== snapshot)
            throw new Error('STALE_ASSIGNMENT_SNAPSHOT');
        stage = 'RECHECK_ASSIGNMENTS';
        if (bryanTableReaderSnapshot(await arm.list()) !== snapshot)
            throw new Error('ASSIGNMENT_DRIFT');
        stage = 'CREATE_ASSIGNMENT';
        mutationAttempted = true;
        const created = assignmentSchema.parse(await arm.create());
        if (!isExact(created) || !equal(created.id, exports.bryanTableReaderAssignmentId))
            throw new Error('CREATE_RESPONSE_MISMATCH');
        stage = 'VERIFY_ASSIGNMENT';
        const after = records(await arm.list());
        const verified = after.filter(isExact);
        if (verified.length !== 1 || !equal(verified[0].id, exports.bryanTableReaderAssignmentId) ||
            bryanTableReaderSnapshot(after.filter(row => !equal(row.id, exports.bryanTableReaderAssignmentId))) !== snapshot) {
            throw new Error('ASSIGNMENT_VERIFICATION_FAILED');
        }
        return complete('CREATED_METADATA_VERIFIED', created.id);
    }
    catch (error) {
        const code = error instanceof zod_1.z.ZodError ? 'INVALID_PARAMETERS' :
            error instanceof Error && /^[A-Z][A-Z0-9_]+$/.test(error.message) ? error.message : 'REQUEST_FAILED';
        return { status: 'FAILED', exitCode: 1, stderrTail: `Table-reader grant stopped at ${stage}: ${code}`,
            stdoutTail: event({ outcome: mutationAttempted ? 'UNKNOWN_RECONCILE_BEFORE_RETRY' : 'NOT_APPLIED',
                code, reconciliationRequired: mutationAttempted, automaticRetryPerformed: false }) };
    }
}
//# sourceMappingURL=bryanApprovalTableReaderRunbook.js.map