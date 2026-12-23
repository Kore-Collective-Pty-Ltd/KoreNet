"use strict";
Object.defineProperty(exports, "__esModule", { value: true });
exports.loadFnbWorkerPreflight = loadFnbWorkerPreflight;
exports.readFnbWorkerApprovalPacket = readFnbWorkerApprovalPacket;
exports.runFnbWorkerLocalRunner = runFnbWorkerLocalRunner;
const promises_1 = require("node:fs/promises");
const node_crypto_1 = require("node:crypto");
const identity_1 = require("@azure/identity");
const service_bus_1 = require("@azure/service-bus");
const zod_1 = require("zod");
const runbookExecuteSchema_1 = require("./runbookExecuteSchema");
const approvalEnvelope_1 = require("./approvalEnvelope");
const approvalNonceStore_1 = require("./approvalNonceStore");
const approvalAcceptanceReceipt_1 = require("./approvalAcceptanceReceipt");
const pnrPreflight_1 = require("./pnrPreflight");
const teamsAlert_1 = require("./teamsAlert");
const fnbWorkerRolloutRunbook_1 = require("./fnbWorkerRolloutRunbook");
const packetPath = '/var/run/fnb-worker-approval/request.json';
const maximumPacketBytes = 65536;
const topic = 'korenet-infrastructure-errors';
function loadFnbWorkerPreflight(env) {
    const config = (0, pnrPreflight_1.loadPreflightConfigFromEnv)(env);
    const origin = 'https://pnr.korenet.cloud';
    if (config.pnrPreflightUrl !== origin || config.pnrPreflightDisabled
        || config.statusPath !== '/api/v1/pnr/go-live/status')
        throw new Error('Invalid public PNR binding');
    const ingressBearer = zod_1.z.string().min(1).regex(/^[^\s\r\n]+$/).parse(env.PNR_INGRESS_BEARER);
    const operationsKey = zod_1.z.string().min(1).regex(/^[^\s\r\n]+$/).parse(config.pnrPreflightToken);
    const fetchImpl = async (input, init) => {
        if (input !== `${origin}/api/v1/pnr/go-live/status` || init?.method !== 'GET')
            throw new Error('Invalid PNR status request');
        const headers = new Headers(init.headers);
        headers.set('authorization', `Bearer ${ingressBearer}`);
        headers.set('x-api-key', operationsKey);
        return globalThis.fetch(input, { ...init, headers, redirect: 'error' });
    };
    return { ...config, fetchImpl };
}
const packetSchema = zod_1.z.object({
    runbookId: zod_1.z.literal(fnbWorkerRolloutRunbook_1.FNB_WORKER_ROLLOUT_ID),
    parameters: zod_1.z.record(zod_1.z.unknown()),
    correlationId: zod_1.z.string().uuid(),
    confirmationPhrase: zod_1.z.literal(`CONFIRM RUNBOOK EXECUTION: ${fnbWorkerRolloutRunbook_1.FNB_WORKER_ROLLOUT_ID}`),
    approvalEnvelope: runbookExecuteSchema_1.approvalEnvelopeSchema,
}).strict().refine(value => value.approvalEnvelope.runbookId === value.runbookId
    && value.approvalEnvelope.correlationId === value.correlationId, 'Approval packet binding mismatch');
async function readFnbWorkerApprovalPacket() {
    const file = await (0, promises_1.open)(packetPath, 'r');
    try {
        const stats = await file.stat();
        if (!stats.isFile() || stats.size < 1 || stats.size > maximumPacketBytes)
            throw new Error('Invalid approval packet size');
        const buffer = Buffer.alloc(maximumPacketBytes + 1);
        let total = 0;
        while (total < buffer.length) {
            const { bytesRead } = await file.read(buffer, total, buffer.length - total, null);
            if (bytesRead === 0)
                break;
            total += bytesRead;
        }
        if (total > maximumPacketBytes)
            throw new Error('Approval packet grew beyond limit');
        return packetSchema.parse(JSON.parse(buffer.subarray(0, total).toString('utf8')));
    }
    finally {
        await file.close();
    }
}
async function runFnbWorkerLocalRunner(env = process.env) {
    let correlationId = (0, node_crypto_1.randomUUID)();
    let bus;
    let dispatchStarted = false;
    let dispatchFinished = false;
    let report;
    try {
        const tenantId = zod_1.z.literal('c44685be-fd01-4433-a3b6-c46d3e11b82c').parse(env.EXECUTOR_TENANT_ID);
        const namespace = zod_1.z.string().regex(/^[a-z0-9-]+\.servicebus\.windows\.net$/).parse(env.SERVICE_BUS_NAMESPACE_FQDN);
        const webhook = zod_1.z.string().url().parse(env.TEAMS_WEBHOOK_URL);
        const destination = new URL(webhook);
        if (destination.protocol !== 'https:' || destination.username || destination.password)
            throw new Error('HTTPS audit destination required');
        bus = new service_bus_1.ServiceBusClient(namespace, new identity_1.DefaultAzureCredential());
        const auditBus = bus;
        report = async (event) => {
            process.stdout.write(JSON.stringify({ ...event, source: 'fnb-worker-local-runner' }) + '\n');
            const sender = auditBus.createSender(topic);
            try {
                const outcomes = await Promise.allSettled([
                    sender.sendMessages({ messageId: `${event.correlationId}:${event.eventType}:${(0, node_crypto_1.randomUUID)()}`,
                        correlationId: event.correlationId, subject: event.eventType, contentType: 'application/json',
                        body: { ...event, source: 'fnb-worker-local-runner' } }),
                    (0, teamsAlert_1.postTeamsAlert)(webhook, { correlationId: event.correlationId, severity: event.severity,
                        topic, event: event.eventType, runbookId: event.runbookId, status: event.outcome }),
                ]);
                if (outcomes.some(outcome => outcome.status === 'rejected'))
                    throw new Error('Runner audit unavailable');
            }
            finally {
                await sender.close();
            }
        };
        const packet = await readFnbWorkerApprovalPacket();
        correlationId = packet.correlationId;
        const nonceStore = (0, approvalNonceStore_1.loadApprovalNonceStoreFromEnv)(env.KORENET_APPROVAL_NONCE_TABLE_ENDPOINT, env.KORENET_APPROVAL_NONCE_TABLE_NAME);
        const receiptSigner = (0, approvalAcceptanceReceipt_1.loadApprovalReceiptSignerFromEnv)(env.KORENET_APPROVAL_RECEIPT_KEY_ID);
        (0, approvalEnvelope_1.loadTrustedAuthoritiesFromEnv)(env.KORENET_TRUSTED_AUTHORITY_REGISTRY_JSON);
        const preflight = loadFnbWorkerPreflight(env);
        dispatchStarted = true;
        const result = await (0, fnbWorkerRolloutRunbook_1.dispatchLocalFnbWorkerRollout)(packet.parameters, correlationId, packet.confirmationPhrase, packet.approvalEnvelope, {
            env, report, preflight, nonceStore, receiptSigner,
            currentAuthorities: async () => (0, approvalEnvelope_1.loadTrustedAuthoritiesFromEnv)(env.KORENET_TRUSTED_AUTHORITY_REGISTRY_JSON),
        });
        dispatchFinished = true;
        process.stdout.write(JSON.stringify({ source: 'fnb-worker-local-runner', runbookId: fnbWorkerRolloutRunbook_1.FNB_WORKER_ROLLOUT_ID,
            correlationId, tenantId, timestampUtc: new Date().toISOString(), status: result.status,
            result: result.stdoutTail, financialExecution: false }) + '\n');
        return result.status === 'COMPLETED' && result.exitCode === 0 ? 0 : 1;
    }
    catch {
        const failure = {
            correlationId, causationId: correlationId, tenantId: 'c44685be-fd01-4433-a3b6-c46d3e11b82c',
            runbookId: fnbWorkerRolloutRunbook_1.FNB_WORKER_ROLLOUT_ID, eventType: 'fnb.worker.local.entrypoint.failed',
            timestampUtc: new Date().toISOString(), severity: 'HIGH',
            outcome: dispatchStarted ? 'UNKNOWN_RECONCILE_BEFORE_RETRY' : 'NOT_STARTED',
            image: '', financialExecution: false,
        };
        process.stderr.write(JSON.stringify({ ...failure, source: 'fnb-worker-local-runner' }) + '\n');
        if (report) {
            try {
                await report(failure);
            }
            catch {
                process.stderr.write(JSON.stringify({ correlationId, eventType: 'fnb.worker.local.audit.failed',
                    severity: 'HIGH', timestampUtc: new Date().toISOString(), source: 'fnb-worker-local-runner' }) + '\n');
            }
        }
        return 1;
    }
    finally {
        if (bus) {
            try {
                await bus.close();
            }
            catch {
                process.stderr.write(JSON.stringify({ correlationId, eventType: 'fnb.worker.local.cleanup.failed',
                    severity: 'HIGH', timestampUtc: new Date().toISOString(), source: 'fnb-worker-local-runner',
                    outcome: dispatchFinished ? 'RESULT_RECORDED_CLEANUP_FAILED' : 'RECONCILE_BEFORE_RETRY' }) + '\n');
            }
        }
    }
}
if (require.main === module) {
    void runFnbWorkerLocalRunner().then(code => { process.exitCode = code; }).catch(() => { process.exitCode = 1; });
}
//# sourceMappingURL=fnbWorkerLocalRunner.js.map