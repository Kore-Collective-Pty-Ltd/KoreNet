import { AsyncLocalStorage } from 'node:async_hooks';

interface AuthorizationContext {
  authorization?: string;
}

const authorizationStorage = new AsyncLocalStorage<AuthorizationContext>();

export function runWithRequestAuthorization<T>(authorization: string | undefined, operation: () => T): T {
  return authorizationStorage.run({ authorization }, operation);
}

export function currentRequestAuthorization(): string | undefined {
  return authorizationStorage.getStore()?.authorization;
}

export function authorizationFromMcpRequestInfo(extra: unknown): string | undefined {
  if (extra === null || typeof extra !== 'object') return undefined;
  const requestInfo = (extra as { requestInfo?: unknown }).requestInfo;
  if (requestInfo === null || typeof requestInfo !== 'object') return undefined;
  const headers = (requestInfo as { headers?: unknown }).headers;
  if (headers === null || typeof headers !== 'object') return undefined;
  const value = (headers as Record<string, unknown>)['authorization'] ?? (headers as Record<string, unknown>)['Authorization'];
  return typeof value === 'string' && value.length > 0 ? value : undefined;
}

export function requestAuthorization(extra: unknown): string | undefined {
  return authorizationFromMcpRequestInfo(extra) ?? currentRequestAuthorization();
}
