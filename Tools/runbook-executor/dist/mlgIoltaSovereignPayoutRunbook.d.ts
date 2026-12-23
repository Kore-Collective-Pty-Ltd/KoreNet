/**
 * RB-MLG-IOLTA-SOVEREIGN-PAYOUT-001 — preflight-evidence verifier.
 *
 * The spec (config/runbooks/rb-mlg-iolta-sovereign-payout-001.yaml) is a
 * PROPOSAL: it intentionally omits scriptPath until approval, defaults
 * dryRun:true, and lists preflight requirements (approval ticket, beneficiary
 * onboarding, vault mapping, confirmation phrase, PNR state). This dispatcher
 * evaluates sealed evidence for each requirement and reports the verdict.
 * It has no payout path — no payment is constructed, signed, or transmitted
 * under any parameter set. Money movement requires an approved, separately
 * registered execution handler; this runbook's registry movesMoney flag
 * describes the proposal, not this verifier.
 */
export declare const MLG_IOLTA_SOVEREIGN_PAYOUT_RUNBOOK_ID = "RB-MLG-IOLTA-SOVEREIGN-PAYOUT-001";
export type IoltaRequirementResult = {
    requirement: string;
    status: 'VERIFIED' | 'NOT_EVIDENCED' | 'ENFORCED_BY_EXECUTOR';
    evidenceDigest?: string;
    detail: string;
};
export type MlgIoltaSovereignPayoutRunbookResult = {
    status: 'COMPLETED';
    message: string;
    runbookId: typeof MLG_IOLTA_SOVEREIGN_PAYOUT_RUNBOOK_ID;
    correlationId: string;
    executedAt: string;
    verificationOnly: true;
    specStatus: 'PROPOSAL';
    executionStatus: 'PREFLIGHT_EVIDENCE_EVALUATED';
    requirements: IoltaRequirementResult[];
    verifiedRequirementCount: number;
    preflightSatisfied: boolean;
    payoutExecuted: false;
    fundsMoved: false;
    deliveryExecuted: false;
    note: string;
};
export declare function executeMlgIoltaSovereignPayoutRunbook(options: {
    parameters: Record<string, unknown>;
    correlationId: string;
}): MlgIoltaSovereignPayoutRunbookResult;
//# sourceMappingURL=mlgIoltaSovereignPayoutRunbook.d.ts.map