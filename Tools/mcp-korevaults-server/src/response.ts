// Preserve only the HTTP status and standard OAuth error code. Challenge
// descriptions, realms, parameters and response bodies can contain secrets.
function authenticationErrorCode(status: number, challenge?: string): string {
  const fallback = status === 401 ? 'AUTHENTICATION_REJECTED' : 'AUTHORIZATION_REJECTED';
  if (typeof challenge !== 'string' || !/^Bearer\s+/i.test(challenge)) return fallback;

  let remaining = challenge.replace(/^Bearer\s+/i, '').trim();
  let code: string | undefined;
  // Parse one Bearer challenge. Reject ambiguous or malformed parameters.
  const seen = new Set<string>();
  while (remaining) {
    const match = /^([!#$%&'*+.^_`|~0-9A-Za-z-]+)\s*=\s*(?:"((?:[^"\\]|\\.)*)"|([!#$%&'*+.^_`|~0-9A-Za-z-]+))\s*(,\s*|$)/.exec(remaining);
    if (!match) return fallback;
    const name = match[1].toLowerCase();
    if (seen.has(name)) return fallback;
    seen.add(name);
    if (name === 'error') code = match[2] ?? match[3];
    remaining = remaining.slice(match[0].length);
    if (match[4] && !remaining) return fallback;
  }

  if (status === 401 && code === 'invalid_token') return 'INVALID_TOKEN';
  if (status === 403 && code === 'insufficient_scope') return 'INSUFFICIENT_SCOPE';
  return fallback;
}

export function decodeVaultResponse(path: string, status: number, text: string, challenge?: string): unknown {
  if (status < 200 || status >= 300) {
    const error = new Error(`KoreNet API response HTTP ${status}`);
    if (status === 401 || status === 403) {
      throw Object.assign(error, {
        statusCode: status,
        code: authenticationErrorCode(status, challenge),
      });
    }
    throw error;
  }
  if (!text.trim()) throw new Error('KoreNet API returned an empty JSON response');

  let body: unknown;
  try {
    body = JSON.parse(text);
  } catch {
    throw new Error('KoreNet API returned invalid JSON');
  }
  if (body === null || typeof body !== 'object') {
    throw new Error('KoreNet API returned an invalid response shape');
  }

  const record = body as Record<string, unknown>;
  if (Object.prototype.hasOwnProperty.call(record, 'success') && record.success !== true) {
    throw new Error('KoreNet API returned an invalid response shape');
  }
  let valid = true;
  if (path === '/api/v1/vault/operations' || path === '/api/v1/vault-manager/list') {
    const collection = path === '/api/v1/vault/operations' ? 'operations' : 'vaults';
    valid = !Array.isArray(body) && Number.isInteger(record.total)
      && typeof record.total === 'number' && record.total >= 0
      && Array.isArray(record[collection]);
  } else if (/^\/api\/v1\/vaults\/[^/?]+\/balance$/.test(path)) {
    valid = !Array.isArray(body) && record.success === true
      && typeof record.vaultId === 'string'
      && Object.prototype.hasOwnProperty.call(record, 'balance') && record.balance != null;
  } else if (/^\/api\/v1\/vault-manager\/[^/?]+$/.test(path)) {
    valid = !Array.isArray(body);
  }
  if (!valid) throw new Error('KoreNet API returned an invalid response shape');
  return body;
}
