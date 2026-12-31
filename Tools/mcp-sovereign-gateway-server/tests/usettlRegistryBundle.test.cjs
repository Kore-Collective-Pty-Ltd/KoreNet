const { test } = require('node:test');
const assert = require('node:assert/strict');
const crypto = require('node:crypto');
const fs = require('node:fs');
const path = require('node:path');

const repoRoot = path.resolve(__dirname, '../../..');
const sourceDir = path.join(repoRoot, 'config', 'usettl');
const bundleDir = path.resolve(__dirname, '../dist/usettl');

function files(root) {
  const out = [];
  function walk(dir) {
    for (const entry of fs.readdirSync(dir, { withFileTypes: true })) {
      const full = path.join(dir, entry.name);
      if (entry.isDirectory()) walk(full);
      else if (entry.isFile()) out.push(path.relative(root, full).split(path.sep).join('/'));
    }
  }
  walk(root);
  return out.sort();
}
function sha256(file) {
  return crypto.createHash('sha256').update(fs.readFileSync(file)).digest('hex');
}
function memberKeyFromEnvelope(file) {
  const parsed = JSON.parse(fs.readFileSync(file, 'utf8'));
  const id = parsed.payload?.member?.bankNodeId;
  assert.ok(typeof id === 'string' && id.trim(), `Missing member ID: ${file}`);
  return id.toLowerCase();
}

test('bundled USETTL registry is a byte-exact mirror of the repository registry', () => {
  const sourceFiles = files(sourceDir);
  const bundleFiles = files(bundleDir);
  assert.deepEqual(bundleFiles, sourceFiles);
  for (const rel of sourceFiles) {
    assert.equal(sha256(path.join(bundleDir, rel)), sha256(path.join(sourceDir, rel)), rel);
  }
});

test('static USETTL local admission evidence exposes Capitec and does not treat pairing files as membership', () => {
  const root = JSON.parse(fs.readFileSync(path.join(bundleDir, 'member-bank-roots.json'), 'utf8'));
  const rootMembers = root.members.map(row => String(row.bankNodeId).toLowerCase());
  const envelopeFiles = fs.readdirSync(path.join(bundleDir, 'envelopes')).filter(file => file.endsWith('.json'));
  const manifestFiles = fs.readdirSync(path.join(bundleDir, 'pairing-manifests')).filter(file => file.endsWith('.json'));
  const envelopeMembers = envelopeFiles.filter(file => file !== 'index.json')
    .map(file => memberKeyFromEnvelope(path.join(bundleDir, 'envelopes', file)));
  const index = JSON.parse(fs.readFileSync(path.join(bundleDir, 'envelopes', 'index.json'), 'utf8'));
  const indexMembers = index.members.map(row => String(row.bankNodeId).toLowerCase());
  assert.equal(new Set(rootMembers).size, rootMembers.length, 'Duplicate root member IDs');
  assert.equal(new Set(envelopeMembers).size, envelopeMembers.length, 'Duplicate envelope member IDs');
  assert.equal(new Set(indexMembers).size, indexMembers.length, 'Duplicate index member IDs');
  assert.deepEqual(envelopeMembers.sort(), [...rootMembers].sort(), 'Envelope membership drift');
  assert.deepEqual(indexMembers.sort(), [...rootMembers].sort(), 'Index membership drift');
  assert.equal(index.memberCount, rootMembers.length);
  assert.ok(manifestFiles.length > 0);
  assert.ok(rootMembers.includes('capitec'));
  assert.ok(rootMembers.includes('mercantile'));
});

test('gateway source does not describe pairing manifests as membership proof', () => {
  const source = fs.readFileSync(path.resolve(__dirname, '../src/index.ts'), 'utf8');
  assert.equal(source.includes('signed pairing manifest'), false);
  assert.equal(source.includes('PENDING_SIGNED_MANIFEST'), false);
});
