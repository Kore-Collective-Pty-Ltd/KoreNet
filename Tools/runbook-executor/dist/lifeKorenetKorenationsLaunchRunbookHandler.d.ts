import { LIFE_KORENET_KORENATIONS_LAUNCH_RUNBOOK_ID, type SourceDocumentVerificationResult } from "./sourceDocumentVerificationRunbook";
export { LIFE_KORENET_KORENATIONS_LAUNCH_RUNBOOK_ID };
export declare const LIFE_KORENET_KORENATIONS_LAUNCH_SECTIONS: readonly [{
    readonly sectionId: 1;
    readonly title: "Current LIFE operating doctrine";
    readonly purpose: "Register the source-of-truth, synchronized-copy, evidence, and human-accountability rules.";
}, {
    readonly sectionId: 2;
    readonly title: "Green-light record";
    readonly purpose: "Record launch, closeout, runtime, deployment, evidence, and verification values as document claims.";
}, {
    readonly sectionId: 3;
    readonly title: "Source control and copy-only rule";
    readonly purpose: "Keep Bryan and Guy as source editors and Bob as synchronized-copy maintainer only.";
}, {
    readonly sectionId: 4;
    readonly title: "Accountability and authority";
    readonly purpose: "Keep authorization, execution, approval, and accountability with authorized humans and operators.";
}, {
    readonly sectionId: 5;
    readonly title: "Evidence and stale-diagnostic handling";
    readonly purpose: "Use current evidence, reject invented records, and name missing evidence explicitly.";
}, {
    readonly sectionId: 6;
    readonly title: "Operational status and live integration treatment";
    readonly purpose: "Separate recorded closeout from continuing Fabric, Treasury, NCD, and telemetry work.";
}, {
    readonly sectionId: 7;
    readonly title: "Machine-readable LIFE block";
    readonly purpose: "Register the launch, source-control, authority, and evidence rules as structured controls.";
}, {
    readonly sectionId: 8;
    readonly title: "Source register";
    readonly purpose: "Register the named source runbook, operational copy, resolution package, and status record.";
}];
type LifeSectionResult = {
    sectionId: number;
    title: string;
    purpose: string;
    status: "CONTROL_REGISTERED";
    classification: "SOURCE_DOCUMENT_CONTROL";
    independentlyVerified: false;
};
export type LifeKorenetKorenationsLaunchRunbookResult = Omit<SourceDocumentVerificationResult, "message" | "runbookId" | "executionStatus" | "verificationScope"> & {
    message: string;
    runbookId: typeof LIFE_KORENET_KORENATIONS_LAUNCH_RUNBOOK_ID;
    executionStatus: "COMPLETE_LIFE_LAUNCH_CONTROL_REGISTER_EXECUTED";
    verificationScope: "COMPLETE_8_SECTION_LIFE_LAUNCH_CONTROL_REGISTER";
    sectionCount: 8;
    sections: LifeSectionResult[];
    documentClaims: {
        overallStatus: "completed_and_verified";
        runtimeStatus: "green";
        deploymentConfirmed: true;
        evidenceAvailable: true;
        verificationPending: false;
        independentlyVerifiedByHandler: false;
    };
    operatingControls: {
        authoritativeSourceOwner: "Bryan";
        sourceEditors: readonly ["Bryan", "Guy"];
        bobMaintainsCopyOnly: true;
        currentEvidenceRequired: true;
        inventedReceiptsForbidden: true;
        humanAuthorityRequired: true;
        signedApprovalEnvelopeRequired: true;
    };
    continuingVerification: readonly [
        "Fabric frontend/backend live integration telemetry",
        "Treasury live integration telemetry",
        "NCD validation"
    ];
};
type ExecuteOptions = {
    parameters: Record<string, unknown>;
    correlationId: string;
};
export declare function executeLifeKorenetKorenationsLaunchRunbook(options: ExecuteOptions): LifeKorenetKorenationsLaunchRunbookResult;
export declare const LIFE_KORENET_KORENATIONS_SOURCE_DOCUMENT: {
    fileName: string;
    sha256: string;
    sizeBytes: number;
    lastModifiedUtc: string;
    documentCorrelationId: string;
};
//# sourceMappingURL=lifeKorenetKorenationsLaunchRunbookHandler.d.ts.map