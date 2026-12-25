import { readFileSync } from 'node:fs';
import { resolve } from 'node:path';

const root = resolve(__dirname, '..', '..', '..');
const source = readFileSync(resolve(__dirname, 'index.ts'), 'utf8');
const dockerfile = readFileSync(resolve(__dirname, '..', 'Dockerfile'), 'utf8');
const spec = readFileSync(resolve(root, 'config/runbooks/RB-EIB-TENANT-DNS-001.yaml'), 'utf8');
const bicep = readFileSync(resolve(root, 'infra/dns/eib-tenant-portal.bicep'), 'utf8');
const stager = readFileSync(resolve(root, 'Scripts/deploy/stage-runbook-executor-context.ps1'), 'utf8');

test('EIB DNS runbook is fully registered and packaged', () => {
  expect(source).toContain("from './eibTenantDnsRunbook'");
  expect(source).toContain("'RUNBOOK_DISABLE_EIB_TENANT_DNS_001'");
  expect(source).toContain("gate: 'EIB_TENANT_DNS_PARAMETER_VALIDATION'");
  expect(source).toContain('dispatchEibTenantDnsRunbook(runbookId, parameters)');
  expect(source).toContain('approvalEnvelopeRequired: true');
  expect(source).toContain('pnrPreflightRequired: true');
  expect(dockerfile).toContain('COPY config/runbooks/RB-EIB-TENANT-DNS-001.yaml');
  expect(stager).toContain('config/runbooks/RB-EIB-TENANT-DNS-001.yaml');
});

test('spec and IaC are fixed to the one required A record', () => {
  for (const text of [spec, bicep]) {
    expect(text).toContain('korenet.cloud');
    expect(text).toContain('172.191.98.135');
  }
  expect(spec).toContain('pnrPreflight: required');
  expect(spec).toContain('rs256ApprovalEnvelope: required');
  expect(spec).toContain('changes to any DNS record other than korenet.cloud/A/eib');
  expect(bicep).toContain("name: 'eib'");
  expect(bicep).not.toContain('param ');
});
