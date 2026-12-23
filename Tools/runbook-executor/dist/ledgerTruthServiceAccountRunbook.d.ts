import { type AsyncProcessResult } from './asyncProcess';
export declare const LEDGER_TRUTH_ACCOUNT_RUNBOOK_ID = "RB-AUSTRALIAEAST-LEDGER-TRUTH-SERVICEACCOUNT-001";
export declare function ledgerTruthDeploymentSpecHash(value: unknown): string;
export type LedgerTruthAccountPort = {
    run: (args: string[]) => Promise<AsyncProcessResult>;
    create: (manifest: Record<string, unknown>, dryRun: boolean) => Promise<AsyncProcessResult>;
};
export declare function dispatchLedgerTruthAccountRunbook(correlationId: string, confirmationPhrase: string, runbookId: string, parameters: Record<string, unknown>, suppliedPort?: LedgerTruthAccountPort): Promise<AsyncProcessResult>;
//# sourceMappingURL=ledgerTruthServiceAccountRunbook.d.ts.map