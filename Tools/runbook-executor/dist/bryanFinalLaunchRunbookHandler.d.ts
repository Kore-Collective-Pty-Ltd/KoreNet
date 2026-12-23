export declare const BRYAN_FINAL_LAUNCH_RUNBOOK_ID = "RB-BRYAN-FINAL-LAUNCH-COMPLETE-001";
export declare const BRYAN_FINAL_LAUNCH_SOURCE_DOCUMENT: {
    readonly fileName: "bryan final launch runbook complete.docx";
    readonly sha256: "2f1895e593ce9be1c049ac99caf4711ef0fb1cd493e9b8d5d97b57f245a2006f";
    readonly sizeBytes: 46699;
    readonly lastModifiedUtc: "2026-08-07T22:50:36.0000000Z";
    readonly documentCorrelationId: "bryan-final-launch-runbook-complete-20260807-1723";
};
export type BryanFinalLaunchDocumentEvidence = {
    fileName: string;
    sha256: string;
    sizeBytes: number;
    lastModifiedUtc: string;
};
export declare const BRYAN_FINAL_LAUNCH_SECTIONS: readonly [{
    readonly sectionId: 0;
    readonly title: "Final closeout and launch status";
    readonly purpose: "Record closeout, runtime, deployment-evidence, and verification claims.";
}, {
    readonly sectionId: 1;
    readonly title: "Runbook authorization note";
    readonly purpose: "Record the corporate-resolution package and activity-level receipt controls.";
}, {
    readonly sectionId: 2;
    readonly title: "Authorization evidence and corporate resolution record";
    readonly purpose: "Bind authorization claims to the named source package without replacing activity-level evidence.";
}, {
    readonly sectionId: 3;
    readonly title: "Fiber rules and honest work standard";
    readonly purpose: "Enforce truth, evidence-first reporting, record preservation, and explicit missing-item handling.";
}, {
    readonly sectionId: 4;
    readonly title: "Kore ID, records control and source chain";
    readonly purpose: "Anchor the master Kore ID and one-original-record/one-authoritative-receipt rule.";
}, {
    readonly sectionId: 5;
    readonly title: "Site, demo and production boundaries";
    readonly purpose: "Keep new sites in demo/validation by default and protect production, financial, identity, and card-data boundaries.";
}, {
    readonly sectionId: 6;
    readonly title: "Operational status and live integration treatment";
    readonly purpose: "Separate recorded closeout from continuing Fabric, Treasury, NCD, search, KCM1, banking, and evidence verification.";
}, {
    readonly sectionId: 7;
    readonly title: "Payroll, KCM1 and tax boundary";
    readonly purpose: "Preserve monthly payroll scheduling, tax-evidence sequencing, and human-only payroll authority.";
}, {
    readonly sectionId: 8;
    readonly title: "Banking, cards, wallets and welcome packs";
    readonly purpose: "Apply Bryan format while excluding full credentials and sensitive authentication data.";
}, {
    readonly sectionId: 9;
    readonly title: "Transaction tracking standards";
    readonly purpose: "Apply rail-appropriate identifiers and require receipt, audit, timestamp, actor, status, and correlation records.";
}, {
    readonly sectionId: 10;
    readonly title: "Build metadata registry";
    readonly purpose: "Require metadata for every build, repair, deployment, render, verification, and agent action.";
}, {
    readonly sectionId: 11;
    readonly title: "KoreNet fleet architecture and MCP tool governance";
    readonly purpose: "Preserve least privilege, gated writes, protected financial core, and applicable human quorum.";
}, {
    readonly sectionId: 12;
    readonly title: "Tool and agent registry";
    readonly purpose: "Register verification, search, KCM1, Treasury, Fabric, security, research, and agent-operation capabilities.";
}, {
    readonly sectionId: 13;
    readonly title: "Missing tool requester standard";
    readonly purpose: "Produce an explicit missing-tool/evidence request instead of guessing or silently stopping.";
}, {
    readonly sectionId: 14;
    readonly title: "Immediate priority mapping";
    readonly purpose: "Prioritize source reconciliation, live telemetry, and remaining evidence gaps without reopening closeout unsupported.";
}, {
    readonly sectionId: 15;
    readonly title: "Master verification commands";
    readonly purpose: "Declare the approved verification-tool discovery sequence and missing-tool fallback.";
}, {
    readonly sectionId: 16;
    readonly title: "Payment authority, settlement evidence and escalation boundary";
    readonly purpose: "Keep authority with authorized humans, banks, and operators and define evidence-state handling.";
}, {
    readonly sectionId: 17;
    readonly title: "Signature and acknowledgment";
    readonly purpose: "Record accountable authority, reviewer, preparer, document identity, signature, date, and receipt fields.";
}];
export type BryanFinalLaunchSectionResult = {
    sectionId: number;
    title: string;
    purpose: string;
    status: 'CONTROL_REGISTERED';
    classification: 'SOURCE_DOCUMENT_CONTROL';
    independentlyVerified: false;
};
export type BryanFinalLaunchRunbookResult = {
    status: 'COMPLETED';
    message: string;
    runbookId: typeof BRYAN_FINAL_LAUNCH_RUNBOOK_ID;
    correlationId: string;
    executedAt: string;
    verificationOnly: true;
    executionStatus: 'COMPLETE_RUNBOOK_CONTROL_REGISTER_EXECUTED';
    registeredDocumentMatched: true;
    verificationScope: 'COMPLETE_18_SECTION_LAUNCH_CONTROL_REGISTER';
    sourceDocument: typeof BRYAN_FINAL_LAUNCH_SOURCE_DOCUMENT;
    sectionCount: 18;
    sections: BryanFinalLaunchSectionResult[];
    documentClaims: {
        overallStatus: 'completed_and_verified';
        runtimeStatus: 'green';
        deploymentConfirmed: true;
        evidenceAvailable: true;
        verificationPending: false;
        classification: 'SOURCE_DOCUMENT_CLAIM';
        independentlyVerifiedByHandler: false;
    };
    operatingControls: {
        masterKoreId: 'KORE-STB-C0DA407176EA';
        defaultSiteMode: 'DEMO_OR_VALIDATION';
        evidenceBeforeRepresentation: true;
        missingToolRequestRequired: true;
        activityReceiptsRequired: true;
        timestampsRequired: true;
        correlationIdsRequired: true;
        auditRecordsRequired: true;
        sensitiveCardDataExcluded: true;
        humanPaymentAuthorityRequired: true;
        approvalModel: 'SIGNED_ENVELOPE';
        signedApprovalEnvelopeRequired: true;
    };
    continuingVerification: string[];
    launchExecuted: false;
    deploymentChanged: false;
    financialActionTaken: false;
    authorityGranted: false;
    limitations: string[];
};
type VerifyOptions = {
    documentEvidence: BryanFinalLaunchDocumentEvidence;
    correlationId: string;
};
export declare function verifyBryanFinalLaunchDocument(options: VerifyOptions): BryanFinalLaunchRunbookResult;
export {};
//# sourceMappingURL=bryanFinalLaunchRunbookHandler.d.ts.map