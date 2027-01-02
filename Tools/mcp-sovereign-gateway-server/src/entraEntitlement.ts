import { createHash, randomUUID } from 'node:crypto';
import { WorkloadIdentityCredential } from '@azure/identity';

export const ENTRA_TENANT_ID = 'c44685be-fd01-4433-a3b6-c46d3e11b82c';
export const EXECUTION_RESOURCE_APP_ID = 'b145aae8-d696-45db-b2f3-edb06cf75c32';
export const DELEGATED_EXECUTION_SCOPE = 'KoreNet.Execute';
export const EXECUTION_RESOURCE_ROLE = 'KoreNet.Bob.Execute';

export type EntitlementOperation =
  | 'entra.entitlement.discover'
  | 'entra.entitlement.status'
  | 'entra.entitlement.plan'
  | 'entra.entitlement.validate'
  | 'entra.entitlement.request'
  | 'entra.entitlement.approval_status'
  | 'entra.entitlement.reconcile'
  | 'entra.entitlement.audit'
  | 'entra.entitlement.revocation_request';

export type EntitlementArgs = Record<string, unknown>;

const EXECUTION_RESOURCE_URI = `api://${EXECUTION_RESOURCE_APP_ID}`;

function isUuid(value: unknown): value is string {
  return typeof value === 'string'
    && /^[0-9a-f]{8}-[0-9a-f]{4}-[1-5][0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$/i.test(value);
}

function object(value: unknown): Record<string, unknown> {
  if (!value || typeof value !== 'object' || Array.isArray(value)) {
    throw new Error('Microsoft Graph returned an invalid object');
  }
  return value as Record<string, unknown>;
}

function safeText(value: unknown, fallback = ''): string {
  return typeof value === 'string' ? value : fallback;
}

async function graphGet(path: string): Promise<Record<string, unknown>> {
  if (process.env.KORENET_ENTRA_ENTITLEMENT_READ_ENABLED !== 'true') {
    throw new Error('Entitlement Graph read binding is disabled');
  }
  if (process.env.ENTRA_TENANT_ID && process.env.ENTRA_TENANT_ID !== ENTRA_TENANT_ID) {
    throw new Error('Entitlement Graph tenant mismatch');
  }
  if (process.env.ENTRA_CLIENT_ID && process.env.ENTRA_CLIENT_ID !== EXECUTION_RESOURCE_APP_ID) {
    throw new Error('Entitlement Graph resource app mismatch');
  }

  const credential = new WorkloadIdentityCredential();
  const token = await credential.getToken('https://graph.microsoft.com/.default');
  if (!token?.token) throw new Error('Microsoft Graph workload token unavailable');

  const response = await fetch(`https://graph.microsoft.com/v1.0${path}`, {
    headers: {
      Authorization: `Bearer ${token.token}`,
      'ConsistencyLevel': 'eventual',
      'X-Correlation-Id': randomUUID(),
    },
    signal: AbortSignal.timeout(15000),
  });
  if (!response.ok) {
    throw new Error(`Microsoft Graph entitlement read failed: HTTP ${response.status}`);
  }
  return object(await response.json());
}

export function canonicalEntitlementDefinition() {
  return {
    tenantId: ENTRA_TENANT_ID,
    resourceAppId: EXECUTION_RESOURCE_APP_ID,
    resourceIdentifierUri: EXECUTION_RESOURCE_URI,
    delegatedScope: DELEGATED_EXECUTION_SCOPE,
    applicationRole: EXECUTION_RESOURCE_ROLE,
    defaultDeny: true,
    automaticConsent: false,
    automaticApproval: false,
    financialExecution: 'PROHIBITED',
  };
}

function validateTenantAndPrincipal(args: EntitlementArgs): { tenantId: string; principalId?: string } {
  const tenantId = safeText(args.tenantId, ENTRA_TENANT_ID);
  if (tenantId !== ENTRA_TENANT_ID) throw new Error('Wrong Entra tenant');
  const principalId = args.principalId;
  if (principalId !== undefined && (!isUuid(principalId) && typeof principalId !== 'string')) {
    throw new Error('Invalid Entra principal identifier');
  }
  if (typeof principalId === 'string' && principalId && !isUuid(principalId)) {
    throw new Error('Principal object ID must be a UUID');
  }
  return { tenantId, principalId: typeof principalId === 'string' ? principalId : undefined };
}

export function entitlementPlan(args: EntitlementArgs) {
  const { tenantId, principalId } = validateTenantAndPrincipal(args);
  const definition = canonicalEntitlementDefinition();
  const idempotencyKey = createHash('sha256')
    .update(JSON.stringify({ tenantId, principalId: principalId ?? null, definition }))
    .digest('hex');
  return {
    classification: 'ENTITLEMENT_PLAN',
    status: 'NOT_PROVISIONED',
    ...definition,
    principalId: principalId ?? null,
    idempotencyKey,
    grants: [],
    requiredIndependentActions: [
      'Authorized Entra administrator approval',
      'Explicit delegated-scope consent',
      'Resource app role assignment',
      'Conditional Access approval',
      'Operation-specific PNR',
      'Signed approval for exact parameters and correlation',
    ],
  };
}

// The directory read is for a Bob workload role only. Never return other
// principals or infer operator consent from this potentially partial page.
export function executionRoleEvidence(graph: Record<string, unknown>, principalId: string) {
  if (!isUuid(principalId)) throw new Error('Principal object ID must be a UUID');
  if (!Array.isArray(graph.value) || graph.value.length !== 1 || graph['@odata.nextLink']) {
    throw new Error('Execution resource could not be uniquely resolved');
  }
  const resource = object(graph.value[0]);
  const resourceId = resource.id;
  if (resource.appId !== EXECUTION_RESOURCE_APP_ID || !isUuid(resourceId)
      || !Array.isArray(resource.appRoles) || !Array.isArray(resource.appRoleAssignedTo)) {
    throw new Error('Execution assignment evidence unavailable');
  }
  const roles = resource.appRoles.map(object).filter(r => r.value === EXECUTION_RESOURCE_ROLE);
  const role = roles[0];
  if (roles.length !== 1 || !role || !isUuid(role.id) || role.isEnabled !== true
      || !Array.isArray(role.allowedMemberTypes) || role.allowedMemberTypes.length !== 1
      || role.allowedMemberTypes[0] !== 'Application') {
    throw new Error('Dedicated execution role unavailable or ambiguous');
  }
  const roleId = role.id;
  const matches = resource.appRoleAssignedTo.map(object).filter(row =>
    row.principalType === 'ServicePrincipal' && isUuid(row.principalId)
    && row.principalId.toLowerCase() === principalId.toLowerCase()
    && row.resourceId === resourceId && row.appRoleId === roleId);
  return {
    assignments: matches.map(() => ({ principalId, resourceId, appRoleId: roleId })),
    workloadRoleAssignment: matches.length === 1 ? 'OBSERVED' : 'NOT_VERIFIED',
    operatorEntitlement: 'NOT_VERIFIED',
    delegatedConsent: 'NOT_VERIFIED',
    executionAuthorized: false,
  };
}

export async function entraEntitlementOperation(
  operation: EntitlementOperation,
  args: EntitlementArgs,
  correlationId: string,
) {
  validateTenantAndPrincipal(args);

  if (operation === 'entra.entitlement.discover') {
    const application = await graphGet(
      `/applications?$filter=appId%20eq%20'${EXECUTION_RESOURCE_APP_ID}'&$select=appId,id,displayName,identifierUris,api,publisherDomain`,
    );
    const servicePrincipal = await graphGet(
      `/servicePrincipals?$filter=appId%20eq%20'${EXECUTION_RESOURCE_APP_ID}'&$select=id,appId,displayName,appRoles,oauth2PermissionScopes,servicePrincipalType`,
    );
    return {
      classification: 'ENTRA_ENTITLEMENT_DISCOVERY',
      correlationId,
      tenantId: ENTRA_TENANT_ID,
      resourceAppId: EXECUTION_RESOURCE_APP_ID,
      application: application.value ?? [],
      servicePrincipal: servicePrincipal.value ?? [],
      liveEffect: 'NONE',
    };
  }

  if (operation === 'entra.entitlement.status') {
    const principalId = typeof args.principalId === 'string' ? args.principalId : '';
    if (!principalId) throw new Error('principalId is required for entitlement status');
    const assignments = await graphGet(
      `/servicePrincipals?$filter=appId%20eq%20'${EXECUTION_RESOURCE_APP_ID}'&$expand=appRoleAssignedTo&$select=id,appId,displayName,appRoles,oauth2PermissionScopes`,
    );
    return {
      classification: 'ENTRA_ENTITLEMENT_STATUS',
      correlationId,
      tenantId: ENTRA_TENANT_ID,
      principalId,
      resourceAppId: EXECUTION_RESOURCE_APP_ID,
      delegatedScope: DELEGATED_EXECUTION_SCOPE,
      applicationRole: EXECUTION_RESOURCE_ROLE,
      ...executionRoleEvidence(assignments, principalId),
      liveEffect: 'NONE',
    };
  }

  if (operation === 'entra.entitlement.validate') {
    const scopes = typeof args.scopes === 'string'
      ? args.scopes.split(/\s+/).filter(Boolean)
      : Array.isArray(args.scopes) ? args.scopes.map(String) : [];
    const roles = typeof args.roles === 'string'
      ? args.roles.split(/\s+/).filter(Boolean)
      : Array.isArray(args.roles) ? args.roles.map(String) : [];
    const tenantId = safeText(args.tokenTenantId, safeText(args.tenantId, ''));
    const audience = safeText(args.audience, '');
    const issuer = safeText(args.issuer, '');
    const exp = typeof args.exp === 'number' ? args.exp : Number.NaN;
    const nowSeconds = Math.floor(Date.now() / 1000);
    const valid = tenantId === ENTRA_TENANT_ID
      && [EXECUTION_RESOURCE_APP_ID, `api://${EXECUTION_RESOURCE_APP_ID}`, EXECUTION_RESOURCE_URI].includes(audience)
      && [`https://login.microsoftonline.com/${ENTRA_TENANT_ID}/v2.0`, `https://sts.windows.net/${ENTRA_TENANT_ID}/`].includes(issuer)
      && scopes.includes(DELEGATED_EXECUTION_SCOPE)
      && roles.includes(EXECUTION_RESOURCE_ROLE)
      && Number.isFinite(exp)
      && exp > nowSeconds;
    return {
      classification: 'ENTRA_ENTITLEMENT_VALIDATION',
      correlationId,
      valid,
      evidenceBasis: 'CALLER_SUPPLIED_FIELDS_ONLY',
      operatorEntitlement: 'NOT_VERIFIED',
      executionAuthorized: false,
      tenant: tenantId === ENTRA_TENANT_ID ? 'MATCHES_INPUT_CONTRACT' : 'MISMATCH',
      audience: audience ? 'PRESENT' : 'MISSING',
      issuer: issuer ? 'PRESENT' : 'MISSING',
      scopes: scopes.includes(DELEGATED_EXECUTION_SCOPE) ? 'MATCHES_INPUT_CONTRACT' : 'MISSING',
      roles: roles.includes(EXECUTION_RESOURCE_ROLE) ? 'MATCHES_INPUT_CONTRACT' : 'MISSING',
      expiry: Number.isFinite(exp) ? (exp > nowSeconds ? 'VALID' : 'EXPIRED') : 'MISSING',
      liveEffect: 'NONE',
    };
  }

  if (operation === 'entra.entitlement.plan') {
    return entitlementPlan(args);
  }

  if (operation === 'entra.entitlement.request'
    || operation === 'entra.entitlement.revocation_request') {
    return {
      classification: operation === 'entra.entitlement.request'
        ? 'ENTRA_ENTITLEMENT_REQUEST'
        : 'ENTRA_ENTITLEMENT_REVOCATION_REQUEST',
      correlationId,
      status: 'AWAITING_INDEPENDENT_APPROVAL',
      plan: entitlementPlan(args),
      liveEffect: 'NONE',
      prohibitedActions: ['automatic consent', 'automatic approval', 'automatic grant', 'automatic revocation'],
    };
  }

  if (operation === 'entra.entitlement.approval_status') {
    return {
      classification: 'ENTRA_ENTITLEMENT_APPROVAL_STATUS',
      correlationId,
      status: 'NOT_PROVIDED',
      liveEffect: 'NONE',
      note: 'No independently authorized approval or revocation record was supplied.',
    };
  }

  if (operation === 'entra.entitlement.reconcile') {
    const plan = entitlementPlan(args);
    return {
      classification: 'ENTRA_ENTITLEMENT_RECONCILIATION',
      correlationId,
      status: 'NOT_RECONCILED',
      plan,
      liveEffect: 'NONE',
      note: 'Live Microsoft Graph assignments are required before reconciliation can pass.',
    };
  }

  return {
    classification: 'ENTRA_ENTITLEMENT_AUDIT',
    correlationId,
    tenantId: ENTRA_TENANT_ID,
    resourceAppId: EXECUTION_RESOURCE_APP_ID,
    auditEvents: [],
    status: 'NO_AUDIT_SOURCE',
    liveEffect: 'NONE',
  };
}
