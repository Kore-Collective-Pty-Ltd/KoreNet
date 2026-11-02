import { createHash } from 'node:crypto';
import fs from 'node:fs';
import path from 'node:path';
import { Client } from './sqlFacade';
import { parse } from 'yaml';
import { parseAllDocuments } from 'yaml';
import { hashApprovalParameters } from './approvalEnvelope';
import { evaluateChangeFreeze } from './changeFreeze';
import { dispatchTeamsR1ReviewRelease, TEAMS_R1_REVIEW_RELEASE_RUNBOOK_ID as id,
  TeamsReleaseDependencies, teamsR1ReviewReleaseSchema } from './teamsR1ReviewReleaseRunbook';

const correlation = '11111111-1111-4111-8111-111111111111';
const sha = (text: string) => createHash('sha256').update(text).digest('hex');
test('prerequisite manifests are narrow and never enable release or embed credentials', () => {
  const root = path.resolve(__dirname, '../../..');
  const directory = path.join(root, 'deploy/k8s/mcp-runbook-executor');
  const patch = parse(fs.readFileSync(path.join(directory, 'teams-review-prerequisites.patch.yaml'), 'utf8'));
  const container = patch.spec.template.spec.containers[0];
  expect(container.env.find((entry: { name: string }) => entry.name === 'RUNBOOK_DISABLE_TEAMS_R1_REVIEW_RELEASE').value).toBe('true');
  expect(container.env.filter((entry: { name: string }) => entry.name !== 'RUNBOOK_DISABLE_TEAMS_R1_REVIEW_RELEASE')
    .every((entry: { value?: string; valueFrom: { secretKeyRef: { optional: boolean } } }) =>
      entry.value === undefined && entry.valueFrom.secretKeyRef.optional === false)).toBe(true);
  expect(container.volumeMounts[0]).toMatchObject({ mountPath: '/mnt/teams-review-release', readOnly: true });
  const resources = parseAllDocuments(fs.readFileSync(path.join(directory, 'rbac-teams-r1-review-release.yaml'), 'utf8'))
    .map(document => document.toJSON());
  expect(resources.find(resource => resource.kind === 'Role').rules).toEqual([
    { apiGroups: ['apps'], resources: ['deployments'], resourceNames: ['teams-integration', 'korenet-korenet-msteams'], verbs: ['get', 'list', 'watch', 'patch'] },
    { apiGroups: [''], resources: ['pods'], verbs: ['get', 'list'] },
  ]);
  expect(resources.find(resource => resource.kind === 'ClusterRole').rules).toEqual([
    { apiGroups: [''], resources: ['namespaces'], resourceNames: ['kube-system'], verbs: ['get'] },
  ]);
  for (const binding of resources.filter(resource => resource.kind.endsWith('Binding')))
    expect(binding.subjects).toEqual([{ kind: 'ServiceAccount', name: 'mcp-runbook-executor-sa', namespace: 'korenet-copilot' }]);
});

test('release is source-registered disabled by default and its artifacts are packaged', () => {
  const root = path.resolve(__dirname, '../../..');
  const index = fs.readFileSync(path.join(__dirname, 'index.ts'), 'utf8');
  expect(index).toContain("parseBooleanEnv('RUNBOOK_DISABLE_TEAMS_R1_REVIEW_RELEASE', true)");
  expect(index).toContain('runbookId: TEAMS_R1_REVIEW_RELEASE_RUNBOOK_ID');
  expect(index).toContain('runbookId === TEAMS_R1_REVIEW_RELEASE_RUNBOOK_ID');
  expect(index).toContain('await dispatchTeamsR1ReviewRelease(corrId, confirmationPhrase, runbookId, parameters)');
  expect(evaluateChangeFreeze(id, 'true').allowed).toBe(false);
  const spec = parse(fs.readFileSync(path.join(root, `config/runbooks/${id}.yaml`), 'utf8'));
  expect(spec.disabledForExecution).toBe(true);
  expect(spec.registrationStatus).toBe('SOURCE_REGISTERED');
  expect([...spec.requiredExecutionParameters, ...spec.optionalParameters].sort())
    .toEqual(Object.keys(teamsR1ReviewReleaseSchema.shape).sort());
  const docker = fs.readFileSync(path.join(root, 'Tools/runbook-executor/Dockerfile'), 'utf8');
  const staging = fs.readFileSync(path.join(root, 'Scripts/deploy/stage-runbook-executor-context.ps1'), 'utf8');
  for (const artifact of [`config/runbooks/${id}.yaml`, 'Fabric.Data/Migrations/20260914_TeamsApprovalDurability.sql']) {
    expect(docker).toContain(`COPY ${artifact}`);
    expect(staging).toContain(`Copy-RepoPath "${artifact}"`);
    expect(fs.existsSync(path.join(root, artifact))).toBe(true);
  }
});

function fixture() {
  const serviceImage = `korenetsacr.azurecr.io/korenet/teams-integration@sha256:${'a'.repeat(64)}`;
  const botImage = `korenetsacr.azurecr.io/korenet-msteams@sha256:${'b'.repeat(64)}`;
  const deployments = [serviceImage, botImage].map((image, index) => ({ metadata: { uid: correlation, resourceVersion: '1', generation: 1 },
    spec: { replicas: 1, selector: { matchLabels: { app: index === 0 ? 'service' : 'bot' } },
      template: { metadata: {}, spec: { containers: [{ name: 'host', image }] } } },
    status: { observedGeneration: 1, updatedReplicas: 1, readyReplicas: 1, availableReplicas: 1 } }));
  const podImages = [serviceImage, botImage];
  const podCounts = [1, 1];
  const config = { tenantId: 'c44685be-fd01-4433-a3b6-c46d3e11b82c', audience: 'api://review', scope: 'access_as_user',
    oauthConnectionName: 'review', bridgeEndpoint: 'https://review.korenet.cloud/api/teams/approval-bridge/invoke',
    database: { name: 'review-db', key: 'connection' }, cardSigningKey: { name: 'review-card', key: 'key' },
    notificationWebhook: { name: 'review-webhook', key: 'url' }, serviceBusNamespace: 'test.servicebus.windows.net' };
  const migration = 'BEGIN; SELECT 1; COMMIT;';
  const backup = JSON.stringify({ database: 'KoreNetProd', host: 'test.database.windows.net',
    restoreVerified: true, verifiedAtUtc: '2026-09-14T00:00:00Z', sourceSha: 'c'.repeat(40), evidenceId: 'reviewed-test' });
  const parameters = { sourceSha: 'c'.repeat(40), expectedClusterUid: correlation,
    service: { uid: correlation, resourceVersion: '1', templateSha256: hashApprovalParameters(deployments[0]!.spec.template) },
    bot: { uid: correlation, resourceVersion: '1', templateSha256: hashApprovalParameters(deployments[1]!.spec.template) },
    serviceImage, botImage, serviceRollbackImage: serviceImage, botRollbackImage: botImage,
    expectedDatabaseHost: 'test.database.windows.net', expectedDatabaseName: 'KoreNetProd',
    migrationSha256: sha(migration), backupEvidenceSha256: sha(backup), authenticationConfigurationSha256: hashApprovalParameters(config),
    configuration: config, execute: false,
    executionIntentObject: { runbookId: id, requestedAction: 'RELEASE_TEAMS_R1_REVIEW', financialExecution: false } };
  const query = jest.fn(async (sql: string) => {
    if (sql.includes('DB_NAME()')) return { rows: [{ database: 'KoreNetProd', tls: true }] };
    if (sql.includes('OBJECT_ID')) return { rows: [{ approvals: true, cases: true, decisions: true, audit: true, outbox: true, nonces: true }] };
    if (sql.includes('AS duplicates')) return { rows: [{ duplicates: false }] };
    if (sql.includes('AS writable')) return { rows: [{ writable: true }] };
    if (sql.includes('sys.indexes')) return { rows: [
      { name: 'UX_teams_case_correlation_id', table_name: 'teams_case', keys: 'correlation_id', predicate: '([correlation_id] IS NOT NULL)' },
      { name: 'UX_teams_approval_action_hash', table_name: 'teams_approval', keys: 'action_hash', predicate: null },
      { name: 'UX_teams_approval_decision_actor_normalized', table_name: 'teams_approval_decision', keys: 'approval_id,actor_aad_id_norm', predicate: null },
      { name: 'UX_teams_approval_decision_group_normalized', table_name: 'teams_approval_decision', keys: 'approval_id,actor_group_norm', predicate: null },
    ] };
    return { rows: [] };
  });
  const command = jest.fn(async (args: string[]) => {
    if (args.includes('kube-system')) return JSON.stringify({ metadata: { uid: correlation } });
    if (args.includes('pods')) {
      const index = args[args.indexOf('-l') + 1]!.includes('service') ? 0 : 1;
      return JSON.stringify({ items: Array.from({ length: podCounts[index]! },
        () => ({ status: { containerStatuses: [{ imageID: podImages[index] }] } })) });
    }
    const index = args.includes('teams-integration') ? 0 : 1;
    if (args.includes('patch')) {
      const patch = JSON.parse(args[args.indexOf('-p') + 1]!);
      for (const operation of patch.filter((entry: { op: string }) => entry.op === 'test')) {
        const actual = operation.path.split('/').slice(1).reduce((value: unknown, key: string) =>
          (value as Record<string, unknown>)[key], deployments[index]);
        if (JSON.stringify(actual) !== JSON.stringify(operation.value)) throw new Error('JSON Patch comparison failed');
      }
      deployments[index]!.spec.template = patch[patch.length - 1].value;
      return 'deployment/host';
    }
    if (args.includes('rollout')) return 'success';
    return JSON.stringify(deployments[index]);
  });
  const dependencies: TeamsReleaseDependencies = { command, readArtifact: async kind => kind === 'migration' ? migration : backup,
    database: () => ({ connect: async () => undefined, query, end: async () => undefined }), now: () => new Date('2026-09-14T01:00:00Z') };
  return { parameters, dependencies, command, query, migration, deployments, podImages, podCounts };
}
test('dry run changes neither database schema nor deployments', async () => {
  const context = fixture();
  const result = await dispatchTeamsR1ReviewRelease(correlation, `CONFIRM RUNBOOK EXECUTION: ${id}`, id, context.parameters, context.dependencies);
  expect(result.status).toBe('COMPLETED');
  expect(context.command.mock.calls.every(([args]) => !args.includes('patch'))).toBe(true);
  expect(context.query.mock.calls.every(([sql]) => sql !== context.migration)).toBe(true);
  expect(JSON.parse(result.stdoutTail)).toMatchObject({ deploymentVerified: false, applicationPrivilegesVerified: false });
});
test.each(['migrationSha256', 'backupEvidenceSha256', 'authenticationConfigurationSha256'] as const)('rejects altered %s before writes', async field => {
  const context = fixture(); context.parameters[field] = '0'.repeat(64);
  await expect(dispatchTeamsR1ReviewRelease(correlation, `CONFIRM RUNBOOK EXECUTION: ${id}`, id, context.parameters, context.dependencies)).rejects.toThrow();
  expect(context.command.mock.calls.every(([args]) => !args.includes('patch'))).toBe(true);
});
test('live path migrates then rolls only the fixed two targets', async () => {
  const context = fixture(); context.parameters.execute = true;
  const result = await dispatchTeamsR1ReviewRelease(correlation, `CONFIRM RUNBOOK EXECUTION: ${id}`, id, context.parameters, context.dependencies);
  expect(context.query.mock.calls.some(([sql]) => sql === context.migration)).toBe(true);
  expect(context.command.mock.calls.filter(([args]) => args.includes('patch'))).toHaveLength(2);
  expect(JSON.parse(result.stdoutTail)).toMatchObject({ paymentSubmitted: false, r1Activated: false, interactiveAcceptanceVerified: false });
});
test('failed rollout restores changed templates and retains schema', async () => {
  const context = fixture(); context.parameters.execute = true;
  const original = structuredClone(context.deployments);
  const execute = context.dependencies.command;
  let fail = true;
  context.dependencies.command = async args => {
    if (fail && args.includes('rollout')) { fail = false; throw new Error('test failure'); }
    return execute(args);
  };
  await expect(dispatchTeamsR1ReviewRelease(correlation, `CONFIRM RUNBOOK EXECUTION: ${id}`, id, context.parameters, context.dependencies)).rejects.toThrow('rollbackFailed=false');
  expect(context.deployments).toEqual(original);
  expect(context.query.mock.calls.every(([sql]) => !sql.includes('DROP'))).toBe(true);
});

test('ambiguous patch result is reconciled and restored rather than blindly retried', async () => {
  const context = fixture(); context.parameters.execute = true;
  const original = structuredClone(context.deployments);
  const execute = context.dependencies.command;
  let fail = true;
  context.dependencies.command = async args => {
    const result = await execute(args);
    if (fail && args.includes('patch')) { fail = false; throw new Error('response lost'); }
    return result;
  };
  await expect(dispatchTeamsR1ReviewRelease(correlation, `CONFIRM RUNBOOK EXECUTION: ${id}`, id, context.parameters, context.dependencies)).rejects.toThrow('rollbackFailed=false');
  expect(context.deployments).toEqual(original);
});

test('stale resource version prevents migration', async () => {
  const context = fixture(); context.parameters.execute = true; context.parameters.bot.resourceVersion = 'stale';
  await expect(dispatchTeamsR1ReviewRelease(correlation, `CONFIRM RUNBOOK EXECUTION: ${id}`, id, context.parameters, context.dependencies)).rejects.toThrow('snapshot');
  expect(context.query).not.toHaveBeenCalled();
});

test('wrong database refuses the migration and all patches', async () => {
  const context = fixture(); context.parameters.execute = true;
  context.query.mockImplementation(async () => ({ rows: [{ database: 'other', tls: true }] }));
  await expect(dispatchTeamsR1ReviewRelease(correlation, `CONFIRM RUNBOOK EXECUTION: ${id}`, id, context.parameters, context.dependencies)).rejects.toThrow('release failed');
  expect(context.query.mock.calls.every(([sql]) => sql !== context.migration)).toBe(true);
  expect(context.command.mock.calls.every(([args]) => !args.includes('patch'))).toBe(true);
});

test('an unconfirmed invocation has no external side effects', async () => {
  const context = fixture();
  await expect(dispatchTeamsR1ReviewRelease(correlation, 'yes', id, context.parameters, context.dependencies)).rejects.toThrow('confirmation');
  expect(context.command).not.toHaveBeenCalled();
  expect(context.query).not.toHaveBeenCalled();
});

test.each(['index', 'privilege'])('refuses rollout when application %s postcondition fails', async failure => {
  const context = fixture(); context.parameters.execute = true;
  const query = context.query.getMockImplementation()!;
  context.query.mockImplementation(async sql => {
    if (failure === 'index' && sql.includes('sys.indexes')) return { rows: [] };
    if (failure === 'privilege' && sql.includes('AS writable')) return { rows: [{ writable: false }] };
    return query(sql);
  });
  await expect(dispatchTeamsR1ReviewRelease(correlation, `CONFIRM RUNBOOK EXECUTION: ${id}`, id, context.parameters, context.dependencies))
    .rejects.toThrow('migrationCommitted=true');
  expect(context.command.mock.calls.every(([args]) => !args.includes('patch'))).toBe(true);
});

test('rollback preserves a concurrently changed template', async () => {
  const context = fixture(); context.parameters.execute = true;
  const execute = context.dependencies.command;
  context.dependencies.command = async args => {
    if (args.includes('rollout')) {
      context.deployments[0]!.spec.template.spec.containers[0]!.image = 'concurrent-operator-image';
      throw new Error('Concurrent update');
    }
    return execute(args);
  };
  await expect(dispatchTeamsR1ReviewRelease(correlation, `CONFIRM RUNBOOK EXECUTION: ${id}`, id, context.parameters, context.dependencies))
    .rejects.toThrow('rollbackFailed=true');
  expect(context.deployments[0]!.spec.template.spec.containers[0]!.image).toBe('concurrent-operator-image');
  expect(context.command.mock.calls.filter(([args]) => args.includes('patch'))).toHaveLength(1);
});

function tagBaseline(context: ReturnType<typeof fixture>) {
  context.parameters.execute = true;
  context.deployments[0]!.spec.template.spec.containers[0]!.image = 'korenetsacr.azurecr.io/korenet/teams-integration:7.7.7';
  context.parameters.service.templateSha256 = hashApprovalParameters(context.deployments[0]!.spec.template);
}

test('tag-pinned baseline is accepted when every running pod serves the approved digest', async () => {
  const context = fixture();
  tagBaseline(context);
  const result = await dispatchTeamsR1ReviewRelease(correlation, `CONFIRM RUNBOOK EXECUTION: ${id}`, id,
    context.parameters, context.dependencies);
  expect(JSON.parse(result.stdoutTail)).toMatchObject({ deploymentVerified: true });
  expect(context.command.mock.calls.filter(([args]) => args.includes('patch'))).toHaveLength(2);
});

test.each([
  ['a different served digest', (context: ReturnType<typeof fixture>) => {
    context.podImages[0] = `korenetsacr.azurecr.io/korenet/teams-integration@sha256:${'f'.repeat(64)}`;
  }],
  ['fewer reporting pods than replicas', (context: ReturnType<typeof fixture>) => {
    context.deployments[0]!.spec.replicas = 2;
    context.deployments[0]!.status.updatedReplicas = 2;
    context.deployments[0]!.status.readyReplicas = 2;
    context.deployments[0]!.status.availableReplicas = 2;
  }],
])('tag-pinned baseline with %s blocks the release before any write', async (_label, mutate) => {
  const context = fixture();
  tagBaseline(context);
  mutate(context);
  await expect(dispatchTeamsR1ReviewRelease(correlation, `CONFIRM RUNBOOK EXECUTION: ${id}`, id,
    context.parameters, context.dependencies)).rejects.toThrow('snapshot');
  expect(context.query).not.toHaveBeenCalled();
  expect(context.command.mock.calls.every(([args]) => !args.includes('patch'))).toBe(true);
});

const sqlServerTest = process.env['TEAMS_RELEASE_TEST_PORT'] ? test : test.skip;
sqlServerTest('real SQL Server migration and index definitions pass; wrong same-name index blocks rollout', async () => {
  const port = Number(process.env['TEAMS_RELEASE_TEST_PORT']);
  expect(Number.isInteger(port) && port > 0 && port <= 65535).toBe(true);
  const config = { host: '127.0.0.1', port, user: 'sa', password: process.env['TEAMS_RELEASE_TEST_PASSWORD'] ?? '',
    database: 'teams_approval_test', ssl: false, connectionTimeoutMillis: 5000 };
  const setup = new Client(config);
  await setup.connect();
  try {
    const root = path.resolve(__dirname, '../../..');
    const schema = fs.readFileSync(path.join(root, 'Fabric.Data/Migrations/20260115_AddTeamsIntegrationSchema.sql'), 'utf8');
    for (const batch of schema.split(/^\s*GO\s*$/im).filter(sql => sql.trim())) await setup.query(batch);
    const migration = fs.readFileSync(path.join(root, 'Fabric.Data/Migrations/20260914_TeamsApprovalDurability.sql'), 'utf8');
    const context = fixture();
    context.parameters.execute = true;
    context.parameters.migrationSha256 = sha(migration);
    const readArtifact = context.dependencies.readArtifact;
    context.dependencies.readArtifact = async kind => kind === 'migration' ? migration : readArtifact(kind);
    context.dependencies.database = () => {
      const client = new Client(config);
      return { connect: () => client.connect(), end: () => client.end(),
        query: async (sql, values) => sql.includes('DB_NAME()')
          ? { rows: [{ database: 'KoreNetProd', tls: true }] } : client.query(sql, values) };
    };
    await expect(dispatchTeamsR1ReviewRelease(correlation, `CONFIRM RUNBOOK EXECUTION: ${id}`, id,
      context.parameters, context.dependencies)).resolves.toMatchObject({ status: 'COMPLETED' });
    await setup.query('DROP INDEX UX_teams_approval_action_hash ON teams.teams_approval');
    await setup.query('CREATE UNIQUE INDEX UX_teams_approval_action_hash ON teams.teams_approval(id)');
    const wrongIndex = fixture();
    wrongIndex.parameters.execute = true;
    wrongIndex.parameters.migrationSha256 = sha(migration);
    wrongIndex.dependencies.database = context.dependencies.database;
    wrongIndex.dependencies.readArtifact = context.dependencies.readArtifact;
    await expect(dispatchTeamsR1ReviewRelease(correlation, `CONFIRM RUNBOOK EXECUTION: ${id}`, id,
      wrongIndex.parameters, wrongIndex.dependencies)).rejects.toThrow('migrationCommitted=true');
    expect(wrongIndex.command.mock.calls.every(([args]) => !args.includes('patch'))).toBe(true);
  } finally {
    try {
      await setup.query('DROP INDEX IF EXISTS UX_teams_approval_action_hash ON teams.teams_approval');
      await setup.query('CREATE UNIQUE INDEX UX_teams_approval_action_hash ON teams.teams_approval(action_hash)');
    } finally { await setup.end(); }
  }
}, 30000);
