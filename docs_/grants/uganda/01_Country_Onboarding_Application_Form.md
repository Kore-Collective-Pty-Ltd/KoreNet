# KoreNation Country Onboarding Application Form — Republic of Uganda

**Form Version**: 7.7.7 | **Entity Type**: Country | **Classification**: CONFIDENTIAL
**Instance of**: [`docs/forms/country-onboarding-form.md`](../../forms/country-onboarding-form.md)
**Related to**: Sovereign Grant Agreement (draft) —
[`00_Sovereign_Grant_Agreement_DRAFT.md`](./00_Sovereign_Grant_Agreement_DRAFT.md);
conditional proposal pack `deliverables/country_grant_proposals/2026-08-13/countries/uganda/`

> Fields marked **(registry)** are pre-filled from
> `korenet_infrastructure/sovereign/global_nations_registry.py` and the
> existing proposal pack manifest — they are configuration data, not
> independently verified government records, and must be confirmed by the
> Grantee's authorized representative. All other fields must be completed
> by an authorized representative of the Government of Uganda; nothing has
> been assumed or invented on their behalf.

---

## SECTION A: NATION IDENTITY

| Field | Value |
|-------|-------|
| Legal Name | Republic of Uganda **(registry)** |
| Short Name | Uganda **(registry)** |
| Jurisdiction | Uganda **(registry)** |
| Capital City | Kampala **(registry)** |
| Constitutional Model | [ ] Federal [ ] Unitary *(to be confirmed by applicant)* |
| Elections Authority (optional) | ________________________________ |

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
| Ministry Name | ________________________________ *(e.g. Ministry of Finance, Planning and Economic Development — to be confirmed by applicant)* |
| Contact Email | ________________________________ |
| Domain | ________________________________ |
| Authorized Signatory Name | ________________________________ |
| Authorized Signatory Title | ________________________________ |

### Central Bank

| Field | Value |
|-------|-------|
| Central Bank Name | Bank of Uganda **(registry)** |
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

## SECTION E: REQUESTED CAPABILITIES

Select requested modules:

- [ ] National Liquidity Sentinel
- [ ] Treasury Orchestration
- [ ] National Reporting Hub
- [ ] Identity Federation (eID / National ID)
- [ ] National Sanctions/Risk Engine
- [ ] Cross-Border Routing Connectors
- [ ] Reconciliation & Ledger Sync

---

## SECTION F: IP ALLOWLISTING

| CIDR Range | Purpose | Contact |
|-----------|---------|---------|
| ____________ | ____________ | ____________ |
| ____________ | ____________ | ____________ |
| ____________ | ____________ | ____________ |

---

## SECTION G: DOCUMENTS CHECKLIST

Please attach the following documents:

- [ ] National license / incorporation certificate
- [ ] Regulator authorization letter
- [ ] PKI certificates (Government CA / National PKI)
- [ ] Signing policy document
- [ ] Official appointment letters for authorized signatories
- [ ] Constitutional framework document (if applicable)

---

## SECTION H: DNS VERIFICATION

To verify domain ownership, add the following DNS TXT record:

```
_korenation-verify.{your-gov-domain}  TXT  "korenation-verify={token}"
```

Token will be provided upon application submission (not yet issued — no
token has been generated for this instance).

- [ ] DNS TXT record added and verified

---

## SECTION I: DECLARATIONS

### Applicant Declaration

I, the undersigned, declare that:

1. The information provided in this form is true and accurate
2. I am authorized to submit this application on behalf of the nation
3. The nation is not subject to any international sanctions
4. All attached documents are genuine and unaltered

**Applicant Name**: ________________________________

**Title/Position**: ________________________________

**Signature**: ________________________________

**Date**: ________________________________

### Government Authorization

This application is authorized by the Government of the Republic of Uganda.

**Authorized Official**: ________________________________

**Ministry/Department**: ________________________________

**Official Seal/Stamp**: ________________________________

**Date**: ________________________________

---

## SECTION J: SUBMISSION

**Submission Method**:
- [ ] Online Portal: https://nations.korenet.cloud/apply
- [ ] API: POST /api/nation/apply/country (mTLS + signed payload)
- [ ] Hardcopy submission to KoreNation Operations

**Tracking Token** (assigned on submission): ________________________________
*(not yet issued for Uganda — no submission has occurred)*

**Status URL**: https://nations.korenet.cloud/status/{tracking-token}

---

*This form is confidential and intended only for sovereign nation onboarding
purposes. Submission of this form does not commit, reserve, or disburse any
grant funds; it is a step toward satisfying Clause 4 (Conditions Precedent)
of the draft Sovereign Grant Agreement.*
*KoreNation — Sovereign Financial Infrastructure*
