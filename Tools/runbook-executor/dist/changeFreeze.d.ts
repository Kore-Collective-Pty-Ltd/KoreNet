export type ChangeFreezeDecision = {
    allowed: true;
    freezeActive: boolean;
} | {
    allowed: false;
    freezeActive: true;
    reason: 'CHANGE_FREEZE_ACTIVE';
    detail: string;
};
export declare function evaluateChangeFreeze(runbookId: string, freezeValue?: string | undefined): ChangeFreezeDecision;
//# sourceMappingURL=changeFreeze.d.ts.map