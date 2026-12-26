export declare const INVESTEC_PB_DIAGNOSTIC_ROLLOUT_ID = "RB-INVESTEC-PB-DIAGNOSTIC-ROLLOUT-001";
export declare const INVESTEC_PB_DIAGNOSTIC_ROLLOUT_SCRIPT = "Scripts/rb_investec_pb_diagnostic_rollout_001.py";
export declare function investecPbDiagnosticRolloutRegistration(env?: NodeJS.ProcessEnv): {
    runbookId: string;
    title: string;
    registered: true;
    disabledForExecution: boolean;
    eligibleOnlyAfterArming: true;
    executionIntentRequired: true;
    executable: boolean;
    executionPath: string;
    scriptPath: string;
    specPath: string;
    requiredParams: string[];
    optionalParams: string[];
    confirmationPhrase: string;
    movesMoney: boolean;
    setsCustomerVisible: boolean;
    pnrPreflightRequired: boolean;
    approvalEnvelopeRequired: boolean;
    durableNonceRequired: boolean;
    autoRollbackOnFailure: boolean;
    risk: "HIGH";
    registrationStatus: "ACTIVE";
    implementationStatus: "READY";
    note: string;
};
//# sourceMappingURL=investecPbDiagnosticRolloutRegistration.d.ts.map