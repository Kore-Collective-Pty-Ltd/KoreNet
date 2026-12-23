export declare function redisSpecSha256(spec: Record<string, unknown>): string;
export type RedisAliasPatch = {
    op: 'test' | 'replace';
    path: string;
    value: unknown;
};
export declare function prepareApiRedisAliases(request: unknown, observedClusterUid: string, observedDeployment: unknown): {
    summary: {
        status: "PREPARED_NOT_EXECUTABLE";
        correlationId: string;
        context: string;
        namespace: string;
        deployment: string;
        canonicalSecret: string;
        canonicalKey: string;
        alreadyConfigured: boolean;
        productionMutated: boolean;
        sourceVerified: boolean;
        approvalVerified: boolean;
        preflightVerified: boolean;
    };
    patch: RedisAliasPatch[];
    prepareRollback(currentClusterUid: string, currentSnapshot: unknown): RedisAliasPatch[];
};
//# sourceMappingURL=apiRedisAliasPlan.d.ts.map