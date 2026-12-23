export type DualApprovalRequirement = {
    status: 'REQUIRED';
} | {
    status: 'NOT_REQUIRED';
} | {
    status: 'SPEC_UNREADABLE';
    detail: string;
};
export declare function resolveDualApprovalRequirement(runbookId: string, repoRoot?: string): DualApprovalRequirement;
export declare function resetDualApprovalSpecIndex(): void;
//# sourceMappingURL=dualApprovalSpec.d.ts.map