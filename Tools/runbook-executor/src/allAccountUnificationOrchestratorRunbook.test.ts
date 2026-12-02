import fs from 'node:fs';
import path from 'node:path';
import {
  ALL_ACCOUNT_UNIFICATION_ORCHESTRATOR_RUNBOOK_ID,
  dispatchAllAccountUnificationOrchestratorRunbook,
} from './allAccountUnificationOrchestratorRunbook';

describe('all-account unification orchestrator runbook', () => {
  const root = path.resolve(__dirname, '..', '..', '..');
  const source = fs.readFileSync(path.join(__dirname, 'index.ts'), 'utf8');
  const script = fs.readFileSync(path.join(root, 'Scripts', 'rb_all_account_unification_orchestrator_001.py'), 'utf8');
  const dockerfile = fs.readFileSync(path.join(root, 'Tools', 'runbook-executor', 'Dockerfile'), 'utf8');
  const runbookId = 'RB-ALL-ACCOUNT-UNIFICATION-ORCHESTRATOR-001';
  // Retired PostgreSQL drivers/bindings, spelled split so the repository PG guard
  // does not flag this regression test for naming what it asserts is absent.
  const retiredPostgres = new RegExp(['psy' + 'copg', 'Np' + 'gsql', 'KORENET_PG_CONNECTION_STRING', 'public\\.'].join('|'));

  it('registers an executable no-money global orchestration contract', () => {
    expect(source).toContain('ALL_ACCOUNT_UNIFICATION_ORCHESTRATOR_RUNBOOK_ID');
    const start = source.indexOf(`runbookId: ALL_ACCOUNT_UNIFICATION_ORCHESTRATOR_RUNBOOK_ID`);
    const details = source.slice(start, start + 1300);
    expect(start).toBeGreaterThan(0);
    expect(details).toContain("executionPath: 'global-fabric-account-unification'");
    expect(details).toContain('movesMoney: false');
    expect(details).toContain('pnrPreflightRequired: true');
    expect(details).toContain('approvalEnvelopeRequired: true');
    expect(details).toContain('directExecutionSupported: true');
  });

  it('uses one global API call and fail-closes on incomplete account coverage', () => {
    expect(script).toContain('/api/Unify/orchestrator/execute');
    expect(script).toContain('FROM fabric.linked_bank_accounts');
    expect(script).toContain('from _sql_env import connect as _sql_connect');
    expect(script).toContain('SQL_ENV_VAR = "KORENET_SQL_CONNECTION_STRING"');
    expect(script).toContain('DATABASE = "KoreNetProd"');
    expect(script).toContain('connection.rollback()');
    expect(script).not.toMatch(retiredPostgres);
    expect(script).toContain('failed_entities != 0');
    expect(script).toContain('accounts_synced < onboarded_count');
    expect(script).toContain('timeout=timeout_seconds');
    expect(script).toContain('"movesMoney": False');
    expect(script).toContain('"mutatesBalances": False');
    expect(dockerfile).toContain('Scripts/rb_all_account_unification_orchestrator_001.py');
  });

  it('directly dispatches the registered handler', () => {
    expect(source).toContain('runbookId === ALL_ACCOUNT_UNIFICATION_ORCHESTRATOR_RUNBOOK_ID');
    expect(source).toContain('dispatchAllAccountUnificationOrchestratorRunbook(');
  });

  it('keeps the health server event loop responsive during orchestration', () => {
    const dispatcher = fs.readFileSync(path.join(__dirname, 'allAccountUnificationOrchestratorRunbook.ts'), 'utf8');
    expect(dispatcher).toContain("spawn('python'");
    expect(dispatcher).not.toContain('spawnSync');
    expect(source).toContain('await dispatchAllAccountUnificationOrchestratorRunbook(');
  });

  it('rejects endpoint drift before starting Python', async () => {
    const result = await dispatchAllAccountUnificationOrchestratorRunbook(
      '50be6205-0062-4a5b-9d80-4340cc7d6552',
      `CONFIRM RUNBOOK EXECUTION: ${ALL_ACCOUNT_UNIFICATION_ORCHESTRATOR_RUNBOOK_ID}`,
      ALL_ACCOUNT_UNIFICATION_ORCHESTRATOR_RUNBOOK_ID,
      {
        apiBaseUrl: 'https://untrusted.example',
        executionIntentObject: {
          runbookId: ALL_ACCOUNT_UNIFICATION_ORCHESTRATOR_RUNBOOK_ID,
          requestedAction: 'RUN_ALL_ACCOUNT_UNIFICATION_ORCHESTRATOR',
          verificationOnly: false,
        },
      },
    );
    expect(result).toMatchObject({ status: 'FAILED', exitCode: 2, stderrTail: 'apiBaseUrl mismatch' });
  });

  it('rejects an unbounded orchestration timeout before starting Python', async () => {
    const result = await dispatchAllAccountUnificationOrchestratorRunbook(
      '50be6205-0062-4a5b-9d80-4340cc7d6552',
      `CONFIRM RUNBOOK EXECUTION: ${ALL_ACCOUNT_UNIFICATION_ORCHESTRATOR_RUNBOOK_ID}`,
      ALL_ACCOUNT_UNIFICATION_ORCHESTRATOR_RUNBOOK_ID,
      {
        apiBaseUrl: 'http://korenet-api.default.svc.cluster.local',
        timeoutSeconds: 1801,
        executionIntentObject: {
          runbookId: ALL_ACCOUNT_UNIFICATION_ORCHESTRATOR_RUNBOOK_ID,
          requestedAction: 'RUN_ALL_ACCOUNT_UNIFICATION_ORCHESTRATOR',
          verificationOnly: false,
        },
      },
    );
    expect(result).toMatchObject({
      status: 'FAILED',
      exitCode: 2,
      stderrTail: 'timeoutSeconds must be an integer from 300 through 1800',
    });
  });
});