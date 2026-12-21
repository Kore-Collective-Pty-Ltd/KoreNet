import { createHash } from 'node:crypto';
import { appendFileSync, closeSync, existsSync, fsyncSync, mkdirSync, openSync, readFileSync, rmdirSync } from 'node:fs';
import { join } from 'node:path';

export type RecordValue = Record<string, unknown>;

export interface NormalizedAmount {
  amount: string;
  minorUnits: string;
}

export interface ValidatedLeg {
  legId: string;
  type: 'DEBIT' | 'CREDIT';
  bankNodeId: string;
  accountId: string;
  amount: string;
  minorUnits: string;
  currency: string;
  channel?: string;
  narrative?: string;
}

export interface FinancialCrossingDetails {
  financial: true;
  amount: string;
  minorUnits: string;
  currency: string;
  sourceAccount?: string;
  treasuryAccount?: string;
  nostroMirrorAccount?: string;
  beneficiaryName?: string;
  beneficiaryAccount?: string;
  beneficiaryBank?: string;
  beneficiaryBic?: string;
  settlementMode: 'unified' | 'slt' | 'dlt-broadcast';
  reservationReference?: string;
  legs: ValidatedLeg[];
}

export function normalizeAmount(value: unknown, field = 'amount'): NormalizedAmount {
  if (value === undefined || value === null) throw new Error(`${field} is required`);
  const raw = String(value).trim().replace(/,/g, '');
  if (!/^\d+(?:\.\d{1,2})?$/.test(raw)) throw new Error(`${field} must be a positive decimal with at most two fraction digits`);
  const [whole, fraction = ''] = raw.split('.');
  const minor = BigInt(whole) * 100n + BigInt((fraction + '00').slice(0, 2));
  if (minor <= 0n) throw new Error(`${field} must be greater than zero`);
  return { amount: `${(minor / 100n).toString()}.${String(minor % 100n).padStart(2, '0')}`, minorUnits: minor.toString() };
}

export function normalizeCurrency(value: unknown): string {
  const currency = String(value ?? '').trim().toUpperCase();
  if (!/^[A-Z]{3}$/.test(currency)) throw new Error('currency must be an ISO-4217 alphabetic code');
  return currency;
}

export function requiredString(value: unknown, field: string, maxLength = 256): string {
  const text = String(value ?? '').trim();
  if (!text || text.length > maxLength) throw new Error(`${field} is required and must be at most ${maxLength} characters`);
  return text;
}

export function optionalString(value: unknown, field: string, maxLength = 256): string | undefined {
  if (value === undefined || value === null || value === '') return undefined;
  const text = String(value).trim();
  if (!text || text.length > maxLength) throw new Error(`${field} must be at most ${maxLength} characters`);
  return text;
}

function amountFromMinor(minorUnits: bigint): string {
  return `${(minorUnits / 100n).toString()}.${String(minorUnits % 100n).padStart(2, '0')}`;
}

function validateLeg(raw: unknown, index: number, currency: string): ValidatedLeg {
  if (!raw || typeof raw !== 'object' || Array.isArray(raw)) throw new Error(`legs[${index}] must be an object`);
  const leg = raw as Record<string, unknown>;
  const type = String(leg['type'] ?? '').trim().toUpperCase();
  if (type !== 'DEBIT' && type !== 'CREDIT') throw new Error(`legs[${index}].type must be DEBIT or CREDIT`);
  const amount = normalizeAmount(leg['amount'], `legs[${index}].amount`);
  const legCurrency = normalizeCurrency(leg['currency'] ?? currency);
  if (legCurrency !== currency) throw new Error(`legs[${index}].currency must match the crossing currency`);
  return {
    legId: optionalString(leg['legId'], `legs[${index}].legId`, 128) ?? `LEG-${index + 1}`,
    type,
    bankNodeId: requiredString(leg['bankNodeId'] ?? leg['bank'], `legs[${index}].bankNodeId`, 128),
    accountId: requiredString(leg['accountId'] ?? leg['account'], `legs[${index}].accountId`, 128),
    amount: amount.amount,
    minorUnits: amount.minorUnits,
    currency: legCurrency,
    channel: optionalString(leg['channel'], `legs[${index}].channel`, 64)?.toUpperCase(),
    narrative: optionalString(leg['narrative'], `legs[${index}].narrative`, 512),
  };
}

export function validateFinancialCrossing(args: Record<string, unknown>, fromBank: string, toBank: string): FinancialCrossingDetails | { financial: false } {
  const hasFinancialInput = ['amount', 'currency', 'sourceAccount', 'treasuryAccount', 'nostroMirrorAccount', 'beneficiaryAccount', 'legs']
    .some(key => args[key] !== undefined && args[key] !== null && args[key] !== '');
  if (!hasFinancialInput) return { financial: false };
  const amount = normalizeAmount(args['amount']);
  const currency = normalizeCurrency(args['currency']);
  const settlementModeRaw = String(args['settlementMode'] ?? 'unified').trim().toLowerCase();
  if (!['unified', 'slt', 'dlt-broadcast'].includes(settlementModeRaw)) throw new Error('settlementMode must be unified, slt or dlt-broadcast');
  const beneficiary = (args['beneficiary'] && typeof args['beneficiary'] === 'object' && !Array.isArray(args['beneficiary']))
    ? args['beneficiary'] as Record<string, unknown>
    : {};
  let legs: ValidatedLeg[];
  if (args['legs'] !== undefined) {
    if (!Array.isArray(args['legs']) || args['legs'].length < 1 || args['legs'].length > 16) throw new Error('legs must contain between 1 and 16 entries');
    legs = args['legs'].map((leg, index) => validateLeg(leg, index, currency));
  } else {
    const sourceAccount = requiredString(args['sourceAccount'] ?? args['treasuryAccount'], 'sourceAccount or treasuryAccount', 128);
    const mirrorAccount = requiredString(args['nostroMirrorAccount'] ?? args['targetAccount'], 'nostroMirrorAccount or targetAccount', 128);
    legs = [
      { legId: 'LEG-1', type: 'DEBIT', bankNodeId: fromBank, accountId: sourceAccount, amount: amount.amount, minorUnits: amount.minorUnits, currency, channel: 'NODE_DESK', narrative: 'source treasury debit leg' },
      { legId: 'LEG-2', type: 'CREDIT', bankNodeId: toBank, accountId: mirrorAccount, amount: amount.amount, minorUnits: amount.minorUnits, currency, channel: 'NOSTRO_MIRROR', narrative: 'nostro mirror credit leg' },
    ];
  }
  const debitTotal = legs.filter(leg => leg.type === 'DEBIT').reduce((sum, leg) => sum + BigInt(leg.minorUnits), 0n);
  const creditTotal = legs.filter(leg => leg.type === 'CREDIT').reduce((sum, leg) => sum + BigInt(leg.minorUnits), 0n);
  const expected = BigInt(amount.minorUnits);
  if (debitTotal !== expected || creditTotal !== expected) {
    throw new Error(`DEBIT and CREDIT leg totals must each equal ${amount.amount} ${currency}; got debit ${amountFromMinor(debitTotal)} and credit ${amountFromMinor(creditTotal)}`);
  }
  return {
    financial: true,
    amount: amount.amount,
    minorUnits: amount.minorUnits,
    currency,
    sourceAccount: optionalString(args['sourceAccount'], 'sourceAccount', 128),
    treasuryAccount: optionalString(args['treasuryAccount'], 'treasuryAccount', 128),
    nostroMirrorAccount: optionalString(args['nostroMirrorAccount'] ?? args['targetAccount'], 'nostroMirrorAccount', 128),
    beneficiaryName: optionalString(args['beneficiaryName'] ?? beneficiary['name'], 'beneficiaryName', 256),
    beneficiaryAccount: optionalString(args['beneficiaryAccount'] ?? beneficiary['accountNumber'] ?? beneficiary['account'], 'beneficiaryAccount', 128),
    beneficiaryBank: optionalString(args['beneficiaryBank'] ?? beneficiary['bank'], 'beneficiaryBank', 256),
    beneficiaryBic: optionalString(args['beneficiaryBic'] ?? beneficiary['bic'], 'beneficiaryBic', 32),
    settlementMode: settlementModeRaw as 'unified' | 'slt' | 'dlt-broadcast',
    reservationReference: optionalString(args['reservationReference'], 'reservationReference', 256),
    legs,
  };
}

export function postingIdFor(scope: string): string {
  return `POST-${createHash('sha256').update(scope).digest('hex').slice(0, 24).toUpperCase()}`;
}

export function ledgerEntry(input: {
  reference: string;
  postingId: string;
  bankNodeId: string;
  accountId: string;
  entryType: string;
  amount: string;
  minorUnits: string;
  currency: string;
  correlationId: string;
  crossingReference?: string;
  reservationReference?: string;
  channel?: string;
  narrative?: string;
  sourcePostingId?: string;
}): RecordValue {
  return {
    reference: input.reference,
    postingId: input.postingId,
    bankNodeId: input.bankNodeId,
    accountId: input.accountId,
    entryType: input.entryType,
    amount: input.amount,
    minorUnits: input.minorUnits,
    currency: input.currency,
    crossingReference: input.crossingReference ?? null,
    reservationReference: input.reservationReference ?? null,
    channel: input.channel ?? null,
    narrative: input.narrative ?? null,
    sourcePostingId: input.sourcePostingId ?? null,
    evidenceClass: 'MEMBER_LEDGER_LOCAL_ONLY',
    bankPostingStatus: 'NOT_SUBMITTED',
    beneficiaryCreditEvidence: 'NOT_PRESENT',
    openedAt: new Date().toISOString(),
    correlationId: input.correlationId,
  };
}

export function redactAccountsDeep<T>(value: T): T {
  if (Array.isArray(value)) return value.map(item => redactAccountsDeep(item)) as T;
  if (!value || typeof value !== 'object') return value;
  const clone: Record<string, unknown> = {};
  for (const [key, child] of Object.entries(value as Record<string, unknown>)) {
    const lowered = key.toLowerCase();
    const sensitive = ['accountnumber', 'accountid', 'sourceaccount', 'treasuryaccount', 'nostromirroraccount', 'targetaccount', 'beneficiaryaccount'].includes(lowered);
    clone[key] = sensitive && typeof child === 'string' && child.length > 4
      ? `${'*'.repeat(Math.max(4, child.length - 4))}${child.slice(-4)}`
      : redactAccountsDeep(child);
  }
  return clone as T;
}

export function appendNodeDeskAudit(directory: string | undefined, event: RecordValue): RecordValue {
  if (!directory || !existsSync(directory)) throw new Error('Node Desk durable audit store is unavailable');
  const path = join(directory, 'node-desk-audit.jsonl');
  const lock = join(directory, 'node-desk-audit.lock');
  try {
    mkdirSync(lock);
  } catch (error) {
    if ((error as NodeJS.ErrnoException).code === 'EEXIST') throw new Error('Node Desk audit publication locked; reconciliation required');
    throw error;
  }
  let writeStarted = false;
  let published = false;
  try {
    let sequence = 0;
    let previousHash = 'GENESIS';
    if (existsSync(path)) {
      const lines = readFileSync(path, 'utf8').split(/\r?\n/).filter(Boolean);
      sequence = lines.length;
      if (lines.length) {
        const last = lines[lines.length - 1];
        previousHash = createHash('sha256').update(last).digest('hex');
      }
    }
    const entry = {
      sequence,
      previousHash,
      timestampUtc: new Date().toISOString(),
      ...event,
    };
    const line = JSON.stringify(entry);
    const fd = openSync(path, 'a', 0o600);
    try {
      writeStarted = true;
      appendFileSync(fd, line + '\n', 'utf8');
      fsyncSync(fd);
      published = true;
    } finally {
      closeSync(fd);
    }
    return { ...entry, entryHash: createHash('sha256').update(line).digest('hex') };
  } finally {
    if (published || !writeStarted) rmdirSync(lock);
  }
}
