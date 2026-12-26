import fs from 'node:fs';
import path from 'node:path';

import {
  WILDCARD_TLS_REFRESH_RUNBOOK_ID,
  dispatchWildcardTlsRefreshRunbook,
  validateWildcardTlsRefreshParameters,
} from './wildcardTlsRefreshRunbook';

const valid = {
  sourceCommit: '8'.repeat(40),
  expectedCertificateSha256: 'fbe712b8674cddc98625790089e634ffc83f0bc5dc888fd68addec207a332c58',
  expectedNotAfter: '2027-02-14T15:40:08Z',
  operatorIdentity: 'Bryan Maiden',
  reason: 'Replace stale wildcardcloudcert copies with the renewed Key Vault certificate.',
  executionIntentObject: {
    runbookId: WILDCARD_TLS_REFRESH_RUNBOOK_ID,
    requestedAction: 'REFRESH_WILDCARD_TLS_EVERYWHERE',
    financialExecution: false,
  },
};

describe('wildcard TLS refresh runbook', () => {
  it('rejects the stale certificate identity', () => {
    expect(validateWildcardTlsRefreshParameters(WILDCARD_TLS_REFRESH_RUNBOOK_ID, {
      ...valid,
      expectedCertificateSha256: '0'.repeat(64),
    })).toMatch(/approved renewed certificate/);
  });

  it('rejects financial execution intent', () => {
    expect(validateWildcardTlsRefreshParameters(WILDCARD_TLS_REFRESH_RUNBOOK_ID, {
      ...valid,
      executionIntentObject: { ...valid.executionIntentObject, financialExecution: true },
    })).toMatch(/financialExecution must be false/);
  });

  it('is dry-run by default without contacting GitHub', async () => {
    await expect(dispatchWildcardTlsRefreshRunbook(
      '11111111-1111-4111-8111-111111111111',
      WILDCARD_TLS_REFRESH_RUNBOOK_ID,
      valid,
    )).resolves.toMatchObject({ status: 'COMPLETED', exitCode: 0, stderrTail: '' });
  });

  it('is registered, packaged, rollback-capable, and excludes other wildcard families', () => {
    const root = path.resolve(__dirname, '../../..');
    const index = fs.readFileSync(path.join(root, 'Tools/runbook-executor/src/index.ts'), 'utf8');
    const dockerfile = fs.readFileSync(path.join(root, 'Tools/runbook-executor/Dockerfile'), 'utf8');
    const workflow = fs.readFileSync(path.join(root, '.github/workflows/wildcard-tls-refresh-runbook.yml'), 'utf8');
    const spec = fs.readFileSync(path.join(root, 'config/runbooks/RB-WILDCARD-TLS-REFRESH-001.yaml'), 'utf8');
    expect(index).toContain('WILDCARD_TLS_REFRESH_RUNBOOK_ID');
    expect(index).toMatch(/WILDCARD_TLS_REFRESH_RUNBOOK_ID[\s\S]*?movesMoney: false/);
    expect(dockerfile).toContain('config/runbooks/RB-WILDCARD-TLS-REFRESH-001.yaml');
    expect(workflow).toContain('trap rollback ERR');
    expect(workflow).toContain('wildcardcloudcert-fullchain');
    expect(workflow).toContain('mcp-runbook-executor.korenet.cloud');
    expect(workflow).not.toMatch(/secretName == "(?:bank|twolevel)-wildcard/);
    expect(spec).toContain('bank-wildcard-korenet-cloud-tls');
    expect(spec).toContain('twolevel-wildcard-korenet-cloud-tls');
  });
});
