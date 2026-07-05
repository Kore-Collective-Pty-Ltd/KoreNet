const { ethers } = require("hardhat");

/**
 * ETH Transfer Script
 * Transfers ETH from deployer wallet to specified recipient
 */
async function main() {
    console.log("💸 KoreNet ETH Transfer Utility");
    console.log("="*50);
    
    // Transfer parameters
    const recipientAddress = "0x66eeb748977daaf8d8ff84fa558aa9fc4fecdc7b";
    const transferAmount = "5"; // 5 ETH
    
    console.log(`📤 Recipient: ${recipientAddress}`);
    console.log(`💰 Amount: ${transferAmount} ETH`);
    console.log("="*50);
    
    try {
        // Get network and deployer info
        const [deployer] = await ethers.getSigners();
        const network = await ethers.provider.getNetwork();
        
        console.log(`📡 Network: ${network.name} (Chain ID: ${network.chainId})`);
        console.log(`👤 Sender: ${deployer.address}`);
        
        // Check current balance
        const currentBalance = await ethers.provider.getBalance(deployer.address);
        const currentBalanceEth = ethers.formatEther(currentBalance);
        
        console.log(`💰 Current Balance: ${currentBalanceEth} ETH`);
        
        // Validate recipient address
        if (!ethers.isAddress(recipientAddress)) {
            throw new Error(`Invalid recipient address: ${recipientAddress}`);
        }
        
        // Parse transfer amount
        const transferAmountWei = ethers.parseEther(transferAmount);
        
        // Check sufficient balance
        if (currentBalance < transferAmountWei) {
            console.log("❌ INSUFFICIENT BALANCE FOR TRANSFER");
            console.log(`💳 Required: ${transferAmount} ETH`);
            console.log(`💳 Available: ${currentBalanceEth} ETH`);
            console.log(`💳 Deficit: ${ethers.formatEther(transferAmountWei - currentBalance)} ETH`);
            return;
        }
        
        // Get current gas price and estimate transaction cost
        const feeData = await ethers.provider.getFeeData();
        const gasLimit = 21000n; // Standard ETH transfer gas limit
        const estimatedTxCost = gasLimit * feeData.gasPrice;
        const totalRequired = transferAmountWei + estimatedTxCost;
        
        console.log(`⛽ Gas Price: ${ethers.formatUnits(feeData.gasPrice, "gwei")} gwei`);
        console.log(`⛽ Estimated Gas Cost: ${ethers.formatEther(estimatedTxCost)} ETH`);
        console.log(`📊 Total Required: ${ethers.formatEther(totalRequired)} ETH`);
        
        // Final balance check including gas
        if (currentBalance < totalRequired) {
            console.log("❌ INSUFFICIENT BALANCE FOR TRANSFER + GAS");
            console.log(`💳 Required (including gas): ${ethers.formatEther(totalRequired)} ETH`);
            console.log(`💳 Available: ${currentBalanceEth} ETH`);
            console.log(`💳 Additional needed: ${ethers.formatEther(totalRequired - currentBalance)} ETH`);
            return;
        }
        
        // Confirm transfer details
        console.log("\n🔍 TRANSFER CONFIRMATION:");
        console.log("="*30);
        console.log(`From: ${deployer.address}`);
        console.log(`To:   ${recipientAddress}`);
        console.log(`Amount: ${transferAmount} ETH`);
        console.log(`Network: ${network.name} (${network.chainId})`);
        console.log(`Est. Gas: ${ethers.formatEther(estimatedTxCost)} ETH`);
        
        // Get recipient balance before transfer
        const recipientBalanceBefore = await ethers.provider.getBalance(recipientAddress);
        console.log(`\n📊 Recipient Balance Before: ${ethers.formatEther(recipientBalanceBefore)} ETH`);
        
        // Execute transfer
        console.log("\n🚀 Executing transfer...");
        
        const tx = await deployer.sendTransaction({
            to: recipientAddress,
            value: transferAmountWei,
            gasLimit: gasLimit,
            gasPrice: feeData.gasPrice
        });
        
        console.log(`📝 Transaction Hash: ${tx.hash}`);
        console.log("⏳ Waiting for confirmation...");
        
        // Wait for confirmation
        const receipt = await tx.wait();
        
        // Get updated balances
        const senderBalanceAfter = await ethers.provider.getBalance(deployer.address);
        const recipientBalanceAfter = await ethers.provider.getBalance(recipientAddress);
        
        console.log("\n✅ TRANSFER COMPLETED SUCCESSFULLY!");
        console.log("="*40);
        console.log(`📝 Transaction Hash: ${tx.hash}`);
        console.log(`📦 Block Number: ${receipt.blockNumber}`);
        console.log(`⛽ Gas Used: ${receipt.gasUsed.toString()}`);
        console.log(`⛽ Actual Gas Cost: ${ethers.formatEther(receipt.gasUsed * feeData.gasPrice)} ETH`);
        
        console.log("\n📊 BALANCE SUMMARY:");
        console.log("="*25);
        console.log(`Sender Balance Before:    ${currentBalanceEth} ETH`);
        console.log(`Sender Balance After:     ${ethers.formatEther(senderBalanceAfter)} ETH`);
        console.log(`Recipient Balance Before: ${ethers.formatEther(recipientBalanceBefore)} ETH`);
        console.log(`Recipient Balance After:  ${ethers.formatEther(recipientBalanceAfter)} ETH`);
        
        console.log(`\nNet Transfer: ${ethers.formatEther(recipientBalanceAfter - recipientBalanceBefore)} ETH`);
        console.log(`Total Cost (Transfer + Gas): ${ethers.formatEther(currentBalance - senderBalanceAfter)} ETH`);
        
        // Etherscan link
        if (network.chainId === 1n) {
            console.log(`\n🔗 Etherscan: https://etherscan.io/tx/${tx.hash}`);
        } else if (network.chainId === 11155111n) {
            console.log(`\n🔗 Sepolia Etherscan: https://sepolia.etherscan.io/tx/${tx.hash}`);
        }
        
        return {
            success: true,
            txHash: tx.hash,
            blockNumber: receipt.blockNumber,
            gasUsed: receipt.gasUsed.toString(),
            actualCost: ethers.formatEther(receipt.gasUsed * feeData.gasPrice),
            from: deployer.address,
            to: recipientAddress,
            amount: transferAmount,
            network: network.name
        };
        
    } catch (error) {
        console.error("\n❌ TRANSFER FAILED:");
        console.error(error.message);
        
        if (error.message.includes("insufficient funds")) {
            console.log("\n💳 INSUFFICIENT FUNDS:");
            console.log("   Check wallet balance and ensure sufficient ETH for transfer + gas");
        } else if (error.message.includes("nonce")) {
            console.log("\n🔄 NONCE ERROR:");
            console.log("   Transaction may have been replaced or cancelled");
        } else if (error.message.includes("gas")) {
            console.log("\n⛽ GAS ERROR:");
            console.log("   Gas price may be too low or network congested");
        }
        
        throw error;
    }
}

main()
    .then((result) => {
        if (result && result.success) {
            console.log(`\n🎉 Successfully transferred ${result.amount} ETH to ${result.to}`);
            console.log(`📝 Transaction: ${result.txHash}`);
        }
        process.exit(0);
    })
    .catch((error) => {
        console.error(`\n💥 Transfer failed: ${error.message}`);
        process.exit(1);
    });