export interface RegisteredRolloutRunbook {
  runbookId: string;
  requestedAction: string;
  migrationSha256?: readonly string[];
  maximumHealthTimeoutSeconds?: number;
}

export const REGISTERED_ROLLOUT_RUNBOOKS: Readonly<Record<string, RegisteredRolloutRunbook>> = {
  'default/korenet-korenet-api': {
    runbookId: 'RB-DEFAULT-KORENET-API-ROLLOUT-001',
    requestedAction: 'DEPLOY_DEFAULT_KORENET_API',
  },
  'default/korenet-infrastructure-fastapi': {
    runbookId: 'RB-DEFAULT-KORENET-INFRASTRUCTURE-FASTAPI-ROLLOUT-001',
    requestedAction: 'DEPLOY_DEFAULT_KORENET_INFRASTRUCTURE_FASTAPI',
  },
  'korenet/korenet-akskoreneet-korenet-api': {
    runbookId: 'RB-API-DEPLOYMENT-ROLLOUT-KORENET-API-2026-06-03',
    requestedAction: 'DEPLOY_KORENET_API',
  },
  'default/koreone-chip': {
    runbookId: 'RB-KOREONE-CHIP-ROLLOUT-001',
    requestedAction: 'DEPLOY_KOREONE_CHIP_SQL_ONLY',
    maximumHealthTimeoutSeconds: 900,
    migrationSha256: [
      'b33fa0cc841e5f453f7187c78e12d2152ba8489a6ad9d291d21aa7fd1f7a5528',
      'e4d2fa5faa47c8c42dcc23929ef74d81acaa71a5bf943a130d1935a5d9f60342',
    ],
  },
};
