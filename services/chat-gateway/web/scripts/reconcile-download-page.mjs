// Keep the /download page consistent with what the image actually carries.
//
// The installers are gitignored, so a clean checkout builds an image with no
// binaries while the page still advertises them - those links 404 in
// production. Rather than failing the build (which would block every unrelated
// chat-gateway deploy) or shipping dead links, this rewrites the page to match
// reality: entries whose file is absent are removed, and if nothing is present
// the page says so plainly.
import { existsSync, readFileSync, readdirSync, writeFileSync } from 'node:fs';
import { dirname, join } from 'node:path';
import { fileURLToPath } from 'node:url';

const here = dirname(fileURLToPath(import.meta.url));
const distDownload = join(here, '..', 'dist', 'download');
const indexPath = join(distDownload, 'index.html');

if (!existsSync(indexPath)) {
  console.log('[download] no dist/download/index.html - nothing to reconcile.');
  process.exit(0);
}

const present = new Set(readdirSync(distDownload));
let html = readFileSync(indexPath, 'utf8');

const referenced = [
  ...new Set([...html.matchAll(/(?:href|src)="[^"]*\/download\/([^"]+)"/g)].map((m) => m[1])),
].filter((n) => n && n !== 'index.html');

const missing = referenced.filter((n) => !present.has(n));

console.log(`[download] referenced : ${referenced.join(', ') || '(none)'}`);
console.log(`[download] present    : ${[...present].filter((f) => f !== 'index.html').join(', ') || '(none)'}`);

if (!missing.length) {
  console.log('[download] OK: every advertised artifact is present.');
  process.exit(0);
}

// Drop any block containing a link to a missing artifact. Anchors are removed
// outright so nothing renders as a clickable dead link.
for (const name of missing) {
  const anchor = new RegExp(`<a\\b[^>]*href="[^"]*\\/download\\/${name.replace(/[.*+?^${}()|[\]\\]/g, '\\$&')}"[^>]*>.*?<\\/a>`, 'gis');
  html = html.replace(anchor, '');
}

if (![...present].some((f) => f !== 'index.html')) {
  html = html.replace(
    /<body([^>]*)>/i,
    `<body$1>\n<p data-generated="no-builds">No desktop or mobile builds are published for this release yet.</p>`
  );
}

writeFileSync(indexPath, html);
console.warn(
  `[download] reconciled: removed ${missing.length} dead link(s) (${missing.join(', ')}). ` +
  `Publish signed artifacts into web/public/download to advertise them.`
);
