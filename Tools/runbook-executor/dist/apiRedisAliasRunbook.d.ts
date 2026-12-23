export declare const API_REDIS_ALIAS_RUNBOOK_ID = "RB-API-REDIS-ALIAS-RECONCILE-001";
export type RedisRunbookIo = {
    kube(args: string[], input?: string, timeout?: number): Promise<string>;
    canonical(): Promise<{
        value: string;
        version: string;
    }>;
    verify(value: string): Promise<void>;
    publicHealth(): Promise<void>;
    preflight(): Promise<void>;
    audit(event: string, detail: Record<string, unknown>): Promise<void>;
};
export declare function redisKubeConfiguration(environment: NodeJS.ProcessEnv, namespace: string): {
    apiVersion: string;
    kind: string;
    clusters: {
        name: string;
        cluster: {
            server: string;
            'certificate-authority': string;
        };
    }[];
    users: {
        name: string;
        user: {
            tokenFile: string;
        };
    }[];
    contexts: {
        name: string;
        context: {
            cluster: string;
            user: string;
            namespace: string;
        };
    }[];
    'current-context': string;
};
export declare const apiRedisKube: RedisRunbookIo['kube'];
export declare function readCanonicalRedis(): Promise<{
    value: string;
    version: string;
}>;
export declare function verifyCanonicalRedis(value: string): Promise<void>;
export declare function verifyPublicRedisHealth(): Promise<void>;
export declare function dispatchApiRedisAliases(correlationId: string, confirmationPhrase: string, parameters: unknown, configuredTenant: string, io: RedisRunbookIo): Promise<{
    status: "COMPLETED" | "FAILED";
    exitCode: number;
    stdoutTail: string;
    stderrTail: string;
}>;
//# sourceMappingURL=apiRedisAliasRunbook.d.ts.map