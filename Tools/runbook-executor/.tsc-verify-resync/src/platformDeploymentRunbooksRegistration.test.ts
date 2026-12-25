import fs from 'node:fs';
import path from 'node:path';

const root = path.resolve(__dirname, '..', '..', '..');
const source = fs.readFileSync(path.join(__dirname, 'index.ts'), 'utf8');
const dockerfile = fs.readFileSync(path.resolve(__dirname, '..', 'Dockerfile'), 'utf8');

describe('platform deployment runbook registrations', () => {
  test('registers and dispatches the fixed Bob MCP first deployment', () => {
    const spec = fs.readFileSync(
      path.join(root, 'config', 'runbooks', 'rb-mcp-bob-first-deploy-001.yaml'),
      'utf8',
    );
    const workflow = fs.readFileSync(
      path.join(root, '.github', 'workflows', 'mcp-bob-first-deploy.yml'),
      'utf8',
    );
    expect(source).toContain("const MCP_BOB_FIRST_DEPLOY_RUNBOOK_ID = 'RB-MCP-BOB-FIRST-DEPLOY-001'");
    expect(source).toContain('runbookId: MCP_BOB_FIRST_DEPLOY_RUNBOOK_ID');
    expect(source).toContain('runbookId === MCP_BOB_FIRST_DEPLOY_RUNBOOK_ID');
    expect(source).toContain("path.join('Scripts', 'rb_mcp_bob_first_deploy_001.py')");
    expect(source).toContain("'korenet-infrastructure-errors'");
    expect(dockerfile).toContain('COPY Scripts/rb_mcp_bob_first_deploy_001.py');
    expect(spec).toContain('pnrPreflight: required');
    expect(spec).toContain('rs256ApprovalEnvelope: required');
    expect(spec).toContain('singleUseNonce: required');
    expect(spec).toContain('movesMoney: false');
    expect(workflow).toContain('bob_listVerificationTools');
    expect(workflow).toContain('rollback');
  });

  test('registers and dispatches the fixed unified-memory convergence', () => {
    const spec = fs.readFileSync(
      path.join(root, 'config', 'runbooks', 'rb-unified-memory-brain-convergence-001.yaml'),
      'utf8',
    );
    const workflow = fs.readFileSync(
      path.join(root, '.github', 'workflows', 'unified-memory-brain-convergence.yml'),
      'utf8',
    );
    expect(source).toContain("'RB-UNIFIED-MEMORY-BRAIN-CONVERGENCE-001'");
    expect(source).toContain('runbookId: UNIFIED_MEMORY_BRAIN_CONVERGENCE_RUNBOOK_ID');
    expect(source).toContain('runbookId === UNIFIED_MEMORY_BRAIN_CONVERGENCE_RUNBOOK_ID');
    expect(source).toContain("path.join('Scripts', 'rb_unified_memory_brain_convergence_001.py')");
    expect(dockerfile).toContain('COPY Scripts/rb_unified_memory_brain_convergence_001.py');
    expect(dockerfile).toContain('COPY Scripts/governed_workflow_dispatch.py');
    expect(spec).toContain('completeElevenImageMapRequired: true');
    expect(spec).toContain('restore-every-previous-image-in-reverse-order');
    expect(spec).toContain('movesMoney: false');
    for (const dependency of ['mcp-brain-db', 'mcp-vectormesh-db', 'mcp-signing-ed25519']) {
      expect(workflow).toContain(dependency);
    }
    expect(workflow).toContain('tac /tmp/brain-rolled');
  });
});
