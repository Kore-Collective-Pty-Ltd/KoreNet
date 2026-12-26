import { readFileSync } from 'node:fs';
import { join, resolve } from 'node:path';

const cases = [
  {
    id: 'RB-KCM2-CARDPORTAL-ROLLOUT-001',
    constant: 'KCM2_CARDPORTAL_ROLLOUT_RUNBOOK_ID',
    disable: 'RUNBOOK_DISABLE_KCM2_CARDPORTAL_ROLLOUT_001',
    deployment: 'cardportal',
    container: 'cardportal',
    imagePrefix: 'korenetsacr.azurecr.io/korenet/kcm2-portal@sha256:',
    rollback: 'korenetsacr.azurecr.io/korenet/kcm2-portal@sha256:1dce3695698d692a8b4f41aa23b05f24981a265b44def33350b52afcb3093638',
    spec: 'rb-kcm2-cardportal-rollout-001.yaml',
  },
  {
    id: 'RB-KORETRADEX-PLATFORM-ROLLOUT-001',
    constant: 'KORETRADEX_PLATFORM_ROLLOUT_RUNBOOK_ID',
    disable: 'RUNBOOK_DISABLE_KORETRADEX_PLATFORM_ROLLOUT_001',
    deployment: 'koretradex-platform',
    container: 'koretradex-platform',
    imagePrefix: 'korenetsacr.azurecr.io/koretradex-platform:',
    rollback: 'korenetsacr.azurecr.io/koretradex-platform:1.0.0',
    spec: 'rb-koretradex-platform-rollout-001.yaml',
  },
  {
    id: 'RB-CRM-PORTAL-ROLLOUT-001',
    constant: 'CRM_PORTAL_ROLLOUT_RUNBOOK_ID',
    disable: 'RUNBOOK_DISABLE_CRM_PORTAL_ROLLOUT_001',
    deployment: 'crm-portal',
    container: 'crm-portal',
    imagePrefix: 'korenetsacr.azurecr.io/crm-portal@sha256:',
    rollback:
      'korenetsacr.azurecr.io/crm-portal@sha256:2b67cea6e9fd22910e7fb5f5b4f08c432ce64c9d630164bc295c91aeefae8311',
    spec: 'rb-crm-portal-rollout-001.yaml',
  },
  {
    id: 'RB-KORECARD-ROLLOUT-001',
    constant: 'KORECARD_FLEET_ROLLOUT_RUNBOOK_ID',
    disable: 'RUNBOOK_DISABLE_KORECARD_ROLLOUT_001',
    deployment: 'korenet-akskoreneet-korecard',
    container: 'korecard',
    imagePrefix: 'korenetsacr.azurecr.io/korecard@sha256:',
    rollback: 'korenetsacr.azurecr.io/korecard@sha256:eb8bce801ed9478e1b0ee514983ec5ca5db7c7c419097cf41a22c0f384f029bf',
    spec: 'rb-korecard-rollout-001.yaml',
  },
  {
    id: 'RB-KORECARD-DEFAULT-ROLLOUT-001',
    constant: 'KORECARD_DEFAULT_ROLLOUT_RUNBOOK_ID',
    disable: 'RUNBOOK_DISABLE_KORECARD_DEFAULT_ROLLOUT_001',
    deployment: 'korecard',
    container: 'korecard',
    imagePrefix: 'korenetsacr.azurecr.io/korecard@sha256:',
    rollback: 'korenetsacr.azurecr.io/korecard@sha256:eb8bce801ed9478e1b0ee514983ec5ca5db7c7c419097cf41a22c0f384f029bf',
    spec: 'rb-korecard-default-rollout-001.yaml',
  },
  {
    id: 'RB-KORENET-CARDPORTAL-ROLLOUT-001',
    constant: 'KORENET_CARDPORTAL_ROLLOUT_RUNBOOK_ID',
    disable: 'RUNBOOK_DISABLE_KORENET_CARDPORTAL_ROLLOUT_001',
    deployment: 'korenet-akskoreneet-cardportal',
    container: 'cardportal',
    imagePrefix: 'korenetsacr.azurecr.io/korenet/kcm2-portal@sha256:',
    rollback: 'korenetsacr.azurecr.io/cardportal@sha256:72bd299cd48f3338f85095187715b17146f9d8f23382557c3cabcf7349bb18c0',
    spec: 'rb-korenet-cardportal-rollout-001.yaml',
  },
];

const source = readFileSync(join(__dirname, 'index.ts'), 'utf8').replace(/\r\n/g, '\n');
const handler = readFileSync(join(__dirname, 'portalDeploymentRolloutRunbook.ts'), 'utf8');

describe.each(cases)('$id registration', (item) => {
  const spec = readFileSync(
    resolve(__dirname, '..', '..', '..', 'config', 'runbooks', item.spec),
    'utf8',
  );

  test('registers an executable HIGH infrastructure-only contract', () => {
    const start = source.indexOf(`runbookId: ${item.constant},`);
    expect(start).toBeGreaterThan(0);
    const end = source.indexOf('\n  },', start);
    expect(end).toBeGreaterThan(start);
    const registration = source.slice(start, end);

    expect(registration).toContain(`'${item.disable}'`);
    expect(registration).toContain('eligibleOnlyAfterArming: true');
    expect(registration).toContain('executionIntentRequired: true');
    expect(registration).toContain('executable: true');
    expect(registration).toContain("executionPath: 'in-process-kubernetes-deployment-rollout'");
    expect(registration).toContain('movesMoney: false');
    expect(registration).toContain('setsCustomerVisible: true');
    expect(registration).toContain("risk: 'HIGH'");
    expect(registration).toContain("implementationStatus: 'READY'");
    expect(registration).toContain("'executionIntentObject'");
  });

  test('pins exact deployment, container, image namespace, and rollback', () => {
    expect(handler).toContain(`deployment: '${item.deployment}'`);
    expect(handler).toContain(`container: '${item.container}'`);
    expect(handler).toContain(`imagePrefix: '${item.imagePrefix}'`);
    expect(handler).toContain(item.rollback);
    expect(handler).toContain('anti-reversion image verification failed');
    expect(handler).toContain("'deployment', definition.deployment");
    expect(handler).not.toMatch(
      /\b(?:execute|dispatch|initiate|submit)\w*(?:payment|settlement)\w*\s*\(/i,
    );
  });

  test('documents mandatory gates, automatic rollback, and infrastructure audit', () => {
    expect(spec).toContain(`runbookId: ${item.id}`);
    expect(spec).toContain(`CONFIRM RUNBOOK EXECUTION: ${item.id}`);
    expect(spec).toContain('pnrPreflight: required');
    expect(spec).toContain('rs256ApprovalEnvelope: required');
    expect(spec).toContain('singleUseNonce: required');
    expect(spec).toContain('executionIntent: required');
    expect(spec).toContain('changeFreezeEvaluation: required');
    expect(spec).toContain('automatic: true');
    expect(spec).toContain('topic: korenet-infrastructure-errors');
    expect(spec).toContain('inline: forbidden');
  });
});

test('binds all portal runbooks to the common dispatcher and infrastructure error route', () => {
  expect(source).toContain(
    'runbookId === CRM_PORTAL_ROLLOUT_RUNBOOK_ID\n' +
      '      || runbookId === KCM2_CARDPORTAL_ROLLOUT_RUNBOOK_ID\n' +
      '      || runbookId === KORECARD_FLEET_ROLLOUT_RUNBOOK_ID\n' +
      '      || runbookId === KORECARD_DEFAULT_ROLLOUT_RUNBOOK_ID\n' +
      '      || runbookId === KORENET_CARDPORTAL_ROLLOUT_RUNBOOK_ID\n' +
      '      || runbookId === KORESETTLE_ROLLOUT_RUNBOOK_ID\n' +
      '      || runbookId === KORETRADEX_PLATFORM_ROLLOUT_RUNBOOK_ID\n' +
      '      || runbookId === OMEGAPRIME_API_ROLLOUT_RUNBOOK_ID\n' +
      '      || runbookId === OMEGAPRIME_WORKER_ROLLOUT_RUNBOOK_ID',
  );
  expect(source).toContain(
    'await dispatchPortalDeploymentRolloutRunbookAsync(corrId, runbookId, parameters)',
  );
  expect(source).not.toContain('dispatchPortalDeploymentRolloutRunbook(corrId, runbookId, parameters)');
  expect(source).toContain("event: 'RUNBOOK_EXECUTION_FAILED'");
  expect(source).toContain("'korenet-infrastructure-errors'");
});
