import { createHash } from 'node:crypto';
import { parseDocument, isMap, isSeq } from 'yaml';
import { z } from 'zod';

export const DC10_AUTHORITY_CUTOVER_RUNBOOK_ID = 'RB-DC10-AUTHORITY-CUTOVER-001';
const digest = (content: string) => createHash('sha256').update(content).digest('hex');
const allowedDomains = z.enum(['PAYMENT_LIFECYCLE', 'SETTLEMENT_STATE', 'LEDGER_ENTRIES', 'RECONCILIATION_STATE']);
const proofSchema = z.object({
  tenantId: z.string().uuid(),
  correlationId: z.string().uuid(),
  verdict: z.literal('PASS'),
  writeQuiesced: z.literal(true),
  settleWindowSeconds: z.number().int().min(60),
  inFlightMutations: z.literal(0),
  rollbackVerified: z.literal(true),
  backupVerified: z.literal(true),
  phase2SeveranceEvidenceId: z.string().min(1),
  domains: z.array(z.object({
    domain: allowedDomains,
    driftRows: z.literal(0),
    unresolvedDifferences: z.literal(0),
    financialReconciliationPassed: z.literal(true),
    writerAuthority: z.literal('SQL:korenet-sql'),
  }).strict()).min(1),
}).strict();

export function prepareDc10AuthorityCutover(input: {
  registryYaml: string;
  expectedRegistrySha256: string;
  reconciliationJson: string;
  dc9ReproofSha256: string;
  tenantId: string;
  correlationId: string;
  domains: string[];
}) {
  z.string().uuid().parse(input.tenantId);
  z.string().uuid().parse(input.correlationId);
  if (digest(input.registryYaml) !== input.expectedRegistrySha256
    || digest(input.reconciliationJson) !== input.dc9ReproofSha256) {
    throw new Error('DC10 registry or reconciliation evidence hash mismatch');
  }
  const requested = z.array(allowedDomains).min(1).parse(input.domains);
  if (new Set(requested).size !== requested.length) throw new Error('DC10 duplicate requested domain');
  const proof = proofSchema.parse(JSON.parse(input.reconciliationJson));
  if (proof.tenantId !== input.tenantId || proof.correlationId !== input.correlationId) {
    throw new Error('DC10 evidence tenant or correlation mismatch');
  }
  const proven = proof.domains.map(item => item.domain);
  if (new Set(proven).size !== proven.length || proven.length !== requested.length
    || requested.some(domain => !proven.includes(domain))) {
    throw new Error('DC10 evidence domain coverage mismatch');
  }
  const document = parseDocument(input.registryYaml, { uniqueKeys: true });
  if (document.errors.length) throw new Error('DC10 authority registry YAML is invalid');
  const domains = document.get('domains', true);
  if (!isSeq(domains)) throw new Error('DC10 registry domains must be a sequence');
  const seen = new Set<string>();
  const changedDomains: string[] = [];
  for (const node of domains.items) {
    if (!isMap(node)) throw new Error('DC10 registry domain must be a mapping');
    const domain = z.string().min(1).parse(node.get('domain'));
    if (seen.has(domain)) throw new Error('DC10 duplicate registry domain');
    seen.add(domain);
    if (!requested.some(item => item === domain)) continue;
    if (node.get('targetAuthority') !== 'SQL:korenet-sql') throw new Error('DC10 target authority mismatch');
    const current = node.get('currentAuthority');
    if (current === 'SQL:korenet-sql' && node.get('migrationRequired') === false) continue;
    if (current !== 'POSTGRESQL:korenetprog' || node.get('migrationRequired') !== true) {
      throw new Error('DC10 unexpected source authority or migration state');
    }
    node.set('currentAuthority', 'SQL:korenet-sql');
    node.set('migrationRequired', false);
    changedDomains.push(domain);
  }
  if (requested.some(domain => !seen.has(domain))) throw new Error('DC10 requested domain is missing');
  const registryYaml = changedDomains.length ? document.toString() : input.registryYaml;
  return {
    runbookId: DC10_AUTHORITY_CUTOVER_RUNBOOK_ID,
    correlationId: input.correlationId, tenantId: input.tenantId,
    eventType: 'DC10_AUTHORITY_CUTOVER_PREPARED', timestampUtc: new Date().toISOString(),
    status: changedDomains.length ? 'PREPARED' : 'ALREADY_DECLARED_SQL',
    sourceSha256: input.expectedRegistrySha256, targetSha256: digest(registryYaml),
    changedDomains, registryYaml, authorityCutover: false, executionEnabled: false,
  };
}
