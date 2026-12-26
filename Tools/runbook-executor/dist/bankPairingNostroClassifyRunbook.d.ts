export declare const BANK_PAIRING_NOSTRO_CLASSIFY_RUNBOOK_ID = "RB-BANK-PAIRING-NOSTRO-CLASSIFY-001";
export type BankPairingNostroClassifyResult = {
    status: 'COMPLETED' | 'FAILED' | 'DRY_RUN';
    exitCode: number | null;
    stdoutTail: string;
    stderrTail: string;
};
export declare function dispatchBankPairingNostroClassifyRunbook(correlationId: string, confirmationPhrase: string, runbookId: string, parameters: Record<string, unknown>): BankPairingNostroClassifyResult;
//# sourceMappingURL=bankPairingNostroClassifyRunbook.d.ts.map