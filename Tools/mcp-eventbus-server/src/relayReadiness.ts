import { createRemoteJWKSet, jwtVerify } from 'jose';

export const INFRASTRUCTURE_ERROR_TOPIC = 'korenet-infrastructure-errors';

export type RelayFailureKind = 'authentication' | 'configuration' | 'infrastructure';

export interface RelayReadinessDependencies {
  configured: boolean;
  verifyToken: (token: string) => Promise<void>;
  probeTopic: (correlationId: string) => Promise<void>;
  recordFailure: (kind: RelayFailureKind, correlationId: string, error: unknown) => void;
}

export interface RelayReadinessResult {
  status: 200 | 401 | 503;
  body: {
    ready: boolean;
    topic: typeof INFRASTRUCTURE_ERROR_TOPIC;
    correlationId: string;
    reason?: string;
  };
}

function bearerToken(authorization: string | undefined): string | undefined {
  const match = /^Bearer ([^\s]+)$/.exec(authorization ?? '');
  return match?.[1];
}

export function createEntraTokenVerifier(
  tenantId: string,
  audience: string
): (token: string) => Promise<void> {
  if (!/^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i.test(tenantId)) {
    throw new Error('AZURE_TENANT_ID must be a UUID');
  }
  if (!audience.trim()) {
    throw new Error('ENTRA_JWT_AUDIENCE is required');
  }

  const jwks = createRemoteJWKSet(
    new URL(`https://login.microsoftonline.com/${tenantId}/discovery/v2.0/keys`)
  );
  const issuers = [
    `https://login.microsoftonline.com/${tenantId}/v2.0`,
    `https://sts.windows.net/${tenantId}/`,
  ];

  return async (token: string): Promise<void> => {
    const { payload } = await jwtVerify(token, jwks, {
      algorithms: ['RS256'],
      audience,
      issuer: issuers,
    });
    if (payload['tid'] !== tenantId) {
      throw new Error('Token tenant mismatch');
    }
  };
}

export async function evaluateRelayReadiness(
  authorization: string | undefined,
  correlationId: string,
  dependencies: RelayReadinessDependencies
): Promise<RelayReadinessResult> {
  const baseBody = {
    topic: INFRASTRUCTURE_ERROR_TOPIC,
    correlationId,
  } as const;

  if (!dependencies.configured) {
    const error = new Error('Relay authentication is not configured');
    dependencies.recordFailure('configuration', correlationId, error);
    return {
      status: 503,
      body: { ready: false, ...baseBody, reason: 'relay-not-configured' },
    };
  }

  const token = bearerToken(authorization);
  if (!token) {
    const error = new Error('Bearer token is required');
    dependencies.recordFailure('authentication', correlationId, error);
    return {
      status: 401,
      body: { ready: false, ...baseBody, reason: 'unauthorized' },
    };
  }

  try {
    await dependencies.verifyToken(token);
  } catch (error: unknown) {
    dependencies.recordFailure('authentication', correlationId, error);
    return {
      status: 401,
      body: { ready: false, ...baseBody, reason: 'unauthorized' },
    };
  }

  try {
    await dependencies.probeTopic(correlationId);
  } catch (error: unknown) {
    dependencies.recordFailure('infrastructure', correlationId, error);
    return {
      status: 503,
      body: { ready: false, ...baseBody, reason: 'topic-unavailable' },
    };
  }

  return { status: 200, body: { ready: true, ...baseBody } };
}