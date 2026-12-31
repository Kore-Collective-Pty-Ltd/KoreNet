import * as files from 'node:fs/promises';
import { readFileSync, existsSync } from 'node:fs';
import { resolve, join } from 'node:path';
import { rootCertificates } from 'node:tls';
import { X509Certificate } from 'node:crypto';
import { parseAllDocuments } from 'yaml';
import { withFnbWorkerLocalConnection } from './fnbWorkerLocalConnection';

jest.mock('node:fs/promises', () => ({ ...jest.requireActual('node:fs/promises'),
  readFile: jest.fn(), access: jest.fn(),
}));
const read = files.readFile as jest.Mock;
const access = files.access as jest.Mock;
const mount = '/var/run/secrets/kubernetes.io/serviceaccount';
const publicCa = rootCertificates.find(pem => {
  const certificate = new X509Certificate(pem);
  return certificate.ca && Date.parse(certificate.validFrom) < Date.now()
    && Date.parse(certificate.validTo) > Date.now();
})!;

beforeEach(() => {
  jest.clearAllMocks();
  read.mockImplementation(async (path: string) => {
    if (path === join(mount, 'namespace')) return 'korenet\n';
    if (path === join(mount, 'ca.crt')) return Buffer.from(publicCa);
    throw new Error('Unexpected file-content read');
  });
  access.mockResolvedValue(undefined);
});

test('pod-local connection references the token file without reading or exporting it', async () => {
  const env = { KUBECONFIG: '/operator/config', KUBERNETES_SERVICE_HOST: 'untrusted-override' };
  let path = '';
  await withFnbWorkerLocalConnection(env, async scoped => {
    path = scoped.KUBECONFIG!;
    expect(path).not.toBe(env.KUBECONFIG);
    const config = JSON.parse(readFileSync(path, 'utf8'));
    expect(config.users).toEqual([{ name: 'fnb-worker-local-runner',
      user: { tokenFile: join(mount, 'token') } }]);
    expect(config.clusters[0].cluster).toEqual({
      server: 'https://korenet-southafricanorth-rhcl55cp.hcp.southafricanorth.azmk8s.io:443',
      'certificate-authority-data': Buffer.from(publicCa).toString('base64'),
    });
    expect(config.contexts[0].context.namespace).toBe('korenet');
    if (process.platform !== 'win32') expect((await files.stat(path)).mode & 0o777).toBe(0o600);
  });
  expect(read.mock.calls.map(call => call[0])).toEqual([join(mount, 'namespace'), join(mount, 'ca.crt')]);
  expect(access).toHaveBeenCalledWith(join(mount, 'token'));
  expect(existsSync(path)).toBe(false);
  expect(env.KUBECONFIG).toBe('/operator/config');
});

test('temporary configuration is removed on callback failure', async () => {
  let path = '';
  await expect(withFnbWorkerLocalConnection({}, async scoped => {
    path = scoped.KUBECONFIG!;
    throw new Error('callback failed');
  })).rejects.toThrow('callback failed');
  expect(existsSync(path)).toBe(false);
});

test.each(['default', '', 'korenet-copilot'])('wrong namespace %p cannot connect', async namespace => {
  read.mockResolvedValue(namespace);
  const work = jest.fn();
  await expect(withFnbWorkerLocalConnection({}, work)).rejects.toThrow('FNB_LOCAL_SERVICEACCOUNT_CONNECTION_UNAVAILABLE');
  expect(work).not.toHaveBeenCalled();
  expect(access).not.toHaveBeenCalled();
});

test('missing token projection prevents connection without leaking filesystem detail', async () => {
  access.mockRejectedValue(new Error('private-filesystem-detail'));
  const work = jest.fn();
  await expect(withFnbWorkerLocalConnection({}, work)).rejects.toThrow('FNB_LOCAL_SERVICEACCOUNT_CONNECTION_UNAVAILABLE');
  expect(work).not.toHaveBeenCalled();
});

test('malformed CA is rejected without starting work', async () => {
  read.mockImplementation(async (path: string) => path === join(mount, 'namespace') ? 'korenet' : Buffer.from('bad-ca'));
  const work = jest.fn();
  await expect(withFnbWorkerLocalConnection({}, work)).rejects.toThrow('FNB_LOCAL_SERVICEACCOUNT_CONNECTION_UNAVAILABLE');
  expect(work).not.toHaveBeenCalled();
});

test('RBAC grants only named worker access to the dedicated service account', () => {
  const path = resolve(__dirname, '../../../deploy/k8s/mcp-runbook-executor/rbac-fnb-worker-local-runner.yaml');
  const documents = parseAllDocuments(readFileSync(path, 'utf8')).map(document => {
    expect(document.errors).toEqual([]);
    return document.toJSON();
  });
  expect(documents.map(document => document.kind)).toEqual(['ServiceAccount', 'Role', 'RoleBinding']);
  for (const document of documents) expect(document.metadata).toEqual({ name: 'fnb-worker-local-runner', namespace: 'korenet' });
  const [account, role, binding] = documents;
  expect(account.automountServiceAccountToken).toBe(false);
  expect(account.metadata.annotations).toBeUndefined();
  expect(role.rules).toEqual([{ apiGroups: ['apps'], resources: ['deployments'],
    resourceNames: ['fnb-ledger-sync-worker'], verbs: ['get', 'list', 'watch', 'patch'] }]);
  expect(binding.roleRef).toEqual({ apiGroup: 'rbac.authorization.k8s.io', kind: 'Role', name: account.metadata.name });
  expect(binding.subjects).toEqual([{ kind: 'ServiceAccount', name: account.metadata.name, namespace: 'korenet' }]);
});
