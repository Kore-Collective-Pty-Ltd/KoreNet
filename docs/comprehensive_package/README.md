# KoreNet Comprehensive Production Package
## Every Bit of Info Needed - NO SIMULATIONS

**Generated:** 2025-11-18T05:06:23.030626+00:00
**Status:** PRODUCTION - REAL DATA ONLY

## Package Contents

1. **cards_complete_manifest.json** - All 19 KoreOne Global Black Cards (MasterCard)
2. **bank_account_complete_manifest.json** - Spartan Global Barclays Elite Corporate Account
3. **api_documentation.json** - Production API endpoints and authentication
4. **portal_access_guide.json** - Card portal login credentials for all 19 cardholders

## Summary

- **Total Cards:** 19 KoreOne Global Black Cards (MasterCard)
- **Bank Account:** Spartan Global Barclays Elite Corporate (Account: 42622661)
- **Vault:** Barclays Institutional Vault (BARC-INSTITUTIONAL-7C2D4E6F)
- **All Cards:** Active and paired to Barclays Institutional Vault

## Security Notes

### CVV Access
- **Static CVV:** Only on physical cards (PCI-DSS compliance)
- **Dynamic CVV:** Via portal/API (5-minute validity)
- **Generation:** POST /v1/cards/{cardId}/security/dcvv

### Portal Access
- **URL:** https://cards.korenet.cloud/login
- **Initial Password:** <redacted:rotate> (change required on first login)
- **MFA:** Required for all accounts

## Production Endpoints

- **KoreCard API:** https://korecard.korenet.cloud
- **Card Portal:** https://cards.korenet.cloud

## Support

- **Email:** support@korenet.cloud
- **Phone:** +27 21 123 4567
