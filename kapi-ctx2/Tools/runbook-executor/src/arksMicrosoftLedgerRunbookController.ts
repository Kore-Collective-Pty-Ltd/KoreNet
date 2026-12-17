import {
  executeArksMicrosoftLedgerRunbook,
  type ArksMicrosoftLedgerRunbookResult,
} from "./arksMicrosoftLedgerRunbookHandler";

type DispatchOptions = {
  parameters: Record<string, unknown>;
  correlationId: string;
};

export function dispatchArksMicrosoftLedgerRunbook(
  options: DispatchOptions,
): ArksMicrosoftLedgerRunbookResult {
  return executeArksMicrosoftLedgerRunbook(options);
}
