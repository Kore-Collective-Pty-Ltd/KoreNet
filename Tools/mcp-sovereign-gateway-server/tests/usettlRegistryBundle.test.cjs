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
  return String(parsed.payload?.member?.bankNodeId ?? path.basename(file, '.json')).toLowerCase();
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
  const signedUnion = new Set(rootMembers);
  for (const file of envelopeFiles) {
    if (file === 'index.json') continue;
    signedUnion.add(memberKeyFromEnvelope(path.join(bundleDir, 'envelopes', file)));
  }
  const index = JSON.parse(fs.readFileSync(path.join(bundleDir, 'envelopes', 'index.json'), 'utf8'));
  const indexed = index.members.map(row => String(row.bankNodeId).toLowerCase());
  const actualEnvelopes = envelopeFiles.filter(file => file !== 'index.json');
  const envelopeMembers = actualEnvelopes.map(file => memberKeyFromEnvelope(path.join(bundleDir, 'envelopes', file)));
  assert.equal(new Set(rootMembers).size, rootMembers.length, 'duplicate root identifiers');
  assert.equal(new Set(indexed).size, indexed.length, 'duplicate indexed identifiers');
  assert.equal(index.memberCount, indexed.length);
  assert.deepEqual(envelopeMembers.sort(), [...indexed].sort(), 'envelope/index drift');
  for (const id of indexed) assert.ok(rootMembers.includes(id), 'orphan admission envelope: ' + id);
  const unmatched = rootMembers.filter(id => !indexed.includes(id)).sort();
  assert.deepEqual(unmatched, [
    'anz','bank-of-china','bdo','citibank-uganda','commonwealth-bank','deutsche-bank-deutdeff',
    'dfcu-uganda','eml-mutual','equity-uganda','hsbc-hong-kong','mizuho','mufg',
    'sbs-eswatini','standardchartered','stanlib','ubs','westpac'
  ].sort(), 'tracked unresolved admission evidence; reconcile before changing this list');
  assert.equal(signedUnion.size, rootMembers.length);
  assert.ok(manifestFiles.length > 0);
  assert.equal(signedUnion.has('capitec'), true);
  assert.equal(signedUnion.has('mercantile'), true);
});

test('gateway source does not describe pairing manifests as membership proof', () => {
  const source = fs.readFileSync(path.resolve(__dirname, '../src/index.ts'), 'utf8');
  assert.equal(source.includes('signed pairing manifest'), false);
  assert.equal(source.includes('PENDING_SIGNED_MANIFEST'), false);
});
