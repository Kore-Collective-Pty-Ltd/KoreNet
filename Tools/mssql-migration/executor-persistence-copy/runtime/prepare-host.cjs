const { execFileSync } = require('node:child_process');
const { randomUUID } = require('node:crypto');

const inheritedNames = ['EXECUTOR_TENANT_ID', 'PNR_PREFLIGHT_URL', 'PNR_PREFLIGHT_TOKEN',
  'KORENET_APPROVAL_NONCE_TABLE_ENDPOINT', 'KORENET_APPROVAL_NONCE_TABLE_NAME',
  'KORENET_APPROVAL_RECEIPT_KEY_ID', 'KORENET_TRUSTED_AUTHORITY_REGISTRY_JSON',
  'TEAMS_TEAM_ID', 'TEAMS_CHANNEL_ID', 'SERVICEBUS_FULLY_QUALIFIED_NAMESPACE'];

function prepareHost(deployment, common, input, notifications) {
  if (deployment?.metadata?.name !== 'mcp-runbook-executor' || deployment.metadata.namespace !== 'korenet-copilot'
    || !deployment.metadata.uid || !deployment.metadata.resourceVersion
    || deployment.spec?.template?.spec?.serviceAccountName !== 'mcp-runbook-executor-sa'
    || deployment.spec.template.metadata?.labels?.['azure.workload.identity/use'] !== 'true')
    throw new Error('EXECUTOR_BASELINE_OR_EXISTING_IDENTITY_INVALID');
  if (common?.metadata?.name !== 'mcp-common-config' || common.metadata.namespace !== 'korenet-copilot')
    throw new Error('COMMON_CONFIG_IDENTITY_INVALID');
  if (notifications && (notifications.metadata?.name !== 'mcp-graph-config'
    || notifications.metadata.namespace !== 'korenet-copilot')) throw new Error('NOTIFICATION_CONFIG_IDENTITY_INVALID');
  if (!/^[a-f0-9-]{36}$/.test(input.correlationId))
    throw new Error('HOST_PREPARATION_INPUT_REQUIRED');
  const source = deployment.spec.template.spec.containers.find(container => container.name === 'mcp-runbook-executor');
  if (!source) throw new Error('EXECUTOR_CONTAINER_MISSING');
  const env = [], missing = [];
  const sourceAuthMode = input.sourceAuthMode ?? 'entra';
  if (!['entra', 'mounted-password'].includes(sourceAuthMode)) throw new Error('SOURCE_AUTH_MODE_INVALID');
  const sourceUser = input.sourceUser ?? input.sourceEntraUser;
  for (const name of inheritedNames) {
    const binding = (source.env ?? []).find(entry => entry.name === name);
    const commonKey = [name, ...(name === 'SERVICEBUS_FULLY_QUALIFIED_NAMESPACE' ? ['SERVICE_BUS_NAMESPACE_FQDN'] : [])]
      .find(key => typeof common.data?.[key] === 'string' && common.data[key]);
    if (['PNR_PREFLIGHT_TOKEN', 'KORENET_TRUSTED_AUTHORITY_REGISTRY_JSON'].includes(name)) {
      if (binding?.valueFrom?.secretKeyRef) env.push(JSON.parse(JSON.stringify(binding)));
      else if (binding || name === 'KORENET_TRUSTED_AUTHORITY_REGISTRY_JSON') missing.push(`${name}_SECRET_REFERENCE`);
      continue;
    }
    if (binding && (binding.value || binding.valueFrom)) env.push(JSON.parse(JSON.stringify(binding)));
    else if (commonKey)
      env.push({ name, valueFrom: { configMapKeyRef: { name: 'mcp-common-config', key: commonKey } } });
    else if (['TEAMS_TEAM_ID', 'TEAMS_CHANNEL_ID'].includes(name) && notifications?.data?.[name])
      env.push({ name, valueFrom: { configMapKeyRef: { name: 'mcp-graph-config', key: name } } });
    else if (name !== 'PNR_PREFLIGHT_TOKEN') missing.push(name);
  }
  if (!/^korenetsacr\.azurecr\.io\/mcp\/executor-history-copy@sha256:[a-f0-9]{64}$/.test(input.image)) missing.push('IMMUTABLE_REGISTRY_IMAGE');
  const sourceUserMissing = typeof sourceUser !== 'string' || !sourceUser.trim();
  if (sourceUserMissing) missing.push(sourceAuthMode === 'entra' ? 'REVIEWED_SOURCE_ENTRA_USER' : 'REVIEWED_SOURCE_USER');
  const validSecretName = typeof input.sourcePasswordSecret === 'string' && input.sourcePasswordSecret.length <= 253
    && input.sourcePasswordSecret.split('.').every(label => /^[a-z0-9](?:[-a-z0-9]{0,61}[a-z0-9])?$/.test(label));
  const validSecretKey = typeof input.sourcePasswordKey === 'string' && /^[A-Za-z0-9_.-]{1,253}$/.test(input.sourcePasswordKey);
  if (sourceAuthMode === 'mounted-password' && (!validSecretName || !validSecretKey)) missing.push('REVIEWED_SOURCE_PASSWORD_SECRET_REFERENCE');
  if (typeof input.reviewConfigMap !== 'string' || input.reviewConfigMap.length > 253
    || !input.reviewConfigMap.split('.').every(label => /^[a-z0-9](?:[-a-z0-9]{0,61}[a-z0-9])?$/.test(label)))
    missing.push('REVIEWED_ARTIFACT_CONFIGMAP_NAME');
  const baseline = { uid: deployment.metadata.uid, resourceVersion: deployment.metadata.resourceVersion,
    image: source.image, commonConfigResourceVersion: common.metadata.resourceVersion,
    notificationConfigResourceVersion: notifications?.metadata?.resourceVersion };
  const startupMissing = missing.filter(name => name === 'IMMUTABLE_REGISTRY_IMAGE');
  const liveExecution = { status: 'NOT_EVALUATED', missingPrerequisites: missing.filter(name => name !== 'IMMUTABLE_REGISTRY_IMAGE'),
    sourceAuthMode, reviewedArtifactExistenceVerified: false, signedApprovalVerified: false };
  if (sourceAuthMode === 'mounted-password' && validSecretName && validSecretKey)
    liveExecution.sourceCredentialMountProposal = { applied: false,
      volume: { name: 'legacy-source-password', secret: { secretName: input.sourcePasswordSecret, defaultMode: 288,
        items: [{ key: input.sourcePasswordKey, path: 'password' }] } },
      volumeMount: { name: 'legacy-source-password', mountPath: '/mnt/executor-copy-source', readOnly: true } };
  if (startupMissing.length || input.checkOnly) return { status: startupMissing.length ? 'BLOCKED_IMAGE' : 'CATALOG_STARTUP_READY',
    missing: startupMissing, liveExecution, baseline, applied: false };
  env.push({ name: 'EXECUTOR_COPY_ENABLED', value: 'false' }, { name: 'PNR_PREFLIGHT_DISABLED', value: 'false' });
  env.push({ name: 'EXECUTOR_COPY_SOURCE_AUTH', value: sourceAuthMode });
  if (!sourceUserMissing) env.push({ name: 'EXECUTOR_COPY_SOURCE_USER', value: sourceUser });
  const mountReview = !missing.includes('REVIEWED_ARTIFACT_CONFIGMAP_NAME');
  if (mountReview) env.push({ name: 'EXECUTOR_COPY_REVIEW_ROOT', value: '/review' });
  return { status: 'PREPARED_CATALOG_ONLY_NOT_APPLIED', baseline, applied: false,
    liveExecution,
    deploymentRequiresSeparateGovernedApproval: true, reviewedArtifactExistenceVerified: false,
    job: { apiVersion: 'batch/v1', kind: 'Job', metadata: { name: `executor-copy-check-${input.correlationId.slice(0, 8)}`,
      namespace: 'korenet-copilot', annotations: { 'korenet.cloud/correlation-id': input.correlationId,
        'korenet.cloud/source-executor-uid': baseline.uid } },
    spec: { backoffLimit: 0, activeDeadlineSeconds: 420, ttlSecondsAfterFinished: 86400,
      template: { metadata: { labels: { 'azure.workload.identity/use': 'true', app: 'executor-history-copy' } },
        spec: { serviceAccountName: 'mcp-runbook-executor-sa', automountServiceAccountToken: false, restartPolicy: 'Never',
          securityContext: { runAsNonRoot: true, runAsUser: 1000, runAsGroup: 1000, fsGroup: 1000,
            seccompProfile: { type: 'RuntimeDefault' } },
          containers: [{ name: 'executor-history-copy', image: input.image, imagePullPolicy: 'IfNotPresent', args: ['--catalog'], env,
            securityContext: { allowPrivilegeEscalation: false, readOnlyRootFilesystem: true, capabilities: { drop: ['ALL'] } },
            resources: { requests: { cpu: '100m', memory: '256Mi' }, limits: { cpu: '1', memory: '1Gi' } },
            volumeMounts: mountReview ? [{ name: 'review', mountPath: '/review', readOnly: true }] : [] }],
          volumes: mountReview ? [{ name: 'review', configMap: { name: input.reviewConfigMap, optional: false } }] : [] } } } } };
}

module.exports = { prepareHost };
if (require.main === module) {
  try {
    const args = process.argv.slice(2);
    const passwordMode = args[0] === '--mounted-password';
    const [image, sourceUser, reviewConfigMap, sourcePasswordSecret, sourcePasswordKey] = passwordMode ? args.slice(1) : args;
    const read = args => JSON.parse(execFileSync('kubectl', ['--context', 'akskoreneet', '-n', 'korenet-copilot', ...args, '-o', 'json'],
      { encoding: 'utf8', timeout: 20000, stdio: ['ignore', 'pipe', 'pipe'] }));
    const result = prepareHost(read(['get', 'deployment', 'mcp-runbook-executor']), read(['get', 'configmap', 'mcp-common-config']),
      { image: args[0] === '--check' ? undefined : image, sourceUser, reviewConfigMap,
        sourceAuthMode: passwordMode ? 'mounted-password' : 'entra', sourcePasswordSecret, sourcePasswordKey,
        checkOnly: args.length === 1 && args[0] === '--check', correlationId: randomUUID() },
      read(['get', 'configmap', 'mcp-graph-config']));
    process.stdout.write(`${JSON.stringify(result, null, 2)}\n`);
    if (result.status === 'BLOCKED_IMAGE') process.exitCode = 2;
  } catch {
    process.stderr.write(`${JSON.stringify({ status: 'HOST_PREPARATION_BLOCKED', applied: false,
      code: 'INVALID_INPUT_OR_BASELINE_UNAVAILABLE' })}\n`);
    process.exitCode = 1;
  }
}