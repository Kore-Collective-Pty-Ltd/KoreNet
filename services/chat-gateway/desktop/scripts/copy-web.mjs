// Copy the built web SPA (../web/dist) into ./web so the packaged desktop app
// has an offline fallback bundled. Run `npm run build` in ../web first.
import { cpSync, existsSync, mkdirSync, rmSync } from 'node:fs';
import { dirname, join } from 'node:path';
import { fileURLToPath } from 'node:url';

const here = dirname(fileURLToPath(import.meta.url));
const src = join(here, '..', '..', 'web', 'dist');
const dest = join(here, '..', 'web');

if (!existsSync(src)) {
  console.error(`[copy-web] SPA build not found at ${src}. Run: (cd ../../web && npm run build)`);
  process.exit(1);
}
rmSync(dest, { recursive: true, force: true });
mkdirSync(dest, { recursive: true });
cpSync(src, dest, { recursive: true });
console.log(`[copy-web] copied ${src} -> ${dest}`);
