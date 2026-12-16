import { createHash } from 'node:crypto';
import { OMEGA_CATALOGUE, MQSGA_GATE_TEMPLATE, CATALOGUE_SOURCE, GATE_SOURCE } from './omegaCatalogue.js';

const PORTAL = 'https://omega-portal.korenet.cloud';
const SOVEREIGN_API = 'https://api.korenet.cloud';
const PROFILE_PATH = '/health/sovereign-tier';
const SOVEREIGN_PROFILE_SOURCE = 'KoreNet.API/Services/SovereignTierService.cs';
const SOVEREIGN_MODES = [
  { key: 'QUANTUM_MASTER_SOVEREIGN', name: 'quantum-master-sovereign' },
  { key: 'QUANTUM_SOVEREIGN', name: 'quantum-sovereign' },
  { key: 'APEX_ELITE', name: 'apex-elite' },
  { key: 'ETERNAL', name: 'eternal' },
  { key: 'SUPREME', name: 'supreme' },
  { key: 'OMEGA777_ENABLED', name: 'omega777' },
] as const;
function sovereignProfileRequirements() {
  return {
    source: SOVEREIGN_PROFILE_SOURCE,
    classification: 'CONFIGURATION_MODES_NOT_CAPABILITY_IDS',
    modes: SOVEREIGN_MODES.map(mode => ({ ...mode, deploymentState: 'NOT_VERIFIED' })),
    canonicalEternalCapability: 'OMEGA-A10',
    note: 'Supreme configuration is distinct from Supreme Satoshi stack and does not grant authority; OmegaEternal is a separate catalogue capability.',
    releaseDecision: 'NOT_ASSESSED',
  };
}
export function summarizeSovereignProfile(value: unknown) {
  const report = object(value);
  if (report.module !== 'KoreNet.API') throw new Error('Unexpected sovereign profile source');
  const observed = new Map<string, boolean>();
  for (const raw of array(report.modes)) {
    const row = object(raw);
    const expected = SOVEREIGN_MODES.find(mode => mode.key === row.key && mode.name === row.name);
    if (!expected || typeof row.enabled !== 'boolean' || observed.has(expected.name)) {
      throw new Error('Invalid sovereign profile mode');
    }
    observed.set(expected.name, row.enabled);
  }
  if (observed.size !== SOVEREIGN_MODES.length) throw new Error('Incomplete sovereign profile');
  const modes = SOVEREIGN_MODES.map(mode => ({ ...mode, reportedEnabled: observed.get(mode.name) === true }));
  const allReportedEnabled = modes.every(mode => mode.reportedEnabled);
  if (report.allTiersActive !== allReportedEnabled) throw new Error('Inconsistent sovereign profile status');
  return { source: SOVEREIGN_PROFILE_SOURCE, module: 'KoreNet.API',
    classification: 'SOURCE_REPORTED_CONFIGURATION_ONLY', modes, allReportedEnabled,
    releaseDecision: 'NOT_ASSESSED', note: 'Configuration flags are not rollout, certification, financial authority, or proof of other modules.' };
}
const MAX_BYTES = 2 * 1024 * 1024;
const TIERS: Record<string, number> = { Omega20: 20, Omega30: 30, Omega40: 40, Omega50: 50, Advanced: 60 };
const STATES = ['Discovered', 'Incomplete', 'RemediationRequired', 'Implemented', 'Integrated', 'Deployed', 'Operational', 'Verified', 'Certified', 'ExternalDependencyBlocked', 'Noncompliant', 'Failed'];
const VERIFICATIONS = ['Asserted', 'Verified', 'Rejected'];
type Obj = Record<string, unknown>;
type OmegaResponse = { ok: boolean; status: number; headers: { get(name: string): string | null }; body?: { cancel(): Promise<void>; getReader(): { read(): Promise<{ done: true; value?: undefined } | { done: false; value: Uint8Array }>; cancel(): Promise<void>; releaseLock(): void } } | null };
function object(value: unknown): Obj {
  if (!value || typeof value !== 'object' || Array.isArray(value)) throw new Error('Invalid Omega upstream object');
  return value as Obj;
}
function array(value: unknown): unknown[] {
  if (!Array.isArray(value)) throw new Error('Invalid Omega upstream array');
  return value;
}
function count(value: unknown): number {
  if (typeof value !== 'number' || !Number.isSafeInteger(value) || value < 0) throw new Error('Invalid Omega upstream count');
  return value;
}
function enumValue(value: unknown, choices: readonly string[]): string {
  if (typeof value === 'number' && Number.isInteger(value) && choices[value]) return choices[value];
  if (typeof value === 'string' && choices.includes(value)) return value;
  throw new Error('Unknown Omega upstream enum');
}
function capability(id: unknown) {
  const entry = OMEGA_CATALOGUE.find(e => e.id === id);
  if (!entry) throw new Error('Unknown canonical Omega capability ID');
  return entry;
}
export function omegaCatalogue(id?: string) {
  return { source: CATALOGUE_SOURCE, classification: 'REPOSITORY_REQUIREMENTS', total: OMEGA_CATALOGUE.length,
    entries: id ? [capability(id)] : OMEGA_CATALOGUE,
    ...(id ? {} : { sovereignProfiles: sovereignProfileRequirements() }),
    note: 'Catalogue membership does not establish deployment, operational readiness or certification.' };
}
export function mqsgaRequirements() {
  return { source: GATE_SOURCE, classification: 'UNASSIGNED_RELEASE_REQUIREMENTS', total: MQSGA_GATE_TEMPLATE.length,
    gates: MQSGA_GATE_TEMPLATE.map(id => ({ id, status: 'NOT_VERIFIED_FOR_CURRENT_RELEASE' })),
    releaseDecision: 'NOT_ASSESSED', note: 'Requires exact release ID, immutable image digest, authenticated evidence, independent audit and applicable approvals. This is not a live gate result.' };
}
// Deliberately fixed origin, GET only, no bearer forwarding, no redirects,
// no user-supplied paths or generic proxy. Bounded response and deadline.
async function get(path: string, correlationId: string, origin: typeof PORTAL | typeof SOVEREIGN_API = PORTAL) {
  const response = (await fetch(origin + path, { method: 'GET', redirect: 'error',
    headers: { Accept: 'application/json', 'X-Correlation-Id': correlationId }, signal: AbortSignal.timeout(12000) })) as unknown as OmegaResponse;
  if (!response.ok) { await response.body?.cancel(); throw new Error('Omega portal HTTP ' + response.status); }
  if (!response.headers.get('content-type')?.toLowerCase().includes('application/json')) {
    await response.body?.cancel(); throw new Error('Omega portal did not return JSON');
  }
  const reader = response.body?.getReader();
  if (!reader) throw new Error('Omega portal response missing body');
  let size = 0;
  const parts: Buffer[] = [];
  try {
    while (true) {
      const { done, value } = await reader.read();
      if (done) break;
      size += value.byteLength;
      if (size > MAX_BYTES) throw new Error('Omega portal response exceeds limit');
      parts.push(Buffer.from(value));
    }
  } finally { await reader.cancel().catch(() => undefined); reader.releaseLock(); }
  const bytes = Buffer.concat(parts);
  return { value: JSON.parse(bytes.toString('utf8')) as unknown,
    evidence: { endpoint: origin + path, observedAt: new Date().toISOString(),
      sha256: createHash('sha256').update(bytes).digest('hex'), classification: 'HTTPS_UPSTREAM_RESPONSE_NOT_INDEPENDENT_CERTIFICATION' } };
}
export function compareCatalogue(value: unknown) {
  const seen = new Set<string>();
  const unknown: string[] = [];
  const drift: string[] = [];
  const duplicates: string[] = [];
  const rows = array(value);
  for (const raw of rows) {
    const row = object(raw);
    if (typeof row.catalogueId !== 'string' || !/^[A-Z0-9-]{1,64}$/.test(row.catalogueId)) throw new Error('Invalid upstream capability ID');
    const id = row.catalogueId;
    if (seen.has(id)) duplicates.push(id);
    seen.add(id);
    const entry = OMEGA_CATALOGUE.find(e => e.id === id);
    if (!entry) unknown.push(id);
    else if (row.name !== entry.name || (row.tier !== entry.tier && row.tier !== TIERS[entry.tier]) || row.implementedBy !== id) drift.push(id);
  }
  const missing = OMEGA_CATALOGUE.filter(e => !seen.has(e.id)).map(e => e.id);
  return { expected: OMEGA_CATALOGUE.length, observed: rows.length, missing, unknown, duplicates, drift,
    matches: !missing.length && !unknown.length && !duplicates.length && !drift.length };
}
export async function omegaLiveCatalogue(corrId: string) {
  const [result, profile] = await Promise.all([
    get('/omega/catalogue', corrId),
    get(PROFILE_PATH, corrId, SOVEREIGN_API)
      .then(r => ({ status: 'OBSERVED', ...summarizeSovereignProfile(r.value), evidence: r.evidence }))
      .catch(() => ({ status: 'UNAVAILABLE', source: SOVEREIGN_PROFILE_SOURCE, releaseDecision: 'NOT_ASSESSED' })),
  ]);
  return { ...compareCatalogue(result.value), evidence: result.evidence, sovereignProfile: profile };
}
export function summarizeEndstate(value: unknown) {
  const report = object(value);
  const seen = new Set<string>();
  const entries = array(report.entries).map(raw => {
    const row = object(raw);
    const entry = capability(row.catalogueId);
    if (seen.has(entry.id)) throw new Error('Duplicate Omega end-state entry');
    seen.add(entry.id);
    if (row.name !== entry.name || (row.tier !== entry.tier && row.tier !== TIERS[entry.tier])) throw new Error('Omega end-state catalogue drift');
    const fields = ['unmetCriteria', 'externalBlockers', 'complianceFindings', 'failureFindings'] as const;
    const findings = Object.fromEntries(fields.map(field => [field, array(row[field]).length]));
    return { ...entry, reportedState: enumValue(row.state, STATES),
      reportedVerification: enumValue(row.verification, VERIFICATIONS), findings };
  });
  const missing = OMEGA_CATALOGUE.filter(e => !seen.has(e.id)).map(e => e.id);
  const reportedCertified = count(report.certifiedCount);
  if (count(report.totalCount) !== entries.length || reportedCertified !== entries.filter(e => e.reportedState === 'Certified').length ||
      typeof report.converged !== 'boolean' || (report.converged && (missing.length > 0 || reportedCertified !== entries.length))) throw new Error('Inconsistent Omega end-state summary');
  return { expected: OMEGA_CATALOGUE.length, observed: entries.length, missing, reportedCertified,
    reportedConverged: report.converged, entries,
    releaseDecision: 'NOT_ASSESSED', note: 'Upstream reported state only; independent MQSGA evidence and release authority are required.' };
}
export async function omegaEndstate(corrId: string) {
  const result = await get('/omega/endstate', corrId);
  return { ...summarizeEndstate(result.value), evidence: result.evidence };
}
export async function omegaLights(corrId: string) {
  const result = await get('/omega/lights', corrId);
  const row = object(result.value);
  const total = count(row.total), certified = count(row.certified);
  if (certified > total || typeof row.converged !== 'boolean' || (row.converged && (total !== OMEGA_CATALOGUE.length || certified !== total))) throw new Error('Invalid Omega lights summary');
  const byState = object(row.byState);
  const states = Object.fromEntries(Object.entries(byState).map(([key, v]) => [enumValue(key, STATES), count(v)]));
  if (Object.values(states).reduce((sum, n) => sum + n, 0) !== total) throw new Error('Inconsistent Omega lights counts');
  return { total, expected: OMEGA_CATALOGUE.length, reportedCertified: certified, reportedConverged: row.converged,
    byState: states, openBlockerCount: array(row.openBlockers).length, openFailureCount: array(row.openFailures).length,
    releaseDecision: 'NOT_ASSESSED', evidence: result.evidence };
}
export async function omegaProbe(id: string, corrId: string) {
  const entry = capability(id);
  const result = await get('/omega/capabilities/' + encodeURIComponent(entry.id) + '/probe', corrId);
  const row = object(result.value);
  if (row.capabilityId !== id || typeof row.operational !== 'boolean' ||
      typeof row.evidenceDigest !== 'string' || !/^[a-f0-9]{64}$/i.test(row.evidenceDigest)) throw new Error('Invalid Omega capability probe');
  return { ...entry, reportedOperational: row.operational, probeDigest: row.evidenceDigest,
    evidence: result.evidence, note: 'Self-verification probe; not independent certification or bank evidence.' };
}
