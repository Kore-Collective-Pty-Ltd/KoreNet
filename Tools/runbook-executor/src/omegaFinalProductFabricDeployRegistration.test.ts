import { readFileSync } from 'node:fs';
import { resolve } from 'node:path';

const root = resolve(__dirname, '..', '..', '..');
const runbookId = 'RB-OMEGAFINAL-PRODUCT-FABRIC-DEPLOY-001';

it('registers and packages the governed OmegaFinal product-fabric deployment', () => {
  const source = readFileSync(resolve(root, 'Tools/runbook-executor/src/index.ts'), 'utf8');
  const dockerfile = readFileSync(resolve(root, 'Tools/runbook-executor/Dockerfile'), 'utf8');
  const workflow = readFileSync(resolve(root, '.github/workflows/globalpipelines-image-build.yml'), 'utf8');
  const spec = readFileSync(resolve(root, 'config/runbooks', `${runbookId}.yaml`), 'utf8');

  const registrationStart = source.indexOf(`runbookId: OMEGAFINAL_PRODUCT_FABRIC_DEPLOY_RUNBOOK_ID`);
  expect(registrationStart).toBeGreaterThan(-1);
  const registration = source.slice(registrationStart, registrationStart + 1_500);
  expect(registration).toContain('eligibleOnlyAfterArming: true');
  expect(registration).toContain('executionIntentRequired: true');
  expect(registration).toContain("executionPath: 'python-script'");
  expect(registration).toContain("movesMoney: false");
  expect(registration).toContain("setsCustomerVisible: true");

  expect(source).toContain("path.join('Scripts', 'rb_omegafinal_product_fabric_deploy_001.py')");
  expect(dockerfile).toContain('COPY Scripts/rb_omegafinal_product_fabric_deploy_001.py');
  expect(dockerfile).toContain('COPY services/shared/omegafinal_product_fabric.v1.json');
  expect(dockerfile).toContain('ENV KORENET_IMAGE_SOURCE_SHA=${SOURCE_SHA}');
  expect(workflow).toContain('--build-arg "SOURCE_SHA=${SOURCE_SHA}"');
  expect(spec).toContain(`confirmationPhrase: "CONFIRM RUNBOOK EXECUTION: ${runbookId}"`);
  expect(spec).toContain('dryRunByDefault: false');
    expect(spec).toContain('amendedBy: owner-directive-2026-11-22');
    expect(spec).toContain('executablePosture: live-production');
  expect(spec).toContain('createOnly: true');
});
