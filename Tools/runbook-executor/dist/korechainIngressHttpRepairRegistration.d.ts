export declare const KORECHAIN_INGRESS_HTTP_REPAIR_RUNBOOK_ID = "RB-KORECHAIN-INGRESS-HTTP-REPAIR-001";
export declare const KORECHAIN_INGRESS_HTTP_REPAIR_SCRIPT = "Scripts/rb_korechain_ingress_http_repair_001.py";
export declare function korechainIngressHttpRepairRegistration(env?: NodeJS.ProcessEnv): {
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
//# sourceMappingURL=korechainIngressHttpRepairRegistration.d.ts.map