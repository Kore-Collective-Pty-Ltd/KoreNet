#!/usr/bin/env node

/**
 * Management script for 2 x 5B Master Wallets
 * Provides utilities to manage both master wallet contracts
 */

const { ethers } = require("hardhat");
const fs = require('fs');
const path = require('path');

class DualMasterWalletManager {
    constructor() {
        this.wallet1 = null;
        this.wallet2 = null;
        this.signer = null;
        this.walletABI = [
            'function createWallet(string walletType)',
            'function mintMetadataToken(address to, string metadataJson) payable returns (uint256)',
            'function batchMintMetadataTokens(address to, string[] metadataJsonArray) payable returns (uint256[])',
            'function getTokenMetadata(uint256 tokenId) view returns (string)',
            'function getWalletInfo(address wallet) view returns (tuple(address owner, uint256 createdAt, uint256 tokenCount, bool isActive, string walletType))',
            'function getWalletTokens(address wallet) view returns (uint256[])',
            'function getContractStats() view returns (uint256, uint256, uint256, uint256, bool, bool)',
            'function setAuthorizedMinter(address minter, bool authorized)',
            'function setMintingFee(uint256 mintingFee, address feeRecipient)',
            'function togglePublicMint(bool enabled)',
            'function name() view returns (string)',
            'function symbol() view returns (string)',
            'function owner() view returns (address)',
            'function totalSupply() view returns (uint256)',
            'function balanceOf(address owner) view returns (uint256)'
        ];
    }

    async init(wallet1Address, wallet2Address) {
        console.log("🔧 Initializing Dual Master Wallet Manager...");
        
        const [signer] = await ethers.getSigners();
        this.signer = signer;
        
        this.wallet1 = new ethers.Contract(wallet1Address, this.walletABI, signer);
        this.wallet2 = new ethers.Contract(wallet2Address, this.walletABI, signer);
        
        console.log(`✅ Connected to Master Wallet #1: ${wallet1Address}`);
        console.log(`✅ Connected to Master Wallet #2: ${wallet2Address}`);
        console.log(`👤 Signer: ${signer.address}`);
    }

    async getSystemStats() {
        console.log("\n📊 Getting system statistics...");
        
        const stats1 = await this.wallet1.getContractStats();
        const stats2 = await this.wallet2.getContractStats();
        const name1 = await this.wallet1.name();
        const name2 = await this.wallet2.name();
        
        const systemStats = {
            wallet1: {
                name: name1,
                address: await this.wallet1.getAddress(),
                currentSupply: stats1[0].toString(),
                maxSupply: stats1[1].toString(),
                totalWallets: stats1[2].toString(),
                mintingFee: ethers.formatEther(stats1[3]),
                publicMintEnabled: stats1[4],
                paused: stats1[5]
            },
            wallet2: {
                name: name2,
                address: await this.wallet2.getAddress(),
                currentSupply: stats2[0].toString(),
                maxSupply: stats2[1].toString(),
                totalWallets: stats2[2].toString(),
                mintingFee: ethers.formatEther(stats2[3]),
                publicMintEnabled: stats2[4],
                paused: stats2[5]
            },
            combined: {
                totalCurrentSupply: (BigInt(stats1[0]) + BigInt(stats2[0])).toString(),
                totalMaxSupply: (BigInt(stats1[1]) + BigInt(stats2[1])).toString(),
                totalWallets: (BigInt(stats1[2]) + BigInt(stats2[2])).toString()
            }
        };
        
        return systemStats;
    }

    async displaySystemStats() {
        const stats = await this.getSystemStats();
        
        console.log("\n📈 Dual Master Wallet System Statistics:");
        console.log("==========================================");
        
        console.log(`\n🏦 ${stats.wallet1.name}:`);
        console.log(`   Address: ${stats.wallet1.address}`);
        console.log(`   Current Supply: ${parseInt(stats.wallet1.currentSupply).toLocaleString()} tokens`);
        console.log(`   Max Supply: ${parseInt(stats.wallet1.maxSupply).toLocaleString()} tokens`);
        console.log(`   Total Wallets: ${stats.wallet1.totalWallets}`);
        console.log(`   Minting Fee: ${stats.wallet1.mintingFee} ETH`);
        console.log(`   Public Mint: ${stats.wallet1.publicMintEnabled ? 'Enabled' : 'Disabled'}`);
        console.log(`   Status: ${stats.wallet1.paused ? 'Paused' : 'Active'}`);
        
        console.log(`\n🏦 ${stats.wallet2.name}:`);
        console.log(`   Address: ${stats.wallet2.address}`);
        console.log(`   Current Supply: ${parseInt(stats.wallet2.currentSupply).toLocaleString()} tokens`);
        console.log(`   Max Supply: ${parseInt(stats.wallet2.maxSupply).toLocaleString()} tokens`);
        console.log(`   Total Wallets: ${stats.wallet2.totalWallets}`);
        console.log(`   Minting Fee: ${stats.wallet2.mintingFee} ETH`);
        console.log(`   Public Mint: ${stats.wallet2.publicMintEnabled ? 'Enabled' : 'Disabled'}`);
        console.log(`   Status: ${stats.wallet2.paused ? 'Paused' : 'Active'}`);
        
        console.log(`\n🎯 Combined System Totals:`);
        console.log(`   Total Current Supply: ${parseInt(stats.combined.totalCurrentSupply).toLocaleString()} tokens`);
        console.log(`   Total Max Supply: ${parseInt(stats.combined.totalMaxSupply).toLocaleString()} tokens (10 billion)`);
        console.log(`   Total Wallets: ${stats.combined.totalWallets}`);
        
        const utilizationPercent = (parseInt(stats.combined.totalCurrentSupply) / parseInt(stats.combined.totalMaxSupply) * 100).toFixed(4);
        console.log(`   Utilization: ${utilizationPercent}%`);
        
        return stats;
    }

    async createWalletOnBoth(walletType = "standard") {
        console.log(`\n👥 Creating ${walletType} wallet on both master wallets...`);
        
        try {
            const tx1 = await this.wallet1.createWallet(walletType);
            console.log(`⏳ Creating wallet on Master Wallet #1... TX: ${tx1.hash}`);
            await tx1.wait();
            console.log(`✅ Wallet created on Master Wallet #1`);
            
            const tx2 = await this.wallet2.createWallet(walletType);
            console.log(`⏳ Creating wallet on Master Wallet #2... TX: ${tx2.hash}`);
            await tx2.wait();
            console.log(`✅ Wallet created on Master Wallet #2`);
            
            return {
                wallet1Tx: tx1.hash,
                wallet2Tx: tx2.hash,
                walletType
            };
        } catch (error) {
            console.error(`❌ Error creating wallets:`, error.message);
            throw error;
        }
    }

    async mintTokenOnWallet(walletNumber, to, metadataJson, mintingFee = "0.001") {
        console.log(`\n🪙 Minting metadata token on Master Wallet #${walletNumber}...`);
        
        const wallet = walletNumber === 1 ? this.wallet1 : this.wallet2;
        const feeWei = ethers.parseEther(mintingFee);
        
        try {
            const tx = await wallet.mintMetadataToken(to, metadataJson, { value: feeWei });
            console.log(`⏳ Minting token... TX: ${tx.hash}`);
            const receipt = await tx.wait();
            
            const tokenId = receipt.logs.find(log => log.topics[0] === ethers.id("MetadataTokenMinted(uint256,address,address,string)"))?.topics[1];
            
            console.log(`✅ Token minted successfully`);
            console.log(`   Token ID: ${tokenId ? parseInt(tokenId) : 'Unknown'}`);
            console.log(`   Transaction: ${tx.hash}`);
            
            return {
                tokenId: tokenId ? parseInt(tokenId) : null,
                transactionHash: tx.hash,
                walletNumber
            };
        } catch (error) {
            console.error(`❌ Error minting token:`, error.message);
            throw error;
        }
    }

    async batchMintOnWallet(walletNumber, to, metadataArray, mintingFee = "0.001") {
        console.log(`\n🪙 Batch minting ${metadataArray.length} tokens on Master Wallet #${walletNumber}...`);
        
        const wallet = walletNumber === 1 ? this.wallet1 : this.wallet2;
        const totalFee = ethers.parseEther((parseFloat(mintingFee) * metadataArray.length).toString());
        
        try {
            const tx = await wallet.batchMintMetadataTokens(to, metadataArray, { value: totalFee });
            console.log(`⏳ Batch minting tokens... TX: ${tx.hash}`);
            const receipt = await tx.wait();
            
            console.log(`✅ Batch mint completed successfully`);
            console.log(`   Tokens minted: ${metadataArray.length}`);
            console.log(`   Transaction: ${tx.hash}`);
            
            return {
                tokenCount: metadataArray.length,
                transactionHash: tx.hash,
                walletNumber
            };
        } catch (error) {
            console.error(`❌ Error batch minting tokens:`, error.message);
            throw error;
        }
    }

    generateSampleMetadata(count = 1) {
        const metadata = [];
        for (let i = 0; i < count; i++) {
            metadata.push(JSON.stringify({
                version: "1.0",
                type: "sample",
                timestamp: new Date().toISOString(),
                network: "korenet",
                sampleId: ethers.hexlify(ethers.randomBytes(16)),
                data: {
                    index: i + 1,
                    description: `Sample metadata token #${i + 1}`,
                    properties: {
                        category: "test",
                        rarity: "common"
                    }
                }
            }));
        }
        return metadata;
    }

    async saveReport(data, filename = null) {
        const timestamp = new Date().toISOString().replace(/[:.]/g, '-');
        const reportPath = path.join(__dirname, filename || `dual-wallet-report-${timestamp}.json`);
        fs.writeFileSync(reportPath, JSON.stringify(data, null, 2));
        console.log(`📄 Report saved to: ${reportPath}`);
        return reportPath;
    }
}

async function main() {
    console.log("🚀 Dual Master Wallet Management Tool");
    console.log("====================================");
    
    const deploymentReportPath = path.join(__dirname, 'dual-master-wallets-deployment.json');
    let wallet1Address, wallet2Address;
    
    if (fs.existsSync(deploymentReportPath)) {
        console.log("📄 Loading addresses from deployment report...");
        const deploymentData = JSON.parse(fs.readFileSync(deploymentReportPath, 'utf8'));
        wallet1Address = deploymentData.masterWallets[0].address;
        wallet2Address = deploymentData.masterWallets[1].address;
        console.log(`✅ Loaded addresses from deployment report`);
    } else {
        console.log("⚠️  No deployment report found. Please provide wallet addresses manually.");
        console.log("Usage: Set MASTER_WALLET_1_ADDRESS and MASTER_WALLET_2_ADDRESS environment variables");
        
        wallet1Address = process.env.MASTER_WALLET_1_ADDRESS;
        wallet2Address = process.env.MASTER_WALLET_2_ADDRESS;
        
        if (!wallet1Address || !wallet2Address) {
            console.error("❌ Missing wallet addresses. Please deploy wallets first or set environment variables.");
            process.exit(1);
        }
    }
    
    const manager = new DualMasterWalletManager();
    await manager.init(wallet1Address, wallet2Address);
    
    const stats = await manager.displaySystemStats();
    
    /*
    await manager.createWalletOnBoth("test");
    
    const sampleMetadata = manager.generateSampleMetadata(1)[0];
    
    await manager.mintTokenOnWallet(1, wallet1Address, sampleMetadata);
    
    await manager.mintTokenOnWallet(2, wallet2Address, sampleMetadata);
    
    const batchMetadata = manager.generateSampleMetadata(5);
    await manager.batchMintOnWallet(1, wallet1Address, batchMetadata);
    
    await manager.displaySystemStats();
    */
    
    await manager.saveReport(stats, 'current-system-stats.json');
    
    console.log("\n🎉 Management tool completed successfully!");
    console.log("\n📋 Available Operations:");
    console.log("- createWalletOnBoth(walletType)");
    console.log("- mintTokenOnWallet(walletNumber, to, metadataJson)");
    console.log("- batchMintOnWallet(walletNumber, to, metadataArray)");
    console.log("- displaySystemStats()");
    console.log("- generateSampleMetadata(count)");
    
    return stats;
}

if (require.main === module) {
    main().catch(console.error);
}

module.exports = { DualMasterWalletManager, main };
