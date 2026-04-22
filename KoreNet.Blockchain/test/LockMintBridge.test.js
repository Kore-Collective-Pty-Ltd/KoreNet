const { expect } = require("chai");
const { ethers } = require("hardhat");

/**
 * Full round-trip integration tests for the Kore lock/mint bridge:
 *   EscrowVault (origin chain) ⇄ LockMintBridge (destination chain)
 *
 * These are on-Hardhat integration tests: one Hardhat network plays both
 * sides of the corridor. block.chainid is identical on both sides, so we
 * choose synthetic origin/destination chain ids for the event payload
 * (not block.chainid itself) — this is the real semantic: the contracts
 * only care that origin ≠ self-block.chainid and that signed digests
 * carry the correct domain + bound addresses.
 */

// arbitrary synthetic chain id used for the "origin" side when Hardhat
// is also the destination; any non-zero value not equal to Hardhat's
// block.chainid is fine for the vault-side emits-and-releases path.
const ORIGIN_CHAIN_ID  = 7777n;

async function signDigest(signer, digest) {
  // personal_sign — matches MessageHashUtils.toEthSignedMessageHash in-contract.
  const digestBytes = ethers.getBytes(digest);
  return await signer.signMessage(digestBytes);
}

async function deployFederation(m, n, contractFactory, args) {
  const [admin, relayer, ...rest] = await ethers.getSigners();
  const signers = rest.slice(0, n);

  const c = await contractFactory.deploy(...args);
  await c.waitForDeployment();

  for (const s of signers) {
    await c.connect(admin).addSigner(s.address);
  }

  const RELAYER_ROLE = ethers.id("RELAYER_ROLE");
  await c.connect(admin).grantRole(RELAYER_ROLE, relayer.address);

  return { c, admin, relayer, signers };
}

describe("EscrowVault + LockMintBridge — lock/mint bridge", function () {
  let admin, relayer, vault, bridge, vaultSigners, bridgeSigners, wrapped, erc20;
  let user1, user2, outsider;

  beforeEach(async () => {
    // deployFederation consumes signers[2..4] as federation members, so we
    // reserve signers[5..] for users and an outsider that is guaranteed not
    // to carry SIGNER_ROLE on either contract.
    const all = await ethers.getSigners();
    admin    = all[0];
    relayer  = all[1];
    user1    = all[5];
    user2    = all[6];
    outsider = all[7];

    const EscrowVault = await ethers.getContractFactory("EscrowVault");
    const v = await deployFederation(2, 3, EscrowVault, [admin.address, 2]);
    vault = v.c;
    vaultSigners = v.signers;

    const LockMintBridge = await ethers.getContractFactory("LockMintBridge");
    const b = await deployFederation(2, 3, LockMintBridge, [admin.address, 2]);
    bridge = b.c;
    bridgeSigners = b.signers;

    const WrappedAsset = await ethers.getContractFactory("WrappedAsset");
    wrapped = await WrappedAsset.deploy(
      "Wrapped Kore",
      "wKORE",
      18,
      ORIGIN_CHAIN_ID,
      ethers.ZeroAddress, // native on origin
      admin.address
    );
    await wrapped.waitForDeployment();

    const BRIDGE_ROLE = ethers.id("BRIDGE_ROLE");
    await wrapped.connect(admin).grantRole(BRIDGE_ROLE, await bridge.getAddress());

    await bridge.connect(admin).registerAsset(
      ORIGIN_CHAIN_ID,
      ethers.ZeroAddress,
      await wrapped.getAddress()
    );

    const MockERC20 = await ethers.getContractFactory("MockERC20");
    erc20 = await MockERC20.deploy("USD Coin", "USDC", 6);
    await erc20.waitForDeployment();
  });

  describe("EscrowVault — lock path", () => {
    it("rejects lockNative when native asset not enabled", async () => {
      await expect(
        vault.connect(user1).lockNative(999n, ethers.zeroPadValue(user1.address, 32), {
          value: ethers.parseEther("1"),
        })
      ).to.be.revertedWith("vault: native-disabled");
    });

    it("locks native and emits Locked with monotonic lockId", async () => {
      await vault.connect(admin).setAssetEnabled(ethers.ZeroAddress, true);

      const destRecipient = ethers.zeroPadValue(user2.address, 32);
      const amount = ethers.parseEther("1.5");

      await expect(
        vault.connect(user1).lockNative(999n, destRecipient, { value: amount })
      )
        .to.emit(vault, "Locked")
        .withArgs(1n, ethers.ZeroAddress, user1.address, amount, 999n, destRecipient);

      const rec = await vault.locks(1n);
      expect(rec.asset).to.equal(ethers.ZeroAddress);
      expect(rec.depositor).to.equal(user1.address);
      expect(rec.amount).to.equal(amount);
      expect(rec.destChainId).to.equal(999n);
    });

    it("locks ERC20 and increments lockId across assets", async () => {
      await vault.connect(admin).setAssetEnabled(await erc20.getAddress(), true);
      await erc20.mint(user1.address, 1_000_000n);
      await erc20.connect(user1).approve(await vault.getAddress(), 1_000_000n);

      const destRecipient = ethers.zeroPadValue(user2.address, 32);
      await expect(
        vault.connect(user1).lockERC20(
          await erc20.getAddress(),
          500_000n,
          999n,
          destRecipient
        )
      ).to.emit(vault, "Locked").withArgs(
        1n, await erc20.getAddress(), user1.address, 500_000n, 999n, destRecipient
      );
      expect(await erc20.balanceOf(await vault.getAddress())).to.equal(500_000n);
    });

    it("rejects self-chain as destination", async () => {
      await vault.connect(admin).setAssetEnabled(ethers.ZeroAddress, true);
      const selfChainId = (await ethers.provider.getNetwork()).chainId;
      await expect(
        vault.connect(user1).lockNative(selfChainId, ethers.zeroPadValue(user1.address, 32), {
          value: 1n,
        })
      ).to.be.revertedWith("vault: bad-destChain");
    });

    it("rejects lock when paused", async () => {
      await vault.connect(admin).setAssetEnabled(ethers.ZeroAddress, true);
      await vault.connect(admin).pause();
      await expect(
        vault.connect(user1).lockNative(999n, ethers.zeroPadValue(user1.address, 32), {
          value: 1n,
        })
      ).to.be.revertedWithCustomError(vault, "EnforcedPause");
    });
  });

  describe("EscrowVault — release path", () => {
    beforeEach(async () => {
      await vault.connect(admin).setAssetEnabled(ethers.ZeroAddress, true);
      await vault.connect(user1).lockNative(
        999n, ethers.zeroPadValue(user1.address, 32),
        { value: ethers.parseEther("2") }
      );
    });

    it("releases on quorum of federation signatures", async () => {
      const destChainId = 999n;
      const burnId = 7n;
      const amount = ethers.parseEther("1.5");

      const digest = await vault.releaseDigest(
        destChainId, burnId, ethers.ZeroAddress, user2.address, amount
      );
      const sigs = await Promise.all(
        vaultSigners.slice(0, 2).map((s) => signDigest(s, digest))
      );

      const balBefore = await ethers.provider.getBalance(user2.address);
      await expect(
        vault.connect(relayer).releaseFromBurn(
          destChainId, burnId, ethers.ZeroAddress, user2.address, amount, sigs
        )
      ).to.emit(vault, "Released");
      const balAfter = await ethers.provider.getBalance(user2.address);
      expect(balAfter - balBefore).to.equal(amount);
    });

    it("rejects release replay on same (destChainId, burnId)", async () => {
      const destChainId = 999n;
      const burnId = 7n;
      const amount = ethers.parseEther("1");

      const digest = await vault.releaseDigest(
        destChainId, burnId, ethers.ZeroAddress, user2.address, amount
      );
      const sigs = await Promise.all(
        vaultSigners.slice(0, 2).map((s) => signDigest(s, digest))
      );
      await vault.connect(relayer).releaseFromBurn(
        destChainId, burnId, ethers.ZeroAddress, user2.address, amount, sigs
      );

      // attempt replay with same parameters
      await expect(
        vault.connect(relayer).releaseFromBurn(
          destChainId, burnId, ethers.ZeroAddress, user2.address, amount, sigs
        )
      ).to.be.revertedWith("vault: burn-used");
    });

    it("rejects insufficient quorum", async () => {
      const digest = await vault.releaseDigest(
        999n, 8n, ethers.ZeroAddress, user2.address, 1n
      );
      const sigs = [await signDigest(vaultSigners[0], digest)];
      await expect(
        vault.connect(relayer).releaseFromBurn(
          999n, 8n, ethers.ZeroAddress, user2.address, 1n, sigs
        )
      ).to.be.revertedWith("vault: too few sigs");
    });

    it("rejects duplicate signers", async () => {
      const digest = await vault.releaseDigest(
        999n, 9n, ethers.ZeroAddress, user2.address, 1n
      );
      const sig = await signDigest(vaultSigners[0], digest);
      await expect(
        vault.connect(relayer).releaseFromBurn(
          999n, 9n, ethers.ZeroAddress, user2.address, 1n, [sig, sig]
        )
      ).to.be.revertedWith("vault: dup-signer");
    });

    it("rejects non-signer signature", async () => {
      const digest = await vault.releaseDigest(
        999n, 10n, ethers.ZeroAddress, user2.address, 1n
      );
      const badSig = await signDigest(outsider, digest);
      const goodSig = await signDigest(vaultSigners[0], digest);
      await expect(
        vault.connect(relayer).releaseFromBurn(
          999n, 10n, ethers.ZeroAddress, user2.address, 1n, [goodSig, badSig]
        )
      ).to.be.revertedWith("vault: bad-signer");
    });
  });

  describe("LockMintBridge — mint path", () => {
    it("mints wrapped asset on federation quorum", async () => {
      const originLockId = 42n;
      const amount = ethers.parseEther("3");

      const digest = await bridge.mintDigest(
        ORIGIN_CHAIN_ID,
        originLockId,
        await wrapped.getAddress(),
        user2.address,
        amount
      );
      const sigs = await Promise.all(
        bridgeSigners.slice(0, 2).map((s) => signDigest(s, digest))
      );

      await expect(
        bridge.connect(relayer).mintFromLock(
          ORIGIN_CHAIN_ID,
          originLockId,
          ethers.ZeroAddress,
          user2.address,
          amount,
          sigs
        )
      ).to.emit(bridge, "MintedFromLock");
      expect(await wrapped.balanceOf(user2.address)).to.equal(amount);
    });

    it("rejects double-mint on same origin (chain, lockId)", async () => {
      const originLockId = 43n;
      const amount = ethers.parseEther("1");
      const digest = await bridge.mintDigest(
        ORIGIN_CHAIN_ID, originLockId,
        await wrapped.getAddress(), user2.address, amount
      );
      const sigs = await Promise.all(
        bridgeSigners.slice(0, 2).map((s) => signDigest(s, digest))
      );
      await bridge.connect(relayer).mintFromLock(
        ORIGIN_CHAIN_ID, originLockId, ethers.ZeroAddress,
        user2.address, amount, sigs
      );
      await expect(
        bridge.connect(relayer).mintFromLock(
          ORIGIN_CHAIN_ID, originLockId, ethers.ZeroAddress,
          user2.address, amount, sigs
        )
      ).to.be.revertedWith("lmb: lock-consumed");
    });

    it("rejects mint for unregistered asset", async () => {
      const fakeOriginToken = ethers.getAddress(
        "0x1234567890123456789012345678901234567890"
      );
      await expect(
        bridge.connect(relayer).mintFromLock(
          ORIGIN_CHAIN_ID, 99n, fakeOriginToken, user2.address, 1n, []
        )
      ).to.be.revertedWith("lmb: asset-unregistered");
    });

    it("rejects mint when asset disabled", async () => {
      const key = await bridge.assetKey(ORIGIN_CHAIN_ID, ethers.ZeroAddress);
      await bridge.connect(admin).setAssetEnabled(key, false);
      const digest = await bridge.mintDigest(
        ORIGIN_CHAIN_ID, 50n, await wrapped.getAddress(), user2.address, 1n
      );
      const sigs = await Promise.all(
        bridgeSigners.slice(0, 2).map((s) => signDigest(s, digest))
      );
      await expect(
        bridge.connect(relayer).mintFromLock(
          ORIGIN_CHAIN_ID, 50n, ethers.ZeroAddress, user2.address, 1n, sigs
        )
      ).to.be.revertedWith("lmb: asset-disabled");
    });
  });

  describe("LockMintBridge — burn path", () => {
    async function mintTo(user, amount) {
      const lockId = (await bridge.nextBurnId()) + 1000n;
      const digest = await bridge.mintDigest(
        ORIGIN_CHAIN_ID, lockId, await wrapped.getAddress(), user.address, amount
      );
      const sigs = await Promise.all(
        bridgeSigners.slice(0, 2).map((s) => signDigest(s, digest))
      );
      await bridge.connect(relayer).mintFromLock(
        ORIGIN_CHAIN_ID, lockId, ethers.ZeroAddress, user.address, amount, sigs
      );
    }

    it("burns wrapped asset and emits monotonic BurnForUnlock", async () => {
      const amount = ethers.parseEther("2");
      await mintTo(user1, amount);

      await expect(
        bridge.connect(user1).burnForUnlock(
          await wrapped.getAddress(),
          amount,
          ethers.zeroPadValue(user1.address, 32)
        )
      ).to.emit(bridge, "BurnForUnlock");

      expect(await wrapped.balanceOf(user1.address)).to.equal(0n);
      const rec = await bridge.burns(1n);
      expect(rec.amount).to.equal(amount);
    });

    it("rejects burn when wrapped is unregistered", async () => {
      const WrappedAsset = await ethers.getContractFactory("WrappedAsset");
      const other = await WrappedAsset.deploy(
        "Other", "OTH", 18, ORIGIN_CHAIN_ID,
        ethers.getAddress("0x0000000000000000000000000000000000000001"),
        admin.address
      );
      await expect(
        bridge.connect(user1).burnForUnlock(
          await other.getAddress(), 1n, ethers.zeroPadValue(user1.address, 32)
        )
      ).to.be.revertedWith("lmb: asset-unregistered");
    });
  });
});
