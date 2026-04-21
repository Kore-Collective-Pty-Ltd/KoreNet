const { expect } = require("chai");
const { ethers } = require("hardhat");

describe("Ecosystem Tokens — AFRI / FUX / HELP / KoreCoin / KoreSilver / KoreSovereign", function () {
  let admin, alice, bob, responder;

  beforeEach(async () => {
    [admin, alice, bob, responder] = await ethers.getSigners();
  });

  // --------------------------------------------------------------- AFRI
  describe("AFRIToken", () => {
    let afri;
    beforeEach(async () => {
      const F = await ethers.getContractFactory("AFRIToken");
      afri = await F.deploy(admin.address);
      await afri.waitForDeployment();
    });

    it("mints full 2B supply to admin", async () => {
      expect(await afri.totalSupply()).to.equal(ethers.parseEther("2000000000"));
      expect(await afri.balanceOf(admin.address)).to.equal(ethers.parseEther("2000000000"));
    });

    it("enforces min-stake and lock period", async () => {
      await afri.transfer(alice.address, ethers.parseEther("2000"));
      await expect(
        afri.connect(alice).stake(ethers.parseEther("500"), 30)
      ).to.be.revertedWithCustomError(afri, "InsufficientStake");
      await expect(
        afri.connect(alice).stake(ethers.parseEther("1500"), 13)
      ).to.be.revertedWithCustomError(afri, "InvalidLockPeriod");
    });

    it("stakes, accrues APR from reward pool, and unstakes after lock", async () => {
      await afri.transfer(alice.address, ethers.parseEther("100000"));
      // Fund the reward pool
      await afri.fundRewardPool(ethers.parseEther("1000000"));

      const amount = ethers.parseEther("10000");
      await afri.connect(alice).stake(amount, 365);

      // Fast-forward 365 days
      await ethers.provider.send("evm_increaseTime", [365 * 24 * 3600]);
      await ethers.provider.send("evm_mine", []);

      const before = await afri.balanceOf(alice.address);
      await afri.connect(alice).unstake(0);
      const after = await afri.balanceOf(alice.address);

      // 8% APR on 10_000 over 365d => 800 AFRI; +principal 10_000 => delta ~10_800
      const delta = after - before;
      expect(delta).to.be.closeTo(ethers.parseEther("10800"), ethers.parseEther("1"));
    });

    it("rejects proposals below threshold and accepts ones above", async () => {
      await expect(afri.connect(alice).createProposal("p1")).to.be.revertedWithCustomError(afri, "BelowThreshold");

      await afri.transfer(alice.address, ethers.parseEther("200000"));
      await afri.connect(alice).createProposal("lift threshold");
      expect(await afri.proposalCount()).to.equal(1);
    });

    it("blacklist blocks transfers", async () => {
      await afri.transfer(alice.address, ethers.parseEther("100"));
      await afri.setBlacklisted(alice.address, true);
      await expect(afri.connect(alice).transfer(bob.address, 1))
        .to.be.revertedWithCustomError(afri, "Blacklisted");
    });
  });

  // --------------------------------------------------------------- FUX
  describe("FUXToken", () => {
    let fux;
    beforeEach(async () => {
      const F = await ethers.getContractFactory("FUXToken");
      fux = await F.deploy(admin.address);
      await fux.waitForDeployment();
    });

    it("creates project, receives real donations, disburses", async () => {
      await fux.createProject("School build", "education", ethers.parseEther("1000"), bob.address);
      await fux.transfer(alice.address, ethers.parseEther("2000"));
      await fux.connect(alice).donate(0, ethers.parseEther("600"));
      await fux.connect(alice).donate(0, ethers.parseEther("400"));
      const p = await fux.getProject(0);
      expect(p.fundsRaised).to.equal(ethers.parseEther("1000"));
      expect(p.completed).to.equal(true);
      expect(await fux.balanceOf(await fux.getAddress())).to.equal(ethers.parseEther("1000"));

      await fux.disburse(0, ethers.parseEther("500"));
      expect(await fux.balanceOf(bob.address)).to.equal(ethers.parseEther("500"));
    });

    it("blocks donations to canceled projects", async () => {
      await fux.createProject("P2", "health", ethers.parseEther("10"), bob.address);
      await fux.cancelProject(0);
      await fux.transfer(alice.address, ethers.parseEther("1"));
      await expect(fux.connect(alice).donate(0, 1)).to.be.revertedWithCustomError(fux, "ProjectClosed");
    });

    it("records impact score", async () => {
      await fux.createProject("P3", "infra", ethers.parseEther("10"), bob.address);
      await fux.recordImpact(0, 87);
      const p = await fux.getProject(0);
      expect(p.impactScore).to.equal(87);
    });
  });

  // --------------------------------------------------------------- HELP
  describe("HELPToken", () => {
    let help;
    beforeEach(async () => {
      const F = await ethers.getContractFactory("HELPToken");
      help = await F.deploy(admin.address);
      await help.waitForDeployment();
    });

    it("runs full donate -> disburse -> record flow", async () => {
      await help.createCampaign("KZN", "flood", ethers.parseEther("100"), responder.address);
      await help.transfer(alice.address, ethers.parseEther("200"));
      await help.connect(alice).emergencyDonate(0, ethers.parseEther("100"));

      await help.connect(responder).disburse(0, bob.address, ethers.parseEther("80"));
      expect(await help.balanceOf(bob.address)).to.equal(ethers.parseEther("80"));

      await help.recordBeneficiaries(0, 42);
      const c = await help.getCampaign(0);
      expect(c.beneficiariesHelped).to.equal(42);
    });

    it("non-responder cannot disburse", async () => {
      await help.createCampaign("CPT", "fire", ethers.parseEther("1"), responder.address);
      await expect(help.connect(alice).disburse(0, bob.address, 1))
        .to.be.revertedWithCustomError(help, "NotAssignedResponder");
    });
  });

  // --------------------------------------------------------------- KoreCoin
  describe("KoreCoin", () => {
    it("hard cap enforced on mint", async () => {
      const F = await ethers.getContractFactory("KoreCoin");
      const c = await F.deploy(admin.address, ethers.parseEther("1000"), ethers.parseEther("1500"));
      await c.waitForDeployment();
      await c.mint(alice.address, ethers.parseEther("500"));
      await expect(c.mint(alice.address, ethers.parseEther("1")))
        .to.be.revertedWithCustomError(c, "MaxSupplyExceeded");
    });
  });

  // --------------------------------------------------------------- KoreSilver
  describe("KoreSilver", () => {
    it("mints backed by unique batch and records redemption", async () => {
      const F = await ethers.getContractFactory("KoreSilver");
      const c = await F.deploy(admin.address);
      await c.waitForDeployment();
      const batchA = ethers.keccak256(ethers.toUtf8Bytes("batch-A"));
      await c.mintFromBacking(batchA, alice.address, 100n, "ipfs://bar-list-A");
      expect(await c.balanceOf(alice.address)).to.equal(ethers.parseEther("100"));

      await expect(c.mintFromBacking(batchA, alice.address, 10n, "ipfs://dup"))
        .to.be.revertedWithCustomError(c, "DuplicateBatch");

      const deliveryRef = ethers.keccak256(ethers.toUtf8Bytes("DHL-12345"));
      await c.connect(alice).redeem(50n, deliveryRef);
      expect(await c.balanceOf(alice.address)).to.equal(ethers.parseEther("50"));
      expect(await c.redemptionCount()).to.equal(1);
    });
  });

  // --------------------------------------------------------------- Sovereign
  describe("KoreSovereignCoin", () => {
    it("cap enforced per reserve", async () => {
      const F = await ethers.getContractFactory("KoreSovereignCoin");
      const c = await F.deploy(admin.address);
      await c.waitForDeployment();
      const rid = ethers.keccak256(ethers.toUtf8Bytes("ZAR-SARB"));
      await c.registerReserve(rid, "ZAR SARB", ethers.parseEther("1000"));
      await c.mintFromReserve(rid, alice.address, ethers.parseEther("600"));
      await expect(c.mintFromReserve(rid, alice.address, ethers.parseEther("500")))
        .to.be.revertedWithCustomError(c, "ReserveCapBreached");
    });
  });
});
