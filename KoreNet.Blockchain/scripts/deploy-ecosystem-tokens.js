/* eslint-disable no-console */
const { ethers } = require("hardhat");
const fs = require("fs");
const path = require("path");

/**
 * Deploys the full KoreNet ecosystem token + instrument set in parallel and
 * writes the resulting addresses to deployments/ecosystem-<network>.json.
 *
 * Deployed contracts:
 *   Tokens:       AFRI, FUX, HELP, KoreCoin, KoreSilver, KoreSovereignCoin,
 *                 KoreStable (kUSD), PaymentMirrorToken (PMIR)
 *   Controllers:  KorePaymentMirror (wires PMIR as the on-chain mirror asset)
 *   Instruments:  KoreBond, KoreUBI, KoreCard
 *   Governance:   KoreTimelock, KoreDAO
 *
 * Follows the user's parallel-deploy convention for KoreNet blockchain modules.
 */
async function main() {
  const [deployer] = await ethers.getSigners();
  const network = await ethers.provider.getNetwork();

  console.log(`Deploying KoreNet ecosystem tokens on chainId=${network.chainId} as ${deployer.address}`);

  // --- Parallel phase 1: ERC20 tokens ---
  const [afri, fux, help, koreCoin, koreSilver, koreSov] = await Promise.all([
    (async () => {
      const F = await ethers.getContractFactory("AFRIToken");
      const c = await F.deploy(deployer.address);
      await c.waitForDeployment();
      return c;
    })(),
    (async () => {
      const F = await ethers.getContractFactory("FUXToken");
      const c = await F.deploy(deployer.address);
      await c.waitForDeployment();
      return c;
    })(),
    (async () => {
      const F = await ethers.getContractFactory("HELPToken");
      const c = await F.deploy(deployer.address);
      await c.waitForDeployment();
      return c;
    })(),
    (async () => {
      const F = await ethers.getContractFactory("KoreCoin");
      // 100M initial, 1B cap
      const c = await F.deploy(
        deployer.address,
        ethers.parseEther("100000000"),
        ethers.parseEther("1000000000")
      );
      await c.waitForDeployment();
      return c;
    })(),
    (async () => {
      const F = await ethers.getContractFactory("KoreSilver");
      const c = await F.deploy(deployer.address);
      await c.waitForDeployment();
      return c;
    })(),
    (async () => {
      const F = await ethers.getContractFactory("KoreSovereignCoin");
      const c = await F.deploy(deployer.address);
      await c.waitForDeployment();
      return c;
    })(),
  ]);

  const afriAddr     = await afri.getAddress();
  const fuxAddr      = await fux.getAddress();
  const helpAddr     = await help.getAddress();
  const koreCoinAddr = await koreCoin.getAddress();
  const koreAgAddr   = await koreSilver.getAddress();
  const koreSovAddr  = await koreSov.getAddress();

  // --- Phase 2: deploy a settlement stablecoin and instruments in parallel ---
  const settlement = await (async () => {
    const F = await ethers.getContractFactory("KoreStable");
    const c = await F.deploy(
      "KoreUSD", "kUSD", 18,
      ethers.parseEther("1000000"),
      ethers.parseEther("1000000000")
    );
    await c.waitForDeployment();
    return c;
  })();
  const settlementAddr = await settlement.getAddress();

  // --- Phase 2b: PaymentMirror controller + PaymentMirrorToken (PMIR) ---
  // Deploy order: KorePaymentMirror first (needs a controller address for PMIR),
  // then PMIR granting MIRROR_CONTROLLER_ROLE to the deployed controller.
  const PaymentMirrorCtl = await ethers.getContractFactory("KorePaymentMirror");
  const paymentMirrorCtl = await PaymentMirrorCtl.deploy(deployer.address);
  await paymentMirrorCtl.waitForDeployment();
  const paymentMirrorCtlAddr = await paymentMirrorCtl.getAddress();

  const PMIR = await ethers.getContractFactory("PaymentMirrorToken");
  // 10B hard cap; admin = deployer (operator multisig in prod), controller = KorePaymentMirror
  const pmir = await PMIR.deploy(
    deployer.address,
    paymentMirrorCtlAddr,
    ethers.parseEther("10000000000")
  );
  await pmir.waitForDeployment();
  const pmirAddr = await pmir.getAddress();

  const [bond, ubi, card] = await Promise.all([
    (async () => {
      const F = await ethers.getContractFactory("KoreBond");
      const c = await F.deploy(deployer.address, "ipfs://korebond/{id}.json");
      await c.waitForDeployment();
      return c;
    })(),
    (async () => {
      const F = await ethers.getContractFactory("KoreUBI");
      const c = await F.deploy(deployer.address, settlementAddr, 7 * 24 * 3600);
      await c.waitForDeployment();
      return c;
    })(),
    (async () => {
      const F = await ethers.getContractFactory("KoreCard");
      const c = await F.deploy(deployer.address, settlementAddr);
      await c.waitForDeployment();
      return c;
    })(),
  ]);

  // --- Phase 3: governance. KoreCoin is the IVotes token; Timelock + Governor ---
  const minDelay = 2 * 24 * 3600; // 2 days
  const Timelock = await ethers.getContractFactory("KoreTimelock");
  const timelock = await Timelock.deploy(minDelay, [], [], deployer.address);
  await timelock.waitForDeployment();

  const DAO = await ethers.getContractFactory("KoreDAO");
  // 1 day delay, 1 week period, 100k threshold, 4% quorum fraction
  const dao = await DAO.deploy(
    koreCoinAddr,
    await timelock.getAddress(),
    24 * 3600,
    7 * 24 * 3600,
    ethers.parseEther("100000"),
    4
  );
  await dao.waitForDeployment();

  const result = {
    network: { chainId: Number(network.chainId), name: network.name },
    deployer: deployer.address,
    deployedAt: new Date().toISOString(),
    tokens: {
      AFRI:             afriAddr,
      FUX:              fuxAddr,
      HELP:             helpAddr,
      KoreCoin:         koreCoinAddr,
      KoreSilver:       koreAgAddr,
      KoreSovereign:    koreSovAddr,
      KoreStable_kUSD:  settlementAddr,
      PMIR:             pmirAddr,
    },
    controllers: {
      KorePaymentMirror: paymentMirrorCtlAddr,
    },
    instruments: {
      KoreBond:  await bond.getAddress(),
      KoreUBI:   await ubi.getAddress(),
      KoreCard:  await card.getAddress(),
    },
    governance: {
      KoreTimelock: await timelock.getAddress(),
      KoreDAO:      await dao.getAddress(),
    },
  };

  const outDir = path.join(__dirname, "..", "deployments");
  if (!fs.existsSync(outDir)) fs.mkdirSync(outDir, { recursive: true });
  const outFile = path.join(outDir, `ecosystem-${network.name || network.chainId}.json`);
  fs.writeFileSync(outFile, JSON.stringify(result, null, 2));
  console.log(`Wrote ${outFile}`);
  console.log(JSON.stringify(result, null, 2));
}

main().catch((err) => { console.error(err); process.exit(1); });
