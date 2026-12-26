export declare const UNIV2_ROUTER: string;
/** Offline calldata preparation only; supplied observations are not authenticated attestations. */
export declare function prepareDexLiquiditySeed(input: unknown, clock?: Date): {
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
//# sourceMappingURL=prepareDexLiquiditySeed.d.ts.map