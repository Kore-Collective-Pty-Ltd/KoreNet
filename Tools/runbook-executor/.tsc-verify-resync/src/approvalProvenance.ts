import { createHash } from 'node:crypto';
import type { ApprovalEnvelope } from './approvalEnvelope';
import {
  type ApprovalAcceptanceReceipt,
  parseApprovalAcceptanceReceipt,
} from './approvalAcceptanceReceipt';

export type ApprovalProvenanceClaim = {
  schemaVersion: 1;
  eventType: 'RUNBOOK_APPROVAL_ACCEPTED';
  recordedAt: string;
  nonceSha256: string;
  authorityId: string;
  authorityRole: string;
  sourceChannel: string;
  runbookId: string;
  correlationId: string;
  parametersSha256: string;
  algorithm: 'RS256';
  issuedAt: string;
  expiresAt: string;
  envelopeSha256: string;
  signature: string;
  acceptanceReceiptJson: string;
};

export type ApprovalProvenanceRecord = ApprovalProvenanceClaim & {
  recordSha256: string;
};

export type ApprovalProvenanceQuery = {
  correlationId?: string;
  runbookId?: string;
  authorityId?: string;
  limit: number;
};

export type VerifiedApprovalProvenanceRecord = ApprovalProvenanceRecord & {
  integrityValid: boolean;
};

/** Records are keyed by nonce hash, so a partial scan is unordered in time and cannot prove absence. */
export type ApprovalProvenanceQueryResult = {
  records: VerifiedApprovalProvenanceRecord[];
  scanned: number;
  scanComplete: boolean;
};

function canonicalizeRecord(record: Record<string, unknown>): string {
  return JSON.stringify(
    Object.fromEntries(Object.entries(record).sort(([left], [right]) => left.localeCompare(right))),
  );
}

export function sha256(value: string): string {
  return createHash('sha256').update(value, 'utf8').digest('hex');
}

export function createApprovalProvenanceClaim(
  envelope: ApprovalEnvelope,
  recordedAt: Date,
  acceptanceReceipt: ApprovalAcceptanceReceipt,
): ApprovalProvenanceClaim {
  const nonceSha256 = sha256(envelope.nonce);
  const envelopeSha256 = hashApprovalEnvelope(envelope);
  return {
    schemaVersion: 1,
    eventType: 'RUNBOOK_APPROVAL_ACCEPTED',
    recordedAt: recordedAt.toISOString(),
    nonceSha256,
    authorityId: envelope.authorityId,
    authorityRole: envelope.authorityRole,
    sourceChannel: envelope.sourceChannel,
    runbookId: envelope.runbookId,
    correlationId: envelope.correlationId,
    parametersSha256: envelope.parametersSha256,
    algorithm: envelope.algorithm,
    issuedAt: envelope.issuedAt,
    expiresAt: envelope.expiresAt,
    envelopeSha256,
    signature: envelope.signature,
    acceptanceReceiptJson: JSON.stringify(acceptanceReceipt),
  };
}

export function hashApprovalEnvelope(envelope: ApprovalEnvelope): string {
  return sha256(canonicalizeRecord(envelope));
}

export function sealApprovalProvenanceClaim(
  claim: ApprovalProvenanceClaim,
): ApprovalProvenanceRecord {
  return {
    ...claim,
    recordSha256: sha256(canonicalizeRecord(claim)),
  };
}

export function verifyApprovalProvenanceRecord(record: ApprovalProvenanceRecord): boolean {
  try {
    const { recordSha256, ...claim } = record;
    const receipt = parseApprovalAcceptanceReceipt(record.acceptanceReceiptJson);
    return /^[a-f0-9]{64}$/.test(recordSha256)
      && sealApprovalProvenanceClaim(claim).recordSha256 === recordSha256
      && /^[a-f0-9]{64}$/.test(record.nonceSha256)
      && /^[a-f0-9]{64}$/.test(record.parametersSha256)
      && /^[a-f0-9]{64}$/.test(record.envelopeSha256)
      && receipt.correlationId === record.correlationId
      && receipt.runbookId === record.runbookId
      && receipt.authorityId === record.authorityId
      && receipt.nonceSha256 === record.nonceSha256
      && receipt.envelopeSha256 === record.envelopeSha256;
  } catch {
    return false;
  }
}

export function matchesApprovalProvenanceQuery(
  record: ApprovalProvenanceRecord,
  query: ApprovalProvenanceQuery,
): boolean {
  return (!query.correlationId || record.correlationId === query.correlationId)
    && (!query.runbookId || record.runbookId === query.runbookId)
    && (!query.authorityId || record.authorityId === query.authorityId);
}

export function validateApprovalProvenanceQuery(query: ApprovalProvenanceQuery): void {
  if (!Number.isInteger(query.limit) || query.limit < 1 || query.limit > 100) {
    throw new RangeError('Approval provenance query limit must be an integer from 1 to 100');
  }
}
