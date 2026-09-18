import { execFileSync } from 'node:child_process';
import { readFileSync, mkdirSync, writeFileSync } from 'node:fs';
import { createHash, randomUUID, randomBytes } from 'node:crypto';
import { resolve, dirname } from 'node:path';
import { fileURLToPath } from 'node:url';
import assert from 'node:assert/strict';

const root = resolve(dirname(fileURLToPath(import.meta.url)), '..');
const image = process.argv[2] || 'korenet-local/korekyc:0.3.0-internal';
assert.match(image, /^[a-zA-Z0-9][a-zA-Z0-9._/@:-]*$/, 'Invalid local image reference');
const docker = (args, input) => execFileSync('docker', args, { input, encoding: 'utf8', timeout: 60000, maxBuffer: 2 * 1024 * 1024 });
const metadata = JSON.parse(docker(['image', 'inspect', image]))[0];
assert.match(metadata.Id, /^sha256:[a-f0-9]{64}$/);
assert.equal(metadata.Os, 'linux');
assert.equal(metadata.Config.User, '65532:65532');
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
const volume = `korekyc-storage-check-${randomUUID()}`;
const restoreVolume = `${volume}-restore`;
const key = randomBytes(32);
const wrongKey = randomBytes(32);
const phases = [];
let volumeCreated = false;
let restoreVolumeCreated = false;
let backupHash;
try {
  docker(['volume', 'create', '--label', 'korekyc.scope=synthetic-storage-check', volume]);
  volumeCreated = true;
  docker(['volume', 'create', '--label', 'korekyc.scope=synthetic-storage-check', restoreVolume]);
  restoreVolumeCreated = true;
  const checks = [
    { phase: 'write' }, { phase: 'recover' }, { phase: 'reject-key' }, { phase: 'recover' },
    { phase: 'backup' }, { phase: 'restore', restored: true },
    { phase: 'reject-key', restored: true }, { phase: 'recover', restored: true },
    { phase: 'crash-recover', restored: true },
  ];
  for (const { phase, restored = false } of checks) {
    const output = docker(['run', '--rm', '-i', '--pull=never', '--network', 'none', '--read-only',
      '--cap-drop', 'ALL', '--security-opt', 'no-new-privileges', '--memory', '256m', '--pids-limit', '32',
      '--mount', `type=volume,source=${restored ? restoreVolume : volume},target=/data`,
      ...(phase === 'restore' ? ['--mount', `type=volume,source=${volume},target=/backup,readonly,volume-nocopy`] : []),
      '--mount', `type=bind,source=${resolve(root, 'scripts/container-smoke.mjs')},target=/checks/container-smoke.mjs,readonly`,
      '--entrypoint', 'node', metadata.Id, '/checks/container-smoke.mjs', 'persistent-storage'],
    JSON.stringify({ phase, backupHash, key: (phase === 'reject-key' ? wrongKey : key).toString('hex') }));
    const result = JSON.parse(output.trim());
    assert.equal(result.status, 'PASS');
    assert.equal(result.phase, phase);
    assert.equal(result.uid, 65532);
    assert.equal(result.storeHash, smoke.runtimeHashes['server/store.mjs']);
    if (phase === 'backup') {
      assert.match(result.backupHash, /^[a-f0-9]{64}$/);
      backupHash = result.backupHash;
    }
    if (phase === 'restore') assert.equal(result.backupHash, backupHash);
    phases.push({ phase: result.phase, volume: restored ? 'restored' : 'original' });
  }
} finally {
  key.fill(0);
  wrongKey.fill(0);
  const volumes = [restoreVolumeCreated ? restoreVolume : null, volumeCreated ? volume : null].filter(Boolean);
  if (volumes.length) docker(['volume', 'rm', ...volumes]);
}
const receipt = {
  schema: 'korenet.kyc.local-container-verification/v1', correlationId: randomUUID(),
  verifiedAt: new Date().toISOString(), imageReference: image, localImageId: metadata.Id,
  platform: `${metadata.Os}/${metadata.Architecture}`, status: 'PASS',
  network: 'none', readOnlyRoot: true, capabilitiesDropped: 'ALL', noNewPrivileges: true,
  smoke, runtimeSourceBinding: 'BYTE_EXACT_SERVER_AND_PACKAGE_JSON',
  persistentStorage: { status: 'PASS', driverScope: 'local-docker-volume', phases,
    syntheticDataOnly: true, volumeRemoved: true, productionStorageVerified: false },
  backupRestore: { status: 'PASS', method: 'node:sqlite.backup', backupSha256: backupHash,
    freshVolume: true, recoveryWithoutSourceMounted: true, wrongKeyRejected: true,
    integrityCheck: 'PASS', productionBackupVerified: false },
  crashRecovery: { status: 'PASS', termination: 'child-process-SIGKILL', walFramesObserved: true,
    committedEvidenceRecovered: true, uncommittedEvidenceAbsent: true,
    integrityCheck: 'PASS', hostPowerLossTested: false, productionStorageVerified: false },
  frontendSourceBinding: 'BUILD_OUTPUT_SMOKE_ONLY',
  registryPublicationVerified: false, deploymentPerformed: false, productionExecuted: false,
  identityConfigurationVerified: false, biometricProviderVerified: false,
};
mkdirSync(resolve(root, 'release'), { recursive: true });
writeFileSync(resolve(root, 'release/container-verification.json'), `${JSON.stringify(receipt, null, 2)}\n`);
process.stdout.write(`${JSON.stringify(receipt, null, 2)}\n`);