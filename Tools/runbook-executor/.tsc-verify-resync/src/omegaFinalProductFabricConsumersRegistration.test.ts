import { readFileSync } from 'node:fs';
import { resolve } from 'node:path';

const root = resolve(__dirname, '..', '..', '..');
const runbookId = 'RB-OMEGAFINAL-PRODUCT-FABRIC-CONSUMERS-ROLLOUT-001';

it('registers and packages exact-target product-fabric consumer wiring', () => {
  const source = readFileSync(resolve(root, 'Tools/runbook-executor/src/index.ts'), 'utf8');
  const dockerfile = readFileSync(resolve(root, 'Tools/runbook-executor/Dockerfile'), 'utf8');
  const workflow = readFileSync(
    resolve(root, '.github/workflows/runbook-executor-bootstrap-rollout.yml'),
    'utf8',
  );
  const spec = readFileSync(resolve(root, 'config/runbooks', `${runbookId}.yaml`), 'utf8');

  expect(source).toContain('OMEGAFINAL_PRODUCT_FABRIC_CONSUMERS_ROLLOUT_RUNBOOK_ID');
  expect(source).toContain("eligibleOnlyAfterArming: true");
  expect(source).toContain("executionIntentRequired: true");
  expect(source).toContain("path.join('Scripts', 'rb_omegafinal_product_fabric_consumers_rollout_001.py')");
  expect(dockerfile).toContain('COPY Scripts/rb_omegafinal_product_fabric_consumers_rollout_001.py');
  expect(dockerfile).toContain(`COPY config/runbooks/${runbookId}.yaml`);
  expect(workflow).toContain('rbac-omegafinal-product-fabric-consumers.yaml');
  expect(spec).toContain(`confirmationPhrase: "CONFIRM RUNBOOK EXECUTION: ${runbookId}"`);
  expect(spec).toContain('imageMutation: forbidden');
});
