export declare const GADGET_AUDIT_READ_ID = "RB-GADGET-AUDIT-READ-PREREQUISITES-001";
type DispatchResult = {
    status: string;
    exitCode: number | null;
    stdoutTail: string;
    stderrTail: string;
};
export declare function normalizeGadgetGrantDispatch(runbookId: string, correlationId: string, result: DispatchResult): DispatchResult;
export {};
//# sourceMappingURL=gadgetAuditReadDispatch.d.ts.map