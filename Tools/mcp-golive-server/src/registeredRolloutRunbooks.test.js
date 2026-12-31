const { REGISTERED_ROLLOUT_RUNBOOKS, createRedisRolloutTemplate, buildRegisteredRolloutProposal } = require('../dist/registeredRolloutRunbooks');

describe('registered API rollout proposals', () => {
  const input = {
    service: 'korenet-api', namespace: 'default',
    image: 'korenetsacr.azurecr.io/korenet-api@sha256:' + 'a'.repeat(64),
    rollbackImage: 'korenetsacr.azurecr.io/korenet-api@sha256:' + 'b'.repeat(64),
    sourceCommit: 'c'.repeat(40),
  };

  it.each([
    ['default', 'RB-KORENET-API-ROLLOUT-001', 'ROLLOUT_KORENET_API'],
    ['korenet', 'RB-KORENET-NS-API-ROLLOUT-001', 'ROLLOUT_KORENET_NS_API'],
  ])('uses the existing fixed-target dispatcher for %s', (namespace, runbookId, requestedAction) => {
    const proposal = buildRegisteredRolloutProposal({ ...input, namespace });
    expect(proposal.runbookId).toBe(runbookId);
    expect(proposal.confirmationPhrase).toBe('CONFIRM RUNBOOK EXECUTION: ' + runbookId);
    expect(proposal.proposalOnly).toBe(true);
    expect(proposal.parameters).toEqual({
      image: input.image, rollbackImage: input.rollbackImage, sourceCommit: input.sourceCommit,
      rollbackOnFailure: true, execute: false,
      executionIntentObject: { runbookId, requestedAction, verificationOnly: false, movesMoney: false },
    });
  });

  it('requires an explicit execute flag for a mutation proposal', () => {
    expect(buildRegisteredRolloutProposal({ ...input, execute: true }).parameters.execute).toBe(true);
  });

  it.each(['signing-portal', 'unknown-service', 'KORENET-API'])('does not invent a runbook for %s', service => {
    expect(() => buildRegisteredRolloutProposal({ ...input, service })).toThrow('No registered fixed-target rollout');
  });

  it('does not map an unapproved namespace', () => {
    expect(() => buildRegisteredRolloutProposal({ ...input, namespace: 'other' })).toThrow('No registered fixed-target rollout');
  });

  it.each([
    { sourceCommit: undefined }, { sourceCommit: 'main' }, { rollbackImage: undefined },
    { image: 'korenetsacr.azurecr.io/korenet-api:latest' },
    { rollbackImage: 'korenetsacr.azurecr.io/signing-portal@sha256:' + 'b'.repeat(64) },
    { healthTimeoutSeconds: 180 }, { execute: 'true' },
  ])('rejects incomplete or incompatible parameters: %j', overrides => {
    expect(() => buildRegisteredRolloutProposal({ ...input, ...overrides })).toThrow();
  });

  it('preserves the fixed dispatcher timeout without inventing an override', () => {
    expect(buildRegisteredRolloutProposal({ ...input, healthTimeoutSeconds: 600 }).parameters)
      .not.toHaveProperty('healthTimeoutSeconds');
  });
});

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
