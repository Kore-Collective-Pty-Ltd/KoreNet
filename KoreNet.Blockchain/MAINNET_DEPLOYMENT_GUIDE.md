# 🚀 KoreNet Blockchain Mainnet Deployment Guide

## 📋 Prerequisites

Before deploying to Ethereum mainnet, ensure you have:

### 🔑 Required Credentials
1. **Infura Project ID** - For Ethereum RPC access
2. **Private Key** - For contract deployment (NEVER share this!)
3. **Ether Balance** - ~2-5 ETH for gas fees
4. **Etherscan API Key** - For contract verification

### 🛠️ Environment Setup
```bash
# Install dependencies (already done)
npm install

# Verify setup
npx hardhat --version
node --version
```

## ⚙️ Configuration Steps

### Step 1: Update .env File
Edit the `.env` file with your actual credentials:

```bash
# Replace these values with your actual credentials
ETHEREUM_RPC_URL=https://mainnet.infura.io/v3/YOUR_ACTUAL_INFURA_PROJECT_ID
PRIVATE_KEY=0xYOUR_ACTUAL_PRIVATE_KEY_WITHOUT_0x_PREFIX
ETHERSCAN_API_KEY=YOUR_ACTUAL_ETHERSCAN_API_KEY
```

### Step 2: Security Checklist
- ✅ Private key is from a secure wallet (not exchange)
- ✅ Private key has sufficient ETH for deployment
- ✅ Private key is backed up securely
- ✅ .env file is in .gitignore
- ✅ No one else has access to your private key

### Step 3: Test Deployment (Optional)
Test on Sepolia testnet first:

```bash
# Update .env with Sepolia credentials
NETWORK=sepolia
SEPOLIA_RPC_URL=https://sepolia.infura.io/v3/YOUR_INFURA_PROJECT_ID

# Deploy to testnet
npx hardhat run scripts/deploy.js --network sepolia
```

## 🚀 Mainnet Deployment

### Step 1: Final Configuration
```bash
# Update .env for mainnet
NETWORK=mainnet
ETHEREUM_RPC_URL=https://mainnet.infura.io/v3/YOUR_INFURA_PROJECT_ID
```

### Step 2: Deploy Contracts
```bash
# Deploy all contracts to mainnet
npx hardhat run scripts/deploy.js --network ethereum
```

### Step 3: Verify Deployment
```bash
# Run comprehensive tests
npx hardhat run scripts/test-master-wallet.js --network ethereum
```

### Step 4: Contract Verification
```bash
# Verify contracts on Etherscan
npx hardhat verify --network ethereum DEPLOYED_CONTRACT_ADDRESS "Constructor arguments"
```

## 📊 Expected Deployment Results

### Contract Addresses
After successful deployment, you'll receive:
- **KoreStable**: ERC-20 token contract
- **SplitForwarder**: Payment splitting contract
- **MasterWallet**: 5B metadata tokenization contract

### Gas Costs (Estimated)
- KoreStable: ~2.5M gas (~$50-100 at current prices)
- SplitForwarder: ~3.2M gas (~$60-120)
- MasterWallet: ~4.8M gas (~$90-180)
- **Total**: ~$200-400 + ETH network fees

## 🔒 Security Considerations

### Pre-Deployment
- [ ] Test deployment on testnet first
- [ ] Verify all contract logic
- [ ] Check gas limits and pricing
- [ ] Backup all important data

### Post-Deployment
- [ ] Transfer ownership to Gnosis Safe multisig
- [ ] Verify contracts on Etherscan
- [ ] Set up monitoring and alerts
- [ ] Backup all contract addresses

## 🆘 Emergency Procedures

### If Deployment Fails
1. Check gas prices and network congestion
2. Verify RPC endpoint is working
3. Ensure sufficient ETH balance
4. Check private key format (no 0x prefix)

### If You Lose Private Key
1. **DO NOT** redeploy with a different key
2. Contact development team immediately
3. Consider contract as lost (no recovery possible)

## 📞 Support

If you encounter issues:
1. Check the terminal output for error messages
2. Verify all environment variables are set
3. Ensure network connectivity to Infura
4. Check ETH balance and gas prices

## ✅ Next Steps After Deployment

1. **Update Environment Variables**
   ```bash
   # Add deployed contract addresses to .env
   KORE_STABLE_ADDRESS=0x...
   SPLIT_FORWARDER_ADDRESS=0x...
   MASTER_WALLET_ADDRESS=0x...
   ```

2. **Deploy KorePay Server**
   ```bash
   # Build and deploy server to Kubernetes
   kubectl apply -f kubernetes/korepay-deployment.yaml
   ```

3. **Configure Gnosis Safe**
   - Add contract addresses to Safe
   - Set up transaction proposals
   - Configure signers and thresholds

4. **Start Metadata Tokenization**
   - Begin minting metadata tokens
   - Set up batch processing pipelines
   - Monitor gas costs and optimize

---

## ⚠️ Important Warnings

- **Never commit private keys to version control**
- **Always test on testnet before mainnet**
- **Keep multiple backups of your private key**
- **Monitor gas prices before deployment**
- **Have sufficient ETH for deployment and operations**

---

*Generated on: September 19, 2025*
*For KoreNet Blockchain v77777.7.7*</content>
<parameter name="filePath">C:\Users\bryan\OneDrive - Kore Collective Pty Ltd\4 ONE 7 CONTENT\Documents 1\GitHub\KoreNet\KoreNet.Blockchain\MAINNET_DEPLOYMENT_GUIDE.md