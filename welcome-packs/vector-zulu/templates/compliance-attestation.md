# Vector Zulu — Compliance Attestation Template

**Kore Collective (Pty) Ltd** · Registration: 2020/118214/07
**Classification:** SOVEREIGN · INSTITUTIONAL GRADE · LICK-SIGNED · FAIL-CLOSED

---

## SOVEREIGN INSTITUTIONAL COMPLIANCE ATTESTATION

**Attestation Reference:** `VZ-COMPLIANCE-ATTEST-[YYYY]-[QUARTER]`
*(Replace `[YYYY]` with the year and `[QUARTER]` with Q1/Q2/Q3/Q4)*

**Tenant Identifier:** `vector-zulu`
**Submission Date:** `[YYYY-MM-DD]`
**Reporting Period:** `[YYYY-MM-DD]` to `[YYYY-MM-DD]`
**Attestation Version:** 7.7.7

---

## Section 1 — Tenant Identity & Authorization

| Field | Value |
|---|---|
| Legal Entity Name | [Full Legal Name of Contracting Entity] |
| Registration Number | [Entity Registration Number] |
| Jurisdiction of Incorporation | [Country / State] |
| KoreNet Tenant ID | `vector-zulu` |
| KoreNet Admin Level | `FULL_ADMIN` |
| Sentinel Classification | `Tier-A` |
| Primary Contact | [Name, Title, Email] |
| Compliance Officer | [Name, Title, Email] |
| Legal Counsel | [Name, Firm, Email] |

---

## Section 2 — Anti-Money Laundering (AML) Attestation

The undersigned authorized signatory(ies) of the tenant entity identified above
hereby attest that:

**2.1 AML Program**

- [ ] A documented AML compliance program is in force, reviewed within the last
  12 months, and meets the requirements of applicable law in all jurisdictions
  of operation.
- [ ] Transaction monitoring controls are in place and operational for all
  Vector Zulu KoreNet rail activity during the reporting period.
- [ ] All transactions exceeding USD 10,000 (or equivalent) have been screened
  against OFAC, UN Security Council, EU, and UK-HMT sanctions lists via the
  KoreNet Oracle enrichment service.

**2.2 Suspicious Activity**

Number of Suspicious Transaction Reports (STRs) filed during the reporting period:
**[NUMBER or "None"]**

If STRs were filed, provide reference numbers:
```
STR-[REF] filed [DATE] with [AUTHORITY]
```

**2.3 Sanctions Screening Results**

Oracle enrichment results for the reporting period:
- Total transactions screened: **[NUMBER]**
- Sanctions hits (positive): **[NUMBER]** — all escalated and reported
- False positives cleared: **[NUMBER]**

---

## Section 3 — Know Your Customer (KYC) Attestation

**3.1 Beneficial Ownership**

- [ ] Beneficial ownership information for all underlying entities and
  counterparties exceeding a 10% ownership threshold has been collected,
  verified, and is on file.
- [ ] Beneficial ownership information was verified within the last 12 months
  or upon material change, whichever is sooner.
- [ ] All politically exposed persons (PEPs) in the beneficial ownership chain
  have been identified and are subject to enhanced due diligence.

**3.2 Counterparty KYC**

- [ ] KYC documentation has been collected for all counterparties transacting
  through Vector Zulu KoreNet rails during the reporting period.
- [ ] Enhanced Due Diligence (EDD) was applied to all high-risk counterparties.

---

## Section 4 — Regulatory Compliance Declaration

**4.1 Licenses & Registrations**

| License Type | Issuing Authority | License Number | Expiry Date |
|---|---|---|---|
| [Type, e.g. FSP License] | [Authority] | [Number] | [Date] |
| [Type] | [Authority] | [Number] | [Date] |

**4.2 Material Regulatory Events**

During the reporting period, were there any material regulatory events including:
regulatory investigations, enforcement actions, license suspensions, or
material findings from audits?

- [ ] Yes — details provided below
- [ ] No

If yes, describe:
```
[Describe event, regulator, date, current status]
```

**4.3 Applicable Regulatory Frameworks**

Confirm which regulatory frameworks apply to this tenant's use of KoreNet rails:

- [ ] FSCA (Financial Sector Conduct Authority, South Africa)
- [ ] SARB (South African Reserve Bank)
- [ ] FCA (Financial Conduct Authority, United Kingdom)
- [ ] FinCEN (US Financial Crimes Enforcement Network)
- [ ] MAS (Monetary Authority of Singapore)
- [ ] Other: _______________

---

## Section 5 — Technology & Operational Controls

**5.1 mTLS Certificate Controls**

- [ ] The Vector Zulu mTLS client certificate (`CN: vector.korenet.cloud`,
  serial from `KoreNet Issuing CA G1`) is stored with access restricted
  exclusively to the KoreNet integration service account.
- [ ] The private key (`vector-zulu-client.key`) has never been transmitted
  outside of secure, authorized key management infrastructure.
- [ ] Certificate expiry is monitored and renewal has been scheduled:
  Current expiry date: **[YYYY-MM-DD]** | Renewal planned: **[YYYY-MM-DD]**

**5.2 LICK Key Controls**

- [ ] The LICK HMAC signing key (`koreconfigsa/KORE-LICK-HMAC-KEY`) is accessed
  exclusively via Azure Key Vault and is never written to disk or logged.
- [ ] All mutating API requests during the reporting period were signed using
  the LICK protocol with valid HMAC-SHA256 signatures and non-replayed nonces.
- [ ] Timestamp synchronization is maintained within the 5-minute LICK window.

**5.3 Multi-Signature Controls**

- [ ] The 2-of-4 multi-signature threshold for high-value operations has been
  enforced for all applicable transactions during the reporting period.

Required signatories (confirm availability and authorization for the period):

| Signatory | Role | Confirmed Available |
|---|---|---|
| General Benjii | Authorized Signatory | [ ] Yes [ ] No |
| BW Maiden | Governor / KoreNet Principal | [ ] Yes [ ] No |
| settlement.executor@korenet.vip | Settlement Executor | [ ] Yes [ ] No |
| vector-zulu-admin@korenet.cloud | Tenant Administrator | [ ] Yes [ ] No |

**5.4 Incident Log**

| Date | Incident Type | Severity | Resolution | Status |
|---|---|---|---|---|
| [Date] | [Type] | P1/P2/P3 | [Resolution] | [Open/Closed] |

*Add rows as required. If no incidents, write "None".*

---

## Section 6 — LICK Attestation Clause

The following statement constitutes the LICK-attested portion of this compliance
declaration. When this document is submitted electronically via the KoreNet
Compliance API, the submission must be accompanied by a valid LICK signature
over the canonical JSON representation of Sections 1–5 above.

```
Submission endpoint: POST /api/v1/compliance/report
Required headers:    x-lick-ts, x-lick-sig, x-lick-nonce, x-lick-signer=vector-zulu
                     Idempotency-Key, x-sentinel-trace, X-Tenant-Id=vector-zulu
Required scope:      compliance:write
```

Electronic submission command:

```bash
python tools/vz_mtls_client.py compliance report \
  --type QUARTERLY_ATTESTATION \
  --period "[YYYY-Q#]" \
  --file templates/compliance-attestation-completed.md
```

---

## Section 7 — Authorized Signatories

By signing below (physically or digitally via authorized KoreNet portal), the
signatories confirm that all statements in this attestation are true, accurate,
and complete to the best of their knowledge, and that they are authorized to
make this attestation on behalf of the tenant entity.

---

**Primary Authorized Signatory**

Name:         _______________________________________________

Title:        _______________________________________________

Organization: _______________________________________________

Signature:    _______________________________________________

Date:         _______________________________________________

---

**Compliance Officer**

Name:         _______________________________________________

Title:        _______________________________________________

Organization: _______________________________________________

Signature:    _______________________________________________

Date:         _______________________________________________

---

**KoreNet Principal Countersignature**

Name:         BW Maiden

Title:        Governor, Kore Society Sovereign DAO Cooperative

Organization: Kore Collective (Pty) Ltd (2020/118214/07)

Signature:    _______________________________________________

Date:         _______________________________________________

---

*Kore Collective (Pty) Ltd · 2020/118214/07 · The 4one7 Movement NPO · #NotOnMyContinent*
*KoreNet Omega Ultra Sovereign Edition v7.7.7*
*Sentinel Tier-A — All operations monitored and anchored to KoreChain 7777*

*Document reference: `VZ-COMPLIANCE-ATTEST-[YYYY]-[QUARTER]`*
*Submit completed attestation to: compliance@korenet.cloud*
