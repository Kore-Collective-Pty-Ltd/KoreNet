import { z } from 'zod';
import { hashApprovalParameters } from './approvalEnvelope';
import { executeFnbR1Eft, FNB_R1_EFT_RUNBOOK_ID, type FnbEftResult } from './fnbR1EftRunbook';
import type { ExecutorPersistence } from './executorPersistence';

type Store = Pick<ExecutorPersistence, 'assertReady' | 'claim' | 'finish' | 'claimOperation' | 'putArtifact'>;
type Options = {
  parameters: Record<string, unknown>;
  correlationId: string;
  authorityId: string;
  acceptanceReceipt: unknown;
  persistence: Store;
  env: NodeJS.ProcessEnv;
};

export async function executePersistedFnbR1(options: Options,
  execute: typeof executeFnbR1Eft = executeFnbR1Eft) {
  return executePersistedFnbEft(options, FNB_R1_EFT_RUNBOOK_ID, execute);
}

export async function executePersistedFnbEft<RunbookId extends string>(options: Options,
  runbookId: RunbookId,
  execute: (input: Parameters<typeof executeFnbR1Eft>[0]) => Promise<FnbEftResult<RunbookId>>) {
  const tenantId = z.literal('c44685be-fd01-4433-a3b6-c46d3e11b82c').parse(options.env['EXECUTOR_TENANT_ID']);
  if (options.parameters['tenantId'] !== tenantId) throw new Error('R1 executor tenant mismatch');
  const correlationId = z.string().uuid().parse(options.correlationId);
  const authorityId = z.string().min(1).parse(options.authorityId);
  await options.persistence.assertReady();
  const claimed = await options.persistence.claim({
    tenantId, correlationId, runbookId, idempotencyKey: correlationId,
    parametersSha256: hashApprovalParameters(options.parameters), authorityId,
    acceptanceReceipt: options.acceptanceReceipt,
  });
  if (!claimed) throw new Error('R1 invocation already claimed; do not resubmit');
  let result;
  try {
    result = await execute({ parameters: options.parameters, correlationId,
      persistence: options.persistence, env: options.env });
  } catch {
    await options.persistence.finish(tenantId, correlationId, 'UNKNOWN', {
      errorCode: 'R1_EXECUTION_INTERRUPTED', retryAllowed: false,
    });
    throw new Error('R1 execution interrupted; inspect protected evidence before retrying');
  }
  await options.persistence.finish(tenantId, correlationId,
    result.executionStatus === 'UNKNOWN' ? 'UNKNOWN' : 'COMPLETED', {
      result, approvalAcceptanceReceipt: options.acceptanceReceipt,
    });
  return result;
}