const { generateKeyPairSync, sign, createHash } = require('node:crypto');
const fs = require('node:fs');
const path = require('node:path');

function deskFixture(dir, reference, legs, member = 'capitec') {
  const { privateKey, publicKey } = generateKeyPairSync('rsa', { modulusLength: 2048 });
  process.env.NODEDESK_ISSUER_PEM = path.join(dir, 'test-issuer.pem');
  process.env.NODEDESK_PASSPORT_STATE = path.join(dir, 'test-state.json');
  fs.writeFileSync(process.env.NODEDESK_ISSUER_PEM, publicKey.export({ format: 'pem', type: 'spki' }));
  const now = Math.floor(Date.now() / 1000);
  const tid = process.env.ENTRA_TENANT_ID = 'fixture-tenant';
  const actor = { tid, oid: 'fixture-object', azp: 'fixture-client', scp: 'KoreNet.Write', exp: now + 240 };
  const caller = { authenticationMethod: 'entra-oauth', authenticatedPrincipal: 'test', verifiedClaims: actor };
  const route = JSON.parse(process.env.KORENET_NATIVE_POLICY).allowedCombinations[0];
  const policyRevision = createHash('sha256').update(process.env.KORENET_NATIVE_POLICY).digest('hex').slice(0, 12);
  const claims = {
    tid, oid: actor.oid, azp: actor.azp, iss: 'korenet/korepassport', aud: 'korenet/node-desk',
    iat: now, nbf: now, exp: now + 180, sub: 'test-koreid', passportId: 'test-passport',
    status: 'ACTIVE', jti: 'fixture-mandate', scope: 'MEMBER_LEDGER_ONLY', allowedRails: ['USETTL'],
    policyRevision,
    grants: ['crossing_create', 'reservation_create', 'crossing_match', 'crossing_settle', 'settlement_register']
      .map(action => ({ ...route, operation: 'nodedesk.' + action, reference,
        fromBank: member, toBank: member, currency: 'ZAR', maxMinorUnits: '777777777',
        legAccounts: legs.map(leg => leg.accountId) })),
  };
  const enc = x => Buffer.from(JSON.stringify(x)).toString('base64url');
  function write(overrides = {}, state = {}, header = {}) {
    const input = enc({ alg: 'RS256', typ: 'korepassport-nodedesk+jwt', ...header }) + '.' + enc({ ...claims, ...overrides });
    const token = input + '.' + sign('RSA-SHA256', Buffer.from(input), privateKey).toString('base64url');
    fs.writeFileSync(process.env.NODEDESK_PASSPORT_STATE, JSON.stringify({
      asOf: now, passports: [token], revoked: [], ...state,
    }));
    return token;
  }
  write();
  return { caller, claims, write, now };
}
module.exports = { deskFixture };
