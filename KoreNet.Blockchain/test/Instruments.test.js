const { expect } = require("chai");
const { ethers } = require("hardhat");

describe("Instruments — KoreBond / KoreUBI / KoreCard", function () {
  let admin, alice, bob;
  let currency; // KoreStable

  beforeEach(async () => {
    [admin, alice, bob] = await ethers.getSigners();
    const K = await ethers.getContractFactory("KoreStable");
    currency = await K.deploy(
      "KoreUSD", "kUSD", 18,
      ethers.parseEther("1000000"),
      ethers.parseEther("100000000")
    );
    await currency.waitForDeployment();
  });

  // --------------------------------------------------------------- KoreBond
  describe("KoreBond", () => {
    it("issues series, pays quarterly coupon, redeems principal at maturity", async () => {
      const B = await ethers.getContractFactory("KoreBond");
      const bond = await B.deploy(admin.address, "ipfs://bond-metadata/{id}.json");
      await bond.waitForDeployment();

      const currencyAddr = await currency.getAddress();
      const principal = ethers.parseEther("100"); // 100 kUSD / unit
      const unitsToIssue = 10n;
      const couponBps = 800n; // 8%
      const intervals = 4;
      const tenor = 365 * 24 * 3600;

      const tx = await bond.issueSeries(
        "XS-TEST",
        "KoreNet Issuer",
        currencyAddr,
        alice.address,
        unitsToIssue,
        principal,
        couponBps,
        intervals,
        tenor
      );
      await tx.wait();
      const id = 1;
      expect(await bond.balanceOf(alice.address, id)).to.equal(unitsToIssue);

      // Fund coupon + principal escrows
      const couponPerUnit = (principal * couponBps) / (10_000n * BigInt(intervals));
      const totalCoupon = couponPerUnit * unitsToIssue * BigInt(intervals);
      const totalPrincipal = principal * unitsToIssue;

      await currency.approve(await bond.getAddress(), totalCoupon + totalPrincipal);
      await bond.fundCoupon(id, totalCoupon);
      await bond.fundPrincipal(id, totalPrincipal);

      // Advance to period 1
      await ethers.provider.send("evm_increaseTime", [tenor / intervals + 1]);
      await ethers.provider.send("evm_mine", []);
      const before1 = await currency.balanceOf(alice.address);
      await bond.connect(alice).claimCoupon(id, 1);
      const after1 = await currency.balanceOf(alice.address);
      expect(after1 - before1).to.equal(couponPerUnit * unitsToIssue);

      // Skip to maturity and redeem principal
      await ethers.provider.send("evm_increaseTime", [tenor]);
      await ethers.provider.send("evm_mine", []);
      const beforeP = await currency.balanceOf(alice.address);
      await bond.connect(alice).redeemPrincipal(id);
      const afterP = await currency.balanceOf(alice.address);
      expect(afterP - beforeP).to.equal(totalPrincipal);
      expect(await bond.balanceOf(alice.address, id)).to.equal(0);
    });

    it("coupon double-claim reverts", async () => {
      const B = await ethers.getContractFactory("KoreBond");
      const bond = await B.deploy(admin.address, "ipfs://x");
      await bond.waitForDeployment();
      const currencyAddr = await currency.getAddress();
      const tx = await bond.issueSeries(
        "X", "Issuer", currencyAddr, alice.address, 1n, ethers.parseEther("10"), 500n, 2, 200
      );
      await tx.wait();
      await currency.approve(await bond.getAddress(), ethers.parseEther("2000"));
      await bond.fundCoupon(1, ethers.parseEther("1"));
      await bond.fundPrincipal(1, ethers.parseEther("10"));

      await ethers.provider.send("evm_increaseTime", [150]);
      await ethers.provider.send("evm_mine", []);
      await bond.connect(alice).claimCoupon(1, 1);
      await expect(bond.connect(alice).claimCoupon(1, 1))
        .to.be.revertedWithCustomError(bond, "AlreadyClaimed");
    });

    it("transfer-and-reclaim does not pay the coupon twice for the same units", async () => {
      // Regression test for Devin Review finding: without per-unit tracking, a
      // holder could claim, transfer units to a fresh address, and have that
      // recipient claim the same period again.
      const B = await ethers.getContractFactory("KoreBond");
      const bond = await B.deploy(admin.address, "ipfs://x");
      await bond.waitForDeployment();
      const currencyAddr = await currency.getAddress();
      const principal = ethers.parseEther("10");
      const couponBps = 500n; // 5%
      const intervals = 2;
      const tenor = 200;
      const units = 10n;

      await bond.issueSeries(
        "X-RT", "Issuer", currencyAddr, alice.address, units, principal, couponBps, intervals, tenor
      );
      const id = 1;
      const couponPerUnit = (principal * couponBps) / (10_000n * BigInt(intervals));
      const totalCoupon = couponPerUnit * units * BigInt(intervals);
      const totalPrincipal = principal * units;
      await currency.approve(await bond.getAddress(), totalCoupon + totalPrincipal);
      await bond.fundCoupon(id, totalCoupon);
      await bond.fundPrincipal(id, totalPrincipal);

      // Unlock period 1
      await ethers.provider.send("evm_increaseTime", [tenor / intervals + 1]);
      await ethers.provider.send("evm_mine", []);

      // Alice claims coupon for period 1 (covers all 10 units)
      const aliceBefore = await currency.balanceOf(alice.address);
      await bond.connect(alice).claimCoupon(id, 1);
      const aliceAfter = await currency.balanceOf(alice.address);
      expect(aliceAfter - aliceBefore).to.equal(couponPerUnit * units);

      // Alice transfers all units to Bob. The claimed-unit counter must follow.
      await bond.connect(alice).safeTransferFrom(alice.address, bob.address, id, units, "0x");

      // Bob attempts to claim the same period → must revert (units already paid)
      await expect(bond.connect(bob).claimCoupon(id, 1))
        .to.be.revertedWithCustomError(bond, "AlreadyClaimed");

      // Escrow is only drained once
      const s = await bond.series(id);
      expect(s.couponEscrow).to.equal(totalCoupon - couponPerUnit * units);
    });

    it("principal redemption: prior-redeemer can still redeem newly received units of the same series", async () => {
      // Regression test for Devin Review finding: the old `principalClaimed[id][holder]`
      // boolean permanently locked out any holder who had fully redeemed once — if
      // they later received new units of the *same* series via secondary-market
      // transfer, they could never redeem them, and the principal sat stuck in escrow.
      const B = await ethers.getContractFactory("KoreBond");
      const bond = await B.deploy(admin.address, "ipfs://x");
      await bond.waitForDeployment();
      const currencyAddr = await currency.getAddress();
      const principal = ethers.parseEther("10");
      const intervals = 1;
      const tenor = 100;

      // Issue 5 units to alice, then alice sells 2 to bob (pre-maturity).
      await bond.issueSeries("X-P", "Issuer", currencyAddr, alice.address, 5n, principal, 0n, intervals, tenor);
      const id = 1;
      await currency.approve(await bond.getAddress(), principal * 5n);
      await bond.fundPrincipal(id, principal * 5n);

      await bond.connect(alice).safeTransferFrom(alice.address, bob.address, id, 2n, "0x");
      expect(await bond.balanceOf(alice.address, id)).to.equal(3n);
      expect(await bond.balanceOf(bob.address, id)).to.equal(2n);

      // Mature, alice redeems her 3 units (all burned).
      await ethers.provider.send("evm_increaseTime", [tenor + 1]);
      await ethers.provider.send("evm_mine", []);
      await bond.connect(alice).redeemPrincipal(id);
      expect(await bond.balanceOf(alice.address, id)).to.equal(0);

      // Bob now sends his 2 units back to alice post-redemption. Under the old
      // boolean flag, the next redeem would revert with AlreadyClaimed even
      // though these are legitimately transferred, never-redeemed units.
      await bond.connect(bob).safeTransferFrom(bob.address, alice.address, id, 2n, "0x");
      expect(await bond.balanceOf(alice.address, id)).to.equal(2n);

      const aliceBefore = await currency.balanceOf(alice.address);
      await bond.connect(alice).redeemPrincipal(id);
      const aliceAfter = await currency.balanceOf(alice.address);
      expect(aliceAfter - aliceBefore).to.equal(principal * 2n);
      expect(await bond.balanceOf(alice.address, id)).to.equal(0);

      // And a second call with zero balance now reverts AlreadyClaimed
      // (burning-is-the-single-source-of-truth).
      await expect(bond.connect(alice).redeemPrincipal(id))
        .to.be.revertedWithCustomError(bond, "AlreadyClaimed");
    });

    it("post-redemption coupon claims: burning clears stale couponClaimedUnits so new units can be claimed", async () => {
      // Regression test for Devin Review finding: redeemPrincipal burns units
      // via _update(from, 0, ...), and if _update's carry logic skipped burns
      // then couponClaimedUnits[id][p][holder] stayed at the pre-burn value.
      // A holder who later received new (unclaimed) units of the same series
      // from another account would see `claimed >= balance` in claimCoupon and
      // revert AlreadyClaimed — trapping the corresponding coupon escrow.
      const B = await ethers.getContractFactory("KoreBond");
      const bond = await B.deploy(admin.address, "ipfs://x");
      await bond.waitForDeployment();
      const currencyAddr = await currency.getAddress();
      const principal = ethers.parseEther("10");
      const couponBps = 500n; // 5%
      const intervals = 2;
      const tenor = 200;
      const issue = 10n;

      await bond.issueSeries("X-CB", "Issuer", currencyAddr, alice.address, issue, principal, couponBps, intervals, tenor);
      const id = 1;
      const couponPerUnit = (principal * couponBps) / (10_000n * BigInt(intervals));
      const totalCoupon = couponPerUnit * issue * BigInt(intervals);
      const totalPrincipal = principal * issue;

      await currency.approve(await bond.getAddress(), totalCoupon + totalPrincipal);
      await bond.fundCoupon(id, totalCoupon);
      await bond.fundPrincipal(id, totalPrincipal);

      // Alice transfers 3 units to bob *before* either of them claims anything.
      await bond.connect(alice).safeTransferFrom(alice.address, bob.address, id, 3n, "0x");

      // Period 1 unlocks. Alice claims coupon for her 7 remaining units.
      await ethers.provider.send("evm_increaseTime", [tenor / intervals + 1]);
      await ethers.provider.send("evm_mine", []);
      await bond.connect(alice).claimCoupon(id, 1);
      // couponClaimedUnits[id][1][alice] == 7 at this point.

      // Period 2 and maturity.
      await ethers.provider.send("evm_increaseTime", [tenor]);
      await ethers.provider.send("evm_mine", []);

      // Alice claims period 2 for her 7 units, then redeems principal (burns the 7).
      await bond.connect(alice).claimCoupon(id, 2);
      await bond.connect(alice).redeemPrincipal(id);
      expect(await bond.balanceOf(alice.address, id)).to.equal(0);

      // After the burn, alice's couponClaimedUnits MUST be zero for every period
      // — the units no longer exist. Bob (who never claimed) now transfers his
      // 3 unclaimed units to alice.
      await bond.connect(bob).safeTransferFrom(bob.address, alice.address, id, 3n, "0x");
      expect(await bond.balanceOf(alice.address, id)).to.equal(3n);

      // Alice can now claim both periods on these fresh units. Under the bug
      // (stale couponClaimedUnits[id][1][alice] = 7, balance = 3), the very
      // first claim would revert AlreadyClaimed and the escrow would be stuck.
      const before = await currency.balanceOf(alice.address);
      await bond.connect(alice).claimCoupon(id, 1);
      await bond.connect(alice).claimCoupon(id, 2);
      const after = await currency.balanceOf(alice.address);
      expect(after - before).to.equal(couponPerUnit * 3n * 2n);

      // Alice can also redeem principal on the new units.
      const beforeP = await currency.balanceOf(alice.address);
      await bond.connect(alice).redeemPrincipal(id);
      const afterP = await currency.balanceOf(alice.address);
      expect(afterP - beforeP).to.equal(principal * 3n);
      expect(await bond.balanceOf(alice.address, id)).to.equal(0);

      // Total coupon escrow drained exactly: 7 units x 2 periods + 3 units x 2 periods = 20 units worth.
      const s = await bond.series(id);
      expect(s.couponEscrow).to.equal(0n);
      expect(s.principalEscrow).to.equal(0n);
    });
  });

  // --------------------------------------------------------------- KoreUBI
  describe("KoreUBI", () => {
    it("epoch-gated claim, fail-closed if pool empty", async () => {
      const U = await ethers.getContractFactory("KoreUBI");
      const epoch = 7 * 24 * 3600; // weekly
      const ubi = await U.deploy(admin.address, await currency.getAddress(), epoch);
      await ubi.waitForDeployment();

      await ubi.register(alice.address, ethers.parseEther("50"), ethers.ZeroHash);

      // Fund pool with 100 kUSD
      await currency.approve(await ubi.getAddress(), ethers.parseEther("100"));
      await ubi.fund(ethers.parseEther("100"));

      // Advance into next epoch and claim
      await ethers.provider.send("evm_increaseTime", [epoch + 1]);
      await ethers.provider.send("evm_mine", []);
      await ubi.connect(alice).claim();
      expect(await currency.balanceOf(alice.address)).to.equal(ethers.parseEther("50"));

      // Second claim same epoch rejected
      await expect(ubi.connect(alice).claim())
        .to.be.revertedWithCustomError(ubi, "AlreadyClaimed");

      // Next epoch, pool only has 50 left -> claim succeeds then pool empty
      await ethers.provider.send("evm_increaseTime", [epoch + 1]);
      await ethers.provider.send("evm_mine", []);
      await ubi.connect(alice).claim();
      expect(await currency.balanceOf(alice.address)).to.equal(ethers.parseEther("100"));

      await ethers.provider.send("evm_increaseTime", [epoch + 1]);
      await ethers.provider.send("evm_mine", []);
      await expect(ubi.connect(alice).claim())
        .to.be.revertedWithCustomError(ubi, "InsufficientPool");
    });
  });

  // --------------------------------------------------------------- KoreCard
  describe("KoreCard", () => {
    it("load / settle / daily-limit / unload round-trip", async () => {
      const C = await ethers.getContractFactory("KoreCard");
      const card = await C.deploy(admin.address, await currency.getAddress());
      await card.waitForDeployment();

      const cardId = ethers.keccak256(ethers.toUtf8Bytes("card-1"));
      await card.registerCard(cardId, alice.address, ethers.parseEther("100")); // 100/day
      await currency.approve(await card.getAddress(), ethers.parseEther("200"));
      await card.load(cardId, ethers.parseEther("200"));

      const ref = ethers.keccak256(ethers.toUtf8Bytes("txn-1"));
      await card.settle(cardId, bob.address, ethers.parseEther("60"), ref);
      expect(await currency.balanceOf(bob.address)).to.equal(ethers.parseEther("60"));

      await expect(
        card.settle(cardId, bob.address, ethers.parseEther("60"), ref)
      ).to.be.revertedWithCustomError(card, "DailyLimitExceeded");

      // holder can unload remaining balance
      await card.connect(alice).unload(cardId, ethers.parseEther("40"));
      const c2 = await card.cards(cardId);
      expect(c2.balance).to.equal(ethers.parseEther("100"));
    });
  });
});
