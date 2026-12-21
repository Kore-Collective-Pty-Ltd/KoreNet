import { existsSync, readFileSync } from 'node:fs';
import { resolve } from 'node:path';
import { runInNewContext } from 'node:vm';
import ts from 'typescript';
import { CHAT_GADGET_SCRIPT_HANDLERS, chatGadgetRolloutRegistrations } from './chatGadgetRolloutRegistration';

const root = resolve(__dirname, '..', '..', '..');

describe('owner-authorized Chat and Gadget source registrations', () => {
  test('remain disabled unless each exact enablement flag is literal true', () => {
    expect(chatGadgetRolloutRegistrations({}).every((r) => r.disabledForExecution)).toBe(true);
    const registrations = chatGadgetRolloutRegistrations({
      RUNBOOK_ENABLE_CHAT_GATEWAY_ROLLOUT: 'true', RUNBOOK_ENABLE_GADGET_PORTAL_ROLLOUT: 'TRUE',
    });
    expect(registrations[0].disabledForExecution).toBe(false);
    expect(registrations[1].disabledForExecution).toBe(true);
    expect(registrations[2].disabledForExecution).toBe(true);
    const enabled = chatGadgetRolloutRegistrations({ RUNBOOK_ENABLE_GADGET_AUDIT_BACKEND_REPAIR: 'true' });
    expect(enabled[2].disabledForExecution).toBe(false);
    expect(enabled[2].requiredParams).toContain('allowAuditSenderGrant');
    expect(enabled[2].setsCustomerVisible).toBe(false);
  });

  test('retain all existing execution gates and exact fixed handlers', () => {
    for (const r of chatGadgetRolloutRegistrations({})) {
      expect(r.executionIntentRequired).toBe(true);
      expect(r.eligibleOnlyAfterArming).toBe(true);
      expect(r.pnrPreflightRequired).toBe(true);
      expect(r.approvalEnvelopeRequired).toBe(true);
      expect(r.movesMoney).toBe(false);
      expect(r.confirmationPhrase).toBe(`CONFIRM RUNBOOK EXECUTION: ${r.runbookId}`);
      expect(r.scriptPath).toBe(CHAT_GADGET_SCRIPT_HANDLERS[r.runbookId]);
      expect(existsSync(resolve(root, r.scriptPath))).toBe(true);
      expect(existsSync(resolve(root, r.specPath))).toBe(true);
    }
  });

  test('wire both listing surfaces and the existing gated Python dispatcher', () => {
    const index = readFileSync(resolve(__dirname, 'index.ts'), 'utf8').replace(/\r\n/g, '\n');
    expect(index.split('...chatGadgetRolloutRegistrations()')).toHaveLength(3);
    expect(index).toContain('const dispatched = CHAT_GADGET_SCRIPT_HANDLERS[runbookId]');
    expect(index).toContain('? await dispatchSimplePythonRunbookAsync(');
    const dockerfile = readFileSync(resolve(root, 'Tools/runbook-executor/Dockerfile'), 'utf8');
    const copyInputs = dockerfile.split(/\r?\n/)
      .filter((line) => line.startsWith('COPY ') && !line.includes('--from='))
      .flatMap((line) => line.trim().split(/\s+/).slice(1, -1));
    const stager = readFileSync(resolve(root, 'Scripts/deploy/stage-runbook-executor-context.ps1'), 'utf8');
    for (const r of chatGadgetRolloutRegistrations({})) {
      for (const path of [r.scriptPath, r.specPath]) {
        expect(copyInputs).toContain(path);
        expect(stager).toContain(`Copy-RepoPath "${path}"`);
      }
    }
  });

  test('surface backend stdout diagnostics when stderr is empty without changing other handlers', () => {
    const index = readFileSync(resolve(__dirname, 'index.ts'), 'utf8').replace(/\r\n/g, '\n');
    const parsed = ts.createSourceFile('index.ts', index, ts.ScriptTarget.ES2022, true);
    const helpers = parsed.statements.filter(
      (node) => ts.isFunctionDeclaration(node)
        && ['primaryScriptDetail', 'buildRunbookExecutionMessage'].includes(node.name?.text ?? '')
    ).map((node) => node.getText(parsed)).join('\n');
    const javascript = ts.transpileModule(helpers, {
      compilerOptions: { target: ts.ScriptTarget.ES2022 },
    }).outputText;
    const message: unknown = runInNewContext(
      `${javascript}\nbuildRunbookExecutionMessage(runbookId, dispatched)`,
      {
        runbookId: 'RB-GADGET-AUDIT-BACKENDS-REPAIR-001',
        dispatched: {
          status: 'FAILED', exitCode: 1, stderrTail: '',
          stdoutTail: JSON.stringify({
            status: 'FAILED',
            reason: 'Kubernetes get secretproviderclass failed (Forbidden); sensitive output withheld',
          }),
        },
      }
    );
    expect(message).toContain('get secretproviderclass failed (Forbidden)');
    expect(index).toContain(
      "runbookId === 'RB-GADGET-AUDIT-BACKENDS-REPAIR-001' || runbookId === GADGET_AUDIT_READ_ID\n"
      + '            ? result.message\n'
      + '            : `[RUNBOOK] ${runbookId} failed: ${dispatched.stderrTail}`'
    );
  });
});
