import { readFileSync } from 'node:fs';
import { resolve } from 'node:path';
import { decodeVaultResponse } from './response';

const path = '/api/v1/vaults';
const page = { totalCount: 120, page: 2, pageSize: 100, vaults: [{ vaultId: 'offline-fixture' }] };

test('default list path matches the API controller rather than the removed compatibility route', () => {
  const index = readFileSync(resolve(__dirname, 'index.ts'), 'utf8');
  const controller = readFileSync(
    resolve(__dirname, '../../../KoreNet.API/Controllers/VaultListController.cs'), 'utf8',
  );
  expect(index).toContain("process.env['KOREVAULTS_LIST_PATH'] ?? '/api/v1/vaults'");
  expect(controller).toContain('[Route("api/v1/vaults")]');
  expect(controller).toContain('TotalCount = totalCount');
});

test.each([path, `${path}?owner=CSRB&page=2&pageSize=100`])('preserves paginated response for %s', route => {
  expect(decodeVaultResponse(route, 200, JSON.stringify(page))).toEqual(page);
});

test('preserves empty pages with a positive total without asserting there are zero reserves', () => {
  const body = { ...page, vaults: [] };
  expect(decodeVaultResponse(path, 200, JSON.stringify(body))).toEqual(body);
});

test('preserves explicitly empty listings with totalCount zero', () => {
  const body = { totalCount: 0, page: 1, pageSize: 100, vaults: [] };
  expect(decodeVaultResponse(path, 200, JSON.stringify(body))).toEqual(body);
});

test.each([
  {}, [], { total: 0, vaults: [] }, { ...page, totalCount: -1 },
  { ...page, totalCount: '120' }, { ...page, totalCount: 1.5 },
  { ...page, totalCount: Number.MAX_SAFE_INTEGER + 1 },
  { ...page, page: 0 }, { ...page, page: '2' }, { ...page, page: 1.5 },
  { ...page, pageSize: 0 }, { ...page, pageSize: 1001 }, { ...page, pageSize: '100' },
  { ...page, vaults: {} }, { ...page, vaults: null },
  { ...page, pageSize: 1, vaults: [{}, {}] },
  { ...page, totalCount: 0 }, { ...page, success: false },
])('rejects malformed or contradictory canonical list envelope %j', body => {
  expect(() => decodeVaultResponse(path, 200, JSON.stringify(body))).toThrow('invalid response shape');
});

test.each([401, 403, 404, 500])('surfaces HTTP %i without legacy fallback', status => {
  expect(() => decodeVaultResponse(path, status, '{"totalCount":0,"page":1,"pageSize":100,"vaults":[]}'))
    .toThrow(`HTTP ${status}`);
});

test('retains explicit legacy override compatibility', () => {
  expect(decodeVaultResponse('/api/v1/vault-manager/list', 200, '{"total":0,"vaults":[]}'))
    .toEqual({ total: 0, vaults: [] });
});
