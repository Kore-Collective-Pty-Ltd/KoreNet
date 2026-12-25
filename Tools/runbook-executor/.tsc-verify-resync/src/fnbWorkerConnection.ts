import { WorkloadIdentityCredential } from '@azure/identity';
import { mkdtemp, writeFile, chmod, rm } from 'node:fs/promises';
import { tmpdir } from 'node:os';
import { join, isAbsolute } from 'node:path';
import { X509Certificate } from 'node:crypto';
import { parse } from 'yaml';
import { z } from 'zod';

const tenantId = 'c44685be-fd01-4433-a3b6-c46d3e11b82c';
const clientId = 'dce02050-1b3a-4ae8-a38c-ede7a9c3a33d';
const context = 'aks-korenet-banks-southafricanorth';
const host = 'korenet-southafricanorth-rhcl55cp.hcp.southafricanorth.azmk8s.io';
const serverId = '6dae42f8-4368-4678-94ff-3960e28e3630';
const resource = '/subscriptions/5ebb02ce-71f3-409b-91d3-e33bd7352b03/resourceGroups/rg-korenet-banks-southafricanorth/providers/Microsoft.ContainerService/managedClusters/aks-korenet-banks-southafricanorth';
const credentialUrl = `https://management.azure.com${resource}/listClusterUserCredential?api-version=2025-01-01`;
const maximumBytes = 1024 * 1024;
const clusterSchema = z.object({
  apiVersion: z.literal('v1'), kind: z.literal('Config'),
  clusters: z.array(z.object({ name: z.string(), cluster: z.object({
    server: z.string(), 'certificate-authority-data': z.string().min(1),
  }).strict() }).strict()).length(1),
  users: z.array(z.object({ name: z.string(), user: z.object({
    exec: z.object({ command: z.literal('kubelogin') }).passthrough(),
  }).strict() }).strict()).length(1),
  contexts: z.array(z.object({ name: z.string(), context: z.object({
    cluster: z.string(), user: z.string(), namespace: z.string().optional(),
  }).strict() }).strict()).length(1),
  'current-context': z.string(),
}).passthrough();

export function buildFnbWorkerKubeconfig(document: unknown, tokenFilePath: string) {
  const source = clusterSchema.parse(document);
  const cluster = source.clusters[0];
  const selected = source.contexts[0];
  if (source['current-context'] !== selected.name || selected.context.cluster !== cluster.name
    || selected.context.user !== source.users[0].name) throw new Error('User kubeconfig references mismatch');
  const endpoint = new URL(cluster.cluster.server);
  if (endpoint.protocol !== 'https:' || endpoint.hostname !== host || (endpoint.port && endpoint.port !== '443')
    || endpoint.username || endpoint.password || endpoint.search || endpoint.hash || endpoint.pathname !== '/')
    throw new Error('User kubeconfig target mismatch');
  const encoded = cluster.cluster['certificate-authority-data'];
  if (!/^[A-Za-z0-9+/]+={0,2}$/.test(encoded)) throw new Error('Invalid cluster CA encoding');
  const certificate = new X509Certificate(Buffer.from(encoded, 'base64'));
  if (!certificate.ca || Date.parse(certificate.validFrom) > Date.now() || Date.parse(certificate.validTo) <= Date.now())
    throw new Error('Invalid cluster CA');
  if (!isAbsolute(tokenFilePath)) throw new Error('Absolute projected-token path required');
  return {
    apiVersion: 'v1', kind: 'Config',
    clusters: [{ name: context, cluster: {
      server: `https://${host}:443`, 'certificate-authority-data': encoded,
    } }],
    contexts: [{ name: context, context: { cluster: context, user: 'fnb-worker-executor', namespace: 'korenet' } }],
    'current-context': context,
    users: [{ name: 'fnb-worker-executor', user: { exec: {
      apiVersion: 'client.authentication.k8s.io/v1beta1', command: 'kubelogin',
      interactiveMode: 'Never', provideClusterInfo: false,
      args: ['get-token', '--login', 'workloadidentity', '--server-id', serverId,
        '--tenant-id', tenantId, '--client-id', clientId, '--federated-token-file', tokenFilePath],
    } } }],
  };
}

export async function withFnbWorkerConnection<T>(
  env: NodeJS.ProcessEnv, work: (connectionEnv: NodeJS.ProcessEnv) => Promise<T>,
): Promise<T> {
  if (env.AZURE_TENANT_ID !== tenantId || env.AZURE_CLIENT_ID !== clientId
    || !env.AZURE_FEDERATED_TOKEN_FILE || !isAbsolute(env.AZURE_FEDERATED_TOKEN_FILE))
    throw new Error('FNB_WORKER_WORKLOAD_IDENTITY_UNAVAILABLE');
  let directory: string | undefined;
  let connectionEnv: NodeJS.ProcessEnv;
  try {
    const credential = new WorkloadIdentityCredential({ tenantId, clientId,
      tokenFilePath: env.AZURE_FEDERATED_TOKEN_FILE });
    const token = await credential.getToken('https://management.azure.com/.default');
    if (!token?.token) throw new Error('Management token unavailable');
    const response = await fetch(credentialUrl, { method: 'POST', redirect: 'error',
      signal: AbortSignal.timeout(30000), headers: {
        authorization: `Bearer ${token.token}`, 'content-type': 'application/json',
      }, body: '{}' });
    if (!response.ok || !response.body) throw new Error('User configuration unavailable');
    const reader = response.body.getReader();
    const chunks: Uint8Array[] = [];
    let size = 0;
    try {
      while (true) {
        const chunk = await reader.read();
        if (chunk.done) break;
        size += chunk.value.byteLength;
        if (size > maximumBytes) throw new Error('User configuration response too large');
        chunks.push(chunk.value);
      }
    } finally { await reader.cancel(); reader.releaseLock(); }
    const payload = z.object({ kubeconfigs: z.array(z.object({ value: z.string().min(1) })).length(1) })
      .parse(JSON.parse(Buffer.concat(chunks).toString('utf8')));
    const encoded = payload.kubeconfigs[0].value;
    if (!/^[A-Za-z0-9+/]+={0,2}$/.test(encoded)) throw new Error('Invalid user configuration encoding');
    const config = buildFnbWorkerKubeconfig(parse(Buffer.from(encoded, 'base64').toString('utf8')),
      env.AZURE_FEDERATED_TOKEN_FILE);
    directory = await mkdtemp(join(tmpdir(), 'fnb-worker-connection-'));
    await chmod(directory, 0o700);
    const file = join(directory, 'config.json');
    await writeFile(file, JSON.stringify(config), { mode: 0o600, flag: 'wx' });
    connectionEnv = { ...env, KUBECONFIG: file };
  } catch {
    if (directory) await rm(directory, { recursive: true, force: true });
    throw new Error('FNB_WORKER_CONNECTION_PREPARATION_FAILED');
  }
  try { return await work(connectionEnv); }
  finally { await rm(directory!, { recursive: true, force: true }); }
}
