# Devin Automation Prompts for ITT System

This document contains automation prompts for Devin AI to manage the ITT Transmission & Settlement + Escrow system.

## 1. Contract Deployment

### Deploy KoreEscrow Contract
```
@Devin deploy KoreEscrow contract to KoreChain with the following parameters:
- Admin address: <MULTISIG_ADDRESS>
- Oracle address: <ORACLE_RELAYER_ADDRESS>
- Network: KoreChain (EVM-compatible)
- Gas limit: 2,000,000
- Save deployment info to deployment-info.json

Environment variables to set:
- KORECHAIN_RPC_URL=https://korechain-rpc.kore.korenet.cloud
- DEPLOYER_PRIVATE_KEY=<HSM_PROTECTED_KEY>
- ADMIN_ADDRESS=<TREASURY_MULTISIG_ADDRESS>
- ORACLE_ADDRESS=<ORACLE_RELAYER_ADDRESS>

After deployment:
1. Verify contract functions work correctly
2. Test admin and oracle role assignments
3. Generate deployment report with contract address and transaction hash
4. Update configuration files with new contract address
```

### Verify Contract Deployment
```
@Devin verify KoreEscrow contract deployment:
1. Check contract is deployed at expected address
2. Verify admin and oracle addresses are set correctly
3. Test basic contract functions (getContractBalance, escrowExists)
4. Confirm contract is not paused
5. Generate verification report
```

## 2. Escrow Management

### Create Escrow Transaction
```
@Devin create escrow transaction with the following parameters:
- Contract: KoreEscrow at <CONTRACT_ADDRESS>
- KoreId: <GUID>
- BlockRoot: <MERKLE_ROOT_HASH>
- Beneficiary: <BENEFICIARY_ADDRESS>
- Amount: <AMOUNT_IN_WEI>
- ReleaseAfter: <UNIX_TIMESTAMP> (max 30 days from now)
- Payer: <KORE_VAULT_ADDRESS>

Steps:
1. Validate all parameters
2. Check payer is authorized
3. Ensure sufficient balance
4. Call createEscrow function
5. Monitor transaction confirmation
6. Log escrow creation event
7. Update transaction tracking system
```

### Monitor Escrow Status
```
@Devin monitor escrow status for koreId: <KORE_ID>
1. Check current escrow status (ACTIVE, RELEASED, DISPUTED, TIMEOUT_READY)
2. Verify escrow details (amount, beneficiary, timelock)
3. Check for any dispute flags
4. Monitor for settlement confirmation events
5. Generate status report
6. Alert if approaching timelock expiration
```

## 3. Settlement Processing

### Process Settlement Callback
```
@Devin process settlement callback for koreId: <KORE_ID>
1. Receive settlement callback from BankBridge
2. Validate settlement reference (MT910 or API)
3. Verify bank signatures and proofs
4. Check compliance verification status
5. Call oracle confirmSettlement function with:
   - koreId: <KORE_ID>
   - settlementRef: <MT910_REFERENCE>
   - offchainProofHash: <SETTLEMENT_PROOF_HASH>
6. Monitor escrow release event
7. Update transaction status to SETTLED
8. Generate settlement confirmation report
```

### Handle Settlement Disputes
```
@Devin handle settlement dispute for koreId: <KORE_ID>
1. Receive dispute notification
2. Investigate dispute reason
3. Check escrow status and history
4. Verify dispute legitimacy
5. If valid dispute:
   - Call raiseDispute function
   - Notify operations team
   - Initiate manual review process
6. If invalid dispute:
   - Log dispute attempt
   - Continue normal settlement process
7. Generate dispute handling report
```

## 4. Emergency Operations

### Emergency Pause Contract
```
@Devin emergency pause KoreEscrow contract:
1. Verify admin authorization
2. Call setPaused(true) function
3. Confirm contract is paused
4. Notify all stakeholders
5. Generate emergency pause report
6. Monitor for any pending transactions
```

### Emergency Withdraw Funds
```
@Devin emergency withdraw funds from escrow koreId: <KORE_ID>
1. Verify emergency authorization
2. Check escrow status and amount
3. Call adminWithdraw function with:
   - koreId: <KORE_ID>
   - to: <EMERGENCY_ADDRESS>
   - reason: "Emergency withdrawal - <REASON>"
4. Monitor withdrawal transaction
5. Update escrow status
6. Generate emergency withdrawal report
7. Notify compliance team
```

## 5. Monitoring and Reporting

### Daily Escrow Report
```
@Devin generate daily escrow report:
1. Query all active escrows
2. Check settlement status for each
3. Identify escrows approaching timelock
4. Count total escrowed amounts
5. Generate summary statistics:
   - Total active escrows
   - Total escrowed value
   - Settlements completed today
   - Disputes raised today
   - Escrows approaching timeout
6. Send report to operations team
7. Archive report for audit trail
```

### Monitor Contract Events
```
@Devin monitor KoreEscrow contract events for last 24 hours:
1. Query EscrowCreated events
2. Query EscrowReleased events
3. Query EscrowRefunded events
4. Query EscrowDisputed events
5. Query OracleUpdated events
6. Generate event summary report
7. Alert on any unusual activity
8. Update transaction tracking system
```

### Reconcile Off-Chain vs On-Chain
```
@Devin reconcile off-chain transactions with on-chain escrows:
1. Get all active koreIds from off-chain system
2. Check corresponding on-chain escrow status
3. Identify discrepancies:
   - Off-chain shows SETTLED but on-chain shows ACTIVE
   - On-chain shows RELEASED but off-chain shows PENDING
   - Missing escrows or extra escrows
4. Generate reconciliation report
5. Flag discrepancies for manual review
6. Update systems to resolve discrepancies
```

## 6. System Maintenance

### Update Oracle Address
```
@Devin update oracle address in KoreEscrow contract:
1. Verify admin authorization
2. Validate new oracle address
3. Call setOracle function with new address
4. Verify oracle update event
5. Test oracle functions with new address
6. Update configuration files
7. Generate oracle update report
```

### Authorize New Payer
```
@Devin authorize new payer address in KoreEscrow contract:
1. Verify admin authorization
2. Validate payer address
3. Call setAuthorizedPayer function
4. Verify payer authorization event
5. Test payer functions
6. Update payer whitelist documentation
7. Generate payer authorization report
```

## 7. Testing and Validation

### Test Escrow Lifecycle
```
@Devin test complete escrow lifecycle:
1. Create test escrow with small amount
2. Verify escrow creation
3. Simulate settlement callback
4. Trigger escrow release
5. Verify funds transferred to beneficiary
6. Check all events emitted correctly
7. Clean up test escrow
8. Generate test report
```

### Load Test Contract
```
@Devin perform load test on KoreEscrow contract:
1. Create multiple escrows simultaneously
2. Test concurrent settlement processing
3. Monitor gas usage and transaction times
4. Check for any race conditions
5. Verify contract stability under load
6. Generate load test report
```

## 8. Security Monitoring

### Monitor Unauthorized Access Attempts
```
@Devin monitor for unauthorized access attempts:
1. Check all contract function calls
2. Identify calls from unauthorized addresses
3. Monitor for suspicious transaction patterns
4. Alert on multiple failed authorization attempts
5. Generate security monitoring report
6. Update security incident log
```

### Audit Contract State
```
@Devin perform contract state audit:
1. Verify all escrow balances match expected values
2. Check admin and oracle addresses are correct
3. Verify contract is not paused unexpectedly
4. Validate all authorized payers
5. Check for any stuck transactions
6. Generate audit report
7. Flag any anomalies for review
```

## Usage Instructions

1. Replace placeholder values (like `<KORE_ID>`, `<CONTRACT_ADDRESS>`) with actual values
2. Ensure proper environment variables are set before running prompts
3. Monitor all operations and verify results
4. Keep logs of all automated operations for audit purposes
5. Test prompts in staging environment before production use

## Environment Variables Required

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

# Monitoring
ALERT_WEBHOOK_URL=https://...
OPERATIONS_EMAIL=ops@kore.korenet.cloud
```
