import { createHash } from 'node:crypto';
import { parse } from 'yaml';
import { prepareDc10AuthorityCutover } from './dc10AuthorityCutoverRunbook';

const hash = (value: string) => createHash('sha256').update(value).digest('hex');
const tenantId = '11111111-1111-4111-8111-111111111111';
const correlationId = '22222222-2222-4222-8222-222222222222';
const registryYaml = `version: "1.0"
domains:
  - domain: PAYMENT_LIFECYCLE
    currentAuthority: POSTGRESQL:korenetprog
    targetAuthority: SQL:korenet-sql
    migrationRequired: true
  - domain: EVIDENCE_VAULT
    currentAuthority: IN_PROCESS:pcf
    targetAuthority: BLOB_IMMUTABLE
    migrationRequired: true
`;
const proof = {
  tenantId, correlationId, verdict: 'PASS', writeQuiesced: true, settleWindowSeconds: 60,
  inFlightMutations: 0, rollbackVerified: true, backupVerified: true,
  phase2SeveranceEvidenceId: 'test-phase2-evidence',
  domains: [{ domain: 'PAYMENT_LIFECYCLE', driftRows: 0, unresolvedDifferences: 0,
    financialReconciliationPassed: true, writerAuthority: 'SQL:korenet-sql' }],
};
function fixture(evidence: unknown = proof, registry = registryYaml) {
  const reconciliationJson = JSON.stringify(evidence);
  return { registryYaml: registry, expectedRegistrySha256: hash(registry), reconciliationJson,
    dc9ReproofSha256: hash(reconciliationJson), tenantId, correlationId, domains: ['PAYMENT_LIFECYCLE'] };
}

test('prepares only proven domains and preserves specialist workloads', () => {
  const output = prepareDc10AuthorityCutover(fixture());
  const before = parse(registryYaml);
  const after = parse(output.registryYaml);
  expect(after.domains[0]).toMatchObject({ currentAuthority: 'SQL:korenet-sql', migrationRequired: false });
  expect(after.domains[1]).toEqual(before.domains[1]);
  expect(output.changedDomains).toEqual(['PAYMENT_LIFECYCLE']);
  expect(output.authorityCutover).toBe(false);
  expect(output.executionEnabled).toBe(false);
});

test('already declared SQL is a byte-preserving no-op', () => {
  const prepared = prepareDc10AuthorityCutover(fixture());
  const result = prepareDc10AuthorityCutover(fixture(proof, prepared.registryYaml));
  expect(result.status).toBe('ALREADY_DECLARED_SQL');
  expect(result.registryYaml).toBe(prepared.registryYaml);
  expect(result.changedDomains).toEqual([]);
});

test.each([
  { ...proof, writeQuiesced: false }, { ...proof, settleWindowSeconds: 59 },
  { ...proof, inFlightMutations: 1 }, { ...proof, rollbackVerified: false },
  { ...proof, backupVerified: false }, { ...proof, tenantId: correlationId },
  { ...proof, domains: [] }, { ...proof, domains: [proof.domains[0], proof.domains[0]] },
  { ...proof, domains: [{ ...proof.domains[0], driftRows: 1 }] },
])('rejects incomplete or unsafe evidence', evidence => {
  expect(() => prepareDc10AuthorityCutover(fixture(evidence))).toThrow();
});

test('rejects evidence or registry tampering', () => {
  expect(() => prepareDc10AuthorityCutover({ ...fixture(), dc9ReproofSha256: 'a'.repeat(64) })).toThrow('hash');
  expect(() => prepareDc10AuthorityCutover({ ...fixture(), registryYaml: registryYaml + '#changed' })).toThrow('hash');
});

test('rejects specialist scope and unknown source authority', () => {
  expect(() => prepareDc10AuthorityCutover({ ...fixture(), domains: ['EVIDENCE_VAULT'] })).toThrow();
  expect(() => prepareDc10AuthorityCutover(fixture(proof, registryYaml.replace('POSTGRESQL:korenetprog', 'IN_PROCESS:pcf')))).toThrow('source');
});

test('rejects duplicate registry keys and missing requested domains', () => {
  expect(() => prepareDc10AuthorityCutover(fixture(proof, 'domains: []\ndomains: []\n'))).toThrow('YAML');
  expect(() => prepareDc10AuthorityCutover(fixture(proof, 'domains: []\n'))).toThrow('missing');
});
