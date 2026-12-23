export declare const INGRESS_ATOMIC_ROLLOUT_RUNBOOK_ID = "RB-INGRESS-NGINX-ATOMIC-ROLLOUT-001";
export declare const INGRESS_ATOMIC_ROLLOUT_SCRIPT = "Scripts/rb_ingress_nginx_atomic_rollout_001.py";
export declare function ingressAtomicRolloutRegistration(env?: NodeJS.ProcessEnv): {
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
    registrationStatus: "PENDING_IMPLEMENTATION";
    implementationStatus: "AUTHORED_INERT";
    note: string;
};
//# sourceMappingURL=ingressAtomicRolloutRegistration.d.ts.map