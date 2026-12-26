export type GenesisFetch = typeof fetch;
export type GenesisPodEndpoint = {
    name: string;
    ip: string;
};
export declare function genesisEdgeFetch(): GenesisFetch;
export declare function verifyGenesisReadiness(http: GenesisFetch): Promise<void>;
export declare function verifyGenesisProtocol(http: GenesisFetch, correlationId: string, origin?: string): Promise<void>;
export declare function isRoutableGenesisPodIp(ip: string): boolean;
export declare function verifyGenesisOwnedPods(pods: GenesisPodEndpoint[], correlationId: string): Promise<void>;
//# sourceMappingURL=genesisMcpRolloutProbe.d.ts.map