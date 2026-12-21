import { ethers } from "ethers";
import fs from "fs";

class SecureETHTransfer {
    constructor() {
        this.provider = new ethers.providers.JsonRpcProvider(
            "https://eth-mainnet.g.alchemy.com/v2/DbrHvHiShGiFUKVMdR48X"
        );
        this.wallet = new ethers.Wallet(this.getSettlementKey(), this.provider);
    }

    getSettlementKey() {
        const key = process.env.SETTLEMENT_OPERATOR_KEY;
        if (!key) throw new Error("SETTLEMENT_OPERATOR_KEY environment variable required");
        return key;
    }

    async validateTransfer(settlementData) {
        const status = settlementData.operations.executionStatus;
        if (status !== 'ANCHORED' && status !== 'APPROVED') {
            throw new Error(`Invalid status for transfer: ${status}`);
        }

        const amount = parseFloat(settlementData.settlement.amount);
        const threshold = parseFloat(settlementData.riskControls.approvalThreshold);
        
        if (amount >= threshold && !settlementData.operations.approverSignature) {
            throw new Error("Dual approval required for high-value transfer");
        }

        if (!settlementData.counterparty.walletVerified) {
            throw new Error("Counterparty wallet not verified");
        }
    }

    async executeTransfer(settlementFile) {
        try {
            const settlementData = JSON.parse(fs.readFileSync(settlementFile, 'utf8'));
            
            await this.validateTransfer(settlementData);
            
            const toAddress = settlementData.counterparty.walletAddress;
            const cryptoAmount = settlementData.settlement.equivalentCryptoAmount;
            const amountWei = ethers.utils.parseEther(cryptoAmount);
            const settlementId = settlementData.settlement.settlementId;

            console.log(`🚀 Executing ETH transfer for ${settlementId}...`);
            console.log(`📤 To: ${toAddress}`);
            console.log(`💰 Amount: ${cryptoAmount} ETH`);

            const gasEstimate = await this.provider.estimateGas({
                to: toAddress,
                value: amountWei,
                from: this.wallet.address
            });

            const gasLimit = gasEstimate.mul(110).div(100);

            const tx = await this.wallet.sendTransaction({
                to: toAddress,
                value: amountWei,
                gasLimit: gasLimit,
                maxFeePerGas: ethers.utils.parseUnits('30', 'gwei'),
                maxPriorityFeePerGas: ethers.utils.parseUnits('2', 'gwei')
            });

            console.log(`⏳ Waiting for confirmation: ${tx.hash}...`);
            const receipt = await tx.wait(3);

            if (receipt.status === 1) {
                settlementData.operations.executionStatus = 'SETTLED';
                settlementData.operations.settlementTimestamp = new Date().toISOString();
                settlementData.audit.settlementTx = tx.hash;

                fs.writeFileSync(settlementFile, JSON.stringify(settlementData, null, 2));

                console.log("✅ ETH transfer successfully settled");
                console.log(`📄 Settlement TX: ${tx.hash}`);
                console.log(`⛽ Gas used: ${receipt.gasUsed.toString()}`);
                
                return tx.hash;
            } else {
                throw new Error("Transfer transaction failed");
            }

        } catch (error) {
            console.error("❌ ETH transfer failed:", error.message);
            
            try {
                const settlementData = JSON.parse(fs.readFileSync(settlementFile, 'utf8'));
                settlementData.operations.executionStatus = 'FAILED';
                settlementData.operations.error = error.message;
                fs.writeFileSync(settlementFile, JSON.stringify(settlementData, null, 2));
            } catch (e) {
                console.error("Could not update settlement status:", e.message);
            }
            
            process.exit(1);
        }
    }
}

async function main() {
    const transfer = new SecureETHTransfer();
    await transfer.executeTransfer("settlement_signed.json");
}

main().catch(console.error);
