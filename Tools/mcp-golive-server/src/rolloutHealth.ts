export interface DeploymentRecord {
  service?: string;
  name?: string;
  namespace?: string;
  image?: string;
  desiredReplicas?: number;
  readyReplicas?: number;
  updatedReplicas?: number;
  availableReplicas?: number;
  generation?: number;
  observedGeneration?: number;
  totalReplicas?: number;
  terminating?: boolean;
}

export function selectDeployment(rows: DeploymentRecord[], service: string): DeploymentRecord {
  const matches = rows.filter((row) => (row.service ?? row.name) === service);
  if (matches.length !== 1) {
    throw new Error(`Expected one deployment for '${service}', got ${matches.length} (fail-closed)`);
  }
  return matches[0];
}

export function evaluateHealthGate(d: DeploymentRecord, source: 'api' | 'k8s') {
  const reasons: string[] = [];
  const desired = d.desiredReplicas;
  if (typeof desired !== 'number' || !Number.isSafeInteger(desired) || desired < 1) {
    return { healthy: false, reasons: ['Missing or invalid desired replica count'] };
  }
  if (source === 'k8s') {
    if (!d.namespace || !d.name || !d.image) reasons.push('Incomplete deployment identity');
    if (d.terminating) reasons.push('Deployment is being deleted');
    if (typeof d.generation !== 'number' || !Number.isSafeInteger(d.generation) ||
        d.generation < 1 || d.observedGeneration !== d.generation) {
      reasons.push('Controller has not observed the current generation');
    }
    if (d.totalReplicas !== desired) reasons.push('Total replica count differs from desired');
  }
  for (const field of ['readyReplicas', 'updatedReplicas', 'availableReplicas'] as const) {
    if (d[field] !== desired) reasons.push(`${field} ${d[field] ?? 'missing'}/${desired}`);
  }
  return { healthy: reasons.length === 0, reasons };
}
