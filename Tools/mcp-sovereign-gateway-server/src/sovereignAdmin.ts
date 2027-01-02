import { createHash, randomUUID } from 'node:crypto';
import { existsSync, mkdirSync } from 'node:fs';
import { join } from 'node:path';
import { z } from 'zod';
import { NodeDeskCrossingStore } from './nodeDeskCrossingStore.js';
import { HUB_REGISTRY } from './managementRegistry.js';
import { compareGatewayCatalogue } from './managementRead.js';
import { gatewayAccessModes, executorRequirements } from './executorRead.js';
import { executeGovernedOperation } from './executorExecute.js';
import { agentMailboxSummary, reconcileAgentMailbox, type AgentMailboxRecord } from './agentMailbox.js';
import type { CallerIdentity } from './nodeDeskPassport.js';

/**
 * Sovereign administrative execution surface (KN-NEXUS-QT-001 / #9828).
 *
 * Implements the 28 admin tools: gateways.*, orchestration.classification.*,
 * fleet.response.*, ledger.provision.*, admin.execution.*.
 *
 * Doctrine (same as index.ts):
 *  - Fail closed. No fabricated applies: when no governed downstream channel is
 *    configured, mutations persist an approved plan and report the exact
 *    blocker instead of claiming estate changes.
 *  - Every mutation requires the exact confirmation phrase AND the verified
 *    delegated scope (KoreNet.Write for repair/provision, KoreNet.Execute +
 *    signed entitlement envelope for admin.execution.apply).
 *  - Append-only audit: plans, applies, rollbacks and classification
 *    corrections are durable records in a NodeDeskCrossingStore — never
 *    overwritten history.
 *  - Ledger provisioning never creates financial balances, postings, a second
 *    authoritative ledger, or external-bank claims.
 */

type Obj = Record<string, unknown>;
const sha256 = (v: unknown) => createHash('sha256').update(JSON.stringify(v)).digest('hex');
const now = () => new Date().toISOString();
const keyRe = /^[a-z0-9][a-z0-9-]{0,79}$/;

// ── Durable admin stores ────────────────────────────────────────────────────

const STORE_KINDS = ['gateway-reconcile', 'classification', 'fleet-response', 'ledger-provision', 'admin-execution'] as const;
type StoreKind = (typeof STORE_KINDS)[number];

function adminStore(kind: StoreKind): NodeDeskCrossingStore | undefined {
  const root = process.env['SOVEREIGN_ADMIN_STORE_DIR'];
  if (!root) return undefined;
  const dir = join(root, kind);
  try {
    if (!existsSync(dir)) mkdirSync(dir, { recursive: true });
    if (!existsSync(dir)) return undefined;
    return new NodeDeskCrossingStore(dir);
  } catch {
    return undefined;
  }
}

function storeGet(store: NodeDeskCrossingStore | undefined, reference: string): Obj | undefined {
  if (!store) return undefined;
  return store.get(reference);
}

// ── Caller scope gates ──────────────────────────────────────────────────────

function requireScope(scope: 'read' | 'write' | 'execute', caller?: CallerIdentity): void {
  const modes = gatewayAccessModes(caller);
  const present = scope === 'read' ? modes.read.scopePresent
    : scope === 'write' ? modes.write.scopePresent
    : modes.execute.scopePresent;
  if (!present) {
    throw new Error(
      scope === 'execute' ? 'Delegated KoreNet.Execute scope required'
      : scope === 'write' ? 'Delegated KoreNet.Write scope required'
      : 'Delegated KoreNet.Read scope required');
  }
}

function creatorOf(caller?: CallerIdentity): string {
  const oid = caller?.verifiedClaims?.['oid'];
  return (typeof oid === 'string' && oid) || caller?.authenticatedPrincipal || 'shared-bearer';
}

function requireConfirm(phrase: string, actual: unknown): void {
  if (typeof actual !== 'string' || actual !== phrase) {
    throw new Error(`Confirmation required. Re-submit with confirm: "${phrase}"`);
  }
}

// ── Shared plan record shape ────────────────────────────────────────────────

interface PlanRecord {
  reference: string;          // planId — NodeDeskCrossingStore key contract
  domain: StoreKind;
  state: 'PLANNED' | 'APPLY_APPROVED' | 'DELEGATED' | 'BLOCKED' | 'ROLLED_BACK' | 'SUPERSEDED';
  createdAtUtc: string;
  createdBy: string;          // authenticated principal / oid, never a token
  preimageSha256: string;     // digest of state the plan was computed against
  planSha256: string;
  operations: Obj[];
  approvals: Obj[];
  events: Obj[];
  blocker: string | null;
}

function newPlan(domain: StoreKind, operations: Obj[], preimage: unknown, createdBy: string): PlanRecord {
  const planId = `${domain}-${randomUUID()}`;
  const plan: PlanRecord = {
    reference: planId, domain, state: 'PLANNED',
    createdAtUtc: now(), createdBy,
    preimageSha256: sha256(preimage ?? null),
    planSha256: sha256(operations),
    operations, approvals: [], events: [{ at: now(), event: 'PLAN_CREATED' }],
    blocker: null,
  };
  return plan;
}

function appendEvent(plan: PlanRecord, event: string, detail?: Obj): PlanRecord {
  return { ...plan, events: [...plan.events, { at: now(), event, ...(detail ?? {}) }] };
}

function persistPlan(store: NodeDeskCrossingStore | undefined, plan: PlanRecord): { persisted: boolean } {
  if (!store) return { persisted: false };
  const existing = store.get(plan.reference) as unknown as PlanRecord | undefined;
  if (!existing) {
    store.create(plan.reference, plan as unknown as Record<string, unknown>);
  } else {
    store.update(plan.reference, () => plan as unknown as Record<string, unknown>);
  }
  return { persisted: true };
}

// ── Injected live dependencies (wired by index.ts) ──────────────────────────

export interface AdminDeps {
  /** tools/list or tools/call against a fleet MCP server. */
  fleetMcp: (server: string, method: string, params: Record<string, unknown>, correlationId: string) => Promise<unknown>;
  /** GET/POST against the sovereign API gateway (/api/v1/...). */
  gatewayRequest: (method: 'GET' | 'POST', path: string, body: unknown, correlationId: string) => Promise<unknown>;
  /** Agent-mail feed read (raw change entries) for response reconciliation. */
  agentMailFeed?: (corrId: string, filterCorrelationId?: string) => Promise<unknown[]>;
  /** Durable agent mailbox store shared with agents.ask/reply/inbox. */
  agentMailboxStore?: NodeDeskCrossingStore;
}

// ═══════════════════════════════════════════════════════════════════════════
// gateways.* — registry, discovery, reconcile, drift, certification (10 tools)
// ═══════════════════════════════════════════════════════════════════════════

const CANONICAL_GATEWAYS = HUB_REGISTRY.filter(e => e.declaredDeployed && (e.kind === 'Mcp' || e.kind === 'ControlPlane'));

export function gatewayRegistryList() {
  return {
    canonical: CANONICAL_GATEWAYS.map(e => ({ key: e.key, kind: e.kind, tier: e.tier })),
    expected: CANONICAL_GATEWAYS.length,
    source: 'HUB_REGISTRY (compiled from reviewed repository registers)',
    classification: 'CANONICAL_DECLARATIONS_NOT_RUNTIME_RECEIPTS',
  };
}

export function gatewayRegistryGet(key: unknown) {
  const k = z.string().regex(keyRe).parse(key);
  const entry = CANONICAL_GATEWAYS.find(e => e.key === k)
    ?? HUB_REGISTRY.find(e => e.key === k);
  if (!entry) throw new Error(`Gateway '${k}' is not in the canonical registry`);
  return { entry, declaredDeployed: entry.declaredDeployed, canonical: CANONICAL_GATEWAYS.some(e => e.key === k) };
}

export function gatewayRegistryValidate() {
  const findings: Obj[] = [];
  const seen = new Set<string>();
  for (const e of HUB_REGISTRY) {
    if (!keyRe.test(e.key)) findings.push({ key: e.key, severity: 'HIGH', finding: 'INVALID_KEY_FORMAT' });
    if (seen.has(e.key)) findings.push({ key: e.key, severity: 'CRITICAL', finding: 'DUPLICATE_REGISTRATION' });
    seen.add(e.key);
  }
  const collisions = HUB_REGISTRY.filter(e => e.declaredDeployed && (e.kind === 'Mcp' || e.kind === 'ControlPlane'))
    .length;
  return {
    total: HUB_REGISTRY.length,
    canonicalGateways: collisions,
    findings,
    valid: findings.filter(f => f.severity === 'CRITICAL' || f.severity === 'HIGH').length === 0,
    checkedAt: now(),
  };
}

export async function gatewayDiscoveryProbe(deps: AdminDeps, corrId: string, server?: unknown) {
  const targets = server !== undefined
    ? [z.string().regex(keyRe).parse(server)]
    : CANONICAL_GATEWAYS.filter(e => e.kind === 'Mcp').map(e => e.key);
  const results: Obj[] = [];
  for (const target of targets) {
    const canonical = HUB_REGISTRY.find(e => e.key === target);
    if (!canonical) { results.push({ server: target, status: 'NOT_IN_REGISTRY' }); continue; }
    const started = Date.now();
    try {
      if (canonical.kind === 'Mcp') {
        const reply = await deps.fleetMcp(target, 'tools/list', {}, corrId) as { result?: { tools?: unknown[] } };
        const tools = reply?.result?.tools;
        results.push({
          server: target, kind: canonical.kind, tier: canonical.tier,
          status: 'REACHABLE', latencyMs: Date.now() - started,
          toolCount: Array.isArray(tools) ? tools.length : null,
          authenticatedDiscovery: true,
        });
      } else {
        const reply = await deps.gatewayRequest('GET', `/api/v1/controlplane/${encodeURIComponent(target)}`, null, corrId);
        results.push({
          server: target, kind: canonical.kind, tier: canonical.tier,
          status: 'REACHABLE', latencyMs: Date.now() - started,
          authenticatedDiscovery: true, responseDigest: sha256(reply),
        });
      }
    } catch (err) {
      results.push({
        server: target, kind: canonical.kind, tier: canonical.tier,
        status: 'UNREACHABLE', latencyMs: Date.now() - started,
        error: err instanceof Error ? err.message.slice(0, 300) : String(err),
      });
    }
  }
  return {
    probed: results.length,
    reachable: results.filter(r => r.status === 'REACHABLE').length,
    results,
    classification: 'AUTHENTICATED_DISCOVERY_OBSERVATION',
    probedAt: now(),
  };
}

async function liveGatewayCatalogue(deps: AdminDeps, corrId: string) {
  const mcp = await deps.gatewayRequest('GET', '/api/v1/mcp', null, corrId);
  const control = await deps.gatewayRequest('GET', '/api/v1/controlplane', null, corrId);
  return { mcp, control };
}

export async function gatewayDriftDetect(deps: AdminDeps, corrId: string) {
  const { mcp, control } = await liveGatewayCatalogue(deps, corrId);
  const parity = compareGatewayCatalogue(mcp, control);
  return {
    ...parity,
    liveCatalogueDigest: sha256({ mcp, control }),
    drifted: parity.missing.length > 0 || parity.unexpected.length > 0 || parity.duplicates.length > 0,
    detectedAt: now(),
    note: 'Catalogue parity only — deployment health, authenticated discovery and functional readiness are separate evidence.',
  };
}

export async function gatewayReconcilePlan(deps: AdminDeps, corrId: string, caller?: CallerIdentity) {
  const store = adminStore('gateway-reconcile');
  const { mcp, control } = await liveGatewayCatalogue(deps, corrId);
  const parity = compareGatewayCatalogue(mcp, control);
  const operations: Obj[] = [
    ...parity.missing.map(key => ({ op: 'REGISTER_MISSING', server: key, channel: 'GitOps canonical registry update + rollout via approved release' })),
    ...parity.unexpected.map(key => ({ op: 'INVESTIGATE_UNEXPECTED', server: key, channel: 'verify provenance before any removal; never deregister unverified entries blindly' })),
    ...parity.duplicates.map(key => ({ op: 'DEDUPLICATE', server: key })),
  ];
  const plan = newPlan('gateway-reconcile', operations, { mcp, control },
    creatorOf(caller));
  const persisted = persistPlan(store, plan);
  return {
    plan: { ...plan, operations: plan.operations },
    parity, persisted: persisted.persisted,
    storeAvailable: Boolean(store),
    requiredPhrase: `CONFIRM GATEWAYS RECONCILE APPLY: ${plan.reference}`,
    note: 'Plan only. Apply requires KoreNet.Write + exact confirm phrase and routes estate changes through the approved release channel.',
  };
}

export async function gatewayReconcileApply(args: Obj, corrId: string, caller?: CallerIdentity) {
  requireScope('write', caller);
  const planId = z.string().min(1).max(200).parse(args.planId);
  const store = adminStore('gateway-reconcile');
  const plan = storeGet(store, planId) as unknown as PlanRecord | undefined;
  if (!plan) throw new Error(`Reconcile plan '${planId}' not found or store unavailable`);
  if (plan.state !== 'PLANNED') throw new Error(`Plan '${planId}' is ${plan.state}; not applicable without reconciliation`);
  requireConfirm(`CONFIRM GATEWAYS RECONCILE APPLY: ${planId}`, args.confirm);

  const { updated, delegated, blocker, delegationEvidence } = await delegateAdminPlan(store, plan, corrId,
    process.env['SOVEREIGN_GATEWAY_ADMIN_URL'], '/reconcile/apply',
    'NO_GOVERNED_APPLY_CHANNEL', 'ADMIN_CHANNEL_HTTP');
  return {
    planId, state: updated.state, delegated, blocker, delegationEvidence,
    auditEventCount: updated.events.length,
    nextRequiredStep: delegated ? null
      : 'Independently reconcile the recorded delegation outcome before creating a new approved plan or using the GitOps release path',
  };
}

export async function gatewayReconcileStatus(deps: AdminDeps, corrId: string, planId?: unknown) {
  const store = adminStore('gateway-reconcile');
  const { mcp, control } = await liveGatewayCatalogue(deps, corrId);
  const parity = compareGatewayCatalogue(mcp, control);
  if (planId !== undefined) {
    const plan = storeGet(store, z.string().min(1).max(200).parse(planId)) as unknown as PlanRecord | undefined;
    if (!plan) throw new Error(`Reconcile plan '${planId}' not found`);
    return { plan, currentParity: parity, converged: parity.missing.length === 0 && parity.unexpected.length === 0 && parity.duplicates.length === 0 };
  }
  const plans = store ? (store.values() as unknown as PlanRecord[]) : [];
  return {
    plans: plans.map(p => ({ planId: p.reference, state: p.state, createdAtUtc: p.createdAtUtc, blocker: p.blocker })),
    currentParity: parity,
    converged: parity.missing.length === 0 && parity.unexpected.length === 0 && parity.duplicates.length === 0,
    storeAvailable: Boolean(store),
  };
}

export async function gatewayReconcileRollback(args: Obj, corrId: string, caller?: CallerIdentity) {
  requireScope('write', caller);
  const planId = z.string().min(1).max(200).parse(args.planId);
  const store = adminStore('gateway-reconcile');
  const plan = storeGet(store, planId) as unknown as PlanRecord | undefined;
  if (!plan) throw new Error(`Reconcile plan '${planId}' not found`);
  if (plan.state !== 'DELEGATED' && plan.state !== 'APPLY_APPROVED') {
    throw new Error(`Plan '${planId}' is ${plan.state}; nothing applied to roll back`);
  }
  requireConfirm(`CONFIRM GATEWAYS RECONCILE ROLLBACK: ${planId}`, args.confirm);
  const updated = appendEvent({ ...plan, state: 'ROLLED_BACK' as const }, 'ROLLBACK_RECORDED',
    { preimageSha256: plan.preimageSha256, note: 'Prior registry state must be restored through the same approved release path; this record is the audit anchor' });
  persistPlan(store, updated);
  return { planId, state: 'ROLLED_BACK', restored: false, auditEventCount: updated.events.length,
    note: 'Rollback recorded. Estate restoration requires the approved release path — not asserted here.' };
}

export async function gatewayCertificationVerify(deps: AdminDeps, corrId: string, args: Obj) {
  const k = z.string().regex(keyRe).parse(args.server);
  const entry = CANONICAL_GATEWAYS.find(e => e.key === k);
  if (!entry) return { server: k, certified: false, status: 'NOT_IN_CANONICAL_REGISTRY' };
  const probe = await gatewayDiscoveryProbe(deps, corrId, k);
  const result = probe.results[0] as Obj;
  const reachable = result.status === 'REACHABLE';
  return {
    server: k, kind: entry.kind, tier: entry.tier,
    registered: true,
    authenticatedDiscovery: reachable,
    toolCount: result.toolCount ?? null,
    certified: reachable,
    status: reachable ? 'REGISTERED_AND_DISCOVERABLE' : 'REGISTERED_NOT_DISCOVERABLE',
    writeTier: entry.tier === 'WriteGated' ? 'STATE-CHANGING writes remain behind the downstream gate' : 'read tier',
    classification: 'CERTIFICATION_EVIDENCE_NOT_APPROVAL',
    verifiedAt: now(),
  };
}

// ── governed admin channel (plan delegation, never fleet mutation direct) ───

// A configured destination is not an authenticated binding. Never send an
// anonymous mutation, follow redirects, or replay an uncertain submission.
function adminChannel(baseUrl: string | undefined): { base: string; token: string } | undefined {
  const token = process.env['SOVEREIGN_GATEWAY_ADMIN_TOKEN']?.trim() ?? '';
  if (!baseUrl || !token || /\s/.test(token)) return undefined;
  try {
    const target = new URL(baseUrl);
    if (target.protocol !== 'https:' || target.username || target.password || target.search || target.hash ||
        !/^[a-z0-9.-]+$/i.test(target.hostname)) return undefined;
    return { base: target.href.replace(/\/+$/, ''), token };
  } catch {
    return undefined;
  }
}

async function delegateAdminPlan(store: NodeDeskCrossingStore | undefined, plan: PlanRecord, corrId: string,
    baseUrl: string | undefined, endpoint: '/reconcile/apply' | '/ledger/provision/apply',
    missingChannel: string, httpBlocker: string) {
  if (!store || plan.domain !== (endpoint === '/reconcile/apply' ? 'gateway-reconcile' : 'ledger-provision') ||
      plan.state !== 'PLANNED' || !plan.operations.length || sha256(plan.operations) !== plan.planSha256) {
    throw new Error('Plan is unavailable, invalid, empty, or already submitted; reconciliation required');
  }
  const channel = adminChannel(baseUrl);
  const reserved = appendEvent({ ...plan, state: 'BLOCKED' as const,
    blocker: channel ? 'DELEGATION_IN_PROGRESS_RECONCILE_IF_INTERRUPTED' : missingChannel },
    channel ? 'DELEGATION_RESERVED' : 'DELEGATION_BLOCKED', { correlationId: corrId });
  // Reserve before any network side effect. An interruption or non-success
  // response stays blocked until independent reconciliation; never auto-retry.
  store.update(plan.reference, current => {
    if (current.state !== 'PLANNED' || sha256(current) !== sha256(plan)) throw new Error('Admin plan changed');
    return reserved as unknown as Record<string, unknown>;
  });
  let delegated = false;
  let blocker: string | null = reserved.blocker;
  let delegationEvidence: unknown = null;
  if (channel) {
    try {
      const response = await fetch(channel.base + endpoint, {
        method: 'POST', redirect: 'error',
        headers: { 'Content-Type': 'application/json', 'X-KoreNet-CorrelationId': corrId,
          Authorization: 'Bearer ' + channel.token },
        body: JSON.stringify({ planId: plan.reference, operations: plan.operations, planSha256: plan.planSha256, correlationId: corrId }),
        signal: AbortSignal.timeout(30000),
      });
      const body = await response.text();
      delegated = response.ok;
      blocker = delegated ? null : httpBlocker + '_' + response.status + '_RECONCILIATION_REQUIRED';
      delegationEvidence = { httpStatus: response.status, digest: sha256(body) };
    } catch {
      blocker = 'DELEGATION_OUTCOME_UNCERTAIN_RECONCILIATION_REQUIRED';
    }
  }
  const updated = appendEvent({ ...reserved, state: delegated ? 'DELEGATED' as const : 'BLOCKED' as const, blocker },
    delegated ? 'DELEGATION_RECEIPT_RECORDED' : 'DELEGATION_NOT_VERIFIED',
    { correlationId: corrId, delegated, blocker, delegationEvidence });
  store.update(plan.reference, current => {
    if (sha256(current) !== sha256(reserved)) throw new Error('Admin delegation reservation changed; reconciliation required');
    return updated as unknown as Record<string, unknown>;
  });
  return { updated, delegated, blocker, delegationEvidence };
}

// ═══════════════════════════════════════════════════════════════════════════
// orchestration.classification.* — evidence-backed classification repair (3)
// ═══════════════════════════════════════════════════════════════════════════

export const CLASSIFICATION_STATES = [
  'PLANNED', 'DISPATCHED', 'DELIVERED', 'ACKNOWLEDGED', 'RUNNING',
  'SIMULATION', 'SHADOW', 'PRODUCTION_EXECUTION', 'COMPLETED',
  'INDEPENDENTLY_VERIFIED', 'FAILED', 'BLOCKED',
] as const;
export type ClassificationState = (typeof CLASSIFICATION_STATES)[number];

// Mutually exclusive: a record may not hold simulation-family and
// production-family truth at once; no state outside the evidence model.
const SIMULATION_FAMILY = new Set<ClassificationState>(['SIMULATION', 'SHADOW']);
const PRODUCTION_FAMILY = new Set<ClassificationState>(['PRODUCTION_EXECUTION', 'COMPLETED', 'INDEPENDENTLY_VERIFIED']);
const TERMINAL_FAMILY = new Set<ClassificationState>(['COMPLETED', 'INDEPENDENTLY_VERIFIED', 'FAILED', 'BLOCKED']);

const classificationRecord = z.object({
  reference: z.string().min(1).max(200),
  states: z.array(z.enum(CLASSIFICATION_STATES)).min(1).max(CLASSIFICATION_STATES.length),
  evidence: z.array(z.object({
    kind: z.string().min(1).max(80),
    ref: z.string().min(1).max(500),
    observedAt: z.string().datetime().optional(),
  }).strict()).max(50).default([]),
}).strict();

function classifyConsistent(states: readonly ClassificationState[]): { consistent: boolean; defects: string[] } {
  const defects: string[] = [];
  const s = new Set(states);
  if (!states.length || states.some(state => !CLASSIFICATION_STATES.includes(state))) defects.push('INVALID_CLASSIFICATION_STATE');
  if (s.size !== states.length) defects.push('DUPLICATE_CLASSIFICATION_STATE');
  if ([...SIMULATION_FAMILY].some(x => s.has(x)) && [...PRODUCTION_FAMILY].some(x => s.has(x))) {
    defects.push('SIMULATION_AND_PRODUCTION_CONFLICT — a shadow/simulation cannot be classified as production execution');
  }
  if (s.has('COMPLETED') && !s.has('PRODUCTION_EXECUTION')) {
    defects.push('COMPLETED_WITHOUT_EXECUTION_EVIDENCE');
  }
  if (s.has('INDEPENDENTLY_VERIFIED') && !s.has('COMPLETED')) {
    defects.push('VERIFIED_WITHOUT_COMPLETION');
  }
  if (s.has('RUNNING') && [...TERMINAL_FAMILY].some(x => s.has(x))) {
    defects.push('RUNNING_WITH_TERMINAL_STATE');
  }
  return { consistent: defects.length === 0, defects };
}

// Caller-supplied evidence kinds and references are review inputs, not trusted
// receipts. This local projection can only remove contradictory claims. It
// cannot promote dispatch, delivery or acknowledgement to execution; nor can
// it remove a genuine simulation label without authoritative source proof.
function classificationDemotion(states: ClassificationState[]): ClassificationState[] {
  const retained = [...new Set(states.filter(state => !PRODUCTION_FAMILY.has(state)))];
  const corrected = retained.some(state => TERMINAL_FAMILY.has(state))
    ? retained.filter(state => state !== 'RUNNING') : retained;
  return corrected.length ? corrected : ['BLOCKED'];
}

function isClassificationProjection(record: Obj | undefined): record is Obj & { currentStates: ClassificationState[]; lineage: Obj[] } {
  return Boolean(record && Array.isArray(record.currentStates) && record.currentStates.length &&
    record.currentStates.every(state => CLASSIFICATION_STATES.includes(state as ClassificationState)) &&
    Array.isArray(record.lineage));
}

export function classificationInspect(args: Obj, caller?: CallerIdentity) {
  const store = adminStore('classification');
  const ref = args.reference !== undefined ? z.string().min(1).max(200).parse(args.reference) : undefined;
  if (ref) {
    const record = storeGet(store, ref);
    if (!isClassificationProjection(record)) throw new Error(`Local classification projection '${ref}' not found`);
    return { record, consistency: classifyConsistent(record.currentStates), source: 'LOCAL_PROJECTION_ONLY',
      authoritativeSourceVerified: false };
  }
  const records = (store ? store.values() : []).filter(isClassificationProjection);
  const inconsistent = records.filter(r => !classifyConsistent(r.currentStates).consistent);
  return {
    records: records.length,
    inconsistent: inconsistent.map(r => ({ reference: r.reference, defects: classifyConsistent(r.currentStates).defects })),
    model: CLASSIFICATION_STATES, storeAvailable: Boolean(store),
    source: 'LOCAL_PROJECTION_ONLY', authoritativeSourceVerified: false,
  };
}

export function classificationRepairPlan(args: Obj, caller?: CallerIdentity) {
  const observations = z.array(classificationRecord).min(1).max(200).parse(args.observations);
  const store = adminStore('classification');
  const operations: Obj[] = [];
  const seen = new Set<string>();
  for (const obs of observations) {
    if (seen.has(obs.reference)) throw new Error('Duplicate classification observation reference');
    seen.add(obs.reference);
    const check = classifyConsistent(obs.states);
    if (check.consistent) continue;
    const prior = storeGet(store, obs.reference);
    const localRecordMatched = isClassificationProjection(prior) && sha256(prior.currentStates) === sha256(obs.states);
    const corrected = classificationDemotion(obs.states);
    operations.push({
      op: 'CORRECT_LOCAL_CLASSIFICATION_PROJECTION', reference: obs.reference,
      priorStates: obs.states, correctedStates: corrected,
      defects: check.defects, rule: 'Demotion only; preserve simulation; dispatch/delivery/ack are not execution',
      localProjectionOnly: true, localRecordMatched,
      sourceRecordDigest: localRecordMatched ? sha256(prior) : null,
      evidenceStatus: 'UNVERIFIED_CALLER_ASSERTIONS', evidenceReferences: obs.evidence,
      authoritativeSourceVerified: false, executionVerified: false,
    });
  }
  const plan = newPlan('classification', operations, observations, creatorOf(caller));
  const persisted = persistPlan(store, plan);
  const canApply = persisted.persisted && operations.length > 0 && operations.every(op => op.localRecordMatched === true);
  return {
    plan, correctionCount: operations.length, skippedConsistent: observations.length - operations.length,
    persisted: persisted.persisted, storeAvailable: Boolean(store), canApply,
    requiredPhrase: canApply ? `CONFIRM CLASSIFICATION REPAIR APPLY: ${plan.reference}` : null,
    source: 'LOCAL_PROJECTION_ONLY', authoritativeSourceVerified: false,
    blocker: canApply ? null : 'NO_MATCHING_LOCAL_PREIMAGE_OR_NO_CORRECTIONS',
    note: 'Caller evidence remains unverified. This plan cannot update the authoritative orchestration record or promote execution.',
  };
}

export function classificationRepairApply(args: Obj, corrId: string, caller?: CallerIdentity) {
  requireScope('write', caller);
  const planId = z.string().min(1).max(200).parse(args.planId);
  const store = adminStore('classification');
  const plan = storeGet(store, planId) as unknown as PlanRecord | undefined;
  if (!store || !plan || plan.domain !== 'classification') throw new Error(`Classification repair plan '${planId}' not found`);
  if (plan.state !== 'PLANNED') throw new Error(`Plan '${planId}' is ${plan.state}; not applicable without reconciliation`);
  requireConfirm(`CONFIRM CLASSIFICATION REPAIR APPLY: ${planId}`, args.confirm);
  if (!plan.operations.length || sha256(plan.operations) !== plan.planSha256) throw new Error('Invalid or empty classification plan');
  // Preflight all targets before reserving the one-shot application. Legacy
  // plans and caller-only records never acquire a trusted local preimage.
  const validate = (op: Obj, prior: Obj | undefined): void => {
    if (op.op !== 'CORRECT_LOCAL_CLASSIFICATION_PROJECTION' || op.localProjectionOnly !== true ||
        op.localRecordMatched !== true || !isClassificationProjection(prior) ||
        sha256(prior) !== op.sourceRecordDigest || sha256(prior.currentStates) !== sha256(op.priorStates) ||
        sha256(classificationDemotion(prior.currentStates)) !== sha256(op.correctedStates)) {
      throw new Error('Local classification preimage unavailable, stale, or correction not permitted');
    }
  };
  for (const op of plan.operations) validate(op, store.get(String(op.reference)));
  const reserved = appendEvent({ ...plan, state: 'BLOCKED' as const,
    blocker: 'APPLICATION_IN_PROGRESS_RECONCILE_IF_INTERRUPTED' }, 'LOCAL_PROJECTION_APPLY_RESERVED', { correlationId: corrId });
  store.update(planId, current => {
    if (current.state !== 'PLANNED' || sha256(current) !== sha256(plan)) throw new Error('Classification plan changed');
    return reserved as unknown as Record<string, unknown>;
  });

  let applied = 0;
  try {
    for (const op of plan.operations) {
      const ref = String(op.reference);
      store.update(ref, prior => {
        validate(op, prior);
        if (!isClassificationProjection(prior)) throw new Error('Local classification projection not available');
        const event = { at: now(), event: 'LOCAL_CLASSIFICATION_PROJECTION_CORRECTION', planId, correlationId: corrId,
          priorStates: op.priorStates, correctedStates: op.correctedStates, defects: op.defects, rule: op.rule,
          authoritativeSourceVerified: false, executionVerified: false };
        return { ...prior, currentStates: op.correctedStates, lineage: [...prior.lineage, event] };
      });
      const readback = store.get(ref);
      if (!isClassificationProjection(readback) || sha256(readback.currentStates) !== sha256(op.correctedStates)) {
        throw new Error('Local correction readback unavailable');
      }
      applied++;
    }
  } catch {
    const blocked = appendEvent({ ...reserved, blocker: 'LOCAL_STORE_CONFLICT_OR_READBACK_FAILED' },
      'LOCAL_PROJECTION_APPLY_INTERRUPTED', { verifiedLocalCorrections: applied, correlationId: corrId });
    persistPlan(store, blocked);
    return { planId, applied, state: blocked.state, blocker: blocked.blocker,
      authoritativeSourceApplied: false, authoritativeSourceVerified: false, reconciliationRequired: true };
  }
  const updated = appendEvent({ ...reserved, state: 'APPLY_APPROVED' as const, blocker: null },
    'LOCAL_PROJECTION_CORRECTIONS_READ_BACK', { applied, correlationId: corrId });
  persistPlan(store, updated);
  return { planId, applied, state: updated.state, localProjectionApplied: true,
    authoritativeSourceApplied: false, authoritativeSourceVerified: false, executionVerified: false,
    note: 'Local projection corrected and read back; authoritative orchestration repair requires a separate verified source binding.' };
}

// ═══════════════════════════════════════════════════════════════════════════
// fleet.response.* — durable response reconciliation (3 tools)
// ═══════════════════════════════════════════════════════════════════════════

export async function fleetResponseInspect(deps: AdminDeps, corrId: string) {
  const store = deps.agentMailboxStore;
  if (!store) return { storeAvailable: false, status: 'MAILBOX_STORE_NOT_CONFIGURED' };
  const historical = new Map((store.values() as unknown as AgentMailboxRecord[])
    .filter(r => r.direction === 'outbound').map(r => [r.messageId, r]));
  // Read-only projection: verify previously persisted signatures; a live feed
  // read on its own does not write or establish recipient acknowledgement.
  const view = reconcileAgentMailbox(store, []);
  return {
    storeAvailable: true, receiptSourceConfigured: Boolean(deps.agentMailFeed), feedObserved: false,
    summary: agentMailboxSummary(view.outbound, view.inboundCount),
    outbound: view.outbound.map(r => ({
      messageId: r.messageId, to: r.to, state: r.state,
      historicalState: historical.get(r.messageId)?.state ?? null,
      attempts: r.attempts, deadLettered: r.deadLettered, correlationId: r.correlationId,
      ackedAtUtc: r.ackedAtUtc, respondedAtUtc: null, updatedAt: r.updatedAt,
      recipientAcknowledged: r.state === 'ACKED', executionVerified: false,
    })),
    note: 'Only pinned recipient signatures bind a durable receipt. Historical terminal labels are not proof of acknowledgement or execution.',
  };
}

export function fleetResponseReconcilePlan(deps: AdminDeps, caller?: CallerIdentity, filter?: unknown) {
  const store = deps.agentMailboxStore;
  if (!store) throw new Error('Agent mailbox store not configured');
  const correlation = filter === undefined ? undefined : z.string().uuid().parse(filter);
  const historical = new Map((store.values() as unknown as AgentMailboxRecord[])
    .filter(r => r.direction === 'outbound' && (!correlation || r.correlationId === correlation))
    .map(r => [r.messageId, r]));
  const outbound = reconcileAgentMailbox(store, [], correlation).outbound;
  const candidates = outbound.filter(r => r.state !== 'ACKED');
  const operations: Obj[] = candidates.slice(0, 100).map(r => ({
    op: 'RECONCILE_SIGNED_RECEIPT_ONLY', messageId: r.messageId,
    to: r.to, correlationId: r.correlationId, state: r.state,
    historicalState: historical.get(r.messageId)?.state ?? null,
    mailboxPreimageSha256: sha256(historical.get(r.messageId)),
    note: 'No automatic redispatch: an uncertain transport outcome may have reached the recipient.',
  }));
  const plan = newPlan('fleet-response', operations, operations.map(op => op.mailboxPreimageSha256),
    creatorOf(caller));
  const persisted = persistPlan(adminStore('fleet-response'), plan);
  const canApply = persisted.persisted && operations.length > 0 && Boolean(deps.agentMailFeed);
  return {
    plan, candidateCount: operations.length, remainingCandidates: candidates.length - operations.length,
    unackedStillWaiting: candidates.filter(r => r.state === 'DELIVERED' || r.state === 'QUEUED').length,
    persisted: persisted.persisted, canApply,
    requiredPhrase: canApply ? `CONFIRM FLEET RESPONSE APPLY: ${plan.reference}` : null,
    note: 'Resolve authenticated recipient-commit receipts only; never replay the original dispatch.',
  };
}

export async function fleetResponseReconcileApply(args: Obj, deps: AdminDeps, corrId: string, caller?: CallerIdentity) {
  requireScope('write', caller);
  const planId = z.string().min(1).max(200).parse(args.planId);
  const store = adminStore('fleet-response');
  const plan = storeGet(store, planId) as unknown as PlanRecord | undefined;
  if (!store || !plan || plan.domain !== 'fleet-response') throw new Error(`Fleet response plan '${planId}' not found`);
  if (plan.state !== 'PLANNED') throw new Error(`Plan '${planId}' is ${plan.state}; not applicable without reconciliation`);
  requireConfirm(`CONFIRM FLEET RESPONSE APPLY: ${planId}`, args.confirm);
  const mailbox = deps.agentMailboxStore;
  const feedReader = deps.agentMailFeed;
  if (!mailbox || !feedReader) throw new Error('Authenticated recipient receipt channel unavailable');
  if (!plan.operations.length || sha256(plan.operations) !== plan.planSha256 ||
      plan.operations.some(op => op.op !== 'RECONCILE_SIGNED_RECEIPT_ONLY')) {
    throw new Error('Invalid, legacy redelivery, or empty fleet response plan');
  }
  // Every target is bound to the durable record. Existing correlations must
  // never be resubmitted, even if the previous HTTP request returned an error.
  const validate = (op: Obj) => {
    const raw = mailbox.get(String(op.messageId)) as unknown as AgentMailboxRecord | undefined;
    if (!raw || raw.direction !== 'outbound' || raw.to !== op.to || raw.correlationId !== op.correlationId ||
        sha256(raw) !== op.mailboxPreimageSha256) throw new Error('Fleet response mailbox preimage stale or unavailable');
    return raw;
  };
  for (const op of plan.operations) validate(op);
  const reserved = appendEvent({ ...plan, state: 'BLOCKED' as const, blocker: 'RECEIPT_RECONCILIATION_IN_PROGRESS' },
    'RECEIPT_RECONCILIATION_RESERVED', { correlationId: corrId });
  store.update(planId, prior => {
    if (prior.state !== 'PLANNED' || sha256(prior) !== sha256(plan)) throw new Error('Fleet response plan changed');
    return reserved as unknown as Record<string, unknown>;
  });
  const results: Obj[] = [];
  for (const op of plan.operations) {
    const messageId = String(op.messageId);
    try {
      const original = validate(op);
      const feed = await feedReader(corrId, original.correlationId);
      if (!Array.isArray(feed)) throw new Error('Invalid recipient feed');
      validate(op);
      // A receipt must select this precise record. The mailbox verifier then
      // verifies cryptographic identity, recipient, message, timing and correlation.
      const exact = feed.filter(entry => {
        const value = (entry as { value?: Obj } | null)?.value;
        return value?.['inReplyTo'] === original.correlationId &&
          typeof value['message'] === 'string' && value['message'].startsWith('agent-ack:' + messageId + ':');
      });
      reconcileAgentMailbox(mailbox, exact, original.correlationId);
      const readback = reconcileAgentMailbox(mailbox, [], original.correlationId).outbound.find(r => r.messageId === messageId);
      results.push({ messageId, action: readback?.state === 'ACKED' ? 'AUTHENTICATED_RECEIPT_VERIFIED' : 'RECEIPT_NOT_VERIFIED',
        recipientAcknowledged: readback?.state === 'ACKED', executionVerified: false, redispatched: false });
    } catch {
      results.push({ messageId, action: 'RECEIPT_RECONCILIATION_REQUIRED', recipientAcknowledged: false,
        executionVerified: false, redispatched: false });
    }
  }
  const allVerified = results.every(r => r.recipientAcknowledged === true);
  const updated = appendEvent({ ...reserved, state: allVerified ? 'APPLY_APPROVED' as const : 'BLOCKED' as const,
    blocker: allVerified ? null : 'AUTHENTICATED_RECIPIENT_RECEIPT_REQUIRED' }, 'SIGNED_RECEIPT_READBACK', { results });
  persistPlan(store, updated);
  return { planId, results, state: updated.state, blocker: updated.blocker, redispatched: false, executionVerified: false };
}

// ═══════════════════════════════════════════════════════════════════════════
// ledger.provision.* — governed ledger infrastructure provisioning (6 tools)
// ═══════════════════════════════════════════════════════════════════════════

const PROVISION_ARTIFACTS = [
  'ledger_infrastructure', 'tenant_namespace', 'database_schema', 'schema_migration',
  'ledger_configuration', 'ledger_layer', 'journal_structure', 'truth_mesh',
  'finality_mesh', 'slt_integration', 'stl_integration', 'ull_audit_anchor',
  'reconciliation', 'monitoring', 'health_verification',
] as const;
const FORBIDDEN_ARTIFACTS = [
  'financial_balance', 'ledger_posting', 'fund_movement', 'new_authoritative_ledger',
  'settlement_engine', 'postgresql_dependency', 'external_bank_recognition', 'erase_history',
] as const;

const provisionStep = z.object({
  artifact: z.enum(PROVISION_ARTIFACTS),
  name: z.string().min(1).max(120),
  target: z.string().min(1).max(300),
  parameters: z.record(z.unknown()).default({}),
  rollbackHint: z.string().max(300).optional(),
}).strict();

export function ledgerProvisionInspect(args: Obj) {
  const store = adminStore('ledger-provision');
  const ns = args.namespace !== undefined ? z.string().regex(keyRe).parse(args.namespace) : undefined;
  const records = store ? (store.values() as unknown as PlanRecord[]) : [];
  const plans = ns ? records.filter(p => JSON.stringify(p.operations).includes(`"namespace":"${ns}"`)) : records;
  return {
    plans: plans.map(p => ({ planId: p.reference, state: p.state, createdAtUtc: p.createdAtUtc, blocker: p.blocker })),
    storeAvailable: Boolean(store),
    allowedArtifacts: PROVISION_ARTIFACTS,
    forbiddenArtifacts: FORBIDDEN_ARTIFACTS,
    note: 'Provisioning covers infrastructure only. Balances, postings, a second authoritative ledger and external-bank claims are rejected at plan time.',
  };
}

export function ledgerProvisionPlan(args: Obj, caller?: CallerIdentity) {
  const namespace = z.string().regex(keyRe).parse(args.namespace);
  const steps = z.array(provisionStep).min(1).max(100).parse(args.steps);
  for (const step of steps) {
    const blob = JSON.stringify(step).toLowerCase();
    for (const bad of FORBIDDEN_ARTIFACTS) {
      if (blob.includes(bad)) throw new Error(`Provisioning step '${step.name}' references forbidden artifact '${bad}'`);
    }
  }
  const operations = steps.map(s => ({ op: 'PROVISION', namespace, ...s }));
  const plan = newPlan('ledger-provision', operations, { namespace, steps },
    creatorOf(caller));
  const store = adminStore('ledger-provision');
  const persisted = persistPlan(store, plan);
  return {
    plan, persisted: persisted.persisted, storeAvailable: Boolean(store),
    requiredPhrase: `CONFIRM LEDGER PROVISION APPLY: ${plan.reference}`,
    note: 'Plan only. Apply requires KoreNet.Write + exact phrase; artifacts execute through the approved provisioning channel, never a parallel engine.',
  };
}

export async function ledgerProvisionApply(args: Obj, corrId: string, caller?: CallerIdentity) {
  requireScope('write', caller);
  const planId = z.string().min(1).max(200).parse(args.planId);
  const store = adminStore('ledger-provision');
  const plan = storeGet(store, planId) as unknown as PlanRecord | undefined;
  if (!plan) throw new Error(`Provision plan '${planId}' not found`);
  if (plan.state !== 'PLANNED') throw new Error(`Plan '${planId}' is ${plan.state}; not applicable without reconciliation`);
  requireConfirm(`CONFIRM LEDGER PROVISION APPLY: ${planId}`, args.confirm);

  const { updated, delegated, blocker, delegationEvidence } = await delegateAdminPlan(store, plan, corrId,
    process.env['KORENET_LEDGER_PROVISION_URL'], '/ledger/provision/apply',
    'NO_GOVERNED_PROVISION_CHANNEL', 'LEDGER_PROVISION_CHANNEL_HTTP');
  return { planId, state: updated.state, delegated, blocker, delegationEvidence, artifactCount: plan.operations.length };
}

export function ledgerProvisionStatus(args: Obj) {
  const store = adminStore('ledger-provision');
  if (args.planId !== undefined) {
    const planId = z.string().min(1).max(200).parse(args.planId);
    const plan = storeGet(store, planId) as unknown as PlanRecord | undefined;
    if (!plan) throw new Error(`Provision plan '${planId}' not found`);
    return { plan };
  }
  const records = store ? (store.values() as unknown as PlanRecord[]) : [];
  return { plans: records.map(p => ({ planId: p.reference, state: p.state, createdAtUtc: p.createdAtUtc })), storeAvailable: Boolean(store) };
}

export function ledgerProvisionVerify(args: Obj) {
  const store = adminStore('ledger-provision');
  const planId = z.string().min(1).max(200).parse(args.planId);
  const plan = storeGet(store, planId) as unknown as PlanRecord | undefined;
  if (!plan) throw new Error(`Provision plan '${planId}' not found`);
  const applied = plan.state === 'DELEGATED';
  return {
    planId, verified: false, delegationReceiptRecorded: applied,
    status: applied ? 'DELEGATION_RECEIPT_RECORDED' : 'NOT_VERIFIED',
    events: plan.events,
    note: applied
      ? 'Delegation receipt recorded; per-artifact creation evidence must be verified against the provisioning channel, not assumed.'
      : 'No delegation receipt exists — artifacts are not claimed to exist.',
  };
}

export function ledgerProvisionRollback(args: Obj, corrId: string, caller?: CallerIdentity) {
  requireScope('write', caller);
  const planId = z.string().min(1).max(200).parse(args.planId);
  const store = adminStore('ledger-provision');
  const plan = storeGet(store, planId) as unknown as PlanRecord | undefined;
  if (!plan) throw new Error(`Provision plan '${planId}' not found`);
  if (plan.state !== 'DELEGATED' && plan.state !== 'APPLY_APPROVED') {
    throw new Error(`Plan '${planId}' is ${plan.state}; nothing provisioned to roll back`);
  }
  requireConfirm(`CONFIRM LEDGER PROVISION ROLLBACK: ${planId}`, args.confirm);
  const updated = appendEvent({ ...plan, state: 'ROLLED_BACK' as const }, 'ROLLBACK_RECORDED',
    { note: 'Decommission follows each step\'s rollbackHint through the approved channel; historical evidence is never erased' });
  persistPlan(store, updated);
  return { planId, state: 'ROLLED_BACK', correlationId: corrId, auditEventCount: updated.events.length };
}

// ═══════════════════════════════════════════════════════════════════════════
// admin.execution.* — typed governed administrative operations (6 tools)
// ═══════════════════════════════════════════════════════════════════════════

const TYPED_OPERATIONS = [
  { operationType: 'ARGO_RECONCILIATION_SUSPEND', runbookId: 'RB-ARGO-RECONCILIATION-CONTROL-001', action: 'SUSPEND' },
  { operationType: 'ARGO_RECONCILIATION_RESTORE', runbookId: 'RB-ARGO-RECONCILIATION-CONTROL-001', action: 'RESTORE' },
  { operationType: 'KORENET_UMBRELLA_RELEASE', runbookId: 'RB-ARGO-APPSET-MULTICLUSTER-RELEASE-001', action: null },
] as const;

export function adminExecutionInspect(args: Obj) {
  const store = adminStore('admin-execution');
  const records = store ? (store.values() as unknown as PlanRecord[]) : [];
  return {
    executor: executorRequirements(),
    operations: records.map(p => ({ executionId: p.reference, state: p.state, createdAtUtc: p.createdAtUtc })),
    typedOperations: TYPED_OPERATIONS.map(t => t.operationType),
    storeAvailable: Boolean(store),
  };
}

export function adminExecutionPlan(args: Obj, caller?: CallerIdentity) {
  const operationType = z.enum(TYPED_OPERATIONS.map(t => t.operationType) as [string, ...string[]]).parse(args.operationType);
  const mapping = TYPED_OPERATIONS.find(t => t.operationType === operationType)!;
  const parameters = (args.parameters ?? {}) as Record<string, unknown>;
  const operations = [{ op: 'EXECUTE_TYPED_OPERATION', operationType, runbookId: mapping.runbookId, parametersSha256: sha256(parameters) }];
  const plan = newPlan('admin-execution', operations, { operationType, parameters },
    creatorOf(caller));
  const store = adminStore('admin-execution');
  const persisted = persistPlan(store, plan);
  return {
    plan,
    requiredApproval: {
      description: 'Signed RS256 approval envelope bound to runbookId, correlationId, canonical parametersSha256, nonce and ≤5m validity — plus a matching server-side entitlement grant',
      confirmationPhrase: `CONFIRM RUNBOOK EXECUTION: ${mapping.runbookId}`,
      parametersSha256: sha256(parameters),
    },
    persisted: persisted.persisted, storeAvailable: Boolean(store),
  };
}

export async function adminExecutionApply(args: Obj, corrId: string, caller?: CallerIdentity) {
  // Full entitlement chain inside executeGovernedOperation: KoreNet.Execute
  // scope → strict request schema → per-runbook parameter shape → exact
  // confirmation phrase → signed envelope vs server-owned entitlement grant →
  // dedicated mTLS executor. No self-granted privilege path exists.
  const outcome = await executeGovernedOperation(args.execution ?? args);
  const store = adminStore('admin-execution');
  const record = {
    reference: `exec-${(args.execution as Obj | undefined)?.correlationId ?? corrId}`,
    domain: 'admin-execution', state: String(outcome.status), createdAtUtc: now(),
    createdBy: creatorOf(caller),
    preimageSha256: '', planSha256: '', operations: [], approvals: [],
    events: [{ at: now(), event: 'EXECUTION_SUBMITTED', status: outcome.status }],
    blocker: outcome.status === 'BLOCKED' ? 'see executor requirements' : null,
    executionOutcome: outcome,
  } as unknown as PlanRecord & { executionOutcome: unknown };
  try { store?.create(record.reference, record as unknown as Record<string, unknown>); } catch { /* record exists — replay */ }
  return { outcome, recorded: Boolean(store) };
}

export function adminExecutionStatus(args: Obj) {
  const store = adminStore('admin-execution');
  const id = z.string().min(1).max(200).parse(args.executionId ?? args.correlationId);
  const record = storeGet(store, id.startsWith('exec-') ? id : `exec-${id}`);
  if (!record) throw new Error(`Execution '${id}' not found`);
  return { execution: record };
}

export async function adminExecutionVerify(deps: AdminDeps, corrId: string, args: Obj) {
  const store = adminStore('admin-execution');
  const id = z.string().min(1).max(200).parse(args.executionId ?? args.correlationId);
  const record = storeGet(store, id.startsWith('exec-') ? id : `exec-${id}`) as
    (PlanRecord & { executionOutcome?: { outcomeDigest?: string; status?: string } }) | undefined;
  if (!record) throw new Error(`Execution '${id}' not found`);
  let readiness: unknown = null; let readinessError: string | null = null;
  try { readiness = await deps.fleetMcp('control-plane', 'tools/list', {}, corrId); }
  catch (err) { readinessError = err instanceof Error ? err.message.slice(0, 200) : String(err); }
  return {
    executionId: id,
    recordedStatus: record.state,
    outcomeDigest: record.executionOutcome?.outcomeDigest ?? null,
    independentReadback: readiness ? 'CONTROL_PLANE_REACHABLE' : 'UNAVAILABLE',
    readinessError,
    verified: false,
    note: 'Independent completion verification requires the executor outcome receipt and downstream state evidence; a recorded submission is not verification.',
  };
}

export async function adminExecutionRollback(args: Obj, corrId: string, caller?: CallerIdentity) {
  requireScope('execute', caller);
  const executionId = z.string().min(1).max(200).parse(args.executionId);
  const store = adminStore('admin-execution');
  const record = storeGet(store, executionId.startsWith('exec-') ? executionId : `exec-${executionId}`);
  if (!record) throw new Error(`Execution '${executionId}' not found`);
  // Rollback is itself a governed execution: the caller supplies a full signed
  // RESTORE request (e.g. ARGO_RECONCILIATION_RESTORE) — validated and
  // dispatched through the same dedicated mTLS executor path.
  const outcome = await executeGovernedOperation(args['execution'] ?? args['request']);
  const updated = appendEvent(record as unknown as PlanRecord, 'ROLLBACK_SUBMITTED', { status: (outcome as { status?: string }).status });
  store?.update(String(record.reference), () => updated as unknown as Record<string, unknown>);
  return { executionId, rollbackOutcome: outcome };
}

// ═══════════════════════════════════════════════════════════════════════════
// Unified dispatch — called from index.ts REST + MCP wiring
// ═══════════════════════════════════════════════════════════════════════════

export const ADMIN_TOOLS = [
  'gateways.registry.list', 'gateways.registry.get', 'gateways.registry.validate',
  'gateways.discovery.probe',
  'gateways.reconcile.plan', 'gateways.reconcile.apply', 'gateways.reconcile.status', 'gateways.reconcile.rollback',
  'gateways.drift.detect', 'gateways.certification.verify',
  'orchestration.classification.inspect', 'orchestration.classification.repair.plan', 'orchestration.classification.repair.apply',
  'fleet.response.inspect', 'fleet.response.reconcile.plan', 'fleet.response.reconcile.apply',
  'ledger.provision.inspect', 'ledger.provision.plan', 'ledger.provision.apply', 'ledger.provision.status', 'ledger.provision.verify', 'ledger.provision.rollback',
  'admin.execution.inspect', 'admin.execution.plan', 'admin.execution.apply', 'admin.execution.status', 'admin.execution.verify', 'admin.execution.rollback',
] as const;
export type AdminToolName = (typeof ADMIN_TOOLS)[number];

export async function dispatchAdminTool(name: string, args: Obj, corrId: string, deps: AdminDeps, caller?: CallerIdentity) {
  switch (name) {
    case 'gateways.registry.list': return gatewayRegistryList();
    case 'gateways.registry.get': return gatewayRegistryGet(args.key ?? args.server);
    case 'gateways.registry.validate': return gatewayRegistryValidate();
    case 'gateways.discovery.probe': return gatewayDiscoveryProbe(deps, corrId, args.server);
    case 'gateways.reconcile.plan': return gatewayReconcilePlan(deps, corrId, caller);
    case 'gateways.reconcile.apply': return gatewayReconcileApply(args, corrId, caller);
    case 'gateways.reconcile.status': return gatewayReconcileStatus(deps, corrId, args.planId);
    case 'gateways.reconcile.rollback': return gatewayReconcileRollback(args, corrId, caller);
    case 'gateways.drift.detect': return gatewayDriftDetect(deps, corrId);
    case 'gateways.certification.verify': return gatewayCertificationVerify(deps, corrId, args);
    case 'orchestration.classification.inspect': return classificationInspect(args, caller);
    case 'orchestration.classification.repair.plan': return classificationRepairPlan(args, caller);
    case 'orchestration.classification.repair.apply': return classificationRepairApply(args, corrId, caller);
    case 'fleet.response.inspect': return fleetResponseInspect(deps, corrId);
    case 'fleet.response.reconcile.plan': return fleetResponseReconcilePlan(deps, caller, args.filterCorrelationId);
    case 'fleet.response.reconcile.apply': return fleetResponseReconcileApply(args, deps, corrId, caller);
    case 'ledger.provision.inspect': return ledgerProvisionInspect(args);
    case 'ledger.provision.plan': return ledgerProvisionPlan(args, caller);
    case 'ledger.provision.apply': return ledgerProvisionApply(args, corrId, caller);
    case 'ledger.provision.status': return ledgerProvisionStatus(args);
    case 'ledger.provision.verify': return ledgerProvisionVerify(args);
    case 'ledger.provision.rollback': return ledgerProvisionRollback(args, corrId, caller);
    case 'admin.execution.inspect': return adminExecutionInspect(args);
    case 'admin.execution.plan': return adminExecutionPlan(args, caller);
    case 'admin.execution.apply': return adminExecutionApply(args, corrId, caller);
    case 'admin.execution.status': return adminExecutionStatus(args);
    case 'admin.execution.verify': return adminExecutionVerify(deps, corrId, args);
    case 'admin.execution.rollback': return adminExecutionRollback(args, corrId, caller);
    default: throw new Error(`Unknown admin tool '${name}'`);
  }
}

// REST surface spec (mirrors REST_TOOL_SPECS entries in index.ts).
export const ADMIN_TOOL_SPECS: Record<string, { desc: string; props: Record<string, unknown>; required?: string[] }> = {
  'gateways.registry.list': { desc: 'List the canonical gateway registry declarations (kind + tier); not runtime receipts', props: {} },
  'gateways.registry.get': { desc: 'Read one canonical gateway registry entry by key', props: { key: { type: 'string' }, server: { type: 'string' } } },
  'gateways.registry.validate': { desc: 'Validate canonical registry structure — key format, duplicates, canonical gateway count', props: {} },
  'gateways.discovery.probe': { desc: 'Authenticated tools/list + health probe of declared gateways (all, or one server)', props: { server: { type: 'string' } } },
  'gateways.reconcile.plan': { desc: 'Compute a signed reconcile plan between the canonical registry and the live served catalogue', props: {} },
  'gateways.reconcile.apply': { desc: 'STATE-CHANGING — apply a reconcile plan. Requires KoreNet.Write + exact confirm: "CONFIRM GATEWAYS RECONCILE APPLY: <planId>"', props: { planId: { type: 'string' }, confirm: { type: 'string' } }, required: ['planId'] },
  'gateways.reconcile.status': { desc: 'Read reconcile plan state and current live catalogue parity', props: { planId: { type: 'string' } } },
  'gateways.reconcile.rollback': { desc: 'STATE-CHANGING — record rollback of an applied reconcile plan. Requires KoreNet.Write + exact confirm: "CONFIRM GATEWAYS RECONCILE ROLLBACK: <planId>"', props: { planId: { type: 'string' }, confirm: { type: 'string' } }, required: ['planId'] },
  'gateways.drift.detect': { desc: 'Detect live drift between the canonical registry and the served gateway catalogue', props: {} },
  'gateways.certification.verify': { desc: 'Verify one gateway is registered AND discoverable via authenticated tools/list or health probe', props: { server: { type: 'string' } }, required: ['server'] },
  'orchestration.classification.inspect': { desc: 'Inspect local classification projections and consistency defects; never assert authoritative state', props: { reference: { type: 'string' } } },
  'orchestration.classification.repair.plan': { desc: 'Plan conservative local classification demotions; supplied evidence references are unverified', props: { observations: { type: 'array', items: { type: 'object', additionalProperties: true } } }, required: ['observations'] },
  'orchestration.classification.repair.apply': { desc: 'STATE-CHANGING — append local classification projection demotions only, with matched durable preimage. Requires KoreNet.Write + exact confirm: "CONFIRM CLASSIFICATION REPAIR APPLY: <planId>"', props: { planId: { type: 'string' }, confirm: { type: 'string' } }, required: ['planId'] },
  'fleet.response.inspect': { desc: 'Inspect durable agent response mailbox: delivery/ack/response states, dead letters', props: {} },
  'fleet.response.reconcile.plan': { desc: 'Plan authenticated recipient receipt reconciliation without redispatch', props: { filterCorrelationId: { type: 'string' } } },
  'fleet.response.reconcile.apply': { desc: 'STATE-CHANGING — reconcile signed recipient commits only; no redispatch. Requires KoreNet.Write + exact confirm: "CONFIRM FLEET RESPONSE APPLY: <planId>"', props: { planId: { type: 'string' }, confirm: { type: 'string' } }, required: ['planId'] },
  'ledger.provision.inspect': { desc: 'Inspect ledger provisioning plans and the allowed/forbidden artifact model', props: { namespace: { type: 'string' } } },
  'ledger.provision.plan': { desc: 'Plan governed ledger infrastructure provisioning (no balances, postings or parallel ledger)', props: { namespace: { type: 'string' }, steps: { type: 'array', items: { type: 'object', additionalProperties: true } } }, required: ['namespace', 'steps'] },
  'ledger.provision.apply': { desc: 'STATE-CHANGING — apply a provision plan. Requires KoreNet.Write + exact confirm: "CONFIRM LEDGER PROVISION APPLY: <planId>"', props: { planId: { type: 'string' }, confirm: { type: 'string' } }, required: ['planId'] },
  'ledger.provision.status': { desc: 'Read provisioning plan state', props: { planId: { type: 'string' } } },
  'ledger.provision.verify': { desc: 'Verify a provision plan against recorded delegation receipts — not an existence claim', props: { planId: { type: 'string' } }, required: ['planId'] },
  'ledger.provision.rollback': { desc: 'STATE-CHANGING — record provision rollback. Requires KoreNet.Write + exact confirm: "CONFIRM LEDGER PROVISION ROLLBACK: <planId>"', props: { planId: { type: 'string' }, confirm: { type: 'string' } }, required: ['planId'] },
  'admin.execution.inspect': { desc: 'Inspect admin execution records and executor requirements', props: {} },
  'admin.execution.plan': { desc: 'Plan a typed administrative operation; returns the exact signed-approval package required', props: { operationType: { type: 'string' }, parameters: { type: 'object', additionalProperties: true } }, required: ['operationType'] },
  'admin.execution.apply': { desc: 'STATE-CHANGING — submit a signed governed execution through the dedicated mTLS executor (full entitlement chain enforced)', props: { execution: { type: 'object', additionalProperties: true } } },
  'admin.execution.status': { desc: 'Read a recorded execution by id/correlationId', props: { executionId: { type: 'string' }, correlationId: { type: 'string' } } },
  'admin.execution.verify': { desc: 'Independent execution readback — compares recorded outcome digest with control-plane reachability; never promotes a submission to completion', props: { executionId: { type: 'string' }, correlationId: { type: 'string' } } },
  'admin.execution.rollback': { desc: 'STATE-CHANGING — submit a signed RESTORE through the governed executor. Requires KoreNet.Execute scope', props: { executionId: { type: 'string' }, execution: { type: 'object', additionalProperties: true } }, required: ['executionId'] },
};
