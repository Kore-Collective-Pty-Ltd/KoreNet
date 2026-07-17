const hre = require("hardhat");
const fs = require("fs");
const path = require("path");

async function main() {
    console.log("🚀 Deploying 2 x 5B Master Wallets to Tron Mainnet...");
    console.log("====================================================");
    
    const network = hre.network.name;
    const chainId = hre.network.config.chainId;
    
    console.log(`📡 Network: ${network} (${chainId})`);
    
    const [deployer] = await hre.ethers.getSigners();
    const deployerAddress = await deployer.getAddress();
    const balance = await hre.ethers.provider.getBalance(deployerAddress);
    
    console.log(`👤 Deployer: ${deployerAddress}`);
    console.log(`💰 Balance: ${hre.ethers.utils.formatEther(balance)} TRX`);
    
    const config = {
        wallet1: {
            name: "KoreNet Master Wallet #1 - Tron",
            symbol: "KORE-MW1-TRX",
            feeRecipient: deployerAddress
        },
        wallet2: {
            name: "KoreNet Master Wallet #2 - Tron", 
            symbol: "KORE-MW2-TRX",
            feeRecipient: deployerAddress
        },
        mintingFee: hre.ethers.utils.parseEther("1"), // 1 TRX minting fee
        maxSupply: "5000000000" // 5 billion tokens per wallet
    };
    
    console.log(`⛽ Gas Price: ${hre.ethers.utils.formatUnits(hre.network.config.gasPrice || 420000000000, "gwei")} gwei`);
    
    console.log("\n🏦 Deploying Master Wallet #1 (5B capacity)...");
    const MasterWallet1 = await hre.ethers.getContractFactory("MasterWallet");
    const masterWallet1 = await MasterWallet1.deploy(
        config.wallet1.name,
        config.wallet1.symbol,
        deployerAddress,
        config.wallet1.feeRecipient,
        {
            gasLimit: 8000000, // Higher gas limit for Tron
            gasPrice: hre.network.config.gasPrice || 420000000000
        }
    );
    
    await masterWallet1.deployed();
    console.log(`✅ Master Wallet #1 deployed at: ${masterWallet1.address}`);
    
    console.log("⚙️ Configuring Master Wallet #1...");
    
    const setFee1Tx = await masterWallet1.setMintingFee(config.mintingFee, {
        gasLimit: 200000,
        gasPrice: hre.network.config.gasPrice || 420000000000
    });
    await setFee1Tx.wait();
    
    // Enable public minting
    const enablePublic1Tx = await masterWallet1.setPublicMintingEnabled(true, {
        gasLimit: 200000,
        gasPrice: hre.network.config.gasPrice || 420000000000
    });
    await enablePublic1Tx.wait();
    
    const addMinter1Tx = await masterWallet1.addAuthorizedMinter(deployerAddress, {
        gasLimit: 200000,
        gasPrice: hre.network.config.gasPrice || 420000000000
    });
    await addMinter1Tx.wait();
    
    console.log("✅ Master Wallet #1 configured");
    
    console.log("\n🏦 Deploying Master Wallet #2 (5B capacity)...");
    const MasterWallet2 = await hre.ethers.getContractFactory("MasterWallet");
    const masterWallet2 = await MasterWallet2.deploy(
        config.wallet2.name,
        config.wallet2.symbol,
        deployerAddress,
        config.wallet2.feeRecipient,
        {
            gasLimit: 8000000, // Higher gas limit for Tron
            gasPrice: hre.network.config.gasPrice || 420000000000
        }
    );
    
    await masterWallet2.deployed();
    console.log(`✅ Master Wallet #2 deployed at: ${masterWallet2.address}`);
    
    console.log("⚙️ Configuring Master Wallet #2...");
    
    const setFee2Tx = await masterWallet2.setMintingFee(config.mintingFee, {
        gasLimit: 200000,
        gasPrice: hre.network.config.gasPrice || 420000000000
    });
    await setFee2Tx.wait();
    
    // Enable public minting
    const enablePublic2Tx = await masterWallet2.setPublicMintingEnabled(true, {
        gasLimit: 200000,
        gasPrice: hre.network.config.gasPrice || 420000000000
    });
    await enablePublic2Tx.wait();
    
    const addMinter2Tx = await masterWallet2.addAuthorizedMinter(deployerAddress, {
        gasLimit: 200000,
        gasPrice: hre.network.config.gasPrice || 420000000000
    });
    await addMinter2Tx.wait();
    
    console.log("✅ Master Wallet #2 configured");
    
    const stats1 = await masterWallet1.getContractStats();
    const stats2 = await masterWallet2.getContractStats();
    
    const deploymentReport = {
        network: network,
        chainId: chainId,
        timestamp: new Date().toISOString(),
        deployer: deployerAddress,
        deployerBalance: hre.ethers.utils.formatEther(balance),
        contracts: {
            masterWallet1: {
                address: masterWallet1.address,
                name: config.wallet1.name,
                symbol: config.wallet1.symbol,
                maxSupply: config.maxSupply,
                currentSupply: stats1.currentSupply.toString(),
                totalWallets: stats1.totalWallets.toString(),
                mintingFee: hre.ethers.utils.formatEther(stats1.mintingFee),
                publicMintEnabled: stats1.publicMintEnabled,
                contractPaused: stats1.contractPaused
            },
            masterWallet2: {
                address: masterWallet2.address,
                name: config.wallet2.name,
                symbol: config.wallet2.symbol,
                maxSupply: config.maxSupply,
                currentSupply: stats2.currentSupply.toString(),
                totalWallets: stats2.totalWallets.toString(),
                mintingFee: hre.ethers.utils.formatEther(stats2.mintingFee),
                publicMintEnabled: stats2.publicMintEnabled,
                contractPaused: stats2.contractPaused
            }
        },
        totalSystemCapacity: "10000000000",
        verification: {
            tronscanUrl1: `https://tronscan.org/#/contract/${masterWallet1.address}`,
            tronscanUrl2: `https://tronscan.org/#/contract/${masterWallet2.address}`
        }
    };
    
    const reportPath = path.join(__dirname, "dual-master-wallets-tron-deployment.json");
    fs.writeFileSync(reportPath, JSON.stringify(deploymentReport, null, 2));
    
    console.log("\n📊 Tron Mainnet Deployment Summary:");
    console.log("===============================");
    console.log(`🏦 Master Wallet #1: ${masterWallet1.address}`);
    console.log(`🏦 Master Wallet #2: ${masterWallet2.address}`);
    console.log(`🌐 Network: ${network} (${chainId})`);
    console.log(`👤 Owner: ${deployerAddress}`);
    
    console.log(`\n💰 Master Wallet #1 Configuration:`);
    console.log(`   Name: ${config.wallet1.name}`);
    console.log(`   Symbol: ${config.wallet1.symbol}`);
    console.log(`   Address: ${masterWallet1.address}`);
    console.log(`   Max Supply: ${parseInt(config.maxSupply).toLocaleString()} tokens (5 billion)`);
    console.log(`   Current Supply: ${stats1.currentSupply.toString()} tokens`);
    console.log(`   Total Wallets: ${stats1.totalWallets.toString()}`);
    console.log(`   Minting Fee: ${hre.ethers.utils.formatEther(stats1.mintingFee)} TRX`);
    console.log(`   Public Mint: ${stats1.publicMintEnabled ? 'Enabled' : 'Disabled'}`);
    
    console.log(`\n💰 Master Wallet #2 Configuration:`);
    console.log(`   Name: ${config.wallet2.name}`);
    console.log(`   Symbol: ${config.wallet2.symbol}`);
    console.log(`   Address: ${masterWallet2.address}`);
    console.log(`   Max Supply: ${parseInt(config.maxSupply).toLocaleString()} tokens (5 billion)`);
    console.log(`   Current Supply: ${stats2.currentSupply.toString()} tokens`);
    console.log(`   Total Wallets: ${stats2.totalWallets.toString()}`);
    console.log(`   Minting Fee: ${hre.ethers.utils.formatEther(stats2.mintingFee)} TRX`);
    console.log(`   Public Mint: ${stats2.publicMintEnabled ? 'Enabled' : 'Disabled'}`);
    
    console.log(`\n🎯 Total System Capacity:`);
    console.log(`   Combined Max Supply: 10,000,000,000 tokens (10 billion total)`);
    console.log(`   Master Wallet #1: 5,000,000,000 tokens`);
    console.log(`   Master Wallet #2: 5,000,000,000 tokens`);
    
    console.log(`\n📄 Deployment report saved to: ${reportPath}`);
    
    console.log(`\n🔧 Environment Configuration:`);
    console.log(`Add these to your .env file:`);
    console.log(`===============================`);
    console.log(`MASTER_WALLET_1_TRON_ADDRESS=${masterWallet1.address}`);
    console.log(`MASTER_WALLET_2_TRON_ADDRESS=${masterWallet2.address}`);
    console.log(`TRON_NETWORK_NAME=${network}`);
    console.log(`TRON_CHAIN_ID=${chainId}`);
    
    console.log(`\n🔍 Verification:`);
    console.log(`1. View Master Wallet #1 on Tronscan: https://tronscan.org/#/contract/${masterWallet1.address}`);
    console.log(`2. View Master Wallet #2 on Tronscan: https://tronscan.org/#/contract/${masterWallet2.address}`);
    console.log(`3. Verify contract source code on Tronscan`);
    console.log(`4. Test metadata token minting on both wallets`);
    console.log(`5. Configure KoreNet services with Tron wallet addresses`);
    
    console.log(`\n📋 Next Steps:`);
    console.log(`1. Verify both contracts on Tronscan block explorer`);
    console.log(`2. Transfer ownership to Gnosis Safe multisig (if available on Tron)`);
    console.log(`3. Configure KoreNet Tron services with both wallet addresses`);
    console.log(`4. Test metadata token minting on both wallets`);
    console.log(`5. Set up monitoring for both wallet contracts`);
    console.log(`6. Configure load balancing between the two wallets`);
    console.log(`7. Test 10B combined metadata tokenization capacity`);
    console.log(`8. Integrate with existing Tron validator services`);
    
    console.log(`\n🎉 Dual Master Wallet Tron deployment completed successfully!`);
    console.log(`🏆 Total capacity: 10,000,000,000 metadata tokens across 2 wallets on Tron mainnet`);
    console.log(`🔗 Network: Tron Mainnet (Production Mode)`);
    
    console.log(`\n✅ Tron Mainnet Dual Master Wallet deployment script completed`);
}

main()
    .then(() => process.exit(0))
    .catch((error) => {
        console.error("❌ Deployment failed:", error);
        process.exit(1);
    });
