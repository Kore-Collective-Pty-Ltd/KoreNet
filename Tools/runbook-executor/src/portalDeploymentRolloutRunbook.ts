import { spawnSync } from 'node:child_process';
import { isMainThread, parentPort, Worker, workerData } from 'node:worker_threads';

export const KCM2_CARDPORTAL_ROLLOUT_RUNBOOK_ID = 'RB-KCM2-CARDPORTAL-ROLLOUT-001';
export const KORETRADEX_PLATFORM_ROLLOUT_RUNBOOK_ID = 'RB-KORETRADEX-PLATFORM-ROLLOUT-001';
export const CRM_PORTAL_ROLLOUT_RUNBOOK_ID = 'RB-CRM-PORTAL-ROLLOUT-001';
export const KORESETTLE_ROLLOUT_RUNBOOK_ID = 'RB-GOLIVE-ROLLOUT-KORESETTLE';
export const OMEGAPRIME_API_ROLLOUT_RUNBOOK_ID = 'RB-OMEGAPRIME-API-ROLLOUT-001';
export const OMEGAPRIME_WORKER_ROLLOUT_RUNBOOK_ID = 'RB-OMEGAPRIME-WORKER-ROLLOUT-001';
export const KORECARD_FLEET_ROLLOUT_RUNBOOK_ID = 'RB-KORECARD-ROLLOUT-001';
export const KORECARD_DEFAULT_ROLLOUT_RUNBOOK_ID = 'RB-KORECARD-DEFAULT-ROLLOUT-001';
export const KORENET_CARDPORTAL_ROLLOUT_RUNBOOK_ID = 'RB-KORENET-CARDPORTAL-ROLLOUT-001';

export type PortalDeploymentRolloutResult = {
  status: 'COMPLETED' | 'FAILED';
  exitCode: number | null;
  stdoutTail: string;
  stderrTail: string;
};

export type PortalDeploymentCommandResult = {
  status: number | null;
  stdout: string;
  stderr: string;
};

export type PortalDeploymentKubectlRunner = (args: string[]) => PortalDeploymentCommandResult;
export type PortalDeploymentHttpRunner = (url: string) => PortalDeploymentCommandResult;
export type PortalDeploymentSleepRunner = (milliseconds: number) => void;

type PortalDefinition = {
  runbookId: string;
  // Namespace the target deployment lives in; defaults to 'default' when unset.
  namespace?: string;
  deployment: string;
  container: string;
  imagePattern: RegExp;
  imagePrefix: string;
  sourceCommitPattern: RegExp;
  sourceCommitImageGroup?: number;
  approvedSourceImages?: Readonly<Record<string, string>>;
  rollbackImage: string;
  allowedCurrentImages?: readonly string[];
  attestedCurrentImages?: Readonly<Record<string, string>>;
  podSelector?: string;
  // Set where the service redeploys often, so rollback is validated by shape rather than a constant that goes stale after each release.
  rollbackImagePattern?: RegExp;
  verificationUrls: readonly string[];
  verificationAttempts?: number;
  verificationDelayMs?: number;
  verify: (responses: ReadonlyMap<string, string>) => string | null;
};

const NAMESPACE = 'default';
const ROLLOUT_TIMEOUT = '600s';
const OMEGAPRIME_API_INTERNAL_URLS = [
  'http://omegaprime.default.svc.cluster.local/health',
  'http://omegaprime.default.svc.cluster.local/api/v1/capabilities',
] as const;

function parseJsonObject(label: string, value: string): Record<string, unknown> {
  const parsed: unknown = JSON.parse(value);
  if (!parsed || typeof parsed !== 'object' || Array.isArray(parsed)) {
    throw new Error(`${label} response must be a JSON object`);
  }
  return parsed as Record<string, unknown>;
}

const DEFINITIONS: Record<string, PortalDefinition> = {
  [KCM2_CARDPORTAL_ROLLOUT_RUNBOOK_ID]: {
    runbookId: KCM2_CARDPORTAL_ROLLOUT_RUNBOOK_ID,
    deployment: 'cardportal',
    container: 'cardportal',
    imagePattern: /^korenetsacr\.azurecr\.io\/korenet\/kcm2-portal@sha256:([a-f0-9]{64})$/,
    imagePrefix: 'korenetsacr.azurecr.io/korenet/kcm2-portal@sha256:',
    sourceCommitPattern: /^[0-9a-f]{40}$/,
    approvedSourceImages: {
      '8e34e53fde368170d8825e0d71f1b6f013c66288':
        'korenetsacr.azurecr.io/korenet/kcm2-portal@sha256:8159c1b862ec980a71b0dc405da569d1e701cac2652ad05b535868bdf9191511',
      '8646a1bacff543136c7b8de877f9ab404955cd54':
        'korenetsacr.azurecr.io/korenet/kcm2-portal@sha256:cb676660d70fac6ba51fcd8c8f13f2276467a916bc594383f49c84d5d63bd894',
      '80e8713767fe433360ed2651049a6213816c7b20':
        'korenetsacr.azurecr.io/korenet/kcm2-portal@sha256:4100735f2d4d5cf572b5069bafab56ca7a2840f15a5d128cdecd0d78d138382c',
      '5e457ddab594ea6f88db72c041e56fe965111848':
        'korenetsacr.azurecr.io/korenet/kcm2-portal@sha256:e55408f4fdd83e918115849ed6e12e9a532cd7206b2fb64eaeaf03f48e339b6c',
      '6739a9f2be804159b8509af37e34f1f42de1f7b0':
        'korenetsacr.azurecr.io/korenet/kcm2-portal@sha256:b451e749607ef3b0f6052669d51e87dcce341dab38c597d0d0378f90a43703b6',
      '7efff63a34ceb607679df275a69f0e8131195752':
        'korenetsacr.azurecr.io/korenet/kcm2-portal@sha256:416b3d501fd4bb6e7c224a1d067429a0af9d196ff21e79bd440340ccb69a3d8d',
      'ba486e7fcb551e65f6822b15a54b791f8a081724':
        'korenetsacr.azurecr.io/korenet/kcm2-portal@sha256:5228c6ec7c0c1b896424023c6cfcae86a4a07f80c5331a6d0a43ff5c1cf5fb76',
      'ed66cfbb8ddadf29b4f2782014f2458ab6967a05':
        'korenetsacr.azurecr.io/korenet/kcm2-portal@sha256:ccdf2fbebda81a2f9a2a58526e6eb6db6750d43cfb03dbac8f193d00119bf698',
    },
    rollbackImage: 'korenetsacr.azurecr.io/korenet/kcm2-portal@sha256:1dce3695698d692a8b4f41aa23b05f24981a265b44def33350b52afcb3093638',
    rollbackImagePattern: /^(?:korenetsacr\.azurecr\.io\/korenet\/kcm2-portal@sha256:[a-f0-9]{64}|korenetsacr\.azurecr\.io\/korenet\/cardportal@sha256:(?:1ac33f7f09eb75f358b2b21ef834973b6f1efc798da1897f5b1fd514f64cd01c|edae53c0c5204e16e16f1a6ea9e25492de6db911bfbe278b24183f1070075df1|99af1a75ac9fd51aa2e91d3a3f06d728cf89554f137d9fb1adf64d8e2da537ca))$/,
    allowedCurrentImages: [
      'korenetsacr.azurecr.io/korenet/kcm2-portal@sha256:ccdf2fbebda81a2f9a2a58526e6eb6db6750d43cfb03dbac8f193d00119bf698',
      'korenetsacr.azurecr.io/korenet/kcm2-portal@sha256:8159c1b862ec980a71b0dc405da569d1e701cac2652ad05b535868bdf9191511',
      'korenetsacr.azurecr.io/korenet/cardportal:m365-20260727',
      'korenetsacr.azurecr.io/korenet/cardportal@sha256:edae53c0c5204e16e16f1a6ea9e25492de6db911bfbe278b24183f1070075df1',
      'korenetsacr.azurecr.io/korenet/cardportal@sha256:99af1a75ac9fd51aa2e91d3a3f06d728cf89554f137d9fb1adf64d8e2da537ca',
      'korenetsacr.azurecr.io/korenet/african-ai-engine@sha256:8b88fc8ea847647cc97ce841db22ddc5f5b9066f7f5564d5839736699655ede9',
      'korenetsacr.azurecr.io/african-ai-engine@sha256:04dc3e2da8e60d3107c016b47c219ec9ef4084c3c086b261d391e10e92c9c559',
    ],
    attestedCurrentImages: {
      'korenetsacr.azurecr.io/korenet/cardportal:7.7.8-treasury':
        'korenetsacr.azurecr.io/korenet/cardportal@sha256:99af1a75ac9fd51aa2e91d3a3f06d728cf89554f137d9fb1adf64d8e2da537ca',
      'korenetsacr.azurecr.io/korenet/african-ai-engine:2.0.3':
        'korenetsacr.azurecr.io/korenet/african-ai-engine@sha256:8b88fc8ea847647cc97ce841db22ddc5f5b9066f7f5564d5839736699655ede9',
      'korenetsacr.azurecr.io/korenet/cardportal:7.7.8-msal':
        'korenetsacr.azurecr.io/korenet/cardportal@sha256:edae53c0c5204e16e16f1a6ea9e25492de6db911bfbe278b24183f1070075df1',
    },
    podSelector: 'app=cardportal',
    verificationUrls: [
      'https://kcm2.korenet.cloud/health',
      'https://kcm2.korenet.cloud/control-center',
    ],
    verificationAttempts: 5,
    verificationDelayMs: 5_000,
    verify: (responses) => {
      const health = parseJsonObject('health', responses.get('https://kcm2.korenet.cloud/health') ?? '');
      if (health['status'] !== 'healthy' || health['module'] !== 'CardManagementPortal') {
        return 'health response must report status=healthy and module=CardManagementPortal';
      }
      const page = responses.get('https://kcm2.korenet.cloud/control-center') ?? '';
      return page.includes('KCM2 | Control Center')
        ? null
        : 'control-center response must contain the KCM2 | Control Center marker';
    },
  },
  [KORECARD_FLEET_ROLLOUT_RUNBOOK_ID]: {
    runbookId: KORECARD_FLEET_ROLLOUT_RUNBOOK_ID,
    namespace: 'korenet',
    deployment: 'korenet-akskoreneet-korecard',
    container: 'korecard',
    imagePattern: /^korenetsacr\.azurecr\.io\/korecard@sha256:([a-f0-9]{64})$/,
    imagePrefix: 'korenetsacr.azurecr.io/korecard@sha256:',
    sourceCommitPattern: /^[0-9a-f]{40}$/,
    approvedSourceImages: {
      'd32eec36a0db547e1f1e82312e568f5757190414':
        'korenetsacr.azurecr.io/korecard@sha256:5a11bdff60664ee43c1d65f04534f684c5ed1d38d7c45d416f6e8438dc212691',
    },
    rollbackImage: 'korenetsacr.azurecr.io/korecard@sha256:eb8bce801ed9478e1b0ee514983ec5ca5db7c7c419097cf41a22c0f384f029bf',
    allowedCurrentImages: [
      'korenetsacr.azurecr.io/korecard@sha256:eb8bce801ed9478e1b0ee514983ec5ca5db7c7c419097cf41a22c0f384f029bf',
    ],
    podSelector: 'app.kubernetes.io/instance=korenet-akskoreneet,app.kubernetes.io/name=korecard',
    verificationUrls: [
      'http://korenet-akskoreneet-korecard.korenet.svc.cluster.local/health',
    ],
    verificationAttempts: 5,
    verificationDelayMs: 5_000,
    verify: (responses) => {
      const health = parseJsonObject('health', responses.get('http://korenet-akskoreneet-korecard.korenet.svc.cluster.local/health') ?? '');
      return health['status'] === 'healthy' && health['module'] === 'KoreCard'
        ? null
        : 'health response must report status=healthy and module=KoreCard';
    },
  },
  [KORECARD_DEFAULT_ROLLOUT_RUNBOOK_ID]: {
    runbookId: KORECARD_DEFAULT_ROLLOUT_RUNBOOK_ID,
    deployment: 'korecard',
    container: 'korecard',
    imagePattern: /^korenetsacr\.azurecr\.io\/korecard@sha256:([a-f0-9]{64})$/,
    imagePrefix: 'korenetsacr.azurecr.io/korecard@sha256:',
    sourceCommitPattern: /^[0-9a-f]{40}$/,
    approvedSourceImages: {
      'd32eec36a0db547e1f1e82312e568f5757190414':
        'korenetsacr.azurecr.io/korecard@sha256:5a11bdff60664ee43c1d65f04534f684c5ed1d38d7c45d416f6e8438dc212691',
    },
    rollbackImage: 'korenetsacr.azurecr.io/korecard@sha256:eb8bce801ed9478e1b0ee514983ec5ca5db7c7c419097cf41a22c0f384f029bf',
    allowedCurrentImages: [
      'korenetsacr.azurecr.io/korecard@sha256:eb8bce801ed9478e1b0ee514983ec5ca5db7c7c419097cf41a22c0f384f029bf',
    ],
    podSelector: 'app.kubernetes.io/instance=korenet,app.kubernetes.io/name=korecard',
    verificationUrls: [
      'http://korecard.default.svc.cluster.local/health',
    ],
    verificationAttempts: 5,
    verificationDelayMs: 5_000,
    verify: (responses) => {
      const health = parseJsonObject('health', responses.get('http://korecard.default.svc.cluster.local/health') ?? '');
      return health['status'] === 'healthy' && health['module'] === 'KoreCard'
        ? null
        : 'health response must report status=healthy and module=KoreCard';
    },
  },
  [KORENET_CARDPORTAL_ROLLOUT_RUNBOOK_ID]: {
    runbookId: KORENET_CARDPORTAL_ROLLOUT_RUNBOOK_ID,
    namespace: 'korenet',
    deployment: 'korenet-akskoreneet-cardportal',
    container: 'cardportal',
    imagePattern: /^korenetsacr\.azurecr\.io\/korenet\/kcm2-portal@sha256:([a-f0-9]{64})$/,
    imagePrefix: 'korenetsacr.azurecr.io/korenet/kcm2-portal@sha256:',
    sourceCommitPattern: /^[0-9a-f]{40}$/,
    approvedSourceImages: {
      '8e34e53fde368170d8825e0d71f1b6f013c66288':
        'korenetsacr.azurecr.io/korenet/kcm2-portal@sha256:8159c1b862ec980a71b0dc405da569d1e701cac2652ad05b535868bdf9191511',
      '8646a1bacff543136c7b8de877f9ab404955cd54':
        'korenetsacr.azurecr.io/korenet/kcm2-portal@sha256:cb676660d70fac6ba51fcd8c8f13f2276467a916bc594383f49c84d5d63bd894',
    },
    rollbackImage: 'korenetsacr.azurecr.io/cardportal@sha256:72bd299cd48f3338f85095187715b17146f9d8f23382557c3cabcf7349bb18c0',
    allowedCurrentImages: [
      'korenetsacr.azurecr.io/cardportal@sha256:72bd299cd48f3338f85095187715b17146f9d8f23382557c3cabcf7349bb18c0',
      'korenetsacr.azurecr.io/korenet/kcm2-portal@sha256:8159c1b862ec980a71b0dc405da569d1e701cac2652ad05b535868bdf9191511',
    ],
    podSelector: 'app.kubernetes.io/instance=korenet-akskoreneet,app.kubernetes.io/name=cardportal',
    verificationUrls: [
      'http://korenet-akskoreneet-cardportal.korenet.svc.cluster.local/health',
    ],
    verificationAttempts: 5,
    verificationDelayMs: 5_000,
    verify: (responses) => {
      const health = parseJsonObject('health', responses.get('http://korenet-akskoreneet-cardportal.korenet.svc.cluster.local/health') ?? '');
      return health['status'] === 'healthy' && health['module'] === 'CardManagementPortal'
        ? null
        : 'health response must report status=healthy and module=CardManagementPortal';
    },
  },
  [KORETRADEX_PLATFORM_ROLLOUT_RUNBOOK_ID]: {
    runbookId: KORETRADEX_PLATFORM_ROLLOUT_RUNBOOK_ID,
    deployment: 'koretradex-platform',
    container: 'koretradex-platform',
    imagePattern: /^korenetsacr\.azurecr\.io\/koretradex-platform:([0-9a-f]{40})$/,
    imagePrefix: 'korenetsacr.azurecr.io/koretradex-platform:',
    sourceCommitPattern: /^[0-9a-f]{40}$/,
    sourceCommitImageGroup: 1,
    rollbackImage: 'korenetsacr.azurecr.io/koretradex-platform:1.0.0',
    verificationUrls: [
      'https://trading.korenet.cloud/healthz',
      'https://trading.korenet.cloud/readyz',
      'https://trading.korenet.cloud/control-center',
    ],
    verify: (responses) => {
      const health = parseJsonObject('healthz', responses.get('https://trading.korenet.cloud/healthz') ?? '');
      if (health['status'] !== 'ok' || health['service'] !== 'koretradex-platform') {
        return 'healthz response must report status=ok and service=koretradex-platform';
      }
      const ready = parseJsonObject('readyz', responses.get('https://trading.korenet.cloud/readyz') ?? '');
      if (ready['status'] !== 'ready' || ready['executionMode'] !== 'propose-only') {
        return 'readyz response must report status=ready and executionMode=propose-only';
      }
      const page = responses.get('https://trading.korenet.cloud/control-center') ?? '';
      return page.includes('KoreTradeX Control Center')
        ? null
        : 'control-center response must contain the KoreTradeX Control Center marker';
    },
  },
  [CRM_PORTAL_ROLLOUT_RUNBOOK_ID]: {
    runbookId: CRM_PORTAL_ROLLOUT_RUNBOOK_ID,
    deployment: 'crm-portal',
    container: 'crm-portal',
    imagePattern: /^korenetsacr\.azurecr\.io\/crm-portal@sha256:([a-f0-9]{64})$/,
    imagePrefix: 'korenetsacr.azurecr.io/crm-portal@sha256:',
    sourceCommitPattern: /^[0-9a-f]{40}$/,
    rollbackImage:
      'korenetsacr.azurecr.io/crm-portal@sha256:2b67cea6e9fd22910e7fb5f5b4f08c432ce64c9d630164bc295c91aeefae8311',
    rollbackImagePattern: /^korenetsacr\.azurecr\.io\/crm-portal@sha256:[a-f0-9]{64}$/,
    attestedCurrentImages: {
      'korenetsacr.azurecr.io/crm-portal:3731d1111f9a15f3fc82ad1166510fa2ae0c50cb':
        'korenetsacr.azurecr.io/crm-portal@sha256:f2cdcd8f2960c994b24eb49a2b427216545bb54a43efb8a83ea0ce14182294ce',
    },
    podSelector: 'app=crm-portal',
    verificationUrls: ['https://crm.korenet.cloud/health'],
    // Connection-refused returns instantly, so the real budget is attempts x delay.
    // The ingress uses affinity-mode=persistent and keeps routing to a terminated
    // pod for ~100s after rollout, which a 5x5s (~21s) budget cannot outlast.
    verificationAttempts: 25,
    verificationDelayMs: 5_000,
    verify: (responses) => {
      const health = parseJsonObject(
        'health',
        responses.get('https://crm.korenet.cloud/health') ?? '',
      );
      const service = health['serviceName'] ?? health['service'];
      return health['status'] === 'healthy'
        && typeof service === 'string'
        && service.toLowerCase().includes('crm-portal')
        ? null
        : 'health response must report status=healthy and a CRM portal service name';
    },
  },
  [OMEGAPRIME_API_ROLLOUT_RUNBOOK_ID]: {
    runbookId: OMEGAPRIME_API_ROLLOUT_RUNBOOK_ID,
    deployment: 'omegaprime',
    container: 'omegaprime',
    imagePattern: /^korenetsacr\.azurecr\.io\/omegaprime@sha256:([a-f0-9]{64})$/,
    imagePrefix: 'korenetsacr.azurecr.io/omegaprime@sha256:',
    sourceCommitPattern: /^[0-9a-f]{40}$/,
    rollbackImage:
      'korenetsacr.azurecr.io/omegaprime@sha256:83f91cb686a55e1ea05a3a84e7b8560250be444bd5b8490367f38206d2edcace',
    rollbackImagePattern: /^korenetsacr\.azurecr\.io\/omegaprime(?::[0-9]+\.[0-9]+\.[0-9]+|@sha256:[a-f0-9]{64})$/,
    attestedCurrentImages: {
      'korenetsacr.azurecr.io/omegaprime:0.2.0':
        'korenetsacr.azurecr.io/omegaprime@sha256:83f91cb686a55e1ea05a3a84e7b8560250be444bd5b8490367f38206d2edcace',
    },
    podSelector: 'app=omegaprime,component=api',
    verificationUrls: OMEGAPRIME_API_INTERNAL_URLS,
    // API uses Recreate strategy; brief unavailability during the swap is expected.
    verificationAttempts: 12,
    verificationDelayMs: 5_000,
    verify: (responses) => {
      const health = parseJsonObject(
        'health',
        responses.get('http://omegaprime.default.svc.cluster.local/health') ?? '',
      );
      if (
        health['status'] !== 'healthy'
        || health['service'] !== 'omegaprime'
        || health['durable'] !== true
        || health['mssqlConnected'] !== true
      ) {
        return 'health response must report status=healthy, service=omegaprime, durable=true and mssqlConnected=true';
      }
      const caps = parseJsonObject(
        'capabilities',
        responses.get('http://omegaprime.default.svc.cluster.local/api/v1/capabilities') ?? '',
      );
      return Array.isArray(caps['capabilities'])
        ? null
        : 'capabilities response must contain a capabilities array (KUAO surface present)';
    },
  },
  [OMEGAPRIME_WORKER_ROLLOUT_RUNBOOK_ID]: {
    runbookId: OMEGAPRIME_WORKER_ROLLOUT_RUNBOOK_ID,
    deployment: 'omegaprime-worker',
    container: 'worker',
    imagePattern: /^korenetsacr\.azurecr\.io\/omegaprime@sha256:([a-f0-9]{64})$/,
    imagePrefix: 'korenetsacr.azurecr.io/omegaprime@sha256:',
    sourceCommitPattern: /^[0-9a-f]{40}$/,
    rollbackImage:
      'korenetsacr.azurecr.io/omegaprime@sha256:83f91cb686a55e1ea05a3a84e7b8560250be444bd5b8490367f38206d2edcace',
    rollbackImagePattern: /^korenetsacr\.azurecr\.io\/omegaprime(?::[0-9]+\.[0-9]+\.[0-9]+|@sha256:[a-f0-9]{64})$/,
    attestedCurrentImages: {
      'korenetsacr.azurecr.io/omegaprime:0.2.0':
        'korenetsacr.azurecr.io/omegaprime@sha256:83f91cb686a55e1ea05a3a84e7b8560250be444bd5b8490367f38206d2edcace',
    },
    podSelector: 'app=omegaprime,component=worker',
    // The worker exposes no HTTP surface; verification is rollout completion plus
    // the anti-reversion image check. Liveness evidence lands in prime.Workers
    // heartbeats, which are MSSQL-leased and visible to the registry.
    verificationUrls: [],
    verify: () => null,
  },
  [KORESETTLE_ROLLOUT_RUNBOOK_ID]: {
    runbookId: KORESETTLE_ROLLOUT_RUNBOOK_ID,
    deployment: 'koresettle',
    container: 'koresettle',
    // Digest-only immutable target. Tag references are rejected — the golive
    // orchestrator supplies the ACR-verified digest of the reviewed build.
    imagePattern: /^korenetsacr\.azurecr\.io\/koresettle@sha256:([a-f0-9]{64})$/,
    imagePrefix: 'korenetsacr.azurecr.io/koresettle@sha256:',
    sourceCommitPattern: /^[0-9a-f]{40}$/,
    approvedSourceImages: {
      // omega-777-v1.4 decision-3 image: security-remediated + durable UETR
      // tenant store + ODBC driver (bookworm). ACR build run dfdx2, digest
      // verified by registry readback (2026-12-24T12:57Z). Bound so the
      // dispatcher only ever deploys this reviewed image — never the
      // superseded drafts (67ff6f8e unsafe, fe9f5a49 pre-durable-store).
      '55c3fb58363aa5fc61ec08efd738d0615ac559d6':
        'korenetsacr.azurecr.io/koresettle@sha256:1724b27785038c5bedd5b4c02d3873ce63d55edf2131dd772318aabbd159c374',
    },
    rollbackImage:
      'korenetsacr.azurecr.io/koresettle:77.7.7@sha256:546c9db71e8e2abebd91cabc204a19c899ed79b68947b92761796c69d033e9e0',
    rollbackImagePattern: /^korenetsacr\.azurecr\.io\/koresettle(?::77\.7\.7)?@sha256:[a-f0-9]{64}$/,
    podSelector: 'app=koresettle',
    // koresettle exposes no public ingress; health verification uses the
    // in-cluster ClusterIP service (executor runs in the same cluster).
    verificationUrls: [
      'http://koresettle.default.svc.cluster.local/healthz',
      'http://koresettle.default.svc.cluster.local/readyz',
    ],
    verificationAttempts: 10,
    verificationDelayMs: 5_000,
    verify: (responses) => {
      const health = parseJsonObject(
        'healthz',
        responses.get('http://koresettle.default.svc.cluster.local/healthz') ?? '',
      );
      if (health['status'] !== 'LIVE' || health['service'] !== 'koresettle') {
        return 'healthz response must report status=LIVE and service=koresettle';
      }
      const ready = parseJsonObject(
        'readyz',
        responses.get('http://koresettle.default.svc.cluster.local/readyz') ?? '',
      );
      return ready['status'] === 'READY' && ready['service'] === 'koresettle'
        ? null
        : 'readyz response must report status=READY and service=koresettle';
    },
  },
};

const defaultKubectlRunner: PortalDeploymentKubectlRunner = (args) => {
  const proc = spawnSync('kubectl', args, {
    encoding: 'utf8',
    timeout: args.includes('rollout') ? 660_000 : 120_000,
    env: { ...process.env },
  });
  return {
    status: proc.status,
    stdout: String(proc.stdout ?? ''),
    stderr: String(proc.stderr ?? proc.error?.message ?? ''),
  };
};

const defaultHttpRunner: PortalDeploymentHttpRunner = (url) => {
  const proc = spawnSync('wget', ['--timeout=20', '--tries=1', '-qO-', url], {
    encoding: 'utf8',
    timeout: 25_000,
    env: { ...process.env },
  });
  return {
    status: proc.status,
    stdout: String(proc.stdout ?? ''),
    stderr: String(proc.stderr ?? proc.error?.message ?? ''),
  };
};

const defaultSleepRunner: PortalDeploymentSleepRunner = (milliseconds) => {
  Atomics.wait(new Int32Array(new SharedArrayBuffer(4)), 0, 0, milliseconds);
};

function tail(value: string, length = 2_000): string {
  return value.slice(-length);
}

function completed(
  correlationId: string,
  mode: 'DRY_RUN' | 'IDEMPOTENT' | 'APPLIED',
  image: string,
  detail: string,
): PortalDeploymentRolloutResult {
  return {
    status: 'COMPLETED',
    exitCode: 0,
    stdoutTail: JSON.stringify({ correlationId, mode, image, detail }),
    stderrTail: '',
  };
}

function failed(
  correlationId: string,
  detail: string,
  stdout = '',
): PortalDeploymentRolloutResult {
  return {
    status: 'FAILED',
    exitCode: 2,
    stdoutTail: JSON.stringify({ correlationId, status: 'FAILED', output: tail(stdout) }),
    stderrTail: tail(detail),
  };
}

function exactStringArray(value: unknown, expected: readonly string[]): boolean {
  return Array.isArray(value)
    && value.length === expected.length
    && value.every((entry, index) => entry === expected[index]);
}

function validateParameters(
  definition: PortalDefinition,
  parameters: Record<string, unknown>,
): string | null {
  const executionIntentObject = parameters['executionIntentObject'];
  if (
    executionIntentObject === null
    || typeof executionIntentObject !== 'object'
    || Array.isArray(executionIntentObject)
  ) {
    return 'executionIntentObject must be a separate object';
  }
  const targetNamespace = definition.namespace ?? NAMESPACE;
  if (parameters['namespace'] !== targetNamespace) return `namespace must be ${targetNamespace}`;
  if (parameters['deployment'] !== definition.deployment) {
    return `deployment must be ${definition.deployment}`;
  }
  if (parameters['container'] !== definition.container) {
    return `container must be ${definition.container}`;
  }
  const image = parameters['image'];
  const imageMatch = typeof image === 'string' ? image.match(definition.imagePattern) : null;
  if (!imageMatch) return `image must match ${definition.imagePrefix}<approved immutable reference>`;
  const sourceCommit = parameters['sourceCommit'];
  if (typeof sourceCommit !== 'string' || !definition.sourceCommitPattern.test(sourceCommit)) {
    return 'sourceCommit must be a 40-character lowercase hex commit';
  }
  if (
    definition.sourceCommitImageGroup !== undefined
    && sourceCommit !== imageMatch[definition.sourceCommitImageGroup]
  ) {
    return 'sourceCommit must exactly match the 40-character image commit tag';
  }
  if (
    definition.approvedSourceImages !== undefined
    && definition.approvedSourceImages[sourceCommit] !== image
  ) {
    return 'image must exactly match the reviewed digest for sourceCommit';
  }
  const rollbackImage = parameters['rollbackImage'];
  if (definition.rollbackImagePattern) {
    if (typeof rollbackImage !== 'string' || !definition.rollbackImagePattern.test(rollbackImage)) {
      return `rollbackImage must match ${definition.imagePrefix}<approved immutable reference>`;
    }
    if (rollbackImage === parameters['image']) {
      return 'rollbackImage must differ from the target image';
    }
  } else if (rollbackImage !== definition.rollbackImage) {
    return `rollbackImage must be ${definition.rollbackImage}`;
  }
  if (parameters['rollbackOnFailure'] !== true) return 'rollbackOnFailure must be true';
  if (!exactStringArray(parameters['verificationUrls'], definition.verificationUrls)) {
    return `verificationUrls must be ${JSON.stringify(definition.verificationUrls)}`;
  }
  return null;
}

function imageJsonPath(definition: PortalDefinition): string {
  return `jsonpath={.spec.template.spec.containers[?(@.name=="${definition.container}")].image}`;
}

function readCurrentImage(
  definition: PortalDefinition,
  runner: PortalDeploymentKubectlRunner,
): { image: string; result: PortalDeploymentCommandResult } {
  const result = runner([
    '-n', definition.namespace ?? NAMESPACE, 'get', 'deployment', definition.deployment, '-o', imageJsonPath(definition),
  ]);
  return { image: result.stdout.trim(), result };
}

function readyPodAttestsImage(
  definition: PortalDefinition,
  runner: PortalDeploymentKubectlRunner,
  expectedImage: string,
): { attested: boolean; result: PortalDeploymentCommandResult } {
  const result = runner([
    '-n', definition.namespace ?? NAMESPACE, 'get', 'pods', '-l', definition.podSelector ?? '', '-o', 'json',
  ]);
  if (result.status !== 0) return { attested: false, result };

  try {
    const document = JSON.parse(result.stdout) as {
      items?: Array<{
        status?: {
          conditions?: Array<{ type?: string; status?: string }>;
          containerStatuses?: Array<{
            name?: string;
            ready?: boolean;
            imageID?: string;
          }>;
        };
      }>;
    };
    const attested = (document.items ?? [])
      .filter((pod) => pod.status?.conditions?.some(
        (condition) => condition.type === 'Ready' && condition.status === 'True',
      ))
      .flatMap((pod) => pod.status?.containerStatuses ?? [])
      .filter((container) => container.name === definition.container && container.ready === true)
      .map((container) => String(container.imageID ?? '').replace(/^docker-pullable:\/\//, ''))
      .includes(expectedImage);
    return { attested, result };
  } catch {
    return { attested: false, result };
  }
}

function setImage(
  definition: PortalDefinition,
  runner: PortalDeploymentKubectlRunner,
  image: string,
): PortalDeploymentCommandResult {
  return runner([
    '-n', definition.namespace ?? NAMESPACE, 'set', 'image', `deployment/${definition.deployment}`,
    `${definition.container}=${image}`,
  ]);
}

function waitForRollout(
  definition: PortalDefinition,
  runner: PortalDeploymentKubectlRunner,
): PortalDeploymentCommandResult {
  return runner([
    '-n', definition.namespace ?? NAMESPACE, 'rollout', 'status', `deployment/${definition.deployment}`,
    `--timeout=${ROLLOUT_TIMEOUT}`,
  ]);
}

function verifyPublicSurface(
  definition: PortalDefinition,
  http: PortalDeploymentHttpRunner,
  sleep: PortalDeploymentSleepRunner,
): { ok: boolean; detail: string } {
  const attempts = definition.verificationAttempts ?? 1;
  let lastSemanticError = 'public verification did not run';
  for (let attempt = 1; attempt <= attempts; attempt += 1) {
    const responses = new Map<string, string>();
    let transportError: string | null = null;
    for (const url of definition.verificationUrls) {
      const result = http(url);
      if (result.status !== 0) {
        transportError = `${url} request failed: ${tail(result.stderr || result.stdout, 500)}`;
        break;
      }
      responses.set(url, result.stdout);
    }
    if (transportError) {
      lastSemanticError = transportError;
    } else {
      try {
        const error = definition.verify(responses);
        if (!error) {
          return {
            ok: true,
            detail: attempt === 1
              ? 'public surface verified'
              : `public surface verified on attempt ${attempt}`,
          };
        }
        lastSemanticError = error;
      } catch (error: unknown) {
        lastSemanticError = `public response was invalid: ${error instanceof Error ? error.message : String(error)}`;
      }
    }
    if (attempt < attempts && definition.verificationDelayMs) {
      sleep(definition.verificationDelayMs);
    }
  }
  return { ok: false, detail: `${lastSemanticError} after ${attempts} attempts` };
}

function rollback(
  definition: PortalDefinition,
  runner: PortalDeploymentKubectlRunner,
  rollbackImage: string,
): { ok: boolean; detail: string; output: string } {
  const restored = setImage(definition, runner, rollbackImage);
  if (restored.status !== 0) {
    return {
      ok: false,
      detail: `rollback mutation failed: ${tail(restored.stderr || restored.stdout, 500)}`,
      output: restored.stdout,
    };
  }
  const rollout = waitForRollout(definition, runner);
  if (rollout.status !== 0) {
    return {
      ok: false,
      detail: `rollback rollout failed: ${tail(rollout.stderr || rollout.stdout, 500)}`,
      output: [restored.stdout, rollout.stdout].filter(Boolean).join('\n'),
    };
  }
  const current = readCurrentImage(definition, runner);
  if (current.result.status !== 0 || current.image !== rollbackImage) {
    return {
      ok: false,
      detail: `rollback image verification failed: ${tail(current.result.stderr || current.image, 500)}`,
      output: [restored.stdout, rollout.stdout, current.result.stdout].filter(Boolean).join('\n'),
    };
  }
  return {
    ok: true,
    detail: `rollback succeeded to ${rollbackImage}`,
    output: [restored.stdout, rollout.stdout, current.result.stdout].filter(Boolean).join('\n'),
  };
}

function failAfterMutation(
  correlationId: string,
  detail: string,
  definition: PortalDefinition,
  runner: PortalDeploymentKubectlRunner,
  output: string,
  rollbackImage: string,
): PortalDeploymentRolloutResult {
  const restored = rollback(definition, runner, rollbackImage);
  return failed(
    correlationId,
    `${detail}; ${restored.detail}`,
    [output, restored.output].filter(Boolean).join('\n'),
  );
}

export function dispatchPortalDeploymentRolloutRunbook(
  correlationId: string,
  runbookId: string,
  parameters: Record<string, unknown>,
  kubectlRunner: PortalDeploymentKubectlRunner = defaultKubectlRunner,
  httpRunner: PortalDeploymentHttpRunner = defaultHttpRunner,
  sleepRunner: PortalDeploymentSleepRunner = defaultSleepRunner,
): PortalDeploymentRolloutResult {
  const definition = DEFINITIONS[runbookId];
  if (!definition) return failed(correlationId, 'runbookId is not permitted');
  const invalid = validateParameters(definition, parameters);
  if (invalid) return failed(correlationId, invalid);

  const targetImage = parameters['image'] as string;
  const rollbackImage = parameters['rollbackImage'] as string;
  const current = readCurrentImage(definition, kubectlRunner);
  if (current.result.status !== 0) {
    return failed(
      correlationId,
      `failed to read current image: ${tail(current.result.stderr || current.result.stdout, 500)}`,
    );
  }
  const expectedRuntimeImage = definition.attestedCurrentImages?.[current.image];
  if (expectedRuntimeImage) {
    const runtime = readyPodAttestsImage(definition, kubectlRunner, expectedRuntimeImage);
    if (!runtime.attested) {
      return failed(
        correlationId,
        `refusing current image ${current.image}: Ready pod does not attest ${expectedRuntimeImage}`,
        runtime.result.stdout,
      );
    }
  } else if (
    current.image !== rollbackImage
    && current.image !== targetImage
    && !definition.allowedCurrentImages?.includes(current.image)
  ) {
    return failed(correlationId, `refusing unexpected current image ${current.image}`);
  }

  if (parameters['dryRun'] === true || parameters['dry_run'] === true) {
    return completed(correlationId, 'DRY_RUN', current.image, `target=${targetImage}`);
  }

  if (current.image === targetImage) {
    const rollout = waitForRollout(definition, kubectlRunner);
    if (rollout.status !== 0) {
      return failed(correlationId, `idempotent rollout verification failed: ${tail(rollout.stderr || rollout.stdout, 500)}`);
    }
    const publicCheck = verifyPublicSurface(definition, httpRunner, sleepRunner);
    if (!publicCheck.ok) {
      return failed(correlationId, `idempotent public verification failed: ${publicCheck.detail}`);
    }
    const finalImage = readCurrentImage(definition, kubectlRunner);
    if (finalImage.result.status !== 0 || finalImage.image !== targetImage) {
      return failed(correlationId, `idempotent anti-reversion check failed: got ${finalImage.image || '<unreadable>'}`);
    }
    return completed(correlationId, 'IDEMPOTENT', targetImage, publicCheck.detail);
  }

  const applied = setImage(definition, kubectlRunner, targetImage);
  if (applied.status !== 0) {
    return failed(correlationId, `set-image failed before mutation was established: ${tail(applied.stderr || applied.stdout, 500)}`, applied.stdout);
  }
  const rollout = waitForRollout(definition, kubectlRunner);
  const output = [applied.stdout, rollout.stdout].filter(Boolean).join('\n');
  if (rollout.status !== 0) {
    return failAfterMutation(correlationId, `target rollout failed: ${tail(rollout.stderr || rollout.stdout, 500)}`, definition, kubectlRunner, output, rollbackImage);
  }

  const verifiedImage = readCurrentImage(definition, kubectlRunner);
  if (verifiedImage.result.status !== 0 || verifiedImage.image !== targetImage) {
    return failAfterMutation(correlationId, `post-rollout image verification failed: expected ${targetImage}, got ${verifiedImage.image || '<unreadable>'}`, definition, kubectlRunner, output, rollbackImage);
  }
  const publicCheck = verifyPublicSurface(definition, httpRunner, sleepRunner);
  if (!publicCheck.ok) {
    return failAfterMutation(correlationId, `public verification failed: ${publicCheck.detail}`, definition, kubectlRunner, output, rollbackImage);
  }
  const finalImage = readCurrentImage(definition, kubectlRunner);
  if (finalImage.result.status !== 0 || finalImage.image !== targetImage) {
    return failAfterMutation(correlationId, `anti-reversion image verification failed: expected ${targetImage}, got ${finalImage.image || '<unreadable>'}`, definition, kubectlRunner, output, rollbackImage);
  }

  return completed(correlationId, 'APPLIED', targetImage, publicCheck.detail);
}

export function dispatchPortalDeploymentRolloutRunbookAsync(
  correlationId: string,
  runbookId: string,
  parameters: Record<string, unknown>,
): Promise<PortalDeploymentRolloutResult> {
  return new Promise((resolve) => {
    let result: PortalDeploymentRolloutResult | undefined;
    let workerError: string | undefined;
    let worker: Worker;
    try {
      worker = new Worker(__filename, {
        workerData: { task: 'portal-deployment-rollout', correlationId, runbookId, parameters },
        ...(__filename.endsWith('.ts')
          ? { execArgv: ['-r', require.resolve('ts-node/register/transpile-only')] }
          : {}),
      });
    } catch (error: unknown) {
      resolve(failed(correlationId, `rollout worker could not start: ${error instanceof Error ? error.message : String(error)}`));
      return;
    }
    worker.once('message', (message: PortalDeploymentRolloutResult) => { result = message; });
    worker.once('error', (error) => { workerError = error.message; });
    worker.once('exit', (code) => {
      if (code === 0 && result && !workerError) {
        resolve(result);
        return;
      }
      resolve(failed(
        correlationId,
        `rollout worker failed; mutation outcome requires inspection; no automatic retry: ${workerError ?? `exit=${code}, result=${result ? 'received' : 'missing'}`}`,
      ));
    });
  });
}

if (!isMainThread && workerData?.task === 'portal-deployment-rollout') {
  const result = dispatchPortalDeploymentRolloutRunbook(
    workerData.correlationId,
    workerData.runbookId,
    workerData.parameters,
  );
  parentPort?.postMessage(result);
}
