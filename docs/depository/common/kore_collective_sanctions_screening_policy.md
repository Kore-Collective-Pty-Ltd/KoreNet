# Kore Collective Pty Ltd — Sanctions Screening Policy

> **DRAFT — FOR COUNSEL REVIEW.** Part of the common pack attached to both
> ICSD applications and both Issuer Agent engagement letters.

---

## 1. Purpose

To set out a **zero-tolerance** sanctions framework under which Kore
Collective Pty Ltd ("**KCPL**") will not knowingly enter into, or remain
in, a business relationship with any sanctioned person, entity or
jurisdiction, and will not knowingly process any transaction that violates
applicable sanctions.

## 2. Sanctions regimes covered

KCPL screens against the following primary regimes:

- **United Nations Security Council** consolidated sanctions list.
- **United States**: OFAC Specially Designated Nationals (SDN), Sectoral
  Sanctions Identifications (SSI), Non-SDN Iran Sanctions, Foreign
  Sanctions Evaders, Palestinian Legislative Council, and sectoral lists
  under CAATSA / Russia, Belarus, North Korea, Iran, Syria, Cuba and
  Venezuela programmes.
- **European Union**: Consolidated Financial Sanctions list maintained by
  the European External Action Service.
- **United Kingdom**: HM Treasury Office of Financial Sanctions
  Implementation (OFSI) Consolidated List.
- **Switzerland**: SECO sanctions list.
- **Australia**: DFAT Consolidated List (where AUD-denominated
  counterparties are involved).
- **South Africa**: FIC targeted financial sanctions list under the
  Protection of Constitutional Democracy against Terrorist and Related
  Activities Act, 2004.

Secondary screens (advisory):

- INTERPOL Red Notices.
- FATF "high-risk and other monitored jurisdictions" list.
- World Bank ineligible-firms list (for any KCPL participation in
  IFI-funded transactions).

## 3. Persons and transactions screened

KCPL screens:

| Trigger | Population |
| --- | --- |
| Customer onboarding | Customer legal entity, every direct shareholder, every UBO at the 5% threshold, every authorised signatory, every director |
| Continuous monitoring | Delta-screen of the same population on every list update |
| Periodic refresh | Full re-screen of all customers every 6 months (High risk) or 12 months (Medium / Low) |
| Every settlement instruction | Originator, beneficiary, every intermediary bank, every depository, every paying agent |
| Every SWIFT message | All Field-50, Field-52, Field-53, Field-54, Field-56, Field-57, Field-58, Field-59 references screened |
| Every ISO 20022 message | All `<Dbtr>`, `<DbtrAgt>`, `<CdtrAgt>`, `<IntrmyAgt1/2/3>`, `<Cdtr>`, and `<UltmtDbtr>` / `<UltmtCdtr>` party references screened |
| Every NCD issuance | Issuer, holder, beneficiary, holder's bank, custodian, depository |

## 4. Tools and technical controls

| Layer | Tool | Sourced from |
| --- | --- | --- |
| Real-time customer screening | Commercial screening engine (vendor TBD; recommended LexisNexis Bridger or Refinitiv World-Check) | Vendor-maintained consolidated feed |
| Real-time payment / message screening | KoreNet Sentinel sanctions filter + Bridger / World-Check API | Vendor + UN/OFAC/EU/HMT direct feeds |
| List-update monitoring | Watchtower job in KoreNet KIP — fetches and diffs the UN, OFAC, EU and HMT lists every 4 hours; emits a "list-delta" event on any change | Direct from authoritative source |
| Audit log | All screening hits, alerts, disposition and approvals are written immutably to the Universal Ledger Layer | Internal |

## 5. Hit handling

Any positive hit (true or partial) is treated as a Level-1 alert and
triggers the following workflow:

1. **Triage** (Compliance Analyst) within 30 minutes — possible match,
   false positive, true hit.
2. **Confirmation / dispute** with the customer (where lawful — never
   reveal that the customer has been hit on a true match without legal
   sign-off).
3. **Disposition** with four-eyes review:
   - **False positive:** documented and stored to ULL; do not block the
     transaction.
   - **True hit:** transaction blocked; customer relationship frozen;
     reported to the MLRO within 4 hours and onward-reported to the
     Financial Intelligence Centre and to the relevant sanctions authority
     within the statutory timeframe (typically 1 business day).
4. **STR consideration** by the MLRO on every true hit.

No employee may "lift" a sanctions block without the joint authorisation
of the MLRO and the Governor.

## 6. Sanctioned jurisdictions

KCPL does not establish or maintain any relationship, account, or
correspondent banking arrangement with any of the following
jurisdictions (the **"Restricted Jurisdictions"**) save where authorised in
writing in advance by the MLRO and the Governor against a specific OFAC,
HMT or other relevant general or specific licence:

- Cuba
- Iran
- North Korea
- Syria
- Crimea region of Ukraine, the Donetsk People's Republic and the Luhansk
  People's Republic of Ukraine
- Russia (subject to programme-specific carve-outs)
- Belarus (subject to programme-specific carve-outs)
- Any jurisdiction added to the UN, OFAC, EU or HMT comprehensive
  sanctions list

## 7. Secondary-sanctions risk

KCPL has analysed and accepts the risk of secondary US sanctions on
non-US persons. KCPL does not knowingly enter into transactions that
would cause it to face material secondary-sanctions risk and screens
explicitly against the OFAC SSI list for that purpose.

## 8. Training

All employees, contractors and accountable directors complete sanctions
training annually as part of the broader AML/CFT training programme
([`./kore_collective_aml_cft_policy.md`](./kore_collective_aml_cft_policy.md) §11).

## 9. Independent review

This policy is reviewed and re-approved by the Board annually and tested
by Internal Audit at least every 12 months.

## 10. Signatories

Signed at _______________________________ on this _____ day of
___________________ 2026.

| Signatory | Capacity | Signature |
| --- | --- | --- |
| Bryan Wayne Maiden | Primary Signatory | _________________________ |
| BW Maiden | Governor | _________________________ |
| Kore Society Sovereign DAO Cooperative | Institutional Authority | _________________________ |
| General Benjii | Chief Operations Officer | _________________________ |
| [TBD — MLRO] | Money Laundering Reporting Officer | _________________________ |
