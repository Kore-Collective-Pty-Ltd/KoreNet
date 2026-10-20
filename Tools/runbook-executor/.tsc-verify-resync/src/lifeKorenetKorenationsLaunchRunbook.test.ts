import { dispatchLifeKorenetKorenationsLaunchRunbook } from "./lifeKorenetKorenationsLaunchRunbookController";
import {
  LIFE_KORENET_KORENATIONS_LAUNCH_RUNBOOK_ID,
  LIFE_KORENET_KORENATIONS_SOURCE_DOCUMENT,
} from "./lifeKorenetKorenationsLaunchRunbookHandler";

const CORRELATION_ID = "b0129a15-da08-4cb1-8ab8-989454671d39";
const intent = {
  runbookId: LIFE_KORENET_KORENATIONS_LAUNCH_RUNBOOK_ID,
  requestedAction: "EXECUTE_COMPLETE_LIFE_LAUNCH_CONTROL_REGISTER",
  verificationOnly: true,
};

function run(overrides: Record<string, unknown> = {}) {
  return dispatchLifeKorenetKorenationsLaunchRunbook({
    correlationId: CORRELATION_ID,
    parameters: {
      executionIntentObject: intent,
      documentEvidence: {
        ...LIFE_KORENET_KORENATIONS_SOURCE_DOCUMENT,
        ...overrides,
      },
    },
  });
}

describe(LIFE_KORENET_KORENATIONS_LAUNCH_RUNBOOK_ID, () => {
  it("executes all eight document controls without performing launch or financial actions", () => {
    const result = run();

    expect(result.executionStatus).toBe(
      "COMPLETE_LIFE_LAUNCH_CONTROL_REGISTER_EXECUTED",
    );
    expect(result.sectionCount).toBe(8);
    expect(result.sections).toHaveLength(8);
    expect(
      result.sections.every(
        (section) => section.status === "CONTROL_REGISTERED",
      ),
    ).toBe(true);
    expect(result.documentClaims.independentlyVerifiedByHandler).toBe(false);
    expect(result.launchExecuted).toBe(false);
    expect(result.deploymentChanged).toBe(false);
    expect(result.financialActionTaken).toBe(false);
    expect(result.authorityGranted).toBe(false);
  });

  it("fails closed on document drift and action flags", () => {
    expect(() => run({ sizeBytes: 1 })).toThrow(/sizeBytes does not match/);
    expect(() =>
      dispatchLifeKorenetKorenationsLaunchRunbook({
        correlationId: CORRELATION_ID,
        parameters: {
          executionIntentObject: intent,
          documentEvidence: LIFE_KORENET_KORENATIONS_SOURCE_DOCUMENT,
          launch: true,
        },
      }),
    ).toThrow(/Unsupported parameters/);
  });
});
