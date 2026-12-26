"use strict";
Object.defineProperty(exports, "__esModule", { value: true });
exports.SOURCE_DOCUMENT_VERIFICATION_RUNBOOKS = exports.LIFE_KORENET_KORENATIONS_LAUNCH_RUNBOOK_ID = exports.ARKS_MICROSOFT_LEDGER_ADDENDUM_RUNBOOK_ID = void 0;
exports.dispatchSourceDocumentVerificationRunbook = dispatchSourceDocumentVerificationRunbook;
exports.ARKS_MICROSOFT_LEDGER_ADDENDUM_RUNBOOK_ID = "RB-ARKS-MICROSOFT-LEDGER-ADDENDUM-001";
exports.LIFE_KORENET_KORENATIONS_LAUNCH_RUNBOOK_ID = "RB-LIFE-KORENET-KORENATIONS-LAUNCH-001";
exports.SOURCE_DOCUMENT_VERIFICATION_RUNBOOKS = {
    [exports.ARKS_MICROSOFT_LEDGER_ADDENDUM_RUNBOOK_ID]: {
        runbookId: exports.ARKS_MICROSOFT_LEDGER_ADDENDUM_RUNBOOK_ID,
        title: "ARKS Microsoft Ledger Runbook Update Addendum - document identity verification",
        identifierAssignedBy: "REPOSITORY_REGISTRATION",
        requestedAction: "EXECUTE_COMPLETE_ARKS_LEDGER_CONTROL_REGISTER",
        sourceDocument: {
            fileName: "ARKS Microsoft Ledger Runbook Update Addendum.docx",
            sha256: "fff98cf4f8821cf6b290cc160b24fac594080cc0e0634830a56bc952a0da2d1c",
            sizeBytes: 40932,
            lastModifiedUtc: "2026-08-08T01:01:06.0000000Z",
            documentCorrelationId: "arks-microsoft-ledger-update-20260807-1723",
        },
        declaredAuthoritativeSourceFileName: "Pipeline_Project_Authoritative_Runbook_Update_2026-08-04_GoLive_Human_Control.docx",
        relatedRegisteredRunbookId: null,
    },
    [exports.LIFE_KORENET_KORENATIONS_LAUNCH_RUNBOOK_ID]: {
        runbookId: exports.LIFE_KORENET_KORENATIONS_LAUNCH_RUNBOOK_ID,
        title: "LIFE KoreNet KoreNations Launch Runbook - document identity verification",
        identifierAssignedBy: "REPOSITORY_REGISTRATION",
        requestedAction: "EXECUTE_COMPLETE_LIFE_LAUNCH_CONTROL_REGISTER",
        sourceDocument: {
            fileName: "LIFE KoreNet KoreNations Launch Runbook - Green Light.docx",
            sha256: "db50b320064f3bad7937f9a43b47c932d71fa95ae8bc286d8aaba13b755564e7",
            sizeBytes: 40724,
            lastModifiedUtc: "2026-08-08T00:23:59.0000000Z",
            documentCorrelationId: "life-korenet-korenations-green-light-20260807-1723",
        },
        declaredAuthoritativeSourceFileName: "bryan final launch runbook complete.docx",
        relatedRegisteredRunbookId: "RB-BRYAN-FINAL-LAUNCH-COMPLETE-001",
    },
};
function requiredObject(value, name) {
    if (typeof value !== "object" || value === null || Array.isArray(value)) {
        throw new Error(`Missing required parameter object: ${name}`);
    }
    return value;
}
function requiredString(value, name) {
    if (typeof value !== "string" || value.trim().length === 0) {
        throw new Error(`Missing required parameter: ${name}`);
    }
    return value.trim();
}
function normalizeSha256(value) {
    if (typeof value !== "string" || !/^[a-fA-F0-9]{64}$/.test(value.trim())) {
        throw new Error("documentEvidence.sha256 must be a 64-character hexadecimal SHA-256 digest");
    }
    return value.trim().toLowerCase();
}
function parseDocumentEvidence(value) {
    const evidence = requiredObject(value, "documentEvidence");
    const sizeBytes = evidence["sizeBytes"];
    if (typeof sizeBytes !== "number" ||
        !Number.isSafeInteger(sizeBytes) ||
        sizeBytes <= 0) {
        throw new Error("documentEvidence.sizeBytes must be a positive safe integer");
    }
    return {
        fileName: requiredString(evidence["fileName"], "documentEvidence.fileName"),
        sha256: normalizeSha256(evidence["sha256"]),
        sizeBytes,
        lastModifiedUtc: requiredString(evidence["lastModifiedUtc"], "documentEvidence.lastModifiedUtc"),
    };
}
function dispatchSourceDocumentVerificationRunbook(options) {
    const { runbookId, parameters, correlationId } = options;
    const registration = exports.SOURCE_DOCUMENT_VERIFICATION_RUNBOOKS[runbookId];
    const unexpectedParameters = Object.keys(parameters).filter((key) => key !== "executionIntentObject" && key !== "documentEvidence");
    if (unexpectedParameters.length > 0) {
        throw new Error(`Unsupported parameters for verification-only runbook: ${unexpectedParameters.join(", ")}`);
    }
    const intent = requiredObject(parameters["executionIntentObject"], "executionIntentObject");
    if (intent["runbookId"] !== runbookId) {
        throw new Error(`executionIntentObject.runbookId must be ${runbookId}`);
    }
    if (intent["requestedAction"] !== registration.requestedAction) {
        throw new Error(`executionIntentObject.requestedAction must be ${registration.requestedAction}`);
    }
    if (intent["verificationOnly"] !== true) {
        throw new Error("executionIntentObject.verificationOnly must be true");
    }
    const evidence = parseDocumentEvidence(parameters["documentEvidence"]);
    if (evidence.fileName !== registration.sourceDocument.fileName) {
        throw new Error(`documentEvidence.fileName must be ${registration.sourceDocument.fileName}`);
    }
    if (evidence.sha256 !== registration.sourceDocument.sha256) {
        throw new Error("documentEvidence.sha256 does not match the registered source document");
    }
    if (evidence.sizeBytes !== registration.sourceDocument.sizeBytes) {
        throw new Error("documentEvidence.sizeBytes does not match the registered source document");
    }
    if (evidence.lastModifiedUtc !== registration.sourceDocument.lastModifiedUtc) {
        throw new Error("documentEvidence.lastModifiedUtc does not match the registered source document");
    }
    return {
        status: "COMPLETED",
        message: "Caller-supplied metadata matches the registered source document. No launch, deployment, " +
            "ledger write, payment, settlement, approval, signing, or authority change was performed.",
        runbookId,
        correlationId,
        executedAt: new Date().toISOString(),
        verificationOnly: true,
        executionStatus: "REGISTERED_DOCUMENT_IDENTITY_MATCHED",
        registeredDocumentMatched: true,
        verificationScope: "CALLER_SUPPLIED_DOCUMENT_METADATA",
        registration,
        sourceDocumentClaimsIndependentlyVerified: false,
        launchExecuted: false,
        deploymentChanged: false,
        ledgerWritePerformed: false,
        financialActionTaken: false,
        authorityGranted: false,
        limitations: [
            "The handler compares caller-supplied metadata; it does not read the external OneDrive file.",
            "Document status statements remain source-document claims until independently verified.",
            "Registration does not authorize AI, Bob, Benjii, or the executor to launch, deploy, write a ledger, pay, settle, sign, approve, or bypass gates.",
            "Live executor deployment remains unverified until a governed image rollout and registry query provide receipts.",
        ],
    };
}
//# sourceMappingURL=sourceDocumentVerificationRunbook.js.map