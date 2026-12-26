import { createHash } from 'node:crypto';
import { z } from 'zod';

const requestSchema = z.object({
  testId: z.enum([
    'R1-FNB-RTGS', 'R1-FNB-PASA', 'R1-FNB-PAYSHAP',
    'R1-INTERBANK-RTGS', 'R1-INTERBANK-PASA', 'R1-INTERBANK-PAYSHAP',
  ]),
  amount: z.literal('1.00'),
  currency: z.literal('ZAR'),
  environment: z.enum(['QA', 'LIVE']),
  reference: z.string().regex(/^[A-Z0-9-]{1,35}$/),
  correlationId: z.string().uuid(),
  causationId: z.string().uuid(),
  tenantId: z.string().uuid(),
  evidenceReference: z.string().min(1).max(256),
  execute: z.boolean().default(false),
}).strict();

export type R1RailTestRequest = z.infer<typeof requestSchema>;
export type R1Rail = 'RTGS' | 'PASA' | 'PAYSHAP';
export type R1AccountAlias = 'KC-FNB' | 'BWM-FNB' | 'BWM-STD-SIGNATURE';

export interface R1ResolvedAccount {
  alias: R1AccountAlias;
  accountId: string;
  bank: 'FNB' | 'STANDARD_BANK';
  currency: 'ZAR';
  active: boolean;
}

export interface R1Instruction {
  request: R1RailTestRequest;
  rail: R1Rail;
  source: R1ResolvedAccount;
  destination: R1ResolvedAccount;
  fingerprint: string;
}

export interface R1BankAcknowledgement {
  disposition: 'ACCEPTED' | 'REJECTED';
  rail: R1Rail;
  environment: 'QA' | 'LIVE';
  reference: string;
  bankReference: string;
  bankEvidenceReference: string;
  amount: '1.00';
  currency: 'ZAR';
}

export interface R1TestResult {
  testId: R1RailTestRequest['testId'];
  correlationId: string;
  status: 'VALIDATED_NOT_SUBMITTED' | 'SUBMITTED_AWAITING_CREDIT' | 'REJECTED' | 'UNKNOWN';
  submissionAttempted: boolean;
  certificationStatus: 'NOT_ESTABLISHED';
  bankReference?: string;
  bankEvidenceReference?: string;
}

export interface R1AuditEvent {
  eventType: string;
  correlationId: string;
  causationId: string;
  tenantId: string;
  timestampUtc: string;
  severity: 'LOW' | 'HIGH';
  topic: 'quest-decision-log' | 'korenet-payment-errors';
  testId: R1RailTestRequest['testId'];
  fingerprint?: string;
}

export interface R1RailTestDependencies {
  resolveAccount(alias: R1AccountAlias, tenantId: string): Promise<R1ResolvedAccount>;
  verifyEvidence(instruction: R1Instruction): Promise<void>;
  authorizeExecution(instruction: R1Instruction): Promise<void>;
  claimSubmission(tenantId: string, reference: string, fingerprint: string): Promise<boolean>;
  submit(instruction: R1Instruction): Promise<R1BankAcknowledgement>;
  recordResult(instruction: R1Instruction, result: R1TestResult): Promise<void>;
  publishAudit(event: R1AuditEvent): Promise<void>;
  alertOps(event: R1AuditEvent): Promise<void>;
}

const accountSchema = z.object({
  alias: z.enum(['KC-FNB', 'BWM-FNB', 'BWM-STD-SIGNATURE']),
  accountId: z.string().min(1),
  bank: z.enum(['FNB', 'STANDARD_BANK']),
  currency: z.literal('ZAR'),
  active: z.literal(true),
});

const acknowledgementSchema = z.object({
  disposition: z.enum(['ACCEPTED', 'REJECTED']),
  rail: z.enum(['RTGS', 'PASA', 'PAYSHAP']),
  environment: z.enum(['QA', 'LIVE']),
  reference: z.string().min(1),
  bankReference: z.string().trim().min(1).max(256),
  bankEvidenceReference: z.string().trim().min(1).max(256),
  amount: z.literal('1.00'),
  currency: z.literal('ZAR'),
}).strict();

export async function handleR1RailTest(
  input: unknown,
  dependencies: R1RailTestDependencies,
): Promise<R1TestResult> {
  const request = requestSchema.parse(input);
  const sourceAlias: R1AccountAlias = request.testId.startsWith('R1-INTERBANK-')
    ? 'BWM-STD-SIGNATURE' : 'KC-FNB';
  const destinationAlias: R1AccountAlias = sourceAlias === 'KC-FNB' ? 'BWM-FNB' : 'KC-FNB';
  const rail = request.testId.split('-').at(-1) as R1Rail;
  const event = (eventType: string, failure = false, fingerprint?: string): R1AuditEvent => ({
    eventType, correlationId: request.correlationId, causationId: request.causationId,
    tenantId: request.tenantId, timestampUtc: new Date().toISOString(),
    severity: failure ? 'HIGH' : 'LOW', topic: failure ? 'korenet-payment-errors' : 'quest-decision-log',
    testId: request.testId, fingerprint,
  });
  const reportFailure = async (failure: R1AuditEvent): Promise<void> => {
    const outcomes = await Promise.allSettled([
      dependencies.publishAudit(failure), dependencies.alertOps(failure),
    ]);
    if (outcomes.some(outcome => outcome.status === 'rejected')) {
      throw new Error('R1 failure notification incomplete; operator reconciliation required');
    }
  };

  let instruction: R1Instruction;
  try {
    const source = accountSchema.parse(await dependencies.resolveAccount(sourceAlias, request.tenantId));
    const destination = accountSchema.parse(await dependencies.resolveAccount(destinationAlias, request.tenantId));
    if (source.alias !== sourceAlias || destination.alias !== destinationAlias
      || source.bank !== (sourceAlias === 'KC-FNB' ? 'FNB' : 'STANDARD_BANK')
      || destination.bank !== 'FNB' || source.accountId === destination.accountId) {
      throw new Error('R1 resolved account binding mismatch');
    }
    const fingerprint = createHash('sha256').update(JSON.stringify({
      tenantId: request.tenantId, testId: request.testId, environment: request.environment,
      sourceAccountId: source.accountId, destinationAccountId: destination.accountId,
      amount: request.amount, currency: request.currency, reference: request.reference,
      evidenceReference: request.evidenceReference,
    })).digest('hex');
    instruction = { request, rail, source, destination, fingerprint };
    await dependencies.verifyEvidence(instruction);
    await dependencies.publishAudit(event('r1.test.validated', false, fingerprint));
    if (!request.execute) {
      return {
        testId: request.testId, correlationId: request.correlationId,
        status: 'VALIDATED_NOT_SUBMITTED', submissionAttempted: false,
        certificationStatus: 'NOT_ESTABLISHED',
      };
    }
    await dependencies.authorizeExecution(instruction);
    if (!await dependencies.claimSubmission(request.tenantId, request.reference, fingerprint)) {
      throw new Error('R1 reference already claimed; inquire before any further submission');
    }
    await dependencies.publishAudit(event('r1.test.dispatch_intent', false, fingerprint));
  } catch {
    await reportFailure(event('r1.test.preflight_rejected', true));
    throw new Error('R1 test blocked before submission; inspect correlated audit evidence');
  }

  let result: R1TestResult;
  try {
    const acknowledgement = acknowledgementSchema.parse(await dependencies.submit(instruction));
    if (acknowledgement.rail !== rail || acknowledgement.environment !== request.environment
      || acknowledgement.reference !== request.reference) {
      throw new Error('R1 acknowledgement does not match the submitted instruction');
    }
    result = {
      testId: request.testId, correlationId: request.correlationId,
      status: acknowledgement.disposition === 'ACCEPTED' ? 'SUBMITTED_AWAITING_CREDIT' : 'REJECTED',
      submissionAttempted: true, certificationStatus: 'NOT_ESTABLISHED',
      bankReference: acknowledgement.bankReference,
      bankEvidenceReference: acknowledgement.bankEvidenceReference,
    };
  } catch {
    result = {
      testId: request.testId, correlationId: request.correlationId, status: 'UNKNOWN',
      submissionAttempted: true, certificationStatus: 'NOT_ESTABLISHED',
    };
  }

  try {
    await dependencies.recordResult(instruction, result);
  } catch {
    await reportFailure(event('r1.test.result_persistence_failed', true, instruction.fingerprint));
    throw new Error('R1 submission may have occurred; result persistence failed; do not retry');
  }
  if (result.status === 'UNKNOWN' || result.status === 'REJECTED') {
    await reportFailure(event(`r1.test.${result.status.toLowerCase()}`, true, instruction.fingerprint));
  } else {
    try {
      await dependencies.publishAudit(event('r1.test.submitted', false, instruction.fingerprint));
    } catch {
      await reportFailure(event('r1.test.audit_failed_after_submission', true, instruction.fingerprint));
      throw new Error('R1 submission may have occurred; audit incomplete; do not retry');
    }
  }
  return result;
}
