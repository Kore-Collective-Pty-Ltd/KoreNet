import { execFileSync } from 'node:child_process';
import { readFileSync, mkdirSync, writeFileSync } from 'node:fs';
import { createHash, randomUUID } from 'node:crypto';
import { resolve, dirname } from 'node:path';
import { fileURLToPath } from 'node:url';
import assert from 'node:assert/strict';

const root = resolve(dirname(fileURLToPath(import.meta.url)), '..');
const image = process.argv[2] || 'korenet-local/korekyc:0.3.0-internal';
assert.match(image, /^[a-zA-Z0-9][a-zA-Z0-9._/@:-]*$/, 'Invalid local image reference');
const docker = args => execFileSync('docker', args, { encoding: 'utf8', timeout: 60000, maxBuffer: 2 * 1024 * 1024 });
const metadata = JSON.parse(docker(['image', 'inspect', image]))[0];
assert.match(metadata.Id, /^sha256:[a-f0-9]{64}$/);
assert.equal(metadata.Os, 'linux');
assert.equal(metadata.Config.User, 'node');
assert.deepEqual(metadata.Config.Cmd, ['node', 'server/index.mjs']);
const result = docker(['run', '--rm', '--pull=never', '--network', 'none', '--read-only', '--cap-drop', 'ALL',
  '--security-opt', 'no-new-privileges', '--tmpfs', '/tmp:rw,noexec,nosuid,size=64m',
  '--mount', `type=bind,source=${resolve(root, 'scripts/container-smoke.mjs')},target=/checks/container-smoke.mjs,readonly`,
  '--entrypoint', 'node', metadata.Id, '/checks/container-smoke.mjs']);
const smoke = JSON.parse(result.trim());
assert.equal(smoke.status, 'PASS');
assert.equal(smoke.productionExecuted, false);
assert.equal(smoke.readiness, 'NOT_READY');
assert.equal(smoke.unconfiguredCollection, 'BLOCKED');
for (const [path, expected] of Object.entries(smoke.runtimeHashes)) {
  const current = createHash('sha256').update(readFileSync(resolve(root, path))).digest('hex');
  assert.equal(current, expected, `Image differs from workspace: ${path}`);
}
const receipt = {
  schema: 'korenet.kyc.local-container-verification/v1', correlationId: randomUUID(),
  verifiedAt: new Date().toISOString(), imageReference: image, localImageId: metadata.Id,
  platform: `${metadata.Os}/${metadata.Architecture}`, status: 'PASS',
  network: 'none', readOnlyRoot: true, capabilitiesDropped: 'ALL', noNewPrivileges: true,
  smoke, runtimeSourceBinding: 'BYTE_EXACT_SERVER_AND_PACKAGE_JSON',
  frontendSourceBinding: 'BUILD_OUTPUT_SMOKE_ONLY',
  registryPublicationVerified: false, deploymentPerformed: false, productionExecuted: false,
  identityConfigurationVerified: false, biometricProviderVerified: false,
};
mkdirSync(resolve(root, 'release'), { recursive: true });
writeFileSync(resolve(root, 'release/container-verification.json'), `${JSON.stringify(receipt, null, 2)}\n`);
process.stdout.write(`${JSON.stringify(receipt, null, 2)}\n`);