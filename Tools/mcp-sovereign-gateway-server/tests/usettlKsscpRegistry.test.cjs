const { test } = require('node:test');
const assert = require('node:assert/strict');
const { spawnSync } = require('node:child_process');
const fs = require('node:fs');
const os = require('node:os');
const path = require('node:path');

const root = path.resolve(__dirname, '..');

test('time-bounded KSSCP export admits members before pairing posture is matched and stale exports fail closed', t => {
  const tempDir = fs.mkdtempSync(path.join(os.tmpdir(), 'usettl-ksscp-test-'));
  t.after(() => fs.rmSync(tempDir, { recursive: true, force: true }));
  const pairingDir = path.join(tempDir, 'pairing-manifests');
  fs.mkdirSync(pairingDir, { recursive: true });
  const exportPath = path.join(tempDir, 'members.json');
  const bankNodeId = 'ksscp-testbank';
  const bic = 'TSTBZAJJ';
  const now = Date.now();

  fs.writeFileSync(path.join(pairingDir, 'ksscp-testbank.json'), JSON.stringify({
    manifestVersion: '1.0',
    revocationState: 'Active',
    pairingId: 'BAP-TSTBZAJJ-KORE-ZA-001',
    bankNodeId,
    edgeNodeId: 'ksscp-testbank-agent-node',
    bankTenantId: `${bic}-TENANT`,
    koreTenantId: 'KORE-COLLECTIVE-PTY-LTD',
    trustAnchorId: 'TA-BAP-TSTBZAJJ-KORE-ZA-001',
    mandateId: 'MANDATE-TSTBZAJJ-TEST-001',
    delegationId: 'DEL-BAP-TSTBZAJJ-KORE-ZA-001',
    pairingCertificate: 'KSSCP-CERT-BAP-TSTBZAJJ-KORE-ZA-001',
    allowedOperations: ['LEDGER_SYNC'],
    allowedMessageTypes: ['LEDGER'],
    allowedLedgerScopes: ['settlement'],
    allowedSettlementScopes: ['rtn'],
    allowedCommunicationScopes: ['ops'],
    jurisdiction: 'ZA',
    issuedAt: new Date(now - 60_000).toISOString(),
    expiresAt: new Date(now + 60 * 60_000).toISOString(),
  }));
  fs.writeFileSync(exportPath, JSON.stringify({
    schemaVersion: '1.0.0',
    source: 'KSSCP_TRUST_REGISTRY_EXPORT',
    issuedAt: new Date(now - 60_000).toISOString(),
    expiresAt: new Date(now + 60 * 60_000).toISOString(),
    members: [{
      institutionId: bankNodeId,
      bankNodeId,
      pairingId: 'KSSCP-TSTBZAJJ-001',
      bic,
      name: 'KSSCP Test Bank',
      country: 'ZA',
      status: 'ACTIVE',
    }],
  }));

  const script = `
    const fs = require('node:fs');
    const { loadUsettlRegistry } = require(${JSON.stringify(path.join(root, 'dist', 'index.js'))});
    const first = loadUsettlRegistry();
    const member = first.members.get(${JSON.stringify(bankNodeId)});
    fs.writeFileSync(process.env.NODE_DESK_REGISTRY_DIR + '/ksscp-testbank-variant.json', JSON.stringify({
      manifestVersion: '1.0',
      revocationState: 'Active',
      pairingId: 'BAP-TSTBZAJJ-KORE-ZA-002',
      bankNodeId: ${JSON.stringify(bankNodeId)},
      edgeNodeId: 'ksscp-testbank-agent-node',
      bankTenantId: 'TSTBZAJJ-TENANT',
      koreTenantId: 'KORE-COLLECTIVE-PTY-LTD',
      trustAnchorId: 'TA-BAP-TSTBZAJJ-KORE-ZA-002',
      mandateId: 'MANDATE-TSTBZAJJ-TEST-002',
      delegationId: 'DEL-BAP-TSTBZAJJ-KORE-ZA-002',
      pairingCertificate: 'KSSCP-CERT-BAP-TSTBZAJJ-KORE-ZA-002',
      allowedOperations: ['LEDGER_SYNC'],
      allowedMessageTypes: ['LEDGER'],
      allowedLedgerScopes: ['settlement'],
      allowedSettlementScopes: ['rtn'],
      allowedCommunicationScopes: ['ops'],
      jurisdiction: 'ZA',
      issuedAt: new Date(Date.now() - 60_000).toISOString(),
      expiresAt: new Date(Date.now() + 60 * 60_000).toISOString(),
    }));
    const conflictedRegistry = loadUsettlRegistry();
    const conflicted = conflictedRegistry.members.get(${JSON.stringify(bankNodeId)});
    fs.writeFileSync(process.env.NODE_DESK_USETTL_MEMBER_REGISTRY_PATH, JSON.stringify({
      schemaVersion: '1.0.0',
      source: 'KSSCP_TRUST_REGISTRY_EXPORT',
      issuedAt: new Date(Date.now() - 2 * 60 * 60_000).toISOString(),
      expiresAt: new Date(Date.now() - 60 * 60_000).toISOString(),
      members: []
    }));
    let staleError = '';
    try { loadUsettlRegistry(); } catch (error) { staleError = error instanceof Error ? error.message : String(error); }
    console.log(JSON.stringify({ member, conflicted, pairingManifests: first.pairingManifests, conflictedPairingManifests: conflictedRegistry.pairingManifests, staleError }));
  `;
  const result = spawnSync(process.execPath, ['-e', script], {
    encoding: 'utf8',
    env: {
      ...process.env,
      NODE_DESK_USETTL_DIR: path.join(root, 'config', 'usettl'),
      NODE_DESK_REGISTRY_DIR: pairingDir,
      NODE_DESK_USETTL_MEMBER_REGISTRY_PATH: exportPath,
    },
  });
  assert.equal(result.status, 0, result.stderr);
  const output = JSON.parse(result.stdout.trim().split(/\r?\n/).pop());
  assert.equal(output.member.registryEvidence, 'ksscp-member-registry');
  assert.equal(output.member.ksscpMemberRegistry, true);
  assert.equal(output.member.pairingManifestPresent, true);
  assert.equal(output.member.pairingManifestFile, 'ksscp-testbank.json');
  assert.equal(output.member.pairingManifestEvidenceClass, 'LOCAL_PAIRING_MANIFEST_UNVERIFIED');
  assert.equal(output.member.pairingId, 'KSSCP-TSTBZAJJ-001');
  assert.equal(output.member.pairingManifestPairingId, 'BAP-TSTBZAJJ-KORE-ZA-001');
  assert.equal(output.pairingManifests.files, 1);
  assert.equal(output.pairingManifests.matchedManifests, 1);
  assert.equal(output.pairingManifests.matchedMembers, 1);
  assert.equal(output.pairingManifests.candidateOnly, 0);
  assert.equal(output.conflicted.pairingId, 'KSSCP-TSTBZAJJ-001');
  assert.equal(output.conflicted.pairingManifestConflict, true);
  assert.equal(output.conflicted.pairingManifestPairingId, null);
  assert.deepEqual(output.conflicted.pairingManifestPairingIds, ['BAP-TSTBZAJJ-KORE-ZA-001', 'BAP-TSTBZAJJ-KORE-ZA-002']);
  assert.equal(output.conflicted.pairingManifestEvidenceClass, 'CONFLICTED_LOCAL_PAIRING_CANDIDATES_UNVERIFIED');
  assert.equal(output.conflictedPairingManifests.matchedManifests, 2);
  assert.equal(output.conflictedPairingManifests.matchedMembers, 1);
  assert.equal(output.conflictedPairingManifests.conflictedMembers, 1);
  assert.match(output.staleError, /stale, malformed or not a trust-registry export/);
});
