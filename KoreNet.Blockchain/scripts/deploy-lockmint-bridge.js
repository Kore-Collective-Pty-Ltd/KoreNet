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
  const outFile = path.join(outDir, `lockmint-bridge-${network.name || network.chainId}.json`);
  fs.writeFileSync(outFile, `${JSON.stringify(result, null, 2)}\n`);
}

async function main() {
  const [deployer] = await ethers.getSigners();
  const network = await ethers.provider.getNetwork();
  const admin = process.env.ADMIN_ADDRESS || deployer.address;
  const threshold = Number(process.env.LOCKMINT_THRESHOLD || "1");
  const signerAddresses = envAddresses("KORECHAIN_FEDERATION_SIGNERS", deployer.address);
  const relayerAddresses = envAddresses("KORECHAIN_RELAYER_ADDRESSES", deployer.address);

  if (threshold < 1 || signerAddresses.length < threshold) {
    throw new Error(`LOCKMINT_THRESHOLD=${threshold} exceeds configured signer count ${signerAddresses.length}`);
  }

  const EscrowVault = await ethers.getContractFactory("EscrowVault");
  const vault = await EscrowVault.deploy(admin, threshold);
  await vault.waitForDeployment();

  const LockMintBridge = await ethers.getContractFactory("LockMintBridge");
  const bridge = await LockMintBridge.deploy(admin, threshold);
  await bridge.waitForDeployment();

  for (const signerAddress of signerAddresses) {
    await (await vault.addSigner(signerAddress)).wait();
    await (await bridge.addSigner(signerAddress)).wait();
  }

  const relayerRole = await bridge.RELAYER_ROLE();
  for (const relayerAddress of relayerAddresses) {
    await (await bridge.grantRole(relayerRole, relayerAddress)).wait();
  }

  await (await vault.setAssetEnabled(ethers.ZeroAddress, true)).wait();

  let wrappedAsset = null;
  const originChainId = process.env.LOCKMINT_ORIGIN_CHAIN_ID;
  const wrappedName = process.env.LOCKMINT_WRAPPED_NAME;
  const wrappedSymbol = process.env.LOCKMINT_WRAPPED_SYMBOL;
  if (originChainId && wrappedName && wrappedSymbol) {
    const decimals = Number(process.env.LOCKMINT_WRAPPED_DECIMALS || "18");
    const originToken = process.env.LOCKMINT_ORIGIN_TOKEN || ethers.ZeroAddress;
    const WrappedAsset = await ethers.getContractFactory("WrappedAsset");
    wrappedAsset = await WrappedAsset.deploy(
      wrappedName,
      wrappedSymbol,
      decimals,
      Number(originChainId),
      originToken,
      admin
    );
    await wrappedAsset.waitForDeployment();

    const bridgeRole = await wrappedAsset.BRIDGE_ROLE();
    await (await wrappedAsset.grantRole(bridgeRole, await bridge.getAddress())).wait();
    await (await bridge.registerAsset(Number(originChainId), originToken, await wrappedAsset.getAddress())).wait();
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
      EscrowVault: await vault.getAddress(),
      LockMintBridge: await bridge.getAddress(),
      WrappedAsset: wrappedAsset ? await wrappedAsset.getAddress() : null,
    },
  };

  await writeResult(network, result);
  console.log(JSON.stringify(result, null, 2));
}

main().catch((error) => {
  console.error(error);
  process.exit(1);
});