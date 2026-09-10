import { execFile } from 'node:child_process';
import { lstat, readFile, realpath, mkdir, writeFile } from 'node:fs/promises';
import * as path from 'node:path';
import { randomUUID } from 'node:crypto';
import { XMLParser } from 'fast-xml-parser';

type Finding = { file: string; line: number; rule: string; classification: 'MISSING_REFERENCE' | 'REVIEW_REQUIRED' | 'UNREADABLE'; reference?: string };
const sourceExtensions = new Set(['.cs', '.csproj', '.fsproj', '.py', '.ts', '.tsx', '.js', '.jsx', '.go', '.kt', '.java', '.yaml', '.yml']);
const excluded = /(^|\/)(node_modules|vendor|dist|build|bin|obj|artifacts|deliverables|_publish|\.git|\.venv|venv|coverage)(\/|$)/i;
const testPath = /(^|\/)(tests?|__tests__|fixtures|mocks)(\/|$)|\.(test|spec)\./i;

export function reviewMarkers(file: string, text: string): Finding[] {
  if (testPath.test(file)) return [];
  const findings: Finding[] = [];
  const patterns = [
    { rule: 'EXPLICIT_NOT_IMPLEMENTED', pattern: /throw\s+new\s+(?:NotImplementedException|NotSupportedException)\s*\(|raise\s+NotImplementedError\b/ },
    { rule: 'PLACEHOLDER_OR_TODO', pattern: /\b(?:TODO|FIXME|IMPLEMENT_ME|NOT_IMPLEMENTED|REGISTRATION-ONLY|REGISTERED-DISABLED)\b/ },
    { rule: 'STUB_DECLARATION', pattern: /\b(?:placeholder|stubbed|not yet implemented|dummy implementation)\b/i },
  ];
  text.split(/\r?\n/).forEach((line, index) => {
    for (const item of patterns) if (item.pattern.test(line)) findings.push({ file, line: index + 1, rule: item.rule, classification: 'REVIEW_REQUIRED' });
  });
  return findings;
}

export function projectReferences(text: string): string[] {
  const parsed: unknown = new XMLParser({ ignoreAttributes: false, attributeNamePrefix: '@_' }).parse(text);
  const refs: string[] = [];
  const visit = (value: unknown) => {
    if (Array.isArray(value)) { value.forEach(visit); return; }
    if (!value || typeof value !== 'object') return;
    for (const [key, entry] of Object.entries(value)) {
      if (key === 'ProjectReference') {
        for (const reference of Array.isArray(entry) ? entry : [entry]) {
          if (reference && typeof reference === 'object' && typeof reference['@_Include'] === 'string') refs.push(reference['@_Include']);
        }
      } else visit(entry);
    }
  };
  visit(parsed);
  return refs;
}

async function gitFiles(root: string): Promise<string[]> {
  return new Promise((resolve, reject) => execFile('git', ['ls-files', '-z'], { cwd: root, timeout: 30000, maxBuffer: 32 * 1024 * 1024 }, (error, stdout) => {
    if (error) reject(new Error('Repository audit requires a readable Git checkout'));
    else resolve(stdout.split('\0').filter(Boolean));
  }));
}

export async function auditRepository(root: string) {
  const canonicalRoot = await realpath(root);
  const files = await gitFiles(canonicalRoot);
  const tracked = new Set(files.map(file => file.replace(/\\/g, '/')));
  const findings: Finding[] = [];
  const skipped: Array<{ file: string; reason: string }> = [];
  let scanned = 0;
  for (const file of files) {
    if (excluded.test(file) || !sourceExtensions.has(path.extname(file).toLowerCase())) continue;
    const absolute = path.resolve(canonicalRoot, file);
    try {
      const info = await lstat(absolute);
      const resolved = await realpath(absolute);
      if (info.isSymbolicLink() || !resolved.startsWith(canonicalRoot + path.sep) || !info.isFile() || info.size > 2 * 1024 * 1024) {
        skipped.push({ file, reason: 'Symlink, non-file, outside checkout or over 2 MiB' }); continue;
      }
      const text = await readFile(absolute, 'utf8');
      scanned++;
      findings.push(...reviewMarkers(file, text));
      if (['.csproj', '.fsproj'].includes(path.extname(file))) {
        for (const reference of projectReferences(text)) {
          if (/[$*?%]/.test(reference)) { skipped.push({ file, reason: 'Dynamic project reference requires MSBuild evaluation' }); continue; }
          const target = path.resolve(path.dirname(absolute), reference.replace(/\\/g, '/'));
          const relative = path.relative(canonicalRoot, target).replace(/\\/g, '/');
          if (!tracked.has(relative)) {
            findings.push({ file, line: Math.max(1, text.slice(0, text.indexOf(reference)).split('\n').length), rule: 'PROJECT_REFERENCE_NOT_TRACKED', classification: 'MISSING_REFERENCE', reference: relative });
          }
        }
      }
    } catch {
      findings.push({ file, line: 1, rule: 'SOURCE_READ_OR_PARSE_FAILED', classification: 'UNREADABLE' });
    }
  }
  const summary = Object.fromEntries(['MISSING_REFERENCE', 'REVIEW_REQUIRED', 'UNREADABLE'].map(classification => [classification, findings.filter(item => item.classification === classification).length]));
  return { auditId: randomUUID(), generatedAt: new Date().toISOString(), scope: 'Tracked source files in the supplied checkout',
    limitations: ['Working tree contents, not a clean committed build', 'Untracked files and generated/output directories excluded', 'Keyword matches are review candidates, not proof of nonfunctional code', 'Project references may be conditional or externally provisioned; missing means absent from tracked checkout', 'No live availability, credential, financial or deployment claims'],
    trackedFileCount: files.length, scannedFileCount: scanned, summary, skipped, findings };
}

export async function writeAudit(root: string) {
  const report = await auditRepository(root);
  const directory = path.join(root, 'artifacts', 'engineering-audit');
  await mkdir(directory, { recursive: true });
  const filename = path.join(directory, `repository-${report.auditId}.json`);
  await writeFile(filename, JSON.stringify(report, null, 2), { flag: 'wx', mode: 0o600 });
  return { reportPath: filename, ...report };
}

if (require.main === module) {
  writeAudit(process.argv[2] ?? process.cwd()).then(report => {
    process.stdout.write(JSON.stringify({ reportPath: report.reportPath, scannedFileCount: report.scannedFileCount, summary: report.summary, skippedCount: report.skipped.length }) + '\n');
  }).catch(error => {
    process.stderr.write(JSON.stringify({ severity: 'HIGH', source: 'bob-repository-audit', message: error instanceof Error ? error.message : 'Audit failed' }) + '\n');
    process.exitCode = 1;
  });
}