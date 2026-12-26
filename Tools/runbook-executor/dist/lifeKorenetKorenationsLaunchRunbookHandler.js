"use strict";
Object.defineProperty(exports, "__esModule", { value: true });
exports.LIFE_KORENET_KORENATIONS_SOURCE_DOCUMENT = exports.LIFE_KORENET_KORENATIONS_LAUNCH_SECTIONS = exports.LIFE_KORENET_KORENATIONS_LAUNCH_RUNBOOK_ID = void 0;
exports.executeLifeKorenetKorenationsLaunchRunbook = executeLifeKorenetKorenationsLaunchRunbook;
const sourceDocumentVerificationRunbook_1 = require("./sourceDocumentVerificationRunbook");
Object.defineProperty(exports, "LIFE_KORENET_KORENATIONS_LAUNCH_RUNBOOK_ID", { enumerable: true, get: function () { return sourceDocumentVerificationRunbook_1.LIFE_KORENET_KORENATIONS_LAUNCH_RUNBOOK_ID; } });
exports.LIFE_KORENET_KORENATIONS_LAUNCH_SECTIONS = [
    {
        sectionId: 1,
        title: "Current LIFE operating doctrine",
        purpose: "Register the source-of-truth, synchronized-copy, evidence, and human-accountability rules.",
    },
    {
        sectionId: 2,
        title: "Green-light record",
        purpose: "Record launch, closeout, runtime, deployment, evidence, and verification values as document claims.",
    },
    {
        sectionId: 3,
        title: "Source control and copy-only rule",
        purpose: "Keep Bryan and Guy as source editors and Bob as synchronized-copy maintainer only.",
    },
    {
        sectionId: 4,
        title: "Accountability and authority",
        purpose: "Keep authorization, execution, approval, and accountability with authorized humans and operators.",
    },
    {
        sectionId: 5,
        title: "Evidence and stale-diagnostic handling",
        purpose: "Use current evidence, reject invented records, and name missing evidence explicitly.",
    },
    {
        sectionId: 6,
        title: "Operational status and live integration treatment",
        purpose: "Separate recorded closeout from continuing Fabric, Treasury, NCD, and telemetry work.",
    },
    {
        sectionId: 7,
        title: "Machine-readable LIFE block",
        purpose: "Register the launch, source-control, authority, and evidence rules as structured controls.",
    },
    {
        sectionId: 8,
        title: "Source register",
        purpose: "Register the named source runbook, operational copy, resolution package, and status record.",
    },
];
function executeLifeKorenetKorenationsLaunchRunbook(options) {
    const identityResult = (0, sourceDocumentVerificationRunbook_1.dispatchSourceDocumentVerificationRunbook)({
        runbookId: sourceDocumentVerificationRunbook_1.LIFE_KORENET_KORENATIONS_LAUNCH_RUNBOOK_ID,
        parameters: options.parameters,
        correlationId: options.correlationId,
    });
    return {
        ...identityResult,
        message: "The complete LIFE KoreNet KoreNations launch control register executed across all eight " +
            "document sections and matched the registered source identity. Green-light and deployment " +
            "values remain source-document claims. No launch, deployment, payment, settlement, approval, " +
            "or authority change was performed.",
        runbookId: sourceDocumentVerificationRunbook_1.LIFE_KORENET_KORENATIONS_LAUNCH_RUNBOOK_ID,
        executionStatus: "COMPLETE_LIFE_LAUNCH_CONTROL_REGISTER_EXECUTED",
        verificationScope: "COMPLETE_8_SECTION_LIFE_LAUNCH_CONTROL_REGISTER",
        sectionCount: 8,
        sections: exports.LIFE_KORENET_KORENATIONS_LAUNCH_SECTIONS.map((section) => ({
            ...section,
            status: "CONTROL_REGISTERED",
            classification: "SOURCE_DOCUMENT_CONTROL",
            independentlyVerified: false,
        })),
        documentClaims: {
            overallStatus: "completed_and_verified",
            runtimeStatus: "green",
            deploymentConfirmed: true,
            evidenceAvailable: true,
            verificationPending: false,
            independentlyVerifiedByHandler: false,
        },
        operatingControls: {
            authoritativeSourceOwner: "Bryan",
            sourceEditors: ["Bryan", "Guy"],
            bobMaintainsCopyOnly: true,
            currentEvidenceRequired: true,
            inventedReceiptsForbidden: true,
            humanAuthorityRequired: true,
            signedApprovalEnvelopeRequired: true,
        },
        continuingVerification: [
            "Fabric frontend/backend live integration telemetry",
            "Treasury live integration telemetry",
            "NCD validation",
        ],
    };
}
exports.LIFE_KORENET_KORENATIONS_SOURCE_DOCUMENT = sourceDocumentVerificationRunbook_1.SOURCE_DOCUMENT_VERIFICATION_RUNBOOKS[sourceDocumentVerificationRunbook_1.LIFE_KORENET_KORENATIONS_LAUNCH_RUNBOOK_ID].sourceDocument;
//# sourceMappingURL=lifeKorenetKorenationsLaunchRunbookHandler.js.map