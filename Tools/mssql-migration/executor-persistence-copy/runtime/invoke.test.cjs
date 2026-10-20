const assert = require('node:assert/strict');
const { test } = require('node:test');
const { mkdtemp, writeFile, rm } = require('node:fs/promises');
const os = require('node:os');
const path = require('node:path');
const { parseArguments, readInvocation } = require('./invoke.cjs');

test('catalog is explicit and no execution override or relative path is accepted', () => {
  assert.deepEqual(parseArguments(['--catalog']), { catalog: true });
  for (const args of [[], ['--execute'], ['--request', 'relative.json'], ['--catalog', '--execute']])
    assert.throws(() => parseArguments(args));
});
test('reviewed request is preserved without rewriting its signed timestamp strings', async () => {
  const root = await mkdtemp(path.join(os.tmpdir(), 'executor-copy-client-'));
  try {
    const file = path.join(root, 'reviewed.json');
    const invocation = { runbookId: 'RB-EXECUTOR-HISTORY-SQL-COPY-001', execute: true,
      request: { correlationId: 'original' }, review: { signedRequestSha256: 'original' },
      confirmationPhrase: 'CONFIRM RUNBOOK EXECUTION: RB-EXECUTOR-HISTORY-SQL-COPY-001',
      approvalEnvelope: { issuedAt: '2026-10-16T00:00:00.000Z', signature: 'unchanged' } };
    await writeFile(file, JSON.stringify(invocation));
    assert.deepEqual(await readInvocation(file), invocation);
    delete invocation.confirmationPhrase;
    await writeFile(file, JSON.stringify(invocation));
    await assert.rejects(readInvocation(file), /APPROVAL_REQUIRED/);
    await writeFile(file, JSON.stringify({ ...invocation, execute: false, runbookId: 'another-runbook' }));
    await assert.rejects(readInvocation(file), /INVALID_REVIEWED_REQUEST/);
  } finally { await rm(root, { recursive: true, force: true }); }
});