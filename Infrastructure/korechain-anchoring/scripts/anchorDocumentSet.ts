/**
 * KoreChainNotary Anchoring Script
 * 
 * Calls anchorDocumentSet on the deployed KoreChainNotary contract
 * to anchor the KoreNet Signing Pack governance documents.
 * 
 * Usage:
 *   npx hardhat run scripts/anchorDocumentSet.ts --network korechain
 *   npx hardhat run scripts/anchorDocumentSet.ts --network korechain_testnet
 * 
 * Environment Variables Required:
 *   - KORECHAIN_RPC_URL: RPC endpoint for KoreChain
 *   - KORECHAIN_DEPLOYER_KEY: Private key for transaction signer
 *   - KORECHAIN_NOTARY_ADDRESS: Deployed KoreChainNotary contract address
 * 
 * Optional Environment Variables:
 *   - META_JSON_CID: IPFS CID for metadata JSON (default: placeholder)
 *   - ANCHOR_REF_ID: Reference ID (default: KORENET_SIGNING_PACK_TOTALITY)
 */

import { ethers } from "hardhat";
import * as fs from "fs";
import * as path from "path";
import * as crypto from "crypto";

// KoreChainNotary ABI (minimal for anchoring)
const KORECHAIN_NOTARY_ABI = [
  "function anchorDocumentSet(bytes32 rootHash, string memory refId, string memory metaJsonCid) external",
  "function anchorsByRoot(bytes32) view returns (bytes32 rootHash, string refId, string metaJsonCid, uint256 anchoredAt, address anchoredBy)",
  "function latestRootByRefId(string) view returns (bytes32)",
  "event DocumentSetAnchored(bytes32 indexed rootHash, string refId, string metaJsonCid, address anchoredBy)"
];

interface AnchorSpec {
  anchor_set: string;
  generated_utc: string;
  documents: Array<{
    file_name: string;
    sha256: string;
  }>;
  anchoring_model: {
    reference_id: string;
  };
}

interface AnchoringResult {
  rootHash: string;
  refId: string;
  metaJsonCid: string;
  transactionHash: string;
  blockNumber: number;
  anchoredBy: string;
  anchoredAt: string;
  contractAddress: string;
  networkChainId: number;
}

function computeRootHash(spec: AnchorSpec): string {
  // Sort documents by file_name
  const sortedDocs = [...spec.documents].sort((a, b) => 
    a.file_name.localeCompare(b.file_name)
  );

  // Concatenate raw hash bytes
  const concatenated = Buffer.concat(
    sortedDocs.map(doc => Buffer.from(doc.sha256, "hex"))
  );

  // Compute SHA-256 of concatenation
  const rootHash = crypto.createHash("sha256").update(concatenated).digest("hex");
  return rootHash;
}

async function main(): Promise<AnchoringResult> {
  console.log("=".repeat(60));
  console.log("KoreChainNotary Anchoring");
  console.log("=".repeat(60));

  // Load configuration
  const contractAddress = process.env.KORECHAIN_NOTARY_ADDRESS;
  if (!contractAddress) {
    // Try to load from deployment file
    const deploymentsDir = path.join(__dirname, "..", "deployments");
    const network = await ethers.provider.getNetwork();
    const chainId = Number(network.chainId);
    const networkName = network.name === "unknown" ? "korechain" : network.name;
    
    const deploymentFile = path.join(
      deploymentsDir,
      `KoreChainNotary_${networkName}_${chainId}.json`
    );
    
    if (fs.existsSync(deploymentFile)) {
      const deployment = JSON.parse(fs.readFileSync(deploymentFile, "utf-8"));
      console.log(`\nLoaded contract address from deployment file: ${deployment.contractAddress}`);
      process.env.KORECHAIN_NOTARY_ADDRESS = deployment.contractAddress;
    } else {
      throw new Error(
        "KORECHAIN_NOTARY_ADDRESS not set and no deployment file found.\n" +
        "Please deploy the contract first or set the environment variable."
      );
    }
  }

  const notaryAddress = process.env.KORECHAIN_NOTARY_ADDRESS!;
  const refId = process.env.ANCHOR_REF_ID || "KORENET_SIGNING_PACK_TOTALITY";
  const metaJsonCid = process.env.META_JSON_CID || "ipfs://<CID-TO-BE-FILLED-IN>";

  // Load anchor specification
  const specPath = path.join(__dirname, "..", "config", "KoreNet_SigningPack_KoreChain_AnchorSpec.json");
  if (!fs.existsSync(specPath)) {
    throw new Error(`Anchor specification not found: ${specPath}`);
  }

  const spec: AnchorSpec = JSON.parse(fs.readFileSync(specPath, "utf-8"));
  console.log(`\nAnchor Set: ${spec.anchor_set}`);
  console.log(`Generated: ${spec.generated_utc}`);
  console.log(`Documents: ${spec.documents.length}`);

  // Compute root hash
  console.log("\n" + "-".repeat(60));
  console.log("Computing Root Hash");
  console.log("-".repeat(60));

  const rootHash = computeRootHash(spec);
  const rootHashBytes32 = "0x" + rootHash;

  console.log("\nSorted document order:");
  const sortedDocs = [...spec.documents].sort((a, b) => 
    a.file_name.localeCompare(b.file_name)
  );
  sortedDocs.forEach((doc, i) => {
    console.log(`  ${i + 1}. ${doc.file_name}`);
    console.log(`     ${doc.sha256}`);
  });

  console.log(`\nRoot Hash: ${rootHashBytes32}`);

  // Get network information
  const network = await ethers.provider.getNetwork();
  const networkName = network.name === "unknown" ? "korechain" : network.name;
  const chainId = Number(network.chainId);

  console.log(`\nNetwork: ${networkName} (Chain ID: ${chainId})`);
  console.log(`Contract: ${notaryAddress}`);

  // Get signer
  const [signer] = await ethers.getSigners();
  const signerAddress = await signer.getAddress();
  console.log(`Signer: ${signerAddress}`);

  // Connect to contract
  const notary = new ethers.Contract(notaryAddress, KORECHAIN_NOTARY_ABI, signer);

  // Check if already anchored
  console.log("\n" + "-".repeat(60));
  console.log("Checking Existing Anchors");
  console.log("-".repeat(60));

  try {
    const existingRoot = await notary.latestRootByRefId(refId);
    if (existingRoot !== ethers.ZeroHash) {
      console.log(`\nWARNING: RefId "${refId}" already has an anchor:`);
      console.log(`  Existing Root: ${existingRoot}`);
      console.log(`  New Root:      ${rootHashBytes32}`);
      
      if (existingRoot.toLowerCase() === rootHashBytes32.toLowerCase()) {
        console.log("\nThe document set is already anchored with the same root hash.");
        console.log("No action needed.");
        
        const existingAnchor = await notary.anchorsByRoot(rootHashBytes32);
        return {
          rootHash: rootHashBytes32,
          refId,
          metaJsonCid: existingAnchor.metaJsonCid,
          transactionHash: "N/A (already anchored)",
          blockNumber: 0,
          anchoredBy: existingAnchor.anchoredBy,
          anchoredAt: new Date(Number(existingAnchor.anchoredAt) * 1000).toISOString(),
          contractAddress: notaryAddress,
          networkChainId: chainId,
        };
      }
      
      console.log("\nProceeding to anchor new root hash...");
    }
  } catch (error) {
    console.log("\nNo existing anchor found for this refId.");
  }

  // Submit anchoring transaction
  console.log("\n" + "-".repeat(60));
  console.log("Submitting Anchoring Transaction");
  console.log("-".repeat(60));

  console.log(`\nCalling anchorDocumentSet with:`);
  console.log(`  rootHash:    ${rootHashBytes32}`);
  console.log(`  refId:       ${refId}`);
  console.log(`  metaJsonCid: ${metaJsonCid}`);

  const tx = await notary.anchorDocumentSet(rootHashBytes32, refId, metaJsonCid);
  console.log(`\nTransaction submitted: ${tx.hash}`);
  console.log("Waiting for confirmation...");

  const receipt = await tx.wait();
  
  if (!receipt) {
    throw new Error("Transaction receipt not found");
  }

  const result: AnchoringResult = {
    rootHash: rootHashBytes32,
    refId,
    metaJsonCid,
    transactionHash: receipt.hash,
    blockNumber: receipt.blockNumber,
    anchoredBy: signerAddress,
    anchoredAt: new Date().toISOString(),
    contractAddress: notaryAddress,
    networkChainId: chainId,
  };

  // Log results
  console.log("\n" + "=".repeat(60));
  console.log("Anchoring Successful!");
  console.log("=".repeat(60));
  console.log(`\nTransaction Hash: ${result.transactionHash}`);
  console.log(`Block Number: ${result.blockNumber}`);
  console.log(`Root Hash: ${result.rootHash}`);
  console.log(`Reference ID: ${result.refId}`);
  console.log(`Meta JSON CID: ${result.metaJsonCid}`);
  console.log(`Anchored By: ${result.anchoredBy}`);
  console.log(`Anchored At: ${result.anchoredAt}`);

  // Save anchoring result
  const anchoringsDir = path.join(__dirname, "..", "anchorings");
  if (!fs.existsSync(anchoringsDir)) {
    fs.mkdirSync(anchoringsDir, { recursive: true });
  }

  const anchoringFile = path.join(
    anchoringsDir,
    `anchoring_${refId}_${Date.now()}.json`
  );

  fs.writeFileSync(anchoringFile, JSON.stringify(result, null, 2));
  console.log(`\nAnchoring result saved to: ${anchoringFile}`);

  console.log("\n" + "-".repeat(60));
  console.log("Verification");
  console.log("-".repeat(60));
  console.log(`\nTo verify this anchoring, run:`);
  console.log(`  node verification/verify-anchoring.js --contract ${notaryAddress} --ref-id ${refId}`);

  return result;
}

main()
  .then((result) => {
    console.log("\nAnchoring completed successfully.");
    process.exit(0);
  })
  .catch((error) => {
    console.error("\nAnchoring failed:");
    console.error(error);
    process.exit(1);
  });
