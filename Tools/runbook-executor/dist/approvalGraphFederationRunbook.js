"use strict";
Object.defineProperty(exports, "__esModule", { value: true });
exports.approvalGraphFederationParametersSchema = exports.approvalGraphFederationTarget = exports.APPROVAL_GRAPH_FEDERATION_RUNBOOK_ID = void 0;
exports.federationSnapshotHash = federationSnapshotHash;
exports.createApprovalFederationPort = createApprovalFederationPort;
exports.dispatchApprovalGraphFederationRunbook = dispatchApprovalGraphFederationRunbook;
const node_crypto_1 = require("node:crypto");
const identity_1 = require("@azure/identity");
const zod_1 = require("zod");
exports.APPROVAL_GRAPH_FEDERATION_RUNBOOK_ID = 'RB-APPROVAL-GRAPH-FEDERATION-REPAIR-001';
exports.approvalGraphFederationTarget = {
    applicationClientId: '806affba-91cf-427b-b5bd-2442e24b4961',
    name: 'approval-restore-korenet-deploy',
    issuer: 'https://eastus.oic.prod-aks.azure.com/c44685be-fd01-4433-a3b6-c46d3e11b82c/8bed9bfc-568e-4ab7-b0f1-566e87288a6d/',
    subject: 'system:serviceaccount:korenet:korenet-deploy',
    audiences: ['api://AzureADTokenExchange'],
};
const recordSchema = zod_1.z.object({
    id: zod_1.z.string().min(1),
    name: zod_1.z.string().min(1),
    issuer: zod_1.z.string().min(1),
    subject: zod_1.z.string().min(1),
    audiences: zod_1.z.array(zod_1.z.string().min(1)).min(1),
});
exports.approvalGraphFederationParametersSchema = zod_1.z.object({
    execute: zod_1.z.boolean().default(false),
    observedFederationSha256: zod_1.z.string().regex(/^[a-f0-9]{64}$/).optional(),
    executionIntentObject: zod_1.z.object({
        runbookId: zod_1.z.literal(exports.APPROVAL_GRAPH_FEDERATION_RUNBOOK_ID),
        requestedAction: zod_1.z.literal('REPAIR_APPROVAL_GRAPH_FEDERATION'),
        sharedServiceAccountReviewed: zod_1.z.literal(true),
        reviewReference: zod_1.z.string().trim().min(8).max(256),
        movesMoney: zod_1.z.literal(false),
        deploymentPerformed: zod_1.z.literal(false),
        roleGrantsChanged: zod_1.z.literal(false),
    }).strict(),
}).strict().superRefine((value, context) => {
    if (value.execute && !value.observedFederationSha256) {
        context.addIssue({ code: zod_1.z.ZodIssueCode.custom, message: 'Execution requires a reviewed federation snapshot' });
    }
});
function federationSnapshotHash(records) {
    const normalized = records.map(record => ({
        id: record.id, name: record.name, issuer: record.issuer,
        subject: record.subject, audiences: [...record.audiences].sort(),
    })).sort((left, right) => left.id < right.id ? -1 : left.id > right.id ? 1 : 0);
    return (0, node_crypto_1.createHash)('sha256').update(JSON.stringify(normalized)).digest('hex');
}
function matches(record) {
    return record.issuer === exports.approvalGraphFederationTarget.issuer &&
        record.subject === exports.approvalGraphFederationTarget.subject &&
        record.audiences.length === 1 && record.audiences[0] === exports.approvalGraphFederationTarget.audiences[0];
}
function parseRecords(raw) {
    const records = zod_1.z.array(recordSchema).max(100).parse(raw);
    if (new Set(records.map(record => record.id)).size !== records.length) {
        throw new Error('DUPLICATE_FEDERATION_IDS');
    }
    return records;
}
function createApprovalFederationPort(correlationId) {
    const credential = new identity_1.DefaultAzureCredential();
    const endpoint = `https://graph.microsoft.com/v1.0/applications(appId='${exports.approvalGraphFederationTarget.applicationClientId}')/federatedIdentityCredentials`;
    const request = async (url, method) => {
        const token = await credential.getToken('https://graph.microsoft.com/.default', {
            abortSignal: AbortSignal.timeout(20_000),
        });
        if (!token?.token)
            throw new Error('GRAPH_AUTH_UNAVAILABLE');
        const response = await fetch(url, {
            method, redirect: 'error', signal: AbortSignal.timeout(20_000),
            headers: {
                authorization: `Bearer ${token.token}`, 'content-type': 'application/json',
                'client-request-id': correlationId, 'return-client-request-id': 'true',
            },
            ...(method === 'POST' ? { body: JSON.stringify({
                    name: exports.approvalGraphFederationTarget.name,
                    issuer: exports.approvalGraphFederationTarget.issuer,
                    subject: exports.approvalGraphFederationTarget.subject,
                    audiences: exports.approvalGraphFederationTarget.audiences,
                }) } : {}),
        });
        if (response.status !== (method === 'POST' ? 201 : 200))
            throw new Error('GRAPH_REQUEST_REJECTED');
        return response.json();
    };
    return {
        list: async () => {
            const records = [];
            let url = endpoint;
            const seen = new Set();
            for (let page = 0; page < 10; page++) {
                if (seen.has(url))
                    throw new Error('GRAPH_PAGINATION_LOOP');
                seen.add(url);
                const body = zod_1.z.object({ value: zod_1.z.array(zod_1.z.unknown()), '@odata.nextLink': zod_1.z.string().optional() })
                    .parse(await request(url, 'GET'));
                records.push(...body.value);
                const next = body['@odata.nextLink'];
                if (!next)
                    return records;
                const parsed = new URL(next);
                const expected = new URL(endpoint);
                if (parsed.origin !== expected.origin || parsed.pathname !== expected.pathname ||
                    parsed.username || parsed.password || parsed.hash)
                    throw new Error('GRAPH_PAGINATION_UNTRUSTED');
                url = next;
            }
            throw new Error('GRAPH_PAGINATION_LIMIT');
        },
        create: () => request(endpoint, 'POST'),
    };
}
async function dispatchApprovalGraphFederationRunbook(correlationId, confirmationPhrase, runbookId, parameters, port) {
    let stage = 'VALIDATE_REQUEST';
    let mutationAttempted = false;
    let createdId;
    try {
        if (runbookId !== exports.APPROVAL_GRAPH_FEDERATION_RUNBOOK_ID ||
            confirmationPhrase !== `CONFIRM RUNBOOK EXECUTION: ${runbookId}` ||
            !zod_1.z.string().uuid().safeParse(correlationId).success)
            throw new Error('INVALID_REQUEST');
        const parsed = exports.approvalGraphFederationParametersSchema.parse(parameters);
        const graph = port ?? createApprovalFederationPort(correlationId);
        stage = 'READ_FEDERATION';
        const before = parseRecords(await graph.list());
        const snapshot = federationSnapshotHash(before);
        const exact = before.filter(matches);
        const conflicts = before.filter(record => !matches(record) &&
            (record.name === exports.approvalGraphFederationTarget.name || record.subject === exports.approvalGraphFederationTarget.subject));
        if (conflicts.length || exact.length > 1)
            throw new Error('FEDERATION_CONFLICT');
        if (!exact.length && before.length >= 20)
            throw new Error('FEDERATION_CAPACITY_REVIEW_REQUIRED');
        const result = (outcome, recordId) => ({
            status: 'COMPLETED', exitCode: 0, stderrTail: '', stdoutTail: JSON.stringify({
                eventType: 'approval.graph.federation.result', timestampUtc: new Date().toISOString(),
                correlationId, causationId: correlationId, runbookId,
                mode: parsed.execute ? 'EXECUTE' : 'DRY_RUN', outcome,
                target: exports.approvalGraphFederationTarget, observedFederationSha256: snapshot,
                recordId, mutationAttempted, createdByThisInvocation: Boolean(createdId),
                reviewReference: parsed.executionIntentObject.reviewReference,
                sharedAccountInventoryIndependentlyVerified: false,
                tokenExchangeVerified: false, deploymentPerformed: false, movesMoney: false,
                roleGrantsChanged: false, incidentDecision: 'NO_GO',
            }),
        });
        if (!parsed.execute)
            return result(exact.length ? 'ALREADY_PRESENT' : 'WOULD_CREATE', exact[0]?.id);
        if (exact.length)
            return result('ALREADY_PRESENT', exact[0].id);
        if (parsed.observedFederationSha256 !== snapshot)
            throw new Error('STALE_FEDERATION_SNAPSHOT');
        stage = 'RECHECK_FEDERATION';
        if (federationSnapshotHash(parseRecords(await graph.list())) !== snapshot)
            throw new Error('FEDERATION_DRIFT');
        stage = 'CREATE_FEDERATION';
        mutationAttempted = true;
        const created = recordSchema.parse(await graph.create());
        createdId = created.id;
        if (!matches(created) || created.name !== exports.approvalGraphFederationTarget.name)
            throw new Error('CREATE_RESPONSE_MISMATCH');
        stage = 'VERIFY_FEDERATION';
        const after = parseRecords(await graph.list());
        const verified = after.find(record => record.id === createdId);
        if (!verified || !matches(verified) || verified.name !== exports.approvalGraphFederationTarget.name ||
            federationSnapshotHash(after.filter(record => record.id !== createdId)) !== snapshot) {
            throw new Error('FEDERATION_VERIFICATION_FAILED');
        }
        return result('CREATED_AND_VERIFIED', createdId);
    }
    catch {
        return { status: 'FAILED', exitCode: 1, stderrTail: `Graph federation repair stopped at ${stage}; review correlated evidence.`,
            stdoutTail: JSON.stringify({ eventType: 'approval.graph.federation.failed',
                timestampUtc: new Date().toISOString(), correlationId, causationId: correlationId, runbookId,
                stage, mutationAttempted, createdId, reconciliationRequired: mutationAttempted,
                automaticRollbackPerformed: false, deploymentPerformed: false, movesMoney: false,
                incidentDecision: 'NO_GO' }),
        };
    }
}
//# sourceMappingURL=approvalGraphFederationRunbook.js.map