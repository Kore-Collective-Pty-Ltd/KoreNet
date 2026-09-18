import { createHash } from 'node:crypto';
import { z } from 'zod';

export const argoRunbookId = 'RB-ARGO-RECONCILIATION-CONTROL-001';
export const argoControllers = [
  { kind: 'deployment', name: 'argocd-applicationset-controller' },
  { kind: 'statefulset', name: 'argocd-application-controller' },
] as const;

export const argoRequestSchema = z.discriminatedUnion('action', [
  z.object({ action: z.literal('SUSPEND'), expectedSnapshotSha256: z.string().regex(/^[a-f0-9]{64}$/) }).strict(),
  z.object({ action: z.literal('RESTORE'), suspensionId: z.string().uuid(), expectedSnapshotSha256: z.string().regex(/^[a-f0-9]{64}$/) }).strict(),
]);

export function canonicalHash(value: unknown): string {
  const normalize = (item: unknown): unknown => {
    if (Array.isArray(item)) return item.map(normalize);
    if (item !== null && typeof item === 'object') {
      return Object.fromEntries(Object.entries(item).sort(([left], [right]) => left.localeCompare(right)).map(([key, entry]) => [key, normalize(entry)]));
    }
    return item;
  };
  return createHash('sha256').update(JSON.stringify(normalize(value))).digest('hex');
}

export function prepareArgoChange(request: unknown, correlationId: string) {
  z.string().uuid().parse(correlationId);
  const change = argoRequestSchema.parse(request);
  const parameters = {
    ...change,
    execute: true,
    executionIntentObject: {
      runbookId: argoRunbookId,
      requestedAction: change.action === 'SUSPEND' ? 'SUSPEND_ARGO_RECONCILIATION' : 'RESTORE_ARGO_RECONCILIATION',
      movesMoney: false,
      financialExecution: false,
      verificationOnly: false,
    },
  };
  return {
    status: 'PROPOSED', executed: false, registrationVerified: false,
    runbookId: argoRunbookId, correlationId, parameters,
    executionTool: 'runbooks_execute',
    confirmationPhrase: `CONFIRM RUNBOOK EXECUTION: ${argoRunbookId}`,
    approvalEnvelopeRequired: true, pnrPreflightRequired: true,
    scope: { context: 'akskoreneet', namespace: 'argocd', controllers: argoControllers },
    effects: change.action === 'SUSPEND'
      ? ['Stop automatic reconciliation for every application managed by this Argo instance', 'Keep application workloads and Argo resources; do not delete or prune']
      : ['Restore only replica counts saved by the identified suspension', 'Argo may reconcile old Git desired state immediately; review promoted revisions first'],
  };
}