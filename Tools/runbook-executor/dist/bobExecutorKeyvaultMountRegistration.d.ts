export declare const BOB_EXECUTOR_KEYVAULT_MOUNT_RUNBOOK_ID = "RB-BOB-EXECUTOR-KEYVAULT-MOUNT-001";
export declare const BOB_EXECUTOR_KEYVAULT_MOUNT_SCRIPT = "Scripts/rb_bob_executor_keyvault_mount_001.py";
export declare function bobExecutorKeyvaultMountRegistration(env?: NodeJS.ProcessEnv): {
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
//# sourceMappingURL=bobExecutorKeyvaultMountRegistration.d.ts.map