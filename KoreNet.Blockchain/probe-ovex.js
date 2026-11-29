const { execSync } = require('child_process');
const raw = execSync('kubectl get secret ovex-credentials -n default -o json', { maxBuffer: 1 << 24 }).toString();
const o = JSON.parse(raw);
for (const [k, v] of Object.entries(o.data)) {
  const t = Buffer.from(v, 'base64').toString();
  console.log('KEY', k, 'len', t.length);
  const parts = t.split('.');
  if (parts.length === 3) {
    try {
      const p = JSON.parse(Buffer.from(parts[1], 'base64url').toString());
      console.log('  payload:', JSON.stringify(p));
    } catch (e) { console.log('  jwt payload unreadable'); }
  } else {
    console.log('  prefix:', t.slice(0, 24));
  }
}
