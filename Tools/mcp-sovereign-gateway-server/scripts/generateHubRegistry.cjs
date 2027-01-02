#!/usr/bin/env node
// Deterministically derives src/generated/hubRegistry.ts from config/fleet/mcp-hub.json.
// `--check` fails (exit 1) when the committed output differs from the canonical source.
const { createHash } = require('node:crypto');
const fs = require('node:fs');
const path = require('node:path');

const ROOT = path.resolve(__dirname, '..', '..', '..');
const SOURCE = path.join(ROOT, 'config', 'fleet', 'mcp-hub.json');
const TARGET = path.resolve(__dirname, '..', 'src', 'generated', 'hubRegistry.ts');

function render(text) {
  const normalised = text.replace(/^\uFEFF/, '').replace(/\r\n/g, '\n');
  const hub = JSON.parse(normalised);
  if (typeof hub.version !== 'string' || !hub.version || !Array.isArray(hub.servers)) {
    throw new Error('Invalid registry: version and servers are required');
  }
  const seen = new Set();
  const byKey = new Map(hub.servers.map(s => [s.key, s]));
  const entries = hub.servers.map(s => {
    if (!/^[a-z0-9][a-z0-9-]{0,59}$/.test(s.key)) throw new Error(`Invalid registry key: ${s.key}`);
    if (seen.has(s.key)) throw new Error(`Duplicate registry key: ${s.key}`);
    seen.add(s.key);
    if (typeof s.deployed !== 'boolean') throw new Error(`${s.key}: deployed must be a boolean`);
    for (const flag of ['retired', 'apiInvoke']) {
      if (s[flag] !== undefined && typeof s[flag] !== 'boolean') throw new Error(`${s.key}: ${flag} must be a boolean`);
    }
    if (s.tier !== 'Read' && s.tier !== 'WriteGated') throw new Error(`${s.key}: invalid tier`);
    const entry = { key: s.key, kind: s.kind, tier: s.tier, declaredDeployed: s.deployed };
    if (s.retired === true) {
      if (s.deployed || byKey.get(s.replacedBy)?.deployed !== true) {
        throw new Error(`${s.key}: retired entries must be undeployed and name a deployed replacement`);
      }
      entry.retired = true;
      entry.replacedBy = s.replacedBy;
    }
    if (s.clusterUrl !== undefined) {
      const url = new URL(s.clusterUrl);
      if (url.protocol !== 'http:' || !url.hostname.endsWith('.svc.cluster.local') || url.username || url.search) {
        throw new Error(`${s.key}: clusterUrl must be an in-cluster http URL`);
      }
      entry.clusterUrl = s.clusterUrl;
    }
    return entry;
  });
  const digest = createHash('sha256').update(normalised, 'utf8').digest('hex');
  return [
    '// GENERATED from config/fleet/mcp-hub.json by scripts/generateHubRegistry.cjs. Do not edit.',
    'export interface HubEntry {',
    '  readonly key: string;',
    '  readonly kind: string;',
    "  readonly tier: 'Read' | 'WriteGated';",
    '  readonly declaredDeployed: boolean;',
    '  readonly retired?: boolean;',
    '  readonly replacedBy?: string;',
    '  readonly clusterUrl?: string;',
    '}',
    `export const HUB_REGISTRY_VERSION = ${JSON.stringify(hub.version)};`,
    `export const HUB_REGISTRY_DIGEST = '${digest}';`,
    'export const HUB_REGISTRY: readonly HubEntry[] = [',
    ...entries.map(e => `  ${JSON.stringify(e)},`),
    '];',
    '',
  ].join('\n');
}

function main(argv) {
  const expected = render(fs.readFileSync(SOURCE, 'utf8'));
  if (argv.includes('--check')) {
    const actual = fs.existsSync(TARGET) ? fs.readFileSync(TARGET, 'utf8').replace(/\r\n/g, '\n') : '';
    if (actual !== expected) {
      console.error('Registry drift: run `npm run registry:generate` and commit src/generated/hubRegistry.ts');
      process.exit(1);
    }
    return;
  }
  fs.mkdirSync(path.dirname(TARGET), { recursive: true });
  fs.writeFileSync(TARGET, expected);
}

if (require.main === module) main(process.argv.slice(2));
module.exports = { render };
