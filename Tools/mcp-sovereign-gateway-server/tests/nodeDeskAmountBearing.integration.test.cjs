const { test } = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const os = require('node:os');
const path = require('node:path');

const { callerContext } = require('../dist/nodeDeskPassport.js');
const { deskFixture } = require('./deskPassportFixture.cjs');
const root = path.resolve(__dirname, '..');
process.env.KORENET_NATIVE_POLICY = fs.readFileSync(path.resolve(root, '../../config/native-settlement/native-routing.json'), 'utf8');
const storeDir = fs.mkdtempSync(path.join(os.tmpdir(), 'nodedesk-amount-bearing-'));
process.env.NODE_DESK_CROSSING_STORE_DIR = storeDir;
process.env.NODE_DESK_USETTL_DIR = path.join(root, 'config', 'usettl');
process.env.NODE_DESK_REGISTRY_DIR = path.join(root, 'config', 'usettl', 'pairing-manifests');

const {
  loadUsettlRegistry,
  nodeDeskCrossingCreate,
  nodeDeskCrossingEvidence,
  nodeDeskCrossingMatch,
  nodeDeskCrossingSettle,
  nodeDeskLedgerSync,
  nodeDeskReservationCreate,
  nodeDeskSettlementRegister,
} = require('../dist/index.js');

function parsed(toolResult) {
  return JSON.parse(toolResult.content[0].text).result;
}

test('amount-bearing crossing workflow enforces gates, schema, idempotency, redaction and truth labels', async t => {
  t.after(() => fs.rmSync(storeDir, { recursive: true, force: true }));
  const reference = 'NDX-INTEGRATION-CAPITEC-001';
  const reservationReference = 'RSV-INTEGRATION-CAPITEC-001';
  const registrationReference = 'USR-INTEGRATION-CAPITEC-001';
  const amount = '7777777.77';
  const currency = 'ZAR';
  const legs = [
    { legId: 'LEG-1', type: 'DEBIT', bankNodeId: 'capitec', accountId: 'SOV-CABLZAJJ-1560706447', amount, currency, channel: 'NODE_DESK' },
    { legId: 'LEG-2', type: 'CREDIT', bankNodeId: 'capitec', accountId: 'BEN-KORE-COLLECTIVE-20251222-001', amount, currency, channel: 'INTRA_BANK_BOOK_TRANSFER' },
  ];
  const createArgs = {
    fromBank: 'capitec', toBank: 'capitec', reference, purpose: 'integration test', amount, currency,
    treasuryAccount: 'SOV-CABLZAJJ-1560706447', beneficiaryName: 'Kore Collective Pty Ltd',
    beneficiaryAccount: '1053597150', beneficiaryBank: 'Capitec Bank Limited', beneficiaryBic: 'CABLZAJJ',
    settlementMode: 'unified', reservationReference, legs,
  };

  const registry = loadUsettlRegistry();
  assert.equal(registry.members.has('capitec'), true);
  assert.equal(registry.members.get('capitec').pairingManifestPresent, true);
  assert.equal(registry.members.get('capitec').pairingId, 'BAP-CABLZAJJ-KORE-ZA-001');
  assert.equal(registry.members.get('capitec').pairingManifestPairingId, 'BAP-CABLZAJJ-KORE-TREASURY-ZA-001');
  assert.equal(registry.members.get('capitec').pairingManifestEvidenceClass, 'LOCAL_PAIRING_MANIFEST_UNVERIFIED');
  assert.equal(registry.members.has('ubs'), false);
  assert.equal(registry.members.has('deutsche'), false);
  assert.ok(registry.pairingManifests.candidateOnly > 0);

  const unconfirmed = parsed(await nodeDeskCrossingCreate('corr-gate', createArgs));
  assert.equal(unconfirmed.status, 'AWAITING_CONFIRMATION');
  assert.equal(unconfirmed.requiredPhrase, `CONFIRM NODE DESK CROSSING: ${reference}`);
  assert.equal(fs.existsSync(path.join(storeDir, 'audit', 'node-desk-audit.jsonl')), false);

  await assert.rejects(
    () => nodeDeskCrossingCreate('corr-invalid', { ...createArgs, amount: '0.00', confirm: `CONFIRM NODE DESK CROSSING: ${reference}` }),
    /greater than zero/
  );

  const fixture = deskFixture(storeDir, reference, legs);
  const attempt = () => nodeDeskCrossingCreate('corr-no-authority', {
    ...createArgs, confirm: `CONFIRM NODE DESK CROSSING: ${reference}`,
  });
  await assert.rejects(attempt, /DELEGATED_WRITE_REQUIRED/);
  return callerContext.run(fixture.caller, async () => {
    fixture.write({}, { revoked: [fixture.claims.jti] });
    await assert.rejects(attempt, /NO_UNIQUE_ACTIVE_MANDATE/);
    fixture.write();
    const confirmed = parsed(await nodeDeskCrossingCreate('corr-create', {
      ...createArgs,
      confirm: `CONFIRM NODE DESK CROSSING: ${reference}`,
    }));
    assert.equal(confirmed.created, true);
    assert.equal(confirmed.crossing.financial, true);
    assert.equal(confirmed.crossing.status, 'OPEN');
    assert.equal(confirmed.crossing.treasuryAccount.includes('1560706447'), false);
    assert.equal(confirmed.crossing.beneficiaryAccount, '******7150');
    assert.equal(confirmed.crossing.bankPostingStatus, 'NOT_SUBMITTED');

    const duplicate = parsed(await nodeDeskCrossingCreate('corr-duplicate', {
      ...createArgs,
      confirm: `CONFIRM NODE DESK CROSSING: ${reference}`,
    }));
    assert.equal(duplicate.created, false);

    const reservation = parsed(await nodeDeskReservationCreate('corr-reservation', {
      reference: reservationReference,
      crossingReference: reference,
      bankNodeId: 'capitec',
      accountId: 'SOV-CABLZAJJ-1560706447',
      amount,
      currency,
      confirm: `CONFIRM USETTL RESERVATION: ${reservationReference}`,
    }));
    assert.equal(reservation.created, true);
    assert.equal(reservation.reservation.status, 'RESERVED_LOCAL_ONLY');
    assert.equal(reservation.reservation.bankHoldStatus, 'NOT_SUBMITTED');

    const matched = parsed(await nodeDeskCrossingMatch('corr-match', {
      reference,
      confirm: `CONFIRM NODE DESK MATCH: ${reference}`,
    }));
    assert.equal(matched.crossing.status, 'MATCHED');

    const registration = parsed(await nodeDeskSettlementRegister('corr-register', {
      crossingReference: reference,
      registrationReference,
      confirm: `CONFIRM USETTL REGISTRATION: ${registrationReference}`,
    }));
    assert.equal(registration.created, true);
    assert.equal(registration.registration.status, 'REGISTERED_LOCAL_ONLY');
    assert.equal(registration.registration.deliveryStatus, 'NOT_DELIVERED');

    fixture.write({}, { revoked: [fixture.claims.passportId] });
    await assert.rejects(() => nodeDeskCrossingSettle('corr-revoked', {
      reference, confirm: `CONFIRM NODE DESK SETTLE: ${reference}`,
    }), /NO_UNIQUE_ACTIVE_MANDATE/);
    assert.equal(parsed(await nodeDeskLedgerSync('corr-empty', { crossingReference: reference })).count, 0);
    fixture.write();
    const settled = parsed(await nodeDeskCrossingSettle('corr-settle', {
      reference,
      confirm: `CONFIRM NODE DESK SETTLE: ${reference}`,
    }));
    assert.equal(settled.settled, true);
    assert.equal(settled.crossing.status, 'SETTLED_LOCAL');
    assert.equal(settled.ledgerEntries.length, 2);
    assert.equal(settled.crossing.bankPostingStatus, 'NOT_SUBMITTED');
    assert.equal(settled.crossing.beneficiaryCreditEvidence, 'NOT_PRESENT');

    const settledAgain = parsed(await nodeDeskCrossingSettle('corr-settle-again', {
      reference,
      confirm: `CONFIRM NODE DESK SETTLE: ${reference}`,
    }));
    assert.equal(settledAgain.settled, false);

    const sync = parsed(await nodeDeskLedgerSync('corr-sync', { crossingReference: reference }));
    assert.equal(sync.count, 2);
    assert.equal(sync.totals[0].debit, amount);
    assert.equal(sync.totals[0].credit, amount);
    assert.equal(sync.truth.evidenceClass, 'MEMBER_LEDGER_LOCAL_ONLY');

    const evidence = parsed(await nodeDeskCrossingEvidence('corr-evidence', reference));
    assert.equal(evidence.truth.bankPostingEvidence, 'NOT_PRESENT');
    assert.equal(evidence.truth.beneficiaryCreditEvidence, 'NOT_PRESENT');
    assert.equal(evidence.truth.documentGenerationPermittedAsBankProof, false);
    assert.equal(evidence.reservations.length, 1);
    assert.equal(evidence.ledgerEntries.length, 2);
    assert.equal(evidence.settlementRegistrations.length, 1);

    const auditPath = path.join(storeDir, 'audit', 'node-desk-audit.jsonl');
    const audit = fs.readFileSync(auditPath, 'utf8').trim().split(/\r?\n/).map(JSON.parse);
    assert.ok(audit.length >= 5);
    assert.deepEqual(audit.map(row => row.sequence), audit.map((_, index) => index));
    assert.equal(audit.some(row => row.eventType === 'nodedesk.crossing_settled_local'), true);
  });
});
