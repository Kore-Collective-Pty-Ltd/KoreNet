export declare const TREASURY_ROLES: ReadonlySet<string>;
export type ApprovalPosition = 'maker' | 'checker' | 'sole';
export type TreasuryPolicyDecision = {
    allowed: true;
} | {
    allowed: false;
    reason: string;
    detail: string;
};
export declare function isTreasuryRole(role: unknown): boolean;
/**
 * Exact minor units, or null when the amount is absent or not a well-formed
 * decimal string. Never rounds and never coerces a float.
 */
export declare function parseAmountMinorUnits(parameters: unknown): bigint | null;
/**
 * Unset means zero, so an unconfigured ceiling makes an automated checker
 * insufficient for every amount rather than sufficient for all of them.
 */
export declare function resolveAutomatedCheckerCeiling(value?: string | undefined): bigint;
export declare function evaluateTreasuryApprovalPolicy(input: {
    authorityRole: string;
    authorityIsAutomated: boolean;
    position: ApprovalPosition;
    parameters: unknown;
    ceilingMinorUnits: bigint;
}): TreasuryPolicyDecision;
//# sourceMappingURL=treasuryAuthorityPolicy.d.ts.map