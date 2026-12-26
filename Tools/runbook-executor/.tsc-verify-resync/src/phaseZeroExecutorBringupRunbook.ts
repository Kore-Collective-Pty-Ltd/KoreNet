export const PHASE_ZERO_EXECUTOR_BRINGUP_RUNBOOK_ID =
  'RB-PHASE0-EXECUTOR-BRINGUP-001';

const TARGET_NAMESPACE = 'korenet-copilot';
const TARGET_DEPLOYMENT = 'mcp-runbook-executor';
const TARGET_CONTAINER = 'mcp-runbook-executor';
const EXECUTOR_IMAGE =
  /^korenetsacr\.azurecr\.io\/mcp\/runbook-executor@sha256:[a-f0-9]{64}$/;
const UUID = /^[0-9a-f]{8}-[0-9a-f]{4}-[1-5][0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$/i;
const ALLOWED_PARAMETERS = new Set([
  'image',
  'sourceSha',
  'buildWorkflowRunId',
  'rolloutWorkflowRunId',
  'attestExistingDeployment',
  'executionIntentObject',
]);

export type PhaseZeroExecutorBringupResult = {
  status: 'COMPLETED';
  message: string;
  runbookId: typeof PHASE_ZERO_EXECUTOR_BRINGUP_RUNBOOK_ID;
  correlationId: string;
  timestampUtc: string;
  eventType: 'PHASE_ZERO_EXECUTOR_DEPLOYMENT_ATTESTED';
  verificationOnly: true;
  executionStatus: 'ATTESTED_EXISTING_DEPLOYMENT';
  sourceSha: string;
  buildWorkflowRunId: string;
  rolloutWorkflowRunId: string;
  deployment: {
    namespace: typeof TARGET_NAMESPACE;
    name: typeof TARGET_DEPLOYMENT;
    container: typeof TARGET_CONTAINER;
    image: string;
    generation: number;
    observedGeneration: number;
    desiredReplicas: number;
    updatedReplicas: number;
    readyReplicas: number;
    availableReplicas: number;
  };
  deploymentChanged: false;
  paymentOrSettlementTriggered: false;
  movementExecuted: false;
};

export type PhaseZeroExecutorBringupOptions = {
  parameters: Record<string, unknown>;
  correlationId: string;
  deploymentSnapshot: unknown;
};

function requiredString(value: unknown, name: string): string {
  if (typeof value !== 'string' || value.trim() === '') {
    throw new Error(`Missing required parameter: ${name}`);
  }
  return value.trim();
}

function requiredObject(value: unknown, name: string): Record<string, unknown> {
  if (typeof value !== 'object' || value === null || Array.isArray(value)) {
    throw new Error(`Missing required parameter object: ${name}`);
  }
  return value as Record<string, unknown>;
}

function requiredNonNegativeInteger(value: unknown, name: string): number {
  if (typeof value !== 'number' || !Number.isInteger(value) || value < 0) {
    throw new Error(`${name} must be a non-negative integer`);
  }
  return value;
}

export function attestPhaseZeroExecutorBringup(
  options: PhaseZeroExecutorBringupOptions
): PhaseZeroExecutorBringupResult {
  const { parameters, correlationId } = options;
  if (!UUID.test(correlationId)) throw new Error('correlationId must be a UUID');
  const unknownParameters = Object.keys(parameters).filter(
    (parameter) => !ALLOWED_PARAMETERS.has(parameter)
  );
  if (unknownParameters.length > 0) {
    throw new Error(`Unsupported Phase-0 attestation parameters: ${unknownParameters.join(', ')}`);
  }
  if (parameters['attestExistingDeployment'] !== true) {
    throw new Error('attestExistingDeployment must be true');
  }

  const image = requiredString(parameters['image'], 'image');
  if (!EXECUTOR_IMAGE.test(image)) {
    throw new Error('image must be an immutable runbook-executor digest');
  }
  const sourceSha = requiredString(parameters['sourceSha'], 'sourceSha').toLowerCase();
  if (!/^[a-f0-9]{40}$/.test(sourceSha)) throw new Error('sourceSha must be a 40-character Git SHA');
  const buildWorkflowRunId = requiredString(
    parameters['buildWorkflowRunId'],
    'buildWorkflowRunId'
  );
  const rolloutWorkflowRunId = requiredString(
    parameters['rolloutWorkflowRunId'],
    'rolloutWorkflowRunId'
  );
  if (!/^\d+$/.test(buildWorkflowRunId) || !/^\d+$/.test(rolloutWorkflowRunId)) {
    throw new Error('workflow run IDs must contain decimal digits only');
  }

  const intent = requiredObject(parameters['executionIntentObject'], 'executionIntentObject');
  if (intent['runbookId'] !== PHASE_ZERO_EXECUTOR_BRINGUP_RUNBOOK_ID) {
    throw new Error('executionIntentObject.runbookId mismatch');
  }
  if (intent['requestedAction'] !== 'ATTEST_EXISTING_PHASE0_EXECUTOR') {
    throw new Error(
      'executionIntentObject.requestedAction must be ATTEST_EXISTING_PHASE0_EXECUTOR'
    );
  }
  if (intent['verificationOnly'] !== true || intent['movesMoney'] !== false) {
    throw new Error('executionIntentObject must be verification-only and movesMoney=false');
  }

  const snapshot = requiredObject(options.deploymentSnapshot, 'deploymentSnapshot');
  const metadata = requiredObject(snapshot['metadata'], 'deploymentSnapshot.metadata');
  const spec = requiredObject(snapshot['spec'], 'deploymentSnapshot.spec');
  const status = requiredObject(snapshot['status'], 'deploymentSnapshot.status');
  if (metadata['name'] !== TARGET_DEPLOYMENT || metadata['namespace'] !== TARGET_NAMESPACE) {
    throw new Error('deployment snapshot is not the fixed Phase-0 executor target');
  }
  const template = requiredObject(spec['template'], 'deploymentSnapshot.spec.template');
  const podSpec = requiredObject(template['spec'], 'deploymentSnapshot.spec.template.spec');
  if (!Array.isArray(podSpec['containers'])) {
    throw new Error('deployment snapshot containers are missing');
  }
  const container = podSpec['containers'].find((candidate) => {
    return typeof candidate === 'object' && candidate !== null && !Array.isArray(candidate) &&
      (candidate as Record<string, unknown>)['name'] === TARGET_CONTAINER;
  }) as Record<string, unknown> | undefined;
  if (!container || container['image'] !== image) {
    throw new Error('deployed executor image does not match the attested immutable digest');
  }

  const generation = requiredNonNegativeInteger(metadata['generation'], 'metadata.generation');
  const observedGeneration = requiredNonNegativeInteger(
    status['observedGeneration'],
    'status.observedGeneration'
  );
  const desiredReplicas = requiredNonNegativeInteger(spec['replicas'], 'spec.replicas');
  const updatedReplicas = requiredNonNegativeInteger(status['updatedReplicas'], 'status.updatedReplicas');
  const readyReplicas = requiredNonNegativeInteger(status['readyReplicas'], 'status.readyReplicas');
  const availableReplicas = requiredNonNegativeInteger(
    status['availableReplicas'],
    'status.availableReplicas'
  );
  const unavailableReplicas = status['unavailableReplicas'] === undefined
    ? 0
    : requiredNonNegativeInteger(status['unavailableReplicas'], 'status.unavailableReplicas');
  if (
    desiredReplicas < 1 ||
    observedGeneration < generation ||
    updatedReplicas !== desiredReplicas ||
    readyReplicas !== desiredReplicas ||
    availableReplicas !== desiredReplicas ||
    unavailableReplicas !== 0
  ) {
    throw new Error('Phase-0 executor deployment is not fully rolled out and available');
  }

  return {
    status: 'COMPLETED',
    message: 'Existing Phase-0 executor deployment attested; no deployment mutation was performed.',
    runbookId: PHASE_ZERO_EXECUTOR_BRINGUP_RUNBOOK_ID,
    correlationId,
    timestampUtc: new Date().toISOString(),
    eventType: 'PHASE_ZERO_EXECUTOR_DEPLOYMENT_ATTESTED',
    verificationOnly: true,
    executionStatus: 'ATTESTED_EXISTING_DEPLOYMENT',
    sourceSha,
    buildWorkflowRunId,
    rolloutWorkflowRunId,
    deployment: {
      namespace: TARGET_NAMESPACE,
      name: TARGET_DEPLOYMENT,
      container: TARGET_CONTAINER,
      image,
      generation,
      observedGeneration,
      desiredReplicas,
      updatedReplicas,
      readyReplicas,
      availableReplicas,
    },
    deploymentChanged: false,
    paymentOrSettlementTriggered: false,
    movementExecuted: false,
  };
}
