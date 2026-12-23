export declare const QUEST_KOREBRIDGE_REPAIR_RUNBOOK_ID = "RB-QUEST-KOREBRIDGE-REPIN-001";
type RepairResult = {
    status: string;
    exitCode: number;
    stdoutTail: string;
    stderrTail: string;
};
export declare function verifyQuestPortOnlyDiff(before: string, after: string, changedFiles: string[]): void;
export declare function dispatchQuestKorebridgeRepairRunbook(correlationId: string, confirmationPhrase: string, runbookId: string, parameters: Record<string, unknown>): RepairResult;
export {};
//# sourceMappingURL=questKorebridgeRepairRunbook.d.ts.map