import { OnBehalfOfCredential } from '@azure/identity';
import { AsyncLocalStorage } from 'node:async_hooks';
import { createHash } from 'node:crypto';
import { openSync, closeSync, fsyncSync } from 'node:fs';
import { readFile } from 'node:fs/promises';
import { z } from 'zod';
import { NodeDeskCrossingStore } from './nodeDeskCrossingStore.js';
import type { CallerIdentity } from './nodeDeskPassport.js';

// Keep the user assertion out of the identity, tool arguments, audit and provenance.
const assertions = new AsyncLocalStorage<string>();
export function withPaymentAssertion<T>(token: string, next: () => T) {
  return assertions.run(token, next);
}

const id = z.string().regex(/^[A-Za-z0-9][A-Za-z0-9._:-]{0,95}$/);
const uuid = z.string().uuid();
const amount = z.string().regex(/^(0|[1-9][0-9]{0,14})\.[0-9]{2}$/).refine(v => v !== '0.00');
const routes = ['OPEN_BANKING_QUANTUM', 'KORENET_API_V13'] as const;
export const initiationDescription = 'Request payment approval only. Requires delegated Entra KoreNet.Write and a current account mandate. Use an opaque mandate ID and one UUID per instruction. Never approves, reserves, dispatches or settles funds.';
export const initiationShape = {
  mandateId: id, amount, currency: z.literal('ZAR'), route: z.enum(routes), settlement: z.literal('T+0'),
  reference: id, idempotencyKey: uuid, correlationId: uuid.optional(),
};
export const initiationSpec = {
  desc: initiationDescription,
  props: {
    mandateId: { type: 'string', description: 'Operator-issued mandate for this source and beneficiary' },
    amount: { type: 'string', pattern: '^(0|[1-9][0-9]{0,14})[.][0-9]{2}$' },
    currency: { type: 'string', enum: ['ZAR'] }, route: { type: 'string', enum: [...routes] },
    settlement: { type: 'string', enum: ['T+0'] }, reference: { type: 'string' },
    idempotencyKey: { type: 'string', format: 'uuid' }, correlationId: { type: 'string', format: 'uuid' },
  },
  required: Object.keys(initiationShape).filter(k => k !== 'correlationId'),
};
const input = z.object(initiationShape).strict();
const mandate = z.object({
  mandateId: id, tenantId: uuid, objectId: uuid, debtorAccountId: id, creditorAccountId: id,
  consentId: id, currency: z.literal('ZAR'), maxAmount: amount, routes: z.array(z.enum(routes)).nonempty(),
  expiresAt: z.string().datetime(), enabled: z.literal(true),
}).strict();
const receipt = z.object({
  success: z.literal(true), requestId: uuid, paymentId: z.string().regex(/^ID-[a-fA-F0-9]{32}$/),
  status: z.literal('Pending'), requiredApprovalCount: z.number().int().positive(),
  expiresAt: z.string().datetime(),
});
const hash = (data: unknown) => createHash('sha256').update(JSON.stringify(data)).digest('hex');
const cents = (value: string) => BigInt(value.replace('.', ''));
export const approvalPath = '/api/Approval/delegated-initiation';

async function delegatedToken(tenantId: string, userAssertionToken: string) {
  const clientId = uuid.parse(process.env.ENTRA_CLIENT_ID);
  const file = process.env.AZURE_FEDERATED_TOKEN_FILE;
  const scope = process.env.PAYMENT_APPROVAL_SCOPE;
  if (!file || !scope || !/^api:\/\/[a-zA-Z0-9.-]+\/[a-zA-Z0-9._-]+$/.test(scope)) throw Error();
  const credential = new OnBehalfOfCredential({
    clientId, tenantId, userAssertionToken,
    getAssertion: async () => (await readFile(file, 'utf8')).trim(),
  });
  const result = await credential.getToken(scope, { abortSignal: AbortSignal.timeout(10000) });
  if (!result?.token) throw Error();
  return result.token;
}

// Exchange the verified caller assertion only for the configured read-only
// Payments MCP resource. Never send an inbound gateway bearer to the fleet.
export async function observerAuthorization(caller: CallerIdentity | undefined, url: string) {
  const c = caller?.verifiedClaims;
  const assertion = assertions.getStore();
  const target = process.env.FLEET_MCP_PAYMENTS_URL?.replace(/\/+$/, '');
  const gateway = uuid.safeParse(process.env.ENTRA_CLIENT_ID);
  const payments = uuid.safeParse(process.env.PAYMENTS_MCP_CLIENT_ID);
  if (!gateway.success) throw Error('Payments observer unavailable: invalid or missing ENTRA_CLIENT_ID');
  if (!payments.success) throw Error('Payments observer unavailable: invalid or missing PAYMENTS_MCP_CLIENT_ID');
  const client = gateway.data;
  const audience = payments.data;
  const file = process.env.AZURE_FEDERATED_TOKEN_FILE;
  const now = Math.floor(Date.now() / 1000);
  if (!target || target !== url || !/^https:\/\/[a-z0-9.-]+(:[0-9]+)?\/mcp$/i.test(target) ||
      client.toLowerCase() === audience.toLowerCase() || !file || !assertion || caller?.authenticationMethod !== 'entra-oauth' ||
      !c || c.idtyp === 'app' || !uuid.safeParse(c.oid).success ||
      typeof c.tid !== 'string' || !uuid.safeParse(c.tid).success || c.tid !== process.env.ENTRA_TENANT_ID ||
      typeof c.scp !== 'string' || !c.scp.split(' ').includes('KoreNet.Read') ||
      typeof c.exp !== 'number' || c.exp <= now ||
      (c.nbf !== undefined && (typeof c.nbf !== 'number' || c.nbf > now))) {
    throw Error('Payments observer delegation unavailable');
  }
  try {
    const credential = new OnBehalfOfCredential({
      tenantId: c.tid, clientId: client, userAssertionToken: assertion,
      getAssertion: async () => (await readFile(file, 'utf8')).trim(),
    });
    const token = await credential.getToken('api://' + audience + '/Payments.Read',
      { abortSignal: AbortSignal.timeout(8000) });
    if (!token?.token) throw Error();
    return 'Bearer ' + token.token;
  } catch { throw Error('Payments observer delegation unavailable'); }
}

function deny(code: string): never { throw new Error('PAYMENT_' + code); }

// Only call this after the transport verifies the Entra token. The authority file
// is an operator-managed read-only mount, independent of the writable journal.
export async function initiatePayment(raw: unknown, caller: CallerIdentity | undefined, correlationId: string,
  exchange = delegatedToken, post = fetch) {
  const claims = caller?.verifiedClaims;
  const assertion = assertions.getStore();
  const now = Math.floor(Date.now() / 1000);
  if (caller?.authenticationMethod !== 'entra-oauth' || !claims || !assertion ||
      typeof claims.tid !== 'string' || !uuid.safeParse(claims.tid).success || claims.tid !== process.env.ENTRA_TENANT_ID ||
      typeof claims.oid !== 'string' || !uuid.safeParse(claims.oid).success ||
      typeof claims.scp !== 'string' || !claims.scp.split(' ').includes('KoreNet.Write') ||
      claims.idtyp === 'app' || typeof claims.exp !== 'number' || claims.exp <= now ||
      (claims.nbf !== undefined && (typeof claims.nbf !== 'number' || claims.nbf > now)))
    return deny('DELEGATED_WRITE_REQUIRED');

  const parsed = input.safeParse(raw);
  if (!parsed.success) return deny('INVALID_INSTRUCTION');
  const { mandateId, amount: value, currency, route, settlement, reference, idempotencyKey } = parsed.data;
  const tenantId = claims.tid;
  const objectId = claims.oid;
  const { PAYMENT_MANDATES_FILE: file, PAYMENT_APPROVAL_ORIGIN: origin, PAYMENT_JOURNAL_DIR: directory } = process.env;
  if (!file || !directory || !origin || !/^https:\/\/[a-z0-9.-]+(:[0-9]{1,5})?$/.test(origin))
    return deny('CONFIGURATION_REQUIRED');

  const key = hash(['payments.initiate', tenantId, objectId, idempotencyKey.toLowerCase()]);
  const digest = hash([mandateId, value, currency, route, settlement, reference]);
  const store = new NodeDeskCrossingStore(directory);
  let existing;
  try { existing = store.get(key); } catch { return deny('JOURNAL_UNAVAILABLE'); }
  if (existing) {
    if (existing.digest !== digest) return deny('IDEMPOTENCY_CONFLICT');
    const cached = receipt.safeParse(existing.receipt);
    if (!cached.success) return deny('RECONCILE_BEFORE_RETRY');
    return { ...cached.data, replayed: true, originalCorrelationId: existing.correlationId, dispatched: false };
  }

  async function currentMandate() {
    try {
      const rows = z.array(mandate).parse(JSON.parse(await readFile(file!, 'utf8')));
      const matches = rows.filter(m =>
        m.mandateId === mandateId && m.tenantId === tenantId && m.objectId === objectId);
      if (matches.length !== 1) throw Error();
      return matches[0];
    } catch { return deny('MANDATE_UNAVAILABLE'); }
  }
  const binding = await currentMandate();
  if (Date.parse(binding.expiresAt) <= Date.now() || !binding.routes.includes(route) ||
      binding.currency !== currency || cents(value) > cents(binding.maxAmount) ||
      binding.debtorAccountId === binding.creditorAccountId) return deny('OUTSIDE_MANDATE');

  const { consentId, debtorAccountId, creditorAccountId } = binding;
  const body = { consentId, debtorAccountId, creditorAccountId, amount: value, currency, reference,
    remittanceInformation: JSON.stringify({ requestedRoute: route, requestedSettlement: settlement, mandateId }) };
  let token: string;
  try { token = await exchange(tenantId, assertion); } catch { return deny('DELEGATION_UNAVAILABLE'); }
  // Token exchange may outlive the operator's mandate snapshot.
  if (hash(await currentMandate()) !== hash(binding)) return deny('MANDATE_CHANGED');
  if (!token || Date.parse(binding.expiresAt) <= Date.now() || claims.exp <= Date.now() / 1000)
    return deny('AUTHORITY_EXPIRED');
  function syncJournal() {
    // NodeDeskCrossingStore fsyncs file contents. Persist its rename before
    // sending the request or returning the receipt, including across replicas.
    const fd = openSync(directory!, 'r');
    try { fsyncSync(fd); } finally { closeSync(fd); }
  }
  // Exclusive claim before POST. Ambiguous writes stay claimed even across restarts.
  try { store.create(key, { reference: key, digest, correlationId }); syncJournal(); }
  catch { return deny('CLAIM_FAILED_RECONCILE'); }
  try {
    // Emit the validated decimal literal without a binary floating point conversion.
    const { amount: decimal, ...fields } = body;
    const response = await post(origin + approvalPath, {
      method: 'POST', redirect: 'error', signal: AbortSignal.timeout(15000),
      headers: { Authorization: 'Bearer ' + token, 'Content-Type': 'application/json',
        'X-Correlation-Id': correlationId, 'Idempotency-Key': key },
      body: JSON.stringify(fields).slice(0, -1) + ',"amount":' + decimal + '}',
    });
    if (response.status !== 200) throw Error();
    const result = receipt.parse(await response.json());
    if (Date.parse(result.expiresAt) <= Date.now()) throw Error();
    store.update(key, current => {
      if (current.digest !== digest || current.receipt) throw Error();
      return { ...current, receipt: result };
    });
    syncJournal();
    return { ...result, replayed: false, originalCorrelationId: correlationId, dispatched: false };
  } catch { return deny('RECONCILE_BEFORE_RETRY'); }
}
