export declare const DC10_AUTHORITY_CUTOVER_RUNBOOK_ID = "RB-DC10-AUTHORITY-CUTOVER-001";
export declare function prepareDc10AuthorityCutover(input: {
    registryYaml: string;
    expectedRegistrySha256: string;
    reconciliationJson: string;
    dc9ReproofSha256: string;
    tenantId: string;
    correlationId: string;
    domains: string[];
}): {
    runbookId: string;
    correlationId: string;
    tenantId: string;
    eventType: string;
    timestampUtc: string;
    status: string;
    sourceSha256: string;
    targetSha256: string;
    changedDomains: string[];
    registryYaml: string;
    authorityCutover: boolean;
    executionEnabled: boolean;
};
//# sourceMappingURL=dc10AuthorityCutoverRunbook.d.ts.map