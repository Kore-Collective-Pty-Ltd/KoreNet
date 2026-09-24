# Vale-Wise Liquidity Bridge Configuration

## Overview
The Vale-Wise bridge connects the Vale liquidity bridge (multi-bank setup) with Wise API for GBP payouts through Bank of China routing.

## Configuration

### Wise API Credentials
- **API Token**: `ace68b08-01ed-4878-9240-28b34bea2092`
- **Profile ID**: `Infinitepowersystemsllc`
- **Environment**: Live/Production
- **Base URL**: `https://api.wise.com`

### Bridge Architecture
- **Source Bridge**: `vale`
- **Payout Route**: `boc->wise-gbp`
- **Multi-Bank Setup**: Citibank, Capitec, JP Morgan, Bank of China
- **Primary Payout Processor**: Bank of China (BOC)

## Files Modified/Created

### Configuration Files
1. `KoreNet.API/appsettings.json` - Updated Wise API credentials
2. `vale_wise_bridge_config.json` - Bridge configuration specification
3. `initialize_vale_wise_bridge.py` - Bridge initialization script
4. `test_vale_wise_bridge.py` - Bridge testing script

### Transfer Models
- `KoreNet.API/Models/TransferModels.cs` - Contains `WiseBeneficiaryRequest` with Vale bridge defaults:
  - `SourceBridge = "vale"`
  - `PayoutRoute = "boc->wise-gbp"`

## Usage

### Initialize Bridge
```bash
python3 initialize_vale_wise_bridge.py
```

### Test Bridge
```bash
python3 test_vale_wise_bridge.py
```

### API Endpoint
```
POST /api/transfer/wise-gbp
```

### Example Request
```json
{
  "accountHolder": "Beneficiary Name",
  "currency": "GBP",
  "amount": 1000.00,
  "reference": "Transfer Reference",
  "sourceBridge": "vale",
  "payoutRoute": "boc->wise-gbp",
  "flashSettle": true,
  "anchoring": true,
  "dryRun": false,
  "approvedExecution": false,
  "signers": ["bryan-maiden", "general-benjii"]
}
```

## Multi-Signature Authorization
- **Primary Signer**: bryan-maiden
- **Secondary Signer**: general-benjii
- **Required**: Both signatures for production transfers

## Features
- **Flash Settlement**: Enabled by default
- **Blockchain Anchoring**: Enabled by default
- **Real-time Settlement**: Supported
- **Dry Run Mode**: Available for testing
- **Production Mode**: Configured for live transactions

## Integration Points
- **Transfer Handler**: `KoreNet.API/Handlers/TransferHandler.cs`
- **Wise Service**: `KoreNet.API/Services/WiseBusinessService.cs`
- **Transfer Controller**: `KoreNet.API/Controllers/TransferController.cs`

## Status
✅ **CONFIGURED** - Bridge is ready for production use
✅ **CREDENTIALS UPDATED** - New Wise API token configured
✅ **MULTI-BANK SETUP** - Vale bridge with BOC routing
✅ **SYNC COMPLETED** - Initialization and sync processes complete
