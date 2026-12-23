import { ARKS_MICROSOFT_LEDGER_ADDENDUM_RUNBOOK_ID, type SourceDocumentVerificationResult } from "./sourceDocumentVerificationRunbook";
export { ARKS_MICROSOFT_LEDGER_ADDENDUM_RUNBOOK_ID };
export declare const ARKS_MICROSOFT_LEDGER_SECTIONS: readonly [{
    readonly sectionId: 1;
    readonly title: "Governance control note";
    readonly purpose: "Preserve human control and the evidence-only Microsoft Ledger boundary.";
}, {
    readonly sectionId: 2;
    readonly title: "Microsoft Ledger evidence layer";
    readonly purpose: "Register permitted evidence records and required receipt metadata.";
}, {
    readonly sectionId: 3;
    readonly title: "Ledger-to-ledger wording";
    readonly purpose: "Restrict ledger-to-ledger activity to digests, hashes, receipts, and evidence references.";
}, {
    readonly sectionId: 4;
    readonly title: "ARKS authority block";
    readonly purpose: "Record that Microsoft Ledger creates no payment, settlement, approval, or agent authority.";
}, {
    readonly sectionId: 5;
    readonly title: "Evidence and source basis";
    readonly purpose: "Register the cited source records without representing them as independently verified.";
}, {
    readonly sectionId: 6;
    readonly title: "Missing live evidence";
    readonly purpose: "Keep live ledger resource, access model, receipt format, and first proof unresolved.";
}, {
    readonly sectionId: 7;
    readonly title: "Machine-readable copy synchronization";
    readonly purpose: "Register the prepared copy-update controls without modifying the authoritative ARKS source.";
}];
type ArksSectionResult = {
    sectionId: number;
    title: string;
    purpose: string;
    status: "CONTROL_REGISTERED";
    classification: "SOURCE_DOCUMENT_CONTROL";
    independentlyVerified: false;
};
export type ArksMicrosoftLedgerRunbookResult = Omit<SourceDocumentVerificationResult, "message" | "runbookId" | "executionStatus" | "verificationScope"> & {
    message: string;
    runbookId: typeof ARKS_MICROSOFT_LEDGER_ADDENDUM_RUNBOOK_ID;
    executionStatus: "COMPLETE_ARKS_LEDGER_CONTROL_REGISTER_EXECUTED";
    verificationScope: "COMPLETE_7_SECTION_ARKS_LEDGER_CONTROL_REGISTER";
    sectionCount: 7;
    sections: ArksSectionResult[];
    operatingControls: {
        evidenceLayerOnly: true;
        appendOnlyAuditAnchor: true;
        transactionReceiptRequired: true;
        sourceRecordHashRequired: true;
        actorIdentityRequired: true;
        authoritativeSourceWritePerformed: false;
        ledgerResourceVerified: false;
        firstLedgerReceiptVerified: false;
        humanAuthorityRequired: true;
        signedApprovalEnvelopeRequired: true;
    };
};
type ExecuteOptions = {
    parameters: Record<string, unknown>;
    correlationId: string;
};
export declare function executeArksMicrosoftLedgerRunbook(options: ExecuteOptions): ArksMicrosoftLedgerRunbookResult;
export declare const ARKS_MICROSOFT_LEDGER_SOURCE_DOCUMENT: {
    fileName: string;
    sha256: string;
    sizeBytes: number;
    lastModifiedUtc: string;
    documentCorrelationId: string;
};
//# sourceMappingURL=arksMicrosoftLedgerRunbookHandler.d.ts.map