/**
 * Deploy KorePaymentMirror and wire it into an existing KoreStable contract.
 *
 * Environment variables:
 *   KORESTABLE_ADDRESS  - address of the already-deployed KoreStable contract
 *   ORCHESTRATOR_ADDR   - address of the off-chain orchestrator (LICK-signing service)
 *   DAILY_MINT_LIMIT    - daily mint limit to grant the mirror on KoreStable (in wei)
 *
 * Usage:
 *   npx hardhat run --network korechain scripts/deploy-kore-payment-mirror.js
 */
const hre = require("hardhat");
const { ethers } = hre;

async function main() {
  const koreStableAddr = process.env.KORESTABLE_ADDRESS;
  const orchestratorAddr = process.env.ORCHESTRATOR_ADDR;
  const dailyLimit = process.env.DAILY_MINT_LIMIT || ethers.parseEther("100000000").toString();

  if (!koreStableAddr) throw new Error("KORESTABLE_ADDRESS required");
  if (!orchestratorAddr) throw new Error("ORCHESTRATOR_ADDR required");

  const [deployer] = await ethers.getSigners();
  console.log("Deployer:", deployer.address);
  console.log("KoreStable:", koreStableAddr);
  console.log("Orchestrator:", orchestratorAddr);
  console.log("Network:", hre.network.name);

  const Mirror = await ethers.getContractFactory("KorePaymentMirror");
  const mirror = await Mirror.deploy(orchestratorAddr);
  await mirror.waitForDeployment();
  const mirrorAddr = await mirror.getAddress();
  console.log("KorePaymentMirror deployed:", mirrorAddr);

  const stable = await ethers.getContractAt("KoreStable", koreStableAddr);
  const tx = await stable.setAuthorizedMinter(mirrorAddr, true, dailyLimit);
  await tx.wait();
  console.log(`Granted authorizedMinter(${mirrorAddr}) on KoreStable with dailyLimit=${dailyLimit}`);

  console.log(JSON.stringify({
    network: hre.network.name,
    korePaymentMirror: mirrorAddr,
    koreStable: koreStableAddr,
    orchestrator: orchestratorAddr,
    dailyMintLimit: dailyLimit.toString(),
    timestamp: new Date().toISOString()
  }, null, 2));
}

main().catch((err) => {
  console.error(err);
  process.exit(1);
});
