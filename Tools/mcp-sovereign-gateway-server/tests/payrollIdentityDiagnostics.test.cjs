const test = require('node:test');
const assert = require('node:assert/strict');
const { payrollRosterSummary } = require('../dist/payroll.js');

test('counts shared addresses across pages without returning identity data', async () => {
  const rows = Array.from({ length: 330 }, (_, i) => ({
    employee_id: 'person-' + i, currency: 'ZAR', email: 'address' + i + '@example.invalid',
    kore_id: null, bank_name: 'Example', account_number: 'sensitive',
  }));
  rows[100].email = ' Address0@example.invalid ';
  rows[200].email = rows[0].email;
  rows[300].email = rows[1].email;
  rows[329].email = rows[2].email;
  let page = 0;
  const result = await payrollRosterSummary(async path => {
    assert.ok(path.endsWith('page=' + (++page)));
    return { total: rows.length, employees: rows.slice((page - 1) * 100, page * 100) };
  });
  assert.equal(page, 4);
  assert.equal(result.missingKoreId, 330);
  assert.deepEqual(result.identityDiagnostics, {
    scope: 'ACTIVE_EXPORT_ONLY', omittedKoreIdField: 0, invalidKoreIdType: 0,
    missingOrOmittedEmail: 0, sharedEmailGroups: 3, sharedEmailRows: 7,
    allocationMatch: 'NOT_VERIFIED',
  });
  assert.doesNotMatch(JSON.stringify(result), /example\.invalid|person-|sensitive/);
});

test('omitted, blank and malformed IDs are not treated as linked', async () => {
  const result = await payrollRosterSummary(async () => ({
    total: 4, employees: [
      { employee_id: '1', koreId: 'wrong-key' },
      { employee_id: '2', kore_id: ' ' },
      { employee_id: '3', kore_id: {} },
      { employee_id: '4', kore_id: 'private-id' },
    ],
  }));
  assert.equal(result.missingKoreId, 3);
  assert.equal(result.identityDiagnostics.omittedKoreIdField, 1);
  assert.equal(result.identityDiagnostics.invalidKoreIdType, 1);
  assert.equal(result.identityDiagnostics.missingOrOmittedEmail, 4);
  assert.equal(result.identityDiagnostics.sharedEmailGroups, 0);
  assert.doesNotMatch(JSON.stringify(result), /private-id|wrong-key/);
});
