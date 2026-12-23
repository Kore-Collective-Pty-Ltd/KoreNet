export declare const VECTOR_ZULU_PROPOSAL_RUNBOOK_ID = "RB-VECTOR-ZULU-PROPOSAL-EXECUTE-V1";
type FetchResponse = {
    ok: boolean;
    status: number;
    json: () => Promise<unknown>;
};
type FetchLike = (input: string, init: {
    method: 'GET';
    headers: Record<string, string>;
    signal: AbortSignal;
}) => Promise<FetchResponse>;
export type VectorZuluProposalRunbookResult = {
    status: 'COMPLETED';
    message: string;
    runbookId: typeof VECTOR_ZULU_PROPOSAL_RUNBOOK_ID;
    correlationId: string;
    executedAt: string;
    verificationOnly: true;
    movementExecuted: false;
    executionStatus: 'VERIFIED_PENDING_RAIL_ADAPTER';
    proposal: {
        transferId: string;
        uetr: string;
        status: 'PENDING_APPROVAL';
        movementStatus: 'PENDING_APPROVAL';
    };
    instructionSummary: {
        amount: string;
        currency: string;
        beneficiaryReferenceSha256: string;
        beneficiaryBankIdentifier: string;
        rail: string;
        messageType: string;
        adapterRunbookId: string;
    };
};
type ExecuteOptions = {
    parameters: Record<string, unknown>;
    correlationId: string;
    apiBase?: string;
    fetchImpl?: FetchLike;
};
export declare function executeVectorZuluProposalRunbook(options: ExecuteOptions): Promise<VectorZuluProposalRunbookResult>;
export {};
//# sourceMappingURL=vectorZuluProposalRunbook.d.ts.map