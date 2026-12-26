export declare const ARKS_MICROSOFT_LEDGER_ADDENDUM_RUNBOOK_ID = "RB-ARKS-MICROSOFT-LEDGER-ADDENDUM-001";
export declare const LIFE_KORENET_KORENATIONS_LAUNCH_RUNBOOK_ID = "RB-LIFE-KORENET-KORENATIONS-LAUNCH-001";
export type SourceDocumentRunbookId = typeof ARKS_MICROSOFT_LEDGER_ADDENDUM_RUNBOOK_ID | typeof LIFE_KORENET_KORENATIONS_LAUNCH_RUNBOOK_ID;
type SourceDocumentRegistration = {
    runbookId: SourceDocumentRunbookId;
    title: string;
    identifierAssignedBy: "REPOSITORY_REGISTRATION";
    requestedAction: "EXECUTE_COMPLETE_ARKS_LEDGER_CONTROL_REGISTER" | "EXECUTE_COMPLETE_LIFE_LAUNCH_CONTROL_REGISTER";
    sourceDocument: {
        fileName: string;
        sha256: string;
        sizeBytes: number;
        lastModifiedUtc: string;
        documentCorrelationId: string;
    };
    declaredAuthoritativeSourceFileName: string;
    relatedRegisteredRunbookId: string | null;
};
export declare const SOURCE_DOCUMENT_VERIFICATION_RUNBOOKS: Record<SourceDocumentRunbookId, SourceDocumentRegistration>;
export type SourceDocumentVerificationResult = {
    status: "COMPLETED";
    message: string;
    runbookId: SourceDocumentRunbookId;
    correlationId: string;
    executedAt: string;
    verificationOnly: true;
    executionStatus: "REGISTERED_DOCUMENT_IDENTITY_MATCHED";
    registeredDocumentMatched: true;
    verificationScope: "CALLER_SUPPLIED_DOCUMENT_METADATA";
    registration: SourceDocumentRegistration;
    sourceDocumentClaimsIndependentlyVerified: false;
    launchExecuted: false;
    deploymentChanged: false;
    ledgerWritePerformed: false;
    financialActionTaken: false;
    authorityGranted: false;
    limitations: string[];
};
type DispatchOptions = {
    runbookId: SourceDocumentRunbookId;
    parameters: Record<string, unknown>;
    correlationId: string;
};
export declare function dispatchSourceDocumentVerificationRunbook(options: DispatchOptions): SourceDocumentVerificationResult;
export {};
//# sourceMappingURL=sourceDocumentVerificationRunbook.d.ts.map