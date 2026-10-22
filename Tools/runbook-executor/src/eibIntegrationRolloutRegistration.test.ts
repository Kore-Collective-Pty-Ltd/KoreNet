import { readFileSync } from 'node:fs';
import { resolve } from 'node:path';
import { parse } from 'yaml';

const root = resolve(__dirname, '..', '..', '..');
const source = readFileSync(resolve(__dirname, 'index.ts'), 'utf8');
const dockerfile = readFileSync(resolve(__dirname, '..', 'Dockerfile'), 'utf8');

describe('approved EIB native rollout source registration', () => {
  it('registers the native catalog and listing with execution disabled by default', () => {
    expect(source).toContain('dispatchEibIntegrationRolloutRunbookAsync');
    expect(source.match(/runbookId: EIB_INTEGRATION_ROLLOUT_RUNBOOK_ID/g)).toHaveLength(2);
    expect(source.match(/parseBooleanEnv\('RUNBOOK_DISABLE_EIB_INTEGRATION_ROLLOUT', true\)/g)).toHaveLength(3);
    expect(source).toContain("CONFIRM RUNBOOK EXECUTION: RB-EIB-INTEGRATION-ROLLOUT-001");
  });

  it('binds request correlation and refreshes PNR, freeze and accepted-approval lifetime', () => {
    const branch = source.slice(source.indexOf('} else if (runbookId === EIB_INTEGRATION_ROLLOUT_RUNBOOK_ID)'),
      source.indexOf('} else if (runbookId === SA_BANK_EDGE_IMAGES_BUILD_RUNBOOK_ID)'));
    expect(branch).toContain('input.correlationId !== corrId');
    expect(branch).toContain('eibIntegrationRolloutInputSchema.safeParse(parameters)');
    expect(branch).toContain('EIB request parameters rejected; details redacted');
    expect(branch).not.toContain('eibIntegrationRolloutInputSchema.parse(parameters)');
    expect(branch).toContain('evaluateChangeFreeze(runbookId)');
    expect(branch).toContain('pnrPreflightDisabled: false');
    expect(branch).toContain('Date.parse(envelope.expiresAt)');
    expect(branch).not.toContain('consume(');
    expect(branch).toContain("unknown ? 'UNKNOWN' : 'FAILED'");
    expect(branch).toContain('reconciliation: dispatched, retryAllowed: false');
  });

  it('packages the spec and leaves bootstrap exemptions untouched', () => {
    expect(dockerfile).toContain('COPY config/runbooks/RB-EIB-INTEGRATION-ROLLOUT-001.yaml');
    const freeze = readFileSync(resolve(__dirname, 'changeFreeze.ts'), 'utf8');
    expect(freeze).not.toContain('RB-EIB-INTEGRATION-ROLLOUT-001');
    expect(source.slice(source.indexOf('const pnrBootstrapPreflightExempt'),
      source.indexOf('if (pnrBootstrapPreflightExempt &&'))).not.toContain('EIB_INTEGRATION_ROLLOUT_RUNBOOK_ID');
  });

  it('keeps the spec scoped to first install and the flat native schema', () => {
    const spec = parse(readFileSync(resolve(root, 'config/runbooks/RB-EIB-INTEGRATION-ROLLOUT-001.yaml'), 'utf8'));
    expect(spec.runbookId).toBe('RB-EIB-INTEGRATION-ROLLOUT-001');
    expect(spec.scope.namespace).toBe('default');
    expect(spec.scope.firstInstallOnly).toBe(true);
    expect(spec.liveRegistered).toBe(false);
    expect(spec.parameters.required).toContain('correlationId');
    expect(spec.parameters.required).not.toContain('proposal');
  });
});