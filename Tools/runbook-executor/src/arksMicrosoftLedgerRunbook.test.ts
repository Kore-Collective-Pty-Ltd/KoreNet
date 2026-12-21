import { dispatchArksMicrosoftLedgerRunbook } from "./arksMicrosoftLedgerRunbookController";
import {
  ARKS_MICROSOFT_LEDGER_ADDENDUM_RUNBOOK_ID,
  ARKS_MICROSOFT_LEDGER_SOURCE_DOCUMENT,
} from "./arksMicrosoftLedgerRunbookHandler";

const CORRELATION_ID = "fe9fc906-22fc-4f45-b91d-2fb59f670d75";
const intent = {
  runbookId: ARKS_MICROSOFT_LEDGER_ADDENDUM_RUNBOOK_ID,
  requestedAction: "EXECUTE_COMPLETE_ARKS_LEDGER_CONTROL_REGISTER",
  verificationOnly: true,
};

function run(overrides: Record<string, unknown> = {}) {
  return dispatchArksMicrosoftLedgerRunbook({
    correlationId: CORRELATION_ID,
    parameters: {
      executionIntentObject: intent,
      documentEvidence: {
        ...ARKS_MICROSOFT_LEDGER_SOURCE_DOCUMENT,
        ...overrides,
      },
    },
  });
}

describe(ARKS_MICROSOFT_LEDGER_ADDENDUM_RUNBOOK_ID, () => {
  it("executes all seven document controls without performing a ledger or financial write", () => {
    const result = run();

    expect(result.executionStatus).toBe(
      "COMPLETE_ARKS_LEDGER_CONTROL_REGISTER_EXECUTED",
    );
    expect(result.sectionCount).toBe(7);
    expect(result.sections).toHaveLength(7);
    expect(
      result.sections.every(
        (section) => section.status === "CONTROL_REGISTERED",
      ),
    ).toBe(true);
    expect(result.operatingControls.authoritativeSourceWritePerformed).toBe(
      false,
    );
    expect(result.ledgerWritePerformed).toBe(false);
    expect(result.financialActionTaken).toBe(false);
    expect(result.authorityGranted).toBe(false);
  });

  it("fails closed on document drift and action flags", () => {
    expect(() => run({ sha256: "0".repeat(64) })).toThrow(
      /sha256 does not match/,
    );
    expect(() =>
      dispatchArksMicrosoftLedgerRunbook({
        correlationId: CORRELATION_ID,
        parameters: {
          executionIntentObject: intent,
          documentEvidence: ARKS_MICROSOFT_LEDGER_SOURCE_DOCUMENT,
          writeLedger: true,
        },
      }),
    ).toThrow(/Unsupported parameters/);
  });
});
