export declare const FNB_R1_PROVISION_RUNBOOK_ID = "RB-FNB-R1-ACTIVATION-001";
export declare function buildFnbR1ProvisionParameters(deploymentInput: unknown, image: string, bindingJson: string, providerInput: unknown, execute?: boolean): {
    executionIntentObject: {
        runbookId: "RB-FNB-R1-ACTIVATION-001";
        requestedAction: "ACTIVATE_FNB_R1_CONFIGURATION";
        financialExecution: false;
    };
    image: string;
    execute: boolean;
    expectedDeploymentUid: string;
    expectedResourceVersion: string;
    bindingSha256: string;
    credentialProjectionSha256: string;
    bootstrapMissing: boolean;
    preparedBindingJson?: string | undefined;
};
export type ActivationCommand = (args: string[]) => Promise<string>;
export declare function prepareFnbR1Provision(parametersInput: unknown, correlationId: string, run?: ActivationCommand): Promise<{
    parameters: {
        executionIntentObject: {
            runbookId: "RB-FNB-R1-ACTIVATION-001";
            requestedAction: "ACTIVATE_FNB_R1_CONFIGURATION";
            financialExecution: false;
        };
        image: string;
        execute: boolean;
        expectedDeploymentUid: string;
        expectedResourceVersion: string;
        bindingSha256: string;
        credentialProjectionSha256: string;
        bootstrapMissing: boolean;
        preparedBindingJson?: string | undefined;
    };
    plan: {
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
        deploymentPatch: import("./fnbR1Activation").ActivationPatchOperation[];
        prerequisites: {
            qaSecretProviderClass: string;
            bindingSecret: string;
            bindingKey: string;
            sourceEvidenceOnEmptyDir: boolean;
        };
    };
    resourcesToCreate: Record<string, unknown>[];
}>;
export declare function runFnbR1ActivationWorker(parametersInput: unknown, correlationId: string, run?: ActivationCommand): Promise<{
    status: string;
    correlationId: string;
    paymentSubmitted: boolean;
    bindingSha256: string;
}>;
export declare function dispatchFnbR1ProvisionRunbook(correlationId: string, confirmationPhrase: string, runbookId: string, parametersInput: unknown, run?: ActivationCommand): Promise<{
    status: string;
    exitCode: number;
    stderrTail: string;
    stdoutTail: string;
}>;
//# sourceMappingURL=fnbR1ProvisionRunbook.d.ts.map