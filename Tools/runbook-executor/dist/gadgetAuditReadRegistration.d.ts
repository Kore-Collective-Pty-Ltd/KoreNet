export declare const GADGET_AUDIT_READ_SCRIPT = "Scripts/rb_gadget_audit_read_prerequisites_001.py";
export declare function gadgetAuditReadRegistration(env?: NodeJS.ProcessEnv): {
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
    autoRollbackOnFailure: boolean;
    risk: "HIGH";
    registrationStatus: "ACTIVE";
    implementationStatus: "READY";
    note: string;
};
//# sourceMappingURL=gadgetAuditReadRegistration.d.ts.map