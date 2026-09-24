/**
 * Execute Transfer Script (UniversalSettlement)
 * ----------------------------------------------
 * Supports mock mode + live execution via REST API
 *
 * Usage:
 *   node execute-transfer.js universal_settlement.json mock
 *   node execute-transfer.js universal_settlement.json live
 */

const fs = require("fs");
const path = require("path");

// Use built-in fetch in Node.js 18+ or fallback to node-fetch
let fetch;
if (globalThis.fetch) {
  fetch = globalThis.fetch;
} else {
  try {
    fetch = require("node-fetch");
  } catch (err) {
    console.error("❌ fetch is not available. Please install node-fetch: npm install node-fetch");
    process.exit(1);
  }
}

// Input arguments
const args = process.argv.slice(2);
if (args.length < 1) {
  console.error("❌ Please provide a UniversalSettlement JSON file.");
  process.exit(1);
}

const inputFile = path.resolve(args[0]);
const mode = args[1] || "mock"; // default = mock mode

// Load settlement JSON
const rawData = fs.readFileSync(inputFile, "utf8");
const settlement = JSON.parse(rawData).UniversalSettlement;

// Extract metadata
const {
  transaction_id,
  timestamp,
  currency,
  amount
} = settlement.metadata;

const { originator, beneficiary } = settlement;

// Display transfer summary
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
console.log(`   Bank        : ${beneficiary.bank} (Branch: ${beneficiary.branch_code}, ${beneficiary.jurisdiction})`);
console.log("");
console.log("Purpose        :", settlement.purpose);
console.log("Execution Path :", settlement.execution_layer.path);
console.log("===========================================");

// Mock payment execution
function mockExecute(instruction) {
  console.log(`\n💳 [MOCK] Processing ${instruction.metadata.amount} ${instruction.metadata.currency}...`);
  console.log(`➡  From ${instruction.originator.account_number} to ${instruction.beneficiary.account_number}`);
  console.log("✅ [MOCK] Settlement instruction simulated successfully.");
}

// Real payment execution (REST API)
async function liveExecute(instruction) {
  const apiUrl = process.env.PAYMENT_API_URL || "https://api.yourbank.com/payments";
  const apiKey = process.env.PAYMENT_API_KEY || "YOUR_API_KEY";

  const payload = {
    transaction_id: instruction.metadata.transaction_id,
    timestamp: instruction.metadata.timestamp,
    currency: instruction.metadata.currency,
    amount: instruction.metadata.amount,
    originator: instruction.originator,
    beneficiary: instruction.beneficiary,
    purpose: instruction.purpose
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
          "Authorization": `Bearer ${apiKey}`
        },
        body: JSON.stringify(payload)
      });

      if (!response.ok) {
        throw new Error(`API Error: ${response.status} ${response.statusText}`);
      }

      const result = await response.json();
      console.log("✅ [LIVE] Settlement executed successfully.");
      console.log("📄 Response:", JSON.stringify(result, null, 2));
      return;

    } catch (err) {
      console.error(`❌ [LIVE] Attempt ${attempts} failed: ${err.message}`);
      if (attempts === maxRetries) {
        console.error("🚨 Max retries reached. Settlement FAILED.");
        process.exit(1);
      }
      console.log("⏳ Retrying...");
    }
  }
}

// Run execution based on mode
if (mode === "live") {
  liveExecute(settlement);
} else {
  mockExecute(settlement);
}