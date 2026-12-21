const { REGISTERED_ROLLOUT_RUNBOOKS, createRedisRolloutTemplate } = require('../dist/registeredRolloutRunbooks');

describe('fixed-target chip rollout mapping', () => {
  it('maps only the default chip deployment to its SQL-only dispatcher', () => {
    const target = REGISTERED_ROLLOUT_RUNBOOKS['default/koreone-chip'];
    expect(target.runbookId).toBe('RB-KOREONE-CHIP-ROLLOUT-001');
    expect(target.requestedAction).toBe('DEPLOY_KOREONE_CHIP_SQL_ONLY');
    expect(target.migrationSha256).toEqual([
      'b33fa0cc841e5f453f7187c78e12d2152ba8489a6ad9d291d21aa7fd1f7a5528',
      'e4d2fa5faa47c8c42dcc23929ef74d81acaa71a5bf943a130d1935a5d9f60342',
    ]);
    expect(target.maximumHealthTimeoutSeconds).toBe(900);
    expect(REGISTERED_ROLLOUT_RUNBOOKS['korenow/koreone-chip']).toBeUndefined();
  });

  it('preserves the existing API dispatcher', () => {
    expect(REGISTERED_ROLLOUT_RUNBOOKS['default/korenet-korenet-api'].runbookId)
      .toBe('RB-DEFAULT-KORENET-API-ROLLOUT-001');
    expect(REGISTERED_ROLLOUT_RUNBOOKS['default/korenet-korenet-api'].migrationSha256)
      .toBeUndefined();
  });
});

describe('fixed-target Redis MCP rollout proposal', () => {
  const image = 'korenetsacr.azurecr.io/mcp/redis@sha256:' + 'a'.repeat(64);

  it('maps only the exact Redis deployment and namespace', () => {
    expect(REGISTERED_ROLLOUT_RUNBOOKS['korenet-copilot/mcp-redis']).toEqual({
      runbookId: 'RB-MCP-REDIS-ROLLOUT-001', requestedAction: 'ROLLOUT_MCP_REDIS_IMAGE',
      maximumHealthTimeoutSeconds: 300, parameterProfile: 'redis-mcp',
    });
    expect(REGISTERED_ROLLOUT_RUNBOOKS['default/mcp-redis']).toBeUndefined();
    expect(REGISTERED_ROLLOUT_RUNBOOKS['korenet-copilot/mcp-graph']).toBeUndefined();
  });

  it('never invents baseline identity or provenance and stays non-executable', () => {
    const template = createRedisRolloutTemplate(image);
    expect(template.executable).toBe(false);
    expect(template.parameters).toEqual({
      image, sourceSha: null, verificationReceiptSha256: null, expectedCurrentImage: null,
      expectedDeploymentUid: null, expectedGeneration: null, execute: false,
      executionIntentObject: { runbookId: 'RB-MCP-REDIS-ROLLOUT-001', requestedAction: 'ROLLOUT_MCP_REDIS_IMAGE',
        movesMoney: false, setsCustomerVisible: true },
    });
  });

  it.each(['korenetsacr.azurecr.io/mcp/redis:latest',
    'korenetsacr.azurecr.io/mcp/graph@sha256:' + 'a'.repeat(64)])('rejects an invalid image %s', value => {
    expect(() => createRedisRolloutTemplate(value)).toThrow('immutable Redis MCP digest');
  });
});
