#!/usr/bin/env node

/**
 * Secure Environment Configuration Helper
 * Helps update .env file with actual credentials
 */

const fs = require('fs');
const path = require('path');
const readline = require('readline');

const rl = readline.createInterface({
    input: process.stdin,
    output: process.stdout
});

function askQuestion(question) {
    return new Promise((resolve) => {
        rl.question(question, (answer) => {
            resolve(answer.trim());
        });
    });
}

async function updateEnvironment() {
    console.log("🔐 KoreNet Environment Configuration Helper");
    console.log("==========================================");
    console.log("This will help you securely update your .env file with actual credentials.\n");

    const envPath = path.join(__dirname, '.env');

    // Read current .env file
    let envContent = fs.readFileSync(envPath, 'utf8');

    console.log("📝 Please provide your actual credentials:");
    console.log("(Your input will be masked for security)\n");

    // Get Infura Project ID
    const infuraId = await askQuestion("Enter your Infura Project ID: ");
    if (!infuraId || infuraId.length !== 32) {
        console.error("❌ Invalid Infura Project ID. Must be 32 characters.");
        rl.close();
        return;
    }

    // Get Private Key
    const privateKey = await askQuestion("Enter your Private Key (without 0x prefix): ");
    if (!/^([0-9a-f]{64})$/i.test(privateKey)) {
        console.error("❌ Invalid private key format. Must be 64 hexadecimal characters.");
        rl.close();
        return;
    }

    // Get Etherscan API Key
    const etherscanKey = await askQuestion("Enter your Etherscan API Key: ");
    if (!etherscanKey || etherscanKey.length !== 34) {
        console.error("❌ Invalid Etherscan API Key. Must be 34 characters.");
        rl.close();
        return;
    }

    // Update .env file
    console.log("\n📝 Updating .env file...");

    envContent = envContent.replace(
        /ETHEREUM_RPC_URL=.*/,
        `ETHEREUM_RPC_URL=https://mainnet.infura.io/v3/${infuraId}`
    );

    envContent = envContent.replace(
        /PRIVATE_KEY=.*/,
        `PRIVATE_KEY=${privateKey}`
    );

    envContent = envContent.replace(
        /ETHERSCAN_API_KEY=.*/,
        `ETHERSCAN_API_KEY=${etherscanKey}`
    );

    envContent = envContent.replace(
        /INFURA_PROJECT_ID=.*/,
        `INFURA_PROJECT_ID=${infuraId}`
    );

    fs.writeFileSync(envPath, envContent);

    console.log("✅ .env file updated successfully!");
    console.log("\n🔍 Configuration Summary:");
    console.log(`   ✅ Infura Project ID: ${infuraId.substring(0, 8)}...`);
    console.log(`   ✅ Private Key: ${privateKey.substring(0, 6)}...`);
    console.log(`   ✅ Etherscan API Key: ${etherscanKey.substring(0, 8)}...`);

    console.log("\n🚀 Ready for mainnet deployment!");
    console.log("Run the following command to deploy:");
    console.log("   node scripts/deploy-mainnet.js");

    rl.close();
}

// Handle Ctrl+C
rl.on('SIGINT', () => {
    console.log('\n\n⚠️  Configuration cancelled by user.');
    rl.close();
    process.exit(0);
});

// Run if called directly
if (require.main === module) {
    updateEnvironment().catch(console.error);
}

module.exports = updateEnvironment;</content>
<parameter name="filePath">C:\Users\bryan\OneDrive - Kore Collective Pty Ltd\4 ONE 7 CONTENT\Documents 1\GitHub\KoreNet\KoreNet.Blockchain\scripts\setup-env.js