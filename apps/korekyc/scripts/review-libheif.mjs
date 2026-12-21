import assert from 'node:assert/strict';
import { createHash } from 'node:crypto';
import { readFileSync, writeFileSync } from 'node:fs';
import { createRequire } from 'node:module';
import { resolve } from 'node:path';
import { fileURLToPath } from 'node:url';

const require = createRequire(import.meta.url);
const semver = require('semver');

export function compareRange(version, affectedText, patchedText) {
  assert.ok(semver.valid(version), 'Invalid observed version');
  const affected = affectedText.trim() ? semver.validRange(affectedText.replaceAll(',', ' ')) : null;
  const patched = patchedText.trim();
  const fixedVersion = semver.valid(patched);
  const fixedRange = patched ? semver.validRange(patched.replaceAll(',', ' ')) : null;
  const matchesAffectedRange = affected === null ? null : semver.satisfies(version, affected);
  const reportedFixedReleaseReached = fixedVersion ? semver.gte(version, fixedVersion) :
    fixedRange === null ? null : semver.satisfies(version, fixedRange);
  return { matchesAffectedRange, reportedFixedReleaseReached,
    rangeConflict: matchesAffectedRange === true ? reportedFixedReleaseReached === true : false };
}

function review() {
  const root = fileURLToPath(new URL('..', import.meta.url));
  const bytes = readFileSync(resolve(root, 'release/libheif-advisories-20260921.json'));
  const catalog = JSON.parse(bytes.toString('utf8').replace(/^\uFEFF/, ''));
  assert.equal(catalog.repository, 'strukturag/libheif');
  assert.equal(catalog.paginationComplete, true);
  const receipt = JSON.parse(readFileSync(resolve(root, 'release/container-verification.json'), 'utf8'));
  const version = receipt.smoke.nativeRuntime.sharp.heif;
  const rows = catalog.records.flatMap(record => record.vulnerabilities.map(item => ({
    id: record.ghsaId, url: record.url, severity: record.severity, package: item.package,
    affectedRange: item.vulnerable_version_range, patchedVersions: item.patched_versions,
    ...compareRange(version, item.vulnerable_version_range, item.patched_versions),
    packageScopeMissing: !item.package.name, withdrawnAt: record.withdrawnAt,
  })));
  const report = { schema: 'korekyc.libheif-advisory-comparison/v1',
    source: 'libheif-advisories-20260921.json', sourceSha256: createHash('sha256').update(bytes).digest('hex'),
    image: receipt.localImageId, version,
    normalization: 'Commas become conjunction spaces; a bare patched release is a reached-version threshold, not universal clearance',
    scope: 'VERSION_COMPARISON_ONLY_NOT_BUILD_OR_TRIGGER_APPLICABILITY',
    mitigation: receipt.smoke.heifDecoder ?? 'NOT_VERIFIED', riskAccepted: false, rows };
  writeFileSync(resolve(root, 'release/libheif-comparison-20260921.json'), `${JSON.stringify(report, null, 2)}\n`);
  process.stdout.write(`${JSON.stringify({ status: 'comparison saved', sourceSha256: report.sourceSha256,
    version, mitigation: report.mitigation })}\n`);
}

if (process.argv[1] && resolve(process.argv[1]) === fileURLToPath(import.meta.url)) review();