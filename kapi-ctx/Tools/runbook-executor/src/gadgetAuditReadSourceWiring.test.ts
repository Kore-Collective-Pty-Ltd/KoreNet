import { readFileSync } from 'node:fs';
import { resolve } from 'node:path';
import { GADGET_AUDIT_READ_ID } from './gadgetAuditReadDispatch';
import { GADGET_AUDIT_READ_SCRIPT } from './gadgetAuditReadRegistration';

test('canonical builds retain registration, original approval forwarding and payloads', () => {
  const root = resolve(__dirname, '../../..');
  const index = readFileSync(resolve(__dirname, 'index.ts'), 'utf8');
  expect(index).toContain('...gadgetAuditReadRegistration(),');
  expect(index).toContain('} else if (runbookId === GADGET_AUDIT_READ_ID)');
  expect(index).toContain('120_000, JSON.stringify(approvalEnvelope)');
  expect(index).toContain('KORENET_APPROVAL_ENVELOPE_JSON: approvalEnvelopeJson');
  expect(index).toContain('normalizeGadgetGrantDispatch(runbookId, corrId, rawDispatch)');
  const dockerfile = readFileSync(resolve(root, 'Tools/runbook-executor/Dockerfile'), 'utf8');
  const stager = readFileSync(resolve(root, 'Scripts/deploy/stage-runbook-executor-context.ps1'), 'utf8');
  for (const path of [
    GADGET_AUDIT_READ_SCRIPT,
    'Scripts/generate_approval_envelope.py',
    `config/runbooks/${GADGET_AUDIT_READ_ID}.yaml`,
    'deploy/k8s/mcp-runbook-executor/rbac-gadget-audit-read.yaml',
  ]) {
    expect(dockerfile).toContain(path);
    expect(stager).toContain(`"${path}"`);
  }
});
