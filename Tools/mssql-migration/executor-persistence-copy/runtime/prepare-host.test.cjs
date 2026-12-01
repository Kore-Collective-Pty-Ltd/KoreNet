const { test } = require('node:test');
const assert = require('node:assert/strict');
const { prepareHost } = require('./prepare-host.cjs');
function fixture() {
  const common = { metadata: { name: 'mcp-common-config', namespace: 'korenet-copilot', resourceVersion: '1' }, data: {} };
  const names = ['EXECUTOR_TENANT_ID', 'PNR_PREFLIGHT_URL', 'KORENET_APPROVAL_NONCE_TABLE_ENDPOINT',
    'KORENET_APPROVAL_NONCE_TABLE_NAME', 'KORENET_APPROVAL_RECEIPT_KEY_ID', 'TEAMS_TEAM_ID', 'TEAMS_CHANNEL_ID',
    'SERVICEBUS_FULLY_QUALIFIED_NAMESPACE'];
  for (const name of names) common.data[name] = 'existing-binding';
  const deployment = { metadata: { name: 'mcp-runbook-executor', namespace: 'korenet-copilot', uid: 'existing', resourceVersion: '2' },
    spec: { template: { metadata: { labels: { 'azure.workload.identity/use': 'true' } }, spec: {
      serviceAccountName: 'mcp-runbook-executor-sa', containers: [{ name: 'mcp-runbook-executor', image: 'existing-image',
        env: [{ name: 'KORENET_TRUSTED_AUTHORITY_REGISTRY_JSON', valueFrom: { secretKeyRef: { name: 'existing-registry', key: 'registry-json' } } },
          { name: 'FNB_R1_ALLOW_SEND', value: 'true' }] }] } } } };
  const input = { image: `korenetsacr.azurecr.io/mcp/executor-history-copy@sha256:${'a'.repeat(64)}`,
    sourceEntraUser: 'reviewed-source-user', reviewConfigMap: 'reviewed-executor-copy-request',
    correlationId: '12345678-1234-4234-8234-123456789abc' };
  return { common, deployment, input };
}
test('prepares only a disabled catalog job using whitelisted existing bindings and no retries', () => {
  const { common, deployment, input } = fixture();
  const result = prepareHost(deployment, common, input);
  assert.equal(result.applied, false);
  assert.equal(result.status, 'PREPARED_CATALOG_ONLY_NOT_APPLIED');
  assert.equal(result.job.spec.backoffLimit, 0);
  const pod = result.job.spec.template.spec, container = pod.containers[0];
  assert.deepEqual(container.args, ['--catalog']);
  assert.equal(container.env.find(entry => entry.name === 'EXECUTOR_COPY_ENABLED').value, 'false');
  assert.equal(container.env.find(entry => entry.name === 'FNB_R1_ALLOW_SEND'), undefined);
  assert.equal(pod.serviceAccountName, 'mcp-runbook-executor-sa');
  assert.equal(container.securityContext.readOnlyRootFilesystem, true);
  assert.equal(result.reviewedArtifactExistenceVerified, false);
});
test('missing nonce binding or immutable registry image blocks preparation rather than inventing values', () => {
  const { common, deployment, input } = fixture();
  delete common.data.KORENET_APPROVAL_NONCE_TABLE_NAME;
  input.image = 'local-candidate-only';
  const result = prepareHost(deployment, common, input);
  assert.equal(result.status, 'BLOCKED_IMAGE');
  assert.deepEqual(result.missing, ['IMMUTABLE_REGISTRY_IMAGE']);
  assert.ok(result.liveExecution.missingPrerequisites.includes('KORENET_APPROVAL_NONCE_TABLE_NAME'));
  assert.equal(result.job, undefined);
});
test('does not replace a divergent service identity', () => {
  const { common, deployment, input } = fixture();
  deployment.spec.template.spec.serviceAccountName = 'different';
  assert.throws(() => prepareHost(deployment, common, input));
});
test('maps the observed common Service Bus alias by reference without copying its value', () => {
  const { common, deployment, input } = fixture();
  delete common.data.SERVICEBUS_FULLY_QUALIFIED_NAMESPACE;
  common.data.SERVICE_BUS_NAMESPACE_FQDN = 'approved.servicebus.windows.net';
  const result = prepareHost(deployment, common, input);
  assert.equal(result.status, 'PREPARED_CATALOG_ONLY_NOT_APPLIED');
  const binding = result.job.spec.template.spec.containers[0].env.find(entry => entry.name === 'SERVICEBUS_FULLY_QUALIFIED_NAMESPACE');
  assert.deepEqual(binding, { name: 'SERVICEBUS_FULLY_QUALIFIED_NAMESPACE',
    valueFrom: { configMapKeyRef: { name: 'mcp-common-config', key: 'SERVICE_BUS_NAMESPACE_FQDN' } } });
});
test('reuses the observed Graph notification config without changing its channel or leaking values', () => {
  const { common, deployment, input } = fixture();
  delete common.data.TEAMS_TEAM_ID;
  delete common.data.TEAMS_CHANNEL_ID;
  const notifications = { metadata: { name: 'mcp-graph-config', namespace: 'korenet-copilot', resourceVersion: '3' },
    data: { TEAMS_TEAM_ID: 'existing-team-value', TEAMS_CHANNEL_ID: 'existing-channel-value' } };
  const result = prepareHost(deployment, common, input, notifications);
  assert.equal(result.status, 'PREPARED_CATALOG_ONLY_NOT_APPLIED');
  const env = result.job.spec.template.spec.containers[0].env;
  assert.equal(env.find(entry => entry.name === 'TEAMS_CHANNEL_ID').valueFrom.configMapKeyRef.name, 'mcp-graph-config');
  assert.equal(JSON.stringify(result).includes('existing-channel-value'), false);
  notifications.metadata.namespace = 'another-tenant';
  assert.throws(() => prepareHost(deployment, common, input, notifications));
});
test('never exports an inline preflight token and supports missing-input inspection without a job', () => {
  const { common, deployment } = fixture();
  deployment.spec.template.spec.containers[0].env.push({ name: 'PNR_PREFLIGHT_TOKEN', value: 'do-not-export-this-value' });
  const result = prepareHost(deployment, common, { checkOnly: true, correlationId: '12345678-1234-4234-8234-123456789abc' });
  assert.equal(result.status, 'BLOCKED_IMAGE');
  assert.equal(result.job, undefined);
  assert.ok(result.liveExecution.missingPrerequisites.includes('PNR_PREFLIGHT_TOKEN_SECRET_REFERENCE'));
  assert.ok(result.liveExecution.missingPrerequisites.includes('REVIEWED_SOURCE_ENTRA_USER'));
  assert.ok(result.liveExecution.missingPrerequisites.includes('REVIEWED_ARTIFACT_CONFIGMAP_NAME'));
  assert.equal(JSON.stringify(result).includes('do-not-export-this-value'), false);
});
test('catalog job does not require a migration source identity or a fabricated review ConfigMap', () => {
  const { common, deployment, input } = fixture();
  delete input.sourceEntraUser;
  delete input.reviewConfigMap;
  const result = prepareHost(deployment, common, input);
  assert.equal(result.status, 'PREPARED_CATALOG_ONLY_NOT_APPLIED');
  assert.equal(result.liveExecution.status, 'NOT_EVALUATED');
  assert.ok(result.liveExecution.missingPrerequisites.includes('REVIEWED_SOURCE_ENTRA_USER'));
  assert.deepEqual(result.job.spec.template.spec.volumes, []);
  assert.deepEqual(result.job.spec.template.spec.containers[0].volumeMounts, []);
  assert.equal(result.job.spec.template.spec.containers[0].env.find(entry => entry.name === 'EXECUTOR_COPY_SOURCE_ENTRA_USER'), undefined);
});
test('password-only legacy source uses an explicit secret-reference mount proposal, never credential contents', () => {
  const { common, deployment, input } = fixture();
  const result = prepareHost(deployment, common, { ...input, sourceAuthMode: 'mounted-password',
    sourcePasswordSecret: 'reviewed-existing-source-password', sourcePasswordKey: 'password' });
  const proposal = result.liveExecution.sourceCredentialMountProposal;
  assert.equal(proposal.applied, false);
  assert.equal(proposal.volume.secret.items[0].path, 'password');
  assert.equal(proposal.volumeMount.readOnly, true);
  assert.equal(result.job.spec.template.spec.containers[0].env.find(entry => entry.name === 'EXECUTOR_COPY_SOURCE_AUTH').value, 'mounted-password');
  assert.equal(result.job.spec.template.spec.volumes.some(volume => volume.name === 'legacy-source-password'), false);
  const missing = prepareHost(deployment, common, { ...input, sourceAuthMode: 'mounted-password' });
  assert.ok(missing.liveExecution.missingPrerequisites.includes('REVIEWED_SOURCE_PASSWORD_SECRET_REFERENCE'));
});