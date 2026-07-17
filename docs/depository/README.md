# Kore Collective Pty Ltd — ICSD Onboarding Pack

> **Purpose.** Get Kore Collective Pty Ltd (RSA, registration `2020/118214/07`)
> onto the two international central securities depositories (ICSDs) so KoreNet
> NCDs and other negotiable instruments can be lodged in real Euroclear /
> Clearstream sub-accounts instead of placeholder references.
>
> **Status — every document in this directory is `DRAFT — FOR COUNSEL REVIEW`.**
> Belgian, Luxembourg, English and South African law sign-off is non-delegable
> and must be obtained before any document leaves Kore Collective on
> letterhead.

---

## Two Parallel Paths

| | Path A — Direct Participation | Path B — Issuer Agent / Common Depository |
| --- | --- | --- |
| **What** | KCPL becomes a direct Euroclear + Clearstream participant under its own BIC | KCPL lodges instruments via a sponsor bank that already participates |
| **Sponsor** | None — KCPL on its own balance sheet | Investec Bank plc (primary) and BNP Paribas Securities Services (parallel) |
| **Realistic timeline** | 3–6 months per ICSD (parallelisable) | 4–8 weeks if KYC is clean |
| **Live-fire NCD issuance possible from** | Q3 2026 at earliest | ~6 weeks from counsel sign-off |
| **Cost profile** | Setup fee + annual participant fee + per-event fees + connectivity fees | Issuer Agent setup fee + per-issue fees + paying-agent fees |
| **Regulatory hooks** | FSCA / SARB Prudential Authority sign-off; Belgian NBB & Luxembourg CSSF eligibility review | Sponsor bank's existing licences; KCPL only needs corporate KYC + ISIN allocation |
| **Outputs** | Euroclear participant ID + BIC; Clearstream participant ID + BIC; direct CASCADE / MyEuroclear access | Common Depository letter + ISIN allocation + sub-account refs |

Both paths run **in parallel** per Bryan's instruction (2026-05-22). Path B
delivers live-fire NCDs in weeks; Path A delivers sovereign-grade direct
participation a quarter later, at which point we cut over the issuance flow.

---

## Document Index

### Path A — Direct Participation
1. [`path_a_direct_participation/01_euroclear_application_pack.md`](path_a_direct_participation/01_euroclear_application_pack.md) — Euroclear Bank SA/NV application
2. [`path_a_direct_participation/02_clearstream_application_pack.md`](path_a_direct_participation/02_clearstream_application_pack.md) — Clearstream Banking S.A. application
3. [`path_a_direct_participation/03_belgium_legal_opinion_brief.md`](path_a_direct_participation/03_belgium_legal_opinion_brief.md) — instructions to Belgian counsel
4. [`path_a_direct_participation/04_luxembourg_legal_opinion_brief.md`](path_a_direct_participation/04_luxembourg_legal_opinion_brief.md) — instructions to Luxembourg counsel
5. [`path_a_direct_participation/05_board_resolution.md`](path_a_direct_participation/05_board_resolution.md) — Kore Collective board resolution authorising both applications

### Path B — Issuer Agent / Common Depository
1. [`path_b_issuer_agent/01_investec_engagement_letter.md`](path_b_issuer_agent/01_investec_engagement_letter.md) — Investec Bank plc engagement letter
2. [`path_b_issuer_agent/02_bnp_paribas_engagement_letter.md`](path_b_issuer_agent/02_bnp_paribas_engagement_letter.md) — BNP Paribas Securities Services engagement letter
3. [`path_b_issuer_agent/03_common_depository_agreement_skeleton.md`](path_b_issuer_agent/03_common_depository_agreement_skeleton.md) — Common Depository agreement skeleton
4. [`path_b_issuer_agent/04_ncd_terms_and_conditions_icsd.md`](path_b_issuer_agent/04_ncd_terms_and_conditions_icsd.md) — NCD Terms & Conditions for ICSD lodgement

### Common (used by both paths)
1. [`common/kore_collective_aml_cft_policy.md`](common/kore_collective_aml_cft_policy.md)
2. [`common/kore_collective_capital_adequacy_statement.md`](common/kore_collective_capital_adequacy_statement.md)
3. [`common/kore_collective_ubo_disclosure.md`](common/kore_collective_ubo_disclosure.md)
4. [`common/kore_collective_sanctions_screening_policy.md`](common/kore_collective_sanctions_screening_policy.md)

---

## Master Timeline / Gate Chart

```
Week 0 ─── Board resolution signed                              [05_board_resolution]
Week 0 ─── Outside counsel engaged (BE, LU, UK, ZA)             [03 / 04]
Week 1 ─── Common pack assembled                                [common/*]
                              ┌──────────────────────────────────┐
Week 1 ─── Path A: ─────────► │ Euroclear pre-application call   │
Week 1 ─── Path A: ─────────► │ Clearstream pre-application call │
                              └──────────────────────────────────┘
Week 2 ─── Path B: ─────────► Investec engagement letter sent
Week 2 ─── Path B: ─────────► BNP-Paribas SS engagement letter sent
Week 4 ─── Path B: ─────────► Investec / BNP KYC clears
Week 5 ─── Path B: ─────────► Common Depository agreement signed
Week 6 ─── Path B: ─────────► First ISIN allocated; first live NCD lodged
Week 6 ─── Path A: ─────────► Legal opinions delivered
Week 8 ─── Path A: ─────────► Application packs lodged with Euroclear + Clearstream
Month 4 ── Path A: ─────────► Regulator follow-ups (NBB, CSSF, FSCA, SARB PA)
Month 5 ── Path A: ─────────► Operational connectivity testing (MyEuroclear / CASCADE)
Month 6 ── Path A: ─────────► Go-live as direct participant
Month 6 ── ──────────────────► Cut over NCD issuance pipeline to direct accounts
```

Gates are sequential within a path; the two paths run in parallel.

---

## Authorised Signatories (KCPL side)

Per [`docs/accounts/kore_collective_account_details.json`](../accounts/kore_collective_account_details.json):

| Name | Role | Authority | Required for ICSD docs |
| --- | --- | --- | --- |
| Bryan Wayne Maiden | Primary Signatory | FULL_POWER | Yes (executor of every document) |
| BW Maiden | Governor | FULL_POWER | Yes (counter-signature) |
| Kore Society Sovereign DAO Cooperative | Institutional Authority | INSTITUTIONAL | Yes (institutional ratification) |
| General Benjii | Chief Operations Officer | OPERATIONAL | Yes (operations sign-off) |

Each engagement letter, application pack and board resolution in this directory
carries the four-signatory block in addition to the local notarial / apostille
requirements of the destination jurisdiction.

---

## Reference Data

| Field | Value |
| --- | --- |
| Legal name | Kore Collective Pty Ltd |
| Registration number | 2020/118214/07 |
| Jurisdiction | South Africa |
| Primary contact | Bryan Wayne Maiden — `bryan@korecollective.co.za` — `+27 73 855 5959` |
| Existing SA bank relationship | ABSA Bank Limited — `ABSAZAJJ` — branch 632005 (Private Wealth) |
| Existing USD correspondent | JPMorgan Chase Bank, N.A. — `CHASUS33` |
| Issuance pipeline | `services/ncd-portal` (KoreNet) — referenced BICs once live: `CEDELULLXXX` (Clearstream), `MGTCBEBEECL` (Euroclear) |

---

## Status Tracker

Update this table as items complete; do not delete rows.

| # | Item | Status | Owner | Target | Notes |
| --- | --- | --- | --- | --- | --- |
| A.1 | Belgian counsel engaged | Pending | KCPL Legal | Week 0 | Recommended firms: Clifford Chance Brussels, Linklaters Brussels |
| A.2 | Luxembourg counsel engaged | Pending | KCPL Legal | Week 0 | Recommended firms: Arendt & Medernach, Allen & Overy LU |
| A.3 | Board resolution signed | Pending | KCPL Governance | Week 0 | See `05_board_resolution.md` |
| A.4 | AML/CFT policy ratified | Pending | KCPL Compliance | Week 1 | See `common/kore_collective_aml_cft_policy.md` |
| A.5 | Capital adequacy statement signed off | Pending | KCPL CFO | Week 1 | See `common/kore_collective_capital_adequacy_statement.md` |
| A.6 | UBO disclosure compiled | Pending | KCPL Compliance | Week 1 | See `common/kore_collective_ubo_disclosure.md` |
| A.7 | Euroclear pre-application call booked | Pending | KCPL Treasury | Week 1 | Via Euroclear customer onboarding |
| A.8 | Clearstream pre-application call booked | Pending | KCPL Treasury | Week 1 | Via Clearstream Sales Luxembourg |
| A.9 | Euroclear application lodged | Pending | KCPL Treasury | Week 8 | See `path_a_direct_participation/01_euroclear_application_pack.md` |
| A.10 | Clearstream application lodged | Pending | KCPL Treasury | Week 8 | See `path_a_direct_participation/02_clearstream_application_pack.md` |
| B.1 | Investec engagement letter sent | Pending | KCPL Treasury | Week 2 | See `path_b_issuer_agent/01_investec_engagement_letter.md` |
| B.2 | BNP Paribas engagement letter sent | Pending | KCPL Treasury | Week 2 | See `path_b_issuer_agent/02_bnp_paribas_engagement_letter.md` |
| B.3 | Investec KYC cleared | Pending | Investec | Week 4 | KCPL company docs + UBO + AML policy |
| B.4 | Common Depository agreement signed | Pending | KCPL + Investec | Week 5 | See `path_b_issuer_agent/03_common_depository_agreement_skeleton.md` |
| B.5 | First ISIN allocated | Pending | Investec Issuer Agent | Week 6 | Updates `pof_clearstream_ref` / `pof_euroclear_ref` in `services/ncd-portal/app.py` |
| CUT | NCD portal cut over from placeholders | Pending | KoreNet Engineering | Week 6 (Path B) → Month 6 (Path A) | Remove `REGISTERED -- CEDELULLXXX` / `MGTCBEBEECL` defaults |

---

## Where each pack ends up in the issuance pipeline

When Path A or Path B completes for a depository, the resulting participant
references plug directly into the NCD portal's registration generators:

- `pof_clearstream_ref` — replaces the `"REGISTERED -- CEDELULLXXX"` default in
  `services/ncd-portal/app.py` (Clearstream Registration custodial block)
- `pof_euroclear_ref` — replaces the `"REGISTERED -- MGTCBEBEECL"` default in
  the Euroclear Registration custodial block
- `pof_custody_ref` — populates the Custody Reference row on every depository
  registration

No code change is required to consume the new references — the portal already
threads these fields through every registration certificate. Once a Path B
sub-account is allocated, populate the three fields per-issuance via the
existing NCD form.
