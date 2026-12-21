import fs from 'node:fs';
import path from 'node:path';

const root = path.resolve(__dirname, '../../..');
const runbookId = 'RB-AUDIT-TOPIC-CAPACITY-REPAIR-001';
const infrastructureEventsRunbookId = 'RB-INFRASTRUCTURE-EVENTS-CAPACITY-REPAIR-001';

test('audit topic capacity repair is fixed-target, bootstrap-audited, registered, and packaged', () => {
  const index = fs.readFileSync(path.join(root, 'Tools', 'runbook-executor', 'src', 'index.ts'), 'utf8');
  const freeze = fs.readFileSync(path.join(root, 'Tools', 'runbook-executor', 'src', 'changeFreeze.ts'), 'utf8');
  const dockerfile = fs.readFileSync(path.join(root, 'Tools', 'runbook-executor', 'Dockerfile'), 'utf8');
  const staging = fs.readFileSync(path.join(root, 'Scripts', 'deploy', 'stage-runbook-executor-context.ps1'), 'utf8');
  const spec = fs.readFileSync(path.join(root, 'config', 'runbooks', `${runbookId}.yaml`), 'utf8');
  const script = fs.readFileSync(path.join(root, 'Scripts', 'rb_audit_topic_capacity_repair_001.py'), 'utf8');

  expect(index).toContain(`const AUDIT_TOPIC_CAPACITY_REPAIR_RUNBOOK_ID = '${runbookId}'`);
  expect(index).toContain(infrastructureEventsRunbookId);
  expect(index).toContain('runbookId: AUDIT_TOPIC_CAPACITY_REPAIR_RUNBOOK_ID');
  expect(index).toContain('CAPACITY_BOOTSTRAP_RUNBOOK_IDS.has(runbookId)');
  expect(index).toContain("path.join('Scripts', 'rb_audit_topic_capacity_repair_001.py')");
  expect(index).toContain("path.join('Scripts', 'rb_infrastructure_events_capacity_repair_001.py')");
  expect(index).toContain('const authorizationAuditTopic = CAPACITY_BOOTSTRAP_RUNBOOK_IDS.has(runbookId)');
  expect(index).toContain('const completionAuditTopic = CAPACITY_BOOTSTRAP_RUNBOOK_IDS.has(runbookId)');
  expect(index).toContain('const failureAuditTopic = CAPACITY_BOOTSTRAP_RUNBOOK_IDS.has(runbookId)');
  expect(index).toContain("? 'quest-decision-log'");
  expect(freeze).toContain(`'${runbookId}'`);
  expect(freeze).toContain(`'${infrastructureEventsRunbookId}'`);
  expect(dockerfile).toContain('COPY Scripts/rb_audit_topic_capacity_repair_001.py');
  expect(dockerfile).toContain('ln -s /usr/bin/python3 /usr/local/bin/python');
  expect(dockerfile).toContain(`COPY config/runbooks/${runbookId}.yaml`);
  expect(staging).toContain('Scripts/rb_audit_topic_capacity_repair_001.py');
  expect(staging).toContain(`config/runbooks/${runbookId}.yaml`);
  expect(staging).toContain('Scripts/rb_infrastructure_events_capacity_repair_001.py');
  expect(staging).toContain(`config/runbooks/${infrastructureEventsRunbookId}.yaml`);

  expect(spec).toContain('topic: korenet-infrastructure-errors');
  expect(spec).toContain('targetMaxSizeInMegabytes: 5120');
  expect(spec).toContain('bootstrapAuditTopic: quest-decision-log');
  expect(script).not.toMatch(/servicebus[\s\S]*message\s+(receive|delete|complete|deadletter)/i);
});
