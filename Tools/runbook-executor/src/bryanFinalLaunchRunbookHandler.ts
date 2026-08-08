export const BRYAN_FINAL_LAUNCH_RUNBOOK_ID =
  "RB-BRYAN-FINAL-LAUNCH-COMPLETE-001";

export const BRYAN_FINAL_LAUNCH_SOURCE_DOCUMENT = {
  fileName: "bryan final launch runbook complete.docx",
  sha256: "2f1895e593ce9be1c049ac99caf4711ef0fb1cd493e9b8d5d97b57f245a2006f",
  sizeBytes: 46699,
  lastModifiedUtc: "2026-08-07T22:50:36.0000000Z",
  documentCorrelationId: "bryan-final-launch-runbook-complete-20260807-1723",
} as const;

export type BryanFinalLaunchDocumentEvidence = {
  fileName: string;
  sha256: string;
  sizeBytes: number;
  lastModifiedUtc: string;
};

export const BRYAN_FINAL_LAUNCH_SECTIONS = [
  {
    sectionId: 0,
    title: "Final closeout and launch status",
    purpose:
      "Record closeout, runtime, deployment-evidence, and verification claims.",
  },
  {
    sectionId: 1,
    title: "Runbook authorization note",
    purpose:
      "Record the corporate-resolution package and activity-level receipt controls.",
  },
  {
    sectionId: 2,
    title: "Authorization evidence and corporate resolution record",
    purpose:
      "Bind authorization claims to the named source package without replacing activity-level evidence.",
  },
  {
    sectionId: 3,
    title: "Fiber rules and honest work standard",
    purpose:
      "Enforce truth, evidence-first reporting, record preservation, and explicit missing-item handling.",
  },
  {
    sectionId: 4,
    title: "Kore ID, records control and source chain",
    purpose:
      "Anchor the master Kore ID and one-original-record/one-authoritative-receipt rule.",
  },
  {
    sectionId: 5,
    title: "Site, demo and production boundaries",
    purpose:
      "Keep new sites in demo/validation by default and protect production, financial, identity, and card-data boundaries.",
  },
  {
    sectionId: 6,
    title: "Operational status and live integration treatment",
    purpose:
      "Separate recorded closeout from continuing Fabric, Treasury, NCD, search, KCM1, banking, and evidence verification.",
  },
  {
    sectionId: 7,
    title: "Payroll, KCM1 and tax boundary",
    purpose:
      "Preserve monthly payroll scheduling, tax-evidence sequencing, and human-only payroll authority.",
  },
  {
    sectionId: 8,
    title: "Banking, cards, wallets and welcome packs",
    purpose:
      "Apply Bryan format while excluding full credentials and sensitive authentication data.",
  },
  {
    sectionId: 9,
    title: "Transaction tracking standards",
    purpose:
      "Apply rail-appropriate identifiers and require receipt, audit, timestamp, actor, status, and correlation records.",
  },
  {
    sectionId: 10,
    title: "Build metadata registry",
    purpose:
      "Require metadata for every build, repair, deployment, render, verification, and agent action.",
  },
  {
    sectionId: 11,
    title: "KoreNet fleet architecture and MCP tool governance",
    purpose:
      "Preserve least privilege, gated writes, protected financial core, and applicable human quorum.",
  },
  {
    sectionId: 12,
    title: "Tool and agent registry",
    purpose:
      "Register verification, search, KCM1, Treasury, Fabric, security, research, and agent-operation capabilities.",
  },
  {
    sectionId: 13,
    title: "Missing tool requester standard",
    purpose:
      "Produce an explicit missing-tool/evidence request instead of guessing or silently stopping.",
  },
  {
    sectionId: 14,
    title: "Immediate priority mapping",
    purpose:
      "Prioritize source reconciliation, live telemetry, and remaining evidence gaps without reopening closeout unsupported.",
  },
  {
    sectionId: 15,
    title: "Master verification commands",
    purpose:
      "Declare the approved verification-tool discovery sequence and missing-tool fallback.",
  },
  {
    sectionId: 16,
    title: "Payment authority, settlement evidence and escalation boundary",
    purpose:
      "Keep authority with authorized humans, banks, and operators and define evidence-state handling.",
  },
  {
    sectionId: 17,
    title: "Signature and acknowledgment",
    purpose:
      "Record accountable authority, reviewer, preparer, document identity, signature, date, and receipt fields.",
  },
] as const;

export type BryanFinalLaunchSectionResult = {
  sectionId: number;
  title: string;
  purpose: string;
  status: "CONTROL_REGISTERED";
  classification: "SOURCE_DOCUMENT_CONTROL";
  independentlyVerified: false;
};

export type BryanFinalLaunchRunbookResult = {
  status: "COMPLETED";
  message: string;
  runbookId: typeof BRYAN_FINAL_LAUNCH_RUNBOOK_ID;
  correlationId: string;
  executedAt: string;
  verificationOnly: true;
  executionStatus: "COMPLETE_RUNBOOK_CONTROL_REGISTER_EXECUTED";
  registeredDocumentMatched: true;
  verificationScope: "COMPLETE_18_SECTION_LAUNCH_CONTROL_REGISTER";
  sourceDocument: typeof BRYAN_FINAL_LAUNCH_SOURCE_DOCUMENT;
  sectionCount: 18;
  sections: BryanFinalLaunchSectionResult[];
  documentClaims: {
    overallStatus: "completed_and_verified";
    runtimeStatus: "green";
    deploymentConfirmed: true;
    evidenceAvailable: true;
    verificationPending: false;
    classification: "SOURCE_DOCUMENT_CLAIM";
    independentlyVerifiedByHandler: false;
  };
  operatingControls: {
    masterKoreId: "KORE-STB-C0DA407176EA";
    defaultSiteMode: "DEMO_OR_VALIDATION";
    evidenceBeforeRepresentation: true;
    missingToolRequestRequired: true;
    activityReceiptsRequired: true;
    timestampsRequired: true;
    correlationIdsRequired: true;
    auditRecordsRequired: true;
    sensitiveCardDataExcluded: true;
    humanPaymentAuthorityRequired: true;
    approvalModel: "SIGNED_ENVELOPE";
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

function normalizeSha256(value: unknown): string {
  if (typeof value !== "string" || !/^[a-fA-F0-9]{64}$/.test(value.trim())) {
    throw new Error(
      "documentEvidence.sha256 must be a 64-character hexadecimal SHA-256 digest",
    );
  }
  return value.trim().toLowerCase();
}

export function verifyBryanFinalLaunchDocument(
  options: VerifyOptions,
): BryanFinalLaunchRunbookResult {
  const { documentEvidence, correlationId } = options;
  const observedSha256 = normalizeSha256(documentEvidence.sha256);

  if (
    documentEvidence.fileName !== BRYAN_FINAL_LAUNCH_SOURCE_DOCUMENT.fileName
  ) {
    throw new Error(
      `documentEvidence.fileName must be ${BRYAN_FINAL_LAUNCH_SOURCE_DOCUMENT.fileName}`,
    );
  }
  if (observedSha256 !== BRYAN_FINAL_LAUNCH_SOURCE_DOCUMENT.sha256) {
    throw new Error(
      "documentEvidence.sha256 does not match the registered source document",
    );
  }
  if (
    documentEvidence.sizeBytes !== BRYAN_FINAL_LAUNCH_SOURCE_DOCUMENT.sizeBytes
  ) {
    throw new Error(
      "documentEvidence.sizeBytes does not match the registered source document",
    );
  }
  if (
    documentEvidence.lastModifiedUtc !==
    BRYAN_FINAL_LAUNCH_SOURCE_DOCUMENT.lastModifiedUtc
  ) {
    throw new Error(
      "documentEvidence.lastModifiedUtc does not match the registered source document",
    );
  }

  return {
    status: "COMPLETED",
    message:
      "The complete Bryan final launch control register executed across all 18 sections and is " +
      "bound to the registered source document. Operational status values remain source-document " +
      "claims until independently verified. No launch, deployment, payment, settlement, approval, " +
      "signing, or authority change was performed.",
    runbookId: BRYAN_FINAL_LAUNCH_RUNBOOK_ID,
    correlationId,
    executedAt: new Date().toISOString(),
    verificationOnly: true,
    executionStatus: "COMPLETE_RUNBOOK_CONTROL_REGISTER_EXECUTED",
    registeredDocumentMatched: true,
    verificationScope: "COMPLETE_18_SECTION_LAUNCH_CONTROL_REGISTER",
    sourceDocument: BRYAN_FINAL_LAUNCH_SOURCE_DOCUMENT,
    sectionCount: 18,
    sections: BRYAN_FINAL_LAUNCH_SECTIONS.map((section) => ({
      ...section,
      status: "CONTROL_REGISTERED" as const,
      classification: "SOURCE_DOCUMENT_CONTROL" as const,
      independentlyVerified: false as const,
    })),
    documentClaims: {
      overallStatus: "completed_and_verified",
      runtimeStatus: "green",
      deploymentConfirmed: true,
      evidenceAvailable: true,
      verificationPending: false,
      classification: "SOURCE_DOCUMENT_CLAIM",
      independentlyVerifiedByHandler: false,
    },
    operatingControls: {
      masterKoreId: "KORE-STB-C0DA407176EA",
      defaultSiteMode: "DEMO_OR_VALIDATION",
      evidenceBeforeRepresentation: true,
      missingToolRequestRequired: true,
      activityReceiptsRequired: true,
      timestampsRequired: true,
      correlationIdsRequired: true,
      auditRecordsRequired: true,
      sensitiveCardDataExcluded: true,
      humanPaymentAuthorityRequired: true,
      approvalModel: "SIGNED_ENVELOPE",
      signedApprovalEnvelopeRequired: true,
    },
    continuingVerification: [
      "Fabric frontend/backend live integration telemetry",
      "Treasury live integration telemetry",
      "NCD validation",
      "Global search visibility",
      "KCM1 payroll readiness before payroll execution",
      "Banking-site format and secure card-data boundaries",
      "ABN AMRO evidence collection and audit",
    ],
    launchExecuted: false,
    deploymentChanged: false,
    financialActionTaken: false,
    authorityGranted: false,
    limitations: [
      "The handler executes the complete control register but does not read external systems or the OneDrive file directly.",
      "The DOCX is not a controlled system-of-record receipt for live deployment or runtime health.",
      "Registration does not authorize AI, Bob, Benjii, or the executor to launch, pay, settle, sign, approve, or bypass gates.",
      "Live executor deployment remains unverified until a governed image rollout and registry query provide receipts.",
    ],
  };
}
