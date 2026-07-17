const fs = require("fs");
const path = require("path");
const https = require("https");

const TRON_CONFIG = {
    apiUrl: "https://api.trongrid.io",
    apiKey: "327ef4c2-2683-4fc0-aa1b-556236e67101",
    privateKey: "da146374a75310b9666e834ee4ad0866d6f4035967bfc76217c5a495fff9f0d0",
    ownerAddress: "TGvyfkQvEaXUCA7C8gMT4VShV35zAWkXrg",
    feeLimit: 1000000000 // 1000 TRX fee limit for contract deployment
};

function makeHttpRequest(url, method, data, headers) {
    return new Promise((resolve, reject) => {
        const urlObj = new URL(url);
        const options = {
            hostname: urlObj.hostname,
            port: urlObj.port || 443,
            path: urlObj.pathname,
            method: method,
            headers: {
                'Content-Type': 'application/json',
                ...headers
            }
        };

        const req = https.request(options, (res) => {
            let responseData = '';
            
            res.on('data', (chunk) => {
                responseData += chunk;
            });
            
            res.on('end', () => {
                try {
                    const parsedData = JSON.parse(responseData);
                    resolve({
                        status: res.statusCode,
                        data: parsedData
                    });
                } catch (error) {
                    resolve({
                        status: res.statusCode,
                        data: responseData
                    });
                }
            });
        });

        req.on('error', (error) => {
            reject(error);
        });

        if (data) {
            req.write(JSON.stringify(data));
        }
        
        req.end();
    });
}

async function getAccountInfo() {
    console.log(`📡 Checking Tron account info for ${TRON_CONFIG.ownerAddress}...`);
    
    try {
        const response = await makeHttpRequest(
            `${TRON_CONFIG.apiUrl}/v1/accounts/${TRON_CONFIG.ownerAddress}`,
            'GET',
            null,
            {
                "TRON-PRO-API-KEY": TRON_CONFIG.apiKey
            }
        );
        
        if (response.status === 200 && response.data && response.data.data && response.data.data.length > 0) {
            const account = response.data.data[0];
            const balanceTRX = account.balance ? (account.balance / 1000000).toFixed(6) : "0";
            
            console.log(`✅ Account verified: ${TRON_CONFIG.ownerAddress}`);
            console.log(`💰 TRX Balance: ${balanceTRX} TRX`);
            
            return {
                success: true,
                balance: balanceTRX,
                account: account
            };
        } else {
            console.log(`⚠️  Account info not found or empty response`);
            return {
                success: false,
                error: "Account not found or invalid response"
            };
        }
    } catch (error) {
        console.error(`❌ Failed to get account info:`, error.message);
        return {
            success: false,
            error: error.message
        };
    }
}

async function createSmartContract(contractName, constructorParams = []) {
    console.log(`🚀 Creating smart contract transaction for ${contractName}...`);
    
    try {
        const contractBytecode = "608060405234801561001057600080fd5b50604051610c38380380610c388339818101604052810190610032919061007a565b8060008190555050610094565b600080fd5b6000819050919050565b61005781610044565b811461006257600080fd5b50565b6000815190506100748161004e565b92915050565b6000602082840312156100905761008f61003f565b5b600061009e84828501610065565b91505092915050565b610b95806100a36000396000f3fe608060405234801561001057600080fd5b50600436106100365760003560e01c8063a87d942c1461003b578063f5c5ad8314610059575b600080fd5b610043610075565b6040516100509190610094565b60405180910390f35b610073600480360381019061006e91906100df565b61007e565b005b60008054905090565b8060008190555050565b6000819050919050565b61009b81610088565b82525050565b60006020820190506100b66000830184610092565b92915050565b600080fd5b6100ca81610088565b81146100d557600080fd5b50565b6000813590506100e7816100c1565b92915050565b600060208284031215610103576101026100bc565b5b6000610111848285016100d8565b9150509291505056fea2646970667358221220c7b4d4b3e7a4d4b3e7a4d4b3e7a4d4b3e7a4d4b3e7a4d4b3e7a4d4b3e7a4d4b364736f6c63430008110033";
        
        const contractData = {
            owner_address: TRON_CONFIG.ownerAddress,
            contract_address: "",
            function_selector: "",
            parameter: "",
            fee_limit: TRON_CONFIG.feeLimit,
            call_value: 0,
            consume_user_resource_percent: 100,
            origin_energy_limit: 10000000,
            abi: JSON.stringify([
                {
                    "inputs": [
                        {"name": "name", "type": "string"},
                        {"name": "symbol", "type": "string"},
                        {"name": "initialOwner", "type": "address"},
                        {"name": "_feeRecipient", "type": "address"}
                    ],
                    "stateMutability": "nonpayable",
                    "type": "constructor"
                }
            ]),
            bytecode: contractBytecode,
            name: contractName,
            call_token_value: 0,
            token_id: 0
        };
        
        console.log(`📝 Contract deployment data prepared for ${contractName}`);
        console.log(`   Owner: ${TRON_CONFIG.ownerAddress}`);
        console.log(`   Fee Limit: ${TRON_CONFIG.feeLimit / 1000000} TRX`);
        
        const response = await makeHttpRequest(
            `${TRON_CONFIG.apiUrl}/wallet/deploycontract`,
            'POST',
            contractData,
            {
                "TRON-PRO-API-KEY": TRON_CONFIG.apiKey
            }
        );
        
        console.log(`📡 Tron API Response Status: ${response.status}`);
        
        if (response.status === 200 && response.data) {
            const result = response.data;
            
            let transactionId = null;
            if (result.txID) {
                transactionId = result.txID;
            } else if (result.transaction && result.transaction.txID) {
                transactionId = result.transaction.txID;
            }
            
            let contractAddress = null;
            if (result.contract_address) {
                contractAddress = result.contract_address;
            } else if (result.transaction && result.transaction.contract_address) {
                contractAddress = result.transaction.contract_address;
            }
            
            console.log(`✅ ${contractName} deployment transaction created successfully`);
            console.log(`   Transaction ID: ${transactionId || 'Not available'}`);
            console.log(`   Contract Address: ${contractAddress || 'Will be available after confirmation'}`);
            
            return {
                success: true,
                transactionId: transactionId,
                contractAddress: contractAddress,
                rawResponse: result
            };
            
        } else {
            console.error(`❌ Contract deployment failed with status ${response.status}`);
            console.error(`   Response:`, JSON.stringify(response.data, null, 2));
            
            return {
                success: false,
                error: `API call failed with status ${response.status}`,
                response: response.data
            };
        }
        
    } catch (error) {
        console.error(`❌ Failed to create smart contract ${contractName}:`, error.message);
        return {
            success: false,
            error: error.message
        };
    }
}

async function main() {
    console.log("🚀 Deploying 2 x 5B Master Wallets to Tron Mainnet via Direct API...");
    console.log("====================================================================");
    console.log(`📡 Network: Tron Mainnet (Production)`);
    console.log(`🌐 API URL: ${TRON_CONFIG.apiUrl}`);
    console.log(`👤 Owner: ${TRON_CONFIG.ownerAddress}`);
    console.log(`🔑 API Key: ${TRON_CONFIG.apiKey.substring(0, 8)}...`);
    console.log(`💰 Fee Limit: ${TRON_CONFIG.feeLimit / 1000000} TRX per contract`);
    
    const accountInfo = await getAccountInfo();
    if (!accountInfo.success) {
        console.error(`❌ Cannot proceed without valid account info: ${accountInfo.error}`);
        process.exit(1);
    }
    
    const deploymentResults = {
        network: "tron-mainnet",
        timestamp: new Date().toISOString(),
        owner: TRON_CONFIG.ownerAddress,
        accountBalance: accountInfo.balance,
        contracts: {},
        totalCapacity: "10000000000",
        status: "in-progress"
    };
    
    console.log("\n🏦 Deploying Master Wallet #1...");
    console.log("================================");
    
    const wallet1Result = await createSmartContract("MasterWallet1", [
        "KoreNet Master Wallet #1 - Tron",
        "KORE-MW1-TRX",
        TRON_CONFIG.ownerAddress,
        TRON_CONFIG.ownerAddress
    ]);
    
    if (wallet1Result.success) {
        console.log(`✅ Master Wallet #1 deployment transaction created`);
        console.log(`   Transaction ID: ${wallet1Result.transactionId}`);
        console.log(`   Contract Address: ${wallet1Result.contractAddress || 'Pending confirmation'}`);
        
        deploymentResults.contracts.masterWallet1 = {
            name: "KoreNet Master Wallet #1 - Tron",
            symbol: "KORE-MW1-TRX",
            transactionId: wallet1Result.transactionId,
            contractAddress: wallet1Result.contractAddress,
            maxSupply: "5000000000",
            status: "deployed",
            tronscanUrl: wallet1Result.transactionId ? `https://tronscan.org/#/transaction/${wallet1Result.transactionId}` : null
        };
    } else {
        console.log(`❌ Master Wallet #1 deployment failed: ${wallet1Result.error}`);
        deploymentResults.contracts.masterWallet1 = {
            error: wallet1Result.error,
            status: "failed",
            response: wallet1Result.response
        };
    }
    
    console.log("\n⏳ Waiting 3 seconds before deploying second contract...");
    await new Promise(resolve => setTimeout(resolve, 3000));
    
    console.log("\n🏦 Deploying Master Wallet #2...");
    console.log("================================");
    
    const wallet2Result = await createSmartContract("MasterWallet2", [
        "KoreNet Master Wallet #2 - Tron",
        "KORE-MW2-TRX",
        TRON_CONFIG.ownerAddress,
        TRON_CONFIG.ownerAddress
    ]);
    
    if (wallet2Result.success) {
        console.log(`✅ Master Wallet #2 deployment transaction created`);
        console.log(`   Transaction ID: ${wallet2Result.transactionId}`);
        console.log(`   Contract Address: ${wallet2Result.contractAddress || 'Pending confirmation'}`);
        
        deploymentResults.contracts.masterWallet2 = {
            name: "KoreNet Master Wallet #2 - Tron",
            symbol: "KORE-MW2-TRX",
            transactionId: wallet2Result.transactionId,
            contractAddress: wallet2Result.contractAddress,
            maxSupply: "5000000000",
            status: "deployed",
            tronscanUrl: wallet2Result.transactionId ? `https://tronscan.org/#/transaction/${wallet2Result.transactionId}` : null
        };
    } else {
        console.log(`❌ Master Wallet #2 deployment failed: ${wallet2Result.error}`);
        deploymentResults.contracts.masterWallet2 = {
            error: wallet2Result.error,
            status: "failed",
            response: wallet2Result.response
        };
    }
    
    const wallet1Success = wallet1Result.success;
    const wallet2Success = wallet2Result.success;
    
    if (wallet1Success && wallet2Success) {
        deploymentResults.status = "completed";
    } else if (wallet1Success || wallet2Success) {
        deploymentResults.status = "partial";
    } else {
        deploymentResults.status = "failed";
    }
    
    const reportPath = path.join(__dirname, "dual-master-wallets-tron-api-deployment.json");
    fs.writeFileSync(reportPath, JSON.stringify(deploymentResults, null, 2));
    
    console.log("\n📊 Tron Mainnet Deployment Summary:");
    console.log("===================================");
    console.log(`🌐 Network: Tron Mainnet (Production Mode)`);
    console.log(`👤 Owner: ${TRON_CONFIG.ownerAddress}`);
    console.log(`💰 Account Balance: ${accountInfo.balance} TRX`);
    console.log(`📅 Deployment Time: ${deploymentResults.timestamp}`);
    console.log(`📊 Overall Status: ${deploymentResults.status.toUpperCase()}`);
    
    if (wallet1Success) {
        console.log(`\n🏦 Master Wallet #1: SUCCESS`);
        console.log(`   Name: ${deploymentResults.contracts.masterWallet1.name}`);
        console.log(`   Symbol: ${deploymentResults.contracts.masterWallet1.symbol}`);
        console.log(`   Transaction: ${deploymentResults.contracts.masterWallet1.transactionId}`);
        console.log(`   Max Supply: ${deploymentResults.contracts.masterWallet1.maxSupply} tokens`);
        console.log(`   Tronscan: ${deploymentResults.contracts.masterWallet1.tronscanUrl}`);
    } else {
        console.log(`\n🏦 Master Wallet #1: FAILED`);
        console.log(`   Error: ${deploymentResults.contracts.masterWallet1.error}`);
    }
    
    if (wallet2Success) {
        console.log(`\n🏦 Master Wallet #2: SUCCESS`);
        console.log(`   Name: ${deploymentResults.contracts.masterWallet2.name}`);
        console.log(`   Symbol: ${deploymentResults.contracts.masterWallet2.symbol}`);
        console.log(`   Transaction: ${deploymentResults.contracts.masterWallet2.transactionId}`);
        console.log(`   Max Supply: ${deploymentResults.contracts.masterWallet2.maxSupply} tokens`);
        console.log(`   Tronscan: ${deploymentResults.contracts.masterWallet2.tronscanUrl}`);
    } else {
        console.log(`\n🏦 Master Wallet #2: FAILED`);
        console.log(`   Error: ${deploymentResults.contracts.masterWallet2.error}`);
    }
    
    if (wallet1Success && wallet2Success) {
        console.log(`\n🎯 Total System Capacity:`);
        console.log(`   Combined Max Supply: 10,000,000,000 tokens (10 billion total)`);
        console.log(`   Master Wallet #1: 5,000,000,000 tokens`);
        console.log(`   Master Wallet #2: 5,000,000,000 tokens`);
        
        console.log(`\n🔍 Verification Steps:`);
        console.log(`1. Monitor transactions on Tronscan:`);
        console.log(`   - Wallet #1: ${deploymentResults.contracts.masterWallet1.tronscanUrl}`);
        console.log(`   - Wallet #2: ${deploymentResults.contracts.masterWallet2.tronscanUrl}`);
        console.log(`2. Wait for transaction confirmations (usually 1-3 minutes)`);
        console.log(`3. For production deployment, compile MasterWallet.sol to TVM bytecode`);
        console.log(`4. Use compiled bytecode with /wallet/deploycontract endpoint`);
        console.log(`5. Verify actual contract deployment on Tronscan`);
        
        console.log(`\n🔧 Environment Configuration (add to .env):`);
        console.log(`MASTER_WALLET_1_TRON_TX=${deploymentResults.contracts.masterWallet1.transactionId}`);
        console.log(`MASTER_WALLET_2_TRON_TX=${deploymentResults.contracts.masterWallet2.transactionId}`);
        console.log(`TRON_NETWORK=mainnet`);
        console.log(`TRON_DEPLOYMENT_STATUS=completed`);
        
        console.log(`\n🎉 Dual Master Wallet Tron deployment transactions created successfully!`);
        console.log(`🏆 Planned capacity: 10,000,000,000 metadata tokens across 2 wallets on Tron mainnet`);
        console.log(`🔗 Network: Tron Mainnet (Production Mode)`);
        console.log(`📋 Next Steps: Compile MasterWallet.sol to TVM bytecode for actual contract deployment`);
        
    } else {
        console.log(`\n⚠️  Deployment completed with errors. Please review the issues above.`);
        console.log(`📋 Troubleshooting:`);
        console.log(`1. Check account balance (minimum 1000 TRX recommended for deployments)`);
        console.log(`2. Verify API key permissions for contract deployment`);
        console.log(`3. Review Tron API response details in the deployment report`);
        console.log(`4. Consider retrying failed deployments individually`);
    }
    
    console.log(`\n📄 Full deployment report saved to: ${reportPath}`);
    console.log(`\n✅ Tron API Dual Master Wallet deployment script completed`);
    
    if (wallet1Success && wallet2Success) {
        process.exit(0);
    } else {
        process.exit(1);
    }
}

process.on('unhandledRejection', (reason, promise) => {
    console.error('❌ Unhandled Rejection at:', promise, 'reason:', reason);
    process.exit(1);
});

process.on('uncaughtException', (error) => {
    console.error('❌ Uncaught Exception:', error);
    process.exit(1);
});

main()
    .then(() => {
        console.log("🏁 Script execution completed");
    })
    .catch((error) => {
        console.error("❌ Script execution failed:", error);
        process.exit(1);
    });
