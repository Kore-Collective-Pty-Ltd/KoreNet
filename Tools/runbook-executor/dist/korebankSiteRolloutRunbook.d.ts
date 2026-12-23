export declare const KOREBANK_SITE_ROLLOUT_RUNBOOK_ID = "RB-KOREBANK-SITE-ROLLOUT-001";
export type KoreBankSiteRolloutResult = {
    status: string;
    exitCode: number | null;
    stdoutTail: string;
    stderrTail: string;
};
export declare function dispatchKoreBankSiteRolloutRunbook(correlationId: string, confirmationPhrase: string, runbookId: string, parameters: Record<string, unknown>): KoreBankSiteRolloutResult;
//# sourceMappingURL=korebankSiteRolloutRunbook.d.ts.map