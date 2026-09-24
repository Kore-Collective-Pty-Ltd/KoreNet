import assert from 'node:assert/strict';
import { createHash } from 'node:crypto';
import { readFile } from 'node:fs/promises';
import { resolve } from 'node:path';
import { fileURLToPath } from 'node:url';
import { inflateRawSync } from 'node:zlib';

export const runtimeServerFiles = ['app.mjs', 'domain.mjs', 'index.mjs', 'store.mjs', 'verification.mjs', 'verification-cases.mjs', 'operations.mjs'];
const rootFiles = ['package.json', 'package-lock.json', 'README.md', '.env.example', '.gitignore',
  'index.html', 'capacitor.config.ts', 'playwright.config.ts', 'tsconfig.json', 'vite.config.ts', 'Dockerfile', '.dockerignore'];
const sourceDirectories = new Set(['src', 'public', 'tests', 'scripts', 'config', 'android', 'server', 'docs']);
const forbiddenDirectories = new Set(['node_modules', '.git', '.gradle', '.idea', '.vscode', 'build',
  'dist', 'release', 'data', 'private', 'secrets', 'credentials', 'signing', 'coverage',
  'test-results', 'playwright-report', 'fixtures', '__pycache__']);
export const sha256 = bytes => createHash('sha256').update(bytes).digest('hex');
export const canonicalJson = value => {
  if (Array.isArray(value)) return `[${value.map(canonicalJson).join(',')}]`;
  if (value && typeof value === 'object') return `{${Object.keys(value).sort().map(key =>
    `${JSON.stringify(key)}:${canonicalJson(value[key])}`).join(',')}}`;
  return JSON.stringify(value);
};

export function allowedEntry(kind, name) {
  if (!['source', 'runtime', 'web'].includes(kind)) return false;
  if (!name || name.includes('\\') || name.includes(':') || /[\x00-\x1f\x7f]/.test(name)) return false;
  const parts = name.split('/');
  if (parts.some(part => !part || part === '.' || part === '..')) return false;
  const lower = parts.map(part => part.toLowerCase());
  const leaf = lower.at(-1);
  if (lower.some(part => forbiddenDirectories.has(part) && !(part === 'dist' && kind === 'runtime' && lower[0] === part))) return false;
  if ((leaf.startsWith('.env') && name !== '.env.example') ||
      /^(local\.properties|key\.properties|keystore\.properties|gradle\.properties\.local|\.npmrc|\.netrc)$/i.test(leaf) ||
      /\.(pem|key|p12|pfx|jks|keystore|db|sqlite\d*|db-wal|db-shm|sqlite-wal|sqlite-shm|apk|aab|zip|log|bak)$/i.test(leaf) ||
      /(^|[._-])(credentials?|secrets?|private|signing)([._-]|$)/i.test(leaf)) return false;
  if (name.startsWith('android/app/src/main/assets/public/') ||
      /^android\/app\/src\/main\/assets\/capacitor.*\.json$/.test(name)) return false;
  if (['package-inventory.json', 'sbom.cdx.json'].includes(name)) return true;
  if (kind === 'runtime') return ['package.json', 'package-lock.json', 'README.md', '.env.example',
    'scripts/verify-package.mjs', 'docs/release-checklist.md', 'docs/verification-contract.md', 'docs/omega-integration.md'].includes(name) ||
    runtimeServerFiles.some(file => name === `server/${file}`) ||
    (name.startsWith('dist/') && !/(^|\/)(tests?|fixtures?)(\/|\.)|\.map$/i.test(name));
  if (kind === 'web') return !/(^|\/)(server|scripts|tests?|fixtures?)(\/|\.)|\.map$/i.test(name);
  return rootFiles.includes(name) || sourceDirectories.has(parts[0]);
}

export function assertSafeContent(name, bytes) {
  if (/-----BEGIN (?:RSA |EC |OPENSSH |ENCRYPTED )?PRIVATE KEY-----/.test(bytes.toString('utf8')) ||
      /(?:AccountKey|SharedAccessKey)=[A-Za-z0-9+/]{20,}={0,2}/.test(bytes.toString('utf8')))
    throw new Error(`Credential material detected: ${name}`);
  if (name === '.env.example') {
    for (const line of bytes.toString('utf8').split(/\r?\n/)) {
      if (/^\s*(?:export\s+)?[A-Z0-9_]*(?:PASSWORD|SECRET|TOKEN|DATA_KEY|PRIVATE_KEY)\s*=\s*\S+/i.test(line))
        throw new Error('Environment template contains a credential value.');
    }
  }
}

function crc32(bytes) {
  let checksum = 0xffffffff;
  for (const byte of bytes) {
    checksum ^= byte;
    for (let bit = 0; bit < 8; bit++) checksum = (checksum >>> 1) ^ ((checksum & 1) ? 0xedb88320 : 0);
  }
  return (checksum ^ 0xffffffff) >>> 0;
}

export function inspectZip(bytes) {
  assert.ok(bytes.length >= 22 && bytes.length <= 512 * 1024 * 1024, 'Invalid or oversized ZIP');
  let end = bytes.length - 22;
  const minimum = Math.max(0, end - 65535);
  while (end >= minimum && bytes.readUInt32LE(end) !== 0x06054b50) end--;
  assert.ok(end >= minimum, 'Missing ZIP directory');
  assert.equal(end + 22 + bytes.readUInt16LE(end + 20), bytes.length, 'Trailing ZIP data');
  assert.equal(bytes.readUInt16LE(end + 4), 0, 'Multi-disk ZIP unsupported');
  assert.equal(bytes.readUInt16LE(end + 6), 0, 'Multi-disk ZIP unsupported');
  const count = bytes.readUInt16LE(end + 10);
  assert.ok(count > 0 && count < 65535, 'Empty or ZIP64 archive unsupported');
  assert.equal(bytes.readUInt16LE(end + 8), count, 'Split ZIP directory');
  const directory = bytes.readUInt32LE(end + 16);
  assert.equal(directory + bytes.readUInt32LE(end + 12), end, 'Invalid ZIP directory bounds');
  const entries = new Map();
  const folded = new Set();
  let cursor = directory;
  let totalBytes = 0;
  let previousEnd = 0;
  for (let index = 0; index < count; index++) {
    assert.ok(cursor + 46 <= end, 'Truncated directory entry');
    assert.equal(bytes.readUInt32LE(cursor), 0x02014b50, 'Invalid directory entry');
    const flags = bytes.readUInt16LE(cursor + 8);
    const method = bytes.readUInt16LE(cursor + 10);
    const checksum = bytes.readUInt32LE(cursor + 16);
    const compressedSize = bytes.readUInt32LE(cursor + 20);
    const size = bytes.readUInt32LE(cursor + 24);
    const nameSize = bytes.readUInt16LE(cursor + 28);
    const extraSize = bytes.readUInt16LE(cursor + 30);
    const commentSize = bytes.readUInt16LE(cursor + 32);
    const local = bytes.readUInt32LE(cursor + 42);
    const nameBytes = bytes.subarray(cursor + 46, cursor + 46 + nameSize);
    const name = new TextDecoder('utf-8', { fatal: true }).decode(nameBytes);
    assert.ok(nameSize > 0 && cursor + 46 + nameSize + extraSize + commentSize <= end, 'Invalid entry name');
    assert.ok(!folded.has(name.toLowerCase()), `Duplicate entry: ${name}`);
    assert.ok(!name.endsWith('/'), 'Directory entries are not part of this contract');
    assert.equal((bytes.readUInt32LE(cursor + 38) >>> 16) & 0xf000, 0x8000, 'Non-regular ZIP entry');
    assert.equal(bytes.readUInt16LE(cursor + 34), 0, 'Split entry');
    assert.equal(flags & ~0x0808, 0, 'Unsupported ZIP flags or encrypted entry');
    assert.ok(method === 0 || method === 8, 'Unsupported compression');
    totalBytes += size;
    assert.ok(size <= 128 * 1024 * 1024 && totalBytes <= 512 * 1024 * 1024, 'ZIP expansion limit exceeded');
    assert.ok(local === previousEnd && local + 30 <= directory, 'Overlapping or unindexed local entry');
    assert.equal(bytes.readUInt32LE(local), 0x04034b50, 'Invalid local header');
    assert.equal(bytes.readUInt16LE(local + 6), flags, 'Local flags mismatch');
    assert.equal(bytes.readUInt16LE(local + 8), method, 'Local compression mismatch');
    const localNameSize = bytes.readUInt16LE(local + 26);
    assert.equal(localNameSize, nameSize, 'Local name length mismatch');
    assert.ok(bytes.subarray(local + 30, local + 30 + localNameSize).equals(nameBytes), 'Local name mismatch');
    const start = local + 30 + localNameSize + bytes.readUInt16LE(local + 28);
    assert.ok(start + compressedSize <= directory, 'Invalid compressed data bounds');
    const compressed = bytes.subarray(start, start + compressedSize);
    const content = method === 0 ? compressed : inflateRawSync(compressed, { maxOutputLength: Math.max(1, size) });
    assert.equal(content.length, size, `Size mismatch: ${name}`);
    assert.equal(crc32(content), checksum, `CRC mismatch: ${name}`);
    previousEnd = start + compressedSize;
    if (flags & 8) {
      assert.ok(previousEnd + 16 <= directory, 'Truncated data descriptor');
      assert.equal(bytes.readUInt32LE(previousEnd), 0x08074b50, 'Missing data descriptor');
      assert.equal(bytes.readUInt32LE(previousEnd + 4), checksum, 'Descriptor CRC mismatch');
      assert.equal(bytes.readUInt32LE(previousEnd + 8), compressedSize, 'Descriptor compressed size mismatch');
      assert.equal(bytes.readUInt32LE(previousEnd + 12), size, 'Descriptor size mismatch');
      previousEnd += 16;
    } else {
      assert.equal(bytes.readUInt32LE(local + 14), checksum, 'Local CRC mismatch');
      assert.equal(bytes.readUInt32LE(local + 18), compressedSize, 'Local compressed size mismatch');
      assert.equal(bytes.readUInt32LE(local + 22), size, 'Local size mismatch');
    }
    folded.add(name.toLowerCase());
    entries.set(name, content);
    cursor += 46 + nameSize + extraSize + commentSize;
  }
  assert.equal(previousEnd, directory, 'Unindexed local ZIP data');
  assert.equal(cursor, end, 'Unindexed directory data');
  return entries;
}

export function validatePackage(bytes, expectedKind) {
  const entries = inspectZip(bytes);
  assert.ok(entries.has('package-inventory.json'), 'Missing package inventory');
  const inventory = JSON.parse(entries.get('package-inventory.json').toString('utf8'));
  assert.equal(inventory.schemaVersion, 1, 'Unsupported inventory schema');
  assert.ok(['source', 'runtime', 'web'].includes(inventory.kind), 'Invalid package kind');
  if (expectedKind) assert.equal(inventory.kind, expectedKind, 'Package kind mismatch');
  assert.ok(Array.isArray(inventory.files), 'Missing inventory files');
  assert.equal(inventory.files.length, entries.size - 1, 'Inventory entry count mismatch');
  const indexed = new Set();
  for (const file of inventory.files) {
    assert.ok(file.path !== 'package-inventory.json' && !indexed.has(file.path), 'Duplicate/self inventory entry');
    assert.ok(entries.has(file.path), `Missing inventoried entry: ${file.path}`);
    const content = entries.get(file.path);
    assert.equal(content.length, file.bytes, `Inventory size mismatch: ${file.path}`);
    assert.equal(sha256(content), file.sha256, `SHA-256 mismatch: ${file.path}`);
    indexed.add(file.path);
  }
  for (const [name, content] of entries) {
    assert.ok(allowedEntry(inventory.kind, name), `Disallowed entry: ${name}`);
    assertSafeContent(name, content);
  }
  const required = inventory.kind === 'web' ? ['index.html', 'sw.js'] :
    ['package.json', 'package-lock.json', 'README.md', '.env.example', 'scripts/verify-package.mjs',
      ...runtimeServerFiles.filter(name => name !== 'verification.mjs').map(name => `server/${name}`)];
  if (inventory.kind === 'runtime') required.push('dist/index.html', 'dist/sw.js');
  if (inventory.kind === 'source') {
    required.push('index.html', 'tsconfig.json', 'vite.config.ts', 'capacitor.config.ts', 'playwright.config.ts',
      'scripts/package.mjs', 'scripts/build-android.ps1', 'scripts/assets.mjs', 'server/package-contract.test.mjs',
      'android/gradlew', 'android/gradlew.bat', 'android/gradle/wrapper/gradle-wrapper.jar',
      'android/gradle/wrapper/gradle-wrapper.properties', 'android/settings.gradle', 'android/build.gradle',
      'android/gradle.properties', 'android/app/build.gradle', 'android/app/src/main/AndroidManifest.xml');
    for (const prefix of ['src/', 'public/', 'tests/']) assert.ok([...entries.keys()].some(name => name.startsWith(prefix)), `Missing source tree: ${prefix}`);
    assert.ok([...entries.keys()].some(name => /^server\/.*\.test\.mjs$/.test(name)), 'Missing server tests');
  }
  for (const name of required) assert.ok(entries.has(name), `Missing required entry: ${name}`);
  if (inventory.kind !== 'web') {
    const manifest = JSON.parse(entries.get('package.json').toString('utf8'));
    const lock = JSON.parse(entries.get('package-lock.json').toString('utf8'));
    assert.equal(manifest.version, inventory.version, 'Package version mismatch');
    assert.equal(lock.packages?.['']?.version, manifest.version, 'Lock version mismatch');
    for (const field of ['dependencies', 'devDependencies']) assert.equal(canonicalJson(lock.packages[''][field] ?? {}), canonicalJson(manifest[field] ?? {}), `Lock ${field} mismatch`);
    for (const [name, content] of entries) {
      if (!/^server\/[^/]+\.mjs$/.test(name) || name.endsWith('.test.mjs')) continue;
      for (const match of content.toString('utf8').matchAll(/(?:from\s*|import\s*\(?\s*)['"](\.[^'"]+)['"]/g)) {
        const target = new URL(match[1], `https://package.invalid/${name}`).pathname.slice(1);
        assert.ok(entries.has(target), `Missing local runtime import: ${target}`);
      }
    }
  }
  if (inventory.sbom?.status === 'generated') {
    assert.equal(inventory.sbom.file, 'sbom.cdx.json');
    assert.ok(entries.has(inventory.sbom.file), 'Missing SBOM');
    const sbom = JSON.parse(entries.get(inventory.sbom.file).toString('utf8'));
    assert.equal(sbom.bomFormat, 'CycloneDX', 'Invalid SBOM format');
    assert.ok(Array.isArray(sbom.components), 'Missing SBOM components');
  } else {
    assert.equal(inventory.sbom?.status, 'unavailable', 'Missing SBOM outcome');
    assert.ok(typeof inventory.sbom.reason === 'string' && inventory.sbom.reason.length > 0, 'Missing SBOM limitation');
    assert.ok(!entries.has('sbom.cdx.json'), 'Unexpected SBOM');
  }
  return { kind: inventory.kind, version: inventory.version, entries: entries.size, sha256: sha256(bytes), sbom: inventory.sbom };
}

if (process.argv[1] && resolve(process.argv[1]) === fileURLToPath(import.meta.url)) {
  const [archivePath, checksumsPath] = process.argv.slice(2);
  assert.ok(archivePath, 'Usage: node scripts/verify-package.mjs <archive.zip> [checksums.json]');
  const bytes = await readFile(archivePath);
  const result = validatePackage(bytes);
  if (checksumsPath) {
    const checksums = JSON.parse(await readFile(checksumsPath, 'utf8'));
    const matches = checksums.artifacts.filter(item => resolve(checksumsPath, '..', item.file) === resolve(archivePath));
    assert.equal(matches.length, 1, 'Archive not uniquely listed in checksums');
    assert.equal(matches[0].bytes, bytes.length, 'Artifact size mismatch');
    assert.equal(matches[0].sha256, result.sha256, 'Artifact SHA-256 mismatch');
  }
  process.stdout.write(`${JSON.stringify({ validation: 'PASS', ...result }, null, 2)}\n`);
}