import { createHash } from 'node:crypto';
import { performance } from 'node:perf_hooks';
import { z } from 'zod';

export const COPY_TABLES = {
  runs: { keys: ['tenant_id', 'correlation_id'], columns: ['tenant_id', 'correlation_id', 'runbook_id', 'idempotency_key_sha256', 'parameters_sha256', 'authority_id', 'acceptance_receipt', 'phase', 'result', 'result_sha256', 'created_at', 'recorded_at'] },
  artifacts: { keys: ['tenant_id', 'correlation_id', 'name'], columns: ['tenant_id', 'correlation_id', 'name', 'content_sha256', 'content', 'recorded_at'] },
  operation_claims: { keys: ['tenant_id', 'runbook_id', 'reference_sha256'], columns: ['tenant_id', 'correlation_id', 'runbook_id', 'reference_sha256', 'idempotency_id', 'payload_sha256', 'binding_sha256', 'recorded_at'] },
  evidence_exports: { keys: ['tenant_id', 'bundle_sha256'], columns: ['tenant_id', 'bundle_sha256', 'deployment_uid', 'export_correlation_id', 'exported_at', 'raw_bundle', 'imported_at'] },
  historical_evidence: { keys: ['tenant_id', 'bundle_sha256', 'pod_uid', 'source_path'], columns: ['tenant_id', 'bundle_sha256', 'deployment_uid', 'pod_uid', 'source_path', 'content_sha256', 'content'] },
} as const;
export type CopyTable = keyof typeof COPY_TABLES;
export type CopyRow = Record<string, unknown>;
export const COPY_TIMESTAMPS = new Set(['created_at', 'recorded_at', 'exported_at', 'imported_at']);
export const COPY_GUIDS = new Set(['tenant_id', 'correlation_id', 'deployment_uid', 'export_correlation_id', 'pod_uid', 'idempotency_id']);
export const COPY_IDENTITY = {
  sourceHost: 'korenetprog.postgres.database.azure.com', sourceDatabase: 'korenet_fabric',
  targetHost: 'korenet-sql-san-prod.database.windows.net', targetDatabase: 'KoreNetProd',
} as const;
const digest = z.string().regex(/^[a-f0-9]{64}$/);
const uuid = z.string().uuid();
const requestSchema = z.object({
  tenantId: uuid, correlationId: uuid, causationId: uuid,
  expectedTargetSchemaSha256: digest,
  maxRowsPerTable: z.number().int().min(1).max(10000).default(1000),
  maxBytes: z.number().int().min(1).max(64 * 1024 * 1024).default(16 * 1024 * 1024),
  maxDurationMs: z.number().int().min(1000).max(300000).default(60000),
}).strict();
export type CopyRequest = z.input<typeof requestSchema>;
export type ValidatedCopyRequest = z.output<typeof requestSchema>;
export type CopyReview = {
  signedRequestSha256: string;
  approvalReference: string;
  writerFreezeReviewReference: string;
  writerFreezeEvidenceSha256: string;
};
export interface CopySource {
  open(request: ValidatedCopyRequest): Promise<void>;
  read(table: CopyTable): Promise<CopyRow[]>;
  rollbackAndClose(): Promise<void>;
}
export interface CopyTarget {
  open(request: ValidatedCopyRequest, mode: 'plan' | 'copy'): Promise<void>;
  read(table: CopyTable): Promise<CopyRow[]>;
  insert(table: CopyTable, row: CopyRow): Promise<void>;
  validateKeys(rows: ReadonlyMap<CopyTable, Map<string, CopyRow>>): Promise<void>;
  commit(): Promise<void>;
  rollbackAndClose(): Promise<void>;
  close(): Promise<void>;
}
export type CopyOutcome = {
  tenantId: string; correlationId: string; causationId: string; timestampUtc: string;
  eventType: 'EXECUTOR_PERSISTENCE_COPY';
  status: 'PLANNED' | 'COPIED_REQUIRES_CUTOVER_REVIEW' | 'BLOCKED' | 'UNKNOWN';
  phase: string; code: string; requestSha256: string;
  tables: { table: CopyTable; sourceRows: number; existingRows: number; inserts: number; snapshotSha256: string }[];
  authorityCutover: false; nonceReplayProven: false;
};
export class CopyBlocked extends Error {
  constructor(readonly code: string) { super(code); }
}
const requireCopy = (condition: unknown, code: string): void => { if (!condition) throw new CopyBlocked(code); };
export const copyHash = (value: string | Buffer): string => createHash('sha256').update(value).digest('hex');
export function copyRequestSha256(request: ValidatedCopyRequest, review: Omit<CopyReview, 'signedRequestSha256'>): string {
  return copyHash(JSON.stringify({ identity: COPY_IDENTITY, request, approvalReference: review.approvalReference,
    writerFreezeReviewReference: review.writerFreezeReviewReference, writerFreezeEvidenceSha256: review.writerFreezeEvidenceSha256 }));
}
export function copyUtc(value: unknown): string {
  requireCopy(typeof value === 'string', 'TIMESTAMP_NOT_TEXT');
  const match = /^(\d{4})-(\d{2})-(\d{2})T(\d{2}):(\d{2}):(\d{2})(?:\.(\d{1,7}))?Z$/.exec(value as string);
  requireCopy(match, 'TIMESTAMP_NOT_UTC');
  const [, yearText, monthText, dayText, hourText, minuteText, secondText, fraction = ''] = match!;
  const year = Number(yearText), month = Number(monthText), day = Number(dayText);
  const days = [31, year % 4 === 0 && (year % 100 !== 0 || year % 400 === 0) ? 29 : 28, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31];
  requireCopy(year > 0 && month >= 1 && month <= 12 && day >= 1 && day <= days[month - 1]
    && Number(hourText) < 24 && Number(minuteText) < 60 && Number(secondText) < 60
    && (fraction.length < 7 || fraction[6] === '0'), 'TIMESTAMP_PRECISION_OR_RANGE');
  return `${yearText}-${monthText}-${dayText}T${hourText}:${minuteText}:${secondText}.${fraction.slice(0, 6).padEnd(6, '0')}Z`;
}
function normalized(table: CopyTable, row: CopyRow, tenantId: string): CopyRow {
  const columns: readonly string[] = COPY_TABLES[table].columns;
  requireCopy(Object.keys(row).length === columns.length && columns.every(column => Object.hasOwn(row, column)), 'COLUMN_SET_MISMATCH');
  const result: CopyRow = {};
  for (const column of columns) {
    const value = row[column];
    const nullable = table === 'runs' && ['result', 'result_sha256', 'recorded_at'].includes(column);
    if (value === null) { requireCopy(nullable, 'NULL_REQUIRED_COLUMN'); result[column] = null; continue; }
    if (COPY_GUIDS.has(column)) result[column] = uuid.parse(value).toLowerCase();
    else if (COPY_TIMESTAMPS.has(column)) result[column] = copyUtc(value);
    else if (['content', 'raw_bundle'].includes(column)) {
      requireCopy(Buffer.isBuffer(value), 'BINARY_REQUIRED'); result[column] = Buffer.from(value as Buffer);
    } else {
      requireCopy(typeof value === 'string', 'TEXT_REQUIRED');
      const text = value as string;
      requireCopy(!text.includes('\0') && !/[\uD800-\uDBFF](?![\uDC00-\uDFFF])|(?<![\uD800-\uDBFF])[\uDC00-\uDFFF]/u.test(text), 'TEXT_ENCODING');
      if (column.endsWith('_sha256')) digest.parse(text);
      const limit = ({ runbook_id: 200, authority_id: 256, name: 512, source_path: 400, phase: 20 } as Record<string, number>)[column];
      if (limit) requireCopy(text.length > 0 && text.length <= limit && text.trimEnd() === text, 'TEXT_LENGTH_OR_PADDING');
      result[column] = text;
    }
  }
  requireCopy(result.tenant_id === tenantId.toLowerCase(), 'TENANT_MISMATCH');
  if (table === 'runs') requireCopy(['COMPLETED', 'FAILED'].includes(String(result.phase)), 'UNRESOLVED_EXECUTION');
  for (const [content, sha] of [['content', 'content_sha256'], ['raw_bundle', 'bundle_sha256'], ['result', 'result_sha256']]) {
    if (Object.hasOwn(result, content)) requireCopy(result[content] !== null && copyHash(result[content] as string | Buffer) === result[sha], 'CONTENT_HASH_MISMATCH');
  }
  if (table === 'runs') {
    requireCopy(result.recorded_at !== null, 'MISSING_RECORDED_AT');
    JSON.parse(result.acceptance_receipt as string);
    JSON.parse(result.result as string);
  }
  return result;
}
function rowText(table: CopyTable, row: CopyRow): string {
  return JSON.stringify(COPY_TABLES[table].columns.map(column => Buffer.isBuffer(row[column])
    ? { bytes: (row[column] as Buffer).length, sha256: copyHash(row[column] as Buffer) } : row[column]));
}
const rowKey = (table: CopyTable, row: CopyRow): string => JSON.stringify(COPY_TABLES[table].keys.map(column => row[column]));
function indexed(table: CopyTable, rows: CopyRow[], request: ValidatedCopyRequest): Map<string, CopyRow> {
  requireCopy(rows.length <= request.maxRowsPerTable, 'ROW_LIMIT');
  const result = new Map<string, CopyRow>();
  for (const row of rows) {
    const valid = normalized(table, row, request.tenantId), key = rowKey(table, valid);
    requireCopy(!result.has(key), 'DUPLICATE_KEY'); result.set(key, valid);
  }
  return result;
}
function validateRelations(data: Map<CopyTable, Map<string, CopyRow>>): void {
  const runs = data.get('runs')!;
  const uniqueRuns = new Set<string>(), uniqueClaims = new Set<string>();
  for (const row of runs.values()) {
    const key = JSON.stringify([row.tenant_id, row.runbook_id, row.idempotency_key_sha256]);
    requireCopy(!uniqueRuns.has(key), 'DUPLICATE_IDEMPOTENCY'); uniqueRuns.add(key);
  }
  for (const table of ['artifacts', 'operation_claims'] as const) for (const row of data.get(table)!.values()) {
    const parent = runs.get(JSON.stringify([row.tenant_id, row.correlation_id]));
    requireCopy(parent, 'MISSING_RUN');
    if (table === 'operation_claims') {
      requireCopy(parent!.runbook_id === row.runbook_id, 'CLAIM_RUNBOOK_MISMATCH');
      const key = JSON.stringify([row.tenant_id, row.runbook_id, row.idempotency_id]);
      requireCopy(!uniqueClaims.has(key), 'DUPLICATE_OPERATION_IDEMPOTENCY'); uniqueClaims.add(key);
    }
  }
  for (const row of data.get('historical_evidence')!.values()) {
    const parent = data.get('evidence_exports')!.get(JSON.stringify([row.tenant_id, row.bundle_sha256]));
    requireCopy(parent && parent.deployment_uid === row.deployment_uid, 'MISSING_OR_MISMATCHED_EXPORT');
  }
}
export type CopyDependencies = { source: CopySource; target: CopyTarget; emit: (outcome: CopyOutcome) => Promise<void> };

async function runCopy(dependencies: CopyDependencies, input: CopyRequest, review?: CopyReview, beforeCommit?: () => Promise<void>): Promise<CopyOutcome> {
  const request = requestSchema.parse(input);
  const outcome: CopyOutcome = { ...request, eventType: 'EXECUTOR_PERSISTENCE_COPY', timestampUtc: new Date().toISOString(),
    status: 'BLOCKED', phase: 'OPEN', code: 'NOT_COMPLETE', requestSha256: review?.signedRequestSha256 ?? copyHash(JSON.stringify(request)),
    tables: [], authorityCutover: false, nonceReplayProven: false };
  const deadline = performance.now() + request.maxDurationMs;
  const bounded = () => requireCopy(performance.now() < deadline, 'DURATION_LIMIT');
  let committed = false, committing = false;
  try {
    await dependencies.source.open(request); bounded();
    await dependencies.target.open(request, review ? 'copy' : 'plan'); bounded();
    outcome.phase = 'VALIDATE';
    const source = new Map<CopyTable, Map<string, CopyRow>>(), target = new Map<CopyTable, Map<string, CopyRow>>();
    let bytes = 0;
    for (const table of Object.keys(COPY_TABLES) as CopyTable[]) {
      bounded();
      source.set(table, indexed(table, await dependencies.source.read(table), request));
      target.set(table, indexed(table, await dependencies.target.read(table), request));
      for (const collection of [source.get(table)!, target.get(table)!]) for (const row of collection.values()) {
        for (const value of Object.values(row)) bytes += Buffer.isBuffer(value) ? value.length : Buffer.byteLength(String(value));
      }
      requireCopy(bytes <= request.maxBytes, 'BYTE_LIMIT');
      for (const [key, row] of target.get(table)!) requireCopy(source.get(table)!.has(key)
        && rowText(table, source.get(table)!.get(key)!) === rowText(table, row), 'TARGET_CONFLICT');
      outcome.tables.push({ table, sourceRows: source.get(table)!.size, existingRows: target.get(table)!.size,
        inserts: source.get(table)!.size - target.get(table)!.size,
        snapshotSha256: copyHash(JSON.stringify([...source.get(table)!].map(([key, row]) => [key, rowText(table, row)]).sort())) });
    }
    validateRelations(source); validateRelations(target);
    await dependencies.target.validateKeys(source); bounded();
    if (review) {
      outcome.phase = 'INSERT';
      for (const [table, rows] of source) for (const [key, row] of rows) if (!target.get(table)!.has(key)) {
        bounded(); await dependencies.target.insert(table, row);
      }
      outcome.phase = 'REPROOF';
      for (const [table, rows] of source) {
        bounded();
        const sourceAgain = indexed(table, await dependencies.source.read(table), request);
        const targetAgain = indexed(table, await dependencies.target.read(table), request);
        requireCopy(rows.size === sourceAgain.size && rows.size === targetAgain.size, 'REPROOF_COUNT');
        for (const [key, row] of rows) requireCopy(sourceAgain.has(key) && targetAgain.has(key)
          && rowText(table, row) === rowText(table, sourceAgain.get(key)!)
          && rowText(table, row) === rowText(table, targetAgain.get(key)!), 'REPROOF_CONTENT');
      }
      outcome.phase = 'PRECOMMIT'; await dependencies.emit({ ...outcome, code: 'PARITY_REPROVED' }); bounded();
      requireCopy(beforeCommit, 'MISSING_COMMIT_AUTHORIZATION'); await beforeCommit!(); bounded();
      outcome.phase = 'COMMITTING'; committing = true;
      await dependencies.target.commit(); committed = true;
      outcome.status = 'COPIED_REQUIRES_CUTOVER_REVIEW'; outcome.code = 'COPY_COMMITTED';
    } else { outcome.status = 'PLANNED'; outcome.code = 'NO_WRITES'; }
    outcome.phase = 'COMPLETE';
  } catch (error) {
    outcome.status = committing ? 'UNKNOWN' : 'BLOCKED';
    outcome.code = error instanceof CopyBlocked ? error.code : 'COPY_ADAPTER_OR_VALIDATION_FAILURE';
  } finally {
    try { await dependencies.source.rollbackAndClose(); } catch { outcome.status = 'UNKNOWN'; outcome.code = 'SOURCE_CLEANUP_FAILED'; }
    try {
      if (committed) await dependencies.target.close(); else await dependencies.target.rollbackAndClose();
    } catch { outcome.status = 'UNKNOWN'; outcome.code = 'TARGET_CLEANUP_FAILED'; }
  }
  try { await dependencies.emit(outcome); } catch { outcome.status = 'UNKNOWN'; outcome.code = 'AUDIT_DELIVERY_FAILED'; }
  return outcome;
}

export const planExecutorPersistenceCopy = (dependencies: CopyDependencies, request: CopyRequest): Promise<CopyOutcome> => runCopy(dependencies, request);

export function bindGovernedExecutorPersistenceCopy<DispatchContext>(host: {
  authorize: (context: DispatchContext, binding: { request: ValidatedCopyRequest; review: CopyReview; requestSha256: string }) => Promise<void>;
  authorizeCommit: (context: DispatchContext, binding: { request: ValidatedCopyRequest; review: CopyReview; requestSha256: string }) => Promise<void>;
  adapters: () => CopyDependencies;
}) {
  return async (context: DispatchContext, input: CopyRequest, review: CopyReview): Promise<CopyOutcome> => {
    const request = requestSchema.parse(input);
    digest.parse(review.signedRequestSha256); digest.parse(review.writerFreezeEvidenceSha256);
    z.string().min(1).max(512).parse(review.approvalReference);
    z.string().min(1).max(512).parse(review.writerFreezeReviewReference);
    const requestSha256 = copyRequestSha256(request, review);
    requireCopy(requestSha256 === review.signedRequestSha256, 'REVIEW_REQUEST_BINDING');
    try { await host.authorize(context, { request, review, requestSha256 }); }
    catch { throw new CopyBlocked('HOST_AUTHORIZATION_REJECTED'); }
    return runCopy(host.adapters(), request, review, () => host.authorizeCommit(context, { request, review, requestSha256 }));
  };
}