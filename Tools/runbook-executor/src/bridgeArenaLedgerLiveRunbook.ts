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
 * RB-OMEGAFINAL-BRIDGE-ARENA-LEDGERLIVE-ROLLOUT-001 — stage-evidence verifier.
 *
 * The spec (config/runbooks/RB-OMEGAFINAL-BRIDGE-ARENA-LEDGERLIVE-ROLLOUT-001.yaml)
 * is PREPARED_NOT_DEPLOYED: seven stages (S01 migration → S07 handoff) each
 * behind an owner/CI/health/sign-off gate. This dispatcher verifies the
 * declared deployment artifacts are present in the image and evaluates sealed
 * per-stage evidence. It applies no migration, builds no image, and touches
 * no cluster — every stage action remains delegated to its declared gate.
 */

export const BRIDGE_ARENA_LEDGERLIVE_ROLLOUT_RUNBOOK_ID =
  'RB-OMEGAFINAL-BRIDGE-ARENA-LEDGERLIVE-ROLLOUT-001';

function repoRoot(): string {
  return process.env['REPO_ROOT'] ?? process.cwd();
}

const STAGES = [
  { stageId: 'S01_applyMigration', gate: 'ownerApproval', irreversible: true },
  { stageId: 'S02_buildImages', gate: 'ci', irreversible: false },
  { stageId: 'S03_deployContinentalBridge', gate: 'healthGate', irreversible: false },
  { stageId: 'S04_deployLedgerLive', gate: 'healthGate', irreversible: false },
  { stageId: 'S05_deployArena', gate: 'healthGate', irreversible: false },
  { stageId: 'S06_smokeTests', gate: 'automated', irreversible: false },
  { stageId: 'S07_handoff', gate: 'ownerSignOff', irreversible: false },
] as const;

const DEPLOY_ARTIFACTS = [
  'db/azure-sql/030_bridge_arena_ledgerlive.sql',
  'services/continental-bridge/k8s.yaml',
  'services/arena/k8s.yaml',
  'services/payment-confirmation-fabric/k8s.yaml',
  'manifests/continental-bridge.desired-state.json',
  'manifests/arena.desired-state.json',
  'manifests/ledger-live-bridge.desired-state.json',
] as const;

const MANIFEST_KEYS = {
  'manifests/continental-bridge.desired-state.json': 'continentalBridge',
  'manifests/arena.desired-state.json': 'arena',
  'manifests/ledger-live-bridge.desired-state.json': 'ledgerLiveBridge',
} as const;

const OPEN_BLOCKERS = [
  'G1: no live bank acknowledgement channel credentialed (all bank profiles AVAILABLE_CREDENTIAL_MISSING)',
  'G2: no live bank statement/ledger feed — ledger sources registry is empty by design until credentialed',
  'G3: no live bank-originated ledger evidence to ingest',
  'PCF deployed version is 1.0.9; this rollout advances it to 1.3.0',
];

export type BridgeStageResult = {
  stageId: string;
  gate: string;
  irreversible: boolean;
  status: 'PENDING' | 'EVIDENCED';
  detail: string;
  evidenceDigest?: string;
};

export type BridgeArenaLedgerLiveRunbookResult = {
  status: 'COMPLETED';
  message: string;
  runbookId: typeof BRIDGE_ARENA_LEDGERLIVE_ROLLOUT_RUNBOOK_ID;
  correlationId: string;
  executedAt: string;
  verificationOnly: true;
  executionStatus: 'STAGE_EVIDENCE_EVALUATED';
  artifacts: { path: string; present: boolean; sha256?: string; digestVerified?: boolean }[];
  stages: BridgeStageResult[];
  evidencedStageCount: number;
  verdict: 'READY' | 'NOT_READY';
  appliesMigration: false;
  buildsImages: false;
  touchesCluster: false;
  openBlockers: string[];
};

function requiredObject(value: unknown, name: string): Record<string, unknown> {
  if (typeof value !== 'object' || value === null || Array.isArray(value)) {
    throw new Error(`Missing required parameter object: ${name}`);
  }
  return value as Record<string, unknown>;
}

function evaluateStage(
  stageId: string,
  gate: string,
  irreversible: boolean,
  stageEvidence: Record<string, string>
): BridgeStageResult {
  const digest = stageEvidence[stageId];
  if (!digest) {
    return { stageId, gate, irreversible, status: 'PENDING', detail: 'no sealed evidence supplied' };
  }
  try {
    const verified = verifyEvidenceArtifact(digest);
    const attested = artifactAttests(verified.artifact, 'stageId', stageId, [
      'PASS',
      'PASSED',
      'VERIFIED',
      'COMPLETED',
    ]);
    const ownerGateSatisfied = !irreversible || verified.artifact['ownerApproval'] === true;
    if (attested && ownerGateSatisfied) {
      return {
        stageId,
        gate,
        irreversible,
        status: 'EVIDENCED',
        evidenceDigest: digest,
        detail: `sealed evidence ${digest.slice(0, 16)}… verified byte-exact and attests ${stageId} gate pass`,
      };
    }
    return {
      stageId,
      gate,
      irreversible,
      status: 'PENDING',
      evidenceDigest: digest,
      detail: attested
        ? `evidence ${digest.slice(0, 16)}… attests ${stageId} but ownerApproval is not asserted — irreversible stage stays PENDING`
        : `evidence ${digest.slice(0, 16)}… verified byte-exact but does not attest ${stageId} gate pass`,
    };
  } catch (error) {
    if (error instanceof EvidenceNotFoundError) {
      return {
        stageId,
        gate,
        irreversible,
        status: 'PENDING',
        evidenceDigest: digest,
        detail: `declared evidence digest ${digest.slice(0, 16)}… absent from the evidence store`,
      };
    }
    throw error;
  }
}

export function executeBridgeArenaLedgerLiveRunbook(options: {
  parameters: Record<string, unknown>;
  correlationId: string;
}): BridgeArenaLedgerLiveRunbookResult {
  const { parameters, correlationId } = options;
  const allowed = new Set(['executionIntentObject', 'stageEvidence', 'manifestDigests']);
  const unexpected = Object.keys(parameters).filter((key) => !allowed.has(key));
  if (unexpected.length > 0) {
    throw new Error(`Unsupported parameters: ${unexpected.join(', ')}`);
  }

  const intent = requiredObject(parameters['executionIntentObject'], 'executionIntentObject');
  if (intent['runbookId'] !== BRIDGE_ARENA_LEDGERLIVE_ROLLOUT_RUNBOOK_ID) {
    throw new Error(`executionIntentObject.runbookId must be ${BRIDGE_ARENA_LEDGERLIVE_ROLLOUT_RUNBOOK_ID}`);
  }
  if (intent['requestedAction'] !== 'VERIFY_BRIDGE_ARENA_LEDGERLIVE_STAGE_EVIDENCE') {
    throw new Error(
      'executionIntentObject.requestedAction must be VERIFY_BRIDGE_ARENA_LEDGERLIVE_STAGE_EVIDENCE'
    );
  }

  const digestRecord = (name: string): Record<string, string> => {
    const value = parameters[name];
    if (value === undefined) return {};
    return Object.fromEntries(
      Object.entries(requiredObject(value, name)).map(([key, digest]) => [
        key,
        normalizeEvidenceDigest(digest, `${name}.${key}`),
      ])
    );
  };
  const stageEvidence = digestRecord('stageEvidence');
  const manifestDigests = digestRecord('manifestDigests');
  const knownStageIds = new Set<string>(STAGES.map((stage) => stage.stageId));
  const unknownStages = Object.keys(stageEvidence).filter((id) => !knownStageIds.has(id));
  if (unknownStages.length > 0) {
    throw new Error(`stageEvidence contains unknown stageIds: ${unknownStages.join(', ')}`);
  }
  const knownManifestKeys = new Set<string>(Object.values(MANIFEST_KEYS));
  const unknownManifests = Object.keys(manifestDigests).filter((key) => !knownManifestKeys.has(key));
  if (unknownManifests.length > 0) {
    throw new Error(`manifestDigests contains unknown keys: ${unknownManifests.join(', ')}`);
  }

  const artifacts = DEPLOY_ARTIFACTS.map((repoRelative) => {
    const absolute = join(repoRoot(), repoRelative);
    if (!existsSync(absolute)) {
      return { path: repoRelative, present: false };
    }
    const sha256 = createHash('sha256').update(readFileSync(absolute)).digest('hex');
    const manifestKey = (MANIFEST_KEYS as Record<string, string>)[repoRelative];
    const declaredDigest = manifestKey ? manifestDigests[manifestKey] : undefined;
    if (declaredDigest !== undefined && declaredDigest !== sha256) {
      throw new Error(`manifest ${repoRelative} does not match declared digest`);
    }
    return { path: repoRelative, present: true, sha256, digestVerified: declaredDigest !== undefined };
  });

  const stages = STAGES.map((stage) =>
    evaluateStage(stage.stageId, stage.gate, stage.irreversible, stageEvidence)
  );
  const evidencedStageCount = stages.filter((stage) => stage.status === 'EVIDENCED').length;
  const artifactsPresent = artifacts.every((artifact) => artifact.present);
  const ready = evidencedStageCount === STAGES.length && artifactsPresent;

  return {
    status: 'COMPLETED',
    message:
      `Bridge/Arena/Ledger-Live stage-evidence evaluation complete: ${evidencedStageCount}/` +
      `${STAGES.length} stages evidenced; ${artifacts.filter((a) => a.present).length}/` +
      `${artifacts.length} deploy artifacts present; verdict ${ready ? 'READY' : 'NOT_READY'}. ` +
      'No migration applied, no image built, no cluster touched.',
    runbookId: BRIDGE_ARENA_LEDGERLIVE_ROLLOUT_RUNBOOK_ID,
    correlationId,
    executedAt: new Date().toISOString(),
    verificationOnly: true,
    executionStatus: 'STAGE_EVIDENCE_EVALUATED',
    artifacts,
    stages,
    evidencedStageCount,
    verdict: ready ? 'READY' : 'NOT_READY',
    appliesMigration: false,
    buildsImages: false,
    touchesCluster: false,
    openBlockers: ready ? [] : OPEN_BLOCKERS.slice(),
  };
}
