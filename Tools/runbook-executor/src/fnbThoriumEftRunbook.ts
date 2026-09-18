import { createHash } from 'node:crypto';
import { z } from 'zod';
import { executePreparedFnbEft, type FnbEftResult, type PreparedFnbEft } from './fnbR1EftRunbook';
import { executePersistedFnbEft } from './fnbR1PersistedExecution';

export const FNB_THORIUM_EFT_RUNBOOK_ID = 'RB-FNB-THORIUM-EFT-001';
const tenantId = 'c44685be-fd01-4433-a3b6-c46d3e11b82c';
const hash = (value: string) => createHash('sha256').update(value).digest('hex');
const account = z.string().regex(/^\d{8,20}$/);
const date = z.string().regex(/^\d{4}-\d{2}-\d{2}$/).refine(value => {
  const parsed = new Date(`${value}T00:00:00Z`);
  return Number.isFinite(parsed.valueOf()) && parsed.toISOString().slice(0, 10) === value;
});
const requestSchema = z.object({
  tenantId: z.literal(tenantId),
  amount: z.string().regex(/^(0|[1-9]\d{0,13})\.\d{2}$/),
  currency: z.literal('ZAR'),
  destination: z.object({ name: z.string().trim().min(1).max(70), accountNumber: account,
    bank: z.string().trim().min(1).max(100).optional(),
    branchCode: z.string().regex(/^\d{6}$/) }).strict(),
  sourceAccountSha256: z.string().regex(/^[a-f0-9]{64}$/),
  executionDate: date,
  creationDateTime: z.string().datetime(),
  reference: z.string().regex(/^[A-Z0-9-]{1,35}$/),
  idempotencyId: z.string().uuid(), causationId: z.string().uuid(),
  execute: z.boolean().default(false),
  executionIntentObject: z.object({ runbookId: z.literal(FNB_THORIUM_EFT_RUNBOOK_ID),
    requestedAction: z.literal('FNB_THORIUM_EFT') }).strict(),
}).strict();

function exactNumericAmount(amount: string): number {
  const [whole, fraction] = amount.split('.');
  const cents = BigInt(whole) * 100n + BigInt(fraction);
  if (cents <= 0n || cents > BigInt(Number.MAX_SAFE_INTEGER)) throw new Error('Amount is outside the exact supported range');
  const numeric = Number(amount);
  const serialized = JSON.stringify(numeric);
  if (!/^\d+(\.\d{1,2})?$/.test(serialized)) throw new Error('Amount cannot be serialized exactly');
  const [wireWhole, wireFraction = ''] = serialized.split('.');
  if (BigInt(wireWhole) * 100n + BigInt(wireFraction.padEnd(2, '0')) !== cents) {
    throw new Error('Amount cannot be serialized exactly');
  }
  return numeric;
}

export function prepareThoriumEft(parameters: unknown, env: NodeJS.ProcessEnv, now = new Date()): PreparedFnbEft {
  const request = requestSchema.parse(parameters);
  const sourceAccount = account.parse(env['FNB_QA_ACCOUNT_ID']);
  if (!sourceAccount.endsWith('9385') || hash(sourceAccount) !== request.sourceAccountSha256) {
    throw new Error('Thorium source account does not match the signed reference');
  }
  if (sourceAccount === request.destination.accountNumber) throw new Error('Source and destination must differ');
  if (Math.abs(Date.parse(request.creationDateTime) - now.valueOf()) > 300_000) throw new Error('Instruction creation time must be within five minutes');
  const amount = exactNumericAmount(request.amount);
  const payload = {
    groupHeader: { messageId: request.reference, creationDateTime: request.creationDateTime,
      initiatingPartyName: 'THORIUM QA', initiatingPartyBIC: 'FIRNZAJJ', totalNumberOfTransactions: 1, totalControlSum: amount },
    paymentInformation: [{ paymentInformationId: request.reference, paymentInformationMethod: 'TRF', batchBooking: true,
      numberOfTransactions: 1, controlSum: amount, paymentTypeInformationServiceLevelCode: 'SDVA',
      requestedExecutionDate: request.executionDate, debtor: { name: 'THORIUM QA' },
      debtorAccount: { accountNumber: sourceAccount, accountType: 'CACC' },
      creditTransferTransactionInformation: [{ endToEndId: request.reference, amount: { currency: 'ZAR', value: amount },
        creditor: { name: request.destination.name }, creditorAccount: { accountNumber: request.destination.accountNumber, accountType: 'CACC' },
        creditorAgent: { branchId: request.destination.branchCode }, remittanceInformationUnstructured: request.reference }] }],
  };
  const body = JSON.stringify(payload);
  const bindingSha256 = request.destination.bank === undefined ? hash(body)
    : hash(JSON.stringify({ body, destinationBank: request.destination.bank }));
  return { request: { amount: request.amount, currency: 'ZAR', environment: 'QA', tenantId,
    causationId: request.causationId, reference: request.reference, idempotencyId: request.idempotencyId,
    creationDateTime: request.creationDateTime, execute: request.execute, bindingSha256 },
    body, payloadSha256: hash(body), paymentBacking: undefined };
}

export type FnbThoriumEftResult = FnbEftResult<typeof FNB_THORIUM_EFT_RUNBOOK_ID>;

export async function executeThoriumEft(options: Parameters<typeof executePreparedFnbEft>[0]): Promise<FnbThoriumEftResult> {
  const prepared = prepareThoriumEft(options.parameters, options.env ?? process.env, options.now);
  return executePreparedFnbEft(options, prepared, FNB_THORIUM_EFT_RUNBOOK_ID, 'FNB_THORIUM_ALLOW_SEND');
}

export async function executePersistedThoriumEft(options: Parameters<typeof executePersistedFnbEft>[0],
  execute: typeof executeThoriumEft = executeThoriumEft): Promise<FnbThoriumEftResult> {
  return executePersistedFnbEft(options, FNB_THORIUM_EFT_RUNBOOK_ID, execute);
}