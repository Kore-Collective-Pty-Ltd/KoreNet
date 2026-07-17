# ITT Transmission & Settlement + Escrow Smart Contract Integration

A complete package combining post-blocksync → pre-transmission checks, transmission & settlement steps, and a Solidity escrow smart contract designed for KoreChain (EVM-compatible) with off-chain attestations.

## Overview

This system implements a comprehensive International Trade Transmission (ITT) process that bridges traditional banking infrastructure with blockchain-based escrow mechanisms. It provides secure, transparent, and automated settlement processes for international trade transactions.

## Architecture

```
┌─────────────────┐    ┌─────────────────┐    ┌─────────────────┐
│   KoreVault     │    │   KoreSentinel  │    │   BankBridge    │
│   (Treasury)    │───▶│   (Oracle)      │───▶│   (SWIFT)       │
└─────────────────┘    └─────────────────┘    └─────────────────┘
         │                       │                       │
         ▼                       ▼                       ▼
┌─────────────────┐    ┌─────────────────┐    ┌─────────────────┐
│   KoreEscrow    │    │   KoreChain     │    │   Settlement    │
│   (Smart        │◀───│   (Blockchain)  │◀───│   Callback      │
│    Contract)    │    │                 │    │   (MT910)       │
└─────────────────┘    └─────────────────┘    └─────────────────┘
```

## Components

### 1. Smart Contract (`contracts/KoreEscrow.sol`)
- **Purpose**: Manages escrow funds and automated release upon settlement confirmation
- **Features**:
  - Oracle-based settlement confirmation
  - Multisig admin controls
  - Timelock fallback mechanisms
  - Dispute resolution framework
  - Emergency admin functions
  - Event logging for monitoring

### 2. Process Flow (`process-flow/itt-process-flow.py`)
- **Purpose**: Orchestrates the complete ITT process from blocksync to settlement
- **Features**:
  - DIT (Dispatch Integrity Token) generation
  - Dispatch packet creation and encryption
  - Transmission coordination
  - Settlement callback processing
  - Escrow release triggering

### 3. JSON Templates (`templates/`)
- **DIT Template**: Dispatch Integrity Token structure
- **Dispatch Packet**: Encrypted transmission packet format
- **Settlement Callback**: Bank settlement confirmation format

### 4. Deployment Scripts (`deployment/`)
- **Contract Deployment**: Automated contract deployment to KoreChain
- **Configuration Management**: Environment setup and validation

### 5. Automation Scripts (`scripts/`)
- **Devin Integration**: AI automation prompts for operational tasks
- **Monitoring**: Automated monitoring and reporting

## Process Flow

### 1. Post-BlockSync Phase
```
BlockSync Complete → Generate DIT → Validate Liquidity → Create Escrow
```

### 2. Transmission Phase
```
Encrypt Packet → Enqueue Transmission → BankBridge/SWIFT → Monitor Status
```

### 3. Settlement Phase
```
Receive MT910 → Validate Settlement → Trigger Oracle → Release Escrow
```

### 4. Completion Phase
```
Funds Released → Update Status → Generate Reports → Archive Transaction
```

## Key Features

### Security
- **Multi-signature controls** for admin functions
- **Oracle-based verification** for settlement confirmation
- **Timelock mechanisms** for dispute resolution
- **Encrypted transmission** of sensitive data
- **Compliance snapshots** for regulatory adherence

### Automation
- **AI-powered operations** via Devin integration
- **Automated monitoring** and alerting
- **Self-healing** dispute resolution
- **Automated reporting** and reconciliation

### Scalability
- **Modular architecture** for easy extension
- **Event-driven processing** for high throughput
- **Configurable parameters** for different use cases
- **Multi-chain support** (EVM-compatible)

## Installation

### Prerequisites
- Python 3.8+
- Node.js 16+ (for contract compilation)
- Web3.py
- Access to KoreChain network

### Setup
```bash
# Clone the repository
git clone <repository-url>
cd ITT-Transmission-Settlement-Escrow

# Install Python dependencies
pip install -r requirements.txt

# Install Node.js dependencies
npm install

# Compile smart contracts
npx hardhat compile

# Set environment variables
cp .env.example .env
# Edit .env with your configuration
```

### Configuration
```bash
# Network Configuration
KORECHAIN_RPC_URL=https://korechain-rpc.kore.korenet.cloud
NETWORK_NAME=korechain

# Contract Addresses
KORE_ESCROW_ADDRESS=0x...
ADMIN_ADDRESS=0x...
ORACLE_ADDRESS=0x...

# Authentication
DEPLOYER_PRIVATE_KEY=0x...
ORACLE_PRIVATE_KEY=0x...
```

## Usage

### 1. Deploy Contract
```bash
python deployment/deploy-contract.py
```

### 2. Start ITT Process
```python
from process_flow.itt_process_flow import ITTProcessFlow

# Initialize process flow
config = {
    'escrow_contract_address': '0x...',
    'oracle_address': '0x...',
    'admin_address': '0x...'
}
itt_flow = ITTProcessFlow(config)

# Start transaction
transaction_data = {
    'amount': '1000000000000000000000',  # 1000 USD
    'source_bank': 'KoreVault',
    'destination_bank': 'HSBC_HK',
    'corridor': 'USD_HK'
}

kore_id = itt_flow.start_itt_process(transaction_data)
```

### 3. Monitor Process
```python
# Get transaction status
status = itt_flow.get_transaction_status(kore_id)
print(f"Status: {status['status']}")

# List all active transactions
transactions = itt_flow.list_active_transactions()
```

## API Reference

### Smart Contract Functions

#### `createEscrow(bytes32 koreId, bytes32 blockRoot, address beneficiary, uint256 releaseAfter)`
Creates a new escrow with the specified parameters.

#### `confirmSettlement(bytes32 koreId, string settlementRef, bytes32 offchainProofHash)`
Confirms settlement and releases escrow funds (oracle only).

#### `raiseDispute(bytes32 koreId, string reason)`
Raises a dispute for manual review.

#### `adminRefund(bytes32 koreId, string reason)`
Admin refund after dispute resolution.

### Process Flow Methods

#### `start_itt_process(transaction_data)`
Starts the complete ITT process for a transaction.

#### `process_settlement_callback(callback_data)`
Processes settlement callback from BankBridge.

#### `trigger_escrow_release(kore_id, settlement_ref)`
Triggers escrow release via oracle.

## Monitoring

### Events
The contract emits the following events for monitoring:
- `EscrowCreated`: New escrow created
- `EscrowReleased`: Funds released to beneficiary
- `EscrowRefunded`: Funds refunded to payer
- `EscrowDisputed`: Dispute raised
- `OracleUpdated`: Oracle address updated

### Metrics
Key metrics to monitor:
- Total escrowed amounts
- Settlement success rate
- Average settlement time
- Dispute rate
- Contract balance

## Security Considerations

### Access Control
- Admin functions require multisig approval
- Oracle functions are restricted to authorized addresses
- Payer addresses must be whitelisted

### Fund Safety
- Funds are held in escrow until settlement confirmation
- Timelock mechanisms prevent indefinite holding
- Emergency admin functions for critical situations

### Data Protection
- Sensitive data is encrypted during transmission
- Compliance snapshots ensure regulatory adherence
- Audit trails for all operations

## Troubleshooting

### Common Issues

#### Contract Deployment Fails
- Check network connectivity
- Verify gas limits
- Ensure sufficient balance for deployment

#### Settlement Not Confirmed
- Verify oracle address and permissions
- Check settlement callback format
- Ensure proper signature validation

#### Escrow Not Released
- Check settlement confirmation
- Verify beneficiary address
- Ensure sufficient gas for release transaction

### Debug Mode
Enable debug logging:
```python
import logging
logging.basicConfig(level=logging.DEBUG)
```

## Contributing

1. Fork the repository
2. Create a feature branch
3. Make your changes
4. Add tests
5. Submit a pull request

## License

MIT License - see LICENSE file for details.

## Support

For support and questions:
- Email: support@kore.korenet.cloud
- Documentation: https://docs.kore.korenet.cloud
- Issues: GitHub Issues

## Changelog

### v1.0.0
- Initial release
- Core escrow functionality
- ITT process flow
- Devin automation integration
- Comprehensive documentation
