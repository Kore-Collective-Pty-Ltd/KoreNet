"use strict";
var __importDefault = (this && this.__importDefault) || function (mod) {
    return (mod && mod.__esModule) ? mod : { "default": mod };
};
Object.defineProperty(exports, "__esModule", { value: true });
exports.prepareExecutorRollout = prepareExecutorRollout;
const node_fs_1 = __importDefault(require("node:fs"));
const node_path_1 = __importDefault(require("node:path"));
const node_crypto_1 = require("node:crypto");
const approvalEnvelope_1 = require("./approvalEnvelope");
const RUNBOOK = 'RB-MCP-RUNBOOK-EXECUTOR-ROLLOUT-2026-06-03';
const TARGET_IMAGE = /^korenetsacr\.azurecr\.io\/mcp\/runbook-executor@sha256:[a-f0-9]{64}$/;
const BASE_IMAGE = /^korenetsacr\.azurecr\.io\/(?:mcp\/runbook-executor|mcp-runbook-executor)@sha256:[a-f0-9]{64}$/;
const DIGEST = /^[a-f0-9]{64}$/;
function object(value) {
    return value !== null && typeof value === 'object' && !Array.isArray(value)
        ? value : undefined;
}
function list(value) {
    return Array.isArray(value) ? value.map(object).filter((item) => !!item) : [];
}
function text(value) {
    return typeof value === 'string' && value.trim().length > 0;
}
function positive(value) {
    return typeof value === 'number' && Number.isInteger(value) && value > 0;
}
function prepareExecutorRollout(input, now = new Date()) {
    const data = object(input);
    if (!data)
        throw new Error('Preparation input must be an object');
    if (!Number.isFinite(now.getTime()))
        throw new Error('Invalid verification clock');
    const baseline = data.baselineImage;
    const image = data.candidateImage;
    if (typeof baseline !== 'string' || !BASE_IMAGE.test(baseline)
        || typeof image !== 'string' || !TARGET_IMAGE.test(image)) {
        throw new Error('Explicit immutable baseline and canonical candidate images are required');
    }
    const blockers = [];
    const deployment = object(data.deployment);
    const meta = object(deployment?.metadata);
    const spec = object(deployment?.spec);
    const status = object(deployment?.status);
    const template = object(spec?.template);
    const podSpec = object(template?.spec);
    const containers = list(podSpec?.containers).filter(item => item.name === 'mcp-runbook-executor');
    const desired = spec?.replicas;
    if (meta?.namespace !== 'korenet-copilot' || meta?.name !== 'mcp-runbook-executor'
        || !text(meta?.uid) || !positive(desired) || !positive(meta?.generation)
        || typeof status?.observedGeneration !== 'number'
        || status.observedGeneration < meta.generation
        || status?.readyReplicas !== desired || status?.availableReplicas !== desired
        || status?.updatedReplicas !== desired || containers.length !== 1
        || containers[0].image !== baseline)
        blockers.push('EXECUTOR_BASELINE_NOT_CONVERGED');
    const owners = new Set(list(data.replicaSets).filter(item => list(object(item.metadata)?.ownerReferences).some(owner => owner.kind === 'Deployment' && owner.controller === true && owner.uid === meta?.uid))
        .map(item => object(item.metadata)?.uid).filter(text));
    const readyPods = list(data.pods).filter(item => {
        const metadata = object(item.metadata);
        if (metadata?.deletionTimestamp || !list(metadata?.ownerReferences).some(owner => owner.kind === 'ReplicaSet' && owner.controller === true && owners.has(String(owner.uid))))
            return false;
        const pod = object(item.spec);
        const state = object(item.status);
        return list(state?.conditions).some(condition => condition.type === 'Ready' && condition.status === 'True')
            && list(pod?.containers).some(container => container.name === 'mcp-runbook-executor' && container.image === baseline)
            && list(state?.containerStatuses).some(container => container.name === 'mcp-runbook-executor' && container.ready === true
                && typeof container.imageID === 'string'
                && container.imageID.replace(/^docker-pullable:\/\//, '').replace(/^containerd:\/\//, '') === baseline);
    });
    if (!positive(desired) || readyPods.length !== desired)
        blockers.push('ROLLBACK_PODS_NOT_ATTESTED');
    const readyUids = new Set(readyPods.map(item => object(item.metadata)?.uid).filter(text));
    const endpointPods = new Set(list(data.endpointSlices).flatMap(slice => list(slice.endpoints))
        .filter(endpoint => object(endpoint.conditions)?.ready === true
        && object(endpoint.targetRef)?.kind === 'Pod'
        && readyUids.has(String(object(endpoint.targetRef)?.uid)))
        .map(endpoint => object(endpoint.targetRef)?.uid));
    if (!positive(desired) || endpointPods.size !== desired)
        blockers.push('SERVICE_ENDPOINTS_NOT_READY');
    const evidence = object(data.evidence) ?? {};
    function record(name) {
        const item = object(evidence[name]);
        const scope = object(item?.scope);
        const observed = typeof item?.observedAtUtc === 'string' ? Date.parse(item.observedAtUtc) : NaN;
        if (item?.status !== 'PASS' || !text(item.receiptId) || !text(item.sourceRef)
            || scope?.baselineImage !== baseline || scope?.candidateImage !== image
            || !Number.isFinite(observed) || observed > now.getTime()
            || now.getTime() - observed > 10 * 60_000
            || !/(?:[zZ]|[+-]\d{2}:\d{2})$/.test(String(item.observedAtUtc))) {
            blockers.push(`${name.toUpperCase()}_EVIDENCE_MISSING_OR_STALE`);
            return undefined;
        }
        return item;
    }
    const artifact = record('artifact');
    if (artifact && (artifact.registryDigestVerified !== true || artifact.sourceUnionVerified !== true
        || artifact.sqlOnlyRuntimeVerified !== true))
        blockers.push('CANDIDATE_ARTIFACT_NOT_VERIFIED');
    const sql = record('sqlTarget');
    if (sql && (sql.server !== 'korenet-sql-san-prod.database.windows.net' || sql.database !== 'KoreNetProd'
        || !text(sql.principalRef) || sql.runtimeBindingVerified !== true || sql.schemaVerified !== true
        || sql.requiredPermissionsVerified !== true))
        blockers.push('SQL_TARGET_OR_PERMISSIONS_NOT_VERIFIED');
    const history = record('history');
    if (history && (typeof history.sourceRows !== 'number' || !Number.isSafeInteger(history.sourceRows)
        || history.sourceRows < 0 || history.sourceRows !== history.targetRows
        || typeof history.sourceSha256 !== 'string' || !DIGEST.test(history.sourceSha256)
        || history.sourceSha256 !== history.targetSha256
        || history.unresolvedExecutions !== 0 || history.noOtherWritersVerified !== true)) {
        blockers.push('PERSISTENCE_HISTORY_NOT_RECONCILED');
    }
    const nonce = record('nonce');
    if (nonce && (!text(nonce.previousStoreRef) || nonce.previousStoreRef !== nonce.targetStoreRef
        || nonce.continuityVerified !== true))
        blockers.push('APPROVAL_REPLAY_CONTINUITY_NOT_VERIFIED');
    const platform = record('platform');
    if (platform && (platform.pnrState !== 'Armed' || platform.killSwitchArmed !== false
        || platform.executorReachable !== true))
        blockers.push('PLATFORM_NOT_READY');
    const correlationId = (0, node_crypto_1.randomUUID)();
    const parameters = {
        namespace: 'korenet-copilot', deployment: 'mcp-runbook-executor', container: 'mcp-runbook-executor',
        image, dryRun: false,
        executionIntentObject: {
            runbookId: RUNBOOK, requestedAction: 'DEPLOY_RECONCILED_SQL_ONLY_EXECUTOR',
            verificationOnly: false, movesMoney: true, expectedCurrentImage: baseline,
            evidenceSha256: (0, approvalEnvelope_1.hashApprovalParameters)(evidence),
        },
    };
    return {
        schema: 'korenet.executor-rollout-preparation/v1',
        status: blockers.length ? 'BLOCKED_NOT_SIGNABLE' : 'PREPARED_FOR_OPERATOR_REVIEW',
        runbookId: RUNBOOK, correlationId, causationId: correlationId,
        timestampUtc: now.toISOString(), expectedCurrentImage: baseline, parameters,
        parametersSha256: (0, approvalEnvelope_1.hashApprovalParameters)(parameters),
        blockers, evidenceValidation: 'SOURCE_LINKED_RECORDS_NOT_AUTHORITY_SIGNATURE_VERIFICATION',
        revalidationRequiredAtExecution: true, confirmationPhrase: `CONFIRM RUNBOOK EXECUTION: ${RUNBOOK}`,
        signed: false, submitted: false, executed: false,
    };
}
function main() {
    const [inputPath, outputPath] = process.argv.slice(2);
    if (!inputPath || !outputPath)
        throw new Error('Usage: prepareExecutorRollout.ts input.json output.json');
    const report = prepareExecutorRollout(JSON.parse(node_fs_1.default.readFileSync(inputPath, 'utf8')));
    node_fs_1.default.writeFileSync(node_path_1.default.resolve(outputPath), JSON.stringify(report, null, 2) + '\n', { flag: 'wx', mode: 0o600 });
    process.stdout.write(JSON.stringify({
        status: report.status, correlationId: report.correlationId, outputPath: node_path_1.default.resolve(outputPath),
        parametersSha256: report.parametersSha256, blockers: report.blockers,
        signed: false, submitted: false, executed: false,
    }) + '\n');
    if (report.status === 'BLOCKED_NOT_SIGNABLE')
        process.exitCode = 2;
}
if (require.main === module) {
    try {
        main();
    }
    catch (error) {
        process.stderr.write(JSON.stringify({
            status: 'PREPARATION_FAILED', errorType: error instanceof Error ? error.name : 'Unknown',
            signed: false, submitted: false, executed: false,
        }) + '\n');
        process.exitCode = 1;
    }
}
//# sourceMappingURL=prepareExecutorRollout.js.map