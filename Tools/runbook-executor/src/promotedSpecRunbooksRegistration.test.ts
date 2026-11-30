import { spawnSync } from 'node:child_process';
import { existsSync, readFileSync } from 'node:fs';
import { resolve } from 'node:path';
import { parse } from 'yaml';

const ROOT = resolve(__dirname, '..', '..', '..');
const index = readFileSync(resolve(__dirname, 'index.ts'), 'utf8');
const registry = readFileSync(resolve(__dirname, 'scriptRunbookRegistry.ts'), 'utf8');

describe('Inspector Gadget rollout registration', () => {
  const runbookId = 'RB-INSPECTORGADGET-ROLLOUT-001';
  const script = 'Scripts/rb_inspectorgadget_rollout_001.py';
  const specPath = `config/runbooks/${runbookId}.yaml`;

  test('binds an active registration to the shared gated Python dispatcher', () => {
    expect(registry).toContain(`'${runbookId}': '${script}'`);
    const start = index.indexOf(`runbookId: '${runbookId}'`);
    expect(start).toBeGreaterThan(-1);
    const registration = index.slice(start, index.indexOf('\n  },', start));
    for (const field of ['registered: true', 'eligibleOnlyAfterArming: true',
      'executionIntentRequired: true', 'pnrPreflightRequired: true',
      'approvalEnvelopeRequired: true', "registrationStatus: 'ACTIVE'",
      "implementationStatus: 'READY'", 'RUNBOOK_DISABLE_INSPECTORGADGET_ROLLOUT']) {
      expect(registration).toContain(field);
    }
    expect(index).toContain('} else if (SCRIPT_RUNBOOK_SCRIPTS[runbookId])');
    expect(index).toContain(`CONFIRM RUNBOOK EXECUTION: ${runbookId}`);
  });

  test('packages the real handler and spec in the runtime image', () => {
    const dockerfile = readFileSync(resolve(ROOT, 'Tools/runbook-executor/Dockerfile'), 'utf8');
    const stager = readFileSync(resolve(ROOT, 'Scripts/deploy/stage-runbook-executor-context.ps1'), 'utf8');
    expect(existsSync(resolve(ROOT, script))).toBe(true);
    expect(dockerfile).toContain(`COPY ${script} ./${script}`);
    expect(dockerfile).toContain(`COPY ${specPath} ./${specPath}`);
    expect(stager).toContain(`Copy-RepoPath "${script}"`);
    expect(stager).toContain(`Copy-RepoPath "${specPath}"`);
    const spec = parse(readFileSync(resolve(ROOT, specPath), 'utf8'));
    expect(spec.runbookId).toBe(runbookId);
    expect(spec.status).toBe('ACTIVE');
    expect(spec.implementation.scriptPath).toBe(script);
    expect(spec.contract.dryRunByDefault).toBe(false);
    expect(spec.contract.pnrPreflightRequired).toBe(true);
    expect(spec.contract.rs256ApprovalEnvelopeRequired).toBe(true);
    expect(spec.target.deployment).toBe('inspectorgadget');
    expect(spec.target.namespace).toBe('default');
  });

  test('additive recovery preserves the base executor and restores only approved assets', () => {
    const recovery = readFileSync(resolve(ROOT, 'Tools/runbook-executor/Dockerfile.inspectorgadget-registration'), 'utf8');
    expect(recovery).toContain('FROM ${EXECUTOR_BASE_IMAGE} AS registration');
    const runtime = recovery.slice(recovery.lastIndexOf('FROM ${EXECUTOR_BASE_IMAGE}'));
    expect(runtime).not.toContain('USER root');
    expect(runtime).not.toContain('ENTRYPOINT');
    expect(runtime).not.toContain('CMD ');
    expect(recovery).toContain('Runbook registry conflict');
    expect(recovery).toContain('fs.appendFileSync');
    expect(recovery).toContain(`COPY ${script} /app/${script}`);
    expect(recovery).toContain(`COPY ${specPath} /app/${specPath}`);
  });
});

describe('KoreOne CHIP executor enablement candidate', () => {
  test('preserves the current immutable base and changes only the approved CHIP eligibility flag', () => {
    const dockerfile = readFileSync(resolve(ROOT, 'Tools/runbook-executor/Dockerfile.koreone-chip-enable'), 'utf8');
    const instructions = dockerfile.trim().split(/\r?\n/);
    expect(instructions).toEqual([
      'ARG EXECUTOR_BASE_IMAGE',
      'FROM ${EXECUTOR_BASE_IMAGE}',
      'ENV RUNBOOK_DISABLE_KOREONE_CHIP_ROLLOUT=false',
    ]);
    expect(dockerfile).not.toContain('RUNBOOK_DISABLE_KOREONE_CHIP_SQL_SYNC');
    expect(dockerfile).not.toContain('RUNBOOK_DISABLE_ZERO_REPLICA_PIN_SCALE');
  });

  test('build helper seals and passes the staged Dockerfile by explicit path', () => {
    const helper = readFileSync(resolve(ROOT, 'Scripts/deploy/build_chip_enablement_candidate.ps1'), 'utf8');
    expect(helper).toContain('[switch]$ValidateOnly');
    expect(helper).toContain('--file $dockerfile');
    expect(helper).toContain('Get-FileHash -LiteralPath $dockerfile');
    expect(helper).toContain('Staged candidate hash differs from the reviewed recipe.');
    expect(helper).toContain('get deployment mcp-runbook-executor -n korenet-copilot -o json');
    expect(helper).toContain('Refusing a stale build.');
    expect(helper).toContain("--build-arg ('EXECUTOR_BASE_IMAGE=' + $BaseImage)");
    expect(helper).toContain("status = 'VERIFIED_NOT_DEPLOYED'");
    expect(helper).toContain('Candidate filesystem differs from the live base.');
    expect(helper).toContain('Candidate changes unrelated runtime configuration.');
    expect(helper).not.toMatch(/kubectl\s+(patch|apply|set|delete|scale)\b/);
  });
});

interface Leg {
  runbookId: string;
  specPath: string;
  script: string;
  disableEnv: string;
  movesMoney: boolean;
  setsCustomerVisible: boolean;
  risk: 'HIGH' | 'CRITICAL';
  confirmationPhrase: string;
  // DR restore inverts the PNR gate (value plane must be frozen); all others
  // require the standard armed-state preflight upstream.
  pnrPreflight?: boolean;
}

const LEGS: Leg[] = [
  {
    runbookId: 'RB-CAPITEC-ABSA-1B-SAMOS-T0-001',
    specPath: 'config/runbooks/rb-capitec-absa-1b-samos-t0-001.yaml',
    script: 'runbooks/RB-CAPITEC-ABSA-1B-SAMOS-T0-001.py',
    disableEnv: 'RUNBOOK_DISABLE_CAPITEC_ABSA_SAMOS_1B',
    movesMoney: true,
    setsCustomerVisible: false,
    risk: 'CRITICAL',
    confirmationPhrase: 'CONFIRM RUNBOOK EXECUTION: RB-CAPITEC-ABSA-1B-SAMOS-T0-001',
  },
  {
    runbookId: 'RB-ETH-KKUSD-TRANSFER-100K-001',
    specPath: 'config/runbooks/rb-eth-kkusd-transfer-100k-001.yaml',
    script: 'runbooks/RB-ETH-KKUSD-TRANSFER-100K-001.py',
    disableEnv: 'RUNBOOK_DISABLE_ETH_KKUSD_100K',
    movesMoney: true,
    setsCustomerVisible: false,
    risk: 'CRITICAL',
    confirmationPhrase: 'CONFIRM RUNBOOK EXECUTION: RB-ETH-KKUSD-TRANSFER-100K-001',
  },
  {
    runbookId: 'RB-IBUTHO-DEFENCE-STDBANK-TRUSTED-LINK-V1',
    specPath: 'config/runbooks/rb-ibutho-defence-stdbank-trusted-link-v1.yaml',
    script: 'runbooks/RB-IBUTHO-DEFENCE-STDBANK-TRUSTED-LINK-V1.py',
    disableEnv: 'RUNBOOK_DISABLE_IBUTHO_TRUSTED_LINK',
    movesMoney: false,
    setsCustomerVisible: false,
    risk: 'HIGH',
    confirmationPhrase: 'CONFIRM RUNBOOK EXECUTION: RB-IBUTHO-DEFENCE-STDBANK-TRUSTED-LINK-V1',
  },
  {
    runbookId: 'RB-METROBANK-CHF-500M-FIDELITER-GLOBAL-RESYNC-20260612',
    specPath: 'config/runbooks/rb-metrobank-chf-500m-fideliter-global-resync-20260612.yaml',
    script: 'runbooks/RB-METROBANK-CHF-500M-FIDELITER-GLOBAL-RESYNC-20260612.py',
    disableEnv: 'RUNBOOK_DISABLE_METROBANK_CHF_RESYNC',
    movesMoney: true,
    setsCustomerVisible: false,
    risk: 'CRITICAL',
    confirmationPhrase: 'CONFIRM RUNBOOK EXECUTION: RB-METROBANK-CHF-500M-FIDELITER-GLOBAL-RESYNC-20260612',
  },
  {
    runbookId: 'RB-SWIFT-RMA-WELLS-FARGO-US-BANK-001',
    specPath: 'config/runbooks/rb-swift-rma-wells-fargo-us-bank-001.yaml',
    script: 'runbooks/RB-SWIFT-RMA-WELLS-FARGO-US-BANK-001.py',
    disableEnv: 'RUNBOOK_DISABLE_SWIFT_RMA_WELLS_FARGO',
    movesMoney: false,
    setsCustomerVisible: false,
    risk: 'HIGH',
    confirmationPhrase: 'CONFIRM RUNBOOK EXECUTION: RB-SWIFT-RMA-WELLS-FARGO-US-BANK-001',
  },
  {
    runbookId: 'RB-FNB-CAPITEC-PAYSHAP-500ZAR-T0-20260616',
    specPath: 'config/runbooks/rb-fnb-capitec-payshap-500zar-t0-20260616.yaml',
    script: 'Scripts/execute_fnb_capitec_payshap_500zar_t0_runbook.py',
    disableEnv: 'RUNBOOK_DISABLE_FNB_CAPITEC_PAYSHAP_500',
    movesMoney: true,
    setsCustomerVisible: false,
    risk: 'CRITICAL',
    confirmationPhrase: 'CONFIRM RUNBOOK EXECUTION: RB-FNB-CAPITEC-PAYSHAP-500ZAR-T0-20260616',
  },
  {
    runbookId: 'RB-CONSOLIDATED-CRYPTO-SWIFT-LIQUIDITY-TODAY-V1',
    specPath: 'config/runbooks/rb-consolidated-crypto-swift-liquidity-today-v1.yaml',
    script: 'Scripts/execute_consolidated_crypto_swift_liquidity_v1.py',
    disableEnv: 'RUNBOOK_DISABLE_CONSOLIDATED_CRYPTO_SWIFT_LIQ',
    movesMoney: true,
    setsCustomerVisible: false,
    risk: 'CRITICAL',
    confirmationPhrase: 'CONFIRM RUNBOOK EXECUTION: RB-CONSOLIDATED-CRYPTO-SWIFT-LIQUIDITY-TODAY-V1',
  },
  {
    runbookId: 'RB-CONSOLIDATED-PAYROLL-REALISE-ACCOUNTS-TODAY-V1',
    specPath: 'config/runbooks/rb-consolidated-payroll-realise-accounts-today-v1.yaml',
    script: 'Scripts/execute_consolidated_payroll_realise_v1.py',
    disableEnv: 'RUNBOOK_DISABLE_CONSOLIDATED_PAYROLL_REALISE',
    movesMoney: false,
    setsCustomerVisible: true,
    risk: 'CRITICAL',
    confirmationPhrase: 'CONFIRM RUNBOOK EXECUTION: RB-CONSOLIDATED-PAYROLL-REALISE-ACCOUNTS-TODAY-V1',
  },
  {
    runbookId: 'RB-DISASTER-RECOVERY-RESTORE-001',
    specPath: 'config/runbooks/rb-disaster-recovery-restore-001.yaml',
    script: 'Scripts/execute_disaster_recovery_restore_001.py',
    disableEnv: 'RUNBOOK_DISABLE_DISASTER_RECOVERY_RESTORE',
    movesMoney: false,
    setsCustomerVisible: false,
    risk: 'HIGH',
    confirmationPhrase: 'CONFIRM RUNBOOK EXECUTION: RB-DISASTER-RECOVERY-RESTORE-001',
    pnrPreflight: false,
  },
  {
    runbookId: 'RB-PAYROLL-STATUTORY-REMITTANCE-SARS-LABOUR-V1',
    specPath: 'config/runbooks/rb-payroll-statutory-remittance-sars-labour-v1.yaml',
    script: 'Scripts/execute_payroll_statutory_remittance_v1.py',
    disableEnv: 'RUNBOOK_DISABLE_PAYROLL_STATUTORY_REMITTANCE',
    movesMoney: true,
    setsCustomerVisible: false,
    risk: 'CRITICAL',
    confirmationPhrase: 'CONFIRM RUNBOOK EXECUTION: RB-PAYROLL-STATUTORY-REMITTANCE-SARS-LABOUR-V1',
  },
  {
    runbookId: 'RB-DEUTSCHE-APPROVED-PACK-001',
    specPath: 'config/runbooks/rb-deutsche-approved-pack-001.yaml',
    script: 'Scripts/execute_deutsche_approved_pack_001.py',
    disableEnv: 'RUNBOOK_DISABLE_DEUTSCHE_APPROVED_PACK',
    movesMoney: false,
    setsCustomerVisible: false,
    risk: 'HIGH',
    confirmationPhrase: 'CONFIRM RUNBOOK EXECUTION: RB-DEUTSCHE-APPROVED-PACK-001',
  },
  {
    runbookId: 'RB-RMB-FNB-BW-MAIDEN-ZAR1-PROVING-001',
    specPath: 'config/runbooks/rb-rmb-fnb-bw-maiden-zar1-proving-001.yaml',
    script: 'Scripts/execute_zar1_proving_transaction.py',
    disableEnv: 'RUNBOOK_DISABLE_RMB_FNB_ZAR1_PROVING',
    movesMoney: true,
    setsCustomerVisible: false,
    risk: 'CRITICAL',
    confirmationPhrase: 'CONFIRM RUNBOOK EXECUTION: RB-RMB-FNB-BW-MAIDEN-ZAR1-PROVING-001',
  },
  {
    runbookId: 'RB-STANDARD-FNB-BW-MAIDEN-ZAR1-PROVING-001',
    specPath: 'config/runbooks/rb-standard-fnb-bw-maiden-zar1-proving-001.yaml',
    script: 'Scripts/execute_zar1_proving_transaction.py',
    disableEnv: 'RUNBOOK_DISABLE_STANDARD_FNB_ZAR1_PROVING',
    movesMoney: true,
    setsCustomerVisible: false,
    risk: 'CRITICAL',
    confirmationPhrase: 'CONFIRM RUNBOOK EXECUTION: RB-STANDARD-FNB-BW-MAIDEN-ZAR1-PROVING-001',
  },
];

const pendingBlock = (() => {
  const start = index.indexOf('const PENDING_SPEC_RUNBOOKS');
  const end = index.indexOf(').map(', start);
  return index.slice(start, end);
})();

const inertBlock = (() => {
  const start = index.indexOf('const AUTHORED_INERT_SPEC_RUNBOOKS');
  const end = index.indexOf('];', start);
  return index.slice(start, end);
})();

describe('promoted spec runbooks — real executors, no PENDING shadow', () => {
  test.each(LEGS.map((l) => [l.runbookId, l] as const))(
    '%s is fully registered and bound',
    (_id, leg) => {
      const registration = index.slice(index.indexOf(`runbookId: '${leg.runbookId}'`));
      expect(registration).not.toBe(index);
      const block = registration.slice(0, 3_200);
      expect(block).toContain(`specPath: '${leg.specPath}'`);
      expect(block).toContain(`scriptPath: '${leg.script}'`);
      expect(block).toContain('executable: true');
      expect(block).toContain(`movesMoney: ${leg.movesMoney}`);
      expect(block).toContain(`setsCustomerVisible: ${leg.setsCustomerVisible}`);
      expect(block).toContain(`pnrPreflightRequired: ${leg.pnrPreflight ?? true}`);
      expect(block).toContain('approvalEnvelopeRequired: true');
      expect(block).toContain(`risk: '${leg.risk}'`);
      expect(block).toContain("registrationStatus: 'ACTIVE'");
      expect(block).toContain("implementationStatus: 'READY'");
      expect(block).toContain(leg.disableEnv);
      expect(block).toContain(`confirmationPhrase: '${leg.confirmationPhrase}'`);
      expect(registry).toContain(`'${leg.runbookId}': '${leg.script}'`);
      expect(pendingBlock).not.toContain(leg.runbookId);
      expect(existsSync(resolve(ROOT, leg.specPath))).toBe(true);
      expect(existsSync(resolve(ROOT, leg.script))).toBe(true);
    },
  );

  test.each(LEGS.map((l) => [l.runbookId, l] as const))(
    'spec %s carries the runbookId and confirmation phrase',
    (_id, leg) => {
      const spec = parse(readFileSync(resolve(ROOT, leg.specPath), 'utf8')) as Record<string, any>;
      expect(spec.runbookId).toBe(leg.runbookId);
      if (leg.runbookId.includes('ZAR1-PROVING')) {
        // Proving specs deliberately do NOT carry a confirmationPhrase —
        // gate.confirmationPhraseIssued:false is part of their governed block
        // (issuance is a prohibited-until-complete item). The dispatcher still
        // requires the phrase at runtime and fails closed without bank evidence.
        expect(spec.confirmationPhrase).toBeUndefined();
        expect(spec.gate?.confirmationPhraseIssued).toBe(false);
        return;
      }
      expect(spec.confirmationPhrase).toBe(leg.confirmationPhrase);
    },
  );

  test('promoted specs are bound to real handlers, never inert (owner directive 2026-11-30)', () => {
    // The three former authored-inert specs were promoted to executable
    // posture with fail-closed handlers bound via SCRIPT_RUNBOOK_SCRIPTS.
    for (const promoted of [
      ['RB-SENTINEL-ARM-001', 'Scripts/rb_sentinel_arm_001.py'],
      ['RB-MULTI-VAULT-CURRENCY-ALLOCATION-001', 'Scripts/rb_multi_vault_currency_allocation_001.py'],
      ['RB-APPROVAL-SIGNOFF-001', 'Scripts/rb_approval_signoff_001.py'],
    ] as const) {
      const [id, script] = promoted;
      expect(inertBlock).not.toContain(id);
      expect(registry).toContain(`'${id}': '${script}'`);
      expect(existsSync(resolve(ROOT, script))).toBe(true);
    }
    const pendingIds = pendingBlock.match(/RB-[A-Z0-9-]+/g) ?? [];
    expect([...new Set(pendingIds)].sort()).toEqual([
      'RB-UNIFIED-ORCH-LIVE-ENABLE-001',
    ]);
    // DC10 promoted to the reviewed cutover coordinator dispatch.
    expect(index).toContain("'RB-DC10-AUTHORITY-CUTOVER-001'");
    expect(index).toContain("executionPath: 'in-process-dc10-cutover-coordinator'");
    expect(index).toContain('coordinateDc10Cutover');
    const pendingRegistration = index.slice(
      index.indexOf('const PENDING_SPEC_RUNBOOKS'),
      index.indexOf('const PIPELINE_PROJECT_INDEX_RUNBOOKS'),
    );
    for (const field of [
      'disabledForExecution: true',
      'executable: false',
      'directExecutionSupported: false',
      'eligibleOnlyAfterArming: true',
      'executionIntentRequired: true',
    ]) {
      expect(pendingRegistration).toContain(field);
    }
    const unifiedSpec = parse(readFileSync(resolve(ROOT, 'docs/runbooks', 'RB-UNIFIED-ORCH-LIVE-ENABLE-001.yaml'), 'utf8'));
    expect(unifiedSpec.spec).toMatchObject({
      mode: 'shadowMode',
      armed: false,
      executeMode: false,
      phase23Executable: false,
    });
    const cutover = parse(readFileSync(resolve(ROOT, 'config/runbooks/RB-DC10-AUTHORITY-CUTOVER-001.yaml'), 'utf8'));
    expect(cutover.status).toBe('ACTIVE');
    expect(cutover.implementation).toMatchObject({
      executionPath: 'in-process-dc10-cutover-coordinator',
      dispatcherBound: true,
    });
  });

  test('orchestrators require lane/child phrases and never fabricate child phrases', () => {
    const crypto = readFileSync(resolve(ROOT, LEGS[6].script), 'utf8');
    expect(crypto).toContain('parameters.childPhrases');
    expect(crypto).toContain('lane');
    expect(crypto).toContain('spendable_gates.py');
    const payroll = readFileSync(resolve(ROOT, LEGS[7].script), 'utf8');
    expect(payroll).toContain('RB-CUSTOMER-VISIBLE-FULL-STACK-GO-LIVE-V1');
    expect(payroll).toContain('KMIRROR');
    expect(payroll).toContain('!= "SETTLED"');
  });

  const python = spawnSync('python', ['--version'], { encoding: 'utf8' });
  const itIfPython = python.error ? test.skip : test;

  itIfPython.each(LEGS.map((l) => [l.runbookId, l] as const))(
    'handler %s fails closed without the confirmation phrase',
    (_id, leg) => {
      const env = {
        ...process.env,
        PYTHONUTF8: '1',
        KORENET_RUNBOOK_ID: leg.runbookId,
        KORENET_CONFIRMATION_PHRASE: '',
        KORENET_CORRELATION_ID: 'test-correlation',
        KORENET_RUNBOOK_PARAMETERS: '{"dryRun":true}',
        PNR_PREFLIGHT_DISABLED: 'true',
      };
      const res = spawnSync('python', [resolve(ROOT, leg.script)], {
        env,
        encoding: 'utf8',
        timeout: 120_000,
      });
      expect(res.status).not.toBe(0);
      const out = `${res.stdout ?? ''}${res.stderr ?? ''}`;
      expect(out).toMatch(/confirm|phrase|mismatch|required/i);
    },
  );
});
