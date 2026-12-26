import { readFile, access, mkdtemp, chmod, writeFile, rm } from 'node:fs/promises';
import { join } from 'node:path';
import { tmpdir } from 'node:os';
import { X509Certificate } from 'node:crypto';

const mount = '/var/run/secrets/kubernetes.io/serviceaccount';
const context = 'aks-korenet-banks-southafricanorth';

export async function withFnbWorkerLocalConnection<T>(
  env: NodeJS.ProcessEnv, work: (connectionEnv: NodeJS.ProcessEnv) => Promise<T>,
): Promise<T> {
  let directory: string | undefined;
  let scoped: NodeJS.ProcessEnv;
  try {
    if ((await readFile(join(mount, 'namespace'), 'utf8')).trim() !== 'korenet')
      throw new Error('Unexpected pod namespace');
    await access(join(mount, 'token'));
    const ca = await readFile(join(mount, 'ca.crt'));
    const certificate = new X509Certificate(ca);
    if (!certificate.ca || Date.parse(certificate.validFrom) > Date.now()
      || Date.parse(certificate.validTo) <= Date.now()) throw new Error('Invalid pod CA');
    const config = {
      apiVersion: 'v1', kind: 'Config', 'current-context': context,
      clusters: [{ name: context, cluster: {
        server: 'https://korenet-southafricanorth-rhcl55cp.hcp.southafricanorth.azmk8s.io:443',
        'certificate-authority-data': ca.toString('base64'),
      } }],
      contexts: [{ name: context, context: { cluster: context, user: 'fnb-worker-local-runner', namespace: 'korenet' } }],
      users: [{ name: 'fnb-worker-local-runner', user: { tokenFile: join(mount, 'token') } }],
    };
    directory = await mkdtemp(join(tmpdir(), 'fnb-local-runner-'));
    await chmod(directory, 0o700);
    const path = join(directory, 'config.json');
    await writeFile(path, JSON.stringify(config), { flag: 'wx', mode: 0o600 });
    scoped = { ...env, KUBECONFIG: path };
  } catch {
    if (directory) await rm(directory, { recursive: true, force: true });
    throw new Error('FNB_LOCAL_SERVICEACCOUNT_CONNECTION_UNAVAILABLE');
  }
  try { return await work(scoped); }
  finally { await rm(directory!, { recursive: true, force: true }); }
}
