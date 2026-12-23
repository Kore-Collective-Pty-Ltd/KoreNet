# Kore Collective Pty Ltd — PCH Participation Application

**Subject: Application for participation — PayShap / Rapid Payments PCH — Kore Collective Pty Ltd (reg 2020/118214/07)**

To the Payment Association of South Africa and the PayShap / Rapid Payments PCH Management
Group,

Kore Collective Pty Ltd applies for participation in the PayShap / Rapid Payments PCH for the
submission and clearing of ZAR payment instructions originated through the
KoreNet settlement platform, under the **direct** participation
model described in the attached declaration.

We undertake to:

1. comply with the PCH rules, PASA constitution, and the National Payment
   System Act as amended;
2. conform to the technical and certification requirements published for
   the PCH, including message/file profiles, security requirements and test
   cycles;
3. honour return, rejection and reversal rules within the mandated
   timelines;
4. maintain authenticated status and settlement evidence channels
   sufficient for zero-unexplained-variance reconciliation;
5. settle all PCH fees and obligations as they fall due.

Sponsoring member bank: not applicable — direct participation sought (Standard Bank remains the interim operating basis only)
Settlement arrangements: direct SAMOS participation where eligible — see sarb-samos-participation-application-za.md; interim settlement via Standard Bank until direct arrangements are confirmed
Primary contact: Bryan Wayne Maiden, CEO — bryan@korecollective.co.za, +27738555959
Technical contact: Bryan Wayne Maiden — bryan@korenet.cloud, +27738555959

Signed, Bryan Wayne Maiden (ID 7506255091083), CEO — 2026-12-18
Counter-signatory: not applicable — sole-director company (CIPC COR14.3)

## Annexure A — Entity details (shared across PCHs)

| Field | Value |
|---|---|
| Legal name | Kore Collective Pty Ltd |
| Registration number | 2020/118214/07 |
| Registered address | 169 Trichardts Street, Parkrand, Boksburg, 1459 |
| FICA/FIC registration | `[PENDING — see fic-accountable-institution-registration-za.md]` |
| SARB/PA licence status | Sovereign Central Bank / PSP (owner-declared) |
| Member-bank sponsor (if indirect) | Standard Bank |
| BIC / branch identifiers held | BIC: LISAZAJJ |

## Annexure B — Technical undertaking (per PCH)

| PCH | Submission channel | Message/file profile | Return handling |
|---|---|---|---|
| EFT credit | Bank host or PCH operator channel per contract | EFT credit file/API profile; ISO 20022 where applicable | PASA return codes R-series, within mandate window |
| RTC | RTC operator channel | RTC profile incl. pacs.008/pacs.002 | Structured rejection/return codes |
| PayShap | Provider/bank channel | PayShap profile incl. proxy resolution | Scheme rejection/return rules |

All channels: mTLS + managed secrets; idempotency key on every instruction;
no blind retry on unknown outcome.

## Annexure C — Documents to attach (owner action)

- Company registration documents and director resolution — available: CIPC
  CoR14.1/14.1a/14.3/15.1a + disclosure in `config/certification/regulatory/fic-registration-evidence/`;
  sole-director company, no multi-director resolution required (CIPC COR14.3)
- SARB eligibility evidence (direct model) — per `sarb-samos-participation-application-za.md`;
  attaches when the SARB application is submitted, interim statement of
  eligibility basis included in the cover letter
- `[REQUIRED — OWNER]` Technical certification/test evidence per PCH (feeds
  the adapter certification packs) — assembled after PASA confirms test-cycle
  entry; note in cover letter that certification evidence follows the PCH
  test-cycle schedule
- `[REQUIRED — OWNER]` Fee/schedule acceptance — owner signature on the
  application letter constitutes acceptance; fee schedule itself issues from
  PASA on receipt

## 4. Submission record

| Field | Value |
|---|---|
| Prepared | 2026-11-21 |
| Prepared by | KoreNet engineering (config-level) |
| Submitted to | `[PENDING — PASA + PCH groups]` |
| Submitted at | `[PENDING]` |
| PASA membership reference | `[PENDING]` |
| PCH participation references | `[PENDING — per PCH]` |
