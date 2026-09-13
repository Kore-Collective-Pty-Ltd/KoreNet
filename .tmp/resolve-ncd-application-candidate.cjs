const fs = require('node:fs');
const path = require('node:path');
const cp = require('node:child_process');
const assert = require('node:assert/strict');

const root = 'C:/Users/BRYANM~1/AppData/Local/Temp/ncd-application-candidate-j2Edyp';
const repo = path.resolve(__dirname, '..');
const report = JSON.parse(fs.readFileSync(path.join(root, 'report.json'), 'utf8'));
const selections = {
  'services/ncd-portal/app.py': ['local', 'local', 'local', 'local', 'local'],
  'services/ncd-portal/ncd_update_guard.py': ['local', 'local', 'main', 'main', 'main'],
  'services/ncd-portal/_portal.js': ['local'],
  'services/ncd-portal/_portal_runtime.js': ['local'],
  'tests/test_ncd_single_instrument_isolation.py': ['local', 'local'],
  'tests/test_ncd_portal_html.py': ['local'],
};
const environment = { ...process.env };
delete environment.GIT_INDEX_FILE;
delete environment.PYTHONPATH;
const git = (...args) => cp.execFileSync('git', args, { cwd: repo, env: environment, maxBuffer: 64 * 1024 * 1024 });
const head = git('rev-parse', 'HEAD');
const index = git('ls-files', '--stage', '-z');
const snapshot = fs.mkdtempSync(path.join(root, 'resolved-snapshot-'));
const archive = path.join(root, 'resolved-source.zip');
git('archive', '--format=zip', '--output=' + archive, report.base,
  'services/ncd-portal', 'services/shared', 'korenet_infrastructure',
  'tests/test_ncd_single_instrument_isolation.py', 'tests/test_ncd_rollback_api.py', 'tests/test_ncd_portal_html.py');
cp.execFileSync('tar', ['-xf', archive, '-C', snapshot]);
const pattern = /^<<<<<<< current-main\r?\n([\s\S]*?)^=======\r?\n([\s\S]*?)^>>>>>>> local-ncd\r?\n/gm;
for (const file of [...report.merged, ...report.conflicts]) {
  const content = fs.readFileSync(path.join(root, 'candidate', file), 'utf8');
  const choices = selections[file] || [];
  let count = 0;
  const resolved = content.replace(pattern, (_block, main, local) => {
    assert(count < choices.length, 'Unexpected conflict in ' + file);
    return choices[count++] === 'main' ? main : local;
  });
  assert.equal(count, choices.length, 'Conflict count changed: ' + file);
  assert(!/^(?:<<<<<<< current-main|=======|>>>>>>> local-ncd)\r?$/m.test(resolved), 'Unresolved marker: ' + file);
  fs.writeFileSync(path.join(snapshot, file), resolved);
}
const guard = fs.readFileSync(path.join(snapshot, 'services/ncd-portal/ncd_update_guard.py'), 'utf8');
assert(guard.includes('def transition_evidence_mapping('));
assert(guard.includes('def invalidate_stale_evidence_mapping('));
assert(guard.includes('def _failed_checks('));
assert(guard.includes('"cusipMatchesIsin": identifier_fields_unchanged or bool(results["cusipMatchesIsin"])'));
const app = fs.readFileSync(path.join(snapshot, 'services/ncd-portal/app.py'), 'utf8');
for (const marker of ['def api_evidence_mapping(', 'input_errors = save_input_errors(data)', 'async function ncdSaveResponse(', 'invalidate_stale_evidence_mapping(target_after)']) {
  assert(app.includes(marker), 'Feature omitted: ' + marker);
}
const selection = 'test_ncd_single_instrument_isolation or mapping or save_error_formatter or registry_save_preserves or complete_embedded or failed_identifier_search or invalid_input_is or pre_save_validation or save_failures_have_contract or malformed_save or guard_failure_returns or database_failure_is or save_success_preserves or rejected_save_never or publication_follows_commit or index_failure_reports';
const tests = cp.spawnSync('C:/Python313/python.exe', ['-m', 'pytest',
  'tests/test_ncd_single_instrument_isolation.py', 'tests/test_ncd_rollback_api.py', 'tests/test_ncd_portal_html.py',
  '--noconftest', '-o', 'addopts=', '-q', '--tb=short', '-k', selection,
  '--junitxml=' + path.join(root, 'resolved-tests.xml')], { cwd: snapshot, env: environment, stdio: 'inherit' });
assert.equal(tests.status, 0, 'Merged candidate regressions failed');
assert.deepEqual(git('rev-parse', 'HEAD'), head);
assert.deepEqual(git('ls-files', '--stage', '-z'), index);
const result = { base: report.base, snapshot, conflictBlocksResolved: 15, tested: true, published: false, deployed: false };
fs.writeFileSync(path.join(root, 'resolved-report.json'), JSON.stringify(result, null, 2));
console.log(JSON.stringify(result, null, 2));