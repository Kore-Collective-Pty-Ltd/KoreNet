const { expect } = require("chai");
const { ethers } = require("hardhat");

describe("PaymentMirrorToken (PMIR)", function () {
  let admin, controller, alice, bob, compliance;
  let pmir;

  const MAX_SUPPLY = ethers.parseEther("10000000000"); // 10B cap

  // Two distinct UETRs (both 32-byte hex)
  const UETR_A = "0x" + "a1".repeat(32);
  const UETR_B = "0x" + "b2".repeat(32);

  beforeEach(async () => {
    [admin, controller, alice, bob, compliance] = await ethers.getSigners();
    const F = await ethers.getContractFactory("PaymentMirrorToken");
    pmir = await F.deploy(admin.address, controller.address, MAX_SUPPLY);
    await pmir.waitForDeployment();
  });

  describe("metadata + roles", () => {
    it("has correct name, symbol, decimals", async () => {
      expect(await pmir.name()).to.equal("PaymentMirror");
      expect(await pmir.symbol()).to.equal("PMIR");
      expect(await pmir.decimals()).to.equal(18);
      expect(await pmir.MAX_SUPPLY()).to.equal(MAX_SUPPLY);
      expect(await pmir.totalSupply()).to.equal(0n);
    });

    it("grants admin / pauser / compliance to admin and controller role to controller", async () => {
      const DEFAULT_ADMIN_ROLE = await pmir.DEFAULT_ADMIN_ROLE();
      const PAUSER_ROLE = await pmir.PAUSER_ROLE();
      const COMPLIANCE_ROLE = await pmir.COMPLIANCE_ROLE();
      const MIRROR_CONTROLLER_ROLE = await pmir.MIRROR_CONTROLLER_ROLE();

      expect(await pmir.hasRole(DEFAULT_ADMIN_ROLE, admin.address)).to.equal(true);
      expect(await pmir.hasRole(PAUSER_ROLE, admin.address)).to.equal(true);
      expect(await pmir.hasRole(COMPLIANCE_ROLE, admin.address)).to.equal(true);
      expect(await pmir.hasRole(MIRROR_CONTROLLER_ROLE, controller.address)).to.equal(true);
      expect(await pmir.hasRole(MIRROR_CONTROLLER_ROLE, admin.address)).to.equal(false);
    });

    it("rejects zero addresses on deploy", async () => {
      const F = await ethers.getContractFactory("PaymentMirrorToken");
      await expect(F.deploy(ethers.ZeroAddress, controller.address, MAX_SUPPLY))
        .to.be.revertedWithCustomError(pmir, "ZeroAddress");
      await expect(F.deploy(admin.address, ethers.ZeroAddress, MAX_SUPPLY))
        .to.be.revertedWithCustomError(pmir, "ZeroAddress");
    });
  });

  describe("mint — controller-only, UETR-tagged", () => {
    it("only controller can mint", async () => {
      await expect(
        pmir.connect(alice).mint(alice.address, ethers.parseEther("100"), UETR_A)
      ).to.be.reverted;
    });

    it("mints, tracks per-UETR accounting, and emits MirrorMint", async () => {
      const amt = ethers.parseEther("1000");
      await expect(pmir.connect(controller).mint(alice.address, amt, UETR_A))
        .to.emit(pmir, "MirrorMint")
        .withArgs(UETR_A, alice.address, amt, UETR_A);

      expect(await pmir.balanceOf(alice.address)).to.equal(amt);
      expect(await pmir.totalSupply()).to.equal(amt);
      const [minted, burned, outstanding] = await pmir.uetrAccounting(UETR_A);
      expect(minted).to.equal(amt);
      expect(burned).to.equal(0n);
      expect(outstanding).to.equal(amt);
    });

    it("accepts a 'uetr:0x…:notes' prefixed reason", async () => {
      const amt = ethers.parseEther("500");
      const reason = `uetr:${UETR_A}:tranche-1:standard-bank->capitec`;
      await pmir.connect(controller).mint(bob.address, amt, reason);
      const [minted] = await pmir.uetrAccounting(UETR_A);
      expect(minted).to.equal(amt);
    });

    it("accepts KorePaymentMirror's 'TAG:0x…' reason format", async () => {
      const amt = ethers.parseEther("750");
      // This is the exact format produced by KorePaymentMirror._reasonFor()
      const reason = `MIRROR_MINT:${UETR_A}`;
      await pmir.connect(controller).mint(alice.address, amt, reason);
      const [minted] = await pmir.uetrAccounting(UETR_A);
      expect(minted).to.equal(amt);
    });

    it("rejects malformed reason (no UETR)", async () => {
      await expect(
        pmir.connect(controller).mint(alice.address, ethers.parseEther("1"), "no-uetr-here")
      ).to.be.revertedWithCustomError(pmir, "InvalidUetr");
    });

    it("rejects mint to zero / zero amount", async () => {
      await expect(
        pmir.connect(controller).mint(ethers.ZeroAddress, ethers.parseEther("1"), UETR_A)
      ).to.be.revertedWithCustomError(pmir, "ZeroAddress");
      await expect(
        pmir.connect(controller).mint(alice.address, 0, UETR_A)
      ).to.be.revertedWithCustomError(pmir, "ZeroAmount");
    });

    it("enforces MAX_SUPPLY cap", async () => {
      const F = await ethers.getContractFactory("PaymentMirrorToken");
      const small = await F.deploy(admin.address, controller.address, ethers.parseEther("1000"));
      await small.waitForDeployment();
      await small.connect(controller).mint(alice.address, ethers.parseEther("900"), UETR_A);
      await expect(
        small.connect(controller).mint(alice.address, ethers.parseEther("200"), UETR_A)
      ).to.be.revertedWithCustomError(small, "MaxSupplyExceeded");
    });

    it("rejects mint to blacklisted account", async () => {
      await pmir.connect(admin).setBlacklisted(alice.address, true);
      await expect(
        pmir.connect(controller).mint(alice.address, ethers.parseEther("1"), UETR_A)
      ).to.be.revertedWithCustomError(pmir, "Blacklisted");
    });
  });

  describe("burn — UETR-scoped", () => {
    beforeEach(async () => {
      await pmir.connect(controller).mint(alice.address, ethers.parseEther("1000"), UETR_A);
    });

    it("only controller can burn", async () => {
      await expect(
        pmir.connect(alice).burn(alice.address, ethers.parseEther("10"), UETR_A)
      ).to.be.reverted;
    });

    it("burns within outstanding and updates accounting", async () => {
      await pmir.connect(controller).burn(alice.address, ethers.parseEther("300"), UETR_A);
      const [minted, burned, outstanding] = await pmir.uetrAccounting(UETR_A);
      expect(minted).to.equal(ethers.parseEther("1000"));
      expect(burned).to.equal(ethers.parseEther("300"));
      expect(outstanding).to.equal(ethers.parseEther("700"));
      expect(await pmir.totalSupply()).to.equal(ethers.parseEther("700"));
    });

    it("reverts burn beyond outstanding of the UETR", async () => {
      await expect(
        pmir.connect(controller).burn(alice.address, ethers.parseEther("1001"), UETR_A)
      ).to.be.revertedWithCustomError(pmir, "BurnExceedsOutstanding");
    });

    it("isolates accounting across UETRs", async () => {
      await pmir.connect(controller).mint(bob.address, ethers.parseEther("500"), UETR_B);
      await pmir.connect(controller).burn(alice.address, ethers.parseEther("400"), UETR_A);

      const [, , outA] = await pmir.uetrAccounting(UETR_A);
      const [, , outB] = await pmir.uetrAccounting(UETR_B);
      expect(outA).to.equal(ethers.parseEther("600"));
      expect(outB).to.equal(ethers.parseEther("500"));
    });
  });

  describe("supply invariant", () => {
    it("totalSupply equals sum of live outstanding across all UETRs", async () => {
      await pmir.connect(controller).mint(alice.address, ethers.parseEther("400"), UETR_A);
      await pmir.connect(controller).mint(bob.address,   ethers.parseEther("250"), UETR_B);
      await pmir.connect(controller).burn(alice.address, ethers.parseEther("100"), UETR_A);

      const [, , outA] = await pmir.uetrAccounting(UETR_A);
      const [, , outB] = await pmir.uetrAccounting(UETR_B);
      expect(outA + outB).to.equal(await pmir.totalSupply());
    });
  });

  describe("pause + blacklist", () => {
    it("blocks transfers while paused", async () => {
      await pmir.connect(controller).mint(alice.address, ethers.parseEther("100"), UETR_A);
      await pmir.connect(admin).pause();
      await expect(
        pmir.connect(alice).transfer(bob.address, ethers.parseEther("1"))
      ).to.be.reverted;
      await pmir.connect(admin).unpause();
      await pmir.connect(alice).transfer(bob.address, ethers.parseEther("1"));
      expect(await pmir.balanceOf(bob.address)).to.equal(ethers.parseEther("1"));
    });

    it("blocks transfer from / to blacklisted accounts", async () => {
      await pmir.connect(controller).mint(alice.address, ethers.parseEther("100"), UETR_A);
      await pmir.connect(admin).setBlacklisted(alice.address, true);
      await expect(
        pmir.connect(alice).transfer(bob.address, ethers.parseEther("1"))
      ).to.be.revertedWithCustomError(pmir, "Blacklisted");
      await pmir.connect(admin).setBlacklisted(alice.address, false);
      await pmir.connect(admin).setBlacklisted(bob.address, true);
      await expect(
        pmir.connect(alice).transfer(bob.address, ethers.parseEther("1"))
      ).to.be.revertedWithCustomError(pmir, "Blacklisted");
    });
  });

  describe("integration with KorePaymentMirror", () => {
    // Spot check: PMIR implements the IMintableBurnable(mint/burn with reason)
    // signature that KorePaymentMirror calls, so the controller plug-in works.
    it("has the mint(address,uint256,string) and burn(address,uint256,string) signatures", async () => {
      const fragMint = pmir.interface.getFunction("mint(address,uint256,string)");
      const fragBurnReason = pmir.interface.getFunction("burn(address,uint256,string)");
      expect(fragMint.name).to.equal("mint");
      expect(fragBurnReason.name).to.equal("burn");
    });

    it("does not expose ERC20Burnable.burn(uint256) or burnFrom — all burns go through UETR-tracked path", async () => {
      // Regression: inheriting ERC20Burnable would let any holder burn tokens
      // outside the controller path, desyncing uetrOutstanding from totalSupply.
      const hasBurnUint = pmir.interface.fragments.some(
        f => f.type === "function" && f.name === "burn" && f.inputs.length === 1
      );
      const hasBurnFrom = pmir.interface.fragments.some(
        f => f.type === "function" && f.name === "burnFrom"
      );
      expect(hasBurnUint).to.equal(false);
      expect(hasBurnFrom).to.equal(false);
    });

    it("accepts MIRROR_REDEEM and MIRROR_PROCEEDS reason formats from controller", async () => {
      // Mint via MIRROR_MINT format
      const mintReason = `MIRROR_MINT:${UETR_A}`;
      await pmir.connect(controller).mint(alice.address, ethers.parseEther("1000"), mintReason);

      // Burn via MIRROR_REDEEM format
      const redeemReason = `MIRROR_REDEEM:${UETR_A}`;
      await pmir.connect(controller).burn(alice.address, ethers.parseEther("400"), redeemReason);

      // Burn via MIRROR_PROCEEDS format
      const proceedsReason = `MIRROR_PROCEEDS:${UETR_A}`;
      await pmir.connect(controller).burn(alice.address, ethers.parseEther("200"), proceedsReason);

      const [minted, burned, outstanding] = await pmir.uetrAccounting(UETR_A);
      expect(minted).to.equal(ethers.parseEther("1000"));
      expect(burned).to.equal(ethers.parseEther("600"));
      expect(outstanding).to.equal(ethers.parseEther("400"));
    });
  });
});
