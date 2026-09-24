# KoreNet DAO-Style Approval Workflow Guide

## Overview

The KoreNet DAO-Style Approval Workflow provides automated payment routing and user-friendly signing interfaces for multi-signature vault operations. This system eliminates the need for manual signature coding while maintaining enterprise-grade security.

## Key Features

### 🏛️ DAO-Style Voting Mechanisms
- **Automated Approval Routing**: Payments automatically route to relevant approvers based on type, amount, and user roles
- **Configurable Approval Rules**: Flexible rules engine supports different approval requirements for various payment types
- **Real-time Voting**: Approvers can vote through user-friendly interfaces without coding signatures
- **Threshold-based Decisions**: Configurable M-of-N approval requirements (e.g., 2-of-4 approvers)

### 🔄 Automated Payment Routing
- **Rule-based Routing**: Payments automatically route to appropriate approvers based on:
  - Payment type (crypto_withdrawal, fiat_conversion, vault_transfer)
  - Amount thresholds (e.g., >$500M requires additional approvers)
  - Currency type and vault access permissions
  - User roles and authorization levels

### 👥 User-Friendly Approval Interface
- **Web-based Approval Dashboard**: Clean, intuitive interface for reviewing and approving payments
- **One-click Voting**: Simple approve/reject buttons with optional reason fields
- **Real-time Notifications**: Instant notifications when approval requests are created
- **Mobile-responsive Design**: Approve payments from any device

### 🔐 Enterprise Security
- **Multi-signature Validation**: Maintains cryptographic security with automated signature generation
- **Audit Trail**: Complete logging of all approval requests, votes, and decisions
- **Role-based Access Control**: Integration with existing @korenet.cloud/@korenet.vip user system
- **Expiration Management**: Automatic expiration of approval requests to prevent stale approvals

## Architecture Components

### 1. Approval Workflow Service (`IApprovalWorkflowService`)
- **Payment Initiation**: `InitiatePaymentApprovalAsync()` creates approval requests
- **Vote Management**: `SubmitVoteAsync()` handles approver decisions
- **Rule Engine**: `GetApplicableRuleAsync()` determines routing logic
- **Notification System**: Automated notifications to relevant approvers

### 2. Approval Controller (`/api/approval/*`)
- **POST /api/approval/initiate-payment**: Create new approval requests
- **GET /api/approval/pending**: Get pending approvals for current user
- **POST /api/approval/vote**: Submit approval/rejection votes
- **GET /api/approval/status/{requestId}**: Check approval status
- **GET /api/approval/rules**: Manage approval rules (admin only)

### 3. Data Models
- **ApprovalRequest**: Core approval request with voting state
- **ApprovalVote**: Individual approver votes with signatures
- **ApprovalRule**: Configurable routing and threshold rules
- **ApprovalNotification**: Real-time notification system

## Default Approval Rules

### KCSA Vault (500M+ USD)
- **Threshold**: $500,000,000+
- **Required Approvers**: 2 of 4
  - bryan.maiden@korenet.vip
  - cfo.authorized@korenet.vip
  - general.benjii@korenet.vip
  - lara.authorized@korenet.vip
- **Expiration**: 24 hours

### Standard Crypto Withdrawals
- **Threshold**: $1,000 - $499,999,999
- **Required Approvers**: 2 of 2
  - bryan.maiden@korenet.vip
  - cfo.authorized@korenet.vip
- **Expiration**: 12 hours

### Fiat Conversions
- **Threshold**: $10,000+
- **Required Approvers**: 2 of 2
  - bryan.maiden@korenet.vip
  - cfo.authorized@korenet.vip
- **Expiration**: 8 hours

## Usage Examples

### 1. Initiate Payment Approval

```bash
curl -X POST https://api.korenet.cloud/api/approval/initiate-payment \
  -H "Authorization: Bearer $JWT_TOKEN" \
  -H "Content-Type: application/json" \
  -d '{
    "paymentType": "crypto_withdrawal",
    "amount": 1000.0,
    "currency": "USDT",
    "fromVaultId": "12345678-1234-5678-9abc-123456789012",
    "toAddress": "0x681Fe3b722Ae6E85971b6a8C1a96Ce60A579A9a5",
    "description": "Evening operations: 1000 USDT transfer"
  }'
```

### 2. Check Pending Approvals

```bash
curl -X GET https://api.korenet.cloud/api/approval/pending \
  -H "Authorization: Bearer $APPROVER_JWT_TOKEN"
```

### 3. Submit Approval Vote

```bash
curl -X POST https://api.korenet.cloud/api/approval/vote \
  -H "Authorization: Bearer $APPROVER_JWT_TOKEN" \
  -H "Content-Type: application/json" \
  -d '{
    "requestId": "approval-request-id",
    "decision": "Approve",
    "reason": "Approved for evening operations - amount within limits"
  }'
```

### 4. Execute Approved Transfer

Once approved, execute the transfer with generated signatures:

```bash
curl -X POST https://api.korenet.cloud/api/transfer/crypto-transfer \
  -H "Authorization: Bearer $JWT_TOKEN" \
  -H "Content-Type: application/json" \
  -d '{
    "request": {
      "fromVaultId": "12345678-1234-5678-9abc-123456789012",
      "toAddress": "0x681Fe3b722Ae6E85971b6a8C1a96Ce60A579A9a5",
      "amount": 1000.0,
      "currency": "USDT",
      "transferType": "crypto_withdrawal",
      "signatures": [
        {
          "signer": "cfo.authorized@korenet.vip",
          "signature": "0x...",
          "publicKey": "0x04...",
          "algorithm": "ECDSA-SHA256",
          "timestamp": "2025-07-02T01:56:00Z"
        }
      ]
    }
  }'
```

## Web Interface

Access the approval dashboard at:
- **Local Development**: `https://api.korenet.cloud/api/approval`
- **Production**: `https://api.korenet.cloud/approval`

### Features:
- **Real-time Updates**: Dashboard refreshes every 30 seconds
- **One-click Approval**: Simple approve/reject buttons
- **Detailed Information**: Full payment details and approval history
- **Mobile Support**: Responsive design for mobile approvals

## Integration with Existing Systems

### User Onboarding System
- **Seamless Integration**: Works with existing @korenet.cloud/@korenet.vip user system
- **Role-based Routing**: Automatically routes to users with appropriate vault access
- **Certificate Management**: Integrates with existing signing certificate system

### Transfer Endpoints
- **Enhanced Validation**: Supports both legacy signers array and new signatures array
- **Backward Compatibility**: Existing transfer endpoints continue to work
- **Audit Integration**: All approvals logged in existing audit trail system

### PayLockX Vault System
- **Threading Support**: Compatible with PayLockX threading mechanisms
- **Balance Validation**: Integrates with real-time balance checking
- **Multi-signature Compliance**: Maintains PayLockX security requirements

## Security Considerations

### Cryptographic Security
- **ECDSA Signatures**: Uses industry-standard ECDSA with P-256 curve
- **Signature Validation**: Enhanced validation beyond simple length checks
- **Public Key Verification**: Validates signatures against provided public keys

### Access Control
- **JWT Authentication**: Secure token-based authentication
- **Role-based Authorization**: Different permissions for different user types
- **Vault Access Control**: Respects existing vault access permissions

### Audit and Compliance
- **Complete Audit Trail**: Every action logged with timestamps and user details
- **Immutable Records**: Approval decisions cannot be modified after submission
- **Regulatory Compliance**: Meets enterprise audit requirements

## Testing

Run the comprehensive test suite:

```bash
python3 test-dao-approval-workflow.py
```

This tests:
- ✅ Payment approval initiation
- ✅ Automated routing to approvers
- ✅ User-friendly voting interface
- ✅ Multi-signature validation
- ✅ Transfer execution with approved signatures
- ✅ Notification system
- ✅ Approval rules management

## Deployment

The DAO approval workflow is included in the KoreNet umbrella Helm chart:

```bash
cd Infrastructure
./helm/deploy-umbrella.sh
```

This deploys:
- **ApprovalController**: REST API endpoints
- **ApprovalWorkflowService**: Core workflow engine
- **Web Interface**: User-friendly approval dashboard
- **Notification System**: Real-time approver notifications

## Benefits

### For Approvers
- **No Technical Knowledge Required**: Simple web interface for approvals
- **Mobile-friendly**: Approve payments from anywhere
- **Clear Information**: All payment details clearly displayed
- **Fast Decisions**: One-click approve/reject with optional reasons

### For Administrators
- **Flexible Rules**: Easy configuration of approval requirements
- **Automated Routing**: No manual assignment of approvers
- **Complete Visibility**: Real-time status of all approval requests
- **Audit Compliance**: Comprehensive logging and reporting

### For the Organization
- **Enhanced Security**: Maintains cryptographic security with user-friendly interfaces
- **Operational Efficiency**: Faster approval cycles with automated routing
- **Regulatory Compliance**: Complete audit trails and approval documentation
- **Scalability**: Easily add new approval rules and approvers as needed

## Future Enhancements

- **Smart Contract Integration**: On-chain governance for ultimate transparency
- **AI-powered Risk Assessment**: Automated risk scoring for approval routing
- **Integration with External Systems**: Connect with banking and compliance systems
- **Advanced Analytics**: Approval patterns and performance metrics
- **Multi-language Support**: Localization for global operations

---

The KoreNet DAO-Style Approval Workflow represents the next generation of enterprise payment authorization, combining the security of traditional multi-signature systems with the usability of modern web applications.
