import { spawnSync } from 'node:child_process';
import path from 'node:path';

const repoRoot = path.resolve(__dirname, '..', '..', '..');
const script = path.join(repoRoot, 'Scripts', 'rb_inotrah_trusted_beneficiary_onboard_001.py');
const runbookId = 'RB-INOTRAH-TRUSTED-BENEFICIARY-ONBOARD-001';
const parameters = {
  beneficiaryId: 'STDBANK-BENEFICIARY-INOTRAH-001',
  accountNumber: '020739273',
  legalName: 'Innovators & Trail Blazers Holdings',
  registrationNumber: '2017/334074/07',
  swiftCode: 'SBZAZAJJ',
  branchCode: '011842',
  cisSha256: '4b37cf30e1a436bb78debfc05d3ea7d4fe0e3ed8e77136162de5ad4a499bf957',
  bankConfirmationSha256: 'd56643b5180d5b968ea3a5715537d5c96c33aa332d360dbef3fba7ba738af869',
};

function run(overrides: Record<string, unknown> = {}) {
  return spawnSync('python', [script], {
    cwd: repoRoot,
    encoding: 'utf8',
    env: {
      ...process.env,
      KORENET_RUNBOOK_ID: runbookId,
      KORENET_CORRELATION_ID: '614e8686-5848-4b98-a63b-2e94b5c3ae7e',
      KORENET_CONFIRMATION_PHRASE: `CONFIRM RUNBOOK EXECUTION: ${runbookId}`,
      KORENET_RUNBOOK_PARAMETERS: JSON.stringify({ ...parameters, ...overrides }),
    },
  });
}

describe('Inotrah trusted-beneficiary runbook', () => {
  it('completes an evidence-bound dry-run without exposing the full account', () => {
    const result = run();
    expect(result.status).toBe(0);
    expect(result.stdout).toContain('DRY_RUN');
    expect(result.stdout).toContain('*****9273');
    expect(result.stdout).not.toContain('"accountNumber": "020739273"');
  });

  it('fails closed when an evidence-bound parameter changes', () => {
    const result = run({ accountNumber: '000000000' });
    expect(result.status).toBe(5);
    expect(result.stdout).toContain('REJECTED');
  });
});
