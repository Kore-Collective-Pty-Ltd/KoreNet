const { expect } = require("chai");
const { ethers } = require("hardhat");

const uetrFrom = (label) => ethers.id("uetr:" + label);
const railRef = (s) => ethers.id(s);
const sig = (s) => ethers.toUtf8Bytes(s);

describe("KorePaymentMirror", function () {
  let mirror, stable, owner, orchestrator, customer, vaultWallet, venuePool;

  beforeEach(async () => {
    [owner, orchestrator, customer, vaultWallet, venuePool] = await ethers.getSigners();

    const initialSupply = 0n;
    const maxSupply = ethers.parseEther("1000000000");
    const Stable = await ethers.getContractFactory("KoreStable");
    stable = await Stable.deploy(
      "KoreStable",
      "KRSTAB",
      18,
      initialSupply,
      maxSupply
    );
    await stable.waitForDeployment();

    const Mirror = await ethers.getContractFactory("KorePaymentMirror");
    mirror = await Mirror.deploy(orchestrator.address);
    await mirror.waitForDeployment();

    await stable
      .connect(owner)
      .setAuthorizedMinter(await mirror.getAddress(), true, ethers.parseEther("1000000000"));
  });

  it("mints mirror tokens for an outgoing payment", async () => {
    const uetr = uetrFrom("abc123");
    const amount = ethers.parseEther("1000");

    await expect(
      mirror
        .connect(orchestrator)
        .mintForPayment(
          uetr,
          customer.address,
          await stable.getAddress(),
          amount,
          railRef("MT103:test"),
          sig("LICK-SIG"),
          vaultWallet.address
        )
    )
      .to.emit(mirror, "TrancheMinted")
      .withArgs(
        uetr,
        customer.address,
        await stable.getAddress(),
        amount,
        railRef("MT103:test"),
        vaultWallet.address
      );

    expect(await stable.balanceOf(vaultWallet.address)).to.equal(amount);

    const t = await mirror.getTranche(uetr);
    expect(t.outstanding).to.equal(amount);
    expect(t.mintedAmount).to.equal(amount);
    expect(t.status).to.equal(1); // Active
  });

  it("rejects duplicate UETR mints (idempotent)", async () => {
    const uetr = uetrFrom("dup");
    const amount = ethers.parseEther("100");

    await mirror
      .connect(orchestrator)
      .mintForPayment(
        uetr,
        customer.address,
        await stable.getAddress(),
        amount,
        railRef("rail"),
        sig("sig"),
        vaultWallet.address
      );

    await expect(
      mirror
        .connect(orchestrator)
        .mintForPayment(
          uetr,
          customer.address,
          await stable.getAddress(),
          amount,
          railRef("rail"),
          sig("sig"),
          vaultWallet.address
        )
    ).to.be.revertedWith("KorePaymentMirror: tranche exists");
  });

  it("records settlement and allows redeem for fiat", async () => {
    const uetr = uetrFrom("settle1");
    const amount = ethers.parseEther("500");

    await mirror
      .connect(orchestrator)
      .mintForPayment(
        uetr,
        customer.address,
        await stable.getAddress(),
        amount,
        railRef("rail"),
        sig("sig"),
        vaultWallet.address
      );

    const now = (await ethers.provider.getBlock("latest")).timestamp + 10;
    await expect(
      mirror.connect(orchestrator).recordSettlement(uetr, now, sig("sig2"))
    )
      .to.emit(mirror, "TrancheSettled")
      .withArgs(uetr, now);

    await stable.connect(vaultWallet).approve(await mirror.getAddress(), amount);

    const half = amount / 2n;
    await expect(
      mirror.connect(orchestrator).redeemForFiat(uetr, half, sig("sig3"))
    )
      .to.emit(mirror, "TrancheRedeemed")
      .withArgs(uetr, half, half);

    expect(await stable.balanceOf(vaultWallet.address)).to.equal(half);

    await mirror.connect(orchestrator).redeemForFiat(uetr, half, sig("sig4"));

    const t = await mirror.getTranche(uetr);
    expect(t.outstanding).to.equal(0n);
    expect(t.fiatRedeemed).to.equal(amount);
    expect(t.status).to.equal(3); // Redeemed
  });

  it("records proceeds captured from venue burn-sell", async () => {
    const uetr = uetrFrom("proceeds1");
    const amount = ethers.parseEther("200");

    await mirror
      .connect(orchestrator)
      .mintForPayment(
        uetr,
        customer.address,
        await stable.getAddress(),
        amount,
        railRef("rail"),
        sig("sig"),
        vaultWallet.address
      );

    await stable
      .connect(owner)
      .setAuthorizedMinter(owner.address, true, ethers.parseEther("1000000000"));
    await stable.connect(owner).mint(venuePool.address, amount, "venue-seed");
    await stable.connect(venuePool).approve(await mirror.getAddress(), amount);

    const usdcAmount = ethers.parseUnits("200", 6);
    await expect(
      mirror
        .connect(orchestrator)
        .recordProceedsCaptured(
          uetr,
          amount,
          venuePool.address,
          ethers.ZeroAddress,
          usdcAmount,
          sig("sig-proceeds")
        )
    )
      .to.emit(mirror, "ProceedsCaptured")
      .withArgs(uetr, amount, ethers.ZeroAddress, usdcAmount);

    const t = await mirror.getTranche(uetr);
    expect(t.outstanding).to.equal(0n);
    expect(t.proceedsCaptured).to.equal(amount);
    expect(t.status).to.equal(3); // Redeemed (fully off-ramped)
  });

  it("closes a fully-redeemed tranche", async () => {
    const uetr = uetrFrom("close1");
    const amount = ethers.parseEther("10");

    await mirror
      .connect(orchestrator)
      .mintForPayment(
        uetr,
        customer.address,
        await stable.getAddress(),
        amount,
        railRef("rail"),
        sig("sig"),
        vaultWallet.address
      );

    await stable.connect(vaultWallet).approve(await mirror.getAddress(), amount);
    await mirror.connect(orchestrator).redeemForFiat(uetr, amount, sig("sig2"));

    await expect(mirror.connect(orchestrator).closeTranche(uetr))
      .to.emit(mirror, "TrancheClosed")
      .withArgs(uetr);

    const t = await mirror.getTranche(uetr);
    expect(t.status).to.equal(4); // Closed
  });

  it("rejects redemption above outstanding", async () => {
    const uetr = uetrFrom("over1");
    const amount = ethers.parseEther("50");

    await mirror
      .connect(orchestrator)
      .mintForPayment(
        uetr,
        customer.address,
        await stable.getAddress(),
        amount,
        railRef("rail"),
        sig("sig"),
        vaultWallet.address
      );

    await expect(
      mirror
        .connect(orchestrator)
        .redeemForFiat(uetr, amount + 1n, sig("sig2"))
    ).to.be.revertedWith("KorePaymentMirror: bad amount");
  });

  it("rejects non-orchestrator callers", async () => {
    const uetr = uetrFrom("auth1");
    await expect(
      mirror
        .connect(customer)
        .mintForPayment(
          uetr,
          customer.address,
          await stable.getAddress(),
          1n,
          railRef("r"),
          sig("s"),
          vaultWallet.address
        )
    ).to.be.revertedWith("KorePaymentMirror: caller is not orchestrator");
  });

  it("pauses and unpauses tranches", async () => {
    const uetr = uetrFrom("pause1");
    const amount = ethers.parseEther("5");

    await mirror
      .connect(orchestrator)
      .mintForPayment(
        uetr,
        customer.address,
        await stable.getAddress(),
        amount,
        railRef("rail"),
        sig("sig"),
        vaultWallet.address
      );

    await expect(
      mirror.connect(orchestrator).pauseTranche(uetr, "sentinel-escalation")
    )
      .to.emit(mirror, "TranchePaused")
      .withArgs(uetr, "sentinel-escalation");

    await expect(
      mirror.connect(orchestrator).redeemForFiat(uetr, 1n, sig("s"))
    ).to.be.revertedWith("KorePaymentMirror: bad status");

    // Non-owner cannot unpause.
    await expect(
      mirror.connect(orchestrator).unpauseTranche(uetr, 1) // Active
    ).to.be.revertedWithCustomError(mirror, "OwnableUnauthorizedAccount");

    // Owner restores to Active and tranche becomes usable again.
    await expect(mirror.connect(owner).unpauseTranche(uetr, 1))
      .to.emit(mirror, "TrancheUnpaused")
      .withArgs(uetr, 1);

    const t = await mirror.getTranche(uetr);
    expect(t.status).to.equal(1); // Active

    await stable.connect(vaultWallet).approve(await mirror.getAddress(), amount);
    await expect(
      mirror.connect(orchestrator).redeemForFiat(uetr, amount, sig("s2"))
    )
      .to.emit(mirror, "TrancheRedeemed")
      .withArgs(uetr, amount, 0n);
  });
});
