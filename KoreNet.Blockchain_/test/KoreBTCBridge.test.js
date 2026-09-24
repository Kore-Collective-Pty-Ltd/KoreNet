const { expect } = require("chai");
const { ethers } = require("hardhat");

describe("KoreBTC bridge — WrappedKoreBTC + KoreBTCBridge (federation peg-in/out)", function () {
  let admin, relayer, alice, mallory;
  let signer1, signer2, signer3, signer4;  // federation signers (M-of-N)
  let wKBTC, bridge;

  const THRESHOLD = 3; // 3-of-4

  // Helper: compute the chain id for the local hardhat net
  async function chainId() {
    return (await ethers.provider.getNetwork()).chainId;
  }

  async function signPegIn(federationSigner, btcTxId, btcVout, recipient, sats) {
    const digest = ethers.keccak256(
      ethers.AbiCoder.defaultAbiCoder().encode(
        ["bytes32", "uint256", "address", "bytes32", "uint32", "address", "uint256"],
        [
          ethers.id("KOREBTC_BRIDGE_PEG_IN_V1"),
          await chainId(),
          await bridge.getAddress(),
          btcTxId,
          btcVout,
          recipient,
          sats,
        ],
      ),
    );
    return federationSigner.signMessage(ethers.getBytes(digest));
  }

  async function signPegOut(federationSigner, pegOutId, settlementTxId) {
    const digest = ethers.keccak256(
      ethers.AbiCoder.defaultAbiCoder().encode(
        ["bytes32", "uint256", "address", "uint256", "bytes32"],
        [
          ethers.id("KOREBTC_BRIDGE_PEG_OUT_V1"),
          await chainId(),
          await bridge.getAddress(),
          pegOutId,
          settlementTxId,
        ],
      ),
    );
    return federationSigner.signMessage(ethers.getBytes(digest));
  }

  beforeEach(async () => {
    [admin, relayer, alice, mallory, signer1, signer2, signer3, signer4] =
      await ethers.getSigners();

    const W = await ethers.getContractFactory("WrappedKoreBTC");
    wKBTC = await W.deploy(admin.address);
    await wKBTC.waitForDeployment();

    const B = await ethers.getContractFactory("KoreBTCBridge");
    bridge = await B.deploy(await wKBTC.getAddress(), admin.address, THRESHOLD);
    await bridge.waitForDeployment();

    // Wire bridge as the only minter/burner on wKBTC.
    const BRIDGE_ROLE = await wKBTC.BRIDGE_ROLE();
    await wKBTC.connect(admin).grantRole(BRIDGE_ROLE, await bridge.getAddress());

    // Grant RELAYER_ROLE to the relayer EOA.
    const RELAYER_ROLE = await bridge.RELAYER_ROLE();
    await bridge.connect(admin).grantRole(RELAYER_ROLE, relayer.address);

    // Register the 4 federation signers.
    for (const s of [signer1, signer2, signer3, signer4]) {
      await bridge.connect(admin).addSigner(s.address);
    }
  });

  // ────────────────────────────────────────────────────────────── wKBTC basics
  describe("WrappedKoreBTC", () => {
    it("has BTC-native decimals(8) and zero initial supply", async () => {
      expect(await wKBTC.decimals()).to.equal(8);
      expect(await wKBTC.totalSupply()).to.equal(0n);
    });

    it("rejects bridgeMint from non-bridge caller", async () => {
      await expect(
        wKBTC.connect(mallory).bridgeMint(alice.address, 100n),
      ).to.be.revertedWithCustomError(wKBTC, "AccessControlUnauthorizedAccount");
    });

    it("does NOT expose ERC20Burnable public burn surface", async () => {
      // ERC20Burnable's burn(uint256) is gone: the ABI must not expose it.
      const iface = wKBTC.interface;
      const names = iface.fragments.filter((f) => f.type === "function").map((f) => f.name);
      expect(names).to.not.include("burn");
      expect(names).to.not.include("burnFrom");
    });
  });

  // ────────────────────────────────────────────────────────────────── peg-in
  describe("peg-in", () => {
    const btcTxId = "0x" + "ab".repeat(32);
    const btcVout = 0;
    const sats = 250_000_000n; // 2.5 BTC

    it("mints wKBTC when >=threshold federation sigs attest the deposit", async () => {
      const sigs = await Promise.all([
        signPegIn(signer1, btcTxId, btcVout, alice.address, sats),
        signPegIn(signer2, btcTxId, btcVout, alice.address, sats),
        signPegIn(signer3, btcTxId, btcVout, alice.address, sats),
      ]);

      await expect(
        bridge
          .connect(relayer)
          .submitPegIn(btcTxId, btcVout, alice.address, sats, sigs),
      ).to.emit(bridge, "PegIn");

      expect(await wKBTC.balanceOf(alice.address)).to.equal(sats);
    });

    it("rejects < threshold signatures", async () => {
      const sigs = await Promise.all([
        signPegIn(signer1, btcTxId, btcVout, alice.address, sats),
        signPegIn(signer2, btcTxId, btcVout, alice.address, sats),
      ]);
      await expect(
        bridge
          .connect(relayer)
          .submitPegIn(btcTxId, btcVout, alice.address, sats, sigs),
      ).to.be.revertedWith("bridge: too few sigs");
    });

    it("rejects duplicate signer used twice to meet threshold", async () => {
      const dupSig = await signPegIn(signer1, btcTxId, btcVout, alice.address, sats);
      const s2 = await signPegIn(signer2, btcTxId, btcVout, alice.address, sats);
      await expect(
        bridge
          .connect(relayer)
          .submitPegIn(btcTxId, btcVout, alice.address, sats, [dupSig, dupSig, s2]),
      ).to.be.revertedWith("bridge: dup-signer");
    });

    it("rejects signatures from non-federation signers", async () => {
      const sigs = await Promise.all([
        signPegIn(signer1, btcTxId, btcVout, alice.address, sats),
        signPegIn(signer2, btcTxId, btcVout, alice.address, sats),
        signPegIn(mallory, btcTxId, btcVout, alice.address, sats), // outsider
      ]);
      await expect(
        bridge
          .connect(relayer)
          .submitPegIn(btcTxId, btcVout, alice.address, sats, sigs),
      ).to.be.revertedWith("bridge: bad-signer");
    });

    it("rejects replay of same UTXO (double-mint)", async () => {
      const sigs = await Promise.all([
        signPegIn(signer1, btcTxId, btcVout, alice.address, sats),
        signPegIn(signer2, btcTxId, btcVout, alice.address, sats),
        signPegIn(signer3, btcTxId, btcVout, alice.address, sats),
      ]);
      await bridge
        .connect(relayer)
        .submitPegIn(btcTxId, btcVout, alice.address, sats, sigs);
      await expect(
        bridge
          .connect(relayer)
          .submitPegIn(btcTxId, btcVout, alice.address, sats, sigs),
      ).to.be.revertedWith("bridge: deposit-used");
    });

    it("rejects calls from non-relayer EOA", async () => {
      const sigs = await Promise.all([
        signPegIn(signer1, btcTxId, btcVout, alice.address, sats),
        signPegIn(signer2, btcTxId, btcVout, alice.address, sats),
        signPegIn(signer3, btcTxId, btcVout, alice.address, sats),
      ]);
      await expect(
        bridge
          .connect(mallory)
          .submitPegIn(btcTxId, btcVout, alice.address, sats, sigs),
      ).to.be.revertedWithCustomError(bridge, "AccessControlUnauthorizedAccount");
    });
  });

  // ───────────────────────────────────────────────────────────────── peg-out
  describe("peg-out", () => {
    const btcTxId = "0x" + "11".repeat(32);
    const sats = 1_000_000_000n; // 10 BTC
    const dest = "tb1qxyz...";    // signet bech32

    beforeEach(async () => {
      // Pre-fund alice with wKBTC via a real peg-in.
      const sigs = await Promise.all([
        signPegIn(signer1, btcTxId, 0, alice.address, sats),
        signPegIn(signer2, btcTxId, 0, alice.address, sats),
        signPegIn(signer3, btcTxId, 0, alice.address, sats),
      ]);
      await bridge
        .connect(relayer)
        .submitPegIn(btcTxId, 0, alice.address, sats, sigs);
    });

    it("burns wKBTC on request + emits PegOutRequested + advances id", async () => {
      await expect(bridge.connect(alice).requestPegOut(dest, 300_000_000n))
        .to.emit(bridge, "PegOutRequested")
        .withArgs(1, alice.address, dest, 300_000_000n);

      expect(await wKBTC.balanceOf(alice.address)).to.equal(sats - 300_000_000n);
      expect(await bridge.nextPegOutId()).to.equal(1);

      const req = await bridge.pegOuts(1);
      expect(req.requester).to.equal(alice.address);
      expect(req.satoshis).to.equal(300_000_000n);
      expect(req.settled).to.equal(false);
    });

    it("rejects peg-out request with insufficient balance", async () => {
      await expect(
        bridge.connect(alice).requestPegOut(dest, sats + 1n),
      ).to.be.revertedWith("bridge: insufficient");
    });

    it("settles only when federation quorum attests the native release", async () => {
      await bridge.connect(alice).requestPegOut(dest, 200_000_000n);
      const settlementTxId = "0x" + "cd".repeat(32);

      const sigs = await Promise.all([
        signPegOut(signer1, 1, settlementTxId),
        signPegOut(signer2, 1, settlementTxId),
        signPegOut(signer3, 1, settlementTxId),
      ]);

      await expect(
        bridge.connect(relayer).settlePegOut(1, settlementTxId, sigs),
      )
        .to.emit(bridge, "PegOutSettled")
        .withArgs(1, settlementTxId, relayer.address);

      const req = await bridge.pegOuts(1);
      expect(req.settled).to.equal(true);
      expect(req.settlementBtcTxId).to.equal(settlementTxId);
    });

    it("rejects re-settlement of same peg-out", async () => {
      await bridge.connect(alice).requestPegOut(dest, 200_000_000n);
      const settlementTxId = "0x" + "cd".repeat(32);

      const sigs = await Promise.all([
        signPegOut(signer1, 1, settlementTxId),
        signPegOut(signer2, 1, settlementTxId),
        signPegOut(signer3, 1, settlementTxId),
      ]);
      await bridge.connect(relayer).settlePegOut(1, settlementTxId, sigs);
      // Second settlement for the same pegOutId with any digest must fail.
      const settlementTxId2 = "0x" + "ee".repeat(32);
      const sigs2 = await Promise.all([
        signPegOut(signer1, 1, settlementTxId2),
        signPegOut(signer2, 1, settlementTxId2),
        signPegOut(signer3, 1, settlementTxId2),
      ]);
      await expect(
        bridge.connect(relayer).settlePegOut(1, settlementTxId2, sigs2),
      ).to.be.revertedWith("bridge: already settled");
    });
  });

  // ─────────────────────────────────────────────────────── federation mgmt
  describe("federation admin", () => {
    it("setThreshold must not exceed signerCount", async () => {
      await expect(bridge.connect(admin).setThreshold(5)).to.be.revertedWith(
        "bridge: threshold>signerCount",
      );
      await bridge.connect(admin).setThreshold(4);
      expect(await bridge.threshold()).to.equal(4);
    });

    it("removeSigner preserves threshold invariant", async () => {
      // Start with 4 signers, threshold=3. Try to remove 2 signers.
      await bridge.connect(admin).removeSigner(signer4.address);
      // signerCount=3, threshold=3 — ok.
      await expect(
        bridge.connect(admin).removeSigner(signer3.address),
      ).to.be.revertedWith("bridge: threshold>signerCount");
    });
  });
});
