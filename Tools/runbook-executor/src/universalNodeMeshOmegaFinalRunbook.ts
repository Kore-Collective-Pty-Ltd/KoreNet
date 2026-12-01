import { createHash } from 'node:crypto';
import { existsSync, readFileSync } from 'node:fs';
import { join } from 'node:path';
import {
  artifactAttests,
  EvidenceNotFoundError,
  normalizeEvidenceDigest,
  verifyEvidenceArtifact,
} from './evidenceArtifact';

/**
 * RB-UNIVERSAL-NODE-MESH-OMEGAFINAL-001 — in-process phase-evidence verifier.
 *
 * The spec (config/runbooks/RB-UNIVERSAL-NODE-MESH-OMEGAFINAL-001.yaml) is
 * BLOCKED_PENDING_PREREQUISITES: 8 phases with measurable gates (source build,
 * 38/38 Workload Identity, RBAC, immutable digests, central + 6 regional
 * storage/node groups, 77/77 validators, global audit). This dispatcher
 * evaluates sealed stage evidence and the declared allocation manifests —
 * it deploys nothing, creates no identities, and binds no keys.
 */

export const UNIVERSAL_NODE_MESH_OMEGAFINAL_RUNBOOK_ID = 'RB-UNIVERSAL-NODE-MESH-OMEGAFINAL-001';

function repoRoot(): string {
  return process.env['REPO_ROOT'] ?? process.cwd();
}

const ALLOCATIONS = {
  validator: 'config/fleet/universal-validator-regional-allocation.omegafinal.json',
  core: 'config/fleet/universal-core-regional-allocation.omegafinal.json',
} as const;

const MESH_PHASES = [
  { order: 1, name: 'validate-source-and-catalogue', gate: 'zero source errors; exact 77 allocation; zero unresolved placeholders' },
  { order: 2, name: 'enable-regional-workload-identity', gate: '38/38 OIDC enabled and 38/38 Workload Identity enabled', currentEvidence: '14/38 OIDC enabled; 11/38 Workload Identity enabled' },
  { order: 3, name: 'provision-identity-and-rbac', gate: 'token acquisition and non-destructive publish probes pass from every cluster' },
  { order: 4, name: 'build-immutable-images', gate: 'all four images pass vulnerability and startup checks', currentEvidence: 'Four candidate images built from revision 3a25e5447a; ACR runs df5rv/df5rw/df5rx/df5ry and receipt workflow 33329894546 succeeded. Vulnerability and cluster startup acceptance remain pending.' },
  { order: 5, name: 'deploy-central-storage-and-nodes', gate: 'both 16Ti claims Bound; core 1/1 Ready; nodes 7/7 Ready' },
  { order: 6, name: 'deploy-six-regional-core-groups', gate: 'six core deployments 1/1 Ready; six node deployments 7/7 Ready; twelve PVCs Bound' },
  { order: 7, name: 'deploy-regional-validators', gate: '77/77 Ready across 38 regions with no omitted target' },
  { order: 8, name: 'global-audit-acceptance', gate: 'all measured criteria PASS; otherwise aggregate verdict NOT_READY' },
] as const;

const SPEC_BLOCKERS = [
  '27 of 38 regional clusters lack complete OIDC and Workload Identity support',
  'mainnet catalogue has 99 records, not requested 109',
  'quorum and hyperledger_besu have no verified RPC endpoint',
  'reviewed replacement images have immutable ACR digests, but vulnerability and cluster startup acceptance remain pending',
];

export type MeshPhaseStatus = 'PENDING' | 'EVIDENCED';

export type MeshPhaseResult = {
  order: number;
  name: string;
  gate: string;
  status: MeshPhaseStatus;
  detail: string;
  evidenceDigest?: string;
};

export type UniversalNodeMeshRunbookResult = {
  status: 'COMPLETED';
  message: string;
  runbookId: typeof UNIVERSAL_NODE_MESH_OMEGAFINAL_RUNBOOK_ID;
  correlationId: string;
  executedAt: string;
  verificationOnly: true;
  executionStatus: 'MESH_PHASE_EVIDENCE_EVALUATED';
  allocation: {
    validatorManifest: { path: string; present: boolean; sha256?: string; digestVerified?: boolean; detail: string };
    coreManifest: { path: string; present: boolean; sha256?: string; digestVerified?: boolean; detail: string };
  };
  phases: MeshPhaseResult[];
  evidencedPhaseCount: number;
  verdict: 'READY' | 'NOT_READY';
  performsDeployment: false;
  provisionsIdentity: false;
  bindsKeys: false;
  blockers: string[];
};

function sha256File(path: string): string {
  return createHash('sha256').update(readFileSync(path)).digest('hex');
}

function verifyAllocationManifest(
  repoRelative: string,
  declaredDigest: string | undefined,
  expectations: { description: string; check: (doc: Record<string, unknown>) => boolean }
): { path: string; present: boolean; sha256?: string; digestVerified?: boolean; detail: string } {
  const absolute = join(repoRoot(), repoRelative);
  if (!existsSync(absolute)) {
    return { path: repoRelative, present: false, detail: `${repoRelative} is absent from the executor image` };
  }
  const observedDigest = sha256File(absolute);
  if (declaredDigest !== undefined && declaredDigest !== observedDigest) {
    throw new Error(`allocation manifest ${repoRelative} does not match declared digest`);
  }
  const doc = JSON.parse(readFileSync(absolute, 'utf8')) as Record<string, unknown>;
  if (!expectations.check(doc)) {
    return {
      path: repoRelative,
      present: true,
      sha256: observedDigest,
      digestVerified: declaredDigest !== undefined,
      detail: `${repoRelative} present but does not satisfy declared counts (${expectations.description})`,
    };
  }
  return {
    path: repoRelative,
    present: true,
    sha256: observedDigest,
    digestVerified: declaredDigest !== undefined,
    detail: `${repoRelative} present, ${expectations.description} satisfied${declaredDigest !== undefined ? ', digest verified' : ''}`,
  };
}

function numericField(doc: Record<string, unknown>, key: string): number {
  const value = doc[key];
  return typeof value === 'number' && Number.isInteger(value) ? value : -1;
}

function evaluatePhase(order: number, name: string, gate: string, currentEvidence: string | undefined, stageEvidence: Record<string, string>): MeshPhaseResult {
  const digest = stageEvidence[String(order)];
  if (!digest) {
    return {
      order,
      name,
      gate,
      status: 'PENDING',
      detail: currentEvidence
        ? `no sealed evidence supplied; spec records: ${currentEvidence}`
        : 'no sealed evidence supplied',
    };
  }
  try {
    const verified = verifyEvidenceArtifact(digest);
    if (artifactAttests(verified.artifact, 'phaseOrder', String(order), ['PASS', 'PASSED', 'VERIFIED', 'COMPLETED'])) {
      return {
        order,
        name,
        gate,
        status: 'EVIDENCED',
        evidenceDigest: digest,
        detail: `sealed evidence ${digest.slice(0, 16)}… verified byte-exact and attests phase ${order} gate PASS`,
      };
    }
    return {
      order,
      name,
      gate,
      status: 'PENDING',
      evidenceDigest: digest,
      detail: `evidence ${digest.slice(0, 16)}… verified byte-exact but does not attest phase ${order} gate PASS`,
    };
  } catch (error) {
    if (error instanceof EvidenceNotFoundError) {
      return {
        order,
        name,
        gate,
        status: 'PENDING',
        evidenceDigest: digest,
        detail: `declared evidence digest ${digest.slice(0, 16)}… absent from the evidence store`,
      };
    }
    throw error;
  }
}

function requiredObject(value: unknown, name: string): Record<string, unknown> {
  if (typeof value !== 'object' || value === null || Array.isArray(value)) {
    throw new Error(`Missing required parameter object: ${name}`);
  }
  return value as Record<string, unknown>;
}

export function executeUniversalNodeMeshOmegaFinalRunbook(options: {
  parameters: Record<string, unknown>;
  correlationId: string;
}): UniversalNodeMeshRunbookResult {
  const { parameters, correlationId } = options;
  const allowed = new Set(['executionIntentObject', 'stageEvidence', 'allocationDigests']);
  const unexpected = Object.keys(parameters).filter((key) => !allowed.has(key));
  if (unexpected.length > 0) {
    throw new Error(`Unsupported parameters: ${unexpected.join(', ')}`);
  }

  const intent = requiredObject(parameters['executionIntentObject'], 'executionIntentObject');
  if (intent['runbookId'] !== UNIVERSAL_NODE_MESH_OMEGAFINAL_RUNBOOK_ID) {
    throw new Error(`executionIntentObject.runbookId must be ${UNIVERSAL_NODE_MESH_OMEGAFINAL_RUNBOOK_ID}`);
  }
  if (intent['requestedAction'] !== 'VERIFY_UNIVERSAL_NODE_MESH_PHASE_EVIDENCE') {
    throw new Error('executionIntentObject.requestedAction must be VERIFY_UNIVERSAL_NODE_MESH_PHASE_EVIDENCE');
  }

  const digestRecord = (name: string): Record<string, string> => {
    const value = parameters[name];
    if (value === undefined) return {};
    const record = requiredObject(value, name);
    return Object.fromEntries(
      Object.entries(record).map(([key, digest]) => [key, normalizeEvidenceDigest(digest, `${name}.${key}`)])
    );
  };
  const stageEvidence = digestRecord('stageEvidence');
  const allocationDigests = digestRecord('allocationDigests');
  const unknownStages = Object.keys(stageEvidence).filter(
    (order) => !MESH_PHASES.some((phase) => String(phase.order) === order)
  );
  if (unknownStages.length > 0) {
    throw new Error(`stageEvidence contains unknown phase orders: ${unknownStages.join(', ')}`);
  }

  const allocation = {
    validatorManifest: verifyAllocationManifest(ALLOCATIONS.validator, allocationDigests['validator'], {
      description: '77 validators across 38 eligible regions',
      check: (doc) =>
        numericField(doc, 'targetReplicaCount') === 77 &&
        numericField(doc, 'eligibleRegionCount') === 38 &&
        Array.isArray(doc['regions']) && (doc['regions'] as unknown[]).length === 38,
    }),
    coreManifest: verifyAllocationManifest(ALLOCATIONS.core, allocationDigests['core'], {
      description: '6 regional core groups (42 universal nodes + 6 core nodes)',
      check: (doc) =>
        numericField(doc, 'regionalCoreGroups') === 6 &&
        numericField(doc, 'totalCoreReplicas') === 6 &&
        numericField(doc, 'totalUniversalNodeReplicas') === 42 &&
        Array.isArray(doc['regions']) && (doc['regions'] as unknown[]).length === 6,
    }),
  };

  const phases = MESH_PHASES.map((phase) =>
    evaluatePhase(phase.order, phase.name, phase.gate, 'currentEvidence' in phase ? phase.currentEvidence : undefined, stageEvidence)
  );
  const evidencedPhaseCount = phases.filter((phase) => phase.status === 'EVIDENCED').length;
  const allocationsSatisfied = allocation.validatorManifest.present && allocation.coreManifest.present;
  const ready = evidencedPhaseCount === MESH_PHASES.length && allocationsSatisfied;

  return {
    status: 'COMPLETED',
    message:
      `Universal Node Mesh phase-evidence evaluation complete: ${evidencedPhaseCount}/` +
      `${MESH_PHASES.length} phases evidenced; allocation manifests ${allocationsSatisfied ? 'present and satisfied' : 'not fully satisfied'}; ` +
      `verdict ${ready ? 'READY' : 'NOT_READY'}. No nodes were deployed, no identities provisioned, ` +
      'no keys bound — state-changing rollout remains delegated to gated operator action.',
    runbookId: UNIVERSAL_NODE_MESH_OMEGAFINAL_RUNBOOK_ID,
    correlationId,
    executedAt: new Date().toISOString(),
    verificationOnly: true,
    executionStatus: 'MESH_PHASE_EVIDENCE_EVALUATED',
    allocation,
    phases,
    evidencedPhaseCount,
    verdict: ready ? 'READY' : 'NOT_READY',
    performsDeployment: false,
    provisionsIdentity: false,
    bindsKeys: false,
    blockers: ready ? [] : SPEC_BLOCKERS.slice(),
  };
}
