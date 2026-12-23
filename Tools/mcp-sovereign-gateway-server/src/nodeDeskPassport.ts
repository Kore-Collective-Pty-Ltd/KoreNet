/** Server-side Node Desk relying party. No bearer, tool argument or connector
 * passport can supply the trust root or an approval. No signing material here. */
import { AsyncLocalStorage } from 'node:async_hooks';
import { createHash, createPublicKey, verify } from 'node:crypto';
import { readFileSync } from 'node:fs';

type RecordValue = Record<string, unknown>;
export type CallerIdentity = {
  authenticatedPrincipal: string;
  authenticationMethod: 'entra-oauth' | 'shared-bearer' | 'none';
  verifiedClaims?: RecordValue;
};
export const callerContext = new AsyncLocalStorage<CallerIdentity>();
type Operation = 'usettl_admit' | 'crossing_create' | 'reservation_create' | 'crossing_match'
  | 'crossing_settle' | 'ledger_post' | 'settlement_register';

const validId = (x: unknown): x is string =>
  typeof x === 'string' && /^[A-Za-z0-9][A-Za-z0-9_.:@-]{0,159}$/.test(x);

function deny(code: string): never {
  throw new Error('NODEDESK_PASSPORT_' + code);
}

function loadAuthority() {
  try {
    // Separate trust and dynamically refreshed entitlement mounts. Re-read
    // on every mutation so a missing, withdrawn or stale snapshot stops writes.
    const publicKey = createPublicKey(readFileSync(process.env.NODEDESK_ISSUER_PEM!));
    if (publicKey.asymmetricKeyType !== 'rsa' ||
        (publicKey.asymmetricKeyDetails?.modulusLength ?? 0) < 2048) throw Error();
    const state = JSON.parse(readFileSync(process.env.NODEDESK_PASSPORT_STATE!, 'utf8'));
    const now = Math.floor(Date.now() / 1000);
    if (!Number.isSafeInteger(state.asOf) || state.asOf > now || now - state.asOf >= 120 ||
        !Array.isArray(state.passports) || !Array.isArray(state.revoked) ||
        !state.revoked.every(validId) || !state.passports.every((p: unknown) => typeof p === 'string')) throw Error();
    return { publicKey, state, now };
  } catch {
    return deny('AUTHORITY_UNAVAILABLE');
  }
}

export function passportStatus() {
  try {
    loadAuthority();
    return { required: true, source: 'PRESENT', authorization: 'CHECKED_PER_WRITE' };
  } catch {
    return { required: true, source: 'UNAVAILABLE', authorization: 'BLOCKED' };
  }
}

function verifyMandate(token: string, publicKey: ReturnType<typeof createPublicKey>): RecordValue | undefined {
  try {
    const parts = token.split('.');
    if (parts.length !== 3 || !parts.every(p => /^[A-Za-z0-9_-]+$/.test(p))) return;
    const [h, p, s] = parts;
    const header = JSON.parse(Buffer.from(h, 'base64url').toString('utf8'));
    if (header.typ !== 'korepassport-nodedesk+jwt' || header.alg !== 'RS256' ||
        Object.keys(header).some(k => !['typ', 'alg', 'kid'].includes(k))) return;
    if (!verify('RSA-SHA256', Buffer.from(h + '.' + p), publicKey, Buffer.from(s, 'base64url'))) return;
    const data = JSON.parse(Buffer.from(p, 'base64url').toString('utf8'));
    if (data && typeof data === 'object' && !Array.isArray(data)) return data;
  } catch { /* No raw mandate data in errors. */ }
  return;
}

export function requireDeskPassport(operation: Operation, selected: RecordValue, subject: RecordValue) {
  const caller = callerContext.getStore();
  const identity = caller?.verifiedClaims;
  const tenant = process.env.ENTRA_TENANT_ID;
  const client = identity?.azp ?? identity?.appid;
  if (caller?.authenticationMethod !== 'entra-oauth' || !identity || !validId(tenant) ||
      identity.tid !== tenant || !validId(identity.oid) || !validId(client) ||
      typeof identity.scp !== 'string' || !identity.scp.split(/\s+/).includes('KoreNet.Write')) {
    return deny('DELEGATED_WRITE_REQUIRED');
  }
  const { publicKey, state, now } = loadAuthority();
  if (typeof identity.exp !== 'number' || identity.exp <= now ||
      (identity.nbf !== undefined && (typeof identity.nbf !== 'number' || identity.nbf > now))) return deny('EXPIRED');
  const financial = subject.financial === true;
  const from = subject.fromBank;
  const to = subject.toBank;
  if (!validId(from) || !validId(to) || !validId(subject.reference)) return deny('INVALID_SUBJECT');
  if (financial) {
    if (typeof subject.currency !== 'string' || !/^[A-Z]{3}$/.test(subject.currency) ||
        typeof subject.minorUnits !== 'string' || !/^[1-9][0-9]*$/.test(subject.minorUnits)) return deny('INVALID_SUBJECT');
    if (!Array.isArray(subject.legs) || subject.legs.length === 0 ||
        subject.legs.some((leg: RecordValue) => !leg || leg.currency !== subject.currency ||
          (leg.type === 'DEBIT' ? leg.bankNodeId !== from : leg.type !== 'CREDIT' || leg.bankNodeId !== to))) {
      return deny('LEG_OUTSIDE_CORRIDOR');
    }
  }
  const matches = [];
  for (const token of state.passports as string[]) {
    const m = verifyMandate(token, publicKey);
    if (!m || m.iss !== 'korenet/korepassport' || m.aud !== 'korenet/node-desk' ||
        m.tid !== tenant || m.oid !== identity.oid || m.azp !== client || !validId(m.sub) ||
        !validId(m.passportId) || !validId(m.jti) || m.status !== 'ACTIVE' ||
        state.revoked.includes(m.passportId) || state.revoked.includes(m.jti) ||
        typeof m.iat !== 'number' || typeof m.nbf !== 'number' || typeof m.exp !== 'number' ||
        ![m.iat, m.nbf, m.exp].every(Number.isSafeInteger) || m.iat > now || m.nbf < m.iat ||
        m.nbf > now || m.exp <= now || m.exp - m.iat > 300 || m.iat > state.asOf ||
        !Array.isArray(m.allowedRails) || !m.allowedRails.includes('USETTL') ||
        m.policyRevision !== selected.policyRevision || m.scope !== 'MEMBER_LEDGER_ONLY' ||
        !Array.isArray(m.grants)) continue;
    const legs = financial ? subject.legs as RecordValue[] : [];
    const ok = m.grants.some(g => g && g.operation === 'nodedesk.' + operation &&
      g.network === selected.network && g.pipeline === selected.pipeline &&
      g.engine === selected.engine && g.mode === selected.settlementMode &&
      g.fromBank === from && g.toBank === to && g.reference === subject.reference &&
      Array.isArray(g.legAccounts) && g.legAccounts.length === legs.length &&
      legs.every((leg, i) => typeof leg.accountId === 'string' && leg.accountId === g.legAccounts[i]) &&
      (financial ? g.currency === subject.currency && typeof g.maxMinorUnits === 'string' &&
        /^[1-9][0-9]*$/.test(g.maxMinorUnits) && BigInt(g.maxMinorUnits) >= BigInt(String(subject.minorUnits))
        : g.currency === null && g.maxMinorUnits === '0'));
    if (ok) matches.push(m);
  }
  if (matches.length !== 1) return deny('NO_UNIQUE_ACTIVE_MANDATE');
  const grant = matches[0];
  // Evidence only. The digest is never accepted as an authority credential.
  return {
    operation: 'nodedesk.' + operation, policyRevision: selected.policyRevision,
    mandateDigest: createHash('sha256').update(JSON.stringify([
      grant.iss, grant.tid, grant.oid, grant.azp, grant.sub, grant.passportId, grant.jti,
    ])).digest('hex'),
  };
}
