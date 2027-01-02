import { createHash } from 'node:crypto';
import { v5 } from 'uuid';
import { z } from 'zod';
import { nativeCrossingArgs } from './nativePolicy.js';
import { normalizeAmount, type RecordValue } from './nodeDeskSettlement.js';
import type { CallerIdentity } from './nodeDeskPassport.js';

export const paymentRunbook = 'RB-USETTL-PAYMENT-EXECUTE-001';
const id = z.string().regex(/^[A-Za-z0-9][A-Za-z0-9._:-]{0,127}$/);
const hash = z.string().regex(/^[a-f0-9]{64}$/);
const uuid = z.string().uuid();
const prepare = z.object({ crossingReference: id, registrationReference: id, releaseSha256: hash }).strict();
const approval = z.object({
  version: z.literal(1), algorithm: z.literal('RS256'), authorityId: id, authorityRole: id,
  sourceChannel: id, runbookId: z.literal(paymentRunbook), correlationId: uuid, parametersSha256: hash,
  nonce: z.string().regex(/^[A-Za-z0-9_-]{16,128}$/), issuedAt: z.string().datetime(),
  expiresAt: z.string().datetime(), signature: z.string().min(1).max(2048),
}).strict();
const execute = prepare.extend({
  confirmationPhrase: z.literal('CONFIRM RUNBOOK EXECUTION: ' + paymentRunbook),
  approvalEnvelope: approval, checkerApprovalEnvelope: approval,
});
type Store = { get(ref: string): RecordValue | undefined };
export interface PaymentDesk {
  crossings: Store;
  registrations: Store;
  reservations: Store;
  members(): Map<string, RecordValue>;
  invokeOnce(args: RecordValue, correlationId: string): Promise<unknown>;
}

function check(ok: unknown, code: string): asserts ok {
  if (!ok) throw new Error(code);
}

function operator(caller?: CallerIdentity) {
  const claims = caller?.verifiedClaims;
  const client = process.env.PAYMENT_OPERATOR_CLIENT_ID;
  check(process.env.PAYMENT_OPERATOR_ENABLED === 'true' && caller?.authenticationMethod === 'entra-oauth' &&
    claims && uuid.safeParse(client).success && (claims.azp ?? claims.appid) === client &&
    claims.tid === process.env.ENTRA_TENANT_ID && typeof claims.scp === 'string' &&
    claims.scp.split(' ').includes('KoreNet.Write') && Array.isArray(claims.roles) &&
    claims.roles.includes('Payments.Execute') && typeof claims.exp === 'number' &&
    claims.exp > Date.now() / 1000 && (claims.nbf === undefined ||
      (typeof claims.nbf === 'number' && claims.nbf <= Date.now() / 1000)), 'OPERATOR_REQUIRED');
  return { tenantId: uuid.parse(claims.tid), operatorId: uuid.parse(claims.oid) };
}

// Deliberately separate from the MCP palette. No account, amount, route,
// preflight result, operator identity or arbitrary RPC may be supplied here.
export async function operatorPayment(action: 'prepare' | 'execute', body: unknown,
  caller: CallerIdentity | undefined, desk: PaymentDesk) {
  const { tenantId, operatorId } = operator(caller);
  const input = (action === 'prepare' ? prepare : execute).parse(body);
  const { crossingReference, registrationReference, releaseSha256 } = input;
  const c = desk.crossings.get(crossingReference);
  const r = desk.registrations.get(registrationReference);
  check(c && c.financial === true && c.status === 'SETTLED_LOCAL' && c.bankPostingStatus === 'NOT_SUBMITTED'
    && c.network === 'USETTL' && c.pipeline === 'UNIVERSAL_SETTLEMENT' && c.engine === 'UNIFIED_SETTLEMENT'
    && c.settlementMode === 'unified' && c.policyRevision && nativeCrossingArgs(c).policyRevision === c.policyRevision
    && c.currency === 'EUR' && c.minorUnits === normalizeAmount(c.amount).minorUnits
    && Array.isArray(c.ledgerPostingIds) && c.ledgerPostingIds.length >= 2, 'CROSSING_INELIGIBLE');
  check(r && r.crossingReference === crossingReference && r.status === 'REGISTERED_LOCAL_ONLY'
    && r.bankPostingStatus === 'NOT_SUBMITTED' && r.deliveryStatus === 'NOT_DELIVERED'
    && r.pipeline === 'universal-settlement' && r.settlementMode === 'unified'
    && r.minorUnits === c.minorUnits && r.currency === c.currency, 'REGISTRATION_REQUIRED');
  check(Array.isArray(c.reservationReferences) && c.reservationReferences.length === 1, 'RESERVATION_REQUIRED');
  const reservationReference = id.parse(c.reservationReferences[0]);
  const hold = desk.reservations.get(reservationReference);
  check(hold && hold.status === 'RESERVED_LOCAL_ONLY' && hold.crossingReference === crossingReference
    && hold.currency === c.currency && hold.minorUnits === c.minorUnits && hold.bankNodeId === c.fromBank
    && hold.accountId === (c.treasuryAccount ?? c.sourceAccount) && Array.isArray(c.legs)
    && c.legs.some(l => l.type === 'DEBIT' && l.bankNodeId === c.fromBank && l.accountId === hold.accountId
      && l.currency === c.currency && l.minorUnits === c.minorUnits), 'RESERVATION_MISMATCH');
  const members = desk.members();
  const pair = (node: unknown) => {
    const m = members.get(id.parse(node));
    check(m && m.live === true && m.runtimeConnectivityVerified === true && m.memberNodeState !== 'BLOCKED'
      && Array.isArray(m.blockedReasons) && !m.blockedReasons.length && m.ksscpMemberRegistry === true
      && m.ksscpStatus === 'ACTIVE' && m.pairingManifestConflict === false && m.manifestDeclaredBankNodeId === node
      && m.ksscpPairingId === m.pairingManifestPairingId && m.pairingId === m.ksscpPairingId
      && Array.isArray(c.parties) && c.parties.includes(m.pairingId), 'PAIRING_NOT_VERIFIED');
    return [id.parse(node), id.parse(m.pairingId), id.parse(m.bic)];
  };
  const source = pair(c.fromBank);
  const destination = pair(c.toBank);
  check(destination[2] === c.beneficiaryBic, 'BENEFICIARY_BANK_MISMATCH');
  const fields = [source, destination, id.parse(hold.accountId), z.string().min(1).max(256).parse(c.beneficiaryName),
    z.string().min(1).max(128).parse(c.beneficiaryAccount), c.minorUnits, c.currency, reservationReference];
  const instructionSha256 = createHash('sha256').update(JSON.stringify(fields)).digest('hex');
  const correlationId = v5(paymentRunbook + '/' + crossingReference, tenantId);
  const parameters = { tenantId, operatorId, amount: normalizeAmount(c.amount).amount, currency: c.currency, crossingReference, registrationReference, instructionSha256,
    releaseSha256, execute: true, executionFlag: true, dryRun: false, executionIntentObject: { action: 'USETTL_UNIFIED', correlationId } };
  if (action === 'prepare') return { status: 'PREPARED', runbookId: paymentRunbook, correlationId, parameters };
  const command = execute.parse(input);
  const { approvalEnvelope: maker, checkerApprovalEnvelope: checker } = command;
  check(maker.correlationId === correlationId && checker.correlationId === correlationId
    && maker.authorityId !== checker.authorityId && maker.parametersSha256 === checker.parametersSha256,
    'APPROVAL_MISMATCH');
  // The executor verifies both signatures, parameter hash, expiry and nonce,
  // checks PNR and atomically claims the deterministic correlation before I/O.
  try {
    const rpc = z.object({ jsonrpc: z.literal('2.0'), id: z.literal(correlationId), error: z.undefined(),
      result: z.object({ isError: z.literal(false).optional(),
        content: z.tuple([z.object({ type: z.literal('text'), text: z.string() })]) }) })
      .parse(await desk.invokeOnce({ runbookId: paymentRunbook, parameters, correlationId, severity: 'CRITICAL',
        confirmationPhrase: command.confirmationPhrase, approvalEnvelope: maker, checkerApprovalEnvelope: checker }, correlationId));
    const accepted = z.object({ mode: z.literal('PRODUCTION'), executedAt: z.string().datetime().optional(),
      bankPostingVerified: z.literal(false).optional(), finalityVerified: z.literal(false).optional(), status: z.literal('ACCEPTED'), runbookId: z.literal(paymentRunbook),
      correlationId: z.literal(correlationId), instructionSha256: z.literal(instructionSha256),
      releaseSha256: z.literal(releaseSha256), uetr: uuid, receiptSha256: hash }).strict()
      .parse(JSON.parse(rpc.result.content[0].text));
    return { ...accepted, bankPostingVerified: false, finalityVerified: false };
  } catch {
    return { status: 'RECONCILE_REQUIRED', correlationId, retryAllowed: false };
  }
}
