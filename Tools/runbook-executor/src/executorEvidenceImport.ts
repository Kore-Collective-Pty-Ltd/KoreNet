import { createHash } from 'node:crypto';
import { isDeepStrictEqual } from 'node:util';
import type { Pool } from './sqlFacade';
import { z } from 'zod';

const digest = z.string().regex(/^[a-f0-9]{64}$/);
const hash = (value: Buffer) => createHash('sha256').update(value).digest('hex');
const podSchema = z.object({
  name: z.string().min(1).max(253), uid: z.string().uuid(), node: z.string().min(1).max(253),
  imageID: z.string().min(1).max(1024), restartCount: z.number().int().nonnegative(),
}).strict();
const fileSchema = z.object({
  path: z.string().min(1).max(1024).refine(value => !value.startsWith('/')
    && !/[\\:\x00-\x1f]/.test(value) && value.split('/').every(part => part !== '' && part !== '.' && part !== '..')),
  size: z.number().int().nonnegative().max(64 * 1024 * 1024), sha256: digest, data: z.string(),
}).strict();
const bundleSchema = z.object({
  version: z.literal(1), context: z.literal('akskoreneet'), namespace: z.literal('korenet-copilot'),
  deployment: z.literal('mcp-runbook-executor'), root: z.literal('/var/lib/runbook-executor/evidence'),
  correlationId: z.string().uuid(), timestampUtc: z.string().datetime({ offset: true }),
  quiescenceAttested: z.literal(true),
  inventory: z.object({
    deploymentUid: z.string().uuid(), deploymentResourceVersion: z.string().min(1).max(100),
    pods: z.array(podSchema).min(1).max(4),
  }).strict(),
  exports: z.array(z.object({ pod: podSchema, files: z.array(fileSchema).max(10000) }).strict()).min(1).max(4),
}).strict();

export function validateEvidenceExport(raw: Buffer, expectedSha256: string, expectedDeploymentUid: string) {
  digest.parse(expectedSha256);
  z.string().uuid().parse(expectedDeploymentUid);
  if (raw.length > 384 * 1024 * 1024 || hash(raw) !== expectedSha256) throw new Error('Export bundle size or digest mismatch');
  const bundle = bundleSchema.parse(JSON.parse(raw.toString('utf8')));
  if (bundle.inventory.deploymentUid !== expectedDeploymentUid) throw new Error('Export deployment identity mismatch');
  if (!isDeepStrictEqual(bundle.inventory.pods, bundle.exports.map(entry => entry.pod))
    || new Set(bundle.inventory.pods.map(pod => pod.uid)).size !== bundle.inventory.pods.length) {
    throw new Error('Export pod coverage mismatch');
  }
  const sharedPaths = new Map<string, string>();
  const files: { podUid: string; path: string; content: Buffer; sha256: string }[] = [];
  for (const entry of bundle.exports) {
    const paths = new Set<string>();
    let totalBytes = 0;
    for (const file of entry.files) {
      const content = Buffer.from(file.data, 'base64');
      if (content.toString('base64') !== file.data || content.length !== file.size || hash(content) !== file.sha256) {
        throw new Error('Export file encoding, size or digest mismatch');
      }
      totalBytes += content.length;
      if (totalBytes > 64 * 1024 * 1024 || paths.has(file.path)) throw new Error('Export duplicate path or per-pod size exceeded');
      paths.add(file.path);
      const previous = sharedPaths.get(file.path);
      if (previous !== undefined && previous !== file.sha256) throw new Error('Conflicting evidence across source pods');
      sharedPaths.set(file.path, file.sha256);
      files.push({ podUid: entry.pod.uid, path: file.path, content, sha256: file.sha256 });
    }
  }
  return { bundle, files, sha256: expectedSha256 };
}

export async function importExecutorEvidence(options: {
  pool: Pool; database: string; tenantId: string; raw: Buffer;
  expectedSha256: string; expectedDeploymentUid: string;
}): Promise<{ bundleSha256: string; fileCopies: number; verified: true }> {
  z.string().uuid().parse(options.tenantId);
  const validated = validateEvidenceExport(options.raw, options.expectedSha256, options.expectedDeploymentUid);
  const client = await options.pool.connect();
  let committed = false;
  try {
    await client.query('BEGIN');
    const identity = await client.query('SELECT DB_NAME() AS database');
    if (identity.rows[0]?.database !== options.database) throw new Error('Import database identity mismatch');
    await client.query(
      `DECLARE @lock int;
       EXEC @lock = sp_getapplock @Resource = @p1, @LockMode = 'Exclusive',
         @LockOwner = 'Transaction', @LockTimeout = 10000;
       IF @lock < 0 THROW 55000, 'Evidence import lock acquisition failed', 1;`,
      [`executor-evidence-import:${options.tenantId}:${options.expectedDeploymentUid}`],
    );
    await client.query(
      `INSERT INTO executor_persistence.evidence_exports
       (tenant_id, bundle_sha256, deployment_uid, export_correlation_id, exported_at, raw_bundle)
       SELECT @p1, @p2, @p3, @p4, @p5, @p6
       WHERE NOT EXISTS (
         SELECT 1 FROM executor_persistence.evidence_exports
         WHERE tenant_id = @p1 AND bundle_sha256 = @p2)`,
      [options.tenantId, validated.sha256, options.expectedDeploymentUid,
        validated.bundle.correlationId, validated.bundle.timestampUtc, options.raw],
    );
    const stored = await client.query(
      `SELECT raw_bundle FROM executor_persistence.evidence_exports WHERE tenant_id = $1 AND bundle_sha256 = $2`,
      [options.tenantId, validated.sha256],
    );
    if (!Buffer.isBuffer(stored.rows[0]?.raw_bundle) || !stored.rows[0].raw_bundle.equals(options.raw)) {
      throw new Error('Stored export bundle does not match source bytes');
    }
    for (const file of validated.files) {
      const previous = await client.query(
        `SELECT DISTINCT content_sha256 FROM executor_persistence.historical_evidence
         WHERE tenant_id = $1 AND deployment_uid = $2 AND source_path = $3`,
        [options.tenantId, options.expectedDeploymentUid, file.path],
      );
      if (previous.rows.some(row => row.content_sha256 !== file.sha256)) throw new Error('Conflicting previously imported evidence');
      await client.query(
        `INSERT INTO executor_persistence.historical_evidence
         (tenant_id, bundle_sha256, deployment_uid, pod_uid, source_path, content_sha256, content)
         SELECT @p1, @p2, @p3, @p4, @p5, @p6, @p7
         WHERE NOT EXISTS (
           SELECT 1 FROM executor_persistence.historical_evidence
           WHERE tenant_id = @p1 AND bundle_sha256 = @p2 AND pod_uid = @p4 AND source_path = @p5)`,
        [options.tenantId, validated.sha256, options.expectedDeploymentUid, file.podUid, file.path, file.sha256, file.content],
      );
      const readback = await client.query(
        `SELECT content, content_sha256 FROM executor_persistence.historical_evidence
         WHERE tenant_id = $1 AND bundle_sha256 = $2 AND pod_uid = $3 AND source_path = $4`,
        [options.tenantId, validated.sha256, file.podUid, file.path],
      );
      if (!Buffer.isBuffer(readback.rows[0]?.content) || !readback.rows[0].content.equals(file.content)
        || readback.rows[0].content_sha256 !== file.sha256) throw new Error('Historical evidence readback failed');
    }
    await client.query('COMMIT');
    committed = true;
  } finally {
    try { if (!committed) await client.query('ROLLBACK'); }
    finally { client.release(); }
  }
  const independent = await options.pool.query(
    `SELECT raw_bundle FROM executor_persistence.evidence_exports WHERE tenant_id = $1 AND bundle_sha256 = $2`,
    [options.tenantId, validated.sha256],
  );
  if (!Buffer.isBuffer(independent.rows[0]?.raw_bundle) || hash(independent.rows[0].raw_bundle) !== validated.sha256) {
    throw new Error('Post-commit export verification failed; retain source pods');
  }
  for (const file of validated.files) {
    const persisted = await options.pool.query(
      `SELECT content, content_sha256 FROM executor_persistence.historical_evidence
       WHERE tenant_id = $1 AND bundle_sha256 = $2 AND pod_uid = $3 AND source_path = $4`,
      [options.tenantId, validated.sha256, file.podUid, file.path],
    );
    if (!Buffer.isBuffer(persisted.rows[0]?.content) || !persisted.rows[0].content.equals(file.content)
      || persisted.rows[0].content_sha256 !== file.sha256) {
      throw new Error('Post-commit file verification failed; retain source pods');
    }
  }
  return { bundleSha256: validated.sha256, fileCopies: validated.files.length, verified: true };
}
