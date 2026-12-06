import { readFileSync } from 'node:fs';
import { resolve } from 'node:path';
import { parse, parseAllDocuments } from 'yaml';

const directory = resolve(__dirname, '../../../deploy/k8s/mcp-runbook-executor');
const providers = parseAllDocuments(readFileSync(resolve(directory, 'secretproviderclass.yaml'), 'utf8'));

test.each(['deployment.yaml', 'deployment.deferred.yaml'])('%s requires durable Azure SQL with an independent CSI mount', file => {
  // Both manifests are multi-document (Deployment + trailing objects); select the Deployment.
  const deployment = parseAllDocuments(readFileSync(resolve(directory, file), 'utf8'))
    .map(document => document.toJS())
    .find(document => document?.kind === 'Deployment' && document?.metadata?.name === 'mcp-runbook-executor');
  const spec = deployment.spec.template.spec;
  const container = spec.containers.find((item: { name: string }) => item.name === 'mcp-runbook-executor');
  const connection = container.env.find((item: { name: string }) => item.name === 'EXECUTOR_SQL_CONNECTION_STRING');
  expect(connection.valueFrom.secretKeyRef).toEqual({ name: 'runbook-executor-sql', key: 'EXECUTOR_SQL_CONNECTION_STRING' });
  // Ported Python runbook handlers (Scripts/_sql_env.py) read KORENET_SQL_CONNECTION_STRING from inherited env.
  const scriptConnection = container.env.find((item: { name: string }) => item.name === 'KORENET_SQL_CONNECTION_STRING');
  expect(scriptConnection.valueFrom.secretKeyRef).toEqual({ name: 'runbook-executor-sql', key: 'EXECUTOR_SQL_CONNECTION_STRING' });
  expect(container.env.find((item: { name: string }) => item.name === 'EXECUTOR_SQL_DATABASE').value).toBe('KoreNetProd');
  expect(container.env.filter((item: { name: string }) =>
    ['KORENET_PG_CONNECTION_STRING', 'EXECUTOR_PG_CONNECTION_STRING'].includes(item.name)))
    .toEqual([]);
  const mount = container.volumeMounts.find((item: { name: string }) => item.name === 'runbook-executor-sql-kv');
  expect(mount).toMatchObject({ mountPath: '/mnt/runbook-executor-sql', readOnly: true });
  const volume = spec.volumes.find((item: { name: string }) => item.name === mount.name);
  expect(volume.csi).toEqual({ driver: 'secrets-store.csi.k8s.io', readOnly: true,
    volumeAttributes: { secretProviderClass: 'runbook-executor-sql' } });
  expect(deployment.spec.template.metadata.labels['azure.workload.identity/use']).toBe('true');
});

test('SQL-only provider synchronizes the canonical Key Vault object through Workload Identity', () => {
  expect(providers.every(document => document.errors.length === 0)).toBe(true);
  const provider = providers.map(document => document.toJS()).find(document => document.metadata.name === 'runbook-executor-sql');
  expect(provider.metadata.namespace).toBe('korenet-copilot');
  expect(provider.spec.provider).toBe('azure');
  expect(provider.spec.parameters).toMatchObject({ usePodIdentity: 'false', useVMManagedIdentity: 'false', keyvaultName: 'koreconfigsa' });
  const objects = parse(provider.spec.parameters.objects).array.map((item: string) => parse(item));
  expect(objects).toEqual([{ objectName: 'korenet-sql-connection-string', objectAlias: 'EXECUTOR_SQL_CONNECTION_STRING', objectType: 'secret' }]);
  expect(provider.spec.secretObjects).toEqual([{ secretName: 'runbook-executor-sql', type: 'Opaque',
    data: [{ objectName: 'EXECUTOR_SQL_CONNECTION_STRING', key: 'EXECUTOR_SQL_CONNECTION_STRING' }] }]);
});