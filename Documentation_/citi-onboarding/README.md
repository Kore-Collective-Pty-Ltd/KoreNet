# Citibank N.A. Onboarding Submission Pack — Scaffold

This directory is the working folder for assembling the submission pack that
Kore Collective Pty Ltd will deliver to Citibank, N.A. (New York) in order
to be granted authorized access to CitiConnect API, CitiDirect BE, Citi
Treasury & Trade Solutions correspondent/nostro accounts, and a SWIFT
correspondent relationship with `CITIUS33`.

The full checklist of what each subfolder should contain is in
[`../CITIBANK_NA_ONBOARDING_CHECKLIST.md`](../CITIBANK_NA_ONBOARDING_CHECKLIST.md).
This `README.md` only covers folder structure, ownership, and the rules
about what may and may not be committed to git.

## Layout

```
citi-onboarding/
├─ README.md                  # this file
├─ .gitignore                 # blocks committing sensitive PII / credentials
├─ 00_Cover_Letter/
├─ 01_Corporate/
├─ 02_KYC_UBO/
├─ 03_AML/
├─ 04_Tax/
├─ 05_Business_Profile/
├─ 06_CitiDirect_Users/
├─ 07_CitiConnect/
├─ 08_SWIFT/
├─ 09_Security/
└─ 10_Resolutions/
```

Each subfolder has its own `README.md` listing the documents that go inside
and the responsible role at Kore Collective.

## What may be committed to git

- This `README.md` and the per-folder `README.md` files.
- Templates and blank/redacted forms (e.g. an empty Wolfsberg CBDDQ
  template, an empty signatory matrix spreadsheet template).
- Public artefacts: production CSRs (public-key portion only — never the
  private key), egress IP allow-list text, webhook URL list, BIC
  registration confirmation, LEI reference.
- Internal coordination documents (status trackers, checklists, meeting
  notes that contain no PII or credentials).

## What MUST NOT be committed to git

- Passport scans, driver's licence scans, or any other government-issued
  ID images.
- Proof-of-address documents containing residential addresses.
- Signed specimen-signature cards.
- Signed Wolfsberg CBDDQ / USA PATRIOT Act certifications (because they
  may contain confidential beneficial-owner information).
- Audited financial statements not already publicly filed.
- Source-of-funds / source-of-wealth declarations.
- PEP / sanctions self-declarations naming individuals.
- Any Citi-issued credential of any kind: `client_id`, `client_secret`,
  API key, SafeWord / MobilePASS token seed, mTLS private key, PGP private
  key, XML-DSig private key.
- Real account numbers (use placeholder `XXXX-XXXX-XXXX` in any committed
  document).
- Internal Citi correspondence not marked for public distribution.

The repo-level `.gitignore` already excludes `.env*` and similar files; the
`.gitignore` inside this folder adds patterns for the document types
listed above. Sensitive documents should be exchanged via Citi's secure
file-transfer channel (CitiDirect Secure Upload or Citi's encrypted email
gateway), **not** through this git repo.

## Where the actual submission pack goes

When ready to send, export the cleaned/redacted version of these folders
into a separate, secured location:

- Recommended: an Azure Storage container under the Kore Collective
  treasury subscription with private access and customer-managed keys,
  with audit logging enabled.
- Alternative: a Citi-side secure upload portal once the relationship
  manager provisions access.

Do **not** zip the populated submission pack into this repo and push.

## Ownership

| Folder | Primary owner |
| --- | --- |
| `00_Cover_Letter` | Kore Collective — CEO / Authorized Director |
| `01_Corporate` | Kore Collective — Company Secretary |
| `02_KYC_UBO` | Kore Collective — Compliance Officer / MLRO |
| `03_AML` | Kore Collective — Compliance Officer / MLRO |
| `04_Tax` | Kore Collective — Finance / Tax Advisor |
| `05_Business_Profile` | Kore Collective — Treasury |
| `06_CitiDirect_Users` | Kore Collective — Treasury + IT |
| `07_CitiConnect` | Kore Collective — Engineering (KoreNet platform) + Treasury |
| `08_SWIFT` | Kore Collective — Treasury / SWIFT BIC administrator |
| `09_Security` | Kore Collective — Security / DevSecOps |
| `10_Resolutions` | Kore Collective — Company Secretary / Board |

## What Devin (and any AI agent in this repo) will not do here

Per [`../CITIBANK_NA_ONBOARDING_CHECKLIST.md`](../CITIBANK_NA_ONBOARDING_CHECKLIST.md)
"What Devin (and any AI agent in this repo) will NOT do":

- Will not generate, forge, or otherwise produce passports, signatures,
  ID documents, board resolutions, or KYC declarations on behalf of any
  human applicant.
- Will not populate Citi-issued credentials into this folder by any means
  other than receiving them from an authorized human who obtained them
  from Citi through the documented onboarding process.
- Will not zip and submit this folder to Citi; final submission is a
  human action through Citi's own secure channels.
