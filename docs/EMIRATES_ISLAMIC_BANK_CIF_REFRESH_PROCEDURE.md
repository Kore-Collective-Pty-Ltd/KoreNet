# Emirates Islamic Bank - CIF Relationship Refresh Procedure

## Overview

This document describes the procedure for fixing Relationship Manager (RM) and Bank Officer (BO) mapping issues in Emirates Islamic Bank's Customer Information File (CIF) system. This is critical for ensuring that KoreNet integrations retrieve and display the correct RM/BO information for customer accounts.

## Background

Emirates Islamic Bank uses a core banking system (Flexcube/ICBS) that maintains Customer Information Files (CIF) for each customer. The RM and BO assignments are stored in the CIF record and are tied to specific branch codes. When these mappings become outdated or incorrect, the bank's systems (including APIs and customer portals) will return incorrect or placeholder RM/BO information.

## Common Causes of RM/BO Mapping Issues

1. **Account opened online** - Automatically assigned to Digital Branch (999) with generic RM/BO
2. **Customer moved or updated documents** - System sometimes maps to default branch (101)
3. **Account upgraded to priority banking** - Needs remapping to Priority RM (Code starts with PR-xxx)
4. **CIF relationship not refreshed** - Stale cache in the Relationship Management System (RMS)

## Step-by-Step Fix Procedure

### Step 1: Request a "CIF Relationship Refresh"

Contact the bank and request:

> "Please refresh the CIF relationship mapping for RM and BO assignments for my account."

**Internal codes the bank understands:**
- `CIF_LINK_REFRESH` - Forces system to reload RM/BO mapping
- `RM_MAP_UPDATE` - Updates the Relationship Manager mapping

### Step 2: Confirm the Correct Branch Code

The RM/BO is ALWAYS tied to the branch code. Ask the bank:

> "Please confirm the branch code my account is registered under and ensure the RM/BO assigned is correct for that branch."

**Common branch code issues:**
- **Digital Branch (999)** - Account opened online
- **Default Branch (101)** - System fallback when mapping fails
- **Priority Banking (PR-xxx)** - Upgraded accounts need priority RM mapping

### Step 3: Request an "RM Reassignment Ticket"

Use this exact wording:

> "Please raise an internal RMS ticket to update my RM and BO mapping under my CIF. The current mapping is incorrect."

The ticket MUST be raised in the **Relationship Management System (RMS)**.

**Information to provide:**
- Full Name
- Emirates ID
- Account Number
- Mobile Number
- Email
- Branch Preference (optional)

### Step 4: Specify the Correct RM/BO Type

**For Retail Banking:**
- Map to: Retail RM + Branch BO

**For Priority/Private Banking:**
> "Please map my CIF to the Priority Banking RM / Private Banking RM desk."

If your account was upgraded but the mapping was not changed, the RM fields will remain incorrect.

### Step 5: Get RM/BO from Core Banking System

Request the backend codes from Flexcube/ICBS:

> "Please provide the RM code and BO code as per Flexcube under my CIF."

These are the **real backend codes** - NOT what the call center sees in their frontend system.

### Step 6: Final Confirmation

After the bank updates the mapping:

1. Request **RM Code** from the bank
2. Request **BO Code** from the bank
3. Request **Branch Code** from the bank
4. Log out of Emirates Islamic Bank app/portal
5. Wait 30 minutes for cache refresh
6. Log back in to verify RM/BO shows correctly

## Integration with KoreNet Systems

### API Integration Points

KoreNet systems should integrate with Emirates Islamic Bank's core banking APIs to retrieve accurate RM/BO information:

1. **CIF Query API** - Retrieve customer CIF record with RM/BO mappings
2. **Flexcube/ICBS API** - Query backend system for authoritative RM/BO codes
3. **Branch Lookup API** - Validate branch codes and retrieve branch-specific RM/BO assignments

### Validation Workflow

Before generating bank confirmation documents or executing financial operations, KoreNet should:

1. Query the bank's CIF system for current RM/BO assignments
2. Validate that RM Code, BO Code, and Branch Code are present and non-default
3. Cross-reference against known default/placeholder codes (e.g., Digital Branch 999)
4. Flag accounts that may need CIF relationship refresh
5. Use validated RM/BO information in all generated documents

### Default/Placeholder Detection

KoreNet should detect and flag these common placeholder values:

**Branch Codes:**
- `999` - Digital Branch (likely needs reassignment)
- `101` - Default Branch (system fallback)

**RM Names:**
- Generic names like "Digital Banking Team"
- Email addresses with `@digital.emiratesislamic.ae` domain
- Missing phone numbers or generic phone numbers

**BO Names:**
- Generic titles like "Branch Operations"
- Missing contact information

## Implementation in KoreNet

### Configuration

Store Emirates Islamic Bank CIF integration settings in Azure Key Vault (`koreconfigsa`):

```
EIB_CIF_API_ENDPOINT - CIF query API endpoint
EIB_CIF_API_KEY - API authentication key
EIB_FLEXCUBE_ENDPOINT - Flexcube/ICBS API endpoint
EIB_FLEXCUBE_API_KEY - Flexcube authentication key
```

### Service Implementation

Create `EmiratesIslamicBankCifService.cs` to handle:
- CIF relationship queries
- RM/BO validation
- Branch code verification
- Automatic refresh requests (if API supports)

### Document Generation

Update all Emirates Islamic Bank document generators to:
1. Query CIF system before generating documents
2. Validate RM/BO information
3. Log warnings if placeholder/default values detected
4. Include CIF query timestamp in audit logs

## Troubleshooting

### Issue: RM/BO Still Shows Incorrect After Refresh

**Solution:**
1. Verify the RMS ticket was actually raised (get ticket number)
2. Confirm the update was applied in Flexcube (not just frontend system)
3. Clear browser cache and app cache completely
4. Wait 24 hours for full system propagation

### Issue: API Returns Different RM/BO Than Portal

**Solution:**
- The API may be querying a different system layer
- Always use Flexcube/ICBS backend codes as authoritative source
- Frontend portal may show cached data

### Issue: Branch Code Mismatch

**Solution:**
- Request branch code update in the same RMS ticket
- Ensure physical branch matches system branch
- Priority banking accounts need priority branch codes

## References

- **CIF System**: Customer Information File in Flexcube/ICBS
- **RMS**: Relationship Management System (internal bank system)
- **Flexcube/ICBS**: Core banking system used by Emirates Islamic Bank
- **RM Code**: Relationship Manager identifier in backend system
- **BO Code**: Bank Officer identifier in backend system
- **Branch Code**: Branch identifier (3-digit code)

## Contact Information

For KoreNet integration issues related to Emirates Islamic Bank CIF mappings:
- Review this document first
- Check `EmiratesIslamicBankCifService.cs` implementation
- Verify Azure Key Vault configuration for EIB API credentials
- Contact Emirates Islamic Bank corporate banking support for CIF refresh requests

---

**Document Version:** 1.0  
**Last Updated:** 2025-11-24  
**Author:** KoreNet Infrastructure Team  
**Related Systems:** KoreNet.API, Emirates Islamic Bank Integration, CIF Management
