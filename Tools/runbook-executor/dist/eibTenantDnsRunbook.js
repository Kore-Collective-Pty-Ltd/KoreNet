"use strict";
Object.defineProperty(exports, "__esModule", { value: true });
exports.toWritableDnsRecord = exports.EIB_TENANT_DNS_METADATA = exports.EIB_TENANT_DNS_RUNBOOK_ID = void 0;
exports.validateEibTenantDnsParameters = validateEibTenantDnsParameters;
exports.dispatchEibTenantDnsRunbook = dispatchEibTenantDnsRunbook;
const identity_1 = require("@azure/identity");
const promises_1 = require("node:dns/promises");
exports.EIB_TENANT_DNS_RUNBOOK_ID = 'RB-EIB-TENANT-DNS-001';
const REQUESTED_ACTION = 'CREATE_EIB_TENANT_PORTAL_DNS';
const API_VERSION = '2023-07-01-preview';
const SUBSCRIPTION_ID = '5ebb02ce-71f3-409b-91d3-e33bd7352b03';
const RESOURCE_GROUP = 'korenetprod';
const ZONE = 'korenet.cloud';
const RECORD = 'eib';
const FQDN = 'eib.korenet.cloud';
const IPV4 = '172.191.98.135';
const TTL = 3600;
const RESOURCE_PATH = `/subscriptions/${SUBSCRIPTION_ID}/resourceGroups/${RESOURCE_GROUP}` +
    `/providers/Microsoft.Network/dnsZones/${ZONE}/A/${RECORD}`;
const RESOURCE_URL = `https://management.azure.com${RESOURCE_PATH}?api-version=${API_VERSION}`;
exports.EIB_TENANT_DNS_METADATA = Object.freeze({
    subscriptionId: SUBSCRIPTION_ID,
    resourceGroup: RESOURCE_GROUP,
    zone: ZONE,
    record: RECORD,
    fqdn: FQDN,
    ipv4Address: IPV4,
    ttl: TTL,
    resourcePath: RESOURCE_PATH,
});
const desiredRecord = () => ({
    properties: {
        TTL,
        ARecords: [{ ipv4Address: IPV4 }],
        metadata: {
            owner: 'korenet-portal',
            purpose: 'emirates-islamic-tenant-portal',
        },
    },
});
const toWritableDnsRecord = (record) => ({
    properties: structuredClone(record.properties),
});
exports.toWritableDnsRecord = toWritableDnsRecord;
function isNotFound(error) {
    return typeof error === 'object' && error !== null &&
        'status' in error && error.status === 404;
}
async function responseError(response) {
    const text = (await response.text()).slice(0, 1000);
    return Object.assign(new Error(`Azure DNS HTTP ${response.status}: ${text}`), {
        status: response.status,
    });
}
function defaultDnsPort() {
    const credential = new identity_1.DefaultAzureCredential();
    const request = async (method, body, options) => {
        const token = await credential.getToken('https://management.azure.com/.default');
        if (!token?.token)
            throw new Error('Azure Resource Manager token unavailable');
        const response = await fetch(RESOURCE_URL, {
            method,
            headers: {
                accept: 'application/json',
                authorization: `Bearer ${token.token}`,
                ...(body ? { 'content-type': 'application/json' } : {}),
                ...(options?.ifMatch ? { 'if-match': options.ifMatch } : {}),
                ...(options?.createOnly ? { 'if-none-match': '*' } : {}),
            },
            body: body ? JSON.stringify(body) : undefined,
            signal: AbortSignal.timeout(20_000),
        });
        if (!response.ok)
            throw await responseError(response);
        return response;
    };
    return {
        read: async () => {
            try {
                return await (await request('GET')).json();
            }
            catch (error) {
                if (isNotFound(error))
                    return undefined;
                throw error;
            }
        },
        write: async (record, options) => {
            await request('PUT', (0, exports.toWritableDnsRecord)(record), options);
        },
        delete: async () => {
            try {
                await request('DELETE');
            }
            catch (error) {
                if (!isNotFound(error))
                    throw error;
            }
        },
    };
}
const sleep = (milliseconds) => new Promise((resolve) => setTimeout(resolve, milliseconds));
const defaultVerifier = async () => {
    const authoritativeIps = await (0, promises_1.resolve4)('ns1-06.azure-dns.com');
    const authoritative = new promises_1.Resolver();
    authoritative.setServers(authoritativeIps);
    const publicResolver = new promises_1.Resolver();
    publicResolver.setServers(['1.1.1.1', '8.8.8.8']);
    let lastObserved = [];
    for (let attempt = 1; attempt <= 12; attempt += 1) {
        try {
            lastObserved = await Promise.all([
                authoritative.resolve4(FQDN),
                publicResolver.resolve4(FQDN),
            ]);
            if (lastObserved.every((addresses) => addresses.length === 1 && addresses[0] === IPV4))
                return [IPV4];
        }
        catch (error) {
            lastObserved = [[error instanceof Error ? error.message : String(error)]];
        }
        if (attempt < 12)
            await sleep(10_000);
    }
    throw new Error(`${FQDN} did not converge on authoritative and public DNS: ${JSON.stringify(lastObserved)}`);
};
function validateEibTenantDnsParameters(runbookId, parameters) {
    if (runbookId !== exports.EIB_TENANT_DNS_RUNBOOK_ID)
        return 'runbookId mismatch';
    const allowed = new Set(['execute', 'executionIntentObject']);
    const unexpected = Object.keys(parameters).filter((key) => !allowed.has(key));
    if (unexpected.length > 0)
        return `unsupported parameters: ${unexpected.sort().join(', ')}`;
    const intent = parameters['executionIntentObject'];
    if (typeof intent !== 'object' || intent === null || Array.isArray(intent)) {
        return 'executionIntentObject must be an object';
    }
    const values = intent;
    if (values['runbookId'] !== exports.EIB_TENANT_DNS_RUNBOOK_ID)
        return 'executionIntentObject.runbookId mismatch';
    if (values['requestedAction'] !== REQUESTED_ACTION) {
        return `executionIntentObject.requestedAction must be ${REQUESTED_ACTION}`;
    }
    if (values['movesMoney'] !== false || values['financialExecution'] !== false) {
        return 'executionIntentObject must explicitly prohibit financial execution';
    }
    return undefined;
}
function matchesDesired(record) {
    return record?.properties.TTL === TTL &&
        record.properties.ARecords.length === 1 &&
        record.properties.ARecords[0]?.ipv4Address === IPV4;
}
async function dispatchEibTenantDnsRunbook(runbookId, parameters, dns = defaultDnsPort(), verify = defaultVerifier) {
    const validation = validateEibTenantDnsParameters(runbookId, parameters);
    if (validation) {
        return { status: 'FAILED', exitCode: 2, stdoutTail: '', stderrTail: validation };
    }
    let previous;
    let mutated = false;
    try {
        previous = await dns.read();
        if (parameters['execute'] !== true) {
            return {
                status: 'COMPLETED',
                exitCode: 0,
                stdoutTail: JSON.stringify({ mode: 'DRY_RUN', resource: RESOURCE_PATH, currentMatches: matchesDesired(previous) }),
                stderrTail: '',
            };
        }
        if (!matchesDesired(previous)) {
            await dns.write(desiredRecord(), previous?.etag ? { ifMatch: previous.etag } : { createOnly: true });
            mutated = true;
        }
        const observed = await verify();
        if (observed.length !== 1 || observed[0] !== IPV4) {
            throw new Error(`${FQDN} expected ${IPV4}; observed ${JSON.stringify(observed)}`);
        }
        return {
            status: 'COMPLETED',
            exitCode: 0,
            stdoutTail: JSON.stringify({ mode: 'EXECUTE', fqdn: FQDN, addresses: observed }),
            stderrTail: '',
        };
    }
    catch (error) {
        const rollbackFailures = [];
        if (mutated) {
            try {
                if (previous) {
                    const current = await dns.read();
                    await dns.write(previous, current?.etag ? { ifMatch: current.etag } : undefined);
                }
                else {
                    await dns.delete();
                }
            }
            catch (rollbackError) {
                rollbackFailures.push(rollbackError instanceof Error ? rollbackError.message : String(rollbackError));
            }
        }
        return {
            status: 'FAILED',
            exitCode: 3,
            stdoutTail: '',
            stderrTail: JSON.stringify({
                error: error instanceof Error ? error.message : String(error),
                rollbackAttempted: mutated,
                rollbackFailures,
            }),
        };
    }
}
//# sourceMappingURL=eibTenantDnsRunbook.js.map