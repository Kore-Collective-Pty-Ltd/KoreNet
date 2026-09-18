import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { z } from 'zod';
import { allowedEntry } from '../scripts/verify-package.mjs';
import { collectPackageFiles } from '../scripts/package.mjs';
import { fileURLToPath } from 'node:url';

const path = 'config/internal-deployment-handoff.json';
const handoff = JSON.parse(readFileSync(new URL(`../${path}`, import.meta.url), 'utf8'));
const origin = 'https://onboarding.korenet.cloud';
const nullFields = keys => z.strictObject(Object.fromEntries(keys.map(key => [key, z.null()])));
const schema = z.strictObject({
  schema: z.literal('korenet.kyc.internal-deployment-handoff/v1'),
  status: z.literal('PREPARATION_ONLY'), basePlatform: z.literal('KoreVaults'), workspace: z.literal('KoreKYC'),
  mode: z.literal('OMEGA_FULL'), profile: z.literal('OMEGAFINAL'), scope: z.literal('INTERNAL_ACCEPTANCE_SYNTHETIC_DATA_ONLY'),
  execute: z.literal(false), deploymentPerformed: z.literal(false), identityChangesAuthorized: z.literal(false),
  realCustomerDataAllowed: z.literal(false),
  destination: z.strictObject({ origin: z.literal(origin), disposition: z.literal('PROPOSED_NOT_PROVISIONED'),
    originApproved: z.literal(false),
    dnsVerified: z.literal(false), tlsVerified: z.literal(false), ingressOwnershipVerified: z.literal(false), internalAccessVerified: z.literal(false) }),
  proposedSettings: z.strictObject({
    korevaults: z.strictObject({ KOREVAULTS_KYC_ORIGIN: z.literal(origin) }),
    korekyc: z.strictObject({ KYC_WEB_REDIRECT_URI: z.literal(`${origin}/auth/callback`), KYC_ALLOWED_ORIGINS: z.literal(`${origin},https://localhost`) }),
  }),
  unresolvedInputs: nullFields(['KYC_OIDC_ISSUER', 'KYC_OIDC_JWKS_URI', 'KYC_API_AUDIENCE', 'KYC_TENANT_ID',
    'KYC_PUBLIC_CLIENT_ID', 'KYC_OIDC_SCOPE', 'KYC_DATA_DIRECTORY', 'KYC_DATA_KEY_FILE', 'KYC_PRIVACY_NOTICE_FILE',
    'KYC_PRIVACY_NOTICE_VERSION', 'KYC_RETENTION_DAYS', 'KYC_SERVICEBUS_NAMESPACE', 'immutableImageDigest',
    'deploymentTarget', 'internalAccessPolicyReference', 'rollbackReference', 'approvedRunbookId']),
  disabledIntegrations: nullFields(['KYC_VERIFICATION_ENDPOINT', 'KYC_VERIFICATION_PROVIDER', 'KYC_VERIFICATION_SCOPE', 'KYC_FANOUT_TOPICS']),
  acceptanceRequirements: z.array(z.string().min(1)).min(10), sourceReferences: z.array(z.string().min(1)).min(6),
});

test('internal handoff records proposed settings and unresolved inputs without execution authority', () => {
  assert.doesNotThrow(() => schema.parse(handoff));
  const runtime = readFileSync(new URL('../server/index.mjs', import.meta.url), 'utf8');
  for (const key of Object.keys(handoff.unresolvedInputs).filter(key => key.startsWith('KYC_'))) {
    assert.ok(runtime.includes(`env.${key}`), `Unknown runtime setting: ${key}`);
  }
});

test('handoff cannot silently become executable, real-data-enabled or provisioned', () => {
  for (const field of ['execute', 'deploymentPerformed', 'identityChangesAuthorized', 'realCustomerDataAllowed']) {
    assert.equal(schema.safeParse({ ...handoff, [field]: true }).success, false);
  }
  assert.equal(schema.safeParse({ ...handoff, command: 'deploy' }).success, false);
  assert.equal(schema.safeParse({ ...handoff, destination: { ...handoff.destination, originApproved: true } }).success, false);
  assert.equal(schema.safeParse({ ...handoff, destination: { ...handoff.destination, origin: 'https://kyc.korenet.cloud' } }).success, false);
  assert.equal(schema.safeParse({ ...handoff, destination: { ...handoff.destination, dnsVerified: true } }).success, false);
  assert.equal(schema.safeParse({ ...handoff, unresolvedInputs: { ...handoff.unresolvedInputs, KYC_DATA_KEY_FILE: 'invented' } }).success, false);
});

test('candidate proposal keeps all origin examples aligned without claiming transport acceptance', () => {
  assert.equal(handoff.proposedSettings.korevaults.KOREVAULTS_KYC_ORIGIN, handoff.destination.origin);
  assert.equal(handoff.proposedSettings.korekyc.KYC_WEB_REDIRECT_URI, `${handoff.destination.origin}/auth/callback`);
  assert.deepEqual(handoff.proposedSettings.korekyc.KYC_ALLOWED_ORIGINS.split(','), [handoff.destination.origin, 'https://localhost']);
  for (const field of ['originApproved', 'dnsVerified', 'tlsVerified', 'ingressOwnershipVerified', 'internalAccessVerified']) {
    assert.equal(handoff.destination[field], false);
  }
  assert.ok(handoff.acceptanceRequirements.some(requirement => requirement.startsWith('PRESERVE EXISTING SERVICE:')));
});

test('proposal ships only as source documentation and is not runtime configuration', async () => {
  assert.equal(allowedEntry('source', path), true);
  assert.equal(allowedEntry('runtime', path), false);
  const root = fileURLToPath(new URL('..', import.meta.url));
  assert.ok((await collectPackageFiles(root, 'source')).has(path));
  assert.equal((await collectPackageFiles(root, 'runtime')).has(path), false);
  assert.equal((await collectPackageFiles(root, 'web')).has(path), false);
  for (const file of ['index.mjs', 'app.mjs', 'verification-cases.mjs']) {
    assert.equal(readFileSync(new URL(`../server/${file}`, import.meta.url), 'utf8').includes('internal-deployment-handoff'), false);
  }
});