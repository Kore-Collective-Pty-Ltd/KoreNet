import { decodeVaultResponse } from './response';
import { createToolFailureResult } from './toolFailureResult';

const balancePath = '/api/v1/vaults/offline-vault/balance';
const operationsPath = '/api/v1/vault/operations';

describe('decodeVaultResponse', () => {
  it.each([balancePath, operationsPath])('rejects bad HTTP 200 bodies for %s', (path) => {
    for (const body of ['', ' \r\n\t', '{"private":"sensitive-marker",',
      '<html>sensitive-marker</html>', 'null', 'true', '42', '"sensitive-marker"']) {
      expect(() => decodeVaultResponse(path, 200, body)).toThrow();
      try {
        decodeVaultResponse(path, 200, body);
      } catch (error) {
        const result = createToolFailureResult('offline-read', 'offline-correlation', {}, error);
        expect(result.isError).toBe(true);
        expect(JSON.stringify(result)).not.toContain('sensitive-marker');
        expect(JSON.parse(result.content[0].text).correlationId).toBe('offline-correlation');
      }
    }
  });

  it.each([{}, [], { success: false, vaultId: 'offline-vault', balance: 0 },
    { success: true, vaultId: 'offline-vault' },
    { success: true, vaultId: 'offline-vault', balance: null }])('rejects invalid balance shape %j', (body) => {
    expect(() => decodeVaultResponse(balancePath, 200, JSON.stringify(body))).toThrow('invalid response shape');
  });

  it.each([{}, [], { total: 0 }, { total: '0', operations: [] },
    { total: -1, operations: [] }, { total: 0, operations: {} }])('rejects invalid operations shape %j', (body) => {
    expect(() => decodeVaultResponse(operationsPath, 200, JSON.stringify(body))).toThrow('invalid response shape');
  });

  it('preserves valid balance payloads including zero and additional fields', () => {
    const body = { success: true, vaultId: 'offline-vault', balance: 0, source: 'fabric-vault' };
    expect(decodeVaultResponse(balancePath, 200, JSON.stringify(body))).toEqual(body);
  });

  it.each([
    [balancePath, { vaultId: 'offline-vault', balance: 0 }],
    [operationsPath, { total: 0, operations: [] }],
    ['/api/v1/vault-manager/list', { total: 0, vaults: [] }],
    ['/api/v1/vault-manager/offline-vault', { extension: 'unchanged' }],
    ['/api/v1/vault-manager/dashboard', { extension: 'unchanged' }],
    ['/custom', { extension: 'unchanged' }],
  ])('rejects failed or malformed success envelopes for %s', (path, payload) => {
    for (const success of [false, null, 0, 1, 'false', 'true', {}, []]) {
      const body = { ...payload, success, error: 'sensitive-marker' };
      expect(() => decodeVaultResponse(path, 200, JSON.stringify(body)))
        .toThrow('invalid response shape');
      try {
        decodeVaultResponse(path, 200, JSON.stringify(body));
      } catch (error) {
        const result = createToolFailureResult('offline-read', 'offline-correlation', {}, error);
        expect(result.isError).toBe(true);
        expect(JSON.stringify(result)).not.toContain('sensitive-marker');
        expect(JSON.parse(result.content[0].text).correlationId).toBe('offline-correlation');
      }
    }
    const body = { ...payload, success: true };
    expect(decodeVaultResponse(path, 200, JSON.stringify(body))).toEqual(body);
  });

  it('accepts empty collections without equating total with the limited page size', () => {
    expect(decodeVaultResponse(operationsPath, 200, '{"total":12,"operations":[]}'))
      .toEqual({ total: 12, operations: [] });
    expect(decodeVaultResponse('/api/v1/vault-manager/list', 200, '{"total":0,"vaults":[]}'))
      .toEqual({ total: 0, vaults: [] });
  });

  it('does not infer field schemas for detail, dashboard, or overridden routes', () => {
    for (const path of ['/api/v1/vault-manager/offline-vault', '/api/v1/vault-manager/dashboard', '/custom']) {
      expect(decodeVaultResponse(path, 200, '{"extension":"unchanged"}'))
        .toEqual({ extension: 'unchanged' });
    }
    expect(decodeVaultResponse('/custom', 200, '[]')).toEqual([]);
  });

  it('omits raw response contents and parser causes from HTTP failures', () => {
    expect(() => decodeVaultResponse(balancePath, 502, '<html>sensitive-marker</html>'))
      .toThrow('KoreNet API response HTTP 502');
  });
});

describe('sanitized downstream authorization diagnostics', () => {
  it.each([
    [401, 'Bearer error="invalid_token", error_description="sensitive-marker"', 'INVALID_TOKEN'],
    [403, 'Bearer realm="sensitive-marker", error=insufficient_scope', 'INSUFFICIENT_SCOPE'],
    [401, 'Bearer error_description="error=invalid_token, sensitive-marker"', 'AUTHENTICATION_REJECTED'],
    [401, 'Bearer error="invalid_token", error="other"', 'AUTHENTICATION_REJECTED'],
    [403, 'Basic realm="sensitive-marker"', 'AUTHORIZATION_REJECTED'],
    [401, undefined, 'AUTHENTICATION_REJECTED'],
  ])('returns only allowlisted status and code (%s)', (status, challenge, code) => {
    try {
      decodeVaultResponse(operationsPath, status as number, 'sensitive-marker', challenge as string | undefined);
      throw new Error('Expected failure');
    } catch (error) {
      const result = createToolFailureResult('offline-read', 'offline-correlation', {}, error);
      expect(result.isError).toBe(true);
      expect(JSON.parse(result.content[0].text).error).toMatchObject({ statusCode: status, code });
      expect(JSON.stringify(result)).not.toContain('sensitive-marker');
    }
  });
});
