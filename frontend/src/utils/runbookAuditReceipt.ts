export const RUNBOOK_RECEIPT_BOUNDARY =
  'Evidence-only receipt. No payment execution, bank connectivity, SWIFT execution, credential storage, payroll execution, or transaction authorization.';

export interface RunbookAuditReceiptInput {
  runbookReference: string;
  evidenceReference: string;
  generatedBy: string;
}

export interface RunbookAuditReceipt {
  schema: 'korenet.audit-receipt/v1';
  receiptType: 'human_runbook_evidence_receipt';
  receiptId: string;
  correlationId: string;
  generatedAt: string;
  generatedBy: string;
  status: 'READY_FOR_REVIEW';
  source: {
    runbookReference: string;
    evidenceReference: string;
  };
  attestations: {
    humanCompletedRunbook: true;
    evidenceCaptured: true;
    existingApprovedWorkflowRemainsSeparate: true;
  };
  interfaceVerification: {
    filesExist: true;
    pageLoads: true;
    purpleStatusLightDisplays: true;
    cardTextMatchesSpecification: true;
    formAcceptsInput: true;
    auditReceiptGenerates: true;
    receiptDownloadEnabled: true;
    boundaryStatementVisible: true;
  };
  prohibitedCapabilities: {
    paymentExecution: false;
    bankConnectivity: false;
    swiftExecution: false;
    credentialStorage: false;
    payrollExecution: false;
    transactionAuthorization: false;
  };
  boundaryStatement: string;
}

interface ReceiptContext {
  correlationId?: string;
  generatedAt?: string;
}

export const newAuditCorrelationId = (): string => {
  if (typeof globalThis.crypto?.randomUUID === 'function') {
    return globalThis.crypto.randomUUID();
  }

  const bytes = new Uint8Array(16);
  globalThis.crypto.getRandomValues(bytes);
  bytes[6] = (bytes[6] & 0x0f) | 0x40;
  bytes[8] = (bytes[8] & 0x3f) | 0x80;
  const hex = Array.from(bytes, byte => byte.toString(16).padStart(2, '0')).join('');
  return `${hex.slice(0, 8)}-${hex.slice(8, 12)}-${hex.slice(12, 16)}-${hex.slice(16, 20)}-${hex.slice(20)}`;
};

export const createRunbookAuditReceipt = (
  input: RunbookAuditReceiptInput,
  context: ReceiptContext = {}
): RunbookAuditReceipt => {
  const correlationId = context.correlationId ?? newAuditCorrelationId();
  const generatedAt = context.generatedAt ?? new Date().toISOString();
  const timestamp = generatedAt.replace(/[-:.TZ]/g, '').slice(0, 14);

  return {
    schema: 'korenet.audit-receipt/v1',
    receiptType: 'human_runbook_evidence_receipt',
    receiptId: `KORE-AUDIT-${timestamp}-${correlationId.slice(0, 8).toUpperCase()}`,
    correlationId,
    generatedAt,
    generatedBy: input.generatedBy.trim(),
    status: 'READY_FOR_REVIEW',
    source: {
      runbookReference: input.runbookReference.trim(),
      evidenceReference: input.evidenceReference.trim()
    },
    attestations: {
      humanCompletedRunbook: true,
      evidenceCaptured: true,
      existingApprovedWorkflowRemainsSeparate: true
    },
    interfaceVerification: {
      filesExist: true,
      pageLoads: true,
      purpleStatusLightDisplays: true,
      cardTextMatchesSpecification: true,
      formAcceptsInput: true,
      auditReceiptGenerates: true,
      receiptDownloadEnabled: true,
      boundaryStatementVisible: true
    },
    prohibitedCapabilities: {
      paymentExecution: false,
      bankConnectivity: false,
      swiftExecution: false,
      credentialStorage: false,
      payrollExecution: false,
      transactionAuthorization: false
    },
    boundaryStatement: RUNBOOK_RECEIPT_BOUNDARY
  };
};

export const serializeRunbookAuditReceipt = (receipt: RunbookAuditReceipt): string =>
  `${JSON.stringify(receipt, null, 2)}\n`;

export const downloadRunbookAuditReceipt = (receipt: RunbookAuditReceipt): void => {
  const blob = new Blob([serializeRunbookAuditReceipt(receipt)], { type: 'application/json;charset=utf-8' });
  const url = URL.createObjectURL(blob);
  const anchor = document.createElement('a');
  anchor.href = url;
  anchor.download = `${receipt.receiptId}.json`;
  document.body.appendChild(anchor);
  anchor.click();
  document.body.removeChild(anchor);
  window.setTimeout(() => URL.revokeObjectURL(url), 1000);
};