import { type AsyncProcessResult } from './asyncProcess';
export declare const MCP_VERIFICATION_ROLLOUT_RUNBOOK_ID = "RB-MCP-VERIFICATION-ROLLOUT-001";
export type VerificationRolloutPort = {
    run: (args: string[]) => Promise<AsyncProcessResult>;
    readiness: () => Promise<boolean>;
};
export type VerificationRolloutResult = AsyncProcessResult & {
    rollback: 'NOT_ATTEMPTED' | 'VERIFIED' | 'FAILED' | 'REFUSED_DRIFT';
};
export declare function verificationSpecHash(spec: unknown): string;
export declare function dispatchVerificationMcpRolloutRunbook(correlationId: string, confirmationPhrase: string, runbookId: string, parameters: Record<string, unknown>, suppliedPort?: VerificationRolloutPort): Promise<VerificationRolloutResult>;
//# sourceMappingURL=verificationMcpRolloutRunbook.d.ts.map