# 02 — KYC of ultimate beneficial owners and signatories

Per-individual KYC documentation for every director, authorized signatory,
ultimate beneficial owner (UBO ≥ 10 %), and CitiDirect / CitiConnect user.

## Required artefacts (per `Section A` of the parent checklist)

For each individual, in a per-person subfolder:

- Certified copy of passport (full ID page).
- Certified copy of a second photo ID.
- Proof of residential address ≤ 3 months old (utility bill / bank
  statement / lease).
- Source-of-funds declaration.
- PEP (politically exposed person) self-declaration.
- Sanctions self-declaration (OFAC, UN, EU, UK HMT, plus any applicable
  jurisdictional lists).

## Owner

Kore Collective — Compliance Officer / MLRO.

## Do not commit

- **None of the above documents may be committed to git.** This entire
  folder is intended to be empty in version control. Documents in this
  folder are PII and must be exchanged via Citi's secure upload portal
  or the encrypted email gateway provided by Citi's TTS team — not
  through any source-controlled repository.

## Important — biometric / passport authentication

The passport and ID documents in this folder are presented to **Citi** as
part of Citi's KYC of the named individuals. They are **not** used as a
programmatic authentication factor by KoreNet code, and they are never
submitted by Devin or any AI agent on anyone's behalf. The physical /
certified copies must be presented by the named individuals themselves
(or by Kore Collective's compliance officer acting under documented
authority).
