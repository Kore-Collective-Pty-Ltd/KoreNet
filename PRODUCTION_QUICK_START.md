# 🚀 KoreNet Production Transaction System - Quick Start Guide

## ⚠️ CRITICAL WARNING
**This system executes REAL cryptocurrency transactions with REAL money. All transactions are IRREVERSIBLE.**

## 📋 Quick Start Steps

### Step 1: Install Dependencies
```bash
pip install -r production_requirements.txt
```

### Step 2: Configure Credentials
1. Copy the template: `cp production_credentials_template.env production_credentials.env`
2. Edit `production_credentials.env` with your REAL credentials:
   - Your TRON private key
   - Vale wallet address  
   - OKX deposit address
   - API keys
   - Authorization signatures

### Step 3: Load Credentials
```bash
# On Linux/Mac:
source production_credentials.env

# On Windows PowerShell:
Get-Content production_credentials.env | ForEach-Object { 
    if ($_ -match '^export\s+([^=]+)=(.*)$') { 
        [Environment]::SetEnvironmentVariable($matches[1], $matches[2].Trim('"'), 'Process') 
    } 
}
```

### Step 4: Run Setup and Validation
```bash
python production_setup.py
```

### Step 5: Execute Real Transactions
```bash
python production_real_transactions.py
```

## 🔐 Required Credentials

| Credential | Description | Example |
|------------|-------------|---------|
| `TRON_PRIVATE_KEY` | Your TRON wallet private key | `1234567890abcdef...` |
| `VALE_WALLET_ADDRESS` | Vale wallet address | `TQn9Y2khEsLJW1Ch...` |
| `OKX_USDT_TRC20_ADDRESS` | Your OKX USDT deposit address | `TAxS8rphbqN8GDD...` |
| `KORENET_API_KEY` | KoreNet API key | `korenet_api_key_123` |
| `BRYAN_SIGNATURE_KEY` | Bryan's authorization key | `bryan_auth_key_456` |
| `BENJII_SIGNATURE_KEY` | Benjii's authorization key | `benjii_auth_key_789` |

## 🛡️ Security Checklist

- [ ] ✅ All credentials stored securely
- [ ] ✅ Private keys never shared or committed to Git
- [ ] ✅ 2FA enabled on all exchange accounts
- [ ] ✅ Addresses verified and double-checked
- [ ] ✅ Test with small amounts first (1 USDT)
- [ ] ✅ Sufficient TRX balance for gas fees
- [ ] ✅ Backups of all keys made securely

## 🧪 Testing Process

1. **Start Small**: Test with 1 USDT first
2. **Verify Receipt**: Confirm funds arrive at OKX
3. **Check Records**: Review transaction logs
4. **Scale Up**: Only then proceed with larger amounts

## 📊 Transaction Flow

```
Vale Wallet → TRON Blockchain → OKX Exchange
     ↓              ↓              ↓
  Private Key → Network Fees → Deposit Credit
     ↓              ↓              ↓
  Authorization → Confirmation → Completion
```

## 🔍 What Each Script Does

### `production_setup.py`
- Validates your environment
- Checks dependencies
- Verifies credentials
- Creates test templates

### `production_real_transactions.py`
- Executes REAL blockchain transactions
- Moves actual cryptocurrency
- Creates audit trails
- Requires multiple confirmations

### `production_credentials_template.env`
- Template for your production credentials
- Must be filled with real values
- Never commit to version control

## ⚠️ Emergency Procedures

### If Transaction Fails:
1. Check transaction hash on TRON blockchain explorer
2. Verify wallet balances
3. Contact exchange support if needed
4. Review error logs

### If Funds Don't Arrive:
1. Wait for blockchain confirmations (usually 1-19 confirmations)
2. Check OKX deposit history
3. Verify deposit address was correct
4. Contact OKX support with transaction hash

## 📞 Support Information

- **TRON Explorer**: https://tronscan.org/
- **OKX Support**: Use their official support channels
- **Transaction Logs**: Check generated `.log` files

## 🚨 Final Warnings

1. **IRREVERSIBLE**: Cryptocurrency transactions cannot be undone
2. **REAL MONEY**: You are moving actual funds
3. **DOUBLE CHECK**: Verify all addresses before sending
4. **START SMALL**: Always test with small amounts first
5. **SECURE KEYS**: Never share private keys or credentials

---

## 📋 Example Usage

```bash
# 1. Setup environment
python production_setup.py

# 2. Load credentials  
source production_credentials.env

# 3. Execute transfer (will prompt for confirmation)
python production_real_transactions.py
```

**Remember: This moves REAL money. Be absolutely certain before proceeding!**