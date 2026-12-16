import { spawnSync } from 'node:child_process';
import { existsSync, readFileSync } from 'node:fs';
import { resolve } from 'node:path';
import { parse } from 'yaml';

const ROOT = resolve(__dirname, '..', '..', '..');
const index = readFileSync(resolve(__dirname, 'index.ts'), 'utf8');

interface LegSpec {
  runbookId: string;
  specPath: string;
  script: string;
  disableEnv: string;
  sourceVaultId: string;
  sourceNostroAccount: string;
  sourcePairingId: string;
  beneficiaryAccount: string;
  beneficiaryBic: string;
  payeeIdentifier: string;
  rtnNode: string;
  rail: string;
  amount: string;
}

const LEGS: LegSpec[] = [
  {
    // 2026-10-10 owner directive: ABSA Omega777 nostro source, KoreNet cheque rail.
    runbookId: 'RB-INVESTEC-CAPITEC-KORE-COLLECTIVE-ZAR7777777-001',
    specPath: 'config/runbooks/rb-investec-capitec-kore-collective-zar7777777-001.yaml',
    script: 'Scripts/rb_investec_capitec_kore_collective_samos_001.py',
    disableEnv: 'RUNBOOK_DISABLE_INVESTEC_CAPITEC_KORE_COLLECTIVE_ZAR7777777',
    sourceVaultId: 'OMEGA777-NOSTRO-ABSAZAJJ-ZAR',
    sourceNostroAccount: '4078012345',
    sourcePairingId: 'PAIR-OMG777-ABSAZA-12345',
    beneficiaryAccount: '1053597150',
    beneficiaryBic: 'CABLZAJJ',
    payeeIdentifier: 'BEN-KORE-COLLECTIVE-20251222-001',
    rtnNode: 'bank-capitec-southafricanorth',
    rail: 'KORENET_CHEQUE',
    amount: '7777777.77',
  },
  {
    // 2026-10-10 owner directive: ABSA Omega777 nostro source, KoreNet cheque rail.
    runbookId: 'RB-INVESTEC-FNB-BW-MAIDEN-ZAR7777777-001',
    specPath: 'config/runbooks/rb-investec-fnb-bw-maiden-zar7777777-001.yaml',
    script: 'Scripts/rb_investec_fnb_bw_maiden_samos_001.py',
    disableEnv: 'RUNBOOK_DISABLE_INVESTEC_FNB_BW_MAIDEN_ZAR7777777',
    sourceVaultId: 'OMEGA777-NOSTRO-ABSAZAJJ-ZAR',
    sourceNostroAccount: '4078012345',
    sourcePairingId: 'PAIR-OMG777-ABSAZA-12345',
    beneficiaryAccount: '63143136273',
    beneficiaryBic: 'FIRNZAJJ',
    payeeIdentifier: 'BEN-FNB-63143136273',
    rtnNode: 'bank-fnb-southafricanorth',
    rail: 'KORENET_CHEQUE',
    amount: '7777777.77',
  },
  {
    // 2026-10-25 owner instruction: ZAR 5,000.00 emergency accommodation
    // disbursement from the Omega777 Investec nostro via the KoreNet API
    // nostro-transfer surface (LICK-signed), SAMOS RTGS value T+0.
    runbookId: 'RB-INVESTEC-FNB-KORE-CHAIN-ZAR5000-001',
    specPath: 'config/runbooks/rb-investec-fnb-kore-chain-zar5000-001.yaml',
    script: 'Scripts/rb_investec_fnb_kore_chain_zar5000_001.py',
    disableEnv: 'RUNBOOK_DISABLE_INVESTEC_FNB_KORE_CHAIN_ZAR5000',
    sourceVaultId: 'OMEGA777-NOSTRO-IVESZAJJ-ZAR',
    sourceNostroAccount: '50023258486',
    sourcePairingId: 'PAIR-OMG777-INVNOSTRO-58486',
    beneficiaryAccount: '63193784006',
    beneficiaryBic: 'FIRNZAJJ',
    payeeIdentifier: 'BEN-FNB-63193784006',
    rtnNode: 'bank-fnb-southafricanorth',
    rail: 'SAMOS_RTGS',
    amount: '5000.00',
  },
  {
    // 2026-10-23 owner instruction, amended 2026-10-24: FNB ZAR nostro to the
    // same nostro, for further credit to Landhouse Agricultural Pty Ltd.
    runbookId: 'RB-FNB-NOSTRO-LANDHOUSE-AGRIC-ZAR50000-001',
    specPath: 'config/runbooks/rb-fnb-nostro-landhouse-agric-zar50000-001.yaml',
    script: 'Scripts/rb_fnb_nostro_landhouse_agric_zar50000_001.py',
    disableEnv: 'RUNBOOK_DISABLE_FNB_NOSTRO_LANDHOUSE_AGRIC_ZAR50000',
    sourceVaultId: 'OMEGA777-NOSTRO-FIRNZAJJ-ZAR',
    sourceNostroAccount: '62890547123',
    sourcePairingId: 'PAIR-OMG777-FNB-NOSTRO-001',
    beneficiaryAccount: '62907062442',
    beneficiaryBic: 'FIRNZAJJ',
    payeeIdentifier: 'BEN-FNB-62907062442',
    rtnNode: 'bank-fnb-southafricanorth',
    rail: 'INTRA_BANK_BOOK_TRANSFER',
    amount: '50000.00',
  },
];

describe('ZAR 7,777,777.77 trio disbursement runbooks (SBSA book transfer + 2 x ABSA KoreNet cheque)', () => {
  test('SBSA treasury leg is hard-disabled after source-account removal', () => {
    const runbookId = 'RB-INVESTEC-SBSA-BW-MAIDEN-ZAR7777777-001';
    const registration = index.slice(index.indexOf(`runbookId: '${runbookId}'`)).slice(0, 2_800);
    expect(registration).toContain('disabledForExecution: true');
    expect(registration).toContain("registrationStatus: 'DISABLED'");
    expect(registration).toContain("implementationStatus: 'BLOCKED_SOURCE_ACCOUNT_REMOVED'");

    const spec = parse(readFileSync(resolve(ROOT, 'config/runbooks/rb-investec-sbsa-bw-maiden-zar7777777-001.yaml'), 'utf8')) as Record<string, any>;
    expect(spec.status).toBe('DISABLED_SOURCE_ACCOUNT_REMOVED');
    expect(spec.scope.sourceTreasuryAccountId).toBe('');
    expect(spec.scope.sourceNostroAccount).toBe('');

    const script = readFileSync(resolve(ROOT, 'Scripts/rb_stdbank_sbsa_bw_maiden_samos_001.py'), 'utf8');
    expect(script).toContain('RETIRED: source treasury account removed');
  });

  test.each(LEGS.map((l) => [l.runbookId, l] as const))(
    'registers and dispatches %s',
    (_id, leg) => {
      const registration = index.slice(index.indexOf(`runbookId: '${leg.runbookId}'`));
      expect(registration).not.toBe(index);
      const block = registration.slice(0, 2_800);
      expect(block).toContain(`specPath: '${leg.specPath}'`);
      expect(block).toContain("executionPath: 'python-script-sealed-register-disbursement'");
      expect(block).toContain("registrationStatus: 'ACTIVE'");
      expect(block).toContain("implementationStatus: 'READY'");
      expect(block).toContain('eligibleOnlyAfterArming: true');
      expect(block).toContain('executionIntentRequired: true');
      expect(block).toContain('movesMoney: true');
      expect(block).toContain("risk: 'CRITICAL'");
      expect(block).toContain(leg.disableEnv);
      expect(index).toContain(`'${leg.runbookId}': '${leg.script}'`);
      expect(index).toContain(`|| runbookId === '${leg.runbookId}'`);
      expect(existsSync(resolve(ROOT, leg.specPath))).toBe(true);
      expect(existsSync(resolve(ROOT, leg.script))).toBe(true);
    },
  );

  test.each(LEGS.map((l) => [l.runbookId, l] as const))(
    'spec %s binds the exact corridor and settlement stack',
    (_id, leg) => {
      const spec = parse(readFileSync(resolve(ROOT, leg.specPath), 'utf8')) as Record<string, any>;
      expect(spec.runbookId).toBe(leg.runbookId);
      expect(spec.confirmationPhrase).toBe(`CONFIRM RUNBOOK EXECUTION: ${leg.runbookId}`);
      expect(spec.contract).toMatchObject({
        movesMoney: true,
        idempotent: true,
        pnrPreflightRequired: true,
        approvalEnvelopeRequired: true,
        confirmationPhraseRequired: true,
        failClosed: true,
      });
      expect(spec.scope.sourceNostroAccount).toBe(leg.sourceNostroAccount);
      expect(spec.scope.sourceVaultId).toBe(leg.sourceVaultId);
      expect(spec.scope.sourcePairingId).toBe(leg.sourcePairingId);
      expect(spec.scope.amount).toBe(leg.amount);
      expect(spec.scope.currency).toBe('ZAR');
      expect(spec.parties.destination.accountNumber).toBe(leg.beneficiaryAccount);
      expect(spec.parties.destination.bic).toBe(leg.beneficiaryBic);
      expect(spec.rail.selected).toBe(leg.rail);
      expect(spec.settlementStack.rtn.railTerminationNode).toBe(leg.rtnNode);
      expect(spec.settlementStack.mesh.plane).toBe('koremesh');
      expect(spec.settlementStack.qgmAnchor.chain).toBe('KoreChain');
      expect(spec.ackWorkflow.preAckState).toBe('PRE_ACK');
      expect(spec.ackWorkflow.ackStates).toContain('ACKNOWLEDGED');
      expect(spec.ackWorkflow.ackRecordedAt).toBe('rail_sync_ledger.last_ack_at');
    },
  );

  test.each(LEGS.map((l) => [l.runbookId, l] as const))(
    'handler %s binds parameters byte-exact and never submits to a bank',
    (_id, leg) => {
      const src = readFileSync(resolve(ROOT, leg.script), 'utf8');
      expect(src).toContain(`RUNBOOK = "${leg.runbookId}"`);
      expect(src).toContain('"beneficiaryAccount": "' + leg.beneficiaryAccount + '"');
      expect(src).toContain('"beneficiaryBic": "' + leg.beneficiaryBic + '"');
      expect(src).toContain(`"rail": "${leg.rail}"`);
      expect(src).toContain(`"sourceVaultId": "${leg.sourceVaultId}"`);
      expect(src).toContain(`"sourceNostroAccount": "${leg.sourceNostroAccount}"`);
      expect(src).toContain(leg.sourcePairingId);
      expect(src).toContain('"ackStage": "PRE_ACK"');
      expect(src).toContain(`"amount": "${leg.amount}"`);
      expect(src).toContain("'INSTRUCTION_RECORDED'");
      expect(src).toContain("'PENDING_EVIDENCE'");
      expect(src).toContain('"bankInstructionSent": False');
      expect(src).toContain(`'${leg.payeeIdentifier}'`);
      // sealed-register-disbursement handlers must never transmit: no bank API clients
      expect(src).not.toMatch(/requests\.(post|put|get)|urllib|http\.client/);
      expect(src).not.toMatch(/pacs\.008/i);
      // idempotent on envelope UETR, never an automatic retry path
      expect(src).toContain('IDEMPOTENT');
      expect(src).not.toMatch(/while\s+True|retry/i);
    },
  );

  const python = spawnSync('python', ['--version'], { encoding: 'utf8' });
  const itIfPython = python.error ? test.skip : test;

  itIfPython.each(LEGS.map((l) => [l.runbookId, l] as const))(
    'handler %s fails closed on wrong confirmation phrase (no DB touch)',
    (_id, leg) => {
      const env = {
        ...process.env,
        KORENET_RUNBOOK_ID: leg.runbookId,
        KORENET_CONFIRMATION_PHRASE: 'CONFIRM RUNBOOK EXECUTION: WRONG',
        KORENET_CORRELATION_ID: 'test-correlation',
        KORENET_RUNBOOK_PARAMETERS: '{}',
      };
      const res = spawnSync('python', [resolve(ROOT, leg.script)], { env, encoding: 'utf8' });
      expect(res.status).toBe(2);
      expect(res.stderr).toContain('FAIL-CLOSED');
      expect(res.stderr).toContain('confirmation phrase mismatch');
    },
  );

  itIfPython.each(LEGS.map((l) => [l.runbookId, l] as const))(
    'handler %s fails closed on runbook-id mismatch',
    (_id, leg) => {
      const env = {
        ...process.env,
        KORENET_RUNBOOK_ID: 'RB-UNRELATED-001',
        KORENET_CONFIRMATION_PHRASE: `CONFIRM RUNBOOK EXECUTION: ${leg.runbookId}`,
      };
      const res = spawnSync('python', [resolve(ROOT, leg.script)], { env, encoding: 'utf8' });
      expect(res.status).toBe(2);
      expect(res.stderr).toContain('runbook id mismatch');
    },
  );
});

describe('ZAR batch rail dispatch runbook', () => {
  const batchId = 'RB-ZAR-BATCH-RAIL-DISPATCH-001';
  const batchScript = 'Scripts/rb_zar_batch_rail_dispatch_001.py';
  const batchSpec = 'config/runbooks/rb-zar-batch-rail-dispatch-001.yaml';

  test('is registered and dispatched through the executor gate', () => {
    const registration = index.slice(index.indexOf(`runbookId: '${batchId}'`));
    expect(registration).not.toBe(index);
    const block = registration.slice(0, 2_800);
    expect(block).toContain(`specPath: '${batchSpec}'`);
    expect(block).toContain("executionPath: 'python-script-rail-dispatch'");
    expect(block).toContain("registrationStatus: 'DISABLED'");
    expect(block).toContain("implementationStatus: 'BLOCKED_SOURCE_ACCOUNT_REMOVED'");
    expect(block).toContain('disabledForExecution: true');
    expect(block).toContain('eligibleOnlyAfterArming: true');
    expect(block).toContain('executionIntentRequired: true');
    expect(block).toContain('movesMoney: true');
    expect(block).toContain("risk: 'CRITICAL'");
    expect(index).toContain(`'${batchId}': '${batchScript}'`);
    expect(index).toContain(`|| runbookId === '${batchId}'`);
    expect(existsSync(resolve(ROOT, batchScript))).toBe(true);
    expect(existsSync(resolve(ROOT, batchSpec))).toBe(true);
  });

  test('spec declares bank-transmitting contract and USETTLE/RTN stack', () => {
    const spec = parse(readFileSync(resolve(ROOT, batchSpec), 'utf8')) as Record<string, any>;
    expect(spec.runbookId).toBe(batchId);
    expect(spec.confirmationPhrase).toBe(`CONFIRM RUNBOOK EXECUTION: ${batchId}`);
    expect(spec.contract).toMatchObject({
      movesMoney: true,
      submitsBankInstructions: true,
      idempotent: true,
      pnrPreflightRequired: true,
      approvalEnvelopeRequired: true,
      confirmationPhraseRequired: true,
      failClosed: true,
    });
    expect(spec.settlementStack.universalSettlement.engine).toBe('USETTLE');
    expect(spec.settlementStack.rtn.nodes).toContain('bank-fnb-southafricanorth');
    expect(spec.settlementStack.qgmAnchor.chain).toBe('KoreChain');
    expect(spec.ackWorkflow.ackStates).toContain('ACKNOWLEDGED');
  });
});
