import { readFileSync } from "node:fs";
import { join } from "node:path";
import {
  ARKS_MICROSOFT_LEDGER_ADDENDUM_RUNBOOK_ID,
  dispatchSourceDocumentVerificationRunbook,
  LIFE_KORENET_KORENATIONS_LAUNCH_RUNBOOK_ID,
  SOURCE_DOCUMENT_VERIFICATION_RUNBOOKS,
  type SourceDocumentRunbookId,
} from "./sourceDocumentVerificationRunbook";

const CORRELATION_ID = "508135ed-d5c9-4c48-b6e5-82258a601f7b";
const RUNBOOK_IDS: SourceDocumentRunbookId[] = [
  ARKS_MICROSOFT_LEDGER_ADDENDUM_RUNBOOK_ID,
  LIFE_KORENET_KORENATIONS_LAUNCH_RUNBOOK_ID,
];

function run(
  runbookId: SourceDocumentRunbookId,
  evidenceOverrides: Record<string, unknown> = {},
) {
  const registration = SOURCE_DOCUMENT_VERIFICATION_RUNBOOKS[runbookId];
  return dispatchSourceDocumentVerificationRunbook({
    runbookId,
    correlationId: CORRELATION_ID,
    parameters: {
      executionIntentObject: {
        runbookId,
        requestedAction: registration.requestedAction,
        verificationOnly: true,
      },
      documentEvidence: {
        ...registration.sourceDocument,
        ...evidenceOverrides,
      },
    },
  });
}

describe.each(RUNBOOK_IDS)("%s", (runbookId) => {
  it("matches the registered document without performing operational actions", () => {
    const result = run(runbookId);
    expect(result.registeredDocumentMatched).toBe(true);
    expect(result.verificationOnly).toBe(true);
    expect(result.launchExecuted).toBe(false);
    expect(result.deploymentChanged).toBe(false);
    expect(result.ledgerWritePerformed).toBe(false);
    expect(result.financialActionTaken).toBe(false);
    expect(result.authorityGranted).toBe(false);
    expect(result.sourceDocumentClaimsIndependentlyVerified).toBe(false);
  });

  it("fails closed when the registered document metadata changes", () => {
    expect(() => run(runbookId, { sha256: "0".repeat(64) })).toThrow(
      /sha256 does not match/,
    );
    expect(() => run(runbookId, { sizeBytes: 1 })).toThrow(
      /sizeBytes does not match/,
    );
    expect(() =>
      run(runbookId, { lastModifiedUtc: "2026-08-08T00:00:00Z" }),
    ).toThrow(/lastModifiedUtc does not match/);
  });

  it("rejects action flags and non-verification intent", () => {
    const registration = SOURCE_DOCUMENT_VERIFICATION_RUNBOOKS[runbookId];
    expect(() =>
      dispatchSourceDocumentVerificationRunbook({
        runbookId,
        correlationId: CORRELATION_ID,
        parameters: {
          executionIntentObject: {
            runbookId,
            requestedAction: registration.requestedAction,
            verificationOnly: true,
          },
          documentEvidence: registration.sourceDocument,
          execute: true,
        },
      }),
    ).toThrow(/Unsupported parameters/);

    expect(() =>
      dispatchSourceDocumentVerificationRunbook({
        runbookId,
        correlationId: CORRELATION_ID,
        parameters: {
          executionIntentObject: {
            runbookId,
            requestedAction: registration.requestedAction,
            verificationOnly: false,
          },
          documentEvidence: registration.sourceDocument,
        },
      }),
    ).toThrow(/verificationOnly must be true/);
  });
});

it("links LIFE to the existing final-launch registration without inventing an ARKS parent ID", () => {
  expect(
    SOURCE_DOCUMENT_VERIFICATION_RUNBOOKS[
      LIFE_KORENET_KORENATIONS_LAUNCH_RUNBOOK_ID
    ].relatedRegisteredRunbookId,
  ).toBe("RB-BRYAN-FINAL-LAUNCH-COMPLETE-001");
  expect(
    SOURCE_DOCUMENT_VERIFICATION_RUNBOOKS[
      ARKS_MICROSOFT_LEDGER_ADDENDUM_RUNBOOK_ID
    ].relatedRegisteredRunbookId,
  ).toBeNull();
});

it("registers both verification-only runbooks in executor source, specs, and receipts", () => {
  const repoRoot = join(__dirname, "..", "..", "..");
  const executorSource = readFileSync(join(__dirname, "index.ts"), "utf8");

  expect(executorSource).toContain("ARKS_MICROSOFT_LEDGER_ADDENDUM_RUNBOOK_ID");
  expect(executorSource).toContain(
    "LIFE_KORENET_KORENATIONS_LAUNCH_RUNBOOK_ID",
  );
  expect(executorSource).toContain("dispatchArksMicrosoftLedgerRunbook");
  expect(executorSource).toContain(
    "dispatchLifeKorenetKorenationsLaunchRunbook",
  );
  expect(executorSource).toContain(
    "executionPath: 'in-process-complete-runbook-controller'",
  );

  const artifacts = [
    {
      runbookId: ARKS_MICROSOFT_LEDGER_ADDENDUM_RUNBOOK_ID,
      spec: "rb-arks-microsoft-ledger-addendum-001.yaml",
      receipt: "RB-ARKS-MICROSOFT-LEDGER-ADDENDUM-001.registration.json",
    },
    {
      runbookId: LIFE_KORENET_KORENATIONS_LAUNCH_RUNBOOK_ID,
      spec: "rb-life-korenet-korenations-launch-001.yaml",
      receipt: "RB-LIFE-KORENET-KORENATIONS-LAUNCH-001.registration.json",
    },
  ];

  for (const artifact of artifacts) {
    const spec = readFileSync(
      join(repoRoot, "config", "runbooks", artifact.spec),
      "utf8",
    );
    const receipt = JSON.parse(
      readFileSync(
        join(repoRoot, "docs", "runbooks", "registration", artifact.receipt),
        "utf8",
      ),
    ) as {
      runbookId: string;
      registrationStatus: string;
      liveDeploymentVerified: boolean;
      liveRegistryQueryVerified: boolean;
    };

    expect(spec).toContain(`runbookId: ${artifact.runbookId}`);
    expect(spec).toContain("verificationOnly: true");
    expect(spec).toContain("directExecutionSupported: false");
    expect(receipt.runbookId).toBe(artifact.runbookId);
    expect(receipt.registrationStatus).toBe(
      "SOURCE_REGISTERED_NOT_LIVE_DEPLOYED",
    );
    expect(receipt.liveDeploymentVerified).toBe(false);
    expect(receipt.liveRegistryQueryVerified).toBe(false);
  }
});
