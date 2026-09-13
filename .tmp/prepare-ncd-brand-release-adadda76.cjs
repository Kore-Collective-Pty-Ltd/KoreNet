const fs = require('node:fs');
const cp = require('node:child_process');
const os = require('node:os');
const path = require('node:path');
const assert = require('node:assert/strict');
const env = {...process.env};
delete env.GIT_INDEX_FILE;
const git = (...args) => cp.execFileSync('git', args, {env, maxBuffer: 64 * 1024 * 1024});
const base = git('rev-parse', 'origin/main').toString().trim();
const directory = fs.mkdtempSync(path.join(os.tmpdir(), 'ncd-brand-release-'));
const snapshot = path.join(directory, 'snapshot');
fs.cpSync('C:/Users/BryanMaiden/AppData/Local/Temp/ncd-followup-bvgp5d/snapshot', snapshot, {recursive: true});
const roots = ['services/ncd-portal', 'services/shared', 'korenet_infrastructure', 'assets/branding',
  'tests/test_ncd_portal_html.py', 'tests/test_ncd_rollback_api.py',
  'tests/test_ncd_single_instrument_isolation.py', 'tests/test_ecosystem_control_center.py',
  '.github/workflows/deploy-ncd-portal.yml'];
const archive = path.join(directory, 'main.tar');
git('archive', '--format=tar', `--output=${archive}`, base, '--', ...roots);
cp.execFileSync('tar', ['-xf', archive, '-C', snapshot]);
assert.match(base, /^[a-f0-9]{40}$/);
const state = {base, directory, snapshot, files: ['services/ncd-portal/app.py', 'services/ncd-portal/Dockerfile', 'tests/test_ncd_portal_html.py']};
fs.writeFileSync('.tmp/ncd-brand-release-adadda76.json', JSON.stringify(state, null, 2));
console.log(JSON.stringify(state));