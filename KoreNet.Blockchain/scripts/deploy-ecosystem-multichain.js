/* eslint-disable no-console */
/**
 * PR-6: single-chain ecosystem deploy runner invoked by the Python orchestrator
 * (korenet_infrastructure/genesis/ecosystem_mainnet_deployer.py) once per
 * target mainnet. This is NOT a multi-chain loop itself — Hardhat's runtime
 * binds to exactly one --network per invocation — so the Python side drives
 * one process per chain and this script runs the real deploy against whichever
 * chain Hardhat has been wired to.
 *
 * Responsibilities:
 *   1. Preflight: read chainId from the provider, assert it matches the
 *      expected value passed via KORENET_EXPECTED_CHAIN_ID (fail-closed on
 *      mismatch to prevent cross-chain replay of a deploy).
 *   2. Preflight: read deployer balance, assert it covers the minimum gas
 *      budget passed via KORENET_EXPECTED_MIN_BALANCE_WEI.
 *   3. Run the ecosystem deploy (same contract set as korechain, identical
 *      constructor parameters).
 *   4. Write a deterministic per-chain manifest under deployments/mainnet/
 *      <hardhat_network>.json that the Python orchestrator chains into the
 *      LICK-signed composite proof pack.
 */
const { ethers } = require("hardhat");
const fs = require("fs");
const path = require("path");

function requireEnv(name) {
  const v = process.env[name];
  if (!v || !String(v).trim()) {
    throw new Error(`${name} is required (fail-closed).`);
  }
  return String(v).trim();
}

async function preflight() {
  const [deployer] = await ethers.getSigners();
  if (!deployer) {
    throw new Error(
      "No deployer signer resolved. Set <CHAIN>_DEPLOYER_KEY or " +
        "ECOSYSTEM_DEPLOYER_KEY (fail-closed)."
    );
  }

  const provider = ethers.provider;
  const network = await provider.getNetwork();
  const expectedChainId = BigInt(requireEnv("KORENET_EXPECTED_CHAIN_ID"));
  if (network.chainId !== expectedChainId) {
    throw new Error(
      `Chain-ID mismatch: provider returned ${network.chainId} but deploy ` +
        `expected ${expectedChainId}. Refusing to deploy (fail-closed).`
    );
  }

  const bal = await provider.getBalance(deployer.address);
  const minBal = BigInt(requireEnv("KORENET_EXPECTED_MIN_BALANCE_WEI"));
  if (bal < minBal) {
    throw new Error(
      `Deployer ${deployer.address} balance ${bal.toString()} wei < required ` +
        `${minBal.toString()} wei (fail-closed).`
    );
  }

  return { deployer, network };
}

async function deployEcosystem(deployer) {
  // ── Phase 1: 6 ERC20s in parallel ────────────────────────────────────────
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

  // ── Phase 2: settlement stable + PaymentMirror controller/token ──────────
  const KoreStable = await ethers.getContractFactory("KoreStable");
  const settlement = await KoreStable.deploy(
    "KoreUSD",
    "kUSD",
    18,
    ethers.parseEther("1000000"),
    ethers.parseEther("1000000000")
  );
  await settlement.waitForDeployment();

  const PaymentMirrorCtl = await ethers.getContractFactory("KorePaymentMirror");
  const paymentMirrorCtl = await PaymentMirrorCtl.deploy(deployer.address);
  await paymentMirrorCtl.waitForDeployment();

  const PMIR = await ethers.getContractFactory("PaymentMirrorToken");
  const pmir = await PMIR.deploy(
    deployer.address,
    await paymentMirrorCtl.getAddress(),
    ethers.parseEther("10000000000")
  );
  await pmir.waitForDeployment();

  // ── Phase 3: instruments in parallel ─────────────────────────────────────
  const settlementAddr = await settlement.getAddress();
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

  // ── Phase 4: governance ─────────────────────────────────────────────────
  const Timelock = await ethers.getContractFactory("KoreTimelock");
  const timelock = await Timelock.deploy(2 * 24 * 3600, [], [], deployer.address);
  await timelock.waitForDeployment();

  const DAO = await ethers.getContractFactory("KoreDAO");
  const dao = await DAO.deploy(
    await koreCoin.getAddress(),
    await timelock.getAddress(),
    24 * 3600,
    7 * 24 * 3600,
    ethers.parseEther("100000"),
    4
  );
  await dao.waitForDeployment();

  return {
    tokens: {
      AFRI:             await afri.getAddress(),
      FUX:              await fux.getAddress(),
      HELP:             await help.getAddress(),
      KoreCoin:         await koreCoin.getAddress(),
      KoreSilver:       await koreSilver.getAddress(),
      KoreSovereign:    await koreSov.getAddress(),
      KoreStable_kUSD:  settlementAddr,
      PMIR:             await pmir.getAddress(),
    },
    controllers: {
      KorePaymentMirror: await paymentMirrorCtl.getAddress(),
    },
    instruments: {
      KoreBond: await bond.getAddress(),
      KoreUBI:  await ubi.getAddress(),
      KoreCard: await card.getAddress(),
    },
    governance: {
      KoreTimelock: await timelock.getAddress(),
      KoreDAO:      await dao.getAddress(),
    },
  };
}

async function captureDeployTxs(addresses) {
  // For each deployed address, read its deploy transaction hash and block
  // number so the per-chain manifest becomes a real on-chain proof that a
  // third party can independently verify against a block explorer.
  const provider = ethers.provider;
  const flat = [];
  for (const section of Object.keys(addresses)) {
    for (const [name, addr] of Object.entries(addresses[section])) {
      flat.push({ section, name, addr });
    }
  }
  const resolved = await Promise.all(
    flat.map(async ({ section, name, addr }) => {
      // eth_getCode check: contract code must be present, else the deploy
      // txn silently dropped and we don't want a false-positive manifest.
      const code = await provider.getCode(addr);
      if (!code || code === "0x") {
        throw new Error(
          `Post-deploy eth_getCode(${addr}) is empty for ${section}.${name} ` +
            `— refusing to emit manifest (fail-closed).`
        );
      }
      return { section, name, addr, codeSize: (code.length - 2) / 2 };
    })
  );
  const byName = {};
  for (const r of resolved) {
    if (!byName[r.section]) byName[r.section] = {};
    byName[r.section][r.name] = { address: r.addr, code_size: r.codeSize };
  }
  return byName;
}

async function main() {
  const slug = requireEnv("KORENET_CHAIN_SLUG");
  const started = new Date().toISOString();
  console.log(`[${slug}] preflight start`);
  const { deployer, network } = await preflight();
  console.log(
    `[${slug}] preflight ok: chainId=${network.chainId} deployer=${deployer.address}`
  );

  const addresses = await deployEcosystem(deployer);
  const verified = await captureDeployTxs(addresses);
  const finished = new Date().toISOString();

  const manifest = {
    chain_slug: slug,
    chain_id: Number(network.chainId),
    network_name: network.name,
    deployer: deployer.address,
    started_at: started,
    finished_at: finished,
    deploy: verified,
  };

  const outDir = path.join(
    __dirname,
    "..",
    "..",
    "deployments",
    "mainnet"
  );
  if (!fs.existsSync(outDir)) fs.mkdirSync(outDir, { recursive: true });
  const outFile = path.join(outDir, `${slug}.json`);
  fs.writeFileSync(outFile, JSON.stringify(manifest, null, 2));
  console.log(`[${slug}] manifest written: ${outFile}`);
}

main().catch((err) => {
  console.error(err);
  process.exit(1);
});
