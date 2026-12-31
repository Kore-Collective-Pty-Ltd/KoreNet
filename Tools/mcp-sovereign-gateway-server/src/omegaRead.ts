import { WorkloadIdentityCredential } from '@azure/identity';
import { createHash } from 'node:crypto';
import { OMEGA_CATALOGUE, MQSGA_GATE_TEMPLATE, CATALOGUE_SOURCE, GATE_SOURCE } from './omegaCatalogue.js';

const PORTAL = 'https://omega-portal.korenet.cloud';
// In-cluster deployments call the portal Service directly; the public ingress
// front of it sits behind the korenet-api zero-trust gate probe, which rejects
// the workload-identity token contract. Internal ClusterIP traffic is already
// inside the trusted CIDR perimeter — never relax the public-origin path.
const PORTAL_BASE = (process.env['OMEGA_PORTAL_BASE_URL'] ?? PORTAL).replace(/\/+$/, '');
const PORTAL_IN_CLUSTER = PORTAL_BASE !== PORTAL;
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
// Issue #9081 reconciles four capabilities with main's existing Supreme, not a release grant.
const OMEGA94_CAMPAIGN = {
  issue: 9081, target: 94, canonical: OMEGA_CATALOGUE.length,
  classification: 'CANONICAL_SOURCE_SERVICES_RUNTIME_UNVERIFIED',
  additions: [
    { id: 'OMEGA-A31', name: 'OmegaSupreme', implementedBy: 'OMEGA-A31', scope: 'Cross-capability dependency closure and policy-constrained planning', status: 'SOURCE_SERVICE_UNVERIFIED' },
    { id: 'OMEGA-A32', name: 'OmegaCredit', implementedBy: 'OMEGA-A32', scope: 'Institution-authored mandate and facility lifecycle evidence', status: 'SOURCE_SERVICE_UNVERIFIED' },
    { id: 'OMEGA-A33', name: 'OmegaCollateral', implementedBy: 'OMEGA-A33', scope: 'Independently verified title, liens, valuation and encumbrance', status: 'SOURCE_SERVICE_UNVERIFIED' },
    { id: 'OMEGA-A34', name: 'OmegaExposure', implementedBy: 'OMEGA-A34', scope: 'Consolidated exposure, limits, utilization and concentration evidence', status: 'SOURCE_SERVICE_UNVERIFIED' },
  ],
  releaseDecision: 'NOT_ASSESSED',
} as const;
// Explicit dependencies currently declared in OmegaCapabilityCatalogue.cs;
// absence of a declaration is not proof that dependency discovery is complete.
const DECLARED_DEPENDENCIES: Readonly<Record<string, readonly string[]>> = {
  "OMEGASETTLEMENT": [
    "OMEGALEDGER",
    "OMEGA-20"
  ],
  "OMEGAORCHESTRATION": [
    "OMEGA-05"
  ],
  "OMEGA-34": [
    "OMEGALEDGER"
  ],
  "OMEGA-44": [
    "OMEGASETTLEMENT"
  ],
  "OMEGA-A17": [
    "OMEGA-04",
    "OMEGA-A16"
  ],
  "OMEGA-A18": [
    "OMEGA-10",
    "OMEGAORCHESTRATION"
  ],
  "OMEGA-A19": [
    "OMEGAINTELLIGENCE",
    "OMEGA-17"
  ],
  "OMEGA-A20": [
    "OMEGA-13",
    "OMEGA-37"
  ],
  "OMEGA-A21": [
    "OMEGA-10",
    "OMEGA-21"
  ],
  "OMEGA-A22": [
    "OMEGAORCHESTRATION",
    "OMEGA-29"
  ],
  "OMEGA-A23": [
    "OMEGATRUST",
    "OMEGASECURITY"
  ],
  "OMEGA-A24": [
    "OMEGAINTELLIGENCE",
    "OMEGA-17"
  ],
  "OMEGA-A25": [
    "OMEGA-21",
    "OMEGA-44"
  ],
  "OMEGA-A26": [
    "OMEGALIQUIDITY",
    "OMEGASETTLEMENT"
  ],
  "OMEGA-A27": [
    "OMEGAGOVERNANCE",
    "OMEGASECURITY"
  ],
  "OMEGA-A28": [
    "OMEGASECURITY",
    "OMEGA-26"
  ],
  "OMEGA-A29": [
    "OMEGA-43",
    "OMEGAINTELLIGENCE"
  ],
  "OMEGA-A30": [
    "OMEGA-A25",
    "OMEGA-23"
  ],
  "OMEGA-A31": [
    "OMEGAASSURANCE",
    "OMEGA-A15",
    "OMEGA-A22",
    "OMEGA-A23",
    "OMEGA-A24",
    "OMEGA-A25",
    "OMEGA-A26",
    "OMEGA-A27",
    "OMEGA-A28",
    "OMEGA-A29",
    "OMEGA-A30"
  ],
  "OMEGA-A32": [
    "OMEGAGOVERNANCE",
    "OMEGALIQUIDITY",
    "OMEGA-A08"
  ],
  "OMEGA-A33": [
    "OMEGALEDGER",
    "OMEGATRUST"
  ],
  "OMEGA-A34": [
    "OMEGA-A32",
    "OMEGA-A33",
    "OMEGALIQUIDITY"
  ]
};
type PlanEntry = { id: string; reportedState: string; reportedVerification: string;
  findings: Record<string, number> };
export function supremeConvergencePlan(entries: readonly PlanEntry[]) {
  const byId = new Map(entries.map(entry => [entry.id, entry]));
  const workItems = OMEGA_CATALOGUE.map(entry => {
    const observed = byId.get(entry.id);
    const dependencies = (DECLARED_DEPENDENCIES[entry.id] ?? []).map(id => ({
      id, reportedState: byId.get(id)?.reportedState ?? 'NOT_OBSERVED',
      unresolved: byId.get(id)?.reportedState !== 'Certified' || byId.get(id)?.reportedVerification !== 'Verified',
    }));
    let action = 'INDEPENDENT_EVIDENCE_REVIEW';
    if (!observed) action = 'DISCOVER_MISSING_DEPLOYMENT_AND_EVIDENCE';
    else if (observed.findings.failureFindings || observed.reportedState === 'Failed') action = 'TRIAGE_FAILURE';
    else if (observed.findings.complianceFindings || observed.reportedState === 'Noncompliant' || observed.reportedVerification === 'Rejected') action = 'REMEDIATE_COMPLIANCE_OR_REJECTED_EVIDENCE';
    else if (observed.findings.externalBlockers || observed.reportedState === 'ExternalDependencyBlocked') action = 'RESOLVE_EXTERNAL_DEPENDENCY_WITH_OWNER';
    else if (dependencies.some(dep => dep.unresolved)) action = 'RECONCILE_DECLARED_PREREQUISITES';
    else if (observed.reportedState !== 'Certified' || observed.reportedVerification !== 'Verified') action = 'REMEDIATE_UNMET_ACCEPTANCE_AND_EVIDENCE';
    return { id: entry.id, name: entry.name, action, dependencies,
      reportedState: observed?.reportedState ?? 'NOT_OBSERVED',
      findings: observed?.findings ?? null };
  });
  return { classification: 'OMEGA_SUPREME_PLANNING_PROTOTYPE_ONLY', workItems,
    dependencyDiscoveryComplete: false, releaseDecision: 'NOT_ASSESSED',
    note: 'Consumes validated OmegaOmega reported findings; never dispatches work, grants authority, or independently certifies.' };
}
export function omegaCatalogue(id?: string) {
  return { source: CATALOGUE_SOURCE, classification: 'REPOSITORY_REQUIREMENTS', total: OMEGA_CATALOGUE.length,
    entries: id ? [capability(id)] : OMEGA_CATALOGUE,
    ...(id ? {} : { sovereignProfiles: sovereignProfileRequirements(), omega94Campaign: OMEGA94_CAMPAIGN }),
    note: 'Catalogue membership does not establish deployment, operational readiness or certification.' };
}
export function mqsgaRequirements() {
  return { source: GATE_SOURCE, classification: 'UNASSIGNED_RELEASE_REQUIREMENTS', total: MQSGA_GATE_TEMPLATE.length,
    gates: MQSGA_GATE_TEMPLATE.map(id => ({ id, status: 'NOT_VERIFIED_FOR_CURRENT_RELEASE' })),
    releaseDecision: 'NOT_ASSESSED', note: 'Requires exact release ID, immutable image digest, authenticated evidence, independent audit and applicable approvals. This is not a live gate result.' };
}
// Optional dedicated workload-identity binding for Omega readiness reads.
// Never forward a caller's bearer or reuse an unrelated service audience.
// The deployment owner must verify the portal's exact Entra audience, app-role
// assignment and ingress policy before enabling this binding.
let omegaReadCredential: WorkloadIdentityCredential | undefined;
async function omegaReadAuthorization(origin: typeof PORTAL | typeof SOVEREIGN_API): Promise<string | undefined> {
  if (origin !== PORTAL || process.env.KORENET_OMEGA_PORTAL_READ_ENABLED !== 'true') return undefined;
  const audience = (process.env.KORENET_OMEGA_PORTAL_READ_ENTRA_AUDIENCE ?? '').trim();
  if (!/^(?:api:\/\/)?[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i.test(audience)) {
    throw new Error('Omega portal read requires a verified Entra application audience binding');
  }
  try {
    omegaReadCredential ??= new WorkloadIdentityCredential();
    const token = await omegaReadCredential.getToken(audience + '/.default', { abortSignal: AbortSignal.timeout(12000) });
    if (!token?.token || !(token.expiresOnTimestamp > Date.now())) throw new Error('Token unavailable');
    return 'Bearer ' + token.token;
  } catch {
    // Do not expose token provider diagnostics or silently retry anonymously.
    throw new Error('Omega portal workload identity token acquisition failed');
  }
}
// Deliberately fixed origin, GET only, no caller bearer forwarding, no redirects,
// no user-supplied paths or generic proxy. Bounded response and deadline.
async function get(path: string, correlationId: string, origin: typeof PORTAL | typeof SOVEREIGN_API = PORTAL) {
  const headers: Record<string, string> = { Accept: 'application/json', 'X-Correlation-Id': correlationId };
  if (origin === PORTAL) {
    if (PORTAL_IN_CLUSTER) {
      // Cluster-local Service: no bearer — the trusted-CIDR boundary is the gate.
    } else {
    const scope = process.env.OMEGA_PORTAL_ENTRA_SCOPE?.trim();
    if (!scope || !/^api:\/\/[a-zA-Z0-9._:/-]+\/\.default$/.test(scope)) {
      throw new Error('Omega portal Entra resource scope is missing or invalid');
    }
    const token = await (async () => {
      try {
        const credential = new WorkloadIdentityCredential();
        return await credential.getToken(scope, { abortSignal: AbortSignal.timeout(12000) });
      } catch {
        throw new Error('Omega portal workload identity token acquisition failed');
      }
    })();
    if (!token?.token || token.expiresOnTimestamp <= Date.now() + 30000) {
      throw new Error('Omega portal workload token unavailable or expiring');
    }
    headers.Authorization = 'Bearer ' + token.token;
    }
  }
  const target = origin === PORTAL ? PORTAL_BASE : origin;
  const response = (await fetch(target + path, { method: 'GET', redirect: 'error',
    headers, signal: AbortSignal.timeout(12000) })) as unknown as OmegaResponse;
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
    evidence: { endpoint: target + path, observedAt: new Date().toISOString(),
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
    const state = enumValue(row.state, STATES);
    return { ...entry, reportedState: state,
      reportedVerification: enumValue(row.verification, VERIFICATIONS), findings };
  });
  const missing = OMEGA_CATALOGUE.filter(e => !seen.has(e.id)).map(e => e.id);
  const reportedCertified = count(report.certifiedCount);
  if (count(report.totalCount) !== entries.length || reportedCertified !== entries.filter(e => e.reportedState === 'Certified').length ||
      typeof report.converged !== 'boolean' || (report.converged && (missing.length > 0 || reportedCertified !== entries.length))) throw new Error('Inconsistent Omega end-state summary');
  return { expected: OMEGA_CATALOGUE.length, observed: entries.length, missing, reportedCertified,
    reportedConverged: report.converged, entries, supremePlan: supremeConvergencePlan(entries),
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
