import { Transaction } from 'ethers';
import type { ExecutorPersistence } from './executorPersistence';
export declare const GENESIS_BURN_RUNBOOK_ID = "RB-GENESIS-BURN-500T-001";
export declare const GENESIS_BURN_TOKENS = "500000000000000";
export declare function prepareGenesisBurn(parameters: unknown, bindingJson: string): {
    request: {
        executionIntentObject: {
            runbookId: "RB-GENESIS-BURN-500T-001";
            requestedAction: "BURN_KORE_500T";
        };
        tenantId: string;
        causationId: string;
        execute: boolean;
        idempotencyId: string;
        bindingSha256: string;
        amount: "500000000000000";
        token: "KORE";
        signedTransaction: string;
    };
    binding: {
        symbol: "KORE";
        tenantId: string;
        method: "burn(uint256)";
        source: string;
        decimals: number;
        chainId: string;
        contract: string;
        runtimeCodeHash: string;
        maxGas: string;
        maxFeePerGas: string;
        minConfirmations: number;
    };
    transaction: Transaction & {
        type: number;
        typeName: string;
        from: string;
        signature: import("ethers").Signature;
    };
    amountBaseUnits: bigint;
    transactionHash: string;
    payloadSha256: string;
};
export type GenesisBurnResult = {
    status: 'COMPLETED' | 'FAILED';
    runbookId: typeof GENESIS_BURN_RUNBOOK_ID;
    correlationId: string;
    executedAt: string;
    executionStatus: 'VALIDATED_NOT_SUBMITTED' | 'BURN_CONFIRMED' | 'REVERTED' | 'UNKNOWN';
    submissionAttempted: boolean;
    movementExecuted: boolean | null;
    transactionHash: string;
    payloadSha256: string;
    blockHash?: string;
    evidenceId?: string;
    canonicalGenesisFinalized: false;
};
type Options = {
    parameters: Record<string, unknown>;
    correlationId: string;
    env?: NodeJS.ProcessEnv;
    request?: typeof fetch;
    bindingJson?: string;
    persistence?: Pick<ExecutorPersistence, 'claimOperation' | 'putArtifact'>;
};
export declare function executeGenesisBurn(options: Options): Promise<GenesisBurnResult>;
export {};
//# sourceMappingURL=genesisBurnRunbook.d.ts.map