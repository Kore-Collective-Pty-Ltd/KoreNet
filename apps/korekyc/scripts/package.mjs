import { ZipArchive } from 'archiver';
import assert from 'node:assert/strict';
import { createWriteStream } from 'node:fs';
import { lstat, mkdir, mkdtemp, readFile, readdir, rename, rm, writeFile } from 'node:fs/promises';
import { execFile } from 'node:child_process';
import { promisify } from 'node:util';
import { dirname, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';
import { allowedEntry, assertSafeContent, canonicalJson, runtimeServerFiles, sha256, validatePackage } from './verify-package.mjs';

const root = resolve(dirname(fileURLToPath(import.meta.url)), '..');
const executeFile = promisify(execFile);

export async function collectPackageFiles(directory, kind) {
  assert.ok(['source', 'runtime', 'web'].includes(kind), 'Invalid package kind');
  const files = new Map();
  async function collect(diskPath, archivePath) {
    let metadata;
    try { metadata = await lstat(diskPath); }
    catch (error) { if (error.code === 'ENOENT') return; throw error; }
    assert.ok(!metadata.isSymbolicLink(), `Symbolic links are not package inputs: ${archivePath}`);
    if (metadata.isDirectory()) {
      for (const child of (await readdir(diskPath)).sort()) {
        const name = archivePath ? `${archivePath}/${child}` : child;
        if (allowedEntry(kind, name)) await collect(resolve(diskPath, child), name);
      }
    } else {
      assert.ok(metadata.isFile(), `Non-regular package input: ${archivePath}`);
      assert.ok(allowedEntry(kind, archivePath), `Disallowed input: ${archivePath}`);
      const content = await readFile(diskPath);
      assertSafeContent(archivePath, content);
      files.set(archivePath, content);
    }
  }
  if (kind === 'source') {
    for (const name of (await readdir(directory)).sort()) {
      if (['package-inventory.json', 'sbom.cdx.json'].includes(name)) continue;
      if (allowedEntry(kind, name)) await collect(resolve(directory, name), name);
    }
  } else if (kind === 'web') await collect(resolve(directory, 'dist'), '');
  else {
    await collect(resolve(directory, 'dist'), 'dist');
    for (const name of ['package.json', 'package-lock.json', 'README.md', '.env.example',
      'scripts/verify-package.mjs', 'docs/release-checklist.md', 'docs/verification-contract.md', 'docs/omega-integration.md', ...runtimeServerFiles.map(file => `server/${file}`)])
      await collect(resolve(directory, name), name);
  }
  return new Map([...files].sort(([left], [right]) => left < right ? -1 : left > right ? 1 : 0));
}

export function fileInventory(files) {
  return [...files].map(([path, content]) => ({ path, bytes: content.length, sha256: sha256(content) }));
}

async function generateSbom(directory, productionOnly) {
  const args = ['sbom', '--sbom-format=cyclonedx', '--package-lock-only', '--ignore-scripts', '--offline'];
  if (productionOnly) args.push('--omit=dev');
  try {
    const npmCli = process.env.npm_execpath;
    const command = npmCli ? process.execPath : process.platform === 'win32' ? 'cmd.exe' : 'npm';
    const commandArgs = npmCli ? [npmCli, ...args] : process.platform === 'win32' ? ['/d', '/s', '/c', `npm ${args.join(' ')}`] : args;
    const { stdout } = await executeFile(command, commandArgs, { cwd: directory, maxBuffer: 32 * 1024 * 1024 });
    const document = JSON.parse(stdout);
    assert.equal(document.bomFormat, 'CycloneDX', 'npm did not return CycloneDX');
    assert.ok(Array.isArray(document.components), 'npm SBOM components missing');
    delete document.serialNumber;
    if (document.metadata) delete document.metadata.timestamp;
    return { status: 'generated', file: 'sbom.cdx.json', scope: productionOnly ? 'production-lockfile' : 'full-lockfile',
      content: Buffer.from(`${canonicalJson(document)}\n`) };
  } catch (error) {
    if (error.code === 'ENOENT' || /Unknown command:.*sbom|npm.*is not recognized/i.test(`${error.stdout ?? ''}\n${error.stderr ?? ''}`))
      return { status: 'unavailable', reason: 'npm sbom is unavailable; install an npm version with sbom support before release acceptance.' };
    throw new Error('npm SBOM generation failed. Run npm sbom --sbom-format=cyclonedx --package-lock-only --offline to diagnose locally.');
  }
}

async function zip(path, files, date) {
  const output = createWriteStream(path, { flags: 'wx' });
  const archive = new ZipArchive({ zlib: { level: 9 }, forceLocalTime: false });
  await new Promise((resolveDone, reject) => {
    const fail = error => { archive.abort(); output.destroy(); reject(error); };
    output.on('close', resolveDone);
    output.on('error', fail);
    archive.on('warning', fail);
    archive.on('error', fail);
    archive.pipe(output);
    for (const [name, content] of [...files].sort(([left], [right]) => left < right ? -1 : left > right ? 1 : 0))
      archive.append(content, { name, date, mode: name === 'android/gradlew' ? 0o100755 : 0o100644 });
    archive.finalize().catch(fail);
  });
}

export async function packageRelease(directory = root) {
  const epoch = process.env.SOURCE_DATE_EPOCH ?? '315532800';
  assert.match(epoch, /^\d+$/, 'SOURCE_DATE_EPOCH must be integer UTC seconds');
  const date = new Date(Number(epoch) * 1000);
  assert.ok(Number.isFinite(date.getTime()) && date.getUTCFullYear() >= 1980 && date.getUTCFullYear() <= 2107,
    'SOURCE_DATE_EPOCH must fit ZIP timestamps (1980 through 2107)');
  const snapshots = new Map();
  for (const kind of ['source', 'runtime', 'web']) snapshots.set(kind, await collectPackageFiles(directory, kind));
  const source = snapshots.get('source');
  const { version } = JSON.parse(source.get('package.json').toString('utf8'));
  assert.match(version, /^\d+\.\d+\.\d+(?:-[A-Za-z0-9.-]+)?(?:\+[A-Za-z0-9.-]+)?$/, 'Invalid package version');
  assert.ok(snapshots.get('web').has('sw.js'), 'Build the PWA before packaging.');
  const fullSbom = await generateSbom(directory, false);
  const runtimeSbom = await generateSbom(directory, true);
  const release = resolve(directory, 'release');
  await mkdir(release, { recursive: true });
  const staging = await mkdtemp(resolve(release, '.packaging-'));
  const artifacts = [];
  try {
    for (const [kind, snapshot] of snapshots) {
      const files = new Map(snapshot);
      const { content, ...sbom } = kind === 'runtime' ? runtimeSbom : fullSbom;
      if (content) files.set('sbom.cdx.json', content);
      const inventory = { schemaVersion: 1, kind, version, sourceDateEpoch: Number(epoch),
        toolchain: { node: process.version }, sbom,
        files: fileInventory(new Map([...files].sort(([left], [right]) => left < right ? -1 : left > right ? 1 : 0))) };
      files.set('package-inventory.json', Buffer.from(`${canonicalJson(inventory)}\n`));
      const file = `KoreKYC-${version}-${kind === 'runtime' ? 'module' : kind}.zip`;
      await zip(resolve(staging, file), files, date);
      const bytes = await readFile(resolve(staging, file));
      validatePackage(bytes, kind);
      artifacts.push({ file, kind, bytes: bytes.length, sha256: sha256(bytes), status: 'unconfigured_candidate', sbom });
    }
    for (const [kind, snapshot] of snapshots) assert.equal(canonicalJson(fileInventory(await collectPackageFiles(directory, kind))),
      canonicalJson(fileInventory(snapshot)), `Inputs changed during packaging (${kind}); retry from a quiescent checkout.`);
    for (const artifact of artifacts) await rename(resolve(staging, artifact.file), resolve(release, artifact.file));
    await writeFile(resolve(staging, 'checksums.json'), `${canonicalJson({ module: 'KoreKYC', version,
      sourceDateEpoch: Number(epoch), productionDeployment: 'not_performed', artifacts })}\n`);
    await rename(resolve(staging, 'checksums.json'), resolve(release, 'checksums.json'));
  } finally {
    await rm(staging, { recursive: true, force: true });
  }
  process.stdout.write(`${JSON.stringify({ releaseDirectory: release, artifacts }, null, 2)}\n`);
}

if (process.argv[1] && resolve(process.argv[1]) === fileURLToPath(import.meta.url)) await packageRelease();