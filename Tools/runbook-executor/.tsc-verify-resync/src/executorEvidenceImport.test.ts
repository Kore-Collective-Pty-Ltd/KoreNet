import { createHash, randomUUID } from 'node:crypto';
import { validateEvidenceExport } from './executorEvidenceImport';

const hash = (raw: Buffer) => createHash('sha256').update(raw).digest('hex');
const deploymentUid = randomUUID();
function fixture() {
  const pod = { name: 'executor-test', uid: randomUUID(), node: 'test-node', imageID: 'test-image@sha256:' + 'a'.repeat(64), restartCount: 0 };
  const content = Buffer.from([0, 1, 255]);
  return {
    version: 1, context: 'akskoreneet', namespace: 'korenet-copilot', deployment: 'mcp-runbook-executor',
    root: '/var/lib/runbook-executor/evidence', correlationId: randomUUID(),
    timestampUtc: '2026-09-13T12:00:00+00:00', quiescenceAttested: true,
    inventory: { deploymentUid, deploymentResourceVersion: '1', pods: [pod] },
    exports: [{ pod, files: [{ path: 'nested/receipt.json', size: content.length, sha256: hash(content), data: content.toString('base64') }] }],
  };
}
test('preserves binary bytes, relative path and source pod lineage', () => {
  const source = fixture();
  const raw = Buffer.from(JSON.stringify(source));
  const validated = validateEvidenceExport(raw, hash(raw), deploymentUid);
  expect(validated.files[0]).toMatchObject({ podUid: source.exports[0].pod.uid, path: 'nested/receipt.json', content: Buffer.from([0, 1, 255]) });
});
test.each(['../receipt', '/receipt', 'a//b', 'a\\b', 'a/./b', 'a\u0000b'])('rejects unsafe source path %j', sourcePath => {
  const source = fixture(); source.exports[0].files[0].path = sourcePath;
  const raw = Buffer.from(JSON.stringify(source));
  expect(() => validateEvidenceExport(raw, hash(raw), deploymentUid)).toThrow();
});
test.each(['hash', 'size', 'base64', 'coverage', 'quiescence', 'duplicate'])('rejects damaged export: %s', mode => {
  const source = fixture();
  if (mode === 'hash') source.exports[0].files[0].sha256 = 'b'.repeat(64);
  if (mode === 'size') source.exports[0].files[0].size++;
  if (mode === 'base64') source.exports[0].files[0].data += '!';
  if (mode === 'coverage') source.inventory.pods = [];
  if (mode === 'quiescence') source.quiescenceAttested = false;
  if (mode === 'duplicate') source.exports[0].files.push(source.exports[0].files[0]);
  const raw = Buffer.from(JSON.stringify(source));
  expect(() => validateEvidenceExport(raw, hash(raw), deploymentUid)).toThrow();
});
test('rejects changed bundle hash and wrong deployment', () => {
  const raw = Buffer.from(JSON.stringify(fixture()));
  expect(() => validateEvidenceExport(raw, '0'.repeat(64), deploymentUid)).toThrow();
  expect(() => validateEvidenceExport(raw, hash(raw), randomUUID())).toThrow();
});
