export type ActivationPatchOperation = {
    op: 'test' | 'add' | 'replace';
    path: string;
    value: unknown;
};
export declare function buildFnbR1Activation(deploymentInput: unknown, options: {
    image: string;
    correlationId: string;
    bindingSha256: string;
}): {
    correlationId: string;
    environment: "QA";
    financialEffect: "REAL_MONEY";
    status: "PREPARED_NOT_APPLIED";
    paymentSubmitted: false;
    namespace: "korenet-copilot";
    deployment: "mcp-runbook-executor";
    previousImage: string;
    image: string;
    bindingSha256: string;
    deploymentPatch: ActivationPatchOperation[];
    prerequisites: {
        qaSecretProviderClass: string;
        bindingSecret: string;
        bindingKey: string;
        sourceEvidenceOnEmptyDir: boolean;
    };
};
//# sourceMappingURL=fnbR1Activation.d.ts.map