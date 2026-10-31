import { createHash, createPublicKey } from 'node:crypto';
import { readFile } from 'node:fs/promises';
import { KeyClient, CryptographyClient, KnownSignatureAlgorithms } from '@azure/keyvault-keys';
import type { TokenCredential } from '@azure/core-auth';
import { createRemoteJWKSet, jwtVerify, type JWTVerifyGetKey } from 'jose';
import { z } from 'zod';
import {
  ApprovalSigningError, parseApprovalPolicy,
  type ApprovalPrincipal, type ApprovalSigningKey,
} from './approval-signer';

export interface ApprovalAuthConfig { tenantId: string; audience: string; scope: string; sourceChannel: string }

export function approvalAuthConfig(env: NodeJS.ProcessEnv): ApprovalAuthConfig {
  return {
    tenantId: z.string().uuid().parse(env['SIGNING_APPROVAL_TENANT_ID']),
    audience: z.string().min(1).parse(env['SIGNING_APPROVAL_AUDIENCE']),
    scope: z.string().min(1).regex(/^\S+$/).parse(env['SIGNING_APPROVAL_REQUIRED_SCOPE']),
    sourceChannel: z.string().min(1).parse(env['SIGNING_APPROVAL_SOURCE_CHANNEL']),
  };
}

export function approvalAuthenticator(config: ApprovalAuthConfig, resolver: JWTVerifyGetKey) {
  return async (authorization: string | undefined): Promise<ApprovalPrincipal> => {
    if (!authorization?.startsWith('Bearer ') || !authorization.slice(7).trim()) {
      throw new ApprovalSigningError('APPROVAL_CALLER_UNAUTHENTICATED');
    }
    try {
      const { payload } = await jwtVerify(authorization.slice(7), resolver, {
        algorithms: ['RS256'],
        issuer: `https://login.microsoftonline.com/${config.tenantId}/v2.0`,
        audience: config.audience,
        requiredClaims: ['exp', 'iat', 'iss', 'aud', 'tid', 'oid', 'scp', 'azp'],
      });
      if (payload.tid !== config.tenantId || typeof payload.oid !== 'string' ||
          !z.string().uuid().safeParse(payload.oid).success ||
          !z.string().uuid().safeParse(payload.azp).success ||
          typeof payload.scp !== 'string' || !payload.scp.split(' ').includes(config.scope) ||
          typeof payload.exp !== 'number' || payload.idtyp === 'app') {
        throw new Error('Invalid delegated scope or principal');
      }
      return { tenantId: config.tenantId, objectId: payload.oid, clientId: String(payload.azp),
        sourceChannel: config.sourceChannel, expiresAt: payload.exp * 1000 };
    } catch { throw new ApprovalSigningError('APPROVAL_CALLER_UNAUTHENTICATED'); }
  };
}

export function createRuntimeAuthenticator(env: NodeJS.ProcessEnv) {
  const config = approvalAuthConfig(env);
  return approvalAuthenticator(config, createRemoteJWKSet(
    new URL(`https://login.microsoftonline.com/${config.tenantId}/discovery/v2.0/keys`),
    { timeoutDuration: 10_000 },
  ));
}

export async function loadApprovalPolicy(env: NodeJS.ProcessEnv) {
  const registryPath = z.string().min(1).parse(env['SIGNING_APPROVAL_AUTHORITY_REGISTRY_FILE']);
  const bindingsPath = z.string().min(1).parse(env['SIGNING_APPROVAL_BINDINGS_FILE']);
  const [registry, bindings] = await Promise.all([readFile(registryPath, 'utf8'), readFile(bindingsPath, 'utf8')]);
  const expectedRegistrySha256 = z.string().regex(/^[a-f0-9]{64}$/).parse(env['KORENET_AUTHORITY_REGISTRY_SHA256']);
  const expectedBindingsSha256 = z.string().regex(/^[a-f0-9]{64}$/).parse(env['KORENET_APPROVAL_BINDINGS_SHA256']);
  const registrySha256 = createHash('sha256').update(registry, 'utf8').digest('hex');
  const bindingsSha256 = createHash('sha256').update(bindings, 'utf8').digest('hex');
  if (registrySha256 !== expectedRegistrySha256) throw new ApprovalSigningError('APPROVAL_REGISTRY_REVISION_MISMATCH');
  if (bindingsSha256 !== expectedBindingsSha256) throw new ApprovalSigningError('APPROVAL_BINDING_REVISION_MISMATCH');
  const revision = createHash('sha256').update(registry).update('\0').update(bindings).digest('hex');
  return { ...parseApprovalPolicy(JSON.parse(registry), JSON.parse(bindings), revision), registrySha256, bindingsSha256 };
}

export async function approvalCapability(env: NodeJS.ProcessEnv) {
  if (env['SIGNING_APPROVAL_ENABLED'] !== 'true') return { state: 'disabled' as const, configured: false };
  try {
    approvalAuthConfig(env);
    const policy = await loadApprovalPolicy(env);
    z.string().min(1).parse(env['SERVICE_BUS_NAMESPACE_FQDN']);
    z.string().min(1).parse(env['SIGN_EVENT_TOPIC']);
    const alertUrl = new URL(z.string().min(1).parse(env['SIGNING_APPROVAL_TEAMS_WEBHOOK_URL']));
    if (alertUrl.protocol !== 'https:' || alertUrl.username || alertUrl.password) throw new Error('Invalid alert URL');
    return { state: 'configured' as const, configured: true, authorityRegistrySha256: policy.registrySha256,
      approvalBindingsSha256: policy.bindingsSha256 };
  } catch {
    return { state: 'not-ready' as const, configured: false, reason: 'Approval auth, policy or audit configuration is missing or invalid' };
  }
}

export async function approvalKey(keyId: string, credential: TokenCredential): Promise<ApprovalSigningKey> {
  const url = new URL(keyId);
  const [, kind, name, version] = url.pathname.split('/');
  if (url.protocol !== 'https:' || !/^[a-z0-9-]+\.vault\.azure\.net$/.test(url.hostname) ||
      kind !== 'keys' || !name || !version || url.search || url.hash) {
    throw new ApprovalSigningError('APPROVAL_KEY_REFERENCE_INVALID');
  }
  const key = await new KeyClient(url.origin, credential).getKey(name, { version }).catch(error => {
    throw vaultFailure(error);
  });
  if (!key.key?.n || !key.key.e || !['RSA', 'RSA-HSM'].includes(key.key.kty ?? '') ||
      !key.key.keyOps?.includes('sign') || key.id !== keyId) {
    throw new ApprovalSigningError('APPROVAL_KEY_NOT_USABLE');
  }
  const publicKey = createPublicKey({
    key: { kty: 'RSA', n: Buffer.from(key.key.n).toString('base64url'), e: Buffer.from(key.key.e).toString('base64url') },
    format: 'jwk',
  });
  const client = new CryptographyClient(key, credential);
  return {
    publicKeyPem: publicKey.export({ type: 'spki', format: 'pem' }).toString(),
    enabled: key.properties.enabled === true,
    notBefore: key.properties.notBefore?.getTime(),
    expiresAt: key.properties.expiresOn?.getTime(),
    sign: async digest => {
      const result = await client.sign(KnownSignatureAlgorithms.RS256, digest).catch(error => {
        throw vaultFailure(error);
      });
      return Buffer.from(result.result);
    },
  };
}

function vaultFailure(error: unknown): ApprovalSigningError {
  const status = typeof error === 'object' && error !== null && 'statusCode' in error ? error.statusCode : undefined;
  if (status === 401 || status === 403) return new ApprovalSigningError('APPROVAL_KEY_ACCESS_DENIED');
  if (status === 404) return new ApprovalSigningError('APPROVAL_KEY_NOT_FOUND');
  return new ApprovalSigningError('APPROVAL_KEY_SERVICE_UNAVAILABLE');
}
