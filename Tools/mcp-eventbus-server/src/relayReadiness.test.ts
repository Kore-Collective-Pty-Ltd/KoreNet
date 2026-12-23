import {
  authorizeRelayIngest,
  createEntraTokenVerifier,
  evaluateRelayReadiness,
  INFRASTRUCTURE_ERROR_TOPIC,
  type RelayIngestDependencies,
  type RelayReadinessDependencies,
} from './relayReadiness';

describe('createEntraTokenVerifier', () => {
  it('rejects a malformed tenant ID', () => {
    expect(() => createEntraTokenVerifier('not-a-tenant', 'api://korenet-fleet')).toThrow(
      'AZURE_TENANT_ID must be a UUID'
    );
  });

  it('rejects an empty audience', () => {
    expect(() =>
      createEntraTokenVerifier('11111111-1111-4111-8111-111111111111', ' ')
    ).toThrow('ENTRA_JWT_AUDIENCE is required');
  });
});

function dependencies(
  overrides: Partial<RelayReadinessDependencies> = {}
): RelayReadinessDependencies {
  return {
    configured: true,
    verifyToken: jest.fn().mockResolvedValue(undefined),
    probeTopic: jest.fn().mockResolvedValue(undefined),
    recordFailure: jest.fn(),
    ...overrides,
  };
}

describe('evaluateRelayReadiness', () => {
  const correlationId = '2b61b333-4536-4ef3-a1c7-10cfc31e20ef';

  it('fails closed when Entra authentication is not configured', async () => {
    const deps = dependencies({ configured: false });

    const result = await evaluateRelayReadiness(undefined, correlationId, deps);

    expect(result.status).toBe(503);
    expect(result.body).toEqual({
      ready: false,
      topic: INFRASTRUCTURE_ERROR_TOPIC,
      correlationId,
      reason: 'relay-not-configured',
    });
    expect(deps.probeTopic).not.toHaveBeenCalled();
  });

  it('rejects requests without a bearer token', async () => {
    const deps = dependencies();

    const result = await evaluateRelayReadiness(undefined, correlationId, deps);

    expect(result.status).toBe(401);
    expect(deps.verifyToken).not.toHaveBeenCalled();
    expect(deps.probeTopic).not.toHaveBeenCalled();
  });

  it('rejects an invalid bearer token without probing Service Bus', async () => {
    const deps = dependencies({
      verifyToken: jest.fn().mockRejectedValue(new Error('invalid signature')),
    });

    const result = await evaluateRelayReadiness('Bearer invalid', correlationId, deps);

    expect(result.status).toBe(401);
    expect(deps.probeTopic).not.toHaveBeenCalled();
  });

  it('fails closed when the infrastructure error topic is unavailable', async () => {
    const deps = dependencies({
      probeTopic: jest.fn().mockRejectedValue(new Error('link unauthorized')),
    });

    const result = await evaluateRelayReadiness('Bearer token', correlationId, deps);

    expect(result.status).toBe(503);
    expect(result.body.reason).toBe('topic-unavailable');
    expect(deps.recordFailure).toHaveBeenCalledWith(
      'infrastructure',
      correlationId,
      expect.any(Error)
    );
  });

  it('reports readiness only after token and topic checks pass', async () => {
    const deps = dependencies();

    const result = await evaluateRelayReadiness('Bearer token', correlationId, deps);

    expect(deps.verifyToken).toHaveBeenCalledWith('token');
    expect(deps.probeTopic).toHaveBeenCalledWith(correlationId);
    expect(result).toEqual({
      status: 200,
      body: { ready: true, topic: INFRASTRUCTURE_ERROR_TOPIC, correlationId },
    });
  });
});

function ingestDependencies(
  overrides: Partial<RelayIngestDependencies> = {}
): RelayIngestDependencies {
  return {
    configured: true,
    verifyToken: jest.fn().mockResolvedValue({ azp: 'apim-client-id' }),
    allowedClientIds: [],
    recordFailure: jest.fn(),
    ...overrides,
  };
}

describe('authorizeRelayIngest', () => {
  const correlationId = '2b61b333-4536-4ef3-a1c7-10cfc31e20ef';

  it('fails closed when Entra authentication is not configured', async () => {
    const deps = ingestDependencies({ configured: false });

    const result = await authorizeRelayIngest('Bearer token', correlationId, deps);

    expect(result.status).toBe(503);
    expect(result.body).toEqual({
      accepted: false,
      topic: INFRASTRUCTURE_ERROR_TOPIC,
      correlationId,
      reason: 'relay-not-configured',
    });
    expect(deps.verifyToken).not.toHaveBeenCalled();
  });

  it('rejects requests without a bearer token', async () => {
    const deps = ingestDependencies();

    const result = await authorizeRelayIngest(undefined, correlationId, deps);

    expect(result.status).toBe(401);
    expect(deps.verifyToken).not.toHaveBeenCalled();
  });

  it('rejects an invalid bearer token', async () => {
    const deps = ingestDependencies({
      verifyToken: jest.fn().mockRejectedValue(new Error('invalid signature')),
    });

    const result = await authorizeRelayIngest('Bearer invalid', correlationId, deps);

    expect(result.status).toBe(401);
    expect(result.body.reason).toBe('unauthorized');
  });

  it('accepts a verified caller when no allowlist is configured', async () => {
    const deps = ingestDependencies();

    const result = await authorizeRelayIngest('Bearer token', correlationId, deps);

    expect(result.status).toBe(200);
    expect(result.body.accepted).toBe(true);
    expect(result.callerId).toBe('apim-client-id');
  });

  it('accepts an allowlisted caller id case-insensitively', async () => {
    const deps = ingestDependencies({
      allowedClientIds: ['APIM-CLIENT-ID'],
    });

    const result = await authorizeRelayIngest('Bearer token', correlationId, deps);

    expect(result.status).toBe(200);
    expect(result.callerId).toBe('apim-client-id');
  });

  it('rejects a verified caller that is not allowlisted', async () => {
    const deps = ingestDependencies({
      allowedClientIds: ['other-client-id'],
    });

    const result = await authorizeRelayIngest('Bearer token', correlationId, deps);

    expect(result.status).toBe(403);
    expect(result.body).toEqual({
      accepted: false,
      topic: INFRASTRUCTURE_ERROR_TOPIC,
      correlationId,
      reason: 'forbidden',
    });
  });

  it('rejects an allowlisted check when the token carries no caller claim', async () => {
    const deps = ingestDependencies({
      verifyToken: jest.fn().mockResolvedValue({ sub: 'no-appid' }),
      allowedClientIds: ['apim-client-id'],
    });

    const result = await authorizeRelayIngest('Bearer token', correlationId, deps);

    expect(result.status).toBe(403);
  });
});