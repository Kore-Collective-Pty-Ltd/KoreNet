import { readFileSync, existsSync } from 'node:fs';
import { rootCertificates } from 'node:tls';
import { X509Certificate } from 'node:crypto';
import { WorkloadIdentityCredential } from '@azure/identity';
import { buildFnbWorkerKubeconfig, withFnbWorkerConnection } from './fnbWorkerConnection';

jest.mock('@azure/identity', () => ({ WorkloadIdentityCredential: jest.fn() }));
const tenantId = 'c44685be-fd01-4433-a3b6-c46d3e11b82c';
const clientId = 'dce02050-1b3a-4ae8-a38c-ede7a9c3a33d';
const env = { AZURE_TENANT_ID: tenantId, AZURE_CLIENT_ID: clientId,
  AZURE_FEDERATED_TOKEN_FILE: '/var/run/secrets/azure/tokens/azure-identity-token' };
const publicCa = rootCertificates.find(pem => {
  const cert = new X509Certificate(pem);
  return cert.ca && Date.parse(cert.validFrom) < Date.now() && Date.parse(cert.validTo) > Date.now();
})!;
const source = () => ({ apiVersion: 'v1', kind: 'Config',
  clusters: [{ name: 'source', cluster: {
    server: 'https://korenet-southafricanorth-rhcl55cp.hcp.southafricanorth.azmk8s.io:443',
    'certificate-authority-data': Buffer.from(publicCa).toString('base64'),
  } }],
  users: [{ name: 'source-user', user: { exec: { command: 'kubelogin', args: ['untrusted-argument'] } } }],
  contexts: [{ name: 'source-context', context: { cluster: 'source', user: 'source-user' } }],
  'current-context': 'source-context',
});
const originalFetch = global.fetch;
beforeEach(() => {
  jest.clearAllMocks();
  (WorkloadIdentityCredential as jest.Mock).mockImplementation(() => ({
    getToken: jest.fn().mockResolvedValue({ token: 'synthetic-not-a-real-token' }),
  }));
  global.fetch = jest.fn().mockResolvedValue(new Response(JSON.stringify({ kubeconfigs: [
    { value: Buffer.from(JSON.stringify(source())).toString('base64') },
  ] })));
});
afterEach(() => { global.fetch = originalFetch; });

test('constructs only workloadidentity auth and never executes supplied arguments', () => {
  const config = buildFnbWorkerKubeconfig(source(), env.AZURE_FEDERATED_TOKEN_FILE);
  expect(config.users[0].user.exec.args).toContain('workloadidentity');
  expect(config.users[0].user.exec.args).not.toContain('untrusted-argument');
  expect(config.users[0].user.exec.interactiveMode).toBe('Never');
  expect(config['current-context']).toBe('aks-korenet-banks-southafricanorth');
  expect(JSON.stringify(config)).not.toContain('synthetic-not-a-real-token');
});
test.each(['token', 'client-key-data', 'client-certificate-data', 'password', 'auth-provider'])(
  'rejects embedded credential or alternate authentication %s', key => {
    const document = source();
    Object.assign(document.users[0].user, { [key]: 'do-not-use' });
    expect(() => buildFnbWorkerKubeconfig(document, env.AZURE_FEDERATED_TOKEN_FILE)).toThrow();
  });
test.each(['http://host', 'https://evil.test', 'https://korenet-southafricanorth-rhcl55cp.hcp.southafricanorth.azmk8s.io/other'])(
  'rejects unexpected API endpoint %s', endpoint => {
    const document = source(); document.clusters[0].cluster.server = endpoint;
    expect(() => buildFnbWorkerKubeconfig(document, env.AZURE_FEDERATED_TOKEN_FILE)).toThrow();
  });
test('rejects TLS bypass', () => {
  const document = source(); Object.assign(document.clusters[0].cluster, { 'insecure-skip-tls-verify': true });
  expect(() => buildFnbWorkerKubeconfig(document, env.AZURE_FEDERATED_TOKEN_FILE)).toThrow();
});
test('scopes kubeconfig to callback and deletes it on success', async () => {
  let temporary = '';
  expect(await withFnbWorkerConnection(env, async scoped => {
    temporary = scoped.KUBECONFIG!;
    const config = JSON.parse(readFileSync(temporary, 'utf8'));
    expect(config.users[0].user.exec.command).toBe('kubelogin');
    expect(JSON.stringify(config)).not.toContain('synthetic-not-a-real-token');
    return 'checked';
  })).toBe('checked');
  expect(existsSync(temporary)).toBe(false);
  expect(global.fetch).toHaveBeenCalledWith(expect.stringContaining('/listClusterUserCredential?'),
    expect.objectContaining({ redirect: 'error', method: 'POST' }));
  expect((global.fetch as jest.Mock).mock.calls[0][0]).not.toContain('Admin');
});
test('deletes ephemeral config when work fails', async () => {
  let temporary = '';
  await expect(withFnbWorkerConnection(env, async scoped => {
    temporary = scoped.KUBECONFIG!; throw new Error('callback failed');
  })).rejects.toThrow('callback failed');
  expect(existsSync(temporary)).toBe(false);
});
test('rejects wrong identity without requesting a token', async () => {
  await expect(withFnbWorkerConnection({ ...env, AZURE_CLIENT_ID: 'other' }, async () => null))
    .rejects.toThrow('WORKLOAD_IDENTITY_UNAVAILABLE');
  expect(WorkloadIdentityCredential).not.toHaveBeenCalled();
});
test('redacts acquisition failures and never starts rollout', async () => {
  global.fetch = jest.fn().mockRejectedValue(new Error('sensitive upstream detail'));
  const work = jest.fn();
  await expect(withFnbWorkerConnection(env, work)).rejects.toThrow('FNB_WORKER_CONNECTION_PREPARATION_FAILED');
  expect(work).not.toHaveBeenCalled();
});

test.each([401, 403, 500])('refuses management HTTP %s without fallback', async status => {
  global.fetch = jest.fn().mockResolvedValue(new Response('private-upstream-detail', { status }));
  const work = jest.fn();
  await expect(withFnbWorkerConnection(env, work)).rejects.toThrow('FNB_WORKER_CONNECTION_PREPARATION_FAILED');
  expect(work).not.toHaveBeenCalled();
  expect(global.fetch).toHaveBeenCalledTimes(1);
});

test('rejects an oversized management response before parsing or writing a config', async () => {
  global.fetch = jest.fn().mockResolvedValue(new Response('x'.repeat(1024 * 1024 + 1)));
  const work = jest.fn();
  await expect(withFnbWorkerConnection(env, work)).rejects.toThrow('FNB_WORKER_CONNECTION_PREPARATION_FAILED');
  expect(work).not.toHaveBeenCalled();
});

test('rejects certificate file paths and alternate authentication executables', () => {
  const certificateFile = source();
  Object.assign(certificateFile.clusters[0].cluster, { 'certificate-authority': '/untrusted/path' });
  expect(() => buildFnbWorkerKubeconfig(certificateFile, env.AZURE_FEDERATED_TOKEN_FILE)).toThrow();
  const executable = source();
  executable.users[0].user.exec.command = 'shell';
  expect(() => buildFnbWorkerKubeconfig(executable, env.AZURE_FEDERATED_TOKEN_FILE)).toThrow();
});
