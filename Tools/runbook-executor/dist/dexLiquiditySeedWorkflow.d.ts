import { type DexReadOnlyRpc } from './verifyDexLiquiditySeed';
export declare class DexReadOnlyRpcError extends Error {
}
/** No wallet/provider abstraction: the transport cannot send a transaction or sign. */
export declare function createDexReadOnlyRpc(endpoint: string, fetcher?: typeof fetch): DexReadOnlyRpc;
export declare function createDexReaders(configuration: unknown, fetcher?: typeof fetch): Partial<Record<1 | 7777, DexReadOnlyRpc>>;
/** One review bundle ties unsigned calldata to the exact independently read plan hash. */
export declare function runDexLiquiditySeedWorkflow(input: unknown, mode: 'prepare' | 'verify', readers?: Partial<Record<1 | 7777, DexReadOnlyRpc>>, clock?: () => Date): Promise<{
    eventType: string;
    correlationId: string;
    causationId: string;
    tenantId: string;
    timestampUtc: string;
    status: string;
    preparation: {
        eventType: string;
        correlationId: string;
        causationId: string;
        timestampUtc: string;
        status: "UNSIGNED_CALLDATA_FOR_REVIEW_ONLY";
        allocatedKusdBaseUnits: string;
        unallocatedKusdBaseUnits: string;
        plan: {
            tenantId: string;
            kusdBudgetBaseUnits: string;
            preparations: {
                venue: "KORECHAIN_PRIVATE" | "ETHEREUM_UNIV2";
                chainId: 1 | 7777;
                poolAddress: string;
                idempotencyKey: string;
                evidence: {
                    source: string;
                    paused: boolean;
                    idempotencyKey: string;
                    venue: "KORECHAIN_PRIVATE" | "ETHEREUM_UNIV2";
                    chainId: 1 | 7777;
                    poolAddress: string;
                    kusd: {
                        amount: string;
                        address: string;
                        decimals: number;
                        balanceBaseUnits: string;
                        encumberedBaseUnits: string;
                        backingEvidence: {
                            sha256: string;
                            sourceRef: string;
                            observedAtUtc: string;
                            blockNumber: number;
                        };
                    };
                    quote: {
                        amount: string;
                        address: string;
                        decimals: number;
                        balanceBaseUnits: string;
                        encumberedBaseUnits: string;
                        backingEvidence: {
                            sha256: string;
                            sourceRef: string;
                            observedAtUtc: string;
                            blockNumber: number;
                        };
                    };
                    token0: string;
                    token1: string;
                    reserve0BaseUnits: string;
                    reserve1BaseUnits: string;
                    liquidityAdminVerified: boolean;
                    feeBps: number;
                    maxFeePerGasWei: string;
                    maxTotalGasWei: string;
                    slippageBps: number;
                    recipient: string;
                    deadlineUtc: string;
                    observation: {
                        sha256: string;
                        sourceRef: string;
                        observedAtUtc: string;
                        blockNumber: number;
                    };
                };
                openingPrice: {
                    quoteBaseUnits: string;
                    kusdBaseUnits: string;
                    quoteDecimals: number;
                    kusdDecimals: number;
                };
                custodyModel: string;
                executorMustEnforce: string[];
                calls: {
                    chainId: 1 | 7777;
                    from: string;
                    to: string;
                    data: string;
                    value: string;
                }[];
            }[];
        };
        planSha256: string;
        evidenceValidation: "CONSISTENCY_ONLY_NOT_INDEPENDENT_PROVENANCE_VERIFICATION";
        executionAuthorized: boolean;
        signed: boolean;
        submitted: boolean;
    };
    verification: {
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
    } | null;
    remainingChecks: string[];
    signed: boolean;
    submitted: boolean;
    executionAuthorized: boolean;
}>;
//# sourceMappingURL=dexLiquiditySeedWorkflow.d.ts.map