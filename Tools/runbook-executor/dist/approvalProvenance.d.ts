import type { ApprovalEnvelope } from './approvalEnvelope';
import { type ApprovalAcceptanceReceipt } from './approvalAcceptanceReceipt';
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
export declare function sha256(value: string): string;
export declare function createApprovalProvenanceClaim(envelope: ApprovalEnvelope, recordedAt: Date, acceptanceReceipt: ApprovalAcceptanceReceipt): ApprovalProvenanceClaim;
export declare function hashApprovalEnvelope(envelope: ApprovalEnvelope): string;
export declare function sealApprovalProvenanceClaim(claim: ApprovalProvenanceClaim): ApprovalProvenanceRecord;
export declare function verifyApprovalProvenanceRecord(record: ApprovalProvenanceRecord): boolean;
export declare function matchesApprovalProvenanceQuery(record: ApprovalProvenanceRecord, query: ApprovalProvenanceQuery): boolean;
export declare function validateApprovalProvenanceQuery(query: ApprovalProvenanceQuery): void;
//# sourceMappingURL=approvalProvenance.d.ts.map