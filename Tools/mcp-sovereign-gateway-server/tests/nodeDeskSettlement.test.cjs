const { test } = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const os = require('node:os');
const path = require('node:path');
const {
  appendNodeDeskAudit,
  normalizeAmount,
  postingIdFor,
  redactAccountsDeep,
  validateFinancialCrossing,
} = require('../dist/nodeDeskSettlement.js');

function fixture(t) {
  const dir = fs.mkdtempSync(path.join(os.tmpdir(), 'nodedesk-settlement-test-'));
  t.after(() => fs.rmSync(dir, { recursive: true, force: true }));
  return dir;
}

test('normalizeAmount preserves exact decimal minor units', () => {
  assert.deepEqual(normalizeAmount('7,777,777.77'), { amount: '7777777.77', minorUnits: '777777777' });
  assert.deepEqual(normalizeAmount(45000), { amount: '45000.00', minorUnits: '4500000' });
  assert.throws(() => normalizeAmount('0.00'), /greater than zero/);
  assert.throws(() => normalizeAmount('1.001'), /at most two/);
});

test('financial crossing accepts balanced explicit legs', () => {
  const result = validateFinancialCrossing({
    amount: '7777777.77',
    currency: 'zar',
    legs: [
      { legId: 'LEG-1', type: 'DEBIT', bankNodeId: 'capitec', accountId: 'SOV-CABLZAJJ-1560706447', amount: '7777777.77' },
      { legId: 'LEG-2', type: 'CREDIT', bankNodeId: 'capitec', accountId: 'KORE-COLLECTIVE-1053597150', amount: '7777777.77' },
    ],
  }, 'capitec', 'capitec');
  assert.equal(result.financial, true);
  assert.equal(result.currency, 'ZAR');
  assert.equal(result.legs.length, 2);
  assert.equal(result.amount, '7777777.77');
});

test('financial crossing rejects unbalanced legs fail-closed', () => {
  assert.throws(() => validateFinancialCrossing({
    amount: '100.00',
    currency: 'ZAR',
    legs: [
      { type: 'DEBIT', bankNodeId: 'a', accountId: 'x', amount: '100.00' },
      { type: 'CREDIT', bankNodeId: 'b', accountId: 'y', amount: '99.99' },
    ],
  }, 'a', 'b'), /must each equal/);
});

test('non-financial crossing input remains non-financial', () => {
  assert.deepEqual(validateFinancialCrossing({ purpose: 'desk metadata only' }, 'a', 'b'), { financial: false });
});

test('account redaction is deep and deterministic', () => {
  const redacted = redactAccountsDeep({
    treasuryAccount: '1560706447',
    beneficiary: { accountNumber: '1053597150' },
    legs: [{ accountId: 'SOV-CABLZAJJ-1560706447' }],
  });
  assert.equal(redacted.treasuryAccount, '******6447');
  assert.equal(redacted.beneficiary.accountNumber, '******7150');
  assert.equal(redacted.legs[0].accountId, '*******************6447');
});

test('postingIdFor is deterministic and audit entries are hash chained', t => {
  const dir = fixture(t);
  assert.equal(postingIdFor('same-scope'), postingIdFor('same-scope'));
  assert.notEqual(postingIdFor('same-scope'), postingIdFor('other-scope'));
  const first = appendNodeDeskAudit(dir, { eventType: 'first', correlationId: 'c1', causationId: 'c1' });
  const second = appendNodeDeskAudit(dir, { eventType: 'second', correlationId: 'c2', causationId: 'c2' });
  assert.equal(first.sequence, 0);
  assert.equal(second.sequence, 1);
  assert.equal(first.previousHash, 'GENESIS');
  assert.notEqual(second.previousHash, 'GENESIS');
  const lines = fs.readFileSync(path.join(dir, 'node-desk-audit.jsonl'), 'utf8').trim().split(/\r?\n/);
  assert.equal(lines.length, 2);
});

test('audit publication lock cannot silently fork the hash chain', t => {
  const dir = fixture(t);
  fs.mkdirSync(path.join(dir, 'node-desk-audit.lock'));
  assert.throws(
    () => appendNodeDeskAudit(dir, { eventType: 'contested', correlationId: 'c3', causationId: 'c3' }),
    /audit publication locked; reconciliation required/
  );
  assert.equal(fs.existsSync(path.join(dir, 'node-desk-audit.jsonl')), false);
});
