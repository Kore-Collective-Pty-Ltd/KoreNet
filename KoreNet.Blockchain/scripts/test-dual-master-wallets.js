#!/usr/bin/env node

/**
 * Test script for 2 x 5B Master Wallets
 * Comprehensive testing of both master wallet contracts
 */

const { ethers } = require("hardhat");
const { DualMasterWalletManager } = require('./manage-dual-master-wallets');
const fs = require('fs');
const path = require('path');

async function runComprehensiveTests() {
    console.log("🧪 Running Comprehensive Tests for Dual Master Wallets");
    console.log("======================================================");
    
    const deploymentReportPath = path.join(__dirname, 'dual-master-wallets-deployment.json');
    if (!fs.existsSync(deploymentReportPath)) {
        console.error("❌ Deployment report not found. Please deploy wallets first.");
        process.exit(1);
    }
    
    const deploymentData = JSON.parse(fs.readFileSync(deploymentReportPath, 'utf8'));
    const wallet1Address = deploymentData.masterWallets[0].address;
    const wallet2Address = deploymentData.masterWallets[1].address;
    
    console.log(`🏦 Testing Master Wallet #1: ${wallet1Address}`);
    console.log(`🏦 Testing Master Wallet #2: ${wallet2Address}`);
    
    const manager = new DualMasterWalletManager();
    await manager.init(wallet1Address, wallet2Address);
    
    const testResults = {
        timestamp: new Date().toISOString(),
        wallet1Address,
        wallet2Address,
        tests: []
    };
    
    console.log("\n📋 Test 1: Basic Contract Information");
    try {
        const stats = await manager.getSystemStats();
        
        console.log(`✅ Master Wallet #1 max supply: ${parseInt(stats.wallet1.maxSupply).toLocaleString()}`);
        console.log(`✅ Master Wallet #2 max supply: ${parseInt(stats.wallet2.maxSupply).toLocaleString()}`);
        console.log(`✅ Combined max supply: ${parseInt(stats.combined.totalMaxSupply).toLocaleString()}`);
        
        testResults.tests.push({
            name: "Basic Contract Information",
            status: "PASSED",
            details: {
                wallet1MaxSupply: stats.wallet1.maxSupply,
                wallet2MaxSupply: stats.wallet2.maxSupply,
                combinedMaxSupply: stats.combined.totalMaxSupply
            }
        });
    } catch (error) {
        console.error(`❌ Test 1 failed: ${error.message}`);
        testResults.tests.push({
            name: "Basic Contract Information",
            status: "FAILED",
            error: error.message
        });
    }
    
    console.log("\n📋 Test 2: Wallet Creation on Both Contracts");
    try {
        const [signer] = await ethers.getSigners();
        const result = await manager.createWalletOnBoth("test-wallet");
        
        console.log(`✅ Wallet created on both contracts`);
        console.log(`   Wallet #1 TX: ${result.wallet1Tx}`);
        console.log(`   Wallet #2 TX: ${result.wallet2Tx}`);
        
        testResults.tests.push({
            name: "Wallet Creation",
            status: "PASSED",
            details: result
        });
    } catch (error) {
        console.error(`❌ Test 2 failed: ${error.message}`);
        testResults.tests.push({
            name: "Wallet Creation",
            status: "FAILED",
            error: error.message
        });
    }
    
    console.log("\n📋 Test 3: Single Token Minting on Master Wallet #1");
    try {
        const [signer] = await ethers.getSigners();
        const sampleMetadata = manager.generateSampleMetadata(1)[0];
        
        const result = await manager.mintTokenOnWallet(1, signer.address, sampleMetadata);
        
        console.log(`✅ Token minted on Master Wallet #1`);
        console.log(`   Token ID: ${result.tokenId}`);
        console.log(`   Transaction: ${result.transactionHash}`);
        
        testResults.tests.push({
            name: "Single Token Minting - Wallet 1",
            status: "PASSED",
            details: result
        });
    } catch (error) {
        console.error(`❌ Test 3 failed: ${error.message}`);
        testResults.tests.push({
            name: "Single Token Minting - Wallet 1",
            status: "FAILED",
            error: error.message
        });
    }
    
    console.log("\n📋 Test 4: Single Token Minting on Master Wallet #2");
    try {
        const [signer] = await ethers.getSigners();
        const sampleMetadata = manager.generateSampleMetadata(1)[0];
        
        const result = await manager.mintTokenOnWallet(2, signer.address, sampleMetadata);
        
        console.log(`✅ Token minted on Master Wallet #2`);
        console.log(`   Token ID: ${result.tokenId}`);
        console.log(`   Transaction: ${result.transactionHash}`);
        
        testResults.tests.push({
            name: "Single Token Minting - Wallet 2",
            status: "PASSED",
            details: result
        });
    } catch (error) {
        console.error(`❌ Test 4 failed: ${error.message}`);
        testResults.tests.push({
            name: "Single Token Minting - Wallet 2",
            status: "FAILED",
            error: error.message
        });
    }
    
    console.log("\n📋 Test 5: Batch Minting on Master Wallet #1");
    try {
        const [signer] = await ethers.getSigners();
        const batchMetadata = manager.generateSampleMetadata(10);
        
        const result = await manager.batchMintOnWallet(1, signer.address, batchMetadata);
        
        console.log(`✅ Batch minted ${result.tokenCount} tokens on Master Wallet #1`);
        console.log(`   Transaction: ${result.transactionHash}`);
        
        testResults.tests.push({
            name: "Batch Minting - Wallet 1",
            status: "PASSED",
            details: result
        });
    } catch (error) {
        console.error(`❌ Test 5 failed: ${error.message}`);
        testResults.tests.push({
            name: "Batch Minting - Wallet 1",
            status: "FAILED",
            error: error.message
        });
    }
    
    console.log("\n📋 Test 6: Batch Minting on Master Wallet #2");
    try {
        const [signer] = await ethers.getSigners();
        const batchMetadata = manager.generateSampleMetadata(10);
        
        const result = await manager.batchMintOnWallet(2, signer.address, batchMetadata);
        
        console.log(`✅ Batch minted ${result.tokenCount} tokens on Master Wallet #2`);
        console.log(`   Transaction: ${result.transactionHash}`);
        
        testResults.tests.push({
            name: "Batch Minting - Wallet 2",
            status: "PASSED",
            details: result
        });
    } catch (error) {
        console.error(`❌ Test 6 failed: ${error.message}`);
        testResults.tests.push({
            name: "Batch Minting - Wallet 2",
            status: "FAILED",
            error: error.message
        });
    }
    
    console.log("\n📋 Test 7: Final System Statistics");
    try {
        const finalStats = await manager.displaySystemStats();
        
        testResults.tests.push({
            name: "Final System Statistics",
            status: "PASSED",
            details: finalStats
        });
    } catch (error) {
        console.error(`❌ Test 7 failed: ${error.message}`);
        testResults.tests.push({
            name: "Final System Statistics",
            status: "FAILED",
            error: error.message
        });
    }
    
    const passedTests = testResults.tests.filter(test => test.status === "PASSED").length;
    const totalTests = testResults.tests.length;
    
    console.log("\n📊 Test Summary:");
    console.log("=================");
    console.log(`✅ Passed: ${passedTests}/${totalTests} tests`);
    console.log(`❌ Failed: ${totalTests - passedTests}/${totalTests} tests`);
    
    if (passedTests === totalTests) {
        console.log("🎉 All tests passed! Dual Master Wallet system is working correctly.");
    } else {
        console.log("⚠️  Some tests failed. Please review the test results.");
    }
    
    const reportPath = await manager.saveReport(testResults, 'dual-wallet-test-results.json');
    
    return testResults;
}

async function main() {
    try {
        const results = await runComprehensiveTests();
        
        const passedTests = results.tests.filter(test => test.status === "PASSED").length;
        const totalTests = results.tests.length;
        
        if (passedTests === totalTests) {
            console.log("\n✅ Test suite completed successfully!");
            process.exit(0);
        } else {
            console.log("\n❌ Test suite completed with failures!");
            process.exit(1);
        }
    } catch (error) {
        console.error("\n❌ Test suite failed:", error);
        process.exit(1);
    }
}

if (require.main === module) {
    main().catch(console.error);
}

module.exports = { runComprehensiveTests };
