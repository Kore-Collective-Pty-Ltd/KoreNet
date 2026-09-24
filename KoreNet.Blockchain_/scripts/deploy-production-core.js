const { ethers } = require("hardhat");

/**
 * Optimized Central Bank Ghana Vault Deployment
 * Deploys core vault system with minimal gas usage
 */
async function main() {
    console.log("🚀 KoreNet Core Vault Production Deployment");
    console.log("="*60);
    
    const [deployer] = await ethers.getSigners();
    const network = await ethers.provider.getNetwork();
    
    console.log(`📡 Network: ${network.name} (Chain ID: ${network.chainId})`);
    console.log(`👤 Deployer: ${deployer.address}`);
    
    const balance = await ethers.provider.getBalance(deployer.address);
    console.log(`💰 Initial Balance: ${ethers.formatEther(balance)} ETH`);
    
    if (network.chainId === 1n && balance < ethers.parseEther("0.1")) {
        console.log("❌ INSUFFICIENT BALANCE FOR MAINNET DEPLOYMENT");
        console.log("💳 Required: ~0.5 ETH minimum for mainnet deployment");
        console.log(`💳 Current: ${ethers.formatEther(balance)} ETH`);
        console.log("📋 FUNDING INSTRUCTIONS:");
        console.log("   1. Send ETH to wallet: 0x438372206cE93F3D7A7E7eF9Eb1B635D14B43524");
        console.log("   2. Minimum amount: 1 ETH recommended for full deployment");
        console.log("   3. Use reputable exchange: Binance, Coinbase, Kraken");
        console.log("   4. Double-check address before sending");
        console.log("\n🔄 Use Sepolia testnet for testing: --network sepolia");
        return;
    }

    console.log("\n🏦 Deploying Central Bank Ghana Core Infrastructure...");
    
    try {
        // Deploy KoreVault
        console.log("   📋 Step 1: Deploying KoreVault...");
        const KoreVault = await ethers.getContractFactory("KoreVault");
        const vault = await KoreVault.deploy();
        await vault.waitForDeployment();
        const vaultAddress = await vault.getAddress();
        console.log(`   ✅ KoreVault deployed: ${vaultAddress}`);
        
        // Deploy KoreStable
        console.log("   💰 Step 2: Deploying KoreStable (Central Bank Digital Currency)...");
        const KoreStable = await ethers.getContractFactory("KoreStable");
        const koreStable = await KoreStable.deploy(
            "Central Bank Ghana Digital Cedi", // name
            "CBDC-GHS",                        // symbol  
            18,                                // decimals
            ethers.parseEther("60000000000"),  // initial supply (60B CBDC-GHS)
            ethers.parseEther("100000000000")  // max supply (100B CBDC-GHS)
        );
        await koreStable.waitForDeployment();
        const koreStableAddress = await koreStable.getAddress();
        console.log(`   ✅ KoreStable CBDC deployed: ${koreStableAddress}`);
        
        // Deploy SplitForwarder with ABSA 10% split
        console.log("   💸 Step 3: Deploying Payment SplitForwarder (ABSA 10%)...");
        const SplitForwarder = await ethers.getContractFactory("SplitForwarder");
        
        // Payment distribution addresses (using deployer for now - update with real addresses)
        const recipients = [
            deployer.address, // Central Bank Ghana Reserve (65%)
            deployer.address, // ABSA Ghana Nostro Account (10%) 
            deployer.address, // Government Treasury (20%)
            deployer.address  // Operational Fund (5%)
        ];
        
        const splitForwarder = await SplitForwarder.deploy(
            recipients,
            [6500, 1000, 2000, 500], // 65%, 10%, 20%, 5%
            [
                "Central Bank Ghana Reserve Account",
                "ABSA Ghana Limited Nostro Account", 
                "Government of Ghana Treasury",
                "KoreNet Operational Fund"
            ]
        );
        await splitForwarder.waitForDeployment();
        const splitForwarderAddress = await splitForwarder.getAddress();
        console.log(`   ✅ SplitForwarder deployed: ${splitForwarderAddress}`);
        
        // Create Central Bank Ghana sovereign vault
        console.log("   🏛️  Step 4: Creating Central Bank Ghana Sovereign Vault...");
        const vaultData = JSON.stringify({
            institution: "Bank of Ghana",
            swiftCode: "BAGHGHAC",  
            accountType: "Central Bank Reserve Account",
            reserveAmount: "60000000000000000000000000000", // 60B CBDC-GHS in wei
            establishedDate: new Date().toISOString(),
            regulatoryFramework: "Bank of Ghana Act 2002",
            digitalCurrencyStandard: "CBDC-GHS v1.0",
            interoperabilityProtocol: "ISO 20022",
            timestamp: Math.floor(Date.now() / 1000)
        });
        
        const createVaultTx = await vault.createSecureVault(
            3, // security level (high)
            ethers.toUtf8Bytes(vaultData)
        );
        const receipt = await createVaultTx.wait();
        
        // Extract vault ID from events
        let vaultId = "N/A";
        for (const log of receipt.logs) {
            try {
                const parsedLog = vault.interface.parseLog(log);
                if (parsedLog && parsedLog.name === 'VaultCreated') {
                    vaultId = parsedLog.args[0].toString();
                    break;
                }
            } catch (e) {
                // Skip unparseable logs
            }
        }
        
        console.log(`   ✅ Central Bank Ghana Vault Created: ID ${vaultId}`);
        
        // Calculate total deployment cost
        const finalBalance = await ethers.provider.getBalance(deployer.address);
        const deploymentCost = balance - finalBalance;
        
        console.log("\n🎉 CENTRAL BANK GHANA CORE DEPLOYMENT SUCCESSFUL!");
        console.log("="*60);
        console.log(`🏛️  Institution: Bank of Ghana (Central Bank)`);
        console.log(`🆔 Vault ID: ${vaultId}`);
        console.log(`📝 Swift Code: BAGHGHAC`);
        console.log(`💱 Digital Currency: CBDC-GHS (Central Bank Digital Cedi)`);
        console.log(`📊 Reserve Amount: 60,000,000,000 CBDC-GHS`);
        console.log(`🏦 ABSA Ghana Split: 10% (as requested)`);
        
        console.log("\n📋 DEPLOYED CONTRACT ADDRESSES:");
        console.log("="*40);
        console.log(`KoreVault (Core):        ${vaultAddress}`);
        console.log(`KoreStable (CBDC-GHS):   ${koreStableAddress}`); 
        console.log(`SplitForwarder (10%):    ${splitForwarderAddress}`);
        
        console.log("\n💰 PAYMENT DISTRIBUTION (ABSA 10% SPLIT):");
        console.log("="*40);
        console.log(`Central Bank Ghana Reserve: 65%`);
        console.log(`ABSA Ghana Nostro Account:  10% ✅`);
        console.log(`Government Treasury:        20%`);
        console.log(`Operational Fund:           5%`);
        
        console.log("\n📊 DEPLOYMENT STATISTICS:");
        console.log("="*30);
        console.log(`Network:      ${network.name} (${network.chainId})`);
        console.log(`Deployer:     ${deployer.address}`);
        console.log(`Gas Used:     ${receipt.gasUsed.toString()}`);
        console.log(`ETH Cost:     ${ethers.formatEther(deploymentCost)} ETH`);
        console.log(`Final Balance: ${ethers.formatEther(finalBalance)} ETH`);
        
        console.log("\n🔗 ETHERSCAN VERIFICATION:");
        console.log("="*30);
        if (network.chainId === 1n) {
            console.log(`KoreVault: https://etherscan.io/address/${vaultAddress}`);
            console.log(`KoreStable: https://etherscan.io/address/${koreStableAddress}`);  
            console.log(`SplitForwarder: https://etherscan.io/address/${splitForwarderAddress}`);
        } else {
            console.log(`Testnet deployment - use appropriate explorer`);
        }
        
        console.log("\n📋 NEXT STEPS FOR PRODUCTION:");
        console.log("="*35);
        console.log(`1. ✅ Core vault system deployed successfully`);
        console.log(`2. 🔐 Update recipient addresses with real Bank of Ghana accounts`);
        console.log(`3. 🏦 Deploy banking integration contracts (ABSA Nostro, Escrow, etc.)`);
        console.log(`4. 🧪 Conduct end-to-end integration testing`);
        console.log(`5. 📋 Register with Bank of Ghana regulatory systems`);
        console.log(`6. 🛡️  Complete security audit and penetration testing`);
        console.log(`7. 🚀 Begin operational deployment with real banking connections`);
        console.log(`8. 📊 Set up monitoring and compliance reporting`);
        
        console.log("\n🌍 PRODUCTION ENVIRONMENT VARIABLES:");
        console.log("="*40);
        console.log(`export BOG_VAULT_ADDRESS="${vaultAddress}"`);
        console.log(`export BOG_VAULT_ID="${vaultId}"`);
        console.log(`export BOG_CBDC_ADDRESS="${koreStableAddress}"`);
        console.log(`export BOG_SPLIT_FORWARDER_ADDRESS="${splitForwarderAddress}"`);
        console.log(`export BOG_NETWORK="${network.name}"`);
        console.log(`export BOG_CHAIN_ID="${network.chainId}"`);
        console.log(`export BOG_DEPLOYMENT_BLOCK="${receipt.blockNumber}"`);
        
        return {
            success: true,
            network: network.name,
            chainId: network.chainId.toString(),
            vaultId,
            contracts: {
                vault: vaultAddress,
                cbdc: koreStableAddress,
                splitForwarder: splitForwarderAddress
            },
            cost: ethers.formatEther(deploymentCost),
            blockNumber: receipt.blockNumber
        };
        
    } catch (error) {
        console.error("\n❌ DEPLOYMENT FAILED:");
        console.error(error);
        
        if (error.message.includes("insufficient funds")) {
            console.log("\n💳 WALLET FUNDING REQUIRED:");
            console.log("   Send ETH to: 0x438372206cE93F3D7A7E7eF9Eb1B635D14B43524");
            console.log("   Minimum: 1 ETH for full deployment");
            console.log("   Recommended: 2 ETH for safety buffer");
        }
        
        throw error;
    }
}

main()
    .then((result) => {
        if (result.success) {
            console.log(`\n🎉 Central Bank Ghana blockchain infrastructure deployed to ${result.network}!`);
            console.log(`🏛️  Vault ID: ${result.vaultId}`);
            console.log(`⛽ Total cost: ${result.cost} ETH`);
        }
        process.exit(0);
    })
    .catch((error) => {
        console.error(`\n💥 Deployment failed: ${error.message}`);
        process.exit(1);
    });