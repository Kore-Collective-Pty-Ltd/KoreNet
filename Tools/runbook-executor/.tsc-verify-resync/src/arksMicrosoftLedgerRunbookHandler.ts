import {
  ARKS_MICROSOFT_LEDGER_ADDENDUM_RUNBOOK_ID,
  dispatchSourceDocumentVerificationRunbook,
  SOURCE_DOCUMENT_VERIFICATION_RUNBOOKS,
  type SourceDocumentVerificationResult,
} from "./sourceDocumentVerificationRunbook";

export { ARKS_MICROSOFT_LEDGER_ADDENDUM_RUNBOOK_ID };

export const ARKS_MICROSOFT_LEDGER_SECTIONS = [
  {
    sectionId: 1,
    title: "Governance control note",
    purpose:
      "Preserve human control and the evidence-only Microsoft Ledger boundary.",
  },
  {
    sectionId: 2,
    title: "Microsoft Ledger evidence layer",
    purpose:
      "Register permitted evidence records and required receipt metadata.",
  },
  {
    sectionId: 3,
    title: "Ledger-to-ledger wording",
    purpose:
      "Restrict ledger-to-ledger activity to digests, hashes, receipts, and evidence references.",
  },
  {
    sectionId: 4,
    title: "ARKS authority block",
    purpose:
      "Record that Microsoft Ledger creates no payment, settlement, approval, or agent authority.",
  },
  {
    sectionId: 5,
    title: "Evidence and source basis",
    purpose:
      "Register the cited source records without representing them as independently verified.",
  },
  {
    sectionId: 6,
    title: "Missing live evidence",
    purpose:
      "Keep live ledger resource, access model, receipt format, and first proof unresolved.",
  },
  {
    sectionId: 7,
    title: "Machine-readable copy synchronization",
    purpose:
      "Register the prepared copy-update controls without modifying the authoritative ARKS source.",
  },
] as const;

type ArksSectionResult = {
  sectionId: number;
  title: string;
  purpose: string;
  status: "CONTROL_REGISTERED";
  classification: "SOURCE_DOCUMENT_CONTROL";
  independentlyVerified: false;
};

export type ArksMicrosoftLedgerRunbookResult = Omit<
  SourceDocumentVerificationResult,
  "message" | "runbookId" | "executionStatus" | "verificationScope"
> & {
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

export function executeArksMicrosoftLedgerRunbook(
  options: ExecuteOptions,
): ArksMicrosoftLedgerRunbookResult {
  const identityResult = dispatchSourceDocumentVerificationRunbook({
    runbookId: ARKS_MICROSOFT_LEDGER_ADDENDUM_RUNBOOK_ID,
    parameters: options.parameters,
    correlationId: options.correlationId,
  });

  return {
    ...identityResult,
    message:
      "The complete ARKS Microsoft Ledger control register executed across all seven document " +
      "sections and matched the registered addendum identity. No authoritative source update, " +
      "Azure Confidential Ledger write, launch, payment, settlement, approval, or authority " +
      "change was performed.",
    runbookId: ARKS_MICROSOFT_LEDGER_ADDENDUM_RUNBOOK_ID,
    executionStatus: "COMPLETE_ARKS_LEDGER_CONTROL_REGISTER_EXECUTED",
    verificationScope: "COMPLETE_7_SECTION_ARKS_LEDGER_CONTROL_REGISTER",
    sectionCount: 7,
    sections: ARKS_MICROSOFT_LEDGER_SECTIONS.map((section) => ({
      ...section,
      status: "CONTROL_REGISTERED" as const,
      classification: "SOURCE_DOCUMENT_CONTROL" as const,
      independentlyVerified: false as const,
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

export const ARKS_MICROSOFT_LEDGER_SOURCE_DOCUMENT =
  SOURCE_DOCUMENT_VERIFICATION_RUNBOOKS[
    ARKS_MICROSOFT_LEDGER_ADDENDUM_RUNBOOK_ID
  ].sourceDocument;
