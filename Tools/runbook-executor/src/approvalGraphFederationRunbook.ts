import { createHash } from 'node:crypto';
import { DefaultAzureCredential } from '@azure/identity';
import { z } from 'zod';

export const APPROVAL_GRAPH_FEDERATION_RUNBOOK_ID = 'RB-APPROVAL-GRAPH-FEDERATION-REPAIR-001';
export const approvalGraphFederationTarget = {
  applicationClientId: '806affba-91cf-427b-b5bd-2442e24b4961',
  name: 'approval-restore-korenet-deploy',
  issuer: 'https://eastus.oic.prod-aks.azure.com/c44685be-fd01-4433-a3b6-c46d3e11b82c/8bed9bfc-568e-4ab7-b0f1-566e87288a6d/',
  subject: 'system:serviceaccount:korenet:korenet-deploy',
  audiences: ['api://AzureADTokenExchange'],
} as const;

const recordSchema = z.object({
  id: z.string().min(1),
  name: z.string().min(1),
  issuer: z.string().min(1),
  subject: z.string().min(1),
  audiences: z.array(z.string().min(1)).min(1),
});
export type FederationRecord = z.infer<typeof recordSchema>;
export const approvalGraphFederationParametersSchema = z.object({
  execute: z.boolean().default(false),
  observedFederationSha256: z.string().regex(/^[a-f0-9]{64}$/).optional(),
  executionIntentObject: z.object({
    runbookId: z.literal(APPROVAL_GRAPH_FEDERATION_RUNBOOK_ID),
    requestedAction: z.literal('REPAIR_APPROVAL_GRAPH_FEDERATION'),
    sharedServiceAccountReviewed: z.literal(true),
    reviewReference: z.string().trim().min(8).max(256),
    movesMoney: z.literal(false),
    deploymentPerformed: z.literal(false),
    roleGrantsChanged: z.literal(false),
  }).strict(),
}).strict().superRefine((value, context) => {
  if (value.execute && !value.observedFederationSha256) {
    context.addIssue({ code: z.ZodIssueCode.custom, message: 'Execution requires a reviewed federation snapshot' });
  }
});

export interface ApprovalFederationPort {
  list(): Promise<unknown>;
  create(): Promise<unknown>;
}

export function federationSnapshotHash(records: FederationRecord[]): string {
  const normalized = records.map(record => ({
    id: record.id, name: record.name, issuer: record.issuer,
    subject: record.subject, audiences: [...record.audiences].sort(),
  })).sort((left, right) => left.id < right.id ? -1 : left.id > right.id ? 1 : 0);
  return createHash('sha256').update(JSON.stringify(normalized)).digest('hex');
}

function matches(record: FederationRecord): boolean {
  return record.issuer === approvalGraphFederationTarget.issuer &&
    record.subject === approvalGraphFederationTarget.subject &&
    record.audiences.length === 1 && record.audiences[0] === approvalGraphFederationTarget.audiences[0];
}

function parseRecords(raw: unknown): FederationRecord[] {
  const records = z.array(recordSchema).max(100).parse(raw);
  if (new Set(records.map(record => record.id)).size !== records.length) {
    throw new Error('DUPLICATE_FEDERATION_IDS');
  }
  return records;
}

export function createApprovalFederationPort(correlationId: string): ApprovalFederationPort {
  const credential = new DefaultAzureCredential();
  const endpoint = `https://graph.microsoft.com/v1.0/applications(appId='${approvalGraphFederationTarget.applicationClientId}')/federatedIdentityCredentials`;
  const request = async (url: string, method: 'GET' | 'POST') => {
    const token = await credential.getToken('https://graph.microsoft.com/.default', {
      abortSignal: AbortSignal.timeout(20_000),
    });
    if (!token?.token) throw new Error('GRAPH_AUTH_UNAVAILABLE');
    const response = await fetch(url, {
      method, redirect: 'error', signal: AbortSignal.timeout(20_000),
      headers: {
        authorization: `Bearer ${token.token}`, 'content-type': 'application/json',
        'client-request-id': correlationId, 'return-client-request-id': 'true',
      },
      ...(method === 'POST' ? { body: JSON.stringify({
        name: approvalGraphFederationTarget.name,
        issuer: approvalGraphFederationTarget.issuer,
        subject: approvalGraphFederationTarget.subject,
        audiences: approvalGraphFederationTarget.audiences,
      }) } : {}),
    });
    if (response.status !== (method === 'POST' ? 201 : 200)) throw new Error('GRAPH_REQUEST_REJECTED');
    return response.json() as Promise<unknown>;
  };
  return {
    list: async () => {
      const records: unknown[] = [];
      let url = endpoint;
      const seen = new Set<string>();
      for (let page = 0; page < 10; page++) {
        if (seen.has(url)) throw new Error('GRAPH_PAGINATION_LOOP');
        seen.add(url);
        const body = z.object({ value: z.array(z.unknown()), '@odata.nextLink': z.string().optional() })
          .parse(await request(url, 'GET'));
        records.push(...body.value);
        const next = body['@odata.nextLink'];
        if (!next) return records;
        const parsed = new URL(next);
        const expected = new URL(endpoint);
        if (parsed.origin !== expected.origin || parsed.pathname !== expected.pathname ||
            parsed.username || parsed.password || parsed.hash) throw new Error('GRAPH_PAGINATION_UNTRUSTED');
        url = next;
      }
      throw new Error('GRAPH_PAGINATION_LIMIT');
    },
    create: () => request(endpoint, 'POST'),
  };
}

export async function dispatchApprovalGraphFederationRunbook(
  correlationId: string, confirmationPhrase: string, runbookId: string,
  parameters: Record<string, unknown>, port?: ApprovalFederationPort,
): Promise<{ status: string; exitCode: number; stdoutTail: string; stderrTail: string }> {
  let stage = 'VALIDATE_REQUEST';
  let mutationAttempted = false;
  let createdId: string | undefined;
  try {
    if (runbookId !== APPROVAL_GRAPH_FEDERATION_RUNBOOK_ID ||
        confirmationPhrase !== `CONFIRM RUNBOOK EXECUTION: ${runbookId}` ||
        !z.string().uuid().safeParse(correlationId).success) throw new Error('INVALID_REQUEST');
    const parsed = approvalGraphFederationParametersSchema.parse(parameters);
    const graph = port ?? createApprovalFederationPort(correlationId);
    stage = 'READ_FEDERATION';
    const before = parseRecords(await graph.list());
    const snapshot = federationSnapshotHash(before);
    const exact = before.filter(matches);
    const conflicts = before.filter(record => !matches(record) &&
      (record.name === approvalGraphFederationTarget.name || record.subject === approvalGraphFederationTarget.subject));
    if (conflicts.length || exact.length > 1) throw new Error('FEDERATION_CONFLICT');
    if (!exact.length && before.length >= 20) throw new Error('FEDERATION_CAPACITY_REVIEW_REQUIRED');
    const result = (outcome: string, recordId?: string) => ({
      status: 'COMPLETED', exitCode: 0, stderrTail: '', stdoutTail: JSON.stringify({
        eventType: 'approval.graph.federation.result', timestampUtc: new Date().toISOString(),
        correlationId, causationId: correlationId, runbookId,
        mode: parsed.execute ? 'EXECUTE' : 'DRY_RUN', outcome,
        target: approvalGraphFederationTarget, observedFederationSha256: snapshot,
        recordId, mutationAttempted, createdByThisInvocation: Boolean(createdId),
        reviewReference: parsed.executionIntentObject.reviewReference,
        sharedAccountInventoryIndependentlyVerified: false,
        tokenExchangeVerified: false, deploymentPerformed: false, movesMoney: false,
        roleGrantsChanged: false, incidentDecision: 'NO_GO',
      }),
    });
    if (!parsed.execute) return result(exact.length ? 'ALREADY_PRESENT' : 'WOULD_CREATE', exact[0]?.id);
    if (exact.length) return result('ALREADY_PRESENT', exact[0].id);
    if (parsed.observedFederationSha256 !== snapshot) throw new Error('STALE_FEDERATION_SNAPSHOT');
    stage = 'RECHECK_FEDERATION';
    if (federationSnapshotHash(parseRecords(await graph.list())) !== snapshot) throw new Error('FEDERATION_DRIFT');
    stage = 'CREATE_FEDERATION';
    mutationAttempted = true;
    const created = recordSchema.parse(await graph.create());
    createdId = created.id;
    if (!matches(created) || created.name !== approvalGraphFederationTarget.name) throw new Error('CREATE_RESPONSE_MISMATCH');
    stage = 'VERIFY_FEDERATION';
    const after = parseRecords(await graph.list());
    const verified = after.find(record => record.id === createdId);
    if (!verified || !matches(verified) || verified.name !== approvalGraphFederationTarget.name ||
        federationSnapshotHash(after.filter(record => record.id !== createdId)) !== snapshot) {
      throw new Error('FEDERATION_VERIFICATION_FAILED');
    }
    return result('CREATED_AND_VERIFIED', createdId);
  } catch {
    return { status: 'FAILED', exitCode: 1, stderrTail: `Graph federation repair stopped at ${stage}; review correlated evidence.`,
      stdoutTail: JSON.stringify({ eventType: 'approval.graph.federation.failed',
        timestampUtc: new Date().toISOString(), correlationId, causationId: correlationId, runbookId,
        stage, mutationAttempted, createdId, reconciliationRequired: mutationAttempted,
        automaticRollbackPerformed: false, deploymentPerformed: false, movesMoney: false,
        incidentDecision: 'NO_GO' }),
    };
  }
}