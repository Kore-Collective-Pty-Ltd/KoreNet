import {
  dispatchEibTenantDnsRunbook,
  EIB_TENANT_DNS_METADATA,
  EIB_TENANT_DNS_RUNBOOK_ID,
  toWritableDnsRecord,
  validateEibTenantDnsParameters,
} from './eibTenantDnsRunbook';
import type { DnsPort, DnsRecord } from './eibTenantDnsRunbook';

const parameters = {
  executionIntentObject: {
    runbookId: EIB_TENANT_DNS_RUNBOOK_ID,
    requestedAction: 'CREATE_EIB_TENANT_PORTAL_DNS',
    movesMoney: false,
    financialExecution: false,
  },
};

const desired = (): DnsRecord => ({
  properties: {
    TTL: 3600,
    ARecords: [{ ipv4Address: '172.191.98.135' }],
  },
});

class Harness implements DnsPort {
  current: DnsRecord | undefined;
  writes: DnsRecord[] = [];
  deletes = 0;
  async read() { return this.current; }
  async write(record: DnsRecord) { this.current = structuredClone(record); this.writes.push(structuredClone(record)); }
  async delete() { this.current = undefined; this.deletes += 1; }
}

test('fixed scope rejects every caller-selected DNS field', () => {
  expect(validateEibTenantDnsParameters(EIB_TENANT_DNS_RUNBOOK_ID, parameters)).toBeUndefined();
  for (const key of ['subscriptionId', 'resourceGroup', 'zone', 'record', 'fqdn', 'ipv4Address', 'ttl']) {
    expect(validateEibTenantDnsParameters(EIB_TENANT_DNS_RUNBOOK_ID, { ...parameters, [key]: 'other' }))
      .toContain('unsupported parameters');
  }
  expect(EIB_TENANT_DNS_METADATA).toMatchObject({
    resourceGroup: 'korenetprod', zone: 'korenet.cloud', record: 'eib',
    fqdn: 'eib.korenet.cloud', ipv4Address: '172.191.98.135', ttl: 3600,
  });
});

test('dry run reads but never writes', async () => {
  const harness = new Harness();
  const result = await dispatchEibTenantDnsRunbook(EIB_TENANT_DNS_RUNBOOK_ID, parameters, harness);
  expect(result.status).toBe('COMPLETED');
  expect(result.stdoutTail).toContain('DRY_RUN');
  expect(harness.writes).toHaveLength(0);
  expect(harness.deletes).toBe(0);
});

test('execute creates exactly the desired record and verifies it', async () => {
  const harness = new Harness();
  const result = await dispatchEibTenantDnsRunbook(
    EIB_TENANT_DNS_RUNBOOK_ID,
    { ...parameters, execute: true },
    harness,
    async () => ['172.191.98.135'],
  );
  expect(result.status).toBe('COMPLETED');
  expect(harness.writes).toHaveLength(1);
  expect(harness.current?.properties).toMatchObject(desired().properties);
});

test('verification failure restores a previous record', async () => {
  const harness = new Harness();
  harness.current = { properties: { TTL: 300, ARecords: [{ ipv4Address: '192.0.2.1' }] } };
  const result = await dispatchEibTenantDnsRunbook(
    EIB_TENANT_DNS_RUNBOOK_ID,
    { ...parameters, execute: true },
    harness,
    async () => ['192.0.2.2'],
  );
  expect(result.status).toBe('FAILED');
  expect(harness.writes).toHaveLength(2);
  expect(harness.current?.properties.ARecords[0]?.ipv4Address).toBe('192.0.2.1');
});

test('verification failure deletes a newly created record', async () => {
  const harness = new Harness();
  const result = await dispatchEibTenantDnsRunbook(
    EIB_TENANT_DNS_RUNBOOK_ID,
    { ...parameters, execute: true },
    harness,
    async () => [],
  );
  expect(result.status).toBe('FAILED');
  expect(harness.deletes).toBe(1);
  expect(harness.current).toBeUndefined();
});

test('ARM writes strip read-only record fields', () => {
  const writable = toWritableDnsRecord({
    id: 'read-only', name: 'read-only', type: 'read-only', etag: 'read-only',
    properties: desired().properties,
  });
  expect(writable).toEqual(desired());
});

test('failed write never rolls back or deletes concurrent state', async () => {
  const harness = new Harness();
  harness.write = async () => { throw new Error('precondition failed'); };
  const result = await dispatchEibTenantDnsRunbook(
    EIB_TENANT_DNS_RUNBOOK_ID,
    { ...parameters, execute: true },
    harness,
    async () => [],
  );
  expect(result.status).toBe('FAILED');
  expect(result.stderrTail).toContain('"rollbackAttempted":false');
  expect(harness.deletes).toBe(0);
});
