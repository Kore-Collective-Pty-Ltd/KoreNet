import { z } from 'zod';
import { createHash } from 'node:crypto';
import { readFileSync, writeFileSync, mkdirSync } from 'node:fs';
import { join } from 'node:path';

export const GENESIS_GAP_CLOSURE_RUNBOOK_ID = 'RB-GENESIS-BRIDGE-ARENA-GAP-CLOSURE-001';

const hash = z.string().regex(/^[a-f0-9]{64}$/);
const STAGES = ['S01', 'S02', 'S03', 'S04', 'S05', 'S06', 'S07', 'S08', 'S09', 'S10'] as const;

const parametersSchema = z.object({
  stage: z.enum(STAGES),
  evidenceSha256: z.array(hash).min(1),
  stageApprovalSha256: hash,
  priorStageReceiptSha256: z.array(hash).default([]),
  correlationId: z.string().uuid(),
  execute: z.boolean().default(false),
  executionIntentObject: z.object({
    requestedAction: z.literal('RECORD_GAP_CLOSURE_STAGE'),
    movesMoney: z.literal(false),
    genesisActivation: z.literal(false),
  }).strict(),
}).strict();

export type GapClosureParameters = z.infer<typeof parametersSchema>;

export function parseGapClosureParameters(
  correlationId: string, runbookId: string, parameters: Record<string, unknown>,
): GapClosureParameters {
  const parsed = parametersSchema.safeParse(parameters);
  if (runbookId !== GENESIS_GAP_CLOSURE_RUNBOOK_ID || !parsed.success
    || parsed.data.correlationId !== correlationId) {
    throw new Error('Invalid gap-closure parameters or correlation binding');
  }
  return parsed.data;
}

export type GapClosurePorts = {
  evidence: (digest: string) => Buffer;
  emit: (document: unknown) => string;
  now: () => number;
};
export type GapClosureResult = {
  status: 'COMPLETED' | 'FAILED';
  exitCode: number;
  stdoutTail: string;
  stderrTail: string;
};

function evidenceDir(): string {
  const directory = process.env['KORENET_EVIDENCE_DIR'] ?? process.env['GENESIS_ROLLOUT_EVIDENCE_DIR'];
  if (!directory) throw new Error('evidence directory is required');
  return directory;
}

function defaults(): GapClosurePorts {
  return {
    evidence: digest => {
      if (!/^[a-f0-9]{64}$/.test(digest)) throw new Error('invalid evidence digest');
      const buffer = readFileSync(join(evidenceDir(), `${digest}.json`));
      if (buffer.length > 16 * 1024 * 1024) throw new Error('evidence exceeds limit');
      return buffer;
    },
    emit: document => {
      const canonical = (item: unknown): unknown => {
        if (Array.isArray(item)) return item.map(canonical);
        if (item && typeof item === 'object') return Object.fromEntries(Object.entries(item)
          .sort(([left], [right]) => left < right ? -1 : left > right ? 1 : 0)
          .map(([key, child]) => [key, canonical(child)]));
        return item;
      };
      const raw = Buffer.from(JSON.stringify(canonical(document), undefined, 2), 'utf8');
      const digest = createHash('sha256').update(raw).digest('hex');
      const directory = evidenceDir();
      mkdirSync(directory, { recursive: true });
      writeFileSync(join(directory, `${digest}.json`), raw);
      return digest;
    },
    now: Date.now,
  };
}

function evidence(ports: GapClosurePorts, digest: string): Record<string, unknown> {
  const raw = ports.evidence(digest);
  if (createHash('sha256').update(raw).digest('hex') !== digest) throw new Error('evidence hash mismatch');
  const parsed: unknown = JSON.parse(raw.toString('utf8'));
  if (!parsed || typeof parsed !== 'object' || Array.isArray(parsed)) throw new Error('evidence must be a JSON object');
  return parsed as Record<string, unknown>;
}

const approvalSchema = z.object({
  runbookId: z.literal(GENESIS_GAP_CLOSURE_RUNBOOK_ID),
  document: z.literal('STAGE_APPROVAL'),
  stage: z.enum(STAGES),
  evidenceSha256: z.array(hash).min(1),
  approverKeyId: z.string().min(1),
  status: z.literal('APPROVED'),
  decidedAt: z.string().min(1),
}).strict();
const receiptSchema = z.object({
  runbookId: z.literal(GENESIS_GAP_CLOSURE_RUNBOOK_ID),
  document: z.literal('STAGE_RECEIPT'),
  stage: z.enum(STAGES),
  status: z.literal('RECORDED'),
  recordedAt: z.string().min(1),
}).passthrough();

export async function dispatchGenesisGapClosureRunbook(
  correlationId: string, runbookId: string, parameters: Record<string, unknown>, ports: GapClosurePorts = defaults(),
): Promise<GapClosureResult> {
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

    const covered = new Set<string>();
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
      runbookId: GENESIS_GAP_CLOSURE_RUNBOOK_ID,
      document: 'STAGE_RECEIPT' as const,
      stage: input.stage,
      status: 'RECORDED' as const,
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
  } catch (error: unknown) {
    return {
      status: 'FAILED', exitCode: 1,
      stdoutTail: JSON.stringify({ correlationId, severity: 'HIGH' }),
      stderrTail: error instanceof Error ? error.message : 'Gap-closure stage record failed',
    };
  }
}
