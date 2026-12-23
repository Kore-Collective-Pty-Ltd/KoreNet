export declare const ZERO_REPLICA_PIN_SCALE_RUNBOOK_ID = "RB-ZERO-REPLICA-PIN-SCALE-001";
export declare const ZERO_REPLICA_PIN_SCALE_DISABLE_ENV = "RUNBOOK_DISABLE_ZERO_REPLICA_PIN_SCALE_001";
export declare const ZERO_REPLICA_TARGETS: {
    readonly orchestrator: readonly ["default", "koreorchestrator", "koreorchestrator", "kore-orchestrator", "a1065265ffa50a85e9dc4be86b2efa15774a4062efe08e6a553d63088a760e2b"];
    readonly 'benjii-dashboard': readonly ["korenet", "benjii-dashboard", "benjii-dashboard", "korenet/benjii-dashboard", "f09556e750af6018a42dd967500fc8636846a4cbbab2c9a9461208d339c760c6"];
    readonly 'dex-dashboard': readonly ["korenet", "dex-dashboard", "dex-dashboard", "dex-dashboard", "0fc4d1b63ccc854b7dce8a9d8aaec0e80f5e0a99167f48d8ecc275da35b017a1"];
    readonly dex2: readonly ["korenet", "dex2", "dex2", "dex-dashboard", "0fc4d1b63ccc854b7dce8a9d8aaec0e80f5e0a99167f48d8ecc275da35b017a1"];
    readonly 'international-receptors': readonly ["korenet", "international-receptors", "international-receptors", "international-receptors", "2c59eab8dcae69f96c276762dde9f2cf480ccad8a9f4d5ebe642bc6771c2f1b3"];
    readonly 'korechain-api': readonly ["korenet", "korechain-api", "korechain-api", "korechain-api", "5302b89f178538c400164a2f95ab59b4eb18f8dadb3a7dca9ebc0d4dfcda696b"];
    readonly 'atomic-settlement': readonly ["korenet", "korenet-akskoreneet-atomic-settlement-service", "atomic-settlement-service", "atomic-settlement-service", "415deac984a0d1ca86adad0a76e044a28a7dcfd398e55c61d7e354e55a5fc830"];
    readonly 'deployment-orchestrator': readonly ["korenet", "korenet-akskoreneet-deployment-orchestrator", "deployment-orchestrator", "deploymentorchestrator", "1d74806814222dd2c604b947249ddc06afd8e4a0e255b6c9ef186d078e775c90"];
    readonly koretradex: readonly ["korenet", "korenet-akskoreneet-koretradex", "koretradex", "koretradex", "933754385c4618cdfca14955eb615f33f2a1a34d108f6b5584c65fbfdb656717"];
    readonly moneysupply: readonly ["korenet", "korenet-akskoreneet-moneysupply", "moneysupply", "moneysupply", "b0353dcc71edb03aa5f482396b5d8eb8ce3e86eba7a1b253afdcb198246eaed0"];
    readonly 'pre-genesis-readiness': readonly ["korenet", "korenet-akskoreneet-pre-genesis-readiness", "pre-genesis-readiness", "korenet/pre-genesis-readiness", "ae4f8e433eb771e1cb230c8b017cb3e53a4feed6222059eccbed85f5f0925412"];
};
export type ZeroReplicaDependencies = {
    tenantId: string;
    readArtifact: (correlationId: string, name: string) => Promise<Buffer | null>;
};
type Result = {
    status: 'COMPLETED' | 'FAILED';
    exitCode: number;
    stdoutTail: string;
    stderrTail: string;
};
export declare function dispatchZeroReplicaPinScaleRunbook(correlationId: string, confirmationPhrase: string, runbookId: string, parameters: Record<string, unknown>, dependencies: ZeroReplicaDependencies): Promise<Result>;
export {};
//# sourceMappingURL=zeroReplicaPinScaleRunbook.d.ts.map