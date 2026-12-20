import { readFileSync } from 'node:fs';
import { resolve } from 'node:path';

const root = resolve(__dirname, '..', '..', '..');
const runbookId = 'RB-INFRASTRUCTURE-EVENTS-TEAMS-DISPATCHER-ROLLOUT-001';

it('registers and packages the future-only infrastructure Teams dispatcher rollout', () => {
  const source = readFileSync(resolve(root, 'Tools/runbook-executor/src/index.ts'), 'utf8').replace(/\r\n/g, '\n');
  const dockerfile = readFileSync(resolve(root, 'Tools/runbook-executor/Dockerfile'), 'utf8');
  const workflow = readFileSync(
    resolve(root, '.github/workflows/runbook-executor-bootstrap-rollout.yml'),
    'utf8',
  );
  const spec = readFileSync(resolve(root, 'config/runbooks', `${runbookId}.yaml`), 'utf8');

  expect(source).toContain('INFRASTRUCTURE_EVENTS_TEAMS_DISPATCHER_ROLLOUT_RUNBOOK_ID');
  expect(source).toContain("requiredParams: ['image', 'executionIntentObject']");
  expect(source).toContain(
    "path.join(\n          'MSTeamsNotification.Module',\n          'Runbooks',",
  );
  expect(dockerfile).toContain(
    'COPY MSTeamsNotification.Module/Runbooks/rb_infrastructure_events_teams_dispatcher_rollout_001.py',
  );
  expect(dockerfile).toContain(`COPY config/runbooks/${runbookId}.yaml`);
  expect(workflow).toContain('rbac-infrastructure-events-teams-dispatcher.yaml');
  expect(spec).toContain(`confirmationPhrase: "CONFIRM RUNBOOK EXECUTION: ${runbookId}"`);
  expect(spec).toContain('historicalMessagesNotRead');
});