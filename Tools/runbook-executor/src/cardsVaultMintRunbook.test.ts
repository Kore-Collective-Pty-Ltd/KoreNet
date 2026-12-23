import { readFileSync, existsSync } from 'node:fs';
import { join } from 'node:path';

describe('RB-KORE-ID-CARDS-VAULT-MINT-001 cards vault mint registration', () => {
  const source = readFileSync(join(__dirname, 'index.ts'), 'utf8');
  const registry = readFileSync(join(__dirname, 'scriptRunbookRegistry.ts'), 'utf8');
  const specPath = join(
    __dirname, '..', '..', '..', 'config', 'runbooks', 'RB-KORE-ID-CARDS-VAULT-MINT-001.yaml'
  );
  const scriptFsPath = join(
    __dirname, '..', '..', '..', 'Scripts', 'rb_kore_id_cards_vault_mint_001.py'
  );
  const runbookId = 'RB-KORE-ID-CARDS-VAULT-MINT-001';

  it('is bound to a real handler in SCRIPT_RUNBOOK_SCRIPTS', () => {
    expect(registry).toContain(
      `'${runbookId}': 'Scripts/rb_kore_id_cards_vault_mint_001.py'`
    );
    expect(existsSync(scriptFsPath)).toBe(true);
  });

  it('is listed executable in PROMOTED_SPEC_RUNBOOKS with the full gate', () => {
    const start = source.indexOf('const PROMOTED_SPEC_RUNBOOKS: RunbookRegistration[] = [');
    expect(start).toBeGreaterThan(0);
    const end = source.indexOf('];', start);
    const block = source.slice(start, end);
    expect(block).toContain(`runbookId: '${runbookId}'`);
    const entry = block.slice(block.indexOf(`runbookId: '${runbookId}'`));
    expect(entry).toContain("executionPath: 'python-script'");
    expect(entry).toContain('pnrPreflightRequired: true');
    expect(entry).toContain('approvalEnvelopeRequired: true');
    expect(entry).toContain('movesMoney: false');
    expect(entry).toContain("specPath: 'config/runbooks/RB-KORE-ID-CARDS-VAULT-MINT-001.yaml'");
  });

  it('ships a spec that refuses nonzero balances and requires the KoreID gate', () => {
    expect(existsSync(specPath)).toBe(true);
    const spec = readFileSync(specPath, 'utf8');
    expect(spec).toContain('koreIdMintGate: compulsory');
    expect(spec).toContain('must-match-operator-supplied-value');
    expect(spec).toContain('createdVaultLocked: true');
    expect(spec).toContain('balance, amount, credit or funding value above zero');
  });

  it('handler enforces phrase, zero-amount, proposal-currency and KoreID gate', () => {
    const script = readFileSync(scriptFsPath, 'utf8');
    expect(script).toContain(`RUNBOOK_ID = "${runbookId}"`);
    expect(script).toContain('operatorAmountOrZero must be exactly 0');
    expect(script).toContain('KoreID gate failed');
    expect(script).toContain('PENDING_OPERATOR_INPUT');
    expect(script).toContain('SERIALIZABLE');
  });
});
