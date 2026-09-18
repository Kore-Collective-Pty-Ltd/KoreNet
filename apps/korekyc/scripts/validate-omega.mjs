import { spawnSync } from 'node:child_process';
import { readFileSync, readdirSync, mkdirSync, writeFileSync } from 'node:fs';
import { createHash, randomUUID } from 'node:crypto';
import { resolve, dirname, relative } from 'node:path';
import { fileURLToPath } from 'node:url';

const root = resolve(dirname(fileURLToPath(import.meta.url)), '..');
export function fingerprint() {
  const hash = createHash('sha256');
  function walk(directory) {
    for (const entry of readdirSync(directory, { withFileTypes: true }).sort((left, right) => left.name.localeCompare(right.name))) {
      const path = resolve(directory, entry.name);
      if (entry.isDirectory()) walk(path);
      else if (entry.isFile()) hash.update(relative(root, path).replaceAll('\\', '/')).update(readFileSync(path));
    }
  }
  for (const name of ['server', 'src', 'config', 'tests', 'scripts']) walk(resolve(root, name));
  for (const name of ['package.json', 'package-lock.json']) hash.update(readFileSync(resolve(root, name)));
  return hash.digest('hex');
}

export function validationOptions(args) {
  const options = { repeat: 10, parallel: 1 };
  const seen = new Set();
  for (let index = 0; index < args.length; index += 2) {
    const name = args[index];
    if (!['--repeat', '--parallel'].includes(name) || seen.has(name) || !/^[1-9]\d*$/.test(args[index + 1] || '')) {
      throw new Error('Use --repeat 1..20 and --parallel 1..40, each at most once.');
    }
    seen.add(name);
    const value = Number(args[index + 1]);
    if (value > (name === '--repeat' ? 20 : 40)) throw new Error('Validation workload exceeds its bound.');
    options[name.slice(2)] = value;
  }
  return options;
}

export function validateOmega(args = process.argv.slice(2)) {
const { repeat, parallel } = validationOptions(args);
const sourceSha256 = fingerprint();
const correlationId = randomUUID();
const report = { schemaVersion: 1, mode: 'OMEGA_FULL', profile: 'OMEGAFINAL', correlationId,
  sourceSha256, startedAt: new Date().toISOString(), repeatCount: repeat,
  parallelWorkerLimit: parallel, workerType: 'isolated-node-test-file-process', runs: [],
  productionExecuted: false, liveProviderValidated: false, deploymentPerformed: false };
const files = readdirSync(resolve(root, 'server')).filter(name => name.endsWith('.test.mjs')).sort().map(name => `server/${name}`);
report.testFileCount = files.length;
report.maximumConcurrentTestFiles = Math.min(parallel, files.length);
for (let iteration = 1; iteration <= repeat; iteration++) {
  if (fingerprint() !== sourceSha256) throw new Error('Source changed during validation; start a new validation run.');
  const startedAt = new Date().toISOString();
  const result = spawnSync(process.execPath, ['--test', `--test-concurrency=${parallel}`, '--test-reporter=tap', ...files], { cwd: root, encoding: 'utf8', timeout: 120000, maxBuffer: 16 * 1024 * 1024 });
  const output = `${result.stdout || ''}${result.stderr || ''}`;
  const tests = Number(output.match(/^# tests (\d+)$/m)?.[1] || 0);
  const failed = Number(output.match(/^# fail (\d+)$/m)?.[1] ?? -1);
  const passed = result.status === 0 && tests > 0 && failed === 0 && fingerprint() === sourceSha256;
  report.runs.push({ iteration, startedAt, completedAt: new Date().toISOString(), tests, failed,
    status: passed ? 'PASS' : 'FAIL', outputSha256: createHash('sha256').update(output).digest('hex') });
  process.stdout.write(`${JSON.stringify({ correlationId, iteration, status: passed ? 'PASS' : 'FAIL', tests })}\n`);
  if (!passed) { process.exitCode = 1; break; }
}
report.completedAt = new Date().toISOString();
report.status = report.runs.length === repeat && report.runs.every(run => run.status === 'PASS') ? 'PASS' : 'FAIL';
mkdirSync(resolve(root, 'release'), { recursive: true });
writeFileSync(resolve(root, 'release/omega-validation.json'), `${JSON.stringify(report, null, 2)}\n`);
if (report.status !== 'PASS') process.exitCode = 1;
return report;
}

if (process.argv[1] && resolve(process.argv[1]) === fileURLToPath(import.meta.url)) validateOmega();