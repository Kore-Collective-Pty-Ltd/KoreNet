/**
 * Execute Transfer Script - KoreNet Universal Settlement
 * ------------------------------------------------------
 * Executes UniversalSettlement transfers via KoreNet API
 *
 * Usage:
 *   node execute-transfer.js universal_settlement_gowthega_galaxy.json mock
 *   node execute-transfer.js universal_settlement_gowthega_galaxy.json live
 */

const fs = require("fs");
const path = require("path");
const fetch = require("node-fetch");

const args = process.argv.slice(2);
if (args.length < 1) {
  console.error("❌ Please provide a UniversalSettlement JSON file.");
  process.exit(1);
}

const inputFile = path.resolve(args[0]);
const mode = args[1] || "mock";

const rawData = fs.readFileSync(inputFile, "utf8");
const settlement = JSON.parse(rawData).UniversalSettlement;

const {
  transaction_id,
  timestamp,
  currency,
  amount
} = settlement.metadata;

const { originator, beneficiary } = settlement;

console.log("===========================================");
console.log("   🚀 Executing Transfer Instruction");
console.log("===========================================");
console.log(`Mode           : ${mode.toUpperCase()}`);
console.log(`Transaction ID : ${transaction_id}`);
console.log(`Timestamp      : ${timestamp}`);
console.log(`Amount         : ${amount} ${currency}`);
console.log("");
console.log("Originator:");
console.log(`   Name        : ${originator.name}`);
console.log(`   Account     : ${originator.account_number}`);
console.log(`   Bank        : ${originator.bank} (${originator.jurisdiction})`);
console.log("");
console.log("Beneficiary:");
console.log(`   Name        : ${beneficiary.name}`);
console.log(`   Account     : ${beneficiary.account_number}`);
if (beneficiary.ifsc_code) {
  console.log(`   IFSC        : ${beneficiary.ifsc_code}`);
}
if (beneficiary.swift_code) {
  console.log(`   SWIFT       : ${beneficiary.swift_code}`);
}
console.log(`   Bank        : ${beneficiary.bank} (${beneficiary.jurisdiction})`);
console.log("");
console.log("Purpose        :", settlement.purpose);
console.log("");

if (settlement.execution_layer) {
  console.log("Execution Layer:");
  console.log(`   Type        : ${settlement.execution_layer.transfer_type || 'N/A'}`);
  console.log(`   Network     : ${settlement.execution_layer.blockchain_network || 'N/A'}`);
  console.log(`   Provider    : ${settlement.execution_layer.provider || 'N/A'}`);
  console.log(`   Endpoint    : ${settlement.execution_layer.endpoint || 'N/A'}`);
  console.log("");
}
console.log("===========================================");

function mockExecute(instruction) {
  console.log(`\n💳 [MOCK] Processing ${instruction.metadata.amount} ${instruction.metadata.currency}...`);
  console.log(`➡️  From ${instruction.originator.account_number} to ${instruction.beneficiary.account_number}`);
  console.log("✅ [MOCK] Settlement instruction simulated successfully.");
}

async function liveExecute(instruction) {
  const apiUrl = process.env.KORENET_API_URL || "https://api.korenet.cloud/api/pacs/webhook";
  const apiKey = process.env.ALCHEMY_API_KEY || instruction.execution_layer?.api_key || "";

  const pacs008Payload = {
    Document: instruction.iso20022_layer.Document
  };

  const payload = {
    transaction_id: instruction.metadata.transaction_id,
    timestamp: instruction.metadata.timestamp,
    currency: instruction.metadata.currency,
    amount: instruction.metadata.amount,
    originator: instruction.originator,
    beneficiary: instruction.beneficiary,
    purpose: instruction.purpose,
    pacs008: pacs008Payload,
    execution_layer: instruction.execution_layer
  };

  let attempts = 0;
  const maxRetries = 3;

  while (attempts < maxRetries) {
    try {
      attempts++;
      console.log(`\n🌐 [LIVE] Attempt ${attempts}: Sending to ${apiUrl}`);

      const response = await fetch(apiUrl, {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
          "X-KoreNet-Client": "execute-transfer-js",
          "X-Alchemy-API-Key": apiKey,
          "User-Agent": "KoreNet-Universal-Settlement/1.0"
        },
        body: JSON.stringify(payload)
      });

      if (!response.ok) {
        const errorText = await response.text();
        throw new Error(`API Error: ${response.status} ${response.statusText} - ${errorText}`);
      }

      const result = await response.json();
      console.log("✅ [LIVE] Settlement executed successfully.");
      console.log("📄 Response:", JSON.stringify(result, null, 2));
      
      console.log("\n===========================================");
      console.log("   ✅ Transfer Completed Successfully");
      console.log("===========================================");
      return;

    } catch (err) {
      console.error(`❌ [LIVE] Attempt ${attempts} failed: ${err.message}`);
      if (attempts === maxRetries) {
        console.error("🚨 Max retries reached. Settlement FAILED.");
        process.exit(1);
      }
      console.log("⏳ Retrying in 2 seconds...");
      await new Promise(resolve => setTimeout(resolve, 2000));
    }
  }
}

if (mode === "live") {
  liveExecute(settlement);
} else {
  mockExecute(settlement);
}
