import fs from 'fs';
import https from 'https';

export interface KubernetesDeploymentRecord {
  service: string;
  name: string;
  namespace: string;
  image?: string;
  generation?: number;
  observedGeneration?: number;
  totalReplicas?: number;
  terminating: boolean;
  desiredReplicas: number;
  readyReplicas: number;
  updatedReplicas: number;
  availableReplicas: number;
}

type KubernetesContainer = { image?: string };
type KubernetesDeploymentItem = {
  metadata?: { name?: string; namespace?: string; generation?: number; deletionTimestamp?: string };
  spec?: { replicas?: number; template?: { spec?: { containers?: KubernetesContainer[] } } };
  status?: { observedGeneration?: number; replicas?: number; readyReplicas?: number; updatedReplicas?: number; availableReplicas?: number };
};
type KubernetesDeploymentList = { items?: KubernetesDeploymentItem[] };

export function deploymentRecordFromKubernetes(item: KubernetesDeploymentItem): KubernetesDeploymentRecord {
  const name = item.metadata?.name ?? '';
  const namespace = item.metadata?.namespace ?? '';
  const containers = item.spec?.template?.spec?.containers ?? [];
  const images = containers.map((c) => c.image).filter((v): v is string => Boolean(v));
  return {
    service: name,
    name,
    namespace,
    image: images.length === 1 ? images[0] : images.length > 1 ? images.join(',') : undefined,
    generation: item.metadata?.generation,
    observedGeneration: item.status?.observedGeneration,
    totalReplicas: item.status?.replicas,
    terminating: Boolean(item.metadata?.deletionTimestamp),
    desiredReplicas: item.spec?.replicas ?? 0,
    readyReplicas: item.status?.readyReplicas ?? 0,
    updatedReplicas: item.status?.updatedReplicas ?? 0,
    availableReplicas: item.status?.availableReplicas ?? 0,
  };
}

export function deploymentRecordsFromKubernetesList(body: unknown): KubernetesDeploymentRecord[] {
  if (body === null || typeof body !== 'object') {
    throw new Error('K8S_DEPLOYMENTS_MALFORMED_RESPONSE: response was not an object');
  }
  const items = (body as KubernetesDeploymentList).items;
  if (!Array.isArray(items)) {
    throw new Error('K8S_DEPLOYMENTS_MALFORMED_RESPONSE: missing items array');
  }
  return items.map(deploymentRecordFromKubernetes);
}

function readServiceAccountToken(): string {
  const tokenPath = process.env['KUBERNETES_SERVICE_ACCOUNT_TOKEN_PATH'] ??
    '/var/run/secrets/kubernetes.io/serviceaccount/token';
  try {
    const token = fs.readFileSync(tokenPath, 'utf8').trim();
    if (!token) throw new Error('empty token');
    return token;
  } catch (err) {
    const msg = err instanceof Error ? err.message : String(err);
    throw new Error(`Kubernetes service-account token unavailable (fail-closed): ${msg}`);
  }
}

function readServiceAccountCa(): string | undefined {
  const caPath = process.env['KUBERNETES_SERVICE_ACCOUNT_CA_PATH'] ??
    '/var/run/secrets/kubernetes.io/serviceaccount/ca.crt';
  try {
    return fs.readFileSync(caPath, 'utf8');
  } catch {
    return undefined;
  }
}

export async function listKubernetesDeployments(correlationId: string): Promise<KubernetesDeploymentRecord[]> {
  const host = process.env['KUBERNETES_SERVICE_HOST'];
  if (!host) {
    throw new Error('KUBERNETES_SERVICE_HOST is unset; in-cluster Kubernetes status source unavailable (fail-closed)');
  }
  const port = Number(process.env['KUBERNETES_SERVICE_PORT'] ?? '443');
  if (!Number.isInteger(port) || port <= 0 || port > 65535) {
    throw new Error('KUBERNETES_SERVICE_PORT is invalid (fail-closed)');
  }
  const token = readServiceAccountToken();
  const ca = readServiceAccountCa();

  const body = await new Promise<string>((resolve, reject) => {
    const req = https.request(
      {
        host,
        port,
        path: '/apis/apps/v1/deployments',
        method: 'GET',
        ca,
        headers: {
          Authorization: `Bearer ${token}`,
          Accept: 'application/json',
          'x-correlation-id': correlationId,
        },
        timeout: 10000,
      },
      (res) => {
        const chunks: Buffer[] = [];
        res.on('data', (chunk: Buffer) => chunks.push(chunk));
        res.on('end', () => {
          const text = Buffer.concat(chunks).toString('utf8');
          const status = res.statusCode ?? 0;
          if (status < 200 || status >= 300) {
            reject(new Error(`Kubernetes API ${status} for /apis/apps/v1/deployments: ${text.slice(0, 256)}`));
            return;
          }
          resolve(text);
        });
      }
    );
    req.on('timeout', () => req.destroy(new Error('Kubernetes API timeout after 10000ms')));
    req.on('error', reject);
    req.end();
  });

  let parsed: unknown;
  try {
    parsed = JSON.parse(body);
  } catch {
    throw new Error('K8S_DEPLOYMENTS_MALFORMED_RESPONSE: response was not JSON');
  }
  return deploymentRecordsFromKubernetesList(parsed);
}
