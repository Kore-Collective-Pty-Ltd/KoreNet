const { expect } = require("chai");
const path = require("path");

const {
  computeDerivedFields,
  loadJson,
  preparePackExecution,
} = require("../scripts/lib/dissolution-pack");
const {
  assertDeclaredExecutionScript,
  getDissolutionTargetConfig,
  runDissolutionScript,
  TARGET_ASSET_CONFIG,
} = require("../scripts/lib/dissolution-executor");

describe("Dissolution pack utilities", function () {
  const docsDir = path.resolve(__dirname, "..", "..", "docs", "dissolution_operations");

  function loadPack(fileName) {
    return loadJson(path.join(docsDir, fileName));
  }

  it("derives deterministic KoreStable pack identifiers", async () => {
    const pack = loadPack("dissolution_claim_evidence_pack.example.json");

    expect(computeDerivedFields(pack)).to.deep.equal({
      claimIdHex: pack.derived.claimIdHex,
      evidenceHashHex: pack.derived.evidenceHashHex,
      reserveAttestationIdHex: pack.derived.reserveAttestationIdHex,
      hashMaterialJson:
        '{"attestation":{"attestationBasis":"Treasury reconciliation complete and source artifacts sealed.","attestedAt":"2026-04-25T00:00:00Z","attestor":"lick://korechain/signer/treasury-01","evidenceHashRule":"keccak256(canonical-json({claim,evidence,attestation}))","notes":"Use the same evidenceHash for claim registration and optional reserve top-up when no dedicated reserve evidence hash is supplied.","signatureRefs":["lick-signature://trns/2026-04-25/0001"]},"claim":{"amountUsd6":"125000000","beneficiary":"0x1111111111111111111111111111111111111111","beneficiaryReference":"BW-MAIN-TREASURY","claimRef":"TRNS-2026-04-CHAIN-0001","expiresAt":"2027-04-25T00:00:00Z","jurisdiction":"ZA","kind":"TRNS","reason":"audit-cutover","targetAsset":"KoreStable"},"evidence":{"artifactDigests":[{"algorithm":"sha256","digest":"aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa","label":"ledger-export","mediaType":"text/csv","uri":"file:///audit/trns-ledger-export.csv"},{"algorithm":"sha256","digest":"bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb","label":"signed-attestation-pdf","mediaType":"application/pdf","uri":"file:///audit/attestation.pdf"}],"assetDescriptor":"Audited TRNS ledger claim dissolved into new KoreStable","externalHashes":[{"label":"legacy-ledger-root","value":"sha256:cccccccccccccccccccccccccccccccccccccccccccccccccccccccccccccccc"}],"narrative":"Source claim reconciled to external ledger extracts and signed treasury statement.","sourceRecordRef":"TRNS-LGR-2026-04-25-0001","sourceSystem":"TRNS"}}',
    });
  });

  it("derives deterministic M0 retirement pack identifiers", async () => {
    const pack = loadPack("dissolution_claim_evidence_pack.m0.example.json");
    const derived = computeDerivedFields(pack);

    expect(derived.claimIdHex).to.equal(pack.derived.claimIdHex);
    expect(derived.evidenceHashHex).to.equal(pack.derived.evidenceHashHex);
    expect(derived.reserveAttestationIdHex).to.equal(undefined);

    const prepared = preparePackExecution(pack);
    expect(prepared.claimId).to.equal(pack.derived.claimIdHex);
    expect(prepared.evidenceHash).to.equal(pack.derived.evidenceHashHex);
    expect(prepared.amountUsd6).to.equal(75000000n);
  });

  it("routes each target asset to the correct controller action", async () => {
    expect(getDissolutionTargetConfig("KoreStable")).to.deep.equal(
      TARGET_ASSET_CONFIG.KoreStable
    );
    expect(getDissolutionTargetConfig("M0Retirement")).to.deep.equal(
      TARGET_ASSET_CONFIG.M0Retirement
    );
  });

  it("rejects unsupported target assets before execution", async () => {
    expect(() => getDissolutionTargetConfig("LegacyM1")).to.throw(
      "Unsupported claim.targetAsset=LegacyM1"
    );
  });

  it("rejects packs whose declared script does not match the invoked runner", async () => {
    const pack = loadPack("dissolution_claim_evidence_pack.example.json");
    const packPath = path.join(docsDir, "dissolution_claim_evidence_pack.example.json");

    expect(() =>
      assertDeclaredExecutionScript(
        pack,
        "KoreNet.Blockchain/scripts/dissolve-claim-to-korestable.js"
      )
    ).to.throw(
      "execution.script mismatch: pack declares KoreNet.Blockchain/scripts/dissolve-claim.js, invoked KoreNet.Blockchain/scripts/dissolve-claim-to-korestable.js"
    );

    await expect(
      runDissolutionScript({
        argv: ["--pack", packPath],
        invokedScript: "KoreNet.Blockchain/scripts/dissolve-claim-to-korestable.js",
      })
    ).to.be.rejectedWith(
      "execution.script mismatch: pack declares KoreNet.Blockchain/scripts/dissolve-claim.js, invoked KoreNet.Blockchain/scripts/dissolve-claim-to-korestable.js"
    );
  });
});