import assert from 'node:assert/strict';
import { mkdtemp, mkdir, readFile, rm, writeFile } from 'node:fs/promises';
import { tmpdir } from 'node:os';
import { resolve } from 'node:path';
import { test } from 'node:test';
import { ZipArchive } from 'archiver';
import { collectPackageFiles, fileInventory } from '../scripts/package.mjs';
import { compareRange } from '../scripts/review-libheif.mjs';
import { allowedEntry, assertSafeContent, canonicalJson, inspectZip, sha256, validatePackage } from '../scripts/verify-package.mjs';

async function zipEntries(files) {
  const archive = new ZipArchive({ zlib: { level: 9 } });
  const chunks = [];
  const result = new Promise((resolveDone, reject) => {
    archive.on('data', chunk => chunks.push(chunk));
    archive.on('error', reject);
    archive.on('warning', reject);
    archive.on('end', () => resolveDone(Buffer.concat(chunks)));
  });
  for (const [name, content] of files) archive.append(content, { name, date: new Date('1980-01-01T00:00:00Z'), mode: 0o100644 });
  await archive.finalize();
  return result;
}

function webFixture() {
  return new Map([['index.html', Buffer.from('<title>Test fixture</title>')], ['sw.js', Buffer.from('self;')]]);
}

async function fixturePackage(files, kind = 'web', mutate = () => {}) {
  const inventory = { schemaVersion: 1, kind, version: '0.1.0', files: fileInventory(files),
    sbom: { status: 'unavailable', reason: 'Isolated test fixture; npm is not executed.' } };
  mutate(inventory);
  return zipEntries(new Map([...files, ['package-inventory.json', Buffer.from(canonicalJson(inventory))]]));
}

test('entry policy separates complete source from runtime fixtures and private inputs', () => {
  for (const name of ['Dockerfile', '.dockerignore', 'src/App.tsx', 'tests/fixture.mjs', 'server/app.test.mjs', 'Scripts/assets.mjs',
    'config/example.json', 'android/app/src/main/java/cloud/korenet/MainActivity.java',
    'android/gradle/wrapper/gradle-wrapper.jar']) assert.equal(allowedEntry('source', name), true, name);
  for (const kind of ['source', 'runtime', 'web']) {
    for (const name of ['.env', '.env.production', '.npmrc', 'data/cases.sqlite', 'private/id.jpg',
      'android/local.properties', 'android/.gradle/cache', 'android/app/build/generated.java',
      'android/app/src/main/assets/public/index.html', 'signing/release.properties', 'server/key.pem',
      'tests/fixtures/passport.png', 'node_modules/test/index.js', '../escape', '/absolute', 'C:/path', 'path\\file'])
      assert.equal(allowedEntry(kind, name), false, `${kind}: ${name}`);
  }
  for (const name of ['server/verification.mjs', 'server/verification-cases.mjs', 'dist/index.html', 'Scripts/verify-package.mjs']) assert.equal(allowedEntry('runtime', name), true);
  for (const name of ['server/app.test.mjs', 'server/fixture.mjs', 'tests/fixture.mjs', 'src/App.tsx', 'dist/tests/fixture.mjs', 'dist/app.js.map'])
    assert.equal(allowedEntry('runtime', name), false, name);
});

test('selection includes optional verification module and source config, excludes sensitive files', async () => {
  const directory = await mkdtemp(resolve(tmpdir(), 'korekyc-package-contract-'));
  try {
    for (const name of ['server/app.mjs', 'server/verification.mjs', 'server/app.test.mjs', 'tests/fixture.mjs',
      'src/App.tsx', 'config/example.json', 'dist/index.html', 'dist/sw.js', 'dist/tests/fixture.mjs',
      'data/cases.sqlite', '.env', 'android/local.properties', 'android/app/build/cache',
      'android/app/src/main/java/MainActivity.java']) {
      await mkdir(resolve(directory, name, '..'), { recursive: true });
      await writeFile(resolve(directory, name), 'test input');
    }
    const source = await collectPackageFiles(directory, 'source');
    const runtime = await collectPackageFiles(directory, 'runtime');
    assert.ok(source.has('config/example.json'));
    assert.ok(source.has('tests/fixture.mjs'));
    assert.ok(source.has('android/app/src/main/java/MainActivity.java'));
    assert.ok(!source.has('android/app/build/cache'));
    assert.ok(!source.has('dist/index.html'));
    assert.deepEqual([...runtime.keys()], ['dist/index.html', 'dist/sw.js', 'server/app.mjs', 'server/verification.mjs']);
    assert.ok(!source.has('data/cases.sqlite') && !source.has('.env') && !source.has('android/local.properties'));
    await rm(resolve(directory, 'server/verification.mjs'));
    assert.ok(!(await collectPackageFiles(directory, 'runtime')).has('server/verification.mjs'));
  } finally { await rm(directory, { recursive: true, force: true }); }
});

test('independent ZIP parser checks a deterministic fixture and entry-level hashes', async () => {
  const first = await fixturePackage(webFixture());
  const second = await fixturePackage(webFixture());
  assert.deepEqual(first, second);
  assert.equal(validatePackage(first, 'web').kind, 'web');
  assert.equal(inspectZip(first).get('sw.js').toString(), 'self;');
  const incorrect = await fixturePackage(webFixture(), 'web', inventory => { inventory.files[0].sha256 = '0'.repeat(64); });
  assert.throws(() => validatePackage(incorrect), /SHA-256 mismatch/);
});

test('rejects missing required entries, private content, unlisted files and dishonest SBOM status', async () => {
  const missing = webFixture();
  missing.delete('sw.js');
  const missingZip = await fixturePackage(missing);
  assert.throws(() => validatePackage(missingZip), /Missing required entry: sw.js/);
  const unlisted = await fixturePackage(webFixture(), 'web', inventory => { inventory.files.pop(); });
  assert.throws(() => validatePackage(unlisted), /Inventory entry count/);
  const dishonest = await fixturePackage(webFixture(), 'web', inventory => { inventory.sbom = { status: 'generated', file: 'sbom.cdx.json' }; });
  assert.throws(() => validatePackage(dishonest), /Missing SBOM/);
  const files = webFixture();
  files.set('assets/key.txt', Buffer.from(['-----BEGIN', 'PRIVATE KEY-----'].join(' ')));
  const privateZip = await fixturePackage(files);
  assert.throws(() => validatePackage(privateZip), /Credential material/);
  assert.throws(() => assertSafeContent('.env.example', Buffer.from('KYC_CLIENT_SECRET=not-empty')), /credential value/);
});

test('rejects duplicated ZIP names, corruption, local/central mismatch and malformed archives', async () => {
  const duplicate = await zipEntries([['index.html', Buffer.from('one')], ['INDEX.html', Buffer.from('two')]]);
  assert.throws(() => inspectZip(duplicate), /Duplicate entry/);
  const valid = await fixturePackage(webFixture());
  const mismatch = Buffer.from(valid);
  mismatch[30] ^= 1;
  assert.throws(() => inspectZip(mismatch), /Local name mismatch/);
  const corrupt = Buffer.from(valid);
  const central = corrupt.indexOf(Buffer.from([0x50, 0x4b, 0x01, 0x02]));
  corrupt[central + 16] ^= 1;
  assert.throws(() => inspectZip(corrupt), /CRC mismatch/);
  assert.throws(() => inspectZip(valid.subarray(0, valid.length - 12)));
  assert.throws(() => inspectZip(Buffer.concat([valid, Buffer.from('extra')])));
});

test('packaging implementation itself contains no embedded private-key material', async () => {
  for (const name of ['package.mjs', 'verify-package.mjs']) assertSafeContent(`Scripts/${name}`,
    await readFile(new URL(`../scripts/${name}`, import.meta.url)));
});

test('runtime selection includes all relative server imports and README links', async () => {
  const { fileURLToPath } = await import('node:url');
  const files = await collectPackageFiles(fileURLToPath(new URL('..', import.meta.url)), 'runtime');
  for (const [name, content] of files) {
    if (name.startsWith('server/') && name.endsWith('.mjs')) {
      for (const match of content.toString().matchAll(/from ['"]\.\/([^'"]+)['"]/g)) {
        assert.ok(files.has(`server/${match[1]}`), `Missing runtime import ${match[1]}`);
      }
    }
  }
  for (const match of files.get('README.md').toString().matchAll(/\]\((docs\/[^)]+)\)/g)) {
    assert.ok(files.has(match[1]), `Missing runtime documentation ${match[1]}`);
  }
});

test('source package includes the container recipe and isolated verifier', async () => {
  const { fileURLToPath } = await import('node:url');
  const files = await collectPackageFiles(fileURLToPath(new URL('..', import.meta.url)), 'source');
  for (const name of ['Dockerfile', '.dockerignore', 'Scripts/container-smoke.mjs', 'Scripts/verify-container.mjs',
    'Scripts/zlib-ng-regression.c', 'Scripts/zlib-ng-check.Dockerfile']) {
    assert.ok(files.has(name), `Missing container source: ${name}`);
  }
  const ignore = files.get('.dockerignore').toString();
  assert.equal(ignore.split(/\r?\n/)[0], '**');
  assert.ok(!ignore.includes('!.env'));
  const dockerfile = files.get('Dockerfile').toString();
  assert.match(dockerfile, /USER 65532:65532/);
  assert.match(dockerfile, /npm ci --omit=dev/);
  assert.ok(!dockerfile.includes('COPY . .'));
  const bases = [...dockerfile.matchAll(/^FROM (\S+) AS ([\w-]+)$/gm)];
  assert.equal(bases.length, 5);
  assert.equal(bases[0][1], bases[1][1]);
  for (const match of bases.slice(0, 2)) assert.match(match[1], /^node:[\w.-]+@sha256:[a-f0-9]{64}$/);
  assert.match(bases[2][1], /^gcr\.io\/distroless\/cc-debian13:nonroot@sha256:[a-f0-9]{64}$/);
  assert.equal(bases[3][1], bases[0][1]);
  assert.equal(bases[4][1], 'scratch');
  assert.ok(!dockerfile.split('FROM scratch AS runtime')[1].includes('\nRUN '));
  assert.match(dockerfile.split('FROM scratch AS runtime')[1], /^COPY --from=native-build \/native\/node-v22\.23\.2\/LICENSE \/usr\/share\/korekyc\/node-LICENSE$/m);
  const remoteFetches = [...dockerfile.matchAll(/curl -fsSLo (\/native\/\S+) https:\/\//g)];
  assert.equal(remoteFetches.length, 3);
  for (const [_, fetched] of remoteFetches) {
    assert.match(dockerfile, new RegExp(`[a-f0-9]{64}  ${fetched.replace(/[.*+?^${}()|[\]\\]/g, '\\$&')}`),
      `missing pinned sha256 for ${fetched}`);
  }
  assert.match(dockerfile, /sha256sum -c -?/, 'fetched content must be checksum-verified');
  assert.ok(!dockerfile.includes('ADD --checksum'), 'remote content must be fetched and verified via sha256sum');
  for (const file of ['Scripts/build-zlib-runtime.sh', 'Scripts/zlib-regression.c']) {
    assert.ok(files.has(file));
    assert.ok(ignore.includes(`!${file}`));
  }
  const nativeArchive = 'Scripts/native/sharp-libvips-linux-x64-1.3.3-crcfix.tar.gz';
  const nativeProvenance = 'Scripts/native/sharp-zlib-ng-provenance.json';
  for (const file of [nativeArchive, nativeProvenance]) {
    assert.ok(files.has(file));
    assert.ok(ignore.includes(`!${file}`));
    assert.equal(allowedEntry('runtime', file), false);
  }
  const provenance = JSON.parse(files.get(nativeProvenance));
  assert.equal(sha256(files.get(nativeArchive)), provenance.archiveSha256);
  assert.ok(dockerfile.includes(provenance.archiveSha256));
  assert.ok(dockerfile.includes(provenance.librarySha256));
  assert.ok(dockerfile.includes(provenance.versionsSha256));
  assert.equal(provenance.libheifVersion, '1.23.4');
  const preparation = files.get('Scripts/prepare-sharp-backport.ps1').toString();
  assert.ok(preparation.includes(provenance.libheifSource));
  assert.ok(preparation.includes(provenance.libheifSourceSha256));
  assert.ok(dockerfile.includes('lib/libvips-cpp.so.8.18.6 versions.json THIRD-PARTY-NOTICES.md'));
  assert.equal(provenance.patchCommit, 'c6df39a06a4d6aa701b25bd4b6b146dde4156e02');
  assert.equal(provenance.signedAttestation, false);
  assert.ok(!dockerfile.includes('ARG NODE_IMAGE'));
});

test('native advisory comparison preserves unknown ranges and conflicting vendor evidence', () => {
  for (const [affected, patched, expected] of [
    ['>= v1.18.0, <= v1.23.2', 'v1.23.3', [true, false, false]],
    ['<= 1.23.1', '1.23.2', [false, true, false]],
    ['>= 1.19.0', '1.22.0', [true, true, true]],
    ['current main; fixed version unknown', '', [null, null, false]],
    ['', '', [null, null, false]],
    ['none', 'master', [null, null, false]],
    ['v1.19.0 - v1.21.2', 'v1.22.0', [false, true, false]],
  ]) {
    const result = compareRange('1.23.2', affected, patched);
    assert.deepEqual([result.matchesAffectedRange, result.reportedFixedReleaseReached, result.rangeConflict], expected);
  }
  assert.throws(() => compareRange('unknown', '< 1.23.3', '1.23.3'), /Invalid observed version/);
});