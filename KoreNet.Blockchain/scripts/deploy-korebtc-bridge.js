/* eslint-disable no-console */
const { ethers } = require("hardhat");
const fs = require("fs");
const path = require("path");

function envAddresses(name, fallback) {
  return (process.env[name] || fallback || "")
    .split(",")
    .map((value) => value.trim())
    .filter(Boolean);
}

async function writeResult(network, result) {
  const outDir = path.join(__dirname, "..", "deployments");
  fs.mkdirSync(outDir, { recursive: true });
  const outFile = path.join(outDir, `korebtc-bridge-${network.name || network.chainId}.json`);
  fs.writeFileSync(outFile, `${JSON.stringify(result, null, 2)}\n`);
}

async function main() {
  const [deployer] = await ethers.getSigners();
  const network = await ethers.provider.getNetwork();
  const admin = process.env.ADMIN_ADDRESS || deployer.address;
  const threshold = Number(process.env.KOREBTC_THRESHOLD || "1");
  const signerAddresses = envAddresses("KORECHAIN_FEDERATION_SIGNERS", deployer.address);
  const relayerAddresses = envAddresses("KORECHAIN_RELAYER_ADDRESSES", deployer.address);

  if (threshold < 1 || signerAddresses.length < threshold) {
    throw new Error(`KOREBTC_THRESHOLD=${threshold} exceeds configured signer count ${signerAddresses.length}`);
  }

  const WrappedKoreBTC = await ethers.getContractFactory("WrappedKoreBTC");
  const wrapped = await WrappedKoreBTC.deploy(admin);
  await wrapped.waitForDeployment();

  const KoreBTCBridge = await ethers.getContractFactory("KoreBTCBridge");
  const bridge = await KoreBTCBridge.deploy(await wrapped.getAddress(), admin, threshold);
  await bridge.waitForDeployment();

  const bridgeRole = await wrapped.BRIDGE_ROLE();
  await (await wrapped.grantRole(bridgeRole, await bridge.getAddress())).wait();

  for (const signerAddress of signerAddresses) {
    await (await bridge.addSigner(signerAddress)).wait();
  }

  const relayerRole = await bridge.RELAYER_ROLE();
  for (const relayerAddress of relayerAddresses) {
    await (await bridge.grantRole(relayerRole, relayerAddress)).wait();
  }

  const result = {
    network: { chainId: Number(network.chainId), name: network.name },
    deployer: deployer.address,
    admin,
    threshold,
    configuredSigners: signerAddresses,
    configuredRelayers: relayerAddresses,
    deployedAt: new Date().toISOString(),
    contracts: {
      WrappedKoreBTC: await wrapped.getAddress(),
      KoreBTCBridge: await bridge.getAddress(),
    },
  };

  await writeResult(network, result);
  console.log(JSON.stringify(result, null, 2));
}

main().catch((error) => {
  console.error(error);
  process.exit(1);
});