import { decodeVaultResponse } from './response';

const operationsPath = '/api/v1/vault/operations';
const listPath = '/api/v1/vault-manager/list';
const detailPath = '/api/v1/vault-manager/offline-vault';
const dashboardPath = '/api/v1/vault-manager/dashboard';
const balancePath = '/api/v1/vaults/offline-vault/balance';

describe('decodeVaultResponse edge contracts', () => {
  it('rejects missing and malformed operation counts without coercion', () => {
    for (const total of [undefined, null, false, true, '0', -1, 0.5, [], {}]) {
      expect(() => decodeVaultResponse(
        operationsPath, 200, JSON.stringify({ total, operations: [] }),
      )).toThrow('invalid response shape');
    }
  });

  it('rejects missing and malformed vault-list counts without coercion', () => {
    for (const total of [undefined, null, false, true, '0', -1, 0.5, [], {}]) {
      expect(() => decodeVaultResponse(
        listPath, 200, JSON.stringify({ total, vaults: [] }),
      )).toThrow('invalid response shape');
    }
  });

  it('rejects missing or non-array collections and swapped collection keys', () => {
    for (const collection of [undefined, null, false, 0, '', {}]) {
      expect(() => decodeVaultResponse(
        operationsPath, 200, JSON.stringify({ total: 0, operations: collection }),
      )).toThrow('invalid response shape');
      expect(() => decodeVaultResponse(
        listPath, 200, JSON.stringify({ total: 0, vaults: collection }),
      )).toThrow('invalid response shape');
    }
    expect(() => decodeVaultResponse(operationsPath, 200, '{"total":0,"vaults":[]}'))
      .toThrow('invalid response shape');
    expect(() => decodeVaultResponse(listPath, 200, '{"total":0,"operations":[]}'))
      .toThrow('invalid response shape');
  });

  it('rejects non-object detail and dashboard envelopes including arrays', () => {
    for (const path of [detailPath, dashboardPath]) {
      for (const body of [null, false, 0, 'detail', [], [{}]]) {
        expect(() => decodeVaultResponse(path, 200, JSON.stringify(body)))
          .toThrow('invalid response shape');
      }
    }
  });

  it('preserves opaque detail and dashboard objects without inventing required fields', () => {
    for (const path of [detailPath, dashboardPath]) {
      for (const body of [{}, { extension: 'unchanged' }, { success: true }]) {
        expect(decodeVaultResponse(path, 200, JSON.stringify(body))).toStrictEqual(body);
      }
    }
  });

  it('rejects explicit failure or malformed success flags on every current endpoint', () => {
    const envelopes: Array<[string, Record<string, unknown>]> = [
      [operationsPath, { total: 0, operations: [] }],
      [listPath, { total: 0, vaults: [] }],
      [detailPath, {}],
      [dashboardPath, {}],
      [balancePath, { vaultId: 'offline-vault', balance: 0 }],
    ];
    for (const [path, envelope] of envelopes) {
      for (const success of [false, null, 0, 1, 'false', 'true', {}, []]) {
        expect(() => decodeVaultResponse(path, 200, JSON.stringify({ ...envelope, success })))
          .toThrow('invalid response shape');
      }
    }
  });

  it('accepts zero totals and empty collections with absent or true success flags', () => {
    for (const success of [undefined, true]) {
      const operations = { total: 0, operations: [], ...(success === true ? { success } : {}) };
      const vaults = { total: 0, vaults: [], ...(success === true ? { success } : {}) };
      expect(decodeVaultResponse(operationsPath, 200, JSON.stringify(operations)))
        .toStrictEqual(operations);
      expect(decodeVaultResponse(listPath, 200, JSON.stringify(vaults)))
        .toStrictEqual(vaults);
    }
  });

  it('preserves positive totals on empty pages instead of replacing them with page length', () => {
    const operations = { total: 12, operations: [] };
    const vaults = { total: 12, vaults: [] };
    expect(decodeVaultResponse(operationsPath, 200, JSON.stringify(operations)))
      .toStrictEqual(operations);
    expect(decodeVaultResponse(listPath, 200, JSON.stringify(vaults)))
      .toStrictEqual(vaults);
  });

  it('preserves a zero fabric balance without adding bank-backing claims or accepting missing evidence', () => {
    const body = { success: true, vaultId: 'offline-vault', balance: 0, source: 'fabric-vault' };
    expect(decodeVaultResponse(balancePath, 200, JSON.stringify(body))).toStrictEqual(body);
    for (const invalid of [
      { vaultId: 'offline-vault', balance: 0 },
      { success: true, vaultId: 'offline-vault' },
      { success: true, vaultId: 'offline-vault', balance: null },
      { success: true, balance: 0 },
      { success: true, vaultId: 0, balance: 0 },
    ]) {
      expect(() => decodeVaultResponse(balancePath, 200, JSON.stringify(invalid)))
        .toThrow('invalid response shape');
    }
  });

  it('leaves input unchanged and returns independent nested objects on repeated parses', () => {
    const extension = Object.freeze({ values: Object.freeze(['unchanged']) });
    const body = Object.freeze({ extension });
    const text = JSON.stringify(body);
    const first = decodeVaultResponse(detailPath, 200, text) as typeof body;
    const second = decodeVaultResponse(detailPath, 200, text) as typeof body;

    expect(first).toStrictEqual(body);
    expect(second).toStrictEqual(body);
    expect(first).not.toBe(second);
    expect(first.extension).not.toBe(second.extension);
    expect(first.extension.values).not.toBe(second.extension.values);
    expect(first.extension).not.toBe(body.extension);
    expect(Reflect.set(first.extension.values, '0', 'changed')).toBe(true);
    expect(second.extension.values).toStrictEqual(['unchanged']);
    expect(body.extension.values).toStrictEqual(['unchanged']);
    expect(JSON.stringify(body)).toBe(text);
    expect(decodeVaultResponse(detailPath, 200, text)).toStrictEqual(body);
  });
});