"use strict";
Object.defineProperty(exports, "__esModule", { value: true });
exports.GENESIS_GAP_CLOSURE_RUNBOOK_ID = void 0;
exports.parseGapClosureParameters = parseGapClosureParameters;
exports.dispatchGenesisGapClosureRunbook = dispatchGenesisGapClosureRunbook;
const zod_1 = require("zod");
const node_crypto_1 = require("node:crypto");
const node_fs_1 = require("node:fs");
const node_path_1 = require("node:path");
exports.GENESIS_GAP_CLOSURE_RUNBOOK_ID = 'RB-GENESIS-BRIDGE-ARENA-GAP-CLOSURE-001';
const hash = zod_1.z.string().regex(/^[a-f0-9]{64}$/);
const STAGES = ['S01', 'S02', 'S03', 'S04', 'S05', 'S06', 'S07', 'S08', 'S09', 'S10'];
const parametersSchema = zod_1.z.object({
    stage: zod_1.z.enum(STAGES),
    evidenceSha256: zod_1.z.array(hash).min(1),
    stageApprovalSha256: hash,
    priorStageReceiptSha256: zod_1.z.array(hash).default([]),
    correlationId: zod_1.z.string().uuid(),
    execute: zod_1.z.boolean().default(false),
    executionIntentObject: zod_1.z.object({
        requestedAction: zod_1.z.literal('RECORD_GAP_CLOSURE_STAGE'),
        movesMoney: zod_1.z.literal(false),
        genesisActivation: zod_1.z.literal(false),
    }).strict(),
}).strict();
function parseGapClosureParameters(correlationId, runbookId, parameters) {
    const parsed = parametersSchema.safeParse(parameters);
    if (runbookId !== exports.GENESIS_GAP_CLOSURE_RUNBOOK_ID || !parsed.success
        || parsed.data.correlationId !== correlationId) {
        throw new Error('Invalid gap-closure parameters or correlation binding');
    }
    return parsed.data;
}
function evidenceDir() {
    const directory = process.env['KORENET_EVIDENCE_DIR'] ?? process.env['GENESIS_ROLLOUT_EVIDENCE_DIR'];
    if (!directory)
        throw new Error('evidence directory is required');
    return directory;
}
function defaults() {
    return {
        evidence: digest => {
            if (!/^[a-f0-9]{64}$/.test(digest))
                throw new Error('invalid evidence digest');
            const buffer = (0, node_fs_1.readFileSync)((0, node_path_1.join)(evidenceDir(), `${digest}.json`));
            if (buffer.length > 16 * 1024 * 1024)
                throw new Error('evidence exceeds limit');
            return buffer;
        },
        emit: document => {
            const canonical = (item) => {
                if (Array.isArray(item))
                    return item.map(canonical);
                if (item && typeof item === 'object')
                    return Object.fromEntries(Object.entries(item)
                        .sort(([left], [right]) => left < right ? -1 : left > right ? 1 : 0)
                        .map(([key, child]) => [key, canonical(child)]));
                return item;
            };
            const raw = Buffer.from(JSON.stringify(canonical(document), undefined, 2), 'utf8');
            const digest = (0, node_crypto_1.createHash)('sha256').update(raw).digest('hex');
            const directory = evidenceDir();
            (0, node_fs_1.mkdirSync)(directory, { recursive: true });
            (0, node_fs_1.writeFileSync)((0, node_path_1.join)(directory, `${digest}.json`), raw);
            return digest;
        },
        now: Date.now,
    };
}
function evidence(ports, digest) {
    const raw = ports.evidence(digest);
    if ((0, node_crypto_1.createHash)('sha256').update(raw).digest('hex') !== digest)
        throw new Error('evidence hash mismatch');
    const parsed = JSON.parse(raw.toString('utf8'));
    if (!parsed || typeof parsed !== 'object' || Array.isArray(parsed))
        throw new Error('evidence must be a JSON object');
    return parsed;
}
const approvalSchema = zod_1.z.object({
    runbookId: zod_1.z.literal(exports.GENESIS_GAP_CLOSURE_RUNBOOK_ID),
    document: zod_1.z.literal('STAGE_APPROVAL'),
    stage: zod_1.z.enum(STAGES),
    evidenceSha256: zod_1.z.array(hash).min(1),
    approverKeyId: zod_1.z.string().min(1),
    status: zod_1.z.literal('APPROVED'),
    decidedAt: zod_1.z.string().min(1),
}).strict();
const receiptSchema = zod_1.z.object({
    runbookId: zod_1.z.literal(exports.GENESIS_GAP_CLOSURE_RUNBOOK_ID),
    document: zod_1.z.literal('STAGE_RECEIPT'),
    stage: zod_1.z.enum(STAGES),
    status: zod_1.z.literal('RECORDED'),
    recordedAt: zod_1.z.string().min(1),
}).passthrough();
async function dispatchGenesisGapClosureRunbook(correlationId, runbookId, parameters, ports = defaults()) {
    try {
        const input = parseGapClosureParameters(correlationId, runbookId, parameters);
        const stageIndex = STAGES.indexOf(input.stage);
        // Every declared evidence digest must resolve and hash-verify — a stage is
        // only as closed as the evidence behind it.
        for (const digest of input.evidenceSha256) {
            evidence(ports, digest);
        }
        const approval = approvalSchema.parse(evidence(ports, input.stageApprovalSha256));
        if (approval.stage !== input.stage) {
            throw new Error(`approval binds stage ${approval.stage}, not ${input.stage}`);
        }
        const declared = [...input.evidenceSha256].sort();
        const approved = [...approval.evidenceSha256].sort();
        if (declared.length !== approved.length || declared.some((d, i) => d !== approved[i])) {
            throw new Error('approval evidence set does not match the declared evidence');
        }
        const covered = new Set();
        for (const digest of input.priorStageReceiptSha256) {
            const receipt = receiptSchema.parse(evidence(ports, digest));
            covered.add(receipt.stage);
        }
        const missing = STAGES.slice(0, stageIndex).filter(stage => !covered.has(stage));
        if (missing.length) {
            throw new Error(`stage ${input.stage} cannot close before ${missing.join(', ')} are recorded`);
        }
        if (!input.execute) {
            return {
                status: 'COMPLETED', exitCode: 0,
                stdoutTail: JSON.stringify({ correlationId, mode: 'DRY_RUN', stage: input.stage, evidence: declared.length, priorStagesCovered: stageIndex }),
                stderrTail: '',
            };
        }
        const receipt = {
            runbookId: exports.GENESIS_GAP_CLOSURE_RUNBOOK_ID,
            document: 'STAGE_RECEIPT',
            stage: input.stage,
            status: 'RECORDED',
            correlationId,
            evidenceSha256: declared,
            stageApprovalSha256: input.stageApprovalSha256,
            priorStageReceiptSha256: input.priorStageReceiptSha256,
            recordedAt: new Date(ports.now()).toISOString(),
        };
        const receiptDigest = ports.emit(receipt);
        return {
            status: 'COMPLETED', exitCode: 0,
            stdoutTail: JSON.stringify({ correlationId, mode: 'APPLIED', stage: input.stage, receiptSha256: receiptDigest }),
            stderrTail: '',
        };
    }
    catch (error) {
        return {
            status: 'FAILED', exitCode: 1,
            stdoutTail: JSON.stringify({ correlationId, severity: 'HIGH' }),
            stderrTail: error instanceof Error ? error.message : 'Gap-closure stage record failed',
        };
    }
}
//# sourceMappingURL=genesisGapClosureRunbook.js.map