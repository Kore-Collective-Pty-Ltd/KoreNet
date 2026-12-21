export type DeploymentStatusSource = 'api' | 'k8s' | 'auto';

export function deploymentStatusSource(value: string | undefined): DeploymentStatusSource {
  const source = (value ?? 'k8s').trim().toLowerCase();
  if (source === 'api' || source === 'k8s' || source === 'auto') return source;
  throw new Error('GOLIVE_DEPLOYMENT_STATUS_SOURCE must be api, k8s or auto (fail-closed)');
}
