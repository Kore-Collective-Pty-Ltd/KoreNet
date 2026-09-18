import { createHash } from 'node:crypto';
import { readFile } from 'node:fs/promises';
import { z } from 'zod';
import type { ExecutorPersistence } from './executorPersistence';

export const FNB_R1_EFT_RUNBOOK_ID = 'RB-FNB-BW-MAIDEN-ZAR1-EFT-TRIAL-001';
const tenantId = 'c44685be-fd01-4433-a3b6-c46d3e11b82c';
const sha256 = (value: string) => createHash('sha256').update(value).digest('hex');
const digest = z.string().regex(/^[a-f0-9]{64}$/);
const isoDate = z.string().regex(/^\d{4}-\d{2}-\d{2}$/).refine(value => {
  const parsed = new Date(`${value}T00:00:00Z`);
  return Number.isFinite(parsed.valueOf()) && parsed.toISOString().slice(0, 10) === value;
});
const bindingSchema = z.object({
  tenantId: z.literal(tenantId),
  environment: z.enum(['QA', 'LIVE']),
  sourceAccount: z.string().regex(/^\d{4,16}9385$/),
  sourceName: z.string().trim().min(1).max(70),
  beneficiaryAccount: z.string().regex(/^\d{4,16}6273$/),
  beneficiaryName: z.literal('BW Maiden'),
  creditorBranchId: z.string().regex(/^\d{6}$/),
  initiatingPartyBIC: z.string().regex(/^[A-Z]{6}[A-Z0-9]{2}([A-Z0-9]{3})?$/),
  executionDate: isoDate,
  complianceEvidenceSha256: digest.optional(),
  sourceAuthorityEvidenceSha256: digest.optional(),
  beneficiaryEvidenceSha256: digest.optional(),
  executionDateEvidenceSha256: digest.optional(),
  paymentBacking: z.object({
    tenantId: z.literal(tenantId),
    paymentKoreId: z.string().trim().min(1).max(300),
    masterVaultId: z.string().trim().min(1).max(300),
    escrowVaultId: z.string().trim().min(1).max(300),
    insuranceVaultId: z.string().trim().min(1).max(300),
    currency: z.literal('ZAR'),
    evidenceSha256: digest,
  }).strict().refine(value => new Set([value.masterVaultId, value.escrowVaultId, value.insuranceVaultId]).size === 3,
    'Payment backing vault roles must be distinct').optional(),
  validUntil: z.string().datetime(),
}).strict();

const requestSchema = z.object({
  amount: z.literal('1.00'),
  currency: z.literal('ZAR'),
  environment: z.enum(['QA', 'LIVE']),
  tenantId: z.literal(tenantId),
  causationId: z.string().uuid(),
  bindingSha256: digest,
  reference: z.string().regex(/^[A-Z0-9-]{1,35}$/),
  idempotencyId: z.string().uuid(),
  creationDateTime: z.string().datetime(),
  execute: z.boolean().default(false),
  executionIntentObject: z.object({
    runbookId: z.literal(FNB_R1_EFT_RUNBOOK_ID),
    requestedAction: z.literal('FNB_R1_EFT_TRIAL'),
  }).strict(),
}).strict();

export function prepareFnbR1BindingFromSpec(specification: unknown, beneficiaryRecord: unknown,
  sourceAccount: string | undefined, validUntil: string, now = new Date()) {
  const specificationSchema = z.object({
    runbookId: z.literal(FNB_R1_EFT_RUNBOOK_ID),
    payment: z.object({
      amount: z.literal('1.00'), currency: z.literal('ZAR'),
      sourceAccountName: z.literal('THORIUM QA'), sourceAccountSuffix: z.literal('9385'),
      beneficiaryName: z.literal('BW Maiden'), beneficiaryAccountSuffix: z.literal('6273'),
    }),
    environment: z.object({
      selected: z.literal('QA'), financialEffect: z.literal('REAL_MONEY'),
      selectedSourceAccountEnvironmentVariable: z.literal('FNB_QA_ACCOUNT_ID'),
    }),
    submissionContract: z.object({
      executionDate: isoDate, initiatingPartyBIC: bindingSchema.shape.initiatingPartyBIC,
      creditorBranchId: bindingSchema.shape.creditorBranchId,
    }),
  });
  const specificationInput = specificationSchema.parse(specification);
  const beneficiary = z.object({ target: z.object({
    accountNumber: bindingSchema.shape.beneficiaryAccount,
    accountHolder: z.literal('BW Maiden'), currency: z.literal('ZAR'),
  }) }).parse(beneficiaryRecord).target;
  const binding = bindingSchema.parse({
    tenantId, environment: specificationInput.environment.selected,
    sourceAccount, sourceName: specificationInput.payment.sourceAccountName,
    beneficiaryAccount: beneficiary.accountNumber, beneficiaryName: beneficiary.accountHolder,
    ...specificationInput.submissionContract, validUntil,
  });
  if (!binding.sourceAccount.endsWith(specificationInput.payment.sourceAccountSuffix)) {
    throw new Error('R1 source-account reference does not match the reviewed suffix');
  }
  if (Date.parse(binding.validUntil) <= now.valueOf()) throw new Error('R1 binding has expired');
  if (binding.sourceAccount === binding.beneficiaryAccount) throw new Error('R1 source and beneficiary must differ');
  return JSON.stringify(binding);
}

export function prepareFnbR1Eft(parameters: unknown, bindingJson: string, now = new Date()) {
  const request = requestSchema.parse(parameters);
  if (sha256(bindingJson) !== request.bindingSha256) throw new Error('R1 binding digest mismatch');
  const binding = bindingSchema.parse(JSON.parse(bindingJson));
  if (binding.environment !== request.environment) throw new Error('R1 request and approved binding environments differ');
  if (Date.parse(binding.validUntil) <= now.valueOf()) throw new Error('R1 binding has expired');
  if (binding.sourceAccount === binding.beneficiaryAccount) throw new Error('R1 source and beneficiary must differ');
  if (Math.abs(Date.parse(request.creationDateTime) - now.valueOf()) > 300_000) {
    throw new Error('R1 instruction creation time must be within five minutes');
  }
  const payload = {
    groupHeader: {
      messageId: request.reference,
      creationDateTime: request.creationDateTime,
      initiatingPartyName: binding.sourceName,
      initiatingPartyBIC: binding.initiatingPartyBIC,
      totalNumberOfTransactions: 1,
      totalControlSum: 1,
    },
    paymentInformation: [{
      paymentInformationId: request.reference,
      paymentInformationMethod: 'TRF',
      batchBooking: true,
      numberOfTransactions: 1,
      controlSum: 1,
      paymentTypeInformationServiceLevelCode: 'SDVA',
      requestedExecutionDate: binding.executionDate,
      debtor: { name: binding.sourceName },
      debtorAccount: { accountNumber: binding.sourceAccount, accountType: 'CACC' },
      creditTransferTransactionInformation: [{
        endToEndId: request.reference,
        amount: { currency: 'ZAR', value: 1 },
        creditor: { name: binding.beneficiaryName },
        creditorAccount: { accountNumber: binding.beneficiaryAccount, accountType: 'CACC' },
        creditorAgent: { branchId: binding.creditorBranchId },
        remittanceInformationUnstructured: request.reference,
      }],
    }],
  };
  const body = JSON.stringify(payload);
  return { request, body, payloadSha256: sha256(body), paymentBacking: binding.paymentBacking };
}

export function prepareFnbR1Parameters(input: {
  environment: 'QA' | 'LIVE';
  reference: string;
  idempotencyId: string;
  causationId: string;
  execute: boolean;
}, bindingJson: string, now = new Date()) {
  const parameters = {
    ...input,
    amount: '1.00' as const,
    currency: 'ZAR' as const,
    tenantId,
    bindingSha256: sha256(bindingJson),
    creationDateTime: now.toISOString(),
    executionIntentObject: {
      runbookId: FNB_R1_EFT_RUNBOOK_ID,
      requestedAction: 'FNB_R1_EFT_TRIAL' as const,
    },
  };
  return prepareFnbR1Eft(parameters, bindingJson, now).request;
}

export type FnbEftResult<RunbookId extends string> = {
  status: 'COMPLETED' | 'FAILED';
  runbookId: RunbookId;
  correlationId: string;
  executedAt: string;
  executionStatus: 'VALIDATED_NOT_SUBMITTED' | 'UNKNOWN';
  submissionAttempted: boolean;
  movementExecuted: false | null;
  beneficiaryCreditConfirmed: false;
  environment: 'QA' | 'LIVE';
  credentialProfile?: 'FNB_R1' | 'FNB_QA';
  payloadSha256: string;
  responseSha256?: string;
  upstreamStatus?: number;
  evidenceId?: string;
};

export type FnbR1EftResult = FnbEftResult<typeof FNB_R1_EFT_RUNBOOK_ID>;
export type PreparedFnbEft = Omit<ReturnType<typeof prepareFnbR1Eft>, 'request'> & {
  request: Omit<ReturnType<typeof prepareFnbR1Eft>['request'], 'amount' | 'executionIntentObject'> & {
    amount: string;
  };
};

type Options = {
  parameters: Record<string, unknown>;
  correlationId: string;
  env?: NodeJS.ProcessEnv;
  request?: typeof fetch;
  now?: Date;
  persistence?: Pick<ExecutorPersistence, 'claimOperation' | 'putArtifact'>;
};

function requiredEnv(env: NodeJS.ProcessEnv, name: string): string {
  const value = env[name]?.trim();
  if (!value) throw new Error(`Required R1 configuration missing: ${name}`);
  return value;
}

export async function executeFnbR1Eft(options: Options): Promise<FnbR1EftResult> {
  const env = options.env ?? process.env;
  const now = options.now ?? new Date();
  const bindingJson = await readFile(requiredEnv(env, 'FNB_R1_BINDING_PATH'), 'utf8');
  const prepared = prepareFnbR1Eft(options.parameters, bindingJson, now);
  return executePreparedFnbEft(options, prepared, FNB_R1_EFT_RUNBOOK_ID, 'FNB_R1_ALLOW_SEND');
}

export async function executePreparedFnbEft<RunbookId extends string>(options: Options,
  prepared: PreparedFnbEft, runbookId: RunbookId, sendEnableVariable: string): Promise<FnbEftResult<RunbookId>> {
  const env = options.env ?? process.env;
  const correlationId = z.string().uuid().parse(options.correlationId);
  const now = options.now ?? new Date();
  const result: FnbEftResult<RunbookId> = {
    status: 'COMPLETED', runbookId,
    correlationId, executedAt: now.toISOString(), executionStatus: 'VALIDATED_NOT_SUBMITTED',
    submissionAttempted: false, movementExecuted: false, beneficiaryCreditConfirmed: false,
    environment: prepared.request.environment, payloadSha256: prepared.payloadSha256,
  };
  if (!prepared.request.execute) return result;
  const credentialPrefix = prepared.request.environment === 'LIVE' ? 'FNB_R1' : 'FNB_QA';
  // Two gates, because the runbook and the credential profile are chosen independently:
  // a production-named flag must not authorise a submission that authenticates as QA.
  if (env[sendEnableVariable] !== 'true') {
    throw new Error(`FNB submission is disabled: ${sendEnableVariable} is not 'true'`);
  }
  const profileSendEnableVariable = `${credentialPrefix}_ALLOW_SEND`;
  if (env[profileSendEnableVariable] !== 'true') {
    throw new Error(`FNB submission is disabled: ${profileSendEnableVariable} is not 'true' `
      + `(environment ${prepared.request.environment} authenticates with ${credentialPrefix} credentials)`);
  }
  result.credentialProfile = credentialPrefix;
  const persistence = options.persistence;
  if (!persistence) throw new Error('R1 requires shared executor database persistence');
  const clientId = requiredEnv(env, `${credentialPrefix}_CLIENT_ID`);
  const clientSecret = requiredEnv(env, `${credentialPrefix}_CLIENT_SECRET`);
  const request = options.request ?? fetch;
  const form = new URLSearchParams({ grant_type: 'client_credentials', client_id: clientId, client_secret: clientSecret });
  if (env[`${credentialPrefix}_SCOPE`]) form.set('scope', env[`${credentialPrefix}_SCOPE`]!);
  const tokenResponse = await request('https://api.p.fnb.co.za/apigateway/oauth2/token/v2', {
    method: 'POST', redirect: 'error', signal: AbortSignal.timeout(30_000),
    headers: { 'content-type': 'application/x-www-form-urlencoded', 'x-correlation-id': correlationId },
    body: form.toString(),
  });
  if (!tokenResponse.ok) throw new Error(`R1 OAuth failed: HTTP ${tokenResponse.status}`);
  const token = z.object({ access_token: z.string().min(1) }).parse(await tokenResponse.json()).access_token;
  const headers: Record<string, string> = {
    authorization: `Bearer ${token}`, 'content-type': 'application/json', accept: 'application/json',
    'X-Idempotency-ID': prepared.request.idempotencyId, 'X-Correlation-Id': correlationId,
  };
  if (env[`${credentialPrefix}_AUTH_CODE`]) headers['Auth_Code'] = env[`${credentialPrefix}_AUTH_CODE`]!;
  if (prepared.paymentBacking) {
    await persistence.putArtifact(tenantId, correlationId, 'payment-backing.references.json', Buffer.from(JSON.stringify({
    ...prepared.paymentBacking, bindingSha256: prepared.request.bindingSha256,
    correlationId, causationId: prepared.request.causationId,
    assessment: 'REFERENCES_ONLY_NOT_AUTHENTICATED_BACKING',
    backingVerified: false, amount: prepared.request.amount, environment: prepared.request.environment,
    })));
  }
  const claimId = sha256(`${tenantId}:${prepared.request.environment}:${prepared.request.reference}`);
  const claimed = await persistence.claimOperation({
    tenantId, correlationId, runbookId,
    reference: prepared.request.reference, idempotencyId: prepared.request.idempotencyId,
    payloadSha256: prepared.payloadSha256, bindingSha256: prepared.request.bindingSha256,
  });
  if (!claimed) throw new Error('R1 operation already claimed or executor invocation missing');
  const attempt = { ...result, status: 'FAILED' as const, executionStatus: 'UNKNOWN' as const,
    submissionAttempted: true, movementExecuted: null, evidenceId: claimId };
  let evidence: Record<string, unknown>;
  try {
    const response = await request('https://api.p.fnb.co.za/apigateway/paymentExecution/initiate/v1', {
      method: 'POST', redirect: 'error', signal: AbortSignal.timeout(30_000), headers, body: prepared.body,
    });
    const responseBody = await response.text();
    Object.assign(attempt, { upstreamStatus: response.status, responseSha256: sha256(responseBody) });
    evidence = { ...attempt, responseBody };
  } catch {
    evidence = { ...attempt, errorCode: 'FNB_R1_TRANSPORT_OUTCOME_UNKNOWN' };
  }
  await persistence.putArtifact(tenantId, correlationId, `${claimId}.response.json`, Buffer.from(JSON.stringify(evidence)));
  return attempt;
}