"use strict";
Object.defineProperty(exports, "__esModule", { value: true });
exports.ARKS_MICROSOFT_LEDGER_SOURCE_DOCUMENT = exports.ARKS_MICROSOFT_LEDGER_SECTIONS = exports.ARKS_MICROSOFT_LEDGER_ADDENDUM_RUNBOOK_ID = void 0;
exports.executeArksMicrosoftLedgerRunbook = executeArksMicrosoftLedgerRunbook;
const sourceDocumentVerificationRunbook_1 = require("./sourceDocumentVerificationRunbook");
Object.defineProperty(exports, "ARKS_MICROSOFT_LEDGER_ADDENDUM_RUNBOOK_ID", { enumerable: true, get: function () { return sourceDocumentVerificationRunbook_1.ARKS_MICROSOFT_LEDGER_ADDENDUM_RUNBOOK_ID; } });
exports.ARKS_MICROSOFT_LEDGER_SECTIONS = [
    {
        sectionId: 1,
        title: "Governance control note",
        purpose: "Preserve human control and the evidence-only Microsoft Ledger boundary.",
    },
    {
        sectionId: 2,
        title: "Microsoft Ledger evidence layer",
        purpose: "Register permitted evidence records and required receipt metadata.",
    },
    {
        sectionId: 3,
        title: "Ledger-to-ledger wording",
        purpose: "Restrict ledger-to-ledger activity to digests, hashes, receipts, and evidence references.",
    },
    {
        sectionId: 4,
        title: "ARKS authority block",
        purpose: "Record that Microsoft Ledger creates no payment, settlement, approval, or agent authority.",
    },
    {
        sectionId: 5,
        title: "Evidence and source basis",
        purpose: "Register the cited source records without representing them as independently verified.",
    },
    {
        sectionId: 6,
        title: "Missing live evidence",
        purpose: "Keep live ledger resource, access model, receipt format, and first proof unresolved.",
    },
    {
        sectionId: 7,
        title: "Machine-readable copy synchronization",
        purpose: "Register the prepared copy-update controls without modifying the authoritative ARKS source.",
    },
];
function executeArksMicrosoftLedgerRunbook(options) {
    const identityResult = (0, sourceDocumentVerificationRunbook_1.dispatchSourceDocumentVerificationRunbook)({
        runbookId: sourceDocumentVerificationRunbook_1.ARKS_MICROSOFT_LEDGER_ADDENDUM_RUNBOOK_ID,
        parameters: options.parameters,
        correlationId: options.correlationId,
    });
    return {
        ...identityResult,
        message: "The complete ARKS Microsoft Ledger control register executed across all seven document " +
            "sections and matched the registered addendum identity. No authoritative source update, " +
            "Azure Confidential Ledger write, launch, payment, settlement, approval, or authority " +
            "change was performed.",
        runbookId: sourceDocumentVerificationRunbook_1.ARKS_MICROSOFT_LEDGER_ADDENDUM_RUNBOOK_ID,
        executionStatus: "COMPLETE_ARKS_LEDGER_CONTROL_REGISTER_EXECUTED",
        verificationScope: "COMPLETE_7_SECTION_ARKS_LEDGER_CONTROL_REGISTER",
        sectionCount: 7,
        sections: exports.ARKS_MICROSOFT_LEDGER_SECTIONS.map((section) => ({
            ...section,
            status: "CONTROL_REGISTERED",
            classification: "SOURCE_DOCUMENT_CONTROL",
            independentlyVerified: false,
        })),
        operatingControls: {
            evidenceLayerOnly: true,
            appendOnlyAuditAnchor: true,
            transactionReceiptRequired: true,
            sourceRecordHashRequired: true,
            actorIdentityRequired: true,
            authoritativeSourceWritePerformed: false,
            ledgerResourceVerified: false,
            firstLedgerReceiptVerified: false,
            humanAuthorityRequired: true,
            signedApprovalEnvelopeRequired: true,
        },
    };
}
exports.ARKS_MICROSOFT_LEDGER_SOURCE_DOCUMENT = sourceDocumentVerificationRunbook_1.SOURCE_DOCUMENT_VERIFICATION_RUNBOOKS[sourceDocumentVerificationRunbook_1.ARKS_MICROSOFT_LEDGER_ADDENDUM_RUNBOOK_ID].sourceDocument;
//# sourceMappingURL=arksMicrosoftLedgerRunbookHandler.js.map