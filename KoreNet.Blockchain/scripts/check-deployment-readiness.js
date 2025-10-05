const { ethers } = require("hardhat");

/**
 * Pre-deployment verification script
 * Checks wallet balance, network connectivity, and contract readiness
 */
async function main() {
    console.log("🔍 KoreNet Deployment Readiness Check");
    console.log("="*50);
    
    try {
        // Network connection check
        const network = await ethers.provider.getNetwork();
        console.log(`📡 Network: ${network.name} (Chain ID: ${network.chainId})`);
        
        // Get deployer account
        const [deployer] = await ethers.getSigners();
        console.log(`👤 Deployer: ${deployer.address}`);
        
        // Check balance
        const balance = await ethers.provider.getBalance(deployer.address);
        const balanceEth = ethers.formatEther(balance);
        console.log(`💰 Balance: ${balanceEth} ETH`);
        
        // Estimate deployment costs
        const estimatedGasForBasicVault = 2000000n; // ~2M gas for vault system
        const currentGasPrice = (await ethers.provider.getFeeData()).gasPrice;
        const estimatedCost = (estimatedGasForBasicVault * currentGasPrice) / BigInt(1e18);
        
        console.log(`⛽ Current Gas Price: ${ethers.formatUnits(currentGasPrice, "gwei")} gwei`);
        console.log(`📊 Estimated Deployment Cost: ~${estimatedCost} ETH (basic vault only)`);
        
        // Balance adequacy check
        const isBalanceAdequate = balance > (estimatedGasForBasicVault * currentGasPrice * 2n); // 2x buffer
        console.log(`✅ Balance Adequate: ${isBalanceAdequate ? "YES" : "NO"}`);
        
        if (!isBalanceAdequate) {
            console.log(`⚠️  WARNING: Insufficient balance for deployment`);
            console.log(`   Required: ~${estimatedCost * 2n} ETH (with 2x buffer)`);
            console.log(`   Current: ${balanceEth} ETH`);
            console.log(`   Deficit: ~${estimatedCost * 2n - BigInt(balanceEth)} ETH`);
        }
        
        // Check contract factories
        console.log("\n🏗️  Contract Factory Check:");
        const contracts = ["KoreVault", "KoreStable", "SplitForwarder"];
        for (const contractName of contracts) {
            try {
                const factory = await ethers.getContractFactory(contractName);
                console.log(`   ✅ ${contractName}: Ready`);
            } catch (error) {
                console.log(`   ❌ ${contractName}: Error - ${error.message}`);
            }
        }
        
        // Advanced contracts check (may have compilation issues)
        console.log("\n🏦 Banking Integration Contracts Check:");
        const bankingContracts = [
            "ABSANostroConnector",
            "CentralBankEscrowSystem", 
            "LedgerSynchronizationSystem",
            "RegulatoryRegistrationSystem"
        ];
        
        for (const contractName of bankingContracts) {
            try {
                const factory = await ethers.getContractFactory(contractName);
                console.log(`   ✅ ${contractName}: Ready`);
            } catch (error) {
                console.log(`   ⚠️  ${contractName}: Compilation Issue - ${error.message.substring(0, 100)}...`);
            }
        }
        
        console.log("\n📋 Deployment Strategy Recommendations:");
        console.log("="*50);
        
        if (network.chainId === 1n) { // Mainnet
            console.log("🌍 MAINNET DEPLOYMENT MODE");
            if (isBalanceAdequate) {
                console.log("✅ Ready for production deployment");
                console.log("📝 Recommended: Deploy core vault system first");
                console.log("📝 Then: Deploy banking integration contracts separately");
            } else {
                console.log("❌ Fund wallet before mainnet deployment");
                console.log(`💳 Send ~${estimatedCost * 2n} ETH to: ${deployer.address}`);
            }
        } else if (network.chainId === 1337n) { // Local
            console.log("🏠 LOCAL TESTING MODE");
            console.log("✅ Perfect for testing - unlimited ETH available");
            console.log("📝 Test all contracts thoroughly before mainnet");
        } else {
            console.log("🧪 TESTNET MODE");  
            console.log("✅ Good for final testing before mainnet");
            console.log("📝 Get testnet ETH from faucets if needed");
        }
        
        return {
            network: network.name,
            chainId: network.chainId.toString(),
            deployer: deployer.address,
            balance: balanceEth,
            gasPrice: ethers.formatUnits(currentGasPrice, "gwei"),
            estimatedCost: estimatedCost.toString(),
            isReady: isBalanceAdequate && network.chainId === 1n,
            recommendations: isBalanceAdequate ? "Deploy core vault first" : "Fund wallet before deployment"
        };
        
    } catch (error) {
        console.error("❌ Pre-deployment check failed:");
        console.error(error);
        throw error;
    }
}

main()
    .then((result) => {
        console.log(`\n${result.isReady ? "🚀" : "⏳"} Deployment Status: ${result.isReady ? "READY" : "BLOCKED"}`);
        process.exit(0);
    })
    .catch((error) => {
        console.error("💥 Check failed:", error.message);
        process.exit(1);
    });