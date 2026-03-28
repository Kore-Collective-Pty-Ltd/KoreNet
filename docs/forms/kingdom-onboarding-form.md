# KoreNation Kingdom Onboarding Application Form

**Form Version**: 77777.7.7 | **Entity Type**: Kingdom | **Classification**: CONFIDENTIAL - ROYAL

---

## SECTION A: KINGDOM IDENTITY

| Field | Value |
|-------|-------|
| Legal Name | ________________________________ |
| Short Name | ________________________________ |
| Jurisdiction | ________________________________ |
| Capital City | ________________________________ |
| Monarchy Type | [ ] Constitutional [ ] Absolute |

---

## SECTION B: OFFICIAL DOMAINS

| Domain Type | Domain |
|-------------|--------|
| Government Domain | ________________________________ |
| Finance Domain | ________________________________ |
| Central Bank Domain | ________________________________ |

---

## SECTION C: CONTACT MATRIX

| Contact Role | Name | Email | Phone |
|-------------|------|-------|-------|
| Operations | ____________ | ____________ | ____________ |
| Treasury Operations | ____________ | ____________ | ____________ |
| Escalation | ____________ | ____________ | ____________ |
| Management | ____________ | ____________ | ____________ |

---

## SECTION D: MINISTRIES

### Ministry of Finance

| Field | Value |
|-------|-------|
| Ministry Name | ________________________________ |
| Contact Email | ________________________________ |
| Domain | ________________________________ |
| Authorized Signatory Name | ________________________________ |
| Authorized Signatory Title | ________________________________ |

### Central Bank

| Field | Value |
|-------|-------|
| Central Bank Name | ________________________________ |
| Contact Email | ________________________________ |
| Domain | ________________________________ |
| Authorized Signatory Name | ________________________________ |
| Authorized Signatory Title | ________________________________ |

### National Regulator

| Field | Value |
|-------|-------|
| Regulator Name | ________________________________ |
| Contact Email | ________________________________ |
| Domain | ________________________________ |
| Authorized Signatory Name | ________________________________ |
| Authorized Signatory Title | ________________________________ |

---

## SECTION E: ROYAL OFFICES & SIGNATORIES

### Royal Treasury

| Field | Value |
|-------|-------|
| Office Name | ________________________________ |
| Contact Email | ________________________________ |
| Signatory Name | ________________________________ |
| Signatory Title | ________________________________ |
| Signing Authority | [ ] Single [ ] Dual |

### Court Operations (CourtOps)

| Field | Value |
|-------|-------|
| Office Name | ________________________________ |
| Contact Email | ________________________________ |
| Signatory Name | ________________________________ |
| Signatory Title | ________________________________ |

### Royal Audit

| Field | Value |
|-------|-------|
| Office Name | ________________________________ |
| Contact Email | ________________________________ |
| Signatory Name | ________________________________ |
| Signatory Title | ________________________________ |

### Additional Royal Offices (if applicable)

| Office Name | Contact Email | Signatory | Title |
|------------|--------------|-----------|-------|
| ____________ | ____________ | ____________ | ____________ |
| ____________ | ____________ | ____________ | ____________ |

---

## SECTION F: DUAL-CONTROL REQUIREMENTS

### Governance Configuration

| Setting | Selection |
|---------|-----------|
| Dual-Control Required | [ ] Yes (DEFAULT) [ ] No (requires justification) |
| Royal CA Required | [ ] Yes [ ] No |
| Royal Signing Authority | [ ] Single [ ] Dual (DEFAULT) |

### If Dual-Control is Disabled

**Constitutional Justification**: ________________________________

________________________________

________________________________

**Authorized By**: ________________________________

**Date**: ________________________________

### Royal CA Configuration

| Setting | Value |
|---------|-------|
| Royal CA Issuer | ________________________________ |
| Royal CA Root Certificate | [ ] Attached |
| Trust Root Configuration | [ ] Government CA Only [ ] Government CA + Royal CA (Dual) |

---

## SECTION G: REQUESTED CAPABILITIES

Select requested modules:

- [ ] National Liquidity Sentinel
- [ ] Treasury Orchestration
- [ ] National Reporting Hub
- [ ] Identity Federation (eID / National ID)
- [ ] National Sanctions/Risk Engine
- [ ] Cross-Border Routing Connectors
- [ ] Reconciliation & Ledger Sync

---

## SECTION H: IP ALLOWLISTING

| CIDR Range | Purpose | Contact |
|-----------|---------|---------|
| ____________ | ____________ | ____________ |
| ____________ | ____________ | ____________ |
| ____________ | ____________ | ____________ |

---

## SECTION I: DOCUMENTS CHECKLIST

Please attach the following documents:

### Government Documents
- [ ] National license / incorporation certificate
- [ ] Regulator authorization letter
- [ ] Government PKI certificates (Government CA / National PKI)
- [ ] Government signing policy document
- [ ] Official appointment letters for government signatories

### Royal Documents
- [ ] Royal decree / charter authorizing KoreNation enrollment
- [ ] Royal Treasury authorization letter
- [ ] Royal CA certificates (if dual trust roots required)
- [ ] Royal signing policy document
- [ ] Official appointment letters for royal signatories
- [ ] Court Operations authorization document
- [ ] Royal Audit charter/mandate

---

## SECTION J: DNS VERIFICATION

To verify domain ownership, add the following DNS TXT record:

```
_korenation-verify.{your-gov-domain}  TXT  "korenation-verify={token}"
```

Token will be provided upon application submission.

- [ ] DNS TXT record added and verified

---

## SECTION K: DECLARATIONS

### Government Declaration

I, the undersigned, on behalf of the Government, declare that:

1. The information provided is true and accurate
2. I am authorized to submit this application
3. The kingdom is not subject to international sanctions
4. All government documents are genuine and unaltered

**Government Official Name**: ________________________________

**Title/Position**: ________________________________

**Ministry/Department**: ________________________________

**Signature**: ________________________________

**Official Seal/Stamp**: ________________________________

**Date**: ________________________________

### Royal Declaration

I, the undersigned, on behalf of the Crown, declare that:

1. The royal information provided is true and accurate
2. I am authorized by the Crown to approve this application
3. The royal offices and signatories listed are duly appointed
4. All royal documents are genuine and bear proper authority

**Royal Official Name**: ________________________________

**Title/Position**: ________________________________

**Royal Office**: ________________________________

**Signature**: ________________________________

**Royal Seal/Stamp**: ________________________________

**Date**: ________________________________

---

## SECTION L: DUAL-CONTROL APPROVAL SIGNATURES

*This section is required for kingdoms with dual-control enabled (default).*

### Government Approval

**Government Approver**: ________________________________

**Signature**: ________________________________

**Date**: ________________________________

### Royal Approval

**Royal Approver**: ________________________________

**Signature**: ________________________________

**Date**: ________________________________

*Note: Government and Royal approvers must be different individuals (Segregation of Duties).*

---

## SECTION M: SUBMISSION

**Submission Method**:
- [ ] Online Portal: https://nations.korenation.cloud/apply
- [ ] API: POST /api/nation/apply/kingdom (mTLS + signed payload)
- [ ] Hardcopy submission to KoreNation Operations

**Tracking Token** (assigned on submission): ________________________________

**Status URL**: https://nations.korenation.cloud/status/{tracking-token}

---

*This form is confidential and intended only for sovereign kingdom onboarding purposes.*
*Dual-control governance applies to all Kingdom privileged operations by default.*
*KoreNation - Sovereign Financial Infrastructure*
