import { spawnSync } from 'node:child_process';
import { existsSync, readFileSync } from 'node:fs';
import { resolve } from 'node:path';
import { parse } from 'yaml';
import { SCRIPT_RUNBOOK_SCRIPTS } from './scriptRunbookRegistry';

const root = resolve(__dirname, '..', '..', '..');
const index = readFileSync(resolve(__dirname, 'index.ts'), 'utf8');
const payload = readFileSync(resolve(root, 'Tools/runbook-executor/runtime-payload-manifest.txt'), 'utf8');
const stager = readFileSync(resolve(root, 'Scripts/deploy/stage-runbook-executor-context.ps1'), 'utf8');

const legs = [
  {
    key: 'sbs_eswatini',
    constant: 'SBS_ESWATINI_EDGE_OBSERVER_ROLLOUT_RUNBOOK_ID',
    runbookId: 'RB-SBS-ESWATINI-EDGE-OBSERVER-ROLLOUT-001',
    script: 'Scripts/rb_sbs_eswatini_edge_observer_rollout_001.py',
    specPath: 'config/runbooks/RB-SBS-ESWATINI-EDGE-OBSERVER-ROLLOUT-001.yaml',
    disableEnv: 'RUNBOOK_DISABLE_SBS_ESWATINI_EDGE_OBSERVER_ROLLOUT',
    action: 'ROLLOUT_SBS_ESWATINI_EDGE_OBSERVER_SHADOW',
    namespace: 'bank-sbswszmb',
    host: 'sbs.edge.korenet.cloud',
    pairing: 'config/usettl/pairing-manifests/sbs-eswatini.json',
    edgeConfig: 'Infrastructure/edge-nodes/configs/sbs_eswatini.yaml',
  },
  {
    key: 'cbe_eswatini',
    constant: 'CBE_ESWATINI_EDGE_OBSERVER_ROLLOUT_RUNBOOK_ID',
    runbookId: 'RB-CBE-ESWATINI-EDGE-OBSERVER-ROLLOUT-001',
    script: 'Scripts/rb_cbe_eswatini_edge_observer_rollout_001.py',
    specPath: 'config/runbooks/RB-CBE-ESWATINI-EDGE-OBSERVER-ROLLOUT-001.yaml',
    disableEnv: 'RUNBOOK_DISABLE_CBE_ESWATINI_EDGE_OBSERVER_ROLLOUT',
    action: 'ROLLOUT_CBE_ESWATINI_EDGE_OBSERVER_SHADOW',
    namespace: 'bank-swazszmb',
    host: 'cbe.edge.korenet.cloud',
    pairing: 'config/usettl/pairing-manifests/cbe-eswatini.json',
    edgeConfig: 'Infrastructure/edge-nodes/configs/cbe_eswatini.yaml',
  },
] as const;

describe('Eswatini edge observer rollout registrations', () => {
  test.each(legs.map((leg) => [leg.runbookId, leg] as const))(
    '%s is active, gated, registered, and bound to its handler',
    (_id, leg) => {
      expect(SCRIPT_RUNBOOK_SCRIPTS[leg.runbookId]).toBe(leg.script);
      const start = index.indexOf(`runbookId: ${leg.constant},`);
      expect(start).toBeGreaterThan(-1);
      const registration = index.slice(start, index.indexOf('\n  },', start));
      for (const field of [
        'registered: true',
        'eligibleOnlyAfterArming: true',
        'executionIntentRequired: true',
        'pnrPreflightRequired: true',
        'approvalEnvelopeRequired: true',
        'executable: true',
        "executionPath: 'python-script'",
        `confirmationPhrase: 'CONFIRM RUNBOOK EXECUTION: ${leg.runbookId}'`,
        `scriptPath: '${leg.script}'`,
        'movesMoney: false',
        'setsCustomerVisible: false',
        'idempotent: true',
        'autoRollbackOnFailure: true',
        "risk: 'HIGH'",
        `specPath: '${leg.specPath}'`,
        "registrationStatus: 'ACTIVE'",
        "implementationStatus: 'READY'",
        leg.disableEnv,
      ]) {
        expect(registration).toContain(field);
      }
      const dispatchStart = index.indexOf(`} else if (runbookId === ${leg.constant})`);
      expect(dispatchStart).toBeGreaterThan(-1);
      const dispatch = index.slice(dispatchStart, dispatchStart + 1200);
      expect(dispatch).toContain('await dispatchSimplePythonRunbookAsync(');
      expect(dispatch).toContain(`path.join('Scripts', '${leg.script.split('/').pop()}')`);
      expect(dispatch).toContain("event: 'RUNBOOK_EXECUTION_FAILED'");
    },
  );

  test.each(legs.map((leg) => [leg.runbookId, leg] as const))(
    'spec and handler for %s preserve the shadow-only non-financial contract',
    (_id, leg) => {
      expect(existsSync(resolve(root, leg.script))).toBe(true);
      expect(existsSync(resolve(root, leg.specPath))).toBe(true);
      const spec = parse(readFileSync(resolve(root, leg.specPath), 'utf8')) as Record<string, any>;
      expect(spec.runbookId).toBe(leg.runbookId);
      expect(spec.status).toBe('ACTIVE');
      expect(spec.confirmationPhrase).toBe(`CONFIRM RUNBOOK EXECUTION: ${leg.runbookId}`);
      expect(spec.contract).toMatchObject({
        movesMoney: false,
        submitsBankInstructions: false,
        shadowModeOnly: true,
        idempotent: true,
        pnrPreflightRequired: true,
        approvalEnvelopeRequired: true,
        confirmationPhraseRequired: true,
        dryRunByDefault: true,
        rollbackOnFailure: true,
        zeroReplicasAccepted: false,
        zeroEndpointsAccepted: false,
        bankServerReadOnly: true,
        bankServerBicScopeRequired: true,
      });
      expect(spec.executionIntent).toMatchObject({
        requestedAction: leg.action,
        movesMoney: false,
        financialExecution: false,
        enablesPaymentRails: false,
        linksVaults: false,
      });
      expect(spec.target.namespaces).toEqual([leg.namespace]);
      expect(spec.target.gatewayHosts).toEqual([leg.host]);
      expect(spec.implementation.scriptPath).toBe(leg.script);

      const script = readFileSync(resolve(root, leg.script), 'utf8');
      expect(script).toContain(`RUNBOOK_ID = "${leg.runbookId}"`);
      expect(script).toContain(`EXPECTED_REQUESTED_ACTION = "${leg.action}"`);
      expect(script).toContain(`"${leg.key}": ("${leg.namespace}"`);
      expect(script).toContain(`"${leg.key}": "${leg.host}"`);
      expect(script).toContain('"sqlServerFqdn"');
      expect(script).toContain('UNVERIFIED-DEFERRED');
      expect(script).toContain('rollback_dns_records');
      expect(script).not.toContain('"sqlHost"');
    },
  );

  test('executor payload stages the handlers, specs, chart, edge configs, and pairing manifests', () => {
    expect(payload).not.toMatch(/^(<<<<<<<|=======|>>>>>>>)/m);
    const lines = payload.trim().split('\n');
    const entries = new Set(lines.map((line) => line.split('|', 1)[0]));
    for (const leg of legs) {
      for (const rel of [
        leg.script,
        leg.specPath,
        leg.pairing,
        leg.edgeConfig,
        'Infrastructure/edge-nodes/helm/korenet-edge/Chart.yaml',
        'Infrastructure/edge-nodes/helm/korenet-edge/values.yaml',
        'Infrastructure/edge-nodes/helm/korenet-edge/values.schema.json',
        'Infrastructure/edge-nodes/helm/korenet-edge/templates/gateway-deployment.yaml',
        'Infrastructure/edge-nodes/helm/korenet-edge/templates/gateway-configmap.yaml',
      ]) {
        expect(entries).toContain(rel);
      }
      expect(stager).toContain(`Copy-RepoPath "${leg.pairing}"`);
    }
    const missing = lines
      .map((line) => line.split('|', 1)[0])
      .filter((rel) => rel && !existsSync(resolve(root, rel)));
    expect(missing).toEqual([]);
  });

  const python = spawnSync('python', ['-c', 'import yaml'], { encoding: 'utf8' });
  const itIfPythonYaml = python.error || python.status !== 0 ? test.skip : test;

  itIfPythonYaml.each(legs.map((leg) => [leg.runbookId, leg] as const))(
    'handler %s fails closed without the exact confirmation phrase',
    (_id, leg) => {
      const result = spawnSync('python', [resolve(root, leg.script)], {
        env: {
          ...process.env,
          PYTHONUTF8: '1',
          KORENET_RUNBOOK_ID: leg.runbookId,
          KORENET_CONFIRMATION_PHRASE: '',
          KORENET_CORRELATION_ID: 'test-correlation',
          KORENET_RUNBOOK_PARAMETERS: '{}',
        },
        encoding: 'utf8',
        timeout: 30_000,
      });
      expect(result.status).not.toBe(0);
      expect(`${result.stdout ?? ''}${result.stderr ?? ''}`).toMatch(/confirmation phrase mismatch/i);
    },
  );
});
