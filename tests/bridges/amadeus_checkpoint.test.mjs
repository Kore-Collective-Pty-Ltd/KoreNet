import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { spawnSync } from 'node:child_process';
import { test } from 'node:test';

const module = new WebAssembly.Module(readFileSync(process.env.AMADEUS_CHECKPOINT_WASM));
const owner = Buffer.alloc(48, 7);
const stranger = Buffer.alloc(48, 9);
const genesis = '0x' + 'a'.repeat(64);
const correlation = 'b1860556-6b76-496f-9a62-fc9c51077af6';
const causation = '333eaaed-c1be-4613-9f27-b68e40775288';
const record = (height = '100', blockHash = 'b') =>
  ['7777', genesis, height, '0x' + blockHash.repeat(64), '0x' + 'c'.repeat(64),
    '0x' + 'd'.repeat(64), correlation, causation].join('|');

function harness() {
  let storage = new Map();
  let events = [];
  return {
    snapshot: () => [...storage],
    events: () => events.slice(),
    call(name, args = [], caller = owner, signer = owner, amount = '') {
      const memory = new WebAssembly.Memory({ initial: 2, maximum: 30 });
      const bytes = () => Buffer.from(memory.buffer);
      const put = (pointer, value) => {
        const data = Buffer.isBuffer(value) ? value : Buffer.from(value);
        bytes().writeInt32LE(data.length, pointer);
        data.copy(bytes(), pointer + 4);
        return pointer + 4 + data.length;
      };
      const text = (pointer, length) => bytes().subarray(pointer, pointer + length).toString();
      put(4000, owner);
      put(4100, caller);
      put(3100, signer);
      put(5100, amount);
      let pointer = 10000;
      const pointers = args.map(value => {
        const start = pointer;
        pointer = put(pointer, value);
        return start;
      });
      let output;
      const returned = new Error('EXIT_IMPORT_RETURN');
      const pending = new Map(storage);
      const logs = [];
      const instance = new WebAssembly.Instance(module, { env: {
        memory,
        abort(message) {
          const length = bytes().readUInt32LE(message - 4);
          throw new Error(bytes().subarray(message, message + length).toString('utf16le'));
        },
        import_kv_get(key, length) {
          const value = pending.get(text(key, length));
          if (value === undefined) bytes().writeInt32LE(-1, 10000);
          else put(10000, value);
          return 10000;
        },
        import_kv_put(key, keyLength, value, valueLength) {
          pending.set(text(key, keyLength), text(value, valueLength));
        },
        import_log(start, length) { logs.push(JSON.parse(text(start, length))); },
        import_return(start, length) { output = text(start, length); throw returned; },
      } });
      try { instance.exports[name](...pointers); }
      catch (error) { if (error !== returned) throw error; }
      storage = pending;
      events = events.concat(logs);
      return output;
    },
  };
}

test('WASM imports only the expected storage, log, return, abort and memory ABI', () => {
  const imports = WebAssembly.Module.imports(module).map(entry => entry.module + '.' + entry.name).sort();
  assert.deepEqual(imports, ['env.abort', 'env.import_kv_get', 'env.import_kv_put',
    'env.import_log', 'env.import_return', 'env.memory'].sort());
});

test('configure, submit, read and idempotent replay survive fresh WASM instances', () => {
  const host = harness();
  assert.equal(host.call('configure', ['7777', genesis]), 'CONFIGURED');
  assert.equal(host.call('submit', [record()]), 'RECORDED_ATTESTATION');
  assert.equal(host.call('get', ['100']), record());
  assert.equal(host.call('latest'), record());
  assert.equal(host.call('submit', [record()]), 'ALREADY_RECORDED_ATTESTATION');
  assert.equal(host.events().length, 1);
  assert.equal(host.events()[0].consensusVerified, false);
  assert.equal(host.events()[0].correlationId, correlation);
  assert.equal(host.call('submit', [record('101')]), 'RECORDED_ATTESTATION');
});

test('self-account authorization rejects foreign caller, signer and attached funds', () => {
  const host = harness();
  assert.throws(() => host.call('configure', ['7777', genesis], stranger), /unauthorized/);
  assert.throws(() => host.call('configure', ['7777', genesis], owner, stranger), /unauthorized/);
  assert.throws(() => host.call('configure', ['7777', genesis], owner, owner, '1'), /attached_value/);
  assert.deepEqual(host.snapshot(), []);
  host.call('configure', ['7777', genesis]);
  assert.throws(() => host.call('submit', [record()], stranger), /unauthorized/);
});

test('unconfigured and different genesis records cannot be accepted', () => {
  const host = harness();
  assert.throws(() => host.call('submit', [record()]), /identity_mismatch/);
  host.call('configure', ['7777', genesis]);
  assert.throws(() => host.call('configure', ['7778', genesis]), /identity_immutable/);
  assert.throws(() => host.call('submit', [record().replace(genesis, '0x' + 'e'.repeat(64))]), /identity_mismatch/);
});

test('conflicts and backward heights leave storage and events unchanged', () => {
  const host = harness();
  host.call('configure', ['7777', genesis]);
  host.call('submit', [record()]);
  const before = host.snapshot();
  assert.throws(() => host.call('submit', [record('100', 'e')]), /checkpoint_conflict/);
  assert.throws(() => host.call('submit', [record('99')]), /height_regression/);
  assert.deepEqual(host.snapshot(), before);
  assert.equal(host.events().length, 1);
});

for (const height of ['0', '-1', '01', '1.0', '18446744073709551616']) {
  test(`rejects invalid height ${height}`, () => {
    const host = harness();
    host.call('configure', ['7777', genesis]);
    assert.throws(() => host.call('submit', [record(height)]), /invalid_decimal|integer_overflow/);
  });
}

test('large heights use exact integer strings', () => {
  const host = harness();
  host.call('configure', ['7777', genesis]);
  host.call('submit', [record('9007199254740992')]);
  host.call('submit', [record('9007199254740993')]);
  assert.equal(host.call('latest'), record('9007199254740993'));
});

test('rejects malformed, oversized and metadata-injected records', () => {
  const host = harness();
  host.call('configure', ['7777', genesis]);
  for (const invalid of [record() + '|extra', 'x'.repeat(513), record().replace(correlation, 'bad'),
    record().replace('0x' + 'b'.repeat(64), '0x123')]) {
    assert.throws(() => host.call('submit', [invalid]));
  }
  assert.equal(host.call('latest'), '');
});

test('Python evidence preparation feeds compiled WASM without rewriting the record', () => {
  const evidence = {
    correlationId: correlation, causationId: causation, timestampUtc: '2026-09-14T12:00:00Z',
    expectedChainId: 7777, expectedGenesisHash: genesis, blockNumber: 100, minimumDescendants: 20,
    observations: ['source-a', 'source-b'].map(sourceId => ({
      sourceId, chainId: '0x1e61', genesisHash: genesis, syncing: false, headNumber: '0x78',
      block: { number: '0x64', hash: '0x' + 'b'.repeat(64), parentHash: '0x' + 'c'.repeat(64),
        stateRoot: '0x' + 'd'.repeat(64) },
    })),
  };
  const python = spawnSync(process.env.AMADEUS_TEST_PYTHON || 'python', ['-c',
    'import json,sys; from korenet_infrastructure.bridges.checkpoint_preparation import prepare_amadeus_call; print(json.dumps(prepare_amadeus_call(json.load(sys.stdin))))',
  ], { input: JSON.stringify(evidence), encoding: 'utf8' });
  assert.equal(python.status, 0, python.stderr || String(python.error));
  const prepared = JSON.parse(python.stdout);
  assert.equal(prepared.status, 'UNSIGNED_UNPUBLISHED');
  assert.equal(prepared.amadeusCallTemplate.transactionBuilt, false);
  const host = harness();
  host.call('configure', [String(prepared.checkpoint.chainId), prepared.checkpoint.genesisHash]);
  assert.equal(host.call(prepared.amadeusCallTemplate.function, prepared.amadeusCallTemplate.args),
    'RECORDED_ATTESTATION');
  assert.equal(host.call('latest'), prepared.amadeusCallTemplate.args[0]);
});

test('build exposes only initialized contract functions and memory', () => {
  assert.deepEqual(WebAssembly.Module.exports(module).map(entry => entry.name).sort(),
    ['configure', 'get', 'latest', 'memory', 'submit']);
});