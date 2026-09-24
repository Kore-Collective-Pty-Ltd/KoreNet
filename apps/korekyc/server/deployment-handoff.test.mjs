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
  identityProvisioning: z.strictObject({
    status: z.literal('INTENT_ACCEPTED_EXECUTION_PENDING'), ownerInstruction: z.literal('continue'), date: z.literal('2026-09-22'),
    scope: z.literal('DEDICATED_API_AND_PUBLIC_CLIENT_REGISTRATIONS_ONLY'),
    proposedRunbookId: z.literal('RB-KOREKYC-ENTRA-REGISTRATION-001'), registeredRunbookVerified: z.literal(false),
    tenantId: z.literal('c44685be-fd01-4433-a3b6-c46d3e11b82c'), signInAudience: z.literal('AzureADMyOrg'),
    api: z.strictObject({ displayName: z.literal('KoreKYC API'), accessTokenVersion: z.literal(2),
      delegatedScope: z.literal('Kyc.Access'), consentType: z.literal('Admin'),
      roles: z.tuple([z.literal('Kyc.Applicant'), z.literal('Kyc.Reviewer')]), roleMemberTypes: z.tuple([z.literal('User')]) }),
    publicClient: z.strictObject({ displayName: z.literal('KoreKYC Web and Android'),
      flow: z.literal('AUTHORIZATION_CODE_PKCE_S256'), spaRedirectUri: z.literal(`${origin}/auth/callback`),
      nativeRedirectUri: z.literal('cloud.korenet.korekyc://callback'), implicitGrantEnabled: z.literal(false), clientSecretsAllowed: z.literal(false) }),
    servicePrincipals: z.strictObject({ createForDedicatedApplicationsOnly: z.literal(true), appRoleAssignmentRequired: z.literal(true) }),
    excludedActions: z.tuple([z.literal('USER_OR_GROUP_ASSIGNMENTS'), z.literal('ADMIN_OR_USER_CONSENT_GRANTS'),
      z.literal('APPLICATION_PERMISSION_GRANTS'), z.literal('CLIENT_PREAUTHORIZATION'), z.literal('CREDENTIAL_CREATION'),
      z.literal('SHARED_APPLICATION_CHANGES'), z.literal('INFRASTRUCTURE_OR_APPLICATION_DEPLOYMENT')]),
    executionRequirements: z.array(z.string().min(1)).min(7),
  }),
  destination: z.strictObject({ origin: z.literal(origin), disposition: z.literal('SELECTED_NOT_PROVISIONED'),
    originApproved: z.literal(true),
    decision: z.strictObject({ basis: z.literal('OWNER_DELEGATED_DESTINATION_SELECTION'),
      ownerInstruction: z.literal('you make the decisison'), date: z.literal('2026-09-22'),
      scope: z.literal('DESTINATION_SELECTION_ONLY') }),
    dnsVerified: z.literal(false), tlsVerified: z.literal(false), ingressOwnershipVerified: z.literal(false), internalAccessVerified: z.literal(false) }),
  proposedSettings: z.strictObject({
    korevaults: z.strictObject({ KOREVAULTS_KYC_ORIGIN: z.literal(origin) }),
    korekyc: z.strictObject({ KYC_WEB_REDIRECT_URI: z.literal(`${origin}/auth/callback`), KYC_ALLOWED_ORIGINS: z.literal(`${origin},https://localhost`) }),
  }),
  runtimeConstraints: z.strictObject({ enforcement: z.literal('NOT_DEPLOYED'), replicas: z.literal(1),
    autoscalingEnabled: z.literal(false), updateStrategy: z.literal('Recreate'), stopPreviousWriterBeforeStart: z.literal(true),
    storageSingleWriterVerified: z.literal(false), storageDriverAccepted: z.literal(false),
    runAsUser: z.literal(65532), runAsGroup: z.literal(65532), readOnlyRootFilesystem: z.literal(true), dataMountPath: z.literal('/data'),
    probes: z.strictObject({ port: z.literal(5187), startup: z.literal('/health/live'), liveness: z.literal('/health/live'),
      readiness: z.literal('/health/traffic'), operatorAcceptance: z.literal('/readyz') }),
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
  assert.equal(schema.safeParse({ ...handoff, destination: { ...handoff.destination, decision: undefined } }).success, false);
  assert.equal(schema.safeParse({ ...handoff, destination: { ...handoff.destination,
    decision: { ...handoff.destination.decision, scope: 'DEPLOYMENT_AUTHORIZED' } } }).success, false);
  assert.equal(schema.safeParse({ ...handoff, destination: { ...handoff.destination, origin: 'https://kyc.korenet.cloud' } }).success, false);
  assert.equal(schema.safeParse({ ...handoff, destination: { ...handoff.destination, dnsVerified: true } }).success, false);
  assert.equal(schema.safeParse({ ...handoff, unresolvedInputs: { ...handoff.unresolvedInputs, KYC_DATA_KEY_FILE: 'invented' } }).success, false);
});

test('identity provisioning intent cannot grant access or claim execution', () => {
  const identity = handoff.identityProvisioning;
  for (const mutation of [{ registeredRunbookVerified: true }, { status: 'EXECUTED' },
    { tenantId: 'another-tenant' }, { signInAudience: 'AzureADMultipleOrgs' }, { excludedActions: [] },
    { clientId: 'invented' }, { api: { ...identity.api, roleMemberTypes: ['Application'] } },
    { publicClient: { ...identity.publicClient, clientSecretsAllowed: true } },
    { publicClient: { ...identity.publicClient, implicitGrantEnabled: true } },
    { servicePrincipals: { ...identity.servicePrincipals, appRoleAssignmentRequired: false } }]) {
    assert.equal(schema.safeParse({ ...handoff, identityProvisioning: { ...identity, ...mutation } }).success, false);
  }
  assert.equal(identity.publicClient.spaRedirectUri, handoff.proposedSettings.korekyc.KYC_WEB_REDIRECT_URI);
  const verifier = readFileSync(new URL('../server/app.mjs', import.meta.url), 'utf8');
  for (const role of identity.api.roles) assert.ok(verifier.includes(role));
});

test('candidate proposal keeps all origin examples aligned without claiming transport acceptance', () => {
  assert.equal(handoff.proposedSettings.korevaults.KOREVAULTS_KYC_ORIGIN, handoff.destination.origin);
  assert.equal(handoff.proposedSettings.korekyc.KYC_WEB_REDIRECT_URI, `${handoff.destination.origin}/auth/callback`);
  assert.deepEqual(handoff.proposedSettings.korekyc.KYC_ALLOWED_ORIGINS.split(','), [handoff.destination.origin, 'https://localhost']);
  assert.equal(handoff.destination.originApproved, true);
  assert.equal(handoff.destination.decision.scope, 'DESTINATION_SELECTION_ONLY');
  for (const field of ['dnsVerified', 'tlsVerified', 'ingressOwnershipVerified', 'internalAccessVerified']) {
    assert.equal(handoff.destination[field], false);
  }
  assert.ok(handoff.acceptanceRequirements.some(requirement => requirement.startsWith('PRESERVE EXISTING SERVICE:')));
});

test('single-writer rollout proposal rejects overlapping-writer settings and false storage acceptance', () => {
  for (const mutation of [{ replicas: 2 }, { autoscalingEnabled: true }, { updateStrategy: 'RollingUpdate' },
    { stopPreviousWriterBeforeStart: false }, { storageSingleWriterVerified: true }, { storageDriverAccepted: true },
    { runAsUser: 0 }, { runAsGroup: 0 }, { readOnlyRootFilesystem: false }, { enforcement: 'DEPLOYED' }]) {
    assert.equal(schema.safeParse({ ...handoff, runtimeConstraints: { ...handoff.runtimeConstraints, ...mutation } }).success, false);
  }
  const wrongProbe = { ...handoff.runtimeConstraints.probes, readiness: '/readyz' };
  assert.equal(schema.safeParse({ ...handoff, runtimeConstraints: { ...handoff.runtimeConstraints, probes: wrongProbe } }).success, false);
  const dockerfile = readFileSync(new URL('../Dockerfile', import.meta.url), 'utf8');
  assert.ok(dockerfile.includes(`USER ${handoff.runtimeConstraints.runAsUser}:${handoff.runtimeConstraints.runAsGroup}`));
  assert.ok(dockerfile.includes(`KYC_DATA_DIRECTORY=${handoff.runtimeConstraints.dataMountPath}`));
  assert.ok(dockerfile.includes(`EXPOSE ${handoff.runtimeConstraints.probes.port}`));
  const app = readFileSync(new URL('../server/app.mjs', import.meta.url), 'utf8');
  for (const route of Object.values(handoff.runtimeConstraints.probes).filter(value => typeof value === 'string')) {
    assert.ok(app.includes(`'${route}'`), `Missing probe implementation: ${route}`);
  }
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