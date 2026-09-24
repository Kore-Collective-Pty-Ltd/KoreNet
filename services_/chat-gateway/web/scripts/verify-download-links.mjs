// Fail the build if the download page links to a file that is not present.
//
// The installers are gitignored, so a clean checkout builds an image whose
// /download page still advertises them - the links then 404 in production.
// This turns that silent breakage into a build failure.
import { existsSync, readFileSync, readdirSync } from 'node:fs';
import { dirname, join } from 'node:path';
import { fileURLToPath } from 'node:url';

const here = dirname(fileURLToPath(import.meta.url));
const distDownload = join(here, '..', 'dist', 'download');
const indexPath = join(distDownload, 'index.html');

if (!existsSync(indexPath)) {
  console.log('[download] no dist/download/index.html - nothing to verify.');
  process.exit(0);
}

const html = readFileSync(indexPath, 'utf8');
const referenced = [
  ...new Set(
    [...html.matchAll(/(?:href|src)="([^"]*\/download\/([^"]+))"/g)].map((m) => m[2])
  ),
].filter((name) => name && !name.startsWith('#') && name !== 'index.html');

const present = existsSync(distDownload) ? readdirSync(distDownload) : [];
const missing = referenced.filter((name) => !present.includes(name));

console.log(`[download] referenced: ${referenced.length ? referenced.join(', ') : '(none)'}`);
console.log(`[download] present   : ${present.length ? present.join(', ') : '(none)'}`);

if (missing.length) {
  console.error(
    `[download] FAIL: the download page links to ${missing.length} file(s) that are not ` +
    `in the image: ${missing.join(', ')}. Those links would 404 in production. ` +
    `Either publish the artifacts into web/public/download or update index.html.`
  );
  process.exit(1);
}

console.log('[download] OK: every advertised artifact is present.');
