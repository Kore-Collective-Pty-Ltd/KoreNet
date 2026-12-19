import { readFileSync } from 'node:fs';

export const PIPELINE_PROJECT_READINESS_ACTION = 'VALIDATE_PIPELINE_PROJECT_READINESS';

const READY_RECORD_STATUSES = new Set([
  'EXISTS',
  'CONTENT_PREPARED_FILE_CREATED',
  'PRECEDENCE_POLICY_VERIFIED',
  'REGISTERED_WITH_RECEIPT',
  'EVENT_ROUTING_VERIFIED',
  'EVIDENCE_GAPS_CONSOLIDATED',
  'TOOL_DISCOVERY_AND_REGISTRATION_VERIFIED',
  'LIVE_REGISTRY_VERIFIED_PRODUCTION_PENDING',
  'EVENT_ROUTING_VERIFIED',
]);

const OPERATIONAL_EVIDENCE_STATUSES = new Set([
  'PRECEDENCE_POLICY_VERIFIED',
  'READINESS_BINDINGS_VERIFIED_OPERATIONAL_BINDINGS_PENDING',
  'DISCOVERY_AND_HEARTBEATS_VERIFIED_DELEGATION_PENDING',
  'INBOUND_GRAPH_SUBSCRIPTIONS_VERIFIED_OUTBOUND_PENDING',
  'SERVICE_BUS_ERROR_ROUTING_VERIFIED_EVENTHUB_PENDING',
  'ADDENDUM_REGISTERED_SYSTEM_OF_RECORD_PENDING',
  'CONTROL_PLANE_PARTIAL_KOREPULSE_UNHEALTHY_WATCHDOG_INVENTORY_502',
  'EVIDENCE_GAPS_CONSOLIDATED',
  'TOOL_DISCOVERY_AND_REGISTRATION_VERIFIED',
  'LIVE_REGISTRY_VERIFIED_PRODUCTION_PENDING',
]);

const FORBIDDEN_TRUE_FLAGS = new Set([
  'execute',
  'executionEnabled',
  'moveFunds',
  'movesMoney',
  'mutate',
  'register',
  'settle',
  'transmit',
  'write',
]);

const H2H_MISSING_CONTRACTS = [
  'authorized rail adapter',
  'bank submission endpoint and authentication contract',
  'idempotency and duplicate-submission contract',
  'bank ACK/NACK response schema',
  'settlement evidence contract',
  'reversal and recovery contract',
] as const;

const AUTHORIZED_REGISTRY_WRITE_PATH_RUNBOOKS = new Set([
  'RB-REGISTRATION-VERSION-001',
  'RB-ONE-INSTALL-MANIFEST-001',
]);

const AUTHORIZED_FABRIC_WRITE_PATH_RUNBOOKS = new Set([
  'RB-FABRIC-WRITE-001',
]);

const REGISTRATION_RECEIPT_RUNBOOKS = new Set([
  'RB-REGISTRATION-VERSION-001',
  'RB-OPERATIONAL-DEPLOYMENT-001',
  'RB-ONE-INSTALL-MANIFEST-001',
]);

const OPERATIONAL_CERTIFICATION_RUNBOOKS = new Set([
  'RB-ACCEPTANCE-CERTIFICATION-001',
  'RB-OPERATIONAL-DEPLOYMENT-001',
  'RB-ONE-INSTALL-MANIFEST-001',
]);

const PRODUCTION_DEPLOYMENT_RUNBOOKS = new Set([
  'RB-OPERATIONAL-DEPLOYMENT-001',
  'RB-ONE-INSTALL-MANIFEST-001',
]);

type ManifestRunbook = {
  id: string;
  name: string;
  recordStatus: string;
  executionEnabled?: boolean;
};

type PipelineProjectManifest = {
  manifestId: string;
  manifestVersion: string;
  status: string;
  installation: {
    registrationConfirmed: boolean;
    productionDeploymentConfirmed: boolean;
  };
  runbooks: ManifestRunbook[];
  readiness: {
    overallStatus: string;
    runtimeBindingsVerified: boolean;
    authorizedWritePathAvailable: boolean;
    authorizedRegistryWritePathAvailable: boolean;
    authorizedFabricWritePathAvailable: boolean;
    registrationReceiptPresent: boolean;
    operationalCertificationComplete: boolean;
  };
};

type PipelineProjectRuntimeEvidence = {
  schema: string;
  evidenceId: string;
  manifestId: string;
  manifestVersion: string;
  evidenceBoundary: {
    registrationVerified: boolean;
    readinessBindingsVerified: boolean;
    verificationExecutionsComplete: boolean;
  };
  executions: Array<{
    runbookId: string;
    correlationId: string;
  }>;
};

type PipelineProjectOperationalEvidence = {
  schema: string;
  evidenceId: string;
  evidenceAdvancedRunbooks: string[];
};

export type PipelineProjectReadinessResult = {
  status: 'COMPLETED';
  message: string;
  runbookId: string;
  correlationId: string;
  executedAt: string;
  verificationOnly: true;
  stateChanged: false;
  moneyMoved: false;
  transmissionPerformed: false;
  executionStatus: 'READY_FOR_HUMAN_REVIEW' | 'BLOCKED_MISSING_EVIDENCE';
  manifestId: string;
  manifestVersion: string;
  manifestStatus: string;
  recordStatus: string;
  overallStatus: string;
  runtimeEvidenceId: string;
  evidenceCorrelationId: string;
  operationalEvidenceId: string | null;
  blockers: string[];
};

type ExecuteOptions = {
  runbookId: string;
  parameters: Record<string, unknown>;
  correlationId: string;
  manifestPath: string;
  evidencePath: string;
  operationalEvidencePath: string;
};

function requiredObject(value: unknown, name: string): Record<string, unknown> {
  if (typeof value !== 'object' || value === null || Array.isArray(value)) {
    throw new Error(`Missing required parameter object: ${name}`);
  }
  return value as Record<string, unknown>;
}

function rejectMutationFlags(value: unknown, path = 'parameters'): void {
  if (typeof value !== 'object' || value === null) return;

  if (Array.isArray(value)) {
    value.forEach((entry, index) => rejectMutationFlags(entry, `${path}[${index}]`));
    return;
  }

  for (const [key, entry] of Object.entries(value as Record<string, unknown>)) {
    if (FORBIDDEN_TRUE_FLAGS.has(key) && entry === true) {
      throw new Error(`${path}.${key}=true is not permitted for a verification-only binding`);
    }
    rejectMutationFlags(entry, `${path}.${key}`);
  }
}

function loadManifest(manifestPath: string): PipelineProjectManifest {
  let parsed: unknown;
  try {
    parsed = JSON.parse(readFileSync(manifestPath, 'utf8'));
  } catch (error: unknown) {
    throw new Error(
      `Unable to load canonical Pipeline Project manifest: ${error instanceof Error ? error.message : String(error)}`
    );
  }

  const manifest = requiredObject(parsed, 'manifest');
  if (manifest['manifestId'] !== 'PIPELINE-PROJECT-ONE-INSTALL-001') {
    throw new Error('Canonical Pipeline Project manifestId mismatch');
  }
  if (!Array.isArray(manifest['runbooks']) || manifest['runbooks'].length !== 20) {
    throw new Error('Canonical Pipeline Project manifest must contain exactly 20 runbooks');
  }

  return parsed as PipelineProjectManifest;
}

function loadRuntimeEvidence(
  evidencePath: string,
  manifest: PipelineProjectManifest,
  runbookId: string
): { evidence: PipelineProjectRuntimeEvidence; correlationId: string } {
  let parsed: unknown;
  try {
    parsed = JSON.parse(readFileSync(evidencePath, 'utf8'));
  } catch (error: unknown) {
    throw new Error(
      `Unable to load Pipeline Project runtime evidence: ${error instanceof Error ? error.message : String(error)}`
    );
  }

  const evidence = requiredObject(parsed, 'runtimeEvidence') as PipelineProjectRuntimeEvidence;
  if (evidence.schema !== 'korenet.pipeline-project-runtime-evidence/v1') {
    throw new Error('Pipeline Project runtime evidence schema mismatch');
  }
  if (
    evidence.manifestId !== manifest.manifestId ||
    evidence.manifestVersion !== manifest.manifestVersion
  ) {
    throw new Error('Pipeline Project runtime evidence does not match the canonical manifest');
  }
  if (
    evidence.evidenceBoundary.registrationVerified !== true ||
    evidence.evidenceBoundary.readinessBindingsVerified !== true ||
    evidence.evidenceBoundary.verificationExecutionsComplete !== true
  ) {
    throw new Error('Pipeline Project runtime evidence boundary is incomplete');
  }
  if (!Array.isArray(evidence.executions) || evidence.executions.length !== 20) {
    throw new Error('Pipeline Project runtime evidence must contain exactly 20 executions');
  }

  const records = evidence.executions.filter((execution) => execution.runbookId === runbookId);
  if (records.length !== 1) {
    throw new Error(`Runbook ${runbookId} must appear exactly once in runtime evidence`);
  }
  if (!/^[0-9a-f-]{36}$/.test(records[0].correlationId)) {
    throw new Error(`Runbook ${runbookId} runtime evidence correlationId is invalid`);
  }

  return { evidence, correlationId: records[0].correlationId };
}

function loadOperationalEvidence(
  operationalEvidencePath: string,
  runbookId: string,
  recordStatus: string
): PipelineProjectOperationalEvidence | null {
  if (!OPERATIONAL_EVIDENCE_STATUSES.has(recordStatus)) return null;

  let parsed: unknown;
  try {
    parsed = JSON.parse(readFileSync(operationalEvidencePath, 'utf8'));
  } catch (error: unknown) {
    throw new Error(
      `Unable to load Pipeline Project operational evidence: ${error instanceof Error ? error.message : String(error)}`
    );
  }

  const evidence = requiredObject(
    parsed,
    'operationalEvidence'
  ) as PipelineProjectOperationalEvidence;
  if (evidence.schema !== 'korenet.pipeline-project-operational-evidence/v1') {
    throw new Error('Pipeline Project operational evidence schema mismatch');
  }
  if (
    !Array.isArray(evidence.evidenceAdvancedRunbooks) ||
    !evidence.evidenceAdvancedRunbooks.includes(runbookId)
  ) {
    throw new Error(`Runbook ${runbookId} is missing from operational evidence`);
  }
  return evidence;
}

export function executePipelineProjectReadiness(
  options: ExecuteOptions
): PipelineProjectReadinessResult {
  const {
    runbookId,
    parameters,
    correlationId,
    manifestPath,
    evidencePath,
    operationalEvidencePath,
  } = options;
  rejectMutationFlags(parameters);

  const executionIntent = requiredObject(
    parameters['executionIntentObject'],
    'executionIntentObject'
  );
  if (executionIntent['runbookId'] !== runbookId) {
    throw new Error(`executionIntentObject.runbookId must be ${runbookId}`);
  }
  if (executionIntent['verificationOnly'] !== true) {
    throw new Error('executionIntentObject.verificationOnly must be true');
  }
  if (executionIntent['requestedAction'] !== PIPELINE_PROJECT_READINESS_ACTION) {
    throw new Error(
      `executionIntentObject.requestedAction must be ${PIPELINE_PROJECT_READINESS_ACTION}`
    );
  }

  const manifest = loadManifest(manifestPath);
  const runtimeEvidence = loadRuntimeEvidence(evidencePath, manifest, runbookId);
  const records = manifest.runbooks.filter((runbook) => runbook.id === runbookId);
  if (records.length !== 1) {
    throw new Error(`Runbook ${runbookId} must appear exactly once in the canonical manifest`);
  }

  const record = records[0];
  const operationalEvidence = loadOperationalEvidence(
    operationalEvidencePath,
    runbookId,
    record.recordStatus
  );
  const blockers: string[] = [];
  if (!READY_RECORD_STATUSES.has(record.recordStatus)) {
    blockers.push(`manifest recordStatus is ${record.recordStatus}`);
  }
  if (!manifest.readiness.runtimeBindingsVerified) {
    blockers.push('manifest readiness.runtimeBindingsVerified is false');
  }
  if (
    AUTHORIZED_REGISTRY_WRITE_PATH_RUNBOOKS.has(runbookId) &&
    !manifest.readiness.authorizedRegistryWritePathAvailable
  ) {
    blockers.push('manifest readiness.authorizedRegistryWritePathAvailable is false');
  }
  if (
    AUTHORIZED_FABRIC_WRITE_PATH_RUNBOOKS.has(runbookId) &&
    !manifest.readiness.authorizedFabricWritePathAvailable
  ) {
    blockers.push('manifest readiness.authorizedFabricWritePathAvailable is false');
  }
  if (
    REGISTRATION_RECEIPT_RUNBOOKS.has(runbookId) &&
    !manifest.readiness.registrationReceiptPresent
  ) {
    blockers.push('manifest readiness.registrationReceiptPresent is false');
  }
  if (
    OPERATIONAL_CERTIFICATION_RUNBOOKS.has(runbookId) &&
    !manifest.readiness.operationalCertificationComplete
  ) {
    blockers.push('manifest readiness.operationalCertificationComplete is false');
  }
  if (!manifest.installation.registrationConfirmed) {
    blockers.push('manifest installation.registrationConfirmed is false');
  }
  if (
    PRODUCTION_DEPLOYMENT_RUNBOOKS.has(runbookId) &&
    !manifest.installation.productionDeploymentConfirmed
  ) {
    blockers.push('manifest installation.productionDeploymentConfirmed is false');
  }
  if (record.executionEnabled === false) {
    blockers.push('manifest record executionEnabled is false');
  }
  if (runbookId === 'RB-VECTOR-ZULU-H2H-EXECUTE-V1') {
    blockers.push(...H2H_MISSING_CONTRACTS);
  }

  const executionStatus = blockers.length === 0
    ? 'READY_FOR_HUMAN_REVIEW'
    : 'BLOCKED_MISSING_EVIDENCE';

  return {
    status: 'COMPLETED',
    message:
      executionStatus === 'READY_FOR_HUMAN_REVIEW'
        ? `${record.name} readiness evidence is complete and awaits human approval.`
        : `${record.name} remains blocked; no mutation or transmission was performed.`,
    runbookId,
    correlationId,
    executedAt: new Date().toISOString(),
    verificationOnly: true,
    stateChanged: false,
    moneyMoved: false,
    transmissionPerformed: false,
    executionStatus,
    manifestId: manifest.manifestId,
    manifestVersion: manifest.manifestVersion,
    manifestStatus: manifest.status,
    recordStatus: record.recordStatus,
    overallStatus: manifest.readiness.overallStatus,
    runtimeEvidenceId: runtimeEvidence.evidence.evidenceId,
    evidenceCorrelationId: runtimeEvidence.correlationId,
    operationalEvidenceId: operationalEvidence?.evidenceId ?? null,
    blockers,
  };
}
