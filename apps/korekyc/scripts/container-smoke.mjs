import assert from 'node:assert/strict';
import { existsSync, readFileSync, readdirSync, mkdtempSync, rmSync, statSync, copyFileSync, constants } from 'node:fs';
import { spawn, spawnSync } from 'node:child_process';
import { createRequire } from 'node:module';
import { createHash, randomBytes, X509Certificate } from 'node:crypto';
import { gzipSync, gunzipSync, deflateSync, inflateSync, deflateRawSync, inflateRawSync } from 'node:zlib';

assert.notEqual(process.getuid(), 0, 'Container must not run as root');
if (process.argv[2] === 'persistent-storage') {
  const { Store } = await import('/app/server/store.mjs');
  const input = JSON.parse(readFileSync(0, 'utf8'));
  assert.ok(['write', 'recover', 'reject-key', 'backup', 'restore', 'crash-recover', 'crash-write'].includes(input.phase));
  const key = Buffer.from(input.key, 'hex');
  assert.equal(key.length, 32);
  const database = '/data/container-check.sqlite';
  assert.equal(statSync('/data').uid, process.getuid());
  assert.equal(existsSync(database), !['write', 'restore'].includes(input.phase));
  let backupHash;
  if (input.phase === 'restore') {
    backupHash = createHash('sha256').update(readFileSync('/backup/container-backup.sqlite')).digest('hex');
    assert.equal(backupHash, input.backupHash);
    copyFileSync('/backup/container-backup.sqlite', database, constants.COPYFILE_EXCL);
    assert.equal(createHash('sha256').update(readFileSync(database)).digest('hex'), backupHash);
  }
  const marker = Buffer.from('synthetic-volume-replacement-evidence');
  if (input.phase === 'crash-recover') {
    const child = spawnSync(process.execPath, [process.argv[1], 'persistent-storage'], {
      input: JSON.stringify({ phase: 'crash-write', key: input.key }), encoding: 'utf8', timeout: 15000,
    });
    assert.equal(child.error, undefined);
    assert.equal(child.status, null);
    assert.equal(child.signal, 'SIGKILL');
    assert.ok(statSync(`${database}-wal`).size > 32, 'Crash must leave WAL frames');
  }
  const store = new Store(database, key, 1);
  try {
    assert.equal(store.db.prepare('PRAGMA integrity_check').get().integrity_check, 'ok');
    if (input.phase === 'crash-write') {
      assert.equal(store.db.prepare('PRAGMA journal_mode').get().journal_mode, 'wal');
      store.db.exec('PRAGMA wal_checkpoint(TRUNCATE); PRAGMA wal_autocheckpoint=0;');
      store.transaction(() => store.putEvidence('synthetic-case', 'crash-committed', marker));
      store.db.exec('BEGIN IMMEDIATE');
      store.putEvidence('synthetic-case', 'crash-uncommitted', marker);
      assert.ok(statSync(`${database}-wal`).size > 32);
      key.fill(0);
      process.kill(process.pid, 'SIGKILL');
      throw new Error('SIGKILL did not terminate crash probe');
    }
    if (input.phase === 'crash-recover') {
      const committed = store.db.prepare('SELECT payload FROM evidence WHERE id = ?').get('crash-committed');
      assert.ok(committed);
      assert.deepEqual(store.open(committed.payload, 'synthetic-case:crash-committed'), marker);
      assert.equal(store.db.prepare('SELECT id FROM evidence WHERE id = ?').get('crash-uncommitted'), undefined);
    }
    if (input.phase === 'write') {
      store.putEvidence('synthetic-case', 'synthetic-evidence', marker);
      store.audit('kyc.container.storage_check', null, 'synthetic-correlation');
    }
    const row = store.db.prepare('SELECT payload FROM evidence WHERE id = ?').get('synthetic-evidence');
    assert.ok(row);
    assert.equal(Buffer.from(row.payload).includes(marker), false);
    const decrypt = () => store.open(row.payload, 'synthetic-case:synthetic-evidence');
    if (input.phase === 'reject-key') {
      assert.throws(decrypt);
    } else {
      assert.deepEqual(decrypt(), marker);
      const event = store.db.prepare('SELECT id, payload FROM events').get();
      assert.equal(JSON.parse(store.open(event.payload, event.id)).eventType, 'kyc.container.storage_check');
    }
    if (input.phase === 'backup') {
      const { backup } = await import('node:sqlite');
      assert.equal(existsSync('/data/container-backup.sqlite'), false);
      await backup(store.db, '/data/container-backup.sqlite');
      const bytes = readFileSync('/data/container-backup.sqlite');
      assert.equal(bytes.includes(marker), false);
      backupHash = createHash('sha256').update(bytes).digest('hex');
    }
  } finally {
    store.close();
    key.fill(0);
  }
  assert.equal(readFileSync(database).includes(marker), false);
  process.stdout.write(`${JSON.stringify({ status: 'PASS', phase: input.phase, uid: process.getuid(), backupHash,
    storeHash: createHash('sha256').update(readFileSync('/app/server/store.mjs')).digest('hex') })}\n`);
  process.exit(0);
}
for (const path of ['/usr/local/lib/node_modules', '/usr/local/bin', '/opt']) {
  if (!existsSync(path)) continue;
  for (const name of readdirSync(path)) {
    assert.doesNotMatch(name, /^(npm|npx|corepack|yarn|yarnpkg|pnpm|pnpx)(?:-|$)/,
      `Build-only package manager shipped: ${path}/${name}`);
  }
}
for (const path of ['/usr/bin/perl', '/bin/perl', '/usr/lib/x86_64-linux-gnu/perl-base', '/bin/sh', '/bin/bash', '/usr/bin/apt-get', '/usr/bin/dpkg']) {
  assert.equal(existsSync(path), false, `OS maintenance tooling shipped: ${path}`);
}
for (const path of ['/app/.env', '/app/data', '/app/tests', '/app/server/app.test.mjs', '/app/config/internal-deployment-handoff.json']) {
  assert.equal(existsSync(path), false, `Private or test input shipped: ${path}`);
}
const require = createRequire('/app/package.json');
const zlibProvenance = JSON.parse(readFileSync('/usr/share/korekyc/zlib-provenance.json', 'utf8'));
assert.equal(zlibProvenance.patchCommit, 'df84af25dc1942490e1d1c899a07619152a46148');
assert.equal(zlibProvenance.sourceSha256, 'bb329a0a2cd0274d05519d61c667c062e06990d72e125ee2dfa8de64f0119d16');
assert.equal(zlibProvenance.patchSha256, '110ff14375733173d8aa54574473424fbd7dfe4b81f1ca34a759c6fe14b15b14');
assert.equal(zlibProvenance.nodeSourceSha256, 'bbe768df8d5815d7fa76124052985332452e0a4742d39f32027550d1aab8f6fb');
assert.equal(process.config.variables.node_shared_zlib, true);
assert.equal(process.versions.zlib, '1.3.2');
for (const [path, expected] of [[zlibProvenance.libraryPath, zlibProvenance.librarySha256],
  [process.execPath, zlibProvenance.nodeSha256], ['/usr/local/bin/korekyc-zlib-check', zlibProvenance.regressionSha256]]) {
  assert.equal(createHash('sha256').update(readFileSync(path)).digest('hex'), expected);
}
assert.ok(readFileSync('/proc/self/maps', 'utf8').includes(zlibProvenance.libraryPath), 'Node must map the patched shared library');
const zlibCheck = spawnSync('/usr/local/bin/korekyc-zlib-check', [], { encoding: 'utf8', timeout: 10000 });
assert.equal(zlibCheck.error, undefined);
assert.equal(zlibCheck.status, 0);
const zlibRegression = JSON.parse(zlibCheck.stdout.trim());
assert.equal(zlibRegression.status, 'PASS');
assert.equal(zlibRegression.negativeCrcLength, 'REJECTED');
assert.equal(zlibRegression.stalledWrite, 'RESET');
const nodeLicense = readFileSync('/usr/share/korekyc/node-LICENSE', 'utf8');
assert.ok(nodeLicense.includes('Permission is hereby granted'));
assert.ok(nodeLicense.includes('OpenSSL'));
for (const input of [Buffer.alloc(0), Buffer.from('synthetic compression round trip'), randomBytes(65536)]) {
  for (const [compress, decompress] of [[gzipSync, gunzipSync], [deflateSync, inflateSync], [deflateRawSync, inflateRawSync]]) {
    assert.deepEqual(decompress(compress(input)), input);
  }
}
assert.throws(() => gunzipSync(Buffer.from('not a gzip stream')));
assert.equal(statSync('/data').uid, process.getuid(), 'Data directory must belong to runtime user');
const certificates = readFileSync('/etc/ssl/certs/ca-certificates.crt', 'utf8')
  .match(/-----BEGIN CERTIFICATE-----[\s\S]*?-----END CERTIFICATE-----/g);
assert.ok(certificates?.length > 0, 'System trust bundle missing');
for (const certificate of certificates) new X509Certificate(certificate);
assert.equal(typeof require('@azure/identity').DefaultAzureCredential, 'function');
const { Store } = await import('/app/server/store.mjs');
const directory = mkdtempSync('/tmp/kyc-storage-');
const key = randomBytes(32);
const marker = Buffer.from('synthetic-container-storage-check');
let store;
try {
  store = new Store(`${directory}/check.sqlite`, key, 1);
  const encrypted = store.seal(marker, 'container-check');
  assert.equal(encrypted.includes(marker), false);
  store.db.prepare('INSERT INTO events (id, payload) VALUES (?, ?)').run('container-check', encrypted);
  store.close();
  store = new Store(`${directory}/check.sqlite`, key, 1);
  const row = store.db.prepare('SELECT payload FROM events WHERE id = ?').get('container-check');
  assert.deepEqual(store.open(row.payload, 'container-check'), marker);
} finally {
  store?.close();
  key.fill(0);
  rmSync(directory, { recursive: true, force: true });
}
const sharp = require('sharp');
const heifProbe = await sharp({ create: { width: 320, height: 240, channels: 3, background: '#16634f' } })
  .avif({ effort: 0 }).toBuffer();
assert.equal((await sharp(heifProbe).metadata()).format, 'heif');
await import('/app/server/app.mjs');
await assert.rejects(sharp(heifProbe).metadata(), /unsupported image format|blocked/i);
const imageFormats = ['jpeg', 'png', 'webp'];
for (const format of imageFormats) {
  const image = await sharp({ create: { width: 320, height: 240, channels: 3, background: '#16634f' } })
    .toFormat(format).toBuffer();
  assert.equal((await sharp(image).metadata()).format, format);
  const normalized = await sharp(image, { limitInputPixels: 16000000 }).rotate()
    .resize({ width: 2400, height: 2400, fit: 'inside', withoutEnlargement: true })
    .jpeg({ quality: 90 }).toBuffer();
  const metadata = await sharp(normalized).metadata();
  assert.equal(metadata.format, 'jpeg');
  assert.equal(metadata.width, 320);
  assert.equal(metadata.height, 240);
  assert.equal(metadata.exif, undefined);
}
const sharpProvenance = JSON.parse(readFileSync('/usr/share/korekyc/sharp-zlib-ng-provenance.json', 'utf8'));
assert.equal(sharpProvenance.schema, 'korekyc.sharp-zlib-ng/v1');
assert.equal(sharpProvenance.patchCommit, 'c6df39a06a4d6aa701b25bd4b6b146dde4156e02');
assert.equal(sharpProvenance.patchSha256, '38e9f9f9d0091f670d152194052d4b627e266fd95a44ecdfb878c45201d65499');
assert.equal(sharpProvenance.archiveSha256, '1e34b059643966a162b55d44b730b6ca332b0c4ff483874d8d8e53f4f6188c14');
assert.equal(sharpProvenance.librarySha256, 'd5985b15b08a574106ca35b76fb9d1d378b73071f671b9aa43d7a1edb5027690');
assert.equal(sharpProvenance.libheifVersion, '1.23.4');
assert.equal(sharp.versions.heif, sharpProvenance.libheifVersion);
assert.equal(sharpProvenance.libheifSourceSha256, 'd0c02b4b0e978f34a1974b6f3eea7975a537bf7a9195ffeea38e7242ff316fdd');
assert.equal(sharpProvenance.versionsSha256, '47bfd0c9d352296f915938cedce0d8aff8ec246b01ef372ed21571d6f9a10818');
assert.equal(createHash('sha256').update(readFileSync('/app/node_modules/@img/sharp-libvips-linux-x64/versions.json')).digest('hex'), sharpProvenance.versionsSha256);
assert.equal(createHash('sha256').update(readFileSync(sharpProvenance.libraryPath)).digest('hex'), sharpProvenance.librarySha256);
assert.ok(readFileSync('/proc/self/maps', 'utf8').includes(sharpProvenance.libraryPath));
assert.equal(sharp.versions['zlib-ng'], sharpProvenance.zlibNgVersion);
const sharpNotices = readFileSync('/app/node_modules/@img/sharp-libvips-linux-x64/THIRD-PARTY-NOTICES.md');
assert.ok(sharpNotices.length > 0);
assert.ok(readFileSync('/app/dist/index.html', 'utf8').includes('KoreKYC'));
const child = spawn(process.execPath, ['/app/server/index.mjs'], { stdio: ['ignore', 'pipe', 'pipe'] });
let stderr = '';
child.stderr.on('data', data => { stderr += data.toString(); });
const exited = new Promise(resolve => child.once('exit', (code, signal) => resolve({ code, signal })));
try {
  await new Promise((resolve, reject) => {
    let buffer = '';
    const timeout = setTimeout(() => reject(new Error('Container startup timed out')), 15000);
    const stopped = () => { clearTimeout(timeout); reject(new Error('Server exited before startup')); };
    child.once('exit', stopped);
    child.once('error', error => { clearTimeout(timeout); reject(error); });
    child.stdout.on('data', data => {
      buffer += data.toString();
      let newline;
      while ((newline = buffer.indexOf('\n')) >= 0) {
        const line = buffer.slice(0, newline);
        buffer = buffer.slice(newline + 1);
        try {
          if (JSON.parse(line).eventType === 'server.started') {
            clearTimeout(timeout); child.removeListener('exit', stopped); resolve();
          }
        } catch { reject(new Error('Server emitted a non-JSON log')); clearTimeout(timeout); }
      }
    });
  });
  const request = (path, options = {}) => fetch(`http://127.0.0.1:5187${path}`, { ...options, signal: AbortSignal.timeout(5000) });
  assert.equal((await request('/')).status, 200);
  assert.equal((await request('/icon-192.png')).status, 200);
  assert.equal((await request('/health/live')).status, 200);
  assert.equal((await request('/health/ready')).status, 503);
  assert.equal((await request('/health/traffic')).status, 503);
  const config = await (await request('/api/config')).json();
  assert.equal(config.configured, false);
  assert.equal(config.mode, 'OMEGA_FULL');
  assert.equal(config.biometricVerification, 'not_configured');
  assert.equal((await request('/api/cases', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: '{}' })).status, 503);
  const runtimeHashes = Object.fromEntries(['package.json', ...['app.mjs', 'domain.mjs', 'index.mjs', 'store.mjs',
    'verification.mjs', 'verification-cases.mjs', 'operations.mjs'].map(name => `server/${name}`)]
    .map(path => [path, createHash('sha256').update(readFileSync(`/app/${path}`)).digest('hex')]));
  process.stdout.write(`${JSON.stringify({ status: 'PASS', uid: process.getuid(), imageDecoder: 'PASS', imageFormats,
    heifDecoder: 'BLOCKED_BEFORE_METADATA', runtimeHashes,
    zlibRemediation: { provenance: zlibProvenance, provenanceScope: 'SYSTEM_AND_NODE_BUILD_STAGE',
      regression: zlibRegression, nodeSharedLibraryVerified: true,
      nodeCompressionRoundTrips: 'PASS', malformedGzipRejected: true,
      nodeLicenseSha256: createHash('sha256').update(nodeLicense).digest('hex') },
    sharpZlibNgRemediation: { provenance: sharpProvenance, loadedLibraryVerified: true,
      noticesSha256: createHash('sha256').update(sharpNotices).digest('hex') },
    nativeRuntime: { node: process.version, nodeZlib: process.versions.zlib,
      nodeUsesSharedZlib: process.config.variables.node_shared_zlib,
      nodeOpenSsl: process.versions.openssl, sharp: sharp.versions,
      vulnerabilityAssessment: 'ZLIB_TARGETED_CHECKS_ONLY_OTHER_BUNDLED_LIBRARIES_NOT_ASSESSED' },
    packageManagers: 'ABSENT', perlAndShells: 'ABSENT', encryptedStorageReopen: 'PASS',
    systemTrustBundle: 'PARSED', identityLibrary: 'IMPORTED_NOT_AUTHENTICATED',
    publicAssets: 'PASS', unconfiguredCollection: 'BLOCKED', readiness: 'NOT_READY', productionExecuted: false })}\n`);
} finally {
  child.kill('SIGTERM');
  const killTimer = setTimeout(() => child.kill('SIGKILL'), 5000);
  const result = await exited;
  clearTimeout(killTimer);
  assert.equal(result.code, 0, 'Server did not shut down gracefully');
  assert.ok(!stderr.includes('UnhandledPromiseRejection'), 'Unhandled server rejection');
}