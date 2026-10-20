/* eslint-disable no-console */
const { ethers } = require("hardhat");
const fs = require("fs");
const path = require("path");

/**
 * Serial variant of deploy-ecosystem-tokens.js for chains that only accept
 * one pending tx per account at a time (KoreChain mainnet, chain 7777).
 * Deploys the full token + instrument + governance set sequentially.
 */
async function main() {
  const [deployer] = await ethers.getSigners();
  const network = await ethers.provider.getNetwork();
  console.log(`Serial ecosystem deploy on chainId=${network.chainId} as ${deployer.address}`);

  const dep = async (name, ...args) => {
    const F = await ethers.getContractFactory(name);
    const c = await F.deploy(...args);
    await c.waitForDeployment();
    const addr = await c.getAddress();
    console.log(`${name}: ${addr}`);
    return addr;
  };

  const afri   = await dep("AFRIToken", deployer.address);
  const fux    = await dep("FUXToken", deployer.address);
  const help   = await dep("HELPToken", deployer.address);
  const kore   = await dep("KoreCoin", deployer.address,
    ethers.parseEther("100000000"), ethers.parseEther("1000000000"));
  const kag    = await dep("KoreSilver", deployer.address);
  const ksov   = await dep("KoreSovereignCoin", deployer.address);

  const kUSD   = await dep("KoreStable", "KoreUSD", "kUSD", 18,
    ethers.parseEther("1000000"), ethers.parseEther("1000000000"));

  const pmCtl  = await dep("KorePaymentMirror", deployer.address);
  const pmir   = await dep("PaymentMirrorToken", deployer.address, pmCtl,
    ethers.parseEther("10000000000"));

  const bond   = await dep("KoreBond", deployer.address, "ipfs://korebond/{id}.json");
  const ubi    = await dep("KoreUBI", deployer.address, kUSD, 7 * 24 * 3600);
  const card   = await dep("KoreCard", deployer.address, kUSD);

  const tlock  = await dep("KoreTimelock", 2 * 24 * 3600, [], [], deployer.address);
  const dao    = await dep("KoreDAO", kore, tlock, 24 * 3600,
    7 * 24 * 3600, ethers.parseEther("100000"), 4);

  const result = {
    network: { chainId: Number(network.chainId), name: network.name },
    deployer: deployer.address,
    deployedAt: new Date().toISOString(),
    tokens: {
      AFRI: afri, FUX: fux, HELP: help, KoreCoin: kore,
      KoreSilver: kag, KoreSovereign: ksov, KoreStable_kUSD: kUSD, PMIR: pmir,
    },
    controllers: { KorePaymentMirror: pmCtl },
    instruments: { KoreBond: bond, KoreUBI: ubi, KoreCard: card },
    governance: { KoreTimelock: tlock, KoreDAO: dao },
  };

  const outDir = path.join(__dirname, "..", "deployments");
  const outFile = path.join(outDir, `ecosystem-serial-${network.name || network.chainId}.json`);
  fs.writeFileSync(outFile, JSON.stringify(result, null, 2));
  console.log(`Wrote ${outFile}`);
  console.log(JSON.stringify(result, null, 2));
}

main().catch((err) => { console.error(err); process.exit(1); });
