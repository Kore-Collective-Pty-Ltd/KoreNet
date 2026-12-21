const path = require('path');
process.env.NODE_DESK_USETTL_DIR = path.resolve('Tools/mcp-sovereign-gateway-server/config/usettl');
process.env.NODE_DESK_REGISTRY_DIR = path.resolve('Tools/mcp-sovereign-gateway-server/config/usettl/pairing-manifests');
const { loadUsettlRegistry } = require('./Tools/mcp-sovereign-gateway-server/dist/index.js');
const r = loadUsettlRegistry();
const counts = { roots: 0, envelope: 0, ksscp: 0, pairingOnly: 0 };
for (const m of r.members.values()) {
  const s = m.sources || [];
  if (s.includes('member-bank-roots')) counts.roots++;
  if (s.includes('signed-member-envelope')) counts.envelope++;
  if (s.includes('ksscp-trust-registry-export')) counts.ksscp++;
  if (s.length === 1 && s[0] === 'pairing-manifest-candidate') counts.pairingOnly++;
}
console.log(JSON.stringify({ members: r.members.size, counts, pairingManifests: r.pairingManifests }, null, 2));
process.exit(0);
