import { readFileSync } from "node:fs";
import { join } from "node:path";
import { dispatchBryanFinalLaunchRunbook } from "./bryanFinalLaunchRunbookController";
import {
  BRYAN_FINAL_LAUNCH_RUNBOOK_ID,
  BRYAN_FINAL_LAUNCH_SOURCE_DOCUMENT,
} from "./bryanFinalLaunchRunbookHandler";

const CORRELATION_ID = "db6e1a18-6060-4873-b991-4441b85b2b25";
const intent = {
  runbookId: BRYAN_FINAL_LAUNCH_RUNBOOK_ID,
  requestedAction: "EXECUTE_COMPLETE_LAUNCH_CONTROL_REGISTER",
  verificationOnly: true,
};

function run(overrides: Record<string, unknown> = {}) {
  return dispatchBryanFinalLaunchRunbook({
    correlationId: CORRELATION_ID,
    parameters: {
      executionIntentObject: intent,
      documentEvidence: { ...BRYAN_FINAL_LAUNCH_SOURCE_DOCUMENT, ...overrides },
    },
  });
}

describe(BRYAN_FINAL_LAUNCH_RUNBOOK_ID, () => {
  it("executes the complete 18-section runbook without performing launch or financial actions", () => {
    const result = run();
    expect(result.registeredDocumentMatched).toBe(true);
    expect(result.executionStatus).toBe(
      "COMPLETE_RUNBOOK_CONTROL_REGISTER_EXECUTED",
    );
    expect(result.sectionCount).toBe(18);
    expect(result.sections).toHaveLength(18);
    expect(result.sections.map((section) => section.sectionId)).toEqual([
      ...Array(18).keys(),
    ]);
    expect(result.verificationOnly).toBe(true);
    expect(result.launchExecuted).toBe(false);
    expect(result.deploymentChanged).toBe(false);
    expect(result.financialActionTaken).toBe(false);
    expect(result.authorityGranted).toBe(false);
  });

  it("includes the full operational, financial, metadata, tool, and evidence controls", () => {
    const result = run();
    expect(result.sections[6]?.title).toBe(
      "Operational status and live integration treatment",
    );
    expect(result.sections[10]?.title).toBe("Build metadata registry");
    expect(result.sections[13]?.title).toBe("Missing tool requester standard");
    expect(result.sections[16]?.title).toBe(
      "Payment authority, settlement evidence and escalation boundary",
    );
    expect(result.operatingControls.masterKoreId).toBe("KORE-STB-C0DA407176EA");
    expect(result.operatingControls.approvalModel).toBe("SIGNED_ENVELOPE");
    expect(result.operatingControls.signedApprovalEnvelopeRequired).toBe(true);
    expect(result.continuingVerification).toContain(
      "KCM1 payroll readiness before payroll execution",
    );
  });

  it("labels closeout and deployment values as unverified source-document claims", () => {
    const result = run();
    expect(result.documentClaims.overallStatus).toBe("completed_and_verified");
    expect(result.documentClaims.classification).toBe("SOURCE_DOCUMENT_CLAIM");
    expect(result.documentClaims.independentlyVerifiedByHandler).toBe(false);
  });

  it("fails closed when the source digest or metadata changes", () => {
    expect(() => run({ sha256: "0".repeat(64) })).toThrow(
      /sha256 does not match/,
    );
    expect(() => run({ sizeBytes: 46698 })).toThrow(/sizeBytes does not match/);
    expect(() => run({ lastModifiedUtc: "2026-08-08T00:00:00Z" })).toThrow(
      /lastModifiedUtc does not match/,
    );
  });

  it("rejects launch flags and non-verification intent", () => {
    expect(() =>
      dispatchBryanFinalLaunchRunbook({
        correlationId: CORRELATION_ID,
        parameters: {
          executionIntentObject: intent,
          documentEvidence: BRYAN_FINAL_LAUNCH_SOURCE_DOCUMENT,
          execute: true,
        },
      }),
    ).toThrow(/Unsupported parameters/);

    expect(() =>
      dispatchBryanFinalLaunchRunbook({
        correlationId: CORRELATION_ID,
        parameters: {
          executionIntentObject: { ...intent, verificationOnly: false },
          documentEvidence: BRYAN_FINAL_LAUNCH_SOURCE_DOCUMENT,
        },
      }),
    ).toThrow(/verificationOnly must be true/);
  });

  it("is registered with a controller and handler in the executor source", () => {
    const source = readFileSync(join(__dirname, "index.ts"), "utf8");
    expect(source).toContain("BRYAN_FINAL_LAUNCH_RUNBOOK_ID");
    expect(source).toContain("dispatchBryanFinalLaunchRunbook");
    expect(source).toContain(
      "executionPath: 'in-process-complete-runbook-controller'",
    );
    expect(source).toContain("verificationOnly: true");
    expect(source).toContain("movesMoney: false");
    expect(source).toContain("setsCustomerVisible: false");
  });

  it("keeps the specification and registration receipt source-only", () => {
    const repoRoot = join(__dirname, "..", "..", "..");
    const spec = readFileSync(
      join(
        repoRoot,
        "config",
        "runbooks",
        "rb-bryan-final-launch-complete-001.yaml",
      ),
      "utf8",
    );
    const receipt = JSON.parse(
      readFileSync(
        join(
          repoRoot,
          "docs",
          "runbooks",
          "registration",
          "RB-BRYAN-FINAL-LAUNCH-COMPLETE-001.registration.json",
        ),
        "utf8",
      ),
    ) as { registrationStatus: string; liveDeploymentVerified: boolean };

    expect(spec).toContain("verificationOnly: true");
    expect(spec).toContain("sectionCount: 18");
    expect(spec).toContain("launchExecutionSupported: false");
    expect(spec).toContain("model: SIGNED_ENVELOPE");
    expect(spec).toContain("documentClaimsAreOperationalProof: false");
    expect(receipt.registrationStatus).toBe(
      "SOURCE_REGISTERED_NOT_LIVE_DEPLOYED",
    );
    expect(receipt.liveDeploymentVerified).toBe(false);
  });
});
