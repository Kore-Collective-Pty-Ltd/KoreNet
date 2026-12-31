const test = require('node:test');
const assert = require('node:assert/strict');
const {
  canonicalEntitlementDefinition,
  entitlementPlan,
  entraEntitlementOperation,
  ENTRA_TENANT_ID,
  EXECUTION_RESOURCE_APP_ID,
  DELEGATED_EXECUTION_SCOPE,
  EXECUTION_RESOURCE_ROLE,
} = require('../dist/entraEntitlement.js');

const correlationId = '51f1a0ad-8d65-4d3c-aaf5-3ea1c8cbf47d';

test('canonical entitlement definition is exact and default-deny', () => {
  const definition = canonicalEntitlementDefinition();
  assert.equal(definition.tenantId, ENTRA_TENANT_ID);
  assert.equal(definition.resourceAppId, EXECUTION_RESOURCE_APP_ID);
  assert.equal(definition.delegatedScope, DELEGATED_EXECUTION_SCOPE);
  assert.equal(definition.applicationRole, EXECUTION_RESOURCE_ROLE);
  assert.equal(definition.defaultDeny, true);
  assert.equal(definition.automaticConsent, false);
  assert.equal(definition.automaticApproval, false);
  assert.equal(definition.financialExecution, 'PROHIBITED');
});

test('wrong tenant and malformed principal fail closed', () => {
  assert.throws(() => entitlementPlan({ tenantId: '00000000-0000-0000-0000-000000000000' }), /Wrong Entra tenant/);
  assert.throws(() => entitlementPlan({ principalId: 'not-a-uuid' }), /Principal object ID/);
});

test('validate requires exact tenant audience issuer scope role and future expiry', async () => {
  const base = {
    tenantId: ENTRA_TENANT_ID,
    tokenTenantId: ENTRA_TENANT_ID,
    audience: EXECUTION_RESOURCE_APP_ID,
    issuer: `https://login.microsoftonline.com/${ENTRA_TENANT_ID}/v2.0`,
    scopes: [DELEGATED_EXECUTION_SCOPE],
    roles: [EXECUTION_RESOURCE_ROLE],
    exp: Math.floor(Date.now() / 1000) + 3600,
  };
  const result = await entraEntitlementOperation('entra.entitlement.validate', base, correlationId);
  assert.equal(result.valid, true);
  assert.equal(result.liveEffect, 'NONE');

  for (const changed of [
    { tokenTenantId: '00000000-0000-0000-0000-000000000000' },
    { audience: 'wrong-audience' },
    { issuer: 'wrong-issuer' },
    { scopes: ['wrong.scope'] },
    { roles: ['wrong.role'] },
    { exp: 1 },
  ]) {
    const invalid = await entraEntitlementOperation('entra.entitlement.validate', { ...base, ...changed }, correlationId);
    assert.equal(invalid.valid, false);
  }
});

test('request and revocation preparation perform no live effect', async () => {
  for (const operation of ['entra.entitlement.request', 'entra.entitlement.revocation_request']) {
    const result = await entraEntitlementOperation(operation, { tenantId: ENTRA_TENANT_ID }, correlationId);
    assert.equal(result.liveEffect, 'NONE');
    assert.equal(result.status, 'AWAITING_INDEPENDENT_APPROVAL');
  }
});
