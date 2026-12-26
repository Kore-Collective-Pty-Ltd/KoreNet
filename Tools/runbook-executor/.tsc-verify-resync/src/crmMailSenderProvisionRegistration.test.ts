import fs from 'node:fs';
import path from 'node:path';

import { CRM_MAIL_SENDER_PROVISION_RUNBOOK_ID } from './crmMailSenderProvisionRunbook';

const root = path.resolve(__dirname, '../../..');
const read = (relativePath: string): string => fs.readFileSync(
  path.join(root, relativePath),
  'utf8',
);

describe('CRM mail sender provisioning registration', () => {
  it('validates approval-bound parameters before approval verification', () => {
    const index = read('Tools/runbook-executor/src/index.ts');
    const validation = index.indexOf(
      'validateCrmMailSenderProvisionParameters(runbookId, parameters)',
    );
    const approval = index.indexOf('approvalDecision = await verifyApprovalEnvelope(');
    expect(validation).toBeGreaterThan(0);
    expect(validation).toBeLessThan(approval);
    expect(index.slice(validation, approval)).toContain(
      "gate: 'CRM_MAIL_SENDER_PROVISION_PARAMETER_VALIDATION'",
    );
  });

  it('registers discovery metadata and infrastructure-audited dispatch', () => {
    const index = read('Tools/runbook-executor/src/index.ts');
    expect(index).toContain('runbookId: CRM_MAIL_SENDER_PROVISION_RUNBOOK_ID');
    expect(index).toContain(
      "parseBooleanEnv('RUNBOOK_DISABLE_CRM_MAIL_SENDER_PROVISION', false)",
    );
    expect(index).toContain(
      `'CONFIRM RUNBOOK EXECUTION: ${CRM_MAIL_SENDER_PROVISION_RUNBOOK_ID}'`,
    );
    expect(index).toContain('dispatchCrmMailSenderProvisionRunbook');
    const dispatch = index.indexOf(
      '} else if (runbookId === CRM_MAIL_SENDER_PROVISION_RUNBOOK_ID)',
    );
    expect(dispatch).toBeGreaterThan(0);
    expect(index.slice(dispatch, dispatch + 1800)).toContain(
      "publishAuditEvent(corrId, severity, 'korenet-infrastructure-errors'",
    );
    expect(index.slice(dispatch, dispatch + 1800)).toContain(
      'const diagnostic = dispatched.stderrTail.slice(-2000)',
    );
    expect(index.slice(dispatch, dispatch + 1800)).toContain(
      'Diagnostic: ${diagnostic}',
    );
  });

  it('uses the exact least-privilege Role and RoleBinding', () => {
    const rbac = read(
      'deploy/k8s/mcp-runbook-executor/rbac-crm-mail-sender-provision.yaml',
    ).replace(/\r\n/g, '\n').trim();
    expect(rbac).toBe(`apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: crm-mail-sender-provision
  namespace: default
rules:
  - apiGroups: [""]
    resources: ["secrets"]
    resourceNames: ["korenet-secrets"]
    verbs: ["get", "update"]
  - apiGroups: [""]
    resources: ["endpoints"]
    resourceNames: ["crm-portal"]
    verbs: ["get"]
  - apiGroups: ["apps"]
    resources: ["deployments"]
    resourceNames: ["crm-portal"]
    verbs: ["get", "patch", "watch"]
---
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: crm-mail-sender-provision
  namespace: default
subjects:
  - kind: ServiceAccount
    name: mcp-runbook-executor-sa
    namespace: korenet-copilot
roleRef:
  apiGroup: rbac.authorization.k8s.io
  kind: Role
  name: crm-mail-sender-provision`);
  });

  it('applies RBAC and asserts the exact live capabilities', () => {
    const bootstrap = read('.github/workflows/runbook-executor-bootstrap-rollout.yml');
    expect(bootstrap).toContain(
      'kubectl apply -f deploy/k8s/mcp-runbook-executor/rbac-crm-mail-sender-provision.yaml',
    );
    expect(bootstrap).toContain('get secret/korenet-secrets');
    expect(bootstrap).toContain('update secret/korenet-secrets');
    expect(bootstrap).toContain('create secrets');
    expect(bootstrap).toContain('delete secret/korenet-secrets');
    expect(bootstrap).toContain('get deployment/crm-portal');
    expect(bootstrap).toContain('patch deployment/crm-portal');
    expect(bootstrap).toContain('watch deployment/crm-portal');
    expect(bootstrap).toContain('get endpoints/crm-portal');
  });

  it('packages the governed spec without increasing runtime layers beyond budget', () => {
    const dockerfile = read('Tools/runbook-executor/Dockerfile');
    const copy = 'COPY config/runbooks/RB-CRM-MAIL-SENDER-PROVISION-001.yaml ./config/runbooks/RB-CRM-MAIL-SENDER-PROVISION-001.yaml';
    const runtimeMarker = 'FROM node:20-bookworm-slim AS runtime';
    expect(dockerfile).toContain(copy);
    expect(dockerfile.indexOf(copy)).toBeLessThan(dockerfile.indexOf(runtimeMarker));
    const runtime = dockerfile.slice(dockerfile.indexOf(runtimeMarker));
    const runtimeLayerDirectives = runtime.split(/\r?\n/).filter(
      (line) => /^(RUN|COPY|ADD)\s/.test(line),
    );
    expect(runtimeLayerDirectives.length).toBeLessThan(110);
  });

  it('documents all gates, fixed scope, no-value evidence, and rollback', () => {
    const spec = read('config/runbooks/RB-CRM-MAIL-SENDER-PROVISION-001.yaml');
    expect(spec).toContain('risk: HIGH');
    expect(spec).toContain('pnrPreflightRequired: true');
    expect(spec).toContain('rs256ApprovalEnvelopeRequired: true');
    expect(spec).toContain('approvalNonceRequired: true');
    expect(spec).toContain('confirmationPhraseRequired: true');
    expect(spec).toContain('executionIntentRequired: true');
    expect(spec).toContain('keyVaultUrl: https://koreconfigsa.vault.azure.net');
    expect(spec).toContain('kubernetesSecret: korenet-secrets');
    expect(spec).toContain('deployment: crm-portal');
    expect(spec).toContain('movesMoney: false');
    expect(spec).toContain('senderSha256: required');
    expect(spec).toContain('senderValue: prohibited');
    expect(spec).toContain('reportEveryFailure: true');
  });

  it('enables only governed eligibility in the executor deployment', () => {
    const deployment = read('deploy/k8s/mcp-runbook-executor/deployment.yaml');
    expect(deployment).toMatch(
      /- name: RUNBOOK_DISABLE_CRM_MAIL_SENDER_PROVISION\r?\n\s+value: "false"/,
    );
  });
});
