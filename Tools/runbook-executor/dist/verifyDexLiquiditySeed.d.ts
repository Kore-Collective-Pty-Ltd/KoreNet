type ReadMethod = 'eth_chainId' | 'eth_getBlockByNumber' | 'eth_getCode' | 'eth_call';
export type DexReadOnlyRpc = {
    request(method: ReadMethod, parameters: readonly unknown[]): Promise<unknown>;
};
/** Checks chain observations only, never custody, approval or permission to execute. */
export declare function verifyDexLiquiditySeed(input: unknown, readers: Partial<Record<1 | 7777, DexReadOnlyRpc>>, clock?: () => Date): Promise<{
    eventType: string;
    correlationId: string;
    causationId: string;
    timestampUtc: string;
    observation: {
        preparationSha256: string;
        receipts: {
            chainId: 1 | 7777;
            poolAddress: string;
            blockNumber: number;
            blockHash: string;
            codeHashes: Record<string, string>;
            canonicalFactoryMembershipVerified: boolean;
        }[];
        status: "MATCHED_RPC_OBSERVATIONS_NOT_EXECUTION_AUTHORIZATION";
    };
    observationSha256: string;
    remainingChecks: string[];
    signed: boolean;
    submitted: boolean;
    executionAuthorized: boolean;
}>;
export {};
//# sourceMappingURL=verifyDexLiquiditySeed.d.ts.map