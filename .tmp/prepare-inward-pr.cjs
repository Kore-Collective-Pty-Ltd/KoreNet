const fs = require('node:fs');
const path = require('node:path');
const os = require('node:os');
const cp = require('node:child_process');
const assert = require('node:assert/strict');
const root = 'C:/Code/korenetnew';
const env = { ...process.env };
delete env.GIT_INDEX_FILE;
const git = (...args) => cp.execFileSync('git', ['-C', root, ...args], { env, maxBuffer: 100 * 1024 * 1024 });
const base = git('rev-parse', 'origin/main').toString().trim();
const candidate = fs.mkdtempSync(path.join(os.tmpdir(), 'inward-webhook-pr-'));
const archive = path.join(candidate, 'source.tar');
fs.writeFileSync(archive, git('archive', base, 'Tools/runbook-executor', 'config/runbooks', 'services/inward-confirmation-ingestor', 'deploy/inward-confirmation-ingestor', 'services/crm-portal/app.py'));
cp.execFileSync('tar', ['-xf', archive, '-C', candidate]);
fs.unlinkSync(archive);
const files = [
  'services/inward-confirmation-ingestor/ici/app.py',
  'services/inward-confirmation-ingestor/ici/models.py',
  'services/inward-confirmation-ingestor/ici/parsers.py',
  'services/inward-confirmation-ingestor/ici/service.py',
  'services/inward-confirmation-ingestor/tests/test_ack_endpoints.py',
  'services/inward-confirmation-ingestor/tests/test_parsers.py',
  'services/inward-confirmation-ingestor/tests/test_uetr_validation.py',
  'services/inward-confirmation-ingestor/WEBHOOK_HANDOVER.md',
  'services/inward-confirmation-ingestor/DEPLOYMENT_PROPOSAL.md',
  'Tools/runbook-executor/src/inwardIngestorRolloutRunbook.ts',
  'Tools/runbook-executor/src/inwardIngestorRolloutRunbook.test.ts',
  'config/runbooks/RB-INWARD-CONFIRMATION-INGESTOR-ROLLOUT-001.yaml',
];
for (const file of files) {
  const target = path.join(candidate, file);
  const previous = fs.existsSync(target) ? fs.readFileSync(target) : undefined;
  let content = fs.readFileSync(path.join(root, file));
  if (previous) {
    const eol = previous.includes(Buffer.from('\r\n')) ? '\r\n' : '\n';
    content = Buffer.from(content.toString('utf8').replace(/\r\n/g, '\n').replace(/\n/g, eol));
  }
  fs.mkdirSync(path.dirname(target), { recursive: true });
  fs.writeFileSync(target, content);
}
function once(text, anchor, replacement) {
  assert.equal(text.split(anchor).length, 2, `Expected unique anchor: ${anchor}`);
  return text.replace(anchor, replacement);
}
const indexPath = 'Tools/runbook-executor/src/index.ts';
const original = fs.readFileSync(path.join(candidate, indexPath), 'utf8');
const work = fs.readFileSync(path.join(root, indexPath), 'utf8').replace(/\r\n/g, '\n');
let source = original.replace(/\r\n/g, '\n');
assert.ok(!source.includes('INWARD_INGESTOR_ROLLOUT_RUNBOOK_ID'), 'Handler already on base; re-evaluate');
const importBlock = "import {\n  dispatchInwardIngestorRolloutRunbook,\n  INWARD_INGESTOR_ROLLOUT_RUNBOOK_ID,\n} from './inwardIngestorRolloutRunbook';\n";
assert.ok(work.includes(importBlock));
source = once(source, "} from './portalDeploymentRolloutRunbook';\n", "} from './portalDeploymentRolloutRunbook';\n" + importBlock);
const registrationStart = work.indexOf('  {\n    runbookId: INWARD_INGESTOR_ROLLOUT_RUNBOOK_ID,');
assert.ok(registrationStart > 0);
const registrationEnd = work.indexOf('\n  },', registrationStart) + '\n  },'.length;
const registration = work.slice(registrationStart, registrationEnd) + '\n';
source = once(source, '  {\n    runbookId: CRM_PORTAL_ROLLOUT_RUNBOOK_ID,', registration + '  {\n    runbookId: CRM_PORTAL_ROLLOUT_RUNBOOK_ID,');
const branchAnchor = '    } else if (runbookId === MICROSOFT_FABRIC_POSTGRES_ROLLOUT_RUNBOOK_ID) {';
const branchStart = work.indexOf('    } else if (runbookId === INWARD_INGESTOR_ROLLOUT_RUNBOOK_ID) {');
const branchEnd = work.indexOf(branchAnchor, branchStart);
assert.ok(branchStart > 0 && branchEnd > branchStart);
source = once(source, branchAnchor, work.slice(branchStart, branchEnd) + branchAnchor);
fs.writeFileSync(path.join(candidate, indexPath), original.includes('\r\n') ? source.replace(/\n/g, '\r\n') : source);
files.push(indexPath);
const dockerPath = 'Tools/runbook-executor/Dockerfile';
const docker = fs.readFileSync(path.join(candidate, dockerPath), 'utf8');
const copy = 'COPY config/runbooks/RB-INWARD-CONFIRMATION-INGESTOR-ROLLOUT-001.yaml /payload/config/runbooks/RB-INWARD-CONFIRMATION-INGESTOR-ROLLOUT-001.yaml';
const normalized = once(docker.replace(/\r\n/g, '\n'), 'FROM scratch AS runtime-payload-3\n', 'FROM scratch AS runtime-payload-3\n' + copy + '\n');
fs.writeFileSync(path.join(candidate, dockerPath), docker.includes('\r\n') ? normalized.replace(/\n/g, '\r\n') : normalized);
files.push(dockerPath);
fs.symlinkSync(path.join(root, 'Tools/runbook-executor/node_modules'), path.join(candidate, 'Tools/runbook-executor/node_modules'), 'junction');
const manifest = { base, candidate, files, branch: 'feat/inward-webhooks-rollout-20260912' };
fs.writeFileSync(path.join(root, '.tmp/inward-pr-candidate.json'), JSON.stringify(manifest, null, 2));
console.log(JSON.stringify(manifest, null, 2));