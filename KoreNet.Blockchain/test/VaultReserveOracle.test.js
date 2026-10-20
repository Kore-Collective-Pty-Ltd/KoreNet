const { expect } = require("chai");
const { ethers } = require("hardhat");

const USD6 = (x) => ethers.parseUnits(x.toString(), 6);
const B32 = (s) => ethers.keccak256(ethers.toUtf8Bytes(s));

describe("VaultReserveOracle — on-chain vault value/liquidity oracle", function () {
  let admin, reporter, auditor, lender, custody;
  let m1, oracle;

  const ORACLE_REPORTER_ROLE = B32("ORACLE_REPORTER_ROLE");
  const AUDIT_ROLE = B32("AUDIT_ROLE");

  function makeReport(over = {}) {
    return {
      vaultId: "VAULT-SOVEREIGN-001",
      vaultType: "Sovereign",
      koreChainValueUsd6: USD6(50_000_000),
      ethereumValueUsd6: USD6(10_000_000),
      currencyContentsHash: B32("currency:ZAR=750000000,USD=10000000"),
      coinContentsHash: B32("coin:BTC=120,KORE=900000"),
      kusdM1Liquidity: USD6(25_000_000),
      m1BackingUsd6: USD6(25_000_000),
      totalValueUsd6: USD6(60_000_000),
      custody: custody ? custody.address : ethers.ZeroAddress,
      evidenceHash: B32("evidence-pack-sha256"),
      reportedAt: 0,
      reportNonce: 1,
      ...over,
    };
  }

  beforeEach(async () => {
    [admin, reporter, auditor, lender, custody] = await ethers.getSigners();

    const Mock = await ethers.getContractFactory("MockERC20");
    m1 = await Mock.deploy("KoreStable USD v2", "KUSDv2", 6);
    await m1.mint(custody.address, USD6(25_000_000));

    const Oracle = await ethers.getContractFactory("VaultReserveOracle");
    oracle = await Oracle.deploy(admin.address, await m1.getAddress());
    await oracle.grantReporter(reporter.address);
    await oracle.grantRole(AUDIT_ROLE, auditor.address);
  });

  it("publishes a vault report readable via getVaultReportById", async () => {
    const rep = makeReport();
    await expect(oracle.connect(reporter).reportVault(rep))
      .to.emit(oracle, "VaultReported")
      .withArgs(
        B32(rep.vaultId), rep.vaultId, rep.vaultType,
        rep.koreChainValueUsd6, rep.ethereumValueUsd6,
        rep.kusdM1Liquidity, rep.m1BackingUsd6, rep.totalValueUsd6,
        rep.custody, rep.reportNonce
      );

    const stored = await oracle.getVaultReportById(rep.vaultId);
    expect(stored.vaultType).to.equal("Sovereign");
    expect(stored.totalValueUsd6).to.equal(USD6(60_000_000));
    expect(stored.kusdM1Liquidity).to.equal(USD6(25_000_000));
    expect(stored.reportNonce).to.equal(1);
    expect(await oracle.vaultCount()).to.equal(1);
    expect(await oracle.totalVaults()).to.equal(1);
    expect(await oracle.aggregateVaultValueUsd6()).to.equal(USD6(60_000_000));
    expect(await oracle.aggregateM1BackingUsd6()).to.equal(USD6(25_000_000));
  });

  it("covers all vault types via batch reporting", async () => {
    const types = [
      "Standard", "PayLockX", "Institutional", "Sovereign",
      "Reserve", "Perpetual", "Callable", "Infinity", "Ultra",
      "Exchange", "Mirror", "System",
    ];
    const batch = types.map((t, i) =>
      makeReport({
        vaultId: `VAULT-${t.toUpperCase()}-${i}`,
        vaultType: t,
        totalValueUsd6: USD6(1_000_000),
        koreChainValueUsd6: USD6(1_000_000),
        ethereumValueUsd6: 0,
        kusdM1Liquidity: USD6(500_000),
        m1BackingUsd6: USD6(500_000),
        custody: ethers.ZeroAddress,
        reportNonce: 1,
      })
    );

    await oracle.connect(reporter).reportVaultBatch(batch);
    expect(await oracle.vaultCount()).to.equal(types.length);
    expect(await oracle.aggregateVaultValueUsd6()).to.equal(
      USD6(1_000_000) * BigInt(types.length)
    );
    for (const t of types) {
      const rep = await oracle.getVaultReportById(`VAULT-${t.toUpperCase()}-${types.indexOf(t)}`);
      expect(rep.vaultType).to.equal(t);
      expect(rep.reportNonce).to.equal(1);
    }
  });

  it("rejects stale nonces and accepts monotonic updates", async () => {
    await oracle.connect(reporter).reportVault(makeReport({ reportNonce: 1 }));
    await expect(
      oracle.connect(reporter).reportVault(makeReport({ reportNonce: 1 }))
    ).to.be.revertedWith("VaultOracle: stale nonce");

    await oracle.connect(reporter).reportVault(
      makeReport({ reportNonce: 3, totalValueUsd6: USD6(70_000_000) })
    );
    const stored = await oracle.getVaultReportById("VAULT-SOVEREIGN-001");
    expect(stored.reportNonce).to.equal(3);
    // aggregates reflect replacement, not accumulation
    expect(await oracle.aggregateVaultValueUsd6()).to.equal(USD6(70_000_000));
  });

  it("rejects reports from non-reporters", async () => {
    await expect(
      oracle.connect(lender).reportVault(makeReport())
    ).to.be.reverted;
  });

  it("cross-checks claimed M1 liquidity against on-chain custody balance", async () => {
    await oracle.connect(reporter).reportVault(makeReport());
    const key = B32("VAULT-SOVEREIGN-001");
    expect(await oracle.custodyM1Balance(key)).to.equal(USD6(25_000_000));
  });

  it("issues, verifies and revokes proof of funds for lending", async () => {
    await oracle.connect(reporter).reportVault(makeReport());
    const key = B32("VAULT-SOVEREIGN-001");
    const pofId = B32("POF-LOAN-0001");
    const expires = (await ethers.provider.getBlock("latest")).timestamp + 86400;

    await expect(
      oracle.connect(reporter).issueProofOfFunds(
        pofId, key, USD6(30_000_000), B32("term-loan-facility"), expires
      )
    ).to.emit(oracle, "ProofOfFundsIssued");

    const v = await oracle.verifyProofOfFunds(pofId);
    expect(v.valid).to.equal(true);
    expect(v.amountUsd6).to.equal(USD6(30_000_000));
    expect(v.reportedTotalUsd6).to.equal(USD6(60_000_000));
    expect(v.custody).to.equal(custody.address);

    await oracle.connect(reporter).revokeProofOfFunds(pofId, "loan repaid");
    const v2 = await oracle.verifyProofOfFunds(pofId);
    expect(v2.valid).to.equal(false);
  });

  it("caps proof-of-funds at reported vault value", async () => {
    await oracle.connect(reporter).reportVault(makeReport());
    const pofId = B32("POF-OVER");
    const expires = (await ethers.provider.getBlock("latest")).timestamp + 86400;
    await expect(
      oracle.connect(reporter).issueProofOfFunds(
        pofId, B32("VAULT-SOVEREIGN-001"), USD6(60_000_001), B32("x"), expires
      )
    ).to.be.revertedWith("VaultOracle: amount>reported");
  });

  it("emits a master sovereign global audit snapshot", async () => {
    await oracle.connect(reporter).reportVaultBatch([
      makeReport(),
      makeReport({ vaultId: "VAULT-INST-002", vaultType: "Institutional", reportNonce: 1 }),
    ]);
    const tx = await oracle.connect(auditor).snapshotGlobalAudit();
    const receipt = await tx.wait();
    const block = await ethers.provider.getBlock(receipt.blockNumber);
    await expect(tx)
      .to.emit(oracle, "GlobalAuditSnapshot")
      .withArgs(
        1, 2,
        USD6(120_000_000),
        USD6(100_000_000),
        USD6(20_000_000),
        USD6(50_000_000),
        block.timestamp
      );
    expect(await oracle.globalAuditCount()).to.equal(1);
  });
});
