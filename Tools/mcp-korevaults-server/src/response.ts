export function decodeVaultResponse(path: string, status: number, text: string): unknown {
  if (status < 200 || status >= 300) {
    throw new Error(`KoreNet API response HTTP ${status}`);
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