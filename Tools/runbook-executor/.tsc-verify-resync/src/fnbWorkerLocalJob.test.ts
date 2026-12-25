import { prepareFnbWorkerLocalJob, FNB_LOCAL_RUNNER_IMAGE } from './fnbWorkerLocalJob';
import { hashApprovalParameters } from './approvalEnvelope';

const request = {
  correlationId: '512a93fa-cd52-4e2b-8fb5-e7ee51331c14',
  identityClientId: 'f997a33d-9c95-43c0-b3a3-7749ac52d3bb',
  receiptKeyId: `https://fixture-vault.vault.azure.net/keys/fixture-receipt/${'a'.repeat(32)}`,
  serviceBusNamespace: 'fixture-audit.servicebus.windows.net',
  pnrBaseUrl: 'https://pnr.korenet.cloud',
};

test('renders deterministic, suspended, single-attempt job with fixed execution scope', () => {
  const result = prepareFnbWorkerLocalJob(request);
  expect(result).toEqual(prepareFnbWorkerLocalJob(request));
  expect(result.jobSha256).toBe(hashApprovalParameters(result.job));
  expect(result.executionAuthorized).toBe(false);
  expect(result.context).toBe('aks-korenet-banks-southafricanorth');
  expect(result.job.metadata.namespace).toBe('korenet');
  expect(result.job.spec).toMatchObject({ suspend: true, backoffLimit: 0, completions: 1, parallelism: 1, activeDeadlineSeconds: 900 });
  const pod = result.job.spec.template.spec;
  expect(pod).toMatchObject({ serviceAccountName: 'fnb-worker-local-runner', automountServiceAccountToken: false, restartPolicy: 'Never' });
  expect(pod.containers).toHaveLength(1);
  expect(pod.containers[0]).toMatchObject({ image: FNB_LOCAL_RUNNER_IMAGE,
    command: ['node', '/app/dist/fnbWorkerLocalRunner.js'], args: [],
    securityContext: { allowPrivilegeEscalation: false, readOnlyRootFilesystem: true, capabilities: { drop: ['ALL'] } } });
  expect(result.requiredFederation.subject).toBe('system:serviceaccount:korenet:fnb-worker-local-runner');
});

test('uses distinct projected tokens and mandatory mounted approval without inline credentials', () => {
  const pod = prepareFnbWorkerLocalJob(request).job.spec.template.spec;
  expect(prepareFnbWorkerLocalJob(request).job.spec.template.metadata.labels)
    .not.toHaveProperty('azure.workload.identity/use');
  const kube = pod.volumes.find(volume => volume.name === 'kube-api')!;
  const azure = pod.volumes.find(volume => volume.name === 'azure-token')!;
  expect(kube.projected?.sources[0]).toEqual({ serviceAccountToken: { path: 'token', expirationSeconds: 3600 } });
  expect(azure.projected?.sources).toEqual([{ serviceAccountToken: { path: 'azure-identity-token',
    expirationSeconds: 3600, audience: 'api://AzureADTokenExchange' } }]);
  expect(pod.volumes.find(volume => volume.name === 'approval')?.secret).toEqual({
    secretName: `fnb-worker-${request.correlationId}-approval`, optional: false, defaultMode: 288,
    items: [{ key: 'request.json', path: 'request.json' }],
  });
  for (const name of ['KORENET_TRUSTED_AUTHORITY_REGISTRY_JSON', 'TEAMS_WEBHOOK_URL', 'PNR_PREFLIGHT_TOKEN', 'PNR_INGRESS_BEARER']) {
    const entry = pod.containers[0].env.find(value => value.name === name)!;
    expect(entry.value).toBeUndefined();
    expect(entry.valueFrom?.secretKeyRef.optional).toBe(false);
  }
  expect(pod.containers[0].env.find(entry => entry.name === 'PNR_PREFLIGHT_DISABLED')?.value).toBe('false');
});

test.each([
  { namespace: 'default' }, { image: 'unreviewed:latest' }, { command: ['sh'] },
  { execute: true }, { extraEnv: { AZURE_CLIENT_SECRET: 'not-permitted' } },
  { identityClientId: '' }, { correlationId: 'not-uuid' },
  { receiptKeyId: 'https://fixture-vault.vault.azure.net/keys/unversioned' },
  { serviceBusNamespace: 'https://fixture-audit.servicebus.windows.net' },
  { pnrBaseUrl: 'http://fixture-pnr.korenet.cloud' },
  { pnrBaseUrl: 'https://fixture-pnr.korenet.cloud.evil.invalid' },
  { pnrBaseUrl: 'https://user:password@fixture-pnr.korenet.cloud' },
  { pnrBaseUrl: 'https://fixture-pnr.korenet.cloud/?override=true' },
  { pnrBaseUrl: 'https://fixture-pnr.korenet.cloud/other-path' },
])('rejects unsupported or unsafe configuration %p', override => {
  expect(() => prepareFnbWorkerLocalJob({ ...request, ...override })).toThrow();
});
