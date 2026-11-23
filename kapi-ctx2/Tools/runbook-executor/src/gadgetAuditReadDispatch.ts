import { z } from 'zod';

export const GADGET_AUDIT_READ_ID = 'RB-GADGET-AUDIT-READ-PREREQUISITES-001';

type DispatchResult = {
  status: string;
  exitCode: number | null;
  stdoutTail: string;
  stderrTail: string;
};

export function normalizeGadgetGrantDispatch(
  runbookId: string,
  correlationId: string,
  result: DispatchResult
): DispatchResult {
  if (runbookId !== GADGET_AUDIT_READ_ID || result.status !== 'COMPLETED') return result;
  const receipt = z.object({
    runbookId: z.literal(GADGET_AUDIT_READ_ID),
    correlationId: z.literal(correlationId),
    status: z.enum(['ACCEPTED', 'DRY_RUN_VALIDATED']),
    completionVerified: z.literal(false).optional(),
    executed: z.literal(false).optional(),
  }).parse(JSON.parse(result.stdoutTail));
  if (receipt.status === 'ACCEPTED') {
    if (receipt.completionVerified !== false) throw new Error('Workflow acceptance must not claim installation');
    return { ...result, status: 'ACCEPTED' };
  }
  if (receipt.executed !== false) throw new Error('Grant dry-run receipt must explicitly deny execution');
  return result;
}
