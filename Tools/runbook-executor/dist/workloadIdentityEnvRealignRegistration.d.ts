export declare const WORKLOAD_IDENTITY_ENVREALIGN_RUNBOOK_ID = "RB-WORKLOAD-IDENTITY-ENV-REALIGN-001";
export declare const WORKLOAD_IDENTITY_ENVREALIGN_SCRIPT = "Scripts/rb_workload_identity_env_realign_001.py";
export declare function workloadIdentityEnvRealignRegistration(env?: NodeJS.ProcessEnv): {
    runbookId: string;
    title: string;
    registered: true;
    disabledForExecution: boolean;
    eligibleOnlyAfterArming: boolean;
    executionIntentRequired: true;
    executable: boolean;
    executionPath: string;
    scriptPath: string;
    specPath: string;
    requiredParams: string[];
    optionalParams: string[];
    movesMoney: boolean;
    setsCustomerVisible: boolean;
    pnrPreflightRequired: boolean;
    approvalEnvelopeRequired: boolean;
    durableNonceRequired: boolean;
    confirmationPhrase: string;
    risk: "HIGH";
    registrationStatus: "ACTIVE";
    implementationStatus: "READY";
    note: string;
};
//# sourceMappingURL=workloadIdentityEnvRealignRegistration.d.ts.map