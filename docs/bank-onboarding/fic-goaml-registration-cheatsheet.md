# goAML Registration Cheat Sheet — Kore Collective Pty Ltd

Everything pre-filled in portal order. Print this or keep it open beside the
browser. Portal: **goweb.fic.gov.za** → Register → Accountable institution.
Session time with this sheet: ~1 hour. Have the signed PDFs ready to upload.

---

## Section 1 — Registration type

| Field | Enter |
|---|---|
| Registration type | Accountable institution |
| FICA Schedule 1 item | **Item 12** — an institution that effects money transfers |
| Regulator / supervisory body | Financial Intelligence Centre (self-registrant, no other regulator) |

## Section 2 — Organisation details

| Field | Enter |
|---|---|
| Legal name | Kore Collective Pty Ltd |
| Trading name | KoreNet |
| Registration number | 2020/118214/07 |
| Income tax reference | 9043142281 |
| VAT number | N/A — not registered |
| SARS tax compliance status | Compliant (Good Standing, verified 2026/07/15, TCS PIN G4341783EF) |
| Registered address | 169 Trichardt Road, Parkrand, Gauteng, 1685 — verified against COR14.1 + COR14.3 (2026-12-05 downloads). NOTE: CIPC renders postal code as 1685 though Parkrand/Boksburg is 1459 — use the CIPC spelling verbatim on goAML since reviewers compare against the CIPC record literally. |
| Principal place of business | 169 Trichardt Road, Parkrand, Gauteng (same as registered — lease in evidence pack) |
| Telephone | +27 73 855 5959 |
| Email | bryan@korecollective.co.za |
| Website | korenet.cloud |
| Nature of business | Electronic payment origination, transmission and settlement — domestic and cross-border ZAR and regional payments |
| Number of branches | 1 operating office (verify before entry — draft said 12; enter what is true) |

## Section 3 — Compliance officer (MLCO)

| Field | Enter |
|---|---|
| Full name | Thabiso Morrison Mokoena |
| SA ID number | 6307215612089 |
| Date of birth | 21 July 1963 |
| Nationality | South African (citizen) |
| Phone | +27 83 874 8148 |
| Role | Money Laundering Compliance Officer |
| Appointment | Per appointment letter dated 5 December 2026 (upload) |

## Section 4 — Alternate compliance officer

| Field | Enter |
|---|---|
| Full name | Francis Hendrika van Heerden |
| SA ID number | 8202060151085 |
| Date of birth | 6 February 1982 |
| Phone | +27 60 743 0003 |

## Section 5 — Directors / authorised signatory

| Field | Enter |
|---|---|
| Director(s) | Bryan Wayne Maiden — **sole director** per CIPC COR14.3 |
| SA ID | 7506255091083 |
| Role | Chief Executive Officer, authorised signatory |
| Beneficial ownership | Bryan Wayne Maiden — **100%, sole beneficial owner**, no nominees/trusts |

## Section 6 — Document uploads (in this order)

| # | Upload | File in evidence pack |
|---|---|---|
| 1 | Registration certificate | `cipc-cor14.3.pdf` |
| 2 | Notice of incorporation | `cipc-cor14.1.pdf` + `cipc-cor14.1a.pdf` |
| 3 | Memorandum of incorporation | `cipc-cor15.1a.pdf` |
| 4 | SARS tax compliance letter | `sars-tcs-kore-collective-9043142281-compliant-2026-07-15.pdf` |
| 5 | Proof of business address | `proof-of-address-lease-169-trichardts-2024-2027.pdf` |
| 6 | MLCO certified ID copy | `mlco-thabiso-morrison-mokoena-id-card.jpg` — ⚠️ must be certification-stamped first |
| 7 | Director certified ID copy | `director-bryan-wayne-maiden-id-certified.pdf` |
| 8 | Alternate CO certified ID copy | `alternate-co-francis-hendrika-van-heerden-id-certified.pdf` |
| 9 | RMCP (board-approved) | signed version of `fic-rmcp-kore-collective.md` |
| 10 | MLCO appointment letter | signed version of `fic-mlco-appointment-letter-thabiso-mokoena.md` |
| 11 | Organogram + beneficial ownership | signed version of `fic-organogram-beneficial-ownership.md` |
| 12 | CIPC beneficial ownership register | `cipc-beneficial-ownership-register.pdf` ✅ filed and verified — issued 2026-12-05, BO filed 13/11/2026, 100% ownership |

Evidence pack location: `config/certification/regulatory/fic-registration-evidence/`
Draft documents: `docs/bank-onboarding/fic-*.md`

## Section 7 — Before you press submit

- [ ] RMCP signed by CEO + reviewed-signed by Thabiso
- [ ] Appointment letter signed by both
- [ ] Organogram declaration signed
- [ ] Thabiso ID copy stamped by commissioner of oaths
- [x] Beneficial ownership PDF re-downloaded and filed — VERIFIED 2026-12-05: 100% B.W. Maiden, registered office 169 Trichardt Road Parkrand
- [ ] Registered-address decision made (Midrand per CIPC vs update CIPC to Boksburg)
- [ ] Branch count verified true

## After submission

- FIC review: days to weeks; watch the email above for queries
- On approval: goAML credentials issued → MLCO begins ongoing STR/CTR/TPR filing per RMCP §7
- Record the FIC registration number back into `config/certification/regulatory/fic-registration.application.json` (fields: submittedAt, authorityReference, registrationNumber)
