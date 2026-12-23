// Produce a clean, case-independent build input. Do not overlay the legacy
// partial Tools/ and tools/ snapshots or write back to the source registry.
const fs = require('node:fs');
const path = require('node:path');
const source = path.resolve(__dirname, '../../../config/usettl');
const dist = path.resolve(__dirname, '../dist');
const target = path.join(dist, 'usettl');
if (fs.lstatSync(source).isSymbolicLink()) throw Error('invalid registry root');
if (fs.existsSync(dist) && fs.lstatSync(dist).isSymbolicLink()) throw Error('invalid build root');
fs.mkdirSync(dist, { recursive: true });
const staged = fs.mkdtempSync(path.join(dist, '.registry-'));
function copy(dir) {
  for (const entry of fs.readdirSync(path.join(source, dir), { withFileTypes: true })) {
    const rel = path.join(dir, entry.name);
    if (entry.isDirectory()) {
      fs.mkdirSync(path.join(staged, rel));
      copy(rel);
    } else if (entry.isFile() && /\.(json|yaml|yml)$/.test(entry.name)) {
      fs.copyFileSync(path.join(source, rel), path.join(staged, rel));
    } else {
      throw Error('Unexpected registry entry ' + rel);
    }
  }
}
try {
  copy('');
  const roots = JSON.parse(fs.readFileSync(path.join(staged, 'member-bank-roots.json'), 'utf8')).members;
  if (!Array.isArray(roots) || !roots.length) throw Error('missing USETTL registry');
  for (const name of ['envelopes', 'pairing-manifests']) {
    if (!fs.readdirSync(path.join(staged, name)).length) throw Error('empty ' + name);
  }
  fs.rmSync(target, { recursive: true, force: true });
  fs.renameSync(staged, target);
} finally {
  fs.rmSync(staged, { recursive: true, force: true });
}
