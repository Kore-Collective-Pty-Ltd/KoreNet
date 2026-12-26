export declare const KORS_ROUTING_REPAIR_RUNBOOK_ID = "RB-KORS-PASA-RTGS-ROUTES-001";
export declare const KORS_ROUTING_SOURCE_REVISION = "2dd1d8578fe153cea564703778feead3a3fab1fa";
export declare const korsRouteChanges: readonly [readonly ["MessagingRails__PASA__GatewayUrl", "http://korenet-korenet-api:8080/api/v1/gateway/messaging-rail/PASA", "http://kors-golive:8080/api/v1/gateway/messaging-rail/PASA"], readonly ["MessagingRails__RTGS__GatewayUrl", "http://korenet-korenet-api:8080/api/v1/gateway/messaging-rail/RTGS", "http://kors-golive:8080/api/v1/gateway/messaging-rail/RTGS"], readonly ["PASA_GATEWAY_URL", "http://korenet-korenet-api:8080/api/v1/gateway/messaging-rail/PASA", "http://kors-golive:8080/api/v1/gateway/messaging-rail/PASA"], readonly ["RTGS_GATEWAY_URL", "http://korenet-korenet-api:8080/api/v1/gateway/messaging-rail/RTGS", "http://kors-golive:8080/api/v1/gateway/messaging-rail/RTGS"], readonly ["MessagingRails__PASA__UpstreamGatewayUrl", "http://rtgs-connector:8080", "http://rtgs-connector.default.svc.cluster.local:8080"], readonly ["MessagingRails__RTGS__UpstreamGatewayUrl", "http://rtgs-connector:8080", "http://rtgs-connector.default.svc.cluster.local:8080"], readonly ["MessagingRails__InstitutionalRouting__RtgsConnectorBaseUrl", "http://rtgs-connector:8080", "http://rtgs-connector.default.svc.cluster.local:8080"]];
export type RoutingRepairDependencies = {
    run: (args: string[], input?: string) => string | Promise<string>;
    persist: (correlationId: string, evidence: Record<string, unknown>) => void | Promise<void>;
};
export type RoutingRepairResult = {
    status: 'COMPLETED' | 'FAILED';
    exitCode: number;
    stdoutTail: string;
    stderrTail: string;
};
export declare const runRoutingKubectl: (args: string[], input?: string) => Promise<string>;
export declare function dispatchKorsRoutingRepairRunbook(correlationId: string, confirmationPhrase: string, runbookId: string, parameters: Record<string, unknown>, dependencies?: RoutingRepairDependencies): Promise<RoutingRepairResult>;
//# sourceMappingURL=korsRoutingRepairRunbook.d.ts.map