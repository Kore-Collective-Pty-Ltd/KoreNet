import fs from 'node:fs';
import path from 'node:path';

const root = path.resolve(__dirname, '../../..');
const runbookId = 'RB-TEAMS-APPROVALS-MESSAGING-REPAIR-001';

test('Teams approvals messaging repair is fixed-target, registered, and packaged', () => {
  const index = fs.readFileSync(path.join(root, 'Tools', 'runbook-executor', 'src', 'index.ts'), 'utf8').replace(/\r\n/g, '\n');
  const freeze = fs.readFileSync(path.join(root, 'Tools', 'runbook-executor', 'src', 'changeFreeze.ts'), 'utf8');
  const dockerfile = fs.readFileSync(path.join(root, 'Tools', 'runbook-executor', 'Dockerfile'), 'utf8');
  const staging = fs.readFileSync(path.join(root, 'Scripts', 'deploy', 'stage-runbook-executor-context.ps1'), 'utf8');
  const spec = fs.readFileSync(path.join(root, 'config', 'runbooks', `${runbookId}.yaml`), 'utf8');
  const script = fs.readFileSync(path.join(root, 'Scripts', 'rb_teams_approvals_messaging_repair_001.py'), 'utf8');

  expect(index).toContain(`const TEAMS_APPROVALS_MESSAGING_REPAIR_RUNBOOK_ID =\n  '${runbookId}'`);
  expect(index).toContain('runbookId: TEAMS_APPROVALS_MESSAGING_REPAIR_RUNBOOK_ID');
  expect(index).toContain('runbookId === TEAMS_APPROVALS_MESSAGING_REPAIR_RUNBOOK_ID');
  expect(index).toContain("path.join('Scripts', 'rb_teams_approvals_messaging_repair_001.py')");
  expect(freeze).toContain(`'${runbookId}'`);
  expect(dockerfile).toContain('COPY Scripts/rb_teams_approvals_messaging_repair_001.py');
  expect(dockerfile).toContain(`COPY config/runbooks/${runbookId}.yaml`);
  expect(staging).toContain('Scripts/rb_teams_approvals_messaging_repair_001.py');
  expect(staging).toContain(`config/runbooks/${runbookId}.yaml`);

  expect(spec).toContain('namespace: korenet-servicebus-premium');
  expect(spec).toContain('topic: korenet-graph-events');
  expect(spec).toContain('subscription: teams-approval-integration');
  expect(spec).toContain('dryRunByDefault: false');
    expect(spec).toContain('amendedBy: owner-directive-2026-11-22');
    expect(spec).toContain('executablePosture: live-production');
  expect(script).toContain('if set(parameters) - {"executionIntentObject", "execute"}');
  expect(script).toContain('DefaultAzureCredential');
  expect(script).toContain('SUBSCRIPTION_URL');
  expect(script).not.toContain('subprocess.run');
  expect(script).not.toContain('def az_json');
  expect(script).not.toMatch(/keyvault\s+secret\s+(show|set)/i);
});
