import fs from 'node:fs';
import path from 'node:path';

const root = path.resolve(__dirname, '../../..');

test('PaymentReconciliation image build contract is build-only and source-bound', () => {
  const spec = fs.readFileSync(
    path.join(root, 'config', 'runbooks', 'RB-PAYMENT-RECONCILIATION-IMAGE-BUILD-001.yaml'),
    'utf8',
  );
  const workflow = fs.readFileSync(
    path.join(root, '.github', 'workflows', 'payment-reconciliation-image-build.yml'),
    'utf8',
  );

  expect(spec).toContain('deploysResources: false');
  expect(spec).toContain('sourceMustEqualMainHead: true');
  expect(workflow).toContain('test "${SOURCE_SHA}" = "$(git rev-parse origin/main)"');
  expect(workflow).toContain('--file PaymentReconciliation.Module/Dockerfile');
  expect(workflow).toContain('dotnet test PaymentReconciliation.Module.Tests/');
  expect(workflow).toContain('--vulnerable --include-transitive --format json');
  expect(workflow).not.toMatch(/kubectl|helm\s+(upgrade|install)|az\s+aks/i);
});

test('PaymentReconciliation image build is registered, packaged, and freeze-safe', () => {
  const index = fs.readFileSync(path.join(root, 'Tools', 'runbook-executor', 'src', 'index.ts'), 'utf8').replace(/\r\n/g, '\n');
  const freeze = fs.readFileSync(path.join(root, 'Tools', 'runbook-executor', 'src', 'changeFreeze.ts'), 'utf8');
  const dockerfile = fs.readFileSync(path.join(root, 'Tools', 'runbook-executor', 'Dockerfile'), 'utf8');
  const staging = fs.readFileSync(path.join(root, 'Scripts', 'deploy', 'stage-runbook-executor-context.ps1'), 'utf8');

  expect(index).toContain(
    "const PAYMENT_RECONCILIATION_IMAGE_BUILD_RUNBOOK_ID =\n  'RB-PAYMENT-RECONCILIATION-IMAGE-BUILD-001'",
  );
  expect(index).toContain('runbookId: PAYMENT_RECONCILIATION_IMAGE_BUILD_RUNBOOK_ID');
  expect(index).toContain('runbookId === PAYMENT_RECONCILIATION_IMAGE_BUILD_RUNBOOK_ID');
  expect(index).toContain("path.join('Scripts', 'rb_payment_reconciliation_image_build_001.py')");
  expect(index).toContain('No deployment API is available');
  expect(freeze).toContain("'RB-PAYMENT-RECONCILIATION-IMAGE-BUILD-001'");
  expect(dockerfile).toContain('COPY Scripts/rb_payment_reconciliation_image_build_001.py');
  expect(dockerfile).toContain(
    'COPY config/runbooks/RB-PAYMENT-RECONCILIATION-IMAGE-BUILD-001.yaml',
  );
  expect(staging).toContain('Scripts/rb_payment_reconciliation_image_build_001.py');
  expect(staging).toContain('config/runbooks/RB-PAYMENT-RECONCILIATION-IMAGE-BUILD-001.yaml');
});