export declare const CHAT_GADGET_SCRIPT_HANDLERS: Readonly<Record<string, string>>;
export declare function chatGadgetRolloutRegistrations(env?: NodeJS.ProcessEnv): {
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
}[];
//# sourceMappingURL=chatGadgetRolloutRegistration.d.ts.map