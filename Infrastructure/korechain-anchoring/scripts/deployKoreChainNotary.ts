/**
 * KoreChainNotary Deployment Script
 * 
 * Deploys the KoreChainNotary contract to KoreChain (testnet or mainnet).
 * 
 * Usage:
 *   npx hardhat run scripts/deployKoreChainNotary.ts --network korechain
 *   npx hardhat run scripts/deployKoreChainNotary.ts --network korechain_testnet
 * 
 * Environment Variables Required:
 *   - KORECHAIN_RPC_URL: RPC endpoint for KoreChain
 *   - KORECHAIN_DEPLOYER_KEY: Private key for deployer account
 */

import { ethers } from "hardhat";
import * as fs from "fs";
import * as path from "path";

interface DeploymentResult {
  contractAddress: string;
  deployerAddress: string;
  networkChainId: number;
  networkName: string;
  blockNumber: number;
  transactionHash: string;
  deployedAt: string;
  gasUsed: string;
}

async function main(): Promise<DeploymentResult> {
  console.log("=".repeat(60));
  console.log("KoreChainNotary Deployment");
  console.log("=".repeat(60));

  // Get network information
  const network = await ethers.provider.getNetwork();
  const networkName = network.name === "unknown" ? "korechain" : network.name;
  const chainId = Number(network.chainId);

  console.log(`\nNetwork: ${networkName}`);
  console.log(`Chain ID: ${chainId}`);

  // Get deployer account
  const [deployer] = await ethers.getSigners();
  const deployerAddress = await deployer.getAddress();
  const balance = await ethers.provider.getBalance(deployerAddress);

  console.log(`\nDeployer: ${deployerAddress}`);
  console.log(`Balance: ${ethers.formatEther(balance)} ETH`);

  if (balance === 0n) {
    console.log("\nWARNING: Deployer has zero balance.");
    console.log("If this is KoreChain mainnet (gasless), deployment may still proceed.");
  }

  // Deploy contract
  console.log("\n" + "-".repeat(60));
  console.log("Deploying KoreChainNotary...");
  console.log("-".repeat(60));

  const KoreChainNotary = await ethers.getContractFactory("KoreChainNotary");
  const notary = await KoreChainNotary.deploy();

  console.log("\nWaiting for deployment transaction...");
  await notary.waitForDeployment();

  const contractAddress = await notary.getAddress();
  const deploymentTx = notary.deploymentTransaction();
  
  if (!deploymentTx) {
    throw new Error("Deployment transaction not found");
  }

  const receipt = await deploymentTx.wait();
  
  if (!receipt) {
    throw new Error("Transaction receipt not found");
  }

  const result: DeploymentResult = {
    contractAddress,
    deployerAddress,
    networkChainId: chainId,
    networkName,
    blockNumber: receipt.blockNumber,
    transactionHash: receipt.hash,
    deployedAt: new Date().toISOString(),
    gasUsed: receipt.gasUsed.toString(),
  };

  // Log deployment details
  console.log("\n" + "=".repeat(60));
  console.log("Deployment Successful!");
  console.log("=".repeat(60));
  console.log(`\nContract Address: ${result.contractAddress}`);
  console.log(`Deployer Address: ${result.deployerAddress}`);
  console.log(`Network: ${result.networkName} (Chain ID: ${result.networkChainId})`);
  console.log(`Block Number: ${result.blockNumber}`);
  console.log(`Transaction Hash: ${result.transactionHash}`);
  console.log(`Gas Used: ${result.gasUsed}`);
  console.log(`Deployed At: ${result.deployedAt}`);

  // Save deployment info to file
  const deploymentsDir = path.join(__dirname, "..", "deployments");
  if (!fs.existsSync(deploymentsDir)) {
    fs.mkdirSync(deploymentsDir, { recursive: true });
  }

  const deploymentFile = path.join(
    deploymentsDir,
    `KoreChainNotary_${networkName}_${chainId}.json`
  );

  fs.writeFileSync(deploymentFile, JSON.stringify(result, null, 2));
  console.log(`\nDeployment info saved to: ${deploymentFile}`);

  // Update .env with contract address
  console.log("\n" + "-".repeat(60));
  console.log("Next Steps:");
  console.log("-".repeat(60));
  console.log(`\n1. Update your .env file with:`);
  console.log(`   KORECHAIN_NOTARY_ADDRESS=${result.contractAddress}`);
  console.log(`\n2. Run the anchoring script:`);
  console.log(`   npx hardhat run scripts/anchorDocumentSet.ts --network ${networkName}`);

  return result;
}

main()
  .then((result) => {
    console.log("\nDeployment completed successfully.");
    process.exit(0);
  })
  .catch((error) => {
    console.error("\nDeployment failed:");
    console.error(error);
    process.exit(1);
  });
