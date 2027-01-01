import { createHash, createPublicKey, verify } from 'node:crypto';
import { readFileSync } from 'node:fs';
import { request } from 'node:https';
import { join } from 'node:path';
import { v5 } from 'uuid';
import { z } from 'zod';

export const PAYMENT_ID = 'RB-USETTL-PAYMENT-EXECUTE-001';
const id = z.string().regex(/^[A-Za-z0-9][A-Za-z0-9._:-]{0,127}$/);
const hash = z.string().regex(/^[a-f0-9]{64}$/);
const uuid = z.string().uuid();
const sha = (value: string | Buffer) => createHash('sha256').update(value).digest('hex');
const parametersSchema = z.object({
  tenantId: uuid, operatorId: uuid, crossingReference: id, registrationReference: id,
  amount: z.string().regex(/^(0|[1-9][0-9]{0,11})\.\d{2}$/), currency: z.literal('EUR'),
  instructionSha256: hash, releaseSha256: hash, execute: z.literal(true),
  executionFlag: z.literal(true), dryRun: z.literal(false),
  executionIntentObject: z.object({ action: z.literal('USETTL_UNIFIED'), correlationId: uuid }).strict(),
}).strict();
const bic = z.string().regex(/^[A-Z]{6}[A-Z0-9]{2}([A-Z0-9]{3})?$/);
const pair = z.tuple([id, id, bic]);
const name = z.string().trim().min(1).max(256).regex(/^[^\x00-\x1F\x7F]+$/);
const releaseSchema = z.object({
  issuer: z.literal('korenet/treasury'), audience: z.literal(PAYMENT_ID),
  tenantId: uuid, operatorId: uuid, crossingReference: id, registrationReference: id,
  correlationId: uuid, issuedAt: z.number().int(), expiresAt: z.number().int(),
  route: z.literal('USETTL_UNIFIED'), source: pair, destination: pair,
  sourceAccount: id, sourceVaultId: id, sourceName: name, sourceBank: name, sourceAddress: name,
  beneficiaryName: name, beneficiaryAccount: z.string().regex(/^[A-Z0-9]{15,34}$/), beneficiaryBank: name,
  currency: z.literal('EUR'), minorUnits: z.string().regex(/^[1-9][0-9]{0,13}$/), reservationReference: id,
  accountStatus: z.literal('ACTIVE'), accountReceipt: id, pairingReceipt: id,
  connectivityVerified: z.literal(true), payeeMatch: z.literal(true), complianceCleared: z.literal(true),
  treasuryQuorumReceipt: id, bankHoldReceipt: id, bankHoldMinorUnits: z.string(),
  bankHoldExpiresAt: z.number().int(), fundsReserved: z.literal(true),
}).strict();

function validIban(value: string) {
  if (!/^[A-Z]{2}[0-9]{2}/.test(value)) return false;
  const digits = (value.slice(4) + value.slice(0, 4)).replace(/[A-Z]/g, a => String(a.charCodeAt(0) - 55));
  return BigInt(digits) % 97n === 1n;
}

// Only the independently signed treasury release contains bank details.
// Neither the RPC parameters nor the executor's result contains those details.
export function verifyPaymentRelease(raw: Buffer, signature: Buffer, publicPem: Buffer,
  parameters: unknown, correlationId: string, tenant: string, now: number) {
  const p = parametersSchema.parse(parameters);
  const key = createPublicKey(publicPem);
  if (key.asymmetricKeyType !== 'rsa' || (key.asymmetricKeyDetails?.modulusLength ?? 0) < 2048 ||
      sha(raw) !== p.releaseSha256 || !verify('RSA-SHA256', raw, key, signature))
    throw Error('INVALID_TREASURY_RELEASE');
  const r = releaseSchema.parse(JSON.parse(raw.toString('utf8')));
  const digest = sha(JSON.stringify([r.source, r.destination, r.sourceAccount, r.beneficiaryName,
    r.beneficiaryAccount, r.minorUnits, r.currency, r.reservationReference]));
  if (p.tenantId !== tenant || r.tenantId !== tenant || r.operatorId !== p.operatorId ||
      r.crossingReference !== p.crossingReference || r.registrationReference !== p.registrationReference ||
      p.executionIntentObject.correlationId !== correlationId || r.correlationId !== correlationId ||
      correlationId !== v5(PAYMENT_ID + '/' + p.crossingReference, tenant) || digest !== p.instructionSha256 ||
      p.amount.replace('.', '').replace(/^0+/, '') !== r.minorUnits || p.currency !== r.currency ||
      r.issuedAt > now || r.expiresAt <= now || r.expiresAt - r.issuedAt > 120 ||
      r.bankHoldExpiresAt < r.expiresAt || r.bankHoldMinorUnits !== r.minorUnits ||
      !validIban(r.beneficiaryAccount)) throw Error('PAYMENT_SCOPE_OR_HOLD_INVALID');
  return { p, r };
}

function submitOnce(body: string, correlationId: string): Promise<string> {
  const url = new URL(process.env.UNIFIED_PAYMENT_API_ORIGIN!);
  if (url.protocol !== 'https:' || url.username || url.password || url.pathname !== '/' || url.search || url.hash)
    throw Error('INVALID_PAYMENT_ORIGIN');
  const token = readFileSync(process.env.UNIFIED_PAYMENT_TOKEN_FILE!, 'utf8').trim();
  if (!token) throw Error('MISSING_PAYMENT_IDENTITY');
  return new Promise((resolve, reject) => {
    const req = request(new URL('/api/universal/settlement', url), {
      method: 'POST', agent: false, rejectUnauthorized: true, minVersion: 'TLSv1.3',
      cert: readFileSync(process.env.UNIFIED_PAYMENT_CERT_FILE!),
      key: readFileSync(process.env.UNIFIED_PAYMENT_KEY_FILE!),
      ca: readFileSync(process.env.UNIFIED_PAYMENT_CA_FILE!),
      signal: AbortSignal.timeout(15000),
      headers: { Authorization: 'Bearer ' + token, 'Content-Type': 'application/json',
        'X-Correlation-Id': correlationId, 'Idempotency-Key': correlationId },
    }, res => {
      let response = '';
      res.on('error', reject).setEncoding('utf8');
      res.on('data', chunk => { response += chunk; if (response.length > 1048576) res.destroy(Error('OVERSIZE')); });
      res.on('end', () => res.statusCode === 200 ? resolve(response) : reject(Error('PAYMENT_HTTP')));
    });
    req.on('error', reject).end(body);
  });
}

export function acceptedPayment(raw: string, correlationId: string, p: z.infer<typeof parametersSchema>) {
  // A request for production cannot establish the response environment.
  const flags = {
    shadow: z.literal(false).optional(), simulated: z.literal(false).optional(),
    simulation: z.literal(false).optional(), dryRun: z.literal(false).optional(),
    mock: z.literal(false).optional(), sandbox: z.literal(false).optional(),
    mode: z.literal('PRODUCTION').optional(),
  };
  const ack = z.object({ ...flags, mode: z.literal('PRODUCTION'), success: z.literal(true), koreId: z.literal(correlationId),
    escrow: z.object({ ...flags, success: z.literal(true), uetr: uuid, escrowId: id }),
    settlement: z.object({ ...flags, status: z.string().min(1), errors: z.array(z.unknown()).max(0).nullish() }),
  }).parse(JSON.parse(raw));
  if (!/^(ACCEPTED|SUBMITTED|PENDING|PROCESSING|SETTLED|COMPLETED)$/i.test(ack.settlement.status) ||
      /^0{8}-0{4}-0{4}-0{4}-0{12}$/.test(ack.escrow.uetr)) throw Error('UNVERIFIED_RECEIPT');
  return { mode: ack.mode, status: 'ACCEPTED' as const, runbookId: PAYMENT_ID, correlationId,
    executedAt: new Date().toISOString(), uetr: ack.escrow.uetr, receiptSha256: sha(raw),
    instructionSha256: p.instructionSha256, releaseSha256: p.releaseSha256,
    bankPostingVerified: false, finalityVerified: false };
}

export async function executeUnifiedPayment(parameters: unknown, correlationId: string, tenant: string) {
  if (process.env.UNIFIED_PAYMENT_ENABLED !== 'true') throw Error('PAYMENT_DISABLED');
  let verified: ReturnType<typeof verifyPaymentRelease>;
  try {
    const file = join(process.env.UNIFIED_PAYMENT_RELEASE_DIR!, uuid.parse(correlationId));
    verified = verifyPaymentRelease(readFileSync(file + '.json'), readFileSync(file + '.sig'),
      readFileSync(process.env.UNIFIED_PAYMENT_ISSUER_PEM!), parameters, correlationId, tenant,
      Math.floor(Date.now() / 1000));
  } catch { throw Error('PAYMENT_RELEASE_REJECTED'); }
  const { p, r } = verified;
  const amount = Number(r.minorUnits) / 100;
  if (amount.toFixed(2).replace('.', '').replace(/^0+/, '') !== r.minorUnits) throw Error('INVALID_AMOUNT');
  const body = JSON.stringify({
    transactionType: 'ESCROW_SETTLEMENT', workflow: 'UNIFIED_SETTLEMENT', mode: 'PRODUCTION',
    koreId: correlationId, amount, currency: r.currency, purpose: 'USETTL ' + r.crossingReference,
    sourceVaultId: r.sourceVaultId,
    orderingCustomer: { account: r.sourceAccount, swift: r.source[2], name: r.sourceName,
      bank: r.sourceBank, address: r.sourceAddress },
    beneficiary: { accountName: r.beneficiaryName, accountNumber: r.beneficiaryAccount,
      swiftCode: r.destination[2], bankName: r.beneficiaryBank, currency: r.currency },
  });
  try {
    return acceptedPayment(await submitOnce(body, correlationId), correlationId, p);
  } catch { throw Error('PAYMENT_OUTCOME_UNKNOWN_RECONCILE_ORIGINAL_CORRELATION'); }
}
