#!/usr/bin/env node
/**
 * KoreNet Signing Pack Anchoring Verification Client
 * 
 * Verifies that the KoreNet Signing Pack governance documents are properly
 * anchored on KoreChain by:
 * 1. Computing SHA-256 for each document
 * 2. Computing the root hash using the same algorithm as anchoring
 * 3. Querying the KoreChainNotary contract
 * 4. Confirming the anchored root hash matches
 * 
 * Usage:
 *   node verify-anchoring.js --contract <address> --rpc <url> --documents-dir <path>
 *   node verify-anchoring.js --help
 * 
 * Environment Variables (alternative to CLI args):
 *   - KORECHAIN_NOTARY_ADDRESS: Contract address
 *   - KORECHAIN_RPC_URL: RPC endpoint
 */

const { ethers } = require("ethers");
const crypto = require("crypto");
const fs = require("fs");
const path = require("path");

// KoreChainNotary ABI (minimal for verification)
const KORECHAIN_NOTARY_ABI = [
  "function anchorsByRoot(bytes32) view returns (bytes32 rootHash, string refId, string metaJsonCid, uint256 anchoredAt, address anchoredBy)",
  "function latestRootByRefId(string) view returns (bytes32)"
];

// Default configuration
const DEFAULT_REF_ID = "KORENET_SIGNING_PACK_TOTALITY";

function parseArgs() {
  const args = process.argv.slice(2);
  const config = {
    contractAddress: process.env.KORECHAIN_NOTARY_ADDRESS || "",
    rpcUrl: process.env.KORECHAIN_RPC_URL || "https://rpc.korenet.cloud",
    documentsDir: "",
    specFile: "",
    refId: DEFAULT_REF_ID,
    help: false,
  };

  for (let i = 0; i < args.length; i++) {
    switch (args[i]) {
      case "--contract":
      case "-c":
        config.contractAddress = args[++i];
        break;
      case "--rpc":
      case "-r":
        config.rpcUrl = args[++i];
        break;
      case "--documents-dir":
      case "-d":
        config.documentsDir = args[++i];
        break;
      case "--spec":
      case "-s":
        config.specFile = args[++i];
        break;
      case "--ref-id":
        config.refId = args[++i];
        break;
      case "--help":
      case "-h":
        config.help = true;
        break;
    }
  }

  return config;
}

function printHelp() {
  console.log(`
KoreNet Signing Pack Anchoring Verification Client

Usage:
  node verify-anchoring.js [options]

Options:
  -c, --contract <address>    KoreChainNotary contract address
  -r, --rpc <url>             KoreChain RPC URL (default: https://rpc.korenet.cloud)
  -d, --documents-dir <path>  Directory containing PDF documents
  -s, --spec <file>           Anchor specification JSON file
  --ref-id <id>               Reference ID (default: KORENET_SIGNING_PACK_TOTALITY)
  -h, --help                  Show this help message

Environment Variables:
  KORECHAIN_NOTARY_ADDRESS    Contract address (alternative to --contract)
  KORECHAIN_RPC_URL           RPC URL (alternative to --rpc)

Examples:
  # Verify using spec file
  node verify-anchoring.js -c 0x123... -s ../config/KoreNet_SigningPack_KoreChain_AnchorSpec.json

  # Verify using local documents
  node verify-anchoring.js -c 0x123... -d ../documents

  # Verify with custom RPC
  node verify-anchoring.js -c 0x123... -r https://custom-rpc.korenet.cloud -s ../config/spec.json
`);
}

function computeSha256(filePath) {
  const fileBuffer = fs.readFileSync(filePath);
  return crypto.createHash("sha256").update(fileBuffer).digest("hex");
}

function computeRootHashFromHashes(hashes) {
  // Sort hashes by their associated file names (already sorted when passed in)
  const concatenated = Buffer.concat(
    hashes.map(h => Buffer.from(h, "hex"))
  );
  return crypto.createHash("sha256").update(concatenated).digest("hex");
}

async function verifyAnchoring(config) {
  console.log("=".repeat(60));
  console.log("KoreNet Signing Pack Anchoring Verification");
  console.log("=".repeat(60));

  // Validate configuration
  if (!config.contractAddress) {
    throw new Error("Contract address is required. Use --contract or set KORECHAIN_NOTARY_ADDRESS");
  }

  if (!config.documentsDir && !config.specFile) {
    // Try default paths
    const scriptDir = path.dirname(__filename);
    const defaultSpec = path.join(scriptDir, "..", "config", "KoreNet_SigningPack_KoreChain_AnchorSpec.json");
    const defaultDocs = path.join(scriptDir, "..", "documents");

    if (fs.existsSync(defaultSpec)) {
      config.specFile = defaultSpec;
      console.log(`\nUsing default spec file: ${config.specFile}`);
    }
    if (fs.existsSync(defaultDocs)) {
      config.documentsDir = defaultDocs;
      console.log(`Using default documents directory: ${config.documentsDir}`);
    }

    if (!config.specFile && !config.documentsDir) {
      throw new Error("Either --documents-dir or --spec is required");
    }
  }

  console.log(`\nContract: ${config.contractAddress}`);
  console.log(`RPC URL: ${config.rpcUrl}`);
  console.log(`Reference ID: ${config.refId}`);

  // Load document hashes
  let documentHashes = [];
  let documents = [];

  if (config.specFile && fs.existsSync(config.specFile)) {
    console.log(`\nLoading spec from: ${config.specFile}`);
    const spec = JSON.parse(fs.readFileSync(config.specFile, "utf-8"));
    documents = spec.documents.sort((a, b) => a.file_name.localeCompare(b.file_name));
    documentHashes = documents.map(d => d.sha256);
    
    console.log(`\nDocuments from spec (${documents.length}):`);
    documents.forEach((doc, i) => {
      console.log(`  ${i + 1}. ${doc.file_name}`);
      console.log(`     SHA-256: ${doc.sha256}`);
    });
  }

  // If documents directory provided, compute hashes from files
  if (config.documentsDir && fs.existsSync(config.documentsDir)) {
    console.log(`\n${"─".repeat(60)}`);
    console.log("Computing hashes from local documents");
    console.log("─".repeat(60));

    const files = fs.readdirSync(config.documentsDir)
      .filter(f => f.endsWith(".pdf"))
      .sort();

    console.log(`\nFound ${files.length} PDF files:`);
    
    const localHashes = [];
    const localDocs = [];
    
    for (const file of files) {
      const filePath = path.join(config.documentsDir, file);
      const hash = computeSha256(filePath);
      localHashes.push(hash);
      localDocs.push({ file_name: file, sha256: hash });
      console.log(`  ${file}`);
      console.log(`    SHA-256: ${hash}`);
    }

    // If we have spec, compare hashes
    if (documents.length > 0) {
      console.log(`\n${"─".repeat(60)}`);
      console.log("Comparing local hashes with spec");
      console.log("─".repeat(60));

      let allMatch = true;
      for (const specDoc of documents) {
        const localDoc = localDocs.find(d => d.file_name === specDoc.file_name);
        if (!localDoc) {
          console.log(`\n[MISSING] ${specDoc.file_name}`);
          allMatch = false;
        } else if (localDoc.sha256 !== specDoc.sha256) {
          console.log(`\n[MISMATCH] ${specDoc.file_name}`);
          console.log(`  Expected: ${specDoc.sha256}`);
          console.log(`  Actual:   ${localDoc.sha256}`);
          allMatch = false;
        } else {
          console.log(`\n[MATCH] ${specDoc.file_name}`);
        }
      }

      if (!allMatch) {
        console.log("\nWARNING: Some documents don't match the spec!");
        console.log("Using spec hashes for verification...");
      }
    } else {
      // Use local hashes if no spec
      documentHashes = localHashes;
      documents = localDocs;
    }
  }

  // Compute root hash
  console.log(`\n${"─".repeat(60)}`);
  console.log("Computing Root Hash");
  console.log("─".repeat(60));

  const rootHash = computeRootHashFromHashes(documentHashes);
  const rootHashBytes32 = "0x" + rootHash;

  console.log(`\nComputed Root Hash: ${rootHashBytes32}`);

  // Connect to KoreChain
  console.log(`\n${"─".repeat(60)}`);
  console.log("Querying KoreChain");
  console.log("─".repeat(60));

  const provider = new ethers.JsonRpcProvider(config.rpcUrl);
  const notary = new ethers.Contract(config.contractAddress, KORECHAIN_NOTARY_ABI, provider);

  // Query latestRootByRefId
  console.log(`\nQuerying latestRootByRefId("${config.refId}")...`);
  let anchoredRootHash;
  try {
    anchoredRootHash = await notary.latestRootByRefId(config.refId);
    console.log(`Anchored Root Hash: ${anchoredRootHash}`);
  } catch (error) {
    console.log(`Error querying contract: ${error.message}`);
    throw new Error("Failed to query contract. Is the contract address correct?");
  }

  // Query anchorsByRoot
  console.log(`\nQuerying anchorsByRoot(${rootHashBytes32})...`);
  let anchorRecord;
  try {
    anchorRecord = await notary.anchorsByRoot(rootHashBytes32);
  } catch (error) {
    console.log(`Error querying anchor record: ${error.message}`);
  }

  // Verification results
  console.log(`\n${"=".repeat(60)}`);
  console.log("Verification Results");
  console.log("=".repeat(60));

  const refIdMatches = anchoredRootHash && 
    anchoredRootHash.toLowerCase() === rootHashBytes32.toLowerCase();
  
  const anchorExists = anchorRecord && 
    anchorRecord.rootHash && 
    anchorRecord.rootHash !== ethers.ZeroHash;

  if (refIdMatches && anchorExists) {
    console.log("\n" + "=".repeat(60));
    console.log("  KoreNet Signing Pack is successfully anchored on KoreChain.");
    console.log("=".repeat(60));
    
    console.log(`\nAnchor Details:`);
    console.log(`  Root Hash:     ${anchorRecord.rootHash}`);
    console.log(`  Reference ID:  ${anchorRecord.refId}`);
    console.log(`  Meta JSON CID: ${anchorRecord.metaJsonCid}`);
    console.log(`  Anchored At:   ${new Date(Number(anchorRecord.anchoredAt) * 1000).toISOString()}`);
    console.log(`  Anchored By:   ${anchorRecord.anchoredBy}`);

    return {
      verified: true,
      computedRootHash: rootHashBytes32,
      anchoredRootHash: anchorRecord.rootHash,
      refId: anchorRecord.refId,
      metaJsonCid: anchorRecord.metaJsonCid,
      anchoredAt: new Date(Number(anchorRecord.anchoredAt) * 1000).toISOString(),
      anchoredBy: anchorRecord.anchoredBy,
    };
  } else {
    console.log("\n" + "!".repeat(60));
    console.log("  VERIFICATION FAILED");
    console.log("!".repeat(60));

    if (!refIdMatches) {
      console.log(`\nRoot hash mismatch for refId "${config.refId}":`);
      console.log(`  Expected (computed): ${rootHashBytes32}`);
      console.log(`  Actual (on-chain):   ${anchoredRootHash || "Not found"}`);
    }

    if (!anchorExists) {
      console.log(`\nNo anchor record found for computed root hash.`);
      console.log(`The document set may not be anchored yet.`);
    }

    return {
      verified: false,
      computedRootHash: rootHashBytes32,
      anchoredRootHash: anchoredRootHash || null,
      error: "Root hash mismatch or anchor not found",
    };
  }
}

// Main execution
async function main() {
  const config = parseArgs();

  if (config.help) {
    printHelp();
    process.exit(0);
  }

  try {
    const result = await verifyAnchoring(config);
    
    if (result.verified) {
      console.log("\nVerification completed successfully.");
      process.exit(0);
    } else {
      console.log("\nVerification failed.");
      process.exit(1);
    }
  } catch (error) {
    console.error("\nVerification error:", error.message);
    process.exit(1);
  }
}

main();
