import {
  OMEGAFINAL_FULL_PRODUCTION_LIVE_RUNBOOK_ID,
  type OmegaFinalDocumentEvidence,
  type OmegaFinalProductionLiveRunbookResult,
  verifyOmegaFinalProductionLiveDocument,
} from './omegaFinalProductionLiveRunbookHandler';

type DispatchOptions = {
  parameters: Record<string, unknown>;
  correlationId: string;
};

function requiredObject(value: unknown, name: string): Record<string, unknown> {
  if (typeof value !== 'object' || value === null || Array.isArray(value)) {
    throw new Error(`Missing required parameter object: ${name}`);
  }
  return value as Record<string, unknown>;
}

function requiredString(value: unknown, name: string): string {
  if (typeof value !== 'string' || value.trim().length === 0) {
    throw new Error(`Missing required parameter: ${name}`);
  }
  return value.trim();
}

export function dispatchOmegaFinalProductionLiveRunbook(
  options: DispatchOptions
): OmegaFinalProductionLiveRunbookResult {
  const { parameters, correlationId } = options;
  const unexpectedParameters = Object.keys(parameters).filter(
    (key) => key !== 'executionIntentObject' && key !== 'documentEvidence'
  );
  if (unexpectedParameters.length > 0) {
    throw new Error(`Unsupported parameters for verification-only runbook: ${unexpectedParameters.join(', ')}`);
  }

  const intent = requiredObject(parameters['executionIntentObject'], 'executionIntentObject');
  if (intent['runbookId'] !== OMEGAFINAL_FULL_PRODUCTION_LIVE_RUNBOOK_ID) {
    throw new Error(`executionIntentObject.runbookId must be ${OMEGAFINAL_FULL_PRODUCTION_LIVE_RUNBOOK_ID}`);
  }
  if (intent['requestedAction'] !== 'EXECUTE_OMEGAFINAL_PRODUCTION_CONTROL_REGISTER') {
    throw new Error(
      'executionIntentObject.requestedAction must be EXECUTE_OMEGAFINAL_PRODUCTION_CONTROL_REGISTER'
    );
  }
  if (intent['verificationOnly'] !== true) {
    throw new Error('executionIntentObject.verificationOnly must be true');
  }

  const evidence = requiredObject(parameters['documentEvidence'], 'documentEvidence');
  const sizeBytes = evidence['sizeBytes'];
  if (typeof sizeBytes !== 'number' || !Number.isSafeInteger(sizeBytes) || sizeBytes <= 0) {
    throw new Error('documentEvidence.sizeBytes must be a positive safe integer');
  }

  const documentEvidence: OmegaFinalDocumentEvidence = {
    fileName: requiredString(evidence['fileName'], 'documentEvidence.fileName'),
    sha256: requiredString(evidence['sha256'], 'documentEvidence.sha256'),
    sizeBytes,
    lastModifiedUtc: requiredString(evidence['lastModifiedUtc'], 'documentEvidence.lastModifiedUtc'),
  };

  return verifyOmegaFinalProductionLiveDocument({ documentEvidence, correlationId });
}
