import { readFileSync, existsSync } from 'node:fs';
import { join, resolve } from 'node:path';
import { KORECHAIN_GENESIS_RESET_RUNBOOK_ID } from './korechainGenesisResetRunbook';
import { KORECHAIN_MONETARY_REDEPLOY_RUNBOOK_ID } from './korechainMonetaryRedeployRunbook';
import { GENESIS_GAP_CLOSURE_RUNBOOK_ID } from './genesisGapClosureRunbook';

describe('KoreChain genesis operation runbook registration', () => {
  const source = readFileSync(join(__dirname, 'index.ts'), 'utf8');
  const repoRoot = resolve(__dirname, '../../..');
  const dockerfile = readFileSync(join(repoRoot, 'Tools/runbook-executor/Dockerfile'), 'utf8');

  const pythonRunbooks: Array<{ id: string; script: string; spec: string }> = [
    { id: 'RB-KORENET-DATA-PRESERVE-001', script: 'Scripts/rb_korenet_data_preserve_001.py', spec: 'config/runbooks/RB-KORENET-DATA-PRESERVE-001.yaml' },
    { id: 'RB-KORECHAIN-EVIDENCE-ARCHIVE-001', script: 'Scripts/rb_korechain_evidence_archive_001.py', spec: 'config/runbooks/RB-KORECHAIN-EVIDENCE-ARCHIVE-001.yaml' },
    { id: 'RB-BLOCK07-SOVEREIGN-CEREMONY-001', script: 'Scripts/rb_block07_sovereign_ceremony_001.py', spec: 'config/runbooks/RB-BLOCK07-SOVEREIGN-CEREMONY-001.yaml' },
    { id: 'RB-BLOCK07-CANONICAL-VERIFY-001', script: 'Scripts/rb_block07_canonical_verify_001.py', spec: 'config/runbooks/RB-BLOCK07-CANONICAL-VERIFY-001.yaml' },
    { id: 'RB-KORECHAIN-CONTRACT-REGISTRY-001', script: 'Scripts/rb_korechain_contract_registry_001.py', spec: 'config/runbooks/RB-KORECHAIN-CONTRACT-REGISTRY-001.yaml' },
    { id: 'RB-CSRB-DISBURSEMENT-001', script: 'Scripts/rb_csrb_disbursement_001.py', spec: 'config/runbooks/RB-CSRB-DISBURSEMENT-001.yaml' },
    { id: 'RB-KORENET-OMEGAFINAL-MIGRATION-001', script: 'Scripts/rb_korenet_omegafinal_migration_001.py', spec: 'config/runbooks/RB-KORENET-OMEGAFINAL-MIGRATION-001.yaml' },
    { id: 'RB-ETERNAL-SEAL-001', script: 'Scripts/rb_eternal_seal_001.py', spec: 'config/runbooks/RB-ETERNAL-SEAL-001.yaml' },
    { id: 'RB-ETHEREUM-STACK-VERIFY-001', script: 'Scripts/rb_ethereum_stack_verify_001.py', spec: 'config/runbooks/RB-ETHEREUM-STACK-VERIFY-001.yaml' },
  ];

  it.each(pythonRunbooks)('$id is registered, dispatched and packaged', ({ id, script, spec }) => {
    const registrationStart = source.indexOf(`runbookId: '${id}'`);
    expect(registrationStart).toBeGreaterThan(0);
    const registration = source.slice(registrationStart, registrationStart + 1800);
    expect(registration).toContain('eligibleOnlyAfterArming: true');
    expect(registration).toContain('executionIntentRequired: true');
    expect(registration).toContain('executable: true');
    expect(registration).toContain("registrationStatus: 'ACTIVE'");
    expect(registration).toContain("implementationStatus: 'READY'");

    expect(source).toContain(`'${id}': '${script}'`);
    expect(existsSync(join(repoRoot, spec))).toBe(true);
    expect(readFileSync(join(repoRoot, spec), 'utf8')).toContain(`runbookId: ${id}`);
    expect(dockerfile).toContain(`COPY ${script}`);
    expect(existsSync(join(repoRoot, script))).toBe(true);
  });

  const adapterRunbooks: Array<{ id: string; dispatch: string; spec: string }> = [
    { id: KORECHAIN_GENESIS_RESET_RUNBOOK_ID, dispatch: 'dispatchKorechainGenesisResetRunbook', spec: 'config/runbooks/RB-KORECHAIN-GENESIS-RESET-001.yaml' },
    { id: KORECHAIN_MONETARY_REDEPLOY_RUNBOOK_ID, dispatch: 'dispatchKorechainMonetaryRedeployRunbook', spec: 'config/runbooks/RB-KORECHAIN-MONETARY-REDEPLOY-001.yaml' },
    { id: GENESIS_GAP_CLOSURE_RUNBOOK_ID, dispatch: 'dispatchGenesisGapClosureRunbook', spec: 'config/runbooks/RB-GENESIS-BRIDGE-ARENA-GAP-CLOSURE-001.yaml' },
  ];

  it.each(adapterRunbooks)('$id is registered, dispatched and packaged', ({ id, dispatch, spec }) => {
    const registrationStart = source.indexOf(`runbookId: ${id === KORECHAIN_GENESIS_RESET_RUNBOOK_ID ? 'KORECHAIN_GENESIS_RESET_RUNBOOK_ID' : id === KORECHAIN_MONETARY_REDEPLOY_RUNBOOK_ID ? 'KORECHAIN_MONETARY_REDEPLOY_RUNBOOK_ID' : 'GENESIS_GAP_CLOSURE_RUNBOOK_ID'}`);
    expect(registrationStart).toBeGreaterThan(0);
    const registration = source.slice(registrationStart, registrationStart + 1800);
    expect(registration).toContain('eligibleOnlyAfterArming: true');
    expect(registration).toContain('executionIntentRequired: true');
    expect(registration).toContain('executable: true');
    expect(registration).toContain("registrationStatus: 'ACTIVE'");
    expect(registration).toContain("implementationStatus: 'READY'");

    const dispatchStart = source.indexOf(`} else if (runbookId === ${id === KORECHAIN_GENESIS_RESET_RUNBOOK_ID ? 'KORECHAIN_GENESIS_RESET_RUNBOOK_ID' : id === KORECHAIN_MONETARY_REDEPLOY_RUNBOOK_ID ? 'KORECHAIN_MONETARY_REDEPLOY_RUNBOOK_ID' : 'GENESIS_GAP_CLOSURE_RUNBOOK_ID'})`);
    expect(dispatchStart).toBeGreaterThan(0);
    const dispatchBlock = source.slice(dispatchStart, dispatchStart + 1600);
    expect(dispatchBlock).toContain(`${dispatch}(corrId, runbookId, parameters)`);
    expect(dispatchBlock).toContain("event: 'RUNBOOK_EXECUTION_FAILED'");

    expect(existsSync(join(repoRoot, spec))).toBe(true);
    expect(readFileSync(join(repoRoot, spec), 'utf8')).toContain(`runbookId: ${id}`);
  });

  it('destructive and money-moving runbooks default to disabled', () => {
    for (const marker of [
      "RUNBOOK_DISABLE_KORECHAIN_GENESIS_RESET', true",
      "RUNBOOK_DISABLE_KORECHAIN_MONETARY_REDEPLOY', true",
      "RUNBOOK_DISABLE_BLOCK07_CEREMONY', true",
      "RUNBOOK_DISABLE_KORECHAIN_CONTRACT_REGISTRY', true",
    ]) {
      expect(source).toContain(marker);
    }
    for (const marker of [
      "RUNBOOK_DISABLE_KORENET_DATA_PRESERVE', false",
      "RUNBOOK_DISABLE_KORECHAIN_EVIDENCE_ARCHIVE', false",
      "RUNBOOK_DISABLE_BLOCK07_VERIFY', false",
      "RUNBOOK_DISABLE_GENESIS_GAP_CLOSURE', false",
    ]) {
      expect(source).toContain(marker);
    }
  });

  it('ships the canonical module and verifier in the executor image', () => {
    for (const path of [
      'korenet_infrastructure/genesis/block07_canonical.py',
      'korenet_infrastructure/genesis/block07_sovereign_genesis_orchestrator.py',
      'korenet_infrastructure/genesis/block07_signature.py',
      'Scripts/verify_genesis_block07.py',
    ]) {
      expect(dockerfile).toContain(`COPY ${path}`);
    }
    expect(dockerfile).toContain('eth-account==');
  });
});
