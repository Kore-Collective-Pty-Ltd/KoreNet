import { execFile } from 'node:child_process';
import { promisify } from 'node:util';
import { readFile } from 'node:fs/promises';
import { createHash } from 'node:crypto';
import path from 'node:path';
import { Client } from './sqlFacade';
import { z } from 'zod';
import { hashApprovalParameters } from './approvalEnvelope';

export const TEAMS_R1_REVIEW_RELEASE_RUNBOOK_ID = 'RB-TEAMS-R1-REVIEW-RELEASE-001';
const digest = z.string().regex(/^[a-f0-9]{64}$/);
const image = (repository: string) => z.string().refine(value =>
  value.startsWith(`korenetsacr.azurecr.io/${repository}@sha256:`)
    && /^[a-f0-9]{64}$/.test(value.split('@sha256:')[1] ?? ''), 'Immutable repository image required');
const reference = z.object({ name: z.string().regex(/^[a-z0-9][a-z0-9.-]{0,252}$/),
  key: z.string().regex(/^[A-Za-z0-9._-]{1,253}$/) }).strict();
const snapshot = z.object({ uid: z.string().uuid(), resourceVersion: z.string().min(1), templateSha256: digest }).strict();
const configuration = z.object({
  tenantId: z.literal('c44685be-fd01-4433-a3b6-c46d3e11b82c'),
  audience: z.string().min(1).max(256), scope: z.string().regex(/^[A-Za-z][A-Za-z0-9._-]{0,127}$/),
  oauthConnectionName: z.string().regex(/^[A-Za-z0-9._-]{1,128}$/),
  bridgeEndpoint: z.string().url().refine(value => {
    const url = new URL(value);
    return url.protocol === 'https:' && !url.username && !url.password && !url.search && !url.hash
      && url.hostname.endsWith('.korenet.cloud') && url.pathname === '/api/teams/approval-bridge/invoke';
  }),
  database: reference, cardSigningKey: reference, notificationWebhook: reference,
  serviceBusNamespace: z.string().regex(/^[a-z0-9-]+\.servicebus\.windows\.net$/),
}).strict();
export const teamsR1ReviewReleaseSchema = z.object({
  sourceSha: z.string().regex(/^[a-f0-9]{40}$/), expectedClusterUid: z.string().uuid(),
  service: snapshot, bot: snapshot,
  serviceImage: image('korenet/teams-integration'), botImage: image('korenet-msteams'),
  serviceRollbackImage: image('korenet/teams-integration'), botRollbackImage: image('korenet-msteams'),
  expectedDatabaseHost: z.string().regex(/^[a-z0-9-]+\.database\.windows\.net$/),
  expectedDatabaseName: z.literal('KoreNetProd'), migrationSha256: digest, backupEvidenceSha256: digest,
  authenticationConfigurationSha256: digest, configuration,
  execute: z.boolean().default(false),
  executionIntentObject: z.object({ runbookId: z.literal(TEAMS_R1_REVIEW_RELEASE_RUNBOOK_ID),
    requestedAction: z.literal('RELEASE_TEAMS_R1_REVIEW'), financialExecution: z.literal(false) }).strict(),
}).strict();
type Parameters = z.infer<typeof teamsR1ReviewReleaseSchema>;
type EnvironmentEntry = { name: string; value?: string; valueFrom?: { secretKeyRef: z.infer<typeof reference> } };
const deploymentSchema = z.object({ metadata: z.object({ uid: z.string(), resourceVersion: z.string(), generation: z.number() }).passthrough(),
  spec: z.object({ replicas: z.number().int().positive(),
    selector: z.object({ matchLabels: z.record(z.string()) }).passthrough(), template: z.object({
    metadata: z.object({ annotations: z.record(z.string()).optional() }).passthrough().optional(),
    spec: z.object({ containers: z.array(z.object({ name: z.string(), image: z.string(),
      env: z.array(z.object({ name: z.string() }).passthrough()).optional() }).passthrough()).length(1) }).passthrough(),
  }).passthrough() }).passthrough(), status: z.object({ observedGeneration: z.number(), updatedReplicas: z.number(),
    readyReplicas: z.number(), availableReplicas: z.number() }).passthrough() });
type Deployment = z.infer<typeof deploymentSchema>;
export interface ReleaseDatabase {
  connect(): Promise<unknown>;
  query(sql: string, values?: unknown[]): Promise<{ rows: Record<string, unknown>[] }>;
  end(): Promise<void>;
}
export interface TeamsReleaseDependencies {
  command(args: string[]): Promise<string>;
  readArtifact(kind: 'migration' | 'backup'): Promise<string>;
  database(role: 'migration' | 'application', expectedHost: string): ReleaseDatabase;
  now(): Date;
}
const executeFile = promisify(execFile);
const defaults: TeamsReleaseDependencies = {
  command: async args => {
    try { return (await executeFile('kubectl', ['--request-timeout=330s', ...args], { timeout: 350000, maxBuffer: 8 * 1024 * 1024 })).stdout; }
    catch { throw new Error('Teams release Kubernetes operation failed; output withheld'); }
  },
  readArtifact: kind => readFile(kind === 'backup' ? '/mnt/teams-review-release/backup.json'
    : path.join(process.env['REPO_ROOT'] ?? '/app', 'Fabric.Data/Migrations/20260914_TeamsApprovalDurability.mssql.sql'), 'utf8'),
  database: (role, expectedHost) => {
    const raw = process.env[role === 'migration' ? 'TEAMS_RELEASE_MIGRATION_DATABASE_URL' : 'TEAMS_RELEASE_APPLICATION_DATABASE_URL'];
    if (!raw) throw new Error('Teams release database credential projection is missing');
    let url: URL;
    try { url = new URL(raw); } catch { throw new Error('Invalid Teams release database projection'); }
    if (!['mssql:', 'sqlserver:'].includes(url.protocol) || url.hostname !== expectedHost
        || url.pathname !== '/KoreNetProd' || url.hash || !url.username || url.search)
      throw new Error('Database credential projection does not match approved host/database or contains unsupported options');
    return new Client({ host: url.hostname, port: Number(url.port || '1433'), database: 'KoreNetProd',
      user: decodeURIComponent(url.username), password: decodeURIComponent(url.password), ssl: { rejectUnauthorized: true },
      connectionTimeoutMillis: 10000, statement_timeout: 120000, query_timeout: 130000 });
  },
  now: () => new Date(),
};
const sha256 = (value: string) => createHash('sha256').update(value, 'utf8').digest('hex');
const targets = ['teams-integration', 'korenet-korenet-msteams'] as const;
function healthy(deployment: Deployment): boolean {
  return deployment.status.observedGeneration === deployment.metadata.generation
    && deployment.status.updatedReplicas === deployment.spec.replicas
    && deployment.status.readyReplicas === deployment.spec.replicas
    && deployment.status.availableReplicas === deployment.spec.replicas;
}
function templateFor(deployment: Deployment, parameters: Parameters, index: number, correlationId: string) {
  const template = structuredClone(deployment.spec.template);
  const container = template.spec.containers[0]!;
  const config = parameters.configuration;
  const entries: EnvironmentEntry[] = [{ name: 'Teams__ApprovalBridge__TenantId', value: config.tenantId }];
  if (index === 0) entries.push(
    { name: 'Teams__ApprovalBridge__Audience', value: config.audience },
    { name: 'Teams__ApprovalBridge__Scope', value: config.scope },
    { name: 'Teams__ApprovalPersistence__ExpectedDatabase', value: parameters.expectedDatabaseName },
    { name: 'ConnectionStrings__FabricDb', valueFrom: { secretKeyRef: config.database } },
    { name: 'Teams__CardSecurity__HmacSecret', valueFrom: { secretKeyRef: config.cardSigningKey } },
    { name: 'Teams__ApprovalNotifications__WebhookUrl', valueFrom: { secretKeyRef: config.notificationWebhook } },
    { name: 'Teams__ApprovalNotifications__ServiceBusNamespace', value: config.serviceBusNamespace });
  else entries.push({ name: 'Teams__ApprovalBridge__OAuthConnectionName', value: config.oauthConnectionName },
    { name: 'Teams__ApprovalBridge__Endpoint', value: config.bridgeEndpoint });
  const current = container.env ?? [];
  if (new Set(current.map(entry => entry.name)).size !== current.length) throw new Error('Duplicate target environment names');
  container.env = [...current.filter(entry => !entries.some(update => update.name === entry.name)), ...entries];
  container.image = index === 0 ? parameters.serviceImage : parameters.botImage;
  if (index === 0) container['readinessProbe'] = { httpGet: { path: '/health/ready', port: 8080 },
    initialDelaySeconds: 20, periodSeconds: 10, timeoutSeconds: 5, failureThreshold: 6 };
  template.metadata = { ...template.metadata, annotations: { ...template.metadata?.annotations,
    'korenet.cloud/teams-review-release': correlationId, 'korenet.cloud/source-sha': parameters.sourceSha } };
  return template;
}
async function readDeployment(dependencies: TeamsReleaseDependencies, name: string) {
  return deploymentSchema.parse(JSON.parse(await dependencies.command(['-n', 'default', 'get', 'deployment', name, '-o', 'json'])));
}

// A tag-pinned spec is accepted only when every running pod already reports the approved digest.
async function servesRollbackDigest(dependencies: TeamsReleaseDependencies, deployment: Deployment, rollback: string) {
  if (deployment.spec.template.spec.containers[0]!.image === rollback) return true;
  const selector = Object.entries(deployment.spec.selector.matchLabels)
    .map(([label, value]) => `${label}=${value}`).join(',');
  if (!selector) return false;
  const pods = z.object({ items: z.array(z.object({ status: z.object({
    containerStatuses: z.array(z.object({ imageID: z.string() }).passthrough()).optional(),
  }).passthrough() }).passthrough()) }).parse(JSON.parse(
    await dependencies.command(['-n', 'default', 'get', 'pods', '-l', selector, '-o', 'json'])));
  if (pods.items.length < deployment.spec.replicas) return false;
  const repository = rollback.split('@')[0];
  return pods.items.every(pod => {
    const served = (pod.status.containerStatuses ?? [])
      .map(status => status.imageID.replace(/^docker-pullable:\/\//, ''))
      .filter(imageID => imageID.startsWith(`${repository}@`));
    return served.length > 0 && served.every(imageID => imageID === rollback);
  });
}
async function checkDatabase(database: ReleaseDatabase, parameters: Parameters, migrated: boolean) {
  const identity = (await database.query('SELECT DB_NAME() AS database, encrypt_option AS tls FROM sys.dm_exec_connections WHERE session_id = @@SPID')).rows[0];
  if (identity?.['database'] !== parameters.expectedDatabaseName || identity?.['tls'] !== true) throw new Error('Database identity/TLS verification failed');
  const schema = (await database.query(`SELECT CONVERT(bit, CASE WHEN OBJECT_ID(N'teams.teams_approval', 'U') IS NOT NULL THEN 1 ELSE 0 END) AS approvals,
    CONVERT(bit, CASE WHEN OBJECT_ID(N'teams.teams_case', 'U') IS NOT NULL THEN 1 ELSE 0 END) AS cases,
    CONVERT(bit, CASE WHEN OBJECT_ID(N'teams.teams_approval_decision', 'U') IS NOT NULL THEN 1 ELSE 0 END) AS decisions,
    CONVERT(bit, CASE WHEN OBJECT_ID(N'teams.teams_audit_log', 'U') IS NOT NULL THEN 1 ELSE 0 END) AS audit,
    CONVERT(bit, CASE WHEN OBJECT_ID(N'teams.teams_approval_outbox', 'U') IS NOT NULL THEN 1 ELSE 0 END) AS outbox,
    CONVERT(bit, CASE WHEN OBJECT_ID(N'teams.teams_card_nonce', 'U') IS NOT NULL THEN 1 ELSE 0 END) AS nonces`)).rows[0];
  if (!schema || ['approvals', 'cases', 'decisions', 'audit', ...(migrated ? ['outbox', 'nonces'] : [])]
    .some(key => schema[key] !== true)) throw new Error('Required Teams schema is absent');
  await database.query(`SELECT a.id, a.case_id, a.action_name, a.action_hash, a.context_json,
    a.correlation_id, a.required_groups, a.status, a.expires_at, d.approval_id, d.actor_aad_id,
    d.actor_group, d.decision, c.correlation_id, l.id, l.payload_json, l.success
    FROM teams.teams_approval a, teams.teams_approval_decision d, teams.teams_case c, teams.teams_audit_log l WHERE 1 = 0`);
  const duplicates = (await database.query(`SELECT CAST(CASE WHEN
    EXISTS(SELECT 1 FROM teams.teams_case WHERE correlation_id IS NOT NULL GROUP BY correlation_id HAVING count(*)>1)
    OR EXISTS(SELECT 1 FROM teams.teams_approval GROUP BY action_hash HAVING count(*)>1)
    OR EXISTS(SELECT 1 FROM teams.teams_approval_decision GROUP BY approval_id,LOWER(actor_aad_id) HAVING count(*)>1)
    OR EXISTS(SELECT 1 FROM teams.teams_approval_decision GROUP BY approval_id,LOWER(actor_group) HAVING count(*)>1)
    THEN 1 ELSE 0 END AS bit) AS duplicates`)).rows[0];
  if (duplicates?.['duplicates'] !== false) throw new Error('Teams uniqueness preflight failed');
  if (migrated) {
    await database.query(`SELECT o.id, o.correlation_id, o.event_type, o.is_error, o.created_at,
      o.next_attempt_at, o.bus_delivered, o.teams_delivered, o.attempts, o.last_error,
      n.nonce_sha256, n.expires_at FROM teams.teams_approval_outbox o, teams.teams_card_nonce n WHERE 1 = 0`);
    const expected = [
      { name: 'UX_teams_case_correlation_id', table_name: 'teams_case', keys: 'correlation_id', predicate: '[correlation_id] IS NOT NULL' },
      { name: 'UX_teams_approval_action_hash', table_name: 'teams_approval', keys: 'action_hash', predicate: null },
      { name: 'UX_teams_approval_decision_actor_normalized', table_name: 'teams_approval_decision',
        keys: 'approval_id,actor_aad_id_norm', predicate: null },
      { name: 'UX_teams_approval_decision_group_normalized', table_name: 'teams_approval_decision',
        keys: 'approval_id,actor_group_norm', predicate: null },
    ];
    const indexes = (await database.query(`SELECT i.name AS name, t.name AS table_name,
      STUFF((SELECT ',' + c.name FROM sys.index_columns ic
        JOIN sys.columns c ON c.object_id = ic.object_id AND c.column_id = ic.column_id
        WHERE ic.object_id = i.object_id AND ic.index_id = i.index_id AND ic.is_included_column = 0
        ORDER BY ic.key_ordinal FOR XML PATH('')), 1, 1, '') AS keys,
      i.filter_definition AS predicate
      FROM sys.indexes i JOIN sys.tables t ON t.object_id = i.object_id
      JOIN sys.schemas s ON s.schema_id = t.schema_id
      WHERE s.name = 'teams' AND i.is_unique = 1 AND i.is_hypothetical = 0 AND i.is_disabled = 0
      AND i.name IN (SELECT LTRIM(RTRIM(value)) FROM STRING_SPLIT(@p1, ','))`, [expected.map(index => index.name).join(',')])).rows;
    const normalizePredicate = (value: unknown) => {
      if (value === null || value === undefined) return null;
      return String(value).replace(/^\((.*)\)$/s, '$1').trim();
    };
    if (indexes.length !== expected.length || expected.some(index => !indexes.some(actual =>
      actual['name'] === index.name && actual['table_name'] === index.table_name
      && actual['keys'] === index.keys && normalizePredicate(actual['predicate']) === index.predicate)))
      throw new Error('Teams unique index definitions are missing or incompatible');
  }
}

export async function dispatchTeamsR1ReviewRelease(correlationId: string, confirmationPhrase: string,
  runbookId: string, input: unknown, dependencies: TeamsReleaseDependencies = defaults) {
  z.string().uuid().parse(correlationId);
  if (runbookId !== TEAMS_R1_REVIEW_RELEASE_RUNBOOK_ID || confirmationPhrase !== `CONFIRM RUNBOOK EXECUTION: ${runbookId}`)
    throw new Error('Teams release confirmation mismatch');
  const parameters = teamsR1ReviewReleaseSchema.parse(input);
  if (hashApprovalParameters(parameters.configuration) !== parameters.authenticationConfigurationSha256)
    throw new Error('Reviewed configuration checksum mismatch');
  const cluster = JSON.parse(await dependencies.command(['get', 'namespace', 'kube-system', '-o', 'json']));
  if (cluster.metadata?.uid !== parameters.expectedClusterUid) throw new Error('Cluster identity mismatch');
  const migration = await dependencies.readArtifact('migration');
  if (sha256(migration) !== parameters.migrationSha256) throw new Error('Migration checksum mismatch');
  const backupText = await dependencies.readArtifact('backup');
  if (sha256(backupText) !== parameters.backupEvidenceSha256) throw new Error('Backup evidence checksum mismatch');
  const backup = z.object({ database: z.literal('KoreNetProd'), host: z.string(), restoreVerified: z.literal(true),
    verifiedAtUtc: z.string().datetime(), sourceSha: z.string(), evidenceId: z.string().min(1) }).strict().parse(JSON.parse(backupText));
  const age = dependencies.now().getTime() - Date.parse(backup.verifiedAtUtc);
  if (backup.host !== parameters.expectedDatabaseHost || backup.sourceSha !== parameters.sourceSha || age < 0 || age > 86400000)
    throw new Error('Backup evidence is stale or belongs to another release target');
  const originals: Deployment[] = [];
  for (const [index, name] of targets.entries()) {
    const original = await readDeployment(dependencies, name);
    const expected = index === 0 ? parameters.service : parameters.bot;
    const rollback = index === 0 ? parameters.serviceRollbackImage : parameters.botRollbackImage;
    if (original.metadata.uid !== expected.uid || original.metadata.resourceVersion !== expected.resourceVersion
      || hashApprovalParameters(original.spec.template) !== expected.templateSha256 || !healthy(original)
      || !(await servesRollbackDigest(dependencies, original, rollback)))
      throw new Error('Target snapshot, immutable rollback image or baseline health mismatch');
    originals.push(original);
  }
  const templates = originals.map((original, index) => templateFor(original, parameters, index, correlationId));
  const database = dependencies.database('migration', parameters.expectedDatabaseHost);
  let migrationCommitted = false;
  let stage = 'database-preflight';
  const applied: { index: number; template: Deployment['spec']['template'] }[] = [];
  try {
    await database.connect();
    await database.query('BEGIN READ ONLY');
    await checkDatabase(database, parameters, false);
    await database.query('ROLLBACK');
    if (!parameters.execute) return { status: 'COMPLETED', exitCode: 0, stderrTail: '',
      stdoutTail: JSON.stringify({ mode: 'DRY_RUN', correlationId, database: parameters.expectedDatabaseName,
        targets, migrationSha256: parameters.migrationSha256, migrationCommitted: false,
        deploymentVerified: false, applicationPrivilegesVerified: false, interactiveAcceptanceVerified: false, paymentSubmitted: false }) };
    for (const [index, name] of targets.entries()) {
      const current = await readDeployment(dependencies, name);
      if (current.metadata.resourceVersion !== originals[index]!.metadata.resourceVersion) throw new Error('Target changed before migration');
    }
    stage = 'migration';
    try { await database.query(migration); migrationCommitted = true; }
    catch { await database.query('ROLLBACK'); throw new Error('Migration failed or commit outcome is unknown; inspect schema before retrying'); }
    stage = 'migration-postconditions';
    await checkDatabase(database, parameters, true);
    stage = 'application-privileges';
    const application = dependencies.database('application', parameters.expectedDatabaseHost);
    try {
      await application.connect();
      await application.query('BEGIN READ ONLY');
      await checkDatabase(application, parameters, true);
      const access = (await application.query(`SELECT CAST(CASE WHEN
        HAS_PERMS_BY_NAME('teams.teams_approval','OBJECT','SELECT') = 1
        AND HAS_PERMS_BY_NAME('teams.teams_approval','OBJECT','INSERT') = 1
        AND HAS_PERMS_BY_NAME('teams.teams_approval','OBJECT','UPDATE') = 1
        AND HAS_PERMS_BY_NAME('teams.teams_approval_decision','OBJECT','SELECT') = 1
        AND HAS_PERMS_BY_NAME('teams.teams_approval_decision','OBJECT','INSERT') = 1
        AND HAS_PERMS_BY_NAME('teams.teams_approval_decision','OBJECT','UPDATE') = 1
        AND HAS_PERMS_BY_NAME('teams.teams_case','OBJECT','SELECT') = 1
        AND HAS_PERMS_BY_NAME('teams.teams_case','OBJECT','INSERT') = 1
        AND HAS_PERMS_BY_NAME('teams.teams_case','OBJECT','UPDATE') = 1
        AND HAS_PERMS_BY_NAME('teams.teams_audit_log','OBJECT','SELECT') = 1
        AND HAS_PERMS_BY_NAME('teams.teams_audit_log','OBJECT','INSERT') = 1
        AND HAS_PERMS_BY_NAME('teams.teams_audit_log','OBJECT','UPDATE') = 1
        AND HAS_PERMS_BY_NAME('teams.teams_approval_outbox','OBJECT','SELECT') = 1
        AND HAS_PERMS_BY_NAME('teams.teams_approval_outbox','OBJECT','INSERT') = 1
        AND HAS_PERMS_BY_NAME('teams.teams_approval_outbox','OBJECT','UPDATE') = 1
        AND HAS_PERMS_BY_NAME('teams.teams_card_nonce','OBJECT','SELECT') = 1
        AND HAS_PERMS_BY_NAME('teams.teams_card_nonce','OBJECT','INSERT') = 1
        AND HAS_PERMS_BY_NAME('teams.teams_card_nonce','OBJECT','UPDATE') = 1
        AND HAS_PERMS_BY_NAME('teams.teams_card_nonce','OBJECT','DELETE') = 1
        THEN 1 ELSE 0 END AS bit) AS writable`)).rows[0];
      if (access?.['writable'] !== true) throw new Error('Application role lacks required table privileges');
      await application.query('ROLLBACK');
    } finally { await application.end(); }
    for (const [index, name] of targets.entries()) {
      stage = `rollout-${name}`;
      const original = originals[index]!;
      const template = templates[index]!;
      const patch = [{ op: 'test', path: '/metadata/uid', value: original.metadata.uid },
        { op: 'test', path: '/metadata/resourceVersion', value: original.metadata.resourceVersion },
        { op: 'test', path: '/spec/template', value: original.spec.template },
        { op: 'replace', path: '/spec/template', value: template }];
      applied.push({ index, template });
      await dependencies.command(['-n', 'default', 'patch', 'deployment', name, '--type=json', '-p', JSON.stringify(patch), '-o', 'name']);
      await dependencies.command(['-n', 'default', 'rollout', 'status', `deployment/${name}`, '--timeout=300s']);
      const current = await readDeployment(dependencies, name);
      if (!healthy(current) || current.metadata.uid !== original.metadata.uid
        || hashApprovalParameters(current.spec.template) !== hashApprovalParameters(template)) throw new Error('Rollout verification failed');
    }
    return { status: 'COMPLETED', exitCode: 0, stderrTail: '', stdoutTail: JSON.stringify({
      correlationId, migrationCommitted, targets, deploymentVerified: true, interactiveAcceptanceVerified: false,
      paymentSubmitted: false, r1Activated: false }) };
  } catch (cause) {
    let rollbackFailed = false;
    for (const changed of applied.reverse()) {
      try {
        const name = targets[changed.index]!;
        const original = originals[changed.index]!;
        const current = await readDeployment(dependencies, name);
        if (current.metadata.uid !== original.metadata.uid) throw new Error('Target replaced');
        if (hashApprovalParameters(current.spec.template) === hashApprovalParameters(original.spec.template)) continue;
        if (hashApprovalParameters(current.spec.template) !== hashApprovalParameters(changed.template))
          throw new Error('Target changed concurrently; rollback refused');
        await dependencies.command(['-n', 'default', 'patch', 'deployment', name, '--type=json', '-p', JSON.stringify([
          { op: 'test', path: '/metadata/uid', value: original.metadata.uid },
          { op: 'test', path: '/metadata/resourceVersion', value: current.metadata.resourceVersion },
          { op: 'test', path: '/spec/template', value: changed.template },
          { op: 'replace', path: '/spec/template', value: original.spec.template }]), '-o', 'name']);
        await dependencies.command(['-n', 'default', 'rollout', 'status', `deployment/${name}`, '--timeout=300s']);
        const restored = await readDeployment(dependencies, name);
        if (!healthy(restored) || hashApprovalParameters(restored.spec.template) !== hashApprovalParameters(original.spec.template)) throw new Error('Rollback not verified');
      } catch { rollbackFailed = true; }
    }
    throw new Error(`Teams review release failed; stage=${stage}; migrationCommitted=${migrationCommitted}; rollbackFailed=${rollbackFailed}; schema retained; inspect correlated evidence [cause: ${cause instanceof Error ? cause.message : String(cause)}]`);
  } finally { await database.end(); }
}
