# KoreNet Dual Master Wallets (2 x 5B)

This document describes the deployment and management of KoreNet's dual master wallet system, providing a combined capacity of 10 billion metadata tokens across two separate MasterWallet contracts.

## Overview

The KoreNet Dual Master Wallet system consists of:
- **Master Wallet #1**: 5 billion token capacity (KORE-MW1)
- **Master Wallet #2**: 5 billion token capacity (KORE-MW2)
- **Combined Capacity**: 10 billion metadata tokens
- **On-chain Storage**: Up to 10KB JSON metadata per token
- **Batch Processing**: Up to 1,000 tokens per batch mint

## Architecture

### MasterWallet Contract Features
- **ERC-721 Compliant**: Full NFT standard implementation
- **Metadata Storage**: On-chain JSON storage with integrity hashing
- **Wallet Management**: Multi-wallet system with type classification
- **Access Control**: Owner-based permissions with authorized minters
- **Fee Management**: Configurable minting fees with recipient routing
- **Batch Operations**: Efficient batch minting for large-scale operations
- **Pausable**: Emergency pause functionality
- **Burnable**: Token burning with cleanup

### System Capabilities
- **Total Capacity**: 10,000,000,000 metadata tokens
- **Metadata Size**: Up to 10KB JSON per token
- **Estimated Storage**: ~100GB total on-chain storage
- **Batch Size**: 1,000 tokens per transaction
- **Wallet Types**: Master, child, vault, custom types

## Deployment

### Prerequisites
```bash
npm install
npx hardhat compile
```

### Deploy Dual Master Wallets
```bash
# Deploy both master wallets
npx hardhat run scripts/deploy-dual-master-wallets.js --network <network>

# Example for local development
npx hardhat run scripts/deploy-dual-master-wallets.js --network localhost

# Example for mainnet
npx hardhat run scripts/deploy-dual-master-wallets.js --network mainnet
```

### Tron Mainnet Deployment
```bash
# Using Hardhat (may have compatibility issues)
npm run deploy:dual-wallets:tron

# Using Direct Tron API (recommended)
npm run deploy:dual-wallets:tron-api
```

#### Tron Deployment Notes
- Tron uses a different API structure than Ethereum-compatible networks
- The `deploy:dual-wallets:tron-api` script uses direct HTTP calls to Tron's REST API
- Production credentials are configured in KoreNet's appsettings.json
- Contract addresses will be available after transaction confirmation on Tronscan
- Minimum 1000 TRX balance recommended for contract deployments

### Deployment Output
The deployment script will:
1. Deploy Master Wallet #1 with 5B capacity
2. Deploy Master Wallet #2 with 5B capacity
3. Configure both wallets with initial settings
4. Generate deployment report (`dual-master-wallets-deployment.json`)
5. Display environment configuration

## Management

### Initialize Manager
```javascript
const { DualMasterWalletManager } = require('./scripts/manage-dual-master-wallets');

const manager = new DualMasterWalletManager();
await manager.init(wallet1Address, wallet2Address);
```

### System Statistics
```javascript
// Get comprehensive system stats
const stats = await manager.displaySystemStats();

// Example output:
// Master Wallet #1: 1,234 / 5,000,000,000 tokens
// Master Wallet #2: 5,678 / 5,000,000,000 tokens
// Combined Total: 6,912 / 10,000,000,000 tokens
```

### Wallet Operations
```javascript
// Create wallets on both contracts
await manager.createWalletOnBoth("standard");

// Mint single token on specific wallet
await manager.mintTokenOnWallet(1, recipientAddress, metadataJson);

// Batch mint tokens
const metadataArray = manager.generateSampleMetadata(100);
await manager.batchMintOnWallet(2, recipientAddress, metadataArray);
```

## Testing

### Run Comprehensive Tests
```bash
# Run full test suite
npx hardhat run scripts/test-dual-master-wallets.js --network <network>
```

### Test Coverage
The test suite covers:
1. **Contract Information**: Verify 5B capacity per wallet
2. **Wallet Creation**: Create wallets on both contracts
3. **Single Minting**: Mint individual tokens on each wallet
4. **Batch Minting**: Batch mint tokens on each wallet
5. **System Statistics**: Verify combined system state

## Usage Examples

### Basic Metadata Token
```javascript
const metadata = {
    version: "1.0",
    type: "transaction",
    timestamp: new Date().toISOString(),
    network: "korenet",
    transactionId: "0x123...",
    amount: "1000.00",
    currency: "KORE",
    from: "0xabc...",
    to: "0xdef...",
    status: "completed"
};

await manager.mintTokenOnWallet(1, userAddress, JSON.stringify(metadata));
```

### Batch Processing
```javascript
// Generate 1000 metadata tokens
const batchMetadata = [];
for (let i = 0; i < 1000; i++) {
    batchMetadata.push(JSON.stringify({
        version: "1.0",
        type: "bulk_data",
        timestamp: new Date().toISOString(),
        index: i,
        data: { /* your data */ }
    }));
}

// Batch mint on wallet 2
await manager.batchMintOnWallet(2, recipientAddress, batchMetadata);
```

## Load Balancing

### Distribution Strategy
```javascript
// Simple round-robin distribution
function selectWallet(tokenIndex) {
    return (tokenIndex % 2) + 1; // Returns 1 or 2
}

// Capacity-based distribution
async function selectOptimalWallet(manager) {
    const stats = await manager.getSystemStats();
    const wallet1Usage = parseInt(stats.wallet1.currentSupply);
    const wallet2Usage = parseInt(stats.wallet2.currentSupply);
    
    return wallet1Usage <= wallet2Usage ? 1 : 2;
}
```

## Monitoring

### Key Metrics
- **Current Supply**: Tokens minted per wallet
- **Utilization Rate**: Percentage of capacity used
- **Minting Rate**: Tokens minted per time period
- **Gas Usage**: Transaction costs for operations
- **Error Rate**: Failed transactions percentage

### Events to Monitor
```javascript
// Wallet creation events
contract.on("WalletCreated", (wallet, walletType, timestamp) => {
    console.log(`New ${walletType} wallet created: ${wallet}`);
});

// Token minting events
contract.on("MetadataTokenMinted", (tokenId, to, wallet, metadataHash) => {
    console.log(`Token ${tokenId} minted to ${to}`);
});

// Batch minting events
contract.on("BatchMinted", (to, startTokenId, quantity, wallet) => {
    console.log(`Batch of ${quantity} tokens minted starting at ${startTokenId}`);
});
```

## Security Considerations

### Access Control
- **Owner Permissions**: Contract ownership should be transferred to multisig
- **Authorized Minters**: Limit minting permissions to trusted addresses
- **Fee Management**: Secure fee recipient configuration
- **Pause Functionality**: Emergency pause capability

### Best Practices
1. **Multisig Ownership**: Use Gnosis Safe for contract ownership
2. **Authorized Minters**: Regularly audit authorized minter list
3. **Metadata Validation**: Validate JSON before minting
4. **Gas Optimization**: Use batch operations for efficiency
5. **Monitoring**: Set up alerts for unusual activity

## Troubleshooting

### Common Issues

#### Deployment Failures
```bash
# Check network configuration
npx hardhat console --network <network>

# Verify account balance
const balance = await ethers.provider.getBalance(deployer.address);
console.log(`Balance: ${ethers.formatEther(balance)} ETH`);
```

#### Minting Failures
```javascript
// Check authorization
const isAuthorized = await contract.authorizedMinters(signerAddress);
console.log(`Authorized: ${isAuthorized}`);

// Check contract status
const stats = await contract.getContractStats();
console.log(`Paused: ${stats[5]}`);
```

#### Metadata Issues
```javascript
// Validate metadata size
const metadata = JSON.stringify(yourData);
const size = Buffer.byteLength(metadata, 'utf8');
console.log(`Metadata size: ${size} bytes (limit: 10,000)`);

// Check for duplicates
const hash = ethers.keccak256(ethers.toUtf8Bytes(metadata));
console.log(`Metadata hash: ${hash}`);
```

## Environment Variables

```bash
# Contract addresses (set after deployment)
MASTER_WALLET_1_ADDRESS=0x...
MASTER_WALLET_2_ADDRESS=0x...

# Network configuration
NETWORK_NAME=mainnet
CHAIN_ID=1

# RPC configuration
ETHEREUM_RPC_URL=https://mainnet.infura.io/v3/YOUR_KEY
PRIVATE_KEY=your_private_key_without_0x

# Etherscan verification
ETHERSCAN_API_KEY=your_etherscan_api_key

# Tron Deployment
MASTER_WALLET_1_TRON_TX=...
MASTER_WALLET_2_TRON_TX=...
TRON_NETWORK=mainnet
TRON_DEPLOYMENT_STATUS=completed
```

## File Structure

```
KoreNet.Blockchain/
├── contracts/
│   └── MasterWallet.sol                    # Main contract
├── scripts/
│   ├── deploy-dual-master-wallets.js       # Deployment script
│   ├── deploy-dual-master-wallets-tron.js  # Tron hardhat deployment
│   ├── deploy-dual-master-wallets-tron-api.js # Tron API deployment
│   ├── manage-dual-master-wallets.js       # Management utilities
│   └── test-dual-master-wallets.js         # Test suite
├── server/services/
│   └── WalletService.js                    # Service integration
└── README-DUAL-MASTER-WALLETS.md           # This documentation
```

## Support

For technical support or questions about the dual master wallet system:
1. Review the test results in `dual-wallet-test-results.json`
2. Check deployment report in `dual-master-wallets-deployment.json`
3. Monitor contract events for operational insights
4. Consult the KoreNet documentation for integration guidance

## License

This software is part of the KoreNet ecosystem and is subject to the project's licensing terms.
