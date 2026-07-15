// Copies the sovereign Benjii Prime persona markdown from the repo's
// .github/agents/ into the app's config/ folder so it ships inside the packaged
// asar (config/** is in electron-builder's files). The runtime loader reads the
// dev repo path first and falls back to this bundled copy in the installed app.
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const scriptDir = path.dirname(fileURLToPath(import.meta.url));
const appDir = path.resolve(scriptDir, '..');
const repoRoot = path.resolve(appDir, '..', '..');
const src = path.join(repoRoot, '.github', 'agents', 'benjii-prime.agent.md');
const destDir = path.join(appDir, 'config');
const dest = path.join(destDir, 'benjii-prime.agent.md');

if (fs.existsSync(src)) {
  fs.mkdirSync(destDir, { recursive: true });
  fs.copyFileSync(src, dest);
  console.log(`bundled persona -> config/benjii-prime.agent.md (${fs.statSync(dest).size} bytes)`);
} else if (fs.existsSync(dest)) {
  console.log('persona source not found in repo; keeping existing bundled config/benjii-prime.agent.md');
} else {
  console.warn('WARNING: no persona source and no bundled copy; app will fall back to the built-in default persona');
}
