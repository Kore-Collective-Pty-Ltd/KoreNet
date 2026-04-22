const { expect } = require("chai");
const { ethers } = require("hardhat");

const USD6 = (x) => ethers.parseUnits(x.toString(), 6);

describe("MonetaryLayerV2 — KoreNet New Monetary Layer (NML)", function () {
  let admin, treasury, alice, bob, attestor;
  let reserves, m1, m2, nml;

  const ATTESTOR_ROLE = ethers.keccak256(
    ethers.toUtf8Bytes("ATTESTOR_ROLE")
  );
  const CONTROLLER_ROLE = ethers.keccak256(
    ethers.toUtf8Bytes("CONTROLLER_ROLE")
  );
  const TREASURY_ROLE = ethers.keccak256(
    ethers.toUtf8Bytes("TREASURY_ROLE")
  );
  const SOVEREIGN_HOLDER_ROLE = ethers.keccak256(
    ethers.toUtf8Bytes("SOVEREIGN_HOLDER_ROLE")
  );

  beforeEach(async () => {
    [admin, treasury, alice, bob, attestor] = await ethers.getSigners();

    const Reserves = await ethers.getContractFactory(
      "ReserveAttestationRegistry"
    );
    reserves = await Reserves.deploy(admin.address);
    await reserves.grantAttestor(attestor.address);

    const M1 = await ethers.getContractFactory("KoreStableV2");
    m1 = await M1.deploy(admin.address);

    const M2 = await ethers.getContractFactory("KoreSovereignV2");
    m2 = await M2.deploy(admin.address);

    const NML = await ethers.getContractFactory("MonetaryLayerV2");
    nml = await NML.deploy(
      admin.address,
      await m1.getAddress(),
      await m2.getAddress(),
      await reserves.getAddress(),
      10000 // 100% collateralization
    );

    // Give the NML controller mint/burn rights on both tokens
    await m1.grantRole(CONTROLLER_ROLE, await nml.getAddress());
    await m2.grantRole(CONTROLLER_ROLE, await nml.getAddress());

    // Treasury operator role for NML mint/burn
    await nml.grantRole(TREASURY_ROLE, treasury.address);

    // Alice is a regular holder, Bob is a sovereign holder
    await m2.grantRole(SOVEREIGN_HOLDER_ROLE, bob.address);
  });

  it("starts with zero outstanding supply and zero reserves", async () => {
    expect(await nml.outstandingM1Usd6()).to.equal(0n);
    expect(await nml.outstandingM2Usd6()).to.equal(0n);
    expect(await nml.totalReserveUsd6()).to.equal(0n);
    expect(await nml.freeReserveUsd6()).to.equal(0n);
  });

  it("rejects M1 mint with no reserves", async () => {
    await expect(
      nml
        .connect(treasury)
        .mintM1(alice.address, USD6(100), "no-reserve")
    ).to.be.revertedWith("MonetaryLayerV2: insufficient reserve for M1 mint");
  });

  it("mints M1 once reserve attestation is active", async () => {
    const attId = ethers.id("NCD-TEST-1");
    const expiry = (await ethers.provider.getBlock("latest")).timestamp +
      365 * 24 * 3600;
    await reserves
      .connect(attestor)
      .registerAttestation(
        attId,
        0, // NCD
        USD6(1_000_000),
        expiry,
        ethers.id("evidence:1")
      );

    await nml
      .connect(treasury)
      .mintM1(alice.address, USD6(500_000), "m1:alice");

    expect(await m1.balanceOf(alice.address)).to.equal(USD6(500_000));
    expect(await nml.outstandingM1Usd6()).to.equal(USD6(500_000));
  });

  it("enforces reserve ceiling across M1 + M2", async () => {
    const expiry = (await ethers.provider.getBlock("latest")).timestamp +
      365 * 24 * 3600;
    await reserves
      .connect(attestor)
      .registerAttestation(
        ethers.id("NCD-2"),
        0,
        USD6(1_000_000),
        expiry,
        ethers.id("evidence:2")
      );

    await nml
      .connect(treasury)
      .mintM1(alice.address, USD6(600_000), "m1:alice");

    // At 100% collateralization, only 400k left for M2
    await expect(
      nml.connect(treasury).mintM2(bob.address, USD6(500_000), "m2:bob")
    ).to.be.revertedWith("MonetaryLayerV2: insufficient reserve for M2 mint");

    await nml
      .connect(treasury)
      .mintM2(bob.address, USD6(400_000), "m2:bob");
    expect(await nml.outstandingM2Usd6()).to.equal(USD6(400_000));
  });

  it("burn cycle returns reserve capacity", async () => {
    const expiry = (await ethers.provider.getBlock("latest")).timestamp +
      365 * 24 * 3600;
    await reserves
      .connect(attestor)
      .registerAttestation(
        ethers.id("NCD-3"),
        0,
        USD6(1_000_000),
        expiry,
        ethers.id("evidence:3")
      );

    await nml
      .connect(treasury)
      .mintM1(alice.address, USD6(1_000_000), "full");
    await expect(
      nml.connect(treasury).mintM2(bob.address, USD6(1), "m2-too-much")
    ).to.be.revertedWith("MonetaryLayerV2: insufficient reserve for M2 mint");

    await nml
      .connect(treasury)
      .burnM1(alice.address, USD6(400_000), "burn-400k");

    expect(await nml.outstandingM1Usd6()).to.equal(USD6(600_000));
    // 400k capacity should now be free for M2
    await nml
      .connect(treasury)
      .mintM2(bob.address, USD6(400_000), "m2:bob");
    expect(await nml.outstandingM2Usd6()).to.equal(USD6(400_000));
  });

  it("expiring an attestation tightens M1/M2 mint capacity", async () => {
    const attId = ethers.id("NCD-4");
    const expiry = (await ethers.provider.getBlock("latest")).timestamp + 60;
    await reserves
      .connect(attestor)
      .registerAttestation(
        attId,
        0,
        USD6(1_000_000),
        expiry,
        ethers.id("evidence:4")
      );

    await ethers.provider.send("evm_increaseTime", [3600]);
    await ethers.provider.send("evm_mine");
    await reserves.expireAttestations([attId]);

    await expect(
      nml.connect(treasury).mintM1(alice.address, USD6(1), "expired")
    ).to.be.revertedWith("MonetaryLayerV2: insufficient reserve for M1 mint");
  });

  it("revoke and slash by attestor/slasher only", async () => {
    const expiry = (await ethers.provider.getBlock("latest")).timestamp +
      365 * 24 * 3600;
    const attId = ethers.id("NCD-5");
    await reserves
      .connect(attestor)
      .registerAttestation(
        attId,
        0,
        USD6(100_000),
        expiry,
        ethers.id("evidence:5")
      );

    await expect(
      reserves.connect(alice).revokeAttestation(attId, "not-mine")
    ).to.be.reverted;

    await reserves
      .connect(attestor)
      .revokeAttestation(attId, "test-revoke");

    expect(await reserves.totalActiveValueUsd6()).to.equal(0n);
  });

  it("only CONTROLLER_ROLE can mint/burn KoreStableV2 directly", async () => {
    await expect(
      m1.connect(alice).mint(alice.address, USD6(1), "not-controller")
    ).to.be.reverted;
  });

  it("KoreSovereignV2 rejects mint to non-sovereign holder", async () => {
    const expiry = (await ethers.provider.getBlock("latest")).timestamp +
      365 * 24 * 3600;
    await reserves
      .connect(attestor)
      .registerAttestation(
        ethers.id("NCD-6"),
        0,
        USD6(100_000),
        expiry,
        ethers.id("evidence:6")
      );
    // Alice is not in SOVEREIGN_HOLDER_ROLE
    await expect(
      nml.connect(treasury).mintM2(alice.address, USD6(1), "no-role")
    ).to.be.revertedWith("KSOVv2: recipient not sovereign holder");
  });

  it("pause halts all mint/burn operations", async () => {
    const expiry = (await ethers.provider.getBlock("latest")).timestamp +
      365 * 24 * 3600;
    await reserves
      .connect(attestor)
      .registerAttestation(
        ethers.id("NCD-7"),
        0,
        USD6(1_000_000),
        expiry,
        ethers.id("evidence:7")
      );

    await nml.pause();
    await expect(
      nml.connect(treasury).mintM1(alice.address, USD6(1), "paused")
    ).to.be.reverted;
    await nml.unpause();
    await nml
      .connect(treasury)
      .mintM1(alice.address, USD6(1), "after-unpause");
  });

  it("collateralization > 100% tightens reserve requirement", async () => {
    await nml.setCollateralizationBps(12500); // 125%
    const expiry = (await ethers.provider.getBlock("latest")).timestamp +
      365 * 24 * 3600;
    await reserves
      .connect(attestor)
      .registerAttestation(
        ethers.id("NCD-8"),
        0,
        USD6(1_250_000),
        expiry,
        ethers.id("evidence:8")
      );

    await nml
      .connect(treasury)
      .mintM1(alice.address, USD6(1_000_000), "at-125%");
    await expect(
      nml.connect(treasury).mintM1(alice.address, USD6(1), "overshoot")
    ).to.be.revertedWith("MonetaryLayerV2: insufficient reserve for M1 mint");
  });

  it("controller can burn blacklisted holder balances to recover capacity", async () => {
    // Regression: blacklisting an M1/M2 holder must NOT permanently strand
    // reserve capacity. _update must allow burn (to == 0) even when the
    // `from` address is blacklisted, so the monetary controller can clear
    // the outstanding balance through burnM1/burnM2.
    const expiry = (await ethers.provider.getBlock("latest")).timestamp +
      365 * 24 * 3600;
    await reserves
      .connect(attestor)
      .registerAttestation(
        ethers.id("NCD-BL"),
        0,
        USD6(1_000_000),
        expiry,
        ethers.id("evidence:bl")
      );
    await nml
      .connect(treasury)
      .mintM1(alice.address, USD6(100_000), "pre-blacklist");

    // Blacklist alice — regular transfers and mints must fail afterwards.
    await m1.setBlacklisted(alice.address, true);
    await expect(
      m1.connect(alice).transfer(bob.address, USD6(1))
    ).to.be.revertedWith("KUSDv2: sender blacklisted");
    await expect(
      nml.connect(treasury).mintM1(alice.address, USD6(1), "blocked")
    ).to.be.revertedWith("KUSDv2: recipient blacklisted");

    // Controller-initiated burn must succeed to clear the stranded capacity.
    await nml
      .connect(treasury)
      .burnM1(alice.address, USD6(100_000), "blacklist-clear");
    expect(await m1.balanceOf(alice.address)).to.equal(0n);
    expect(await nml.outstandingM1Usd6()).to.equal(0n);

    // M2 path: mint via sovereign-holder + blacklist + controller-burn.
    await m2.grantRole(SOVEREIGN_HOLDER_ROLE, bob.address);
    await nml
      .connect(treasury)
      .mintM2(bob.address, USD6(100_000), "pre-blacklist-m2");
    await m2.setBlacklisted(bob.address, true);
    await nml
      .connect(treasury)
      .burnM2(bob.address, USD6(100_000), "blacklist-clear-m2");
    expect(await m2.balanceOf(bob.address)).to.equal(0n);
    expect(await nml.outstandingM2Usd6()).to.equal(0n);
  });

  it("burn cannot exceed outstanding", async () => {
    const expiry = (await ethers.provider.getBlock("latest")).timestamp +
      365 * 24 * 3600;
    await reserves
      .connect(attestor)
      .registerAttestation(
        ethers.id("NCD-9"),
        0,
        USD6(1_000_000),
        expiry,
        ethers.id("evidence:9")
      );
    await nml
      .connect(treasury)
      .mintM1(alice.address, USD6(500_000), "half");

    await expect(
      nml.connect(treasury).burnM1(alice.address, USD6(600_000), "too-much")
    ).to.be.revertedWith("MonetaryLayerV2: burn exceeds outstanding M1");
  });
});
