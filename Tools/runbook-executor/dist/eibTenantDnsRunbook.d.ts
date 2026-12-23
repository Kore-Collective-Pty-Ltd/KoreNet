export declare const EIB_TENANT_DNS_RUNBOOK_ID = "RB-EIB-TENANT-DNS-001";
export declare const EIB_TENANT_DNS_METADATA: Readonly<{
    subscriptionId: "5ebb02ce-71f3-409b-91d3-e33bd7352b03";
    resourceGroup: "korenetprod";
    zone: "korenet.cloud";
    record: "eib";
    fqdn: "eib.korenet.cloud";
    ipv4Address: "172.191.98.135";
    ttl: 3600;
    resourcePath: string;
}>;
export type DnsRecord = {
    id?: string;
    name?: string;
    type?: string;
    etag?: string;
    properties: {
        TTL: number;
        ARecords: Array<{
            ipv4Address: string;
        }>;
        metadata?: Record<string, string>;
    };
};
export type DnsPort = {
    read: () => Promise<DnsRecord | undefined>;
    write: (record: DnsRecord, options?: {
        ifMatch?: string;
        createOnly?: boolean;
    }) => Promise<void>;
    delete: () => Promise<void>;
};
export type DnsVerifier = () => Promise<string[]>;
export type EibTenantDnsResult = {
    status: 'COMPLETED' | 'FAILED';
    exitCode: number;
    stdoutTail: string;
    stderrTail: string;
};
export declare const toWritableDnsRecord: (record: DnsRecord) => DnsRecord;
export declare function validateEibTenantDnsParameters(runbookId: string, parameters: Record<string, unknown>): string | undefined;
export declare function dispatchEibTenantDnsRunbook(runbookId: string, parameters: Record<string, unknown>, dns?: DnsPort, verify?: DnsVerifier): Promise<EibTenantDnsResult>;
//# sourceMappingURL=eibTenantDnsRunbook.d.ts.map