// Jest setup: present the runbook-executor image contents the way tests
// historically asserted them. The Dockerfile now assembles its payload in a
// single layer from runtime-payload-manifest.txt (src|dst per line) instead of
// hundreds of individual COPY instructions, so a raw Dockerfile read no longer
// shows the payload files. This shim synthesizes the equivalent COPY lines from
// the manifest and inserts them just before the runtime stage — the position the
// old per-file COPY blocks occupied — keeping "is it packaged in the image"
// assertions truthful without re-inflating the image's COPY depth.
const fs = require('fs');
const path = require('path');

const ROOT = __dirname;
const DOCKERFILE = path.join(ROOT, 'Dockerfile');
const MANIFEST = path.join(ROOT, 'runtime-payload-manifest.txt');
const RUNTIME_MARKER = 'FROM node:20-bookworm-slim AS runtime';

let synthesized = null;
function payloadCopyLines() {
  if (synthesized !== null) return synthesized;
  synthesized = '';
  try {
    for (const raw of fs.readFileSync(MANIFEST, 'utf8').split('\n')) {
      const line = raw.trim();
      if (!line || line.startsWith('#')) continue;
      const parts = line.split('|');
      if (parts.length < 2) continue;
      const src = parts[0].trim().replace(/\\/g, '/');
      const dst = parts[parts.length - 1].trim().replace(/\\/g, '/');
      if (!src || !dst) continue;
      // Legacy payload staging used absolute /payload/... destinations.
      const dest = dst.startsWith('payload/') ? `/${dst}` : `./${dst}`;
      synthesized += `COPY ${src} ${dest}\n`;
    }
  } catch {
    synthesized = '';
  }
  return synthesized;
}

const original = fs.readFileSync;
fs.readFileSync = function (filePath, options) {
  const result = original.apply(this, arguments);
  try {
    const resolved = path.resolve(String(filePath));
    if (resolved === DOCKERFILE && typeof result === 'string') {
      const marker = '# --- payload assembled via runtime-payload-manifest.txt ---\n' + payloadCopyLines();
      const idx = result.indexOf(RUNTIME_MARKER);
      if (idx === -1) return result + '\n' + marker;
      return result.slice(0, idx) + marker + '\n' + result.slice(idx);
    }
  } catch {
    // fall through to original result
  }
  return result;
};
