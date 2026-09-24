import test from 'node:test';
import assert from 'node:assert/strict';
import { validationOptions } from '../scripts/validate-omega.mjs';

test('validation defaults stay bounded and support twenty passes with forty test workers', () => {
  assert.deepEqual(validationOptions([]), { repeat: 10, parallel: 1 });
  assert.deepEqual(validationOptions(['--repeat', '20', '--parallel', '40']), { repeat: 20, parallel: 40 });
  assert.deepEqual(validationOptions(['--parallel', '2', '--repeat', '1']), { repeat: 1, parallel: 2 });
});

test('validation rejects unbounded, ambiguous and malformed workloads before any work', () => {
  for (const args of [['--repeat', '21'], ['--parallel', '41'], ['--repeat', '0'], ['--parallel', '-1'],
    ['--parallel', 'Infinity'], ['--repeat', '2.5'], ['--repeat'], ['--unknown', '2'],
    ['--repeat', '2', '--repeat', '3'], ['--parallel', '01']]) {
    assert.throws(() => validationOptions(args));
  }
});