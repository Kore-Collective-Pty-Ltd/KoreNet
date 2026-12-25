import fs from 'node:fs';
import path from 'node:path';
import { MCP_VERIFICATION_ROLLOUT_RUNBOOK_ID as ID } from './verificationMcpRolloutRunbook';

test('registers fixed verification rollout behind existing arming and intent controls', () => {
  const index = fs.readFileSync(path.join(__dirname, 'index.ts'), 'utf8');
  const start = index.indexOf('runbookId: MCP_VERIFICATION_ROLLOUT_RUNBOOK_ID,');
  expect(start).toBeGreaterThan(0);
  const entry = index.slice(start, index.indexOf('runbookId: MCP_GENESIS_ROLLOUT_RUNBOOK_ID,', start));
  for (const required of ['eligibleOnlyAfterArming: true', 'executionIntentRequired: true', 'movesMoney: false', 'expectedUid', 'expectedSpecSha256', `config/runbooks/${ID}.yaml`]) expect(entry).toContain(required);
  expect(index).toContain('await dispatchVerificationMcpRolloutRunbook(corrId, confirmationPhrase, runbookId, parameters)');
  expect(index).toContain('rollback=${dispatched.rollback}');
});

test('packages the contract in a runtime payload stage without changing fleet scope', () => {
  const root = path.resolve(__dirname, '../../..');
  const dockerfile = fs.readFileSync(path.join(root, 'Tools/runbook-executor/Dockerfile'), 'utf8');
  expect(dockerfile).toContain(`COPY config/runbooks/${ID}.yaml ./config/runbooks/${ID}.yaml`);
  expect(fs.existsSync(path.join(root, `config/runbooks/${ID}.yaml`))).toBe(true);
  const fleet = fs.readFileSync(path.join(root, 'Scripts/rb_mcp_fleet_digest_rollout_001.py'), 'utf8');
  expect(fleet.split('SERVERS = (')[1]!.split(')')[0]).not.toContain('verification');
});
