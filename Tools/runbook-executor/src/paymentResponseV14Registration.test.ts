import { readFileSync } from 'node:fs';
import { resolve } from 'node:path';

const root = resolve(__dirname, '..', '..', '..');
const buildRunbookId = 'RB-PAYMENT-RESPONSE-V14-IMAGE-BUILD-001';
const rolloutRunbookId = 'RB-PAYMENT-RESPONSE-V14-ROLLOUT-001';

function read(path: string): string {
  return readFileSync(resolve(root, path), 'utf8').replace(/\r\n/g, '\n');
}

it('registers and packages the payment-response v1.4 image build and rollout runbooks', () => {
  const source = read('Tools/runbook-executor/src/index.ts');
  const payload = read('Tools/runbook-executor/runtime-payload-manifest.txt');
  const bootstrap = read('.github/workflows/runbook-executor-bootstrap-rollout.yml');
  const buildWorkflow = read('.github/workflows/payment-response-v14-image-build.yml');
  const buildSpec = read(`config/runbooks/${buildRunbookId}.yaml`);
  const rolloutSpec = read(`config/runbooks/${rolloutRunbookId}.yaml`);
  const rbac = read('deploy/k8s/mcp-runbook-executor/rbac-payment-response-v14-rollout.yaml');
  const migration = read('services/payment-confirmation-fabric/pcf/migrations/20261223_failed_response_state_domains.sql');

  expect(source).toContain('PAYMENT_RESPONSE_V14_IMAGE_BUILD_RUNBOOK_ID');
  expect(source).toContain('PAYMENT_RESPONSE_V14_ROLLOUT_RUNBOOK_ID');
  expect(source).toContain('rb_payment_response_v14_image_build_001.py');
  expect(source).toContain('rb_payment_response_v14_rollout_001.py');
  expect(source).toContain("'paymentConfirmationFabricImage'");
  expect(source).toContain("'teamsNotificationImage'");
  expect(source).toContain("'migrationSha256'");

  expect(buildWorkflow).toContain('paymentresponse.v14.images.built');
  expect(buildWorkflow).toContain('payment-confirmation-fabric:${SOURCE_SHA}');
  expect(buildWorkflow).toContain('msteams-notification:${SOURCE_SHA}');
  expect(buildWorkflow).toContain('tests/test_payment_response.py tests/test_state_mssql.py');
  expect(buildWorkflow).toContain('MSTeamsNotification.Module.Tests/MSTeamsNotification.Module.Tests.csproj');

  expect(buildSpec).toContain(`confirmationPhrase: "CONFIRM RUNBOOK EXECUTION: ${buildRunbookId}"`);
  expect(buildSpec).toContain('deploysResources: false');
  expect(buildSpec).toContain('paymentConfirmationFabricImageDigest');
  expect(buildSpec).toContain('teamsNotificationImageDigest');

  expect(rolloutSpec).toContain(`confirmationPhrase: "CONFIRM RUNBOOK EXECUTION: ${rolloutRunbookId}"`);
  expect(rolloutSpec).toContain('resendsPayments: false');
  expect(rolloutSpec).toContain('korenet-payment-errors: teams-dispatcher-v14-payment-errors');
  expect(rolloutSpec).toContain('korenet-settlement-errors: teams-dispatcher-v14-settlement-errors');
  expect(rolloutSpec).toContain('korenet-infrastructure-errors: teams-dispatcher-v14-infrastructure-errors');
  expect(rolloutSpec).toContain('no synthetic failed-payment incident or fabricated Graph receipt');

  expect(rbac).toContain('resourceNames: ["msteams-notification", "payment-confirmation-ledger-bridge"]');
  expect(rbac).toContain('name: payment-response-v14-rollout-config-read');
  expect(rbac).toContain('resourceNames: ["teams-eventbus-channels"]');
  expect(bootstrap).toContain('kubectl apply -f deploy/k8s/mcp-runbook-executor/rbac-payment-response-v14-rollout.yaml');
  expect(bootstrap).toContain('kubectl auth can-i get configmap/teams-eventbus-channels');
  expect(read('Scripts/rb_payment_response_v14_rollout_001.py')).toContain('if value is not None');

  for (const entry of [
    'Scripts/rb_payment_response_v14_image_build_001.py',
    'Scripts/rb_payment_response_v14_rollout_001.py',
    `config/runbooks/${buildRunbookId}.yaml`,
    `config/runbooks/${rolloutRunbookId}.yaml`,
    'deploy/k8s/mcp-runbook-executor/rbac-payment-response-v14-rollout.yaml',
    'services/payment-confirmation-fabric/pcf/migrations/20261223_failed_response_state_domains.sql',
  ]) {
    expect(payload).toContain(`${entry}|${entry}`);
  }

  expect(migration).toContain('PAYMENT_COVERAGE');
  expect(migration).toContain('FAILED_RESPONSE_INCIDENT');
  expect(migration).not.toContain('DROP TABLE');
  expect(migration).not.toContain('TRUNCATE');
});
