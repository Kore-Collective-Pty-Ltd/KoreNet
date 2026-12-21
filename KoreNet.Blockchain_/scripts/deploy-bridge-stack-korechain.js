/* eslint-disable no-console */
const { ethers } = require("hardhat");
const fs = require("fs");
const path = require("path");

/**
 * Deploys a controlled EscrowVault + LockMintBridge stack on korechain-mainnet
 * (chain 7777). The pre-existing bridge contracts (0x6553…2d85 / 0x7122…7c7e)
 * are administered by 0xF20C…ffc4 whose key is not in the estate — this stack
 * replaces them under keys we actually control.
 *
 * Admin:    deployer (KORECHAIN_DEPLOYER_KEY → 0xfe0D…6f90)
 * Signers:  Ed15 (monetary-layer-v2-admin) + treasury hot wallet — threshold 2
 * Relayer:  treasury hot wallet
 * Assets:   KUSDv2 (M1, 0x7AC4…6df9) enabled on the vault
 */
async function main() {
  const [deployer] = await ethers.getSigners();
  const network = await ethers.provider.getNetwork();
  console.log(`Bridge stack deploy on chainId=${network.chainId} as ${deployer.address}`);

  const KUSDV2 = "0x7AC4eD71F628501C596eeC7fC7Cc367bbe2a6df9";
  const ED15 = "0xEd157eFd7Bba38dB1e615409aD0125124D6ee49E";
  const TREASURY = "0x438372206cE93F3D7A7E7eF9Eb1B635D14B43524";
  const THRESHOLD = 2;

  const dep = async (name, ...args) => {
    const F = await ethers.getContractFactory(name);
    const c = await F.deploy(...args);
    await c.waitForDeployment();
    const addr = await c.getAddress();
    console.log(`${name}: ${addr}`);
    return { c, addr };
  };

  const { addr: vaultAddr, c: vault } = await dep("EscrowVault", deployer.address, THRESHOLD);
  const { addr: bridgeAddr, c: bridge } = await dep("LockMintBridge", deployer.address, THRESHOLD);

  for (const s of [ED15, TREASURY]) {
    await (await vault.addSigner(s)).wait();
    await (await bridge.addSigner(s)).wait();
    console.log("signer added:", s);
  }

  const RELAYER = await bridge.RELAYER_ROLE();
  await (await bridge.grantRole(RELAYER, TREASURY)).wait();
  console.log("relayer granted:", TREASURY);

  await (await vault.setAssetEnabled(KUSDV2, true)).wait();
  console.log("vault assetEnabled: KUSDv2");

  const result = {
    network: { chainId: Number(network.chainId), name: network.name },
    deployer: deployer.address,
    deployedAt: new Date().toISOString(),
    admin: deployer.address,
    threshold: THRESHOLD,
    signers: [ED15, TREASURY],
    relayers: [TREASURY],
    contracts: {
      EscrowVault: vaultAddr,
      LockMintBridge: bridgeAddr,
      enabledAsset: KUSDV2,
    },
    note: "Replaces F20C-administered bridge stack (keys absent from estate).",
  };

  const outFile = path.join(__dirname, "..", "deployments", "bridge-stack-korechain-mainnet.json");
  fs.writeFileSync(outFile, JSON.stringify(result, null, 2));
  console.log(`Wrote ${outFile}`);
  console.log(JSON.stringify(result, null, 2));
}

main().catch((err) => { console.error(err); process.exit(1); });
