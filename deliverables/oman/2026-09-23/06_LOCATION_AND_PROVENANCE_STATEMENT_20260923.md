<!-- KoreNation · Kore Collective (Pty) Ltd -->

# Annex 06 — Location and Provenance Statement

**KoreNation** — a Kore Collective (Pty) Ltd platform
**Reference:** KRN-OM-LOC-20260923-001
**Operating mode:** OMEGA_FULL · OmegaFinal
**Responds to:** "Where are the vaults and the funds to be found?"
**Status:** DRAFT FOR HUMAN REVIEW. Not issued.

---

## 1. The direct answer

The vaults referenced in KCPL's correspondence are **accounting records held inside
KCPL's own systems**. They are not held at Sohar International Bank, not at the
Central Bank of Oman, and not at any institution in the Sultanate.

They are a way of *labelling and organising* amounts. They are not deposits, not
accounts, and not funds.

**We are not able to tell the Bank where funds are held in Oman, because we hold no
bank-issued document that establishes any.** That is precisely why our letter asks
the Bank the question rather than answering it — see Annex 02, Form F-6.

## 2. Where each record physically lives

| Record | Where it lives | What it is | What it is not |
|---|---|---|---|
| `oman_sohar_islamic_banking` — OMR 12,000,000,000 | A JSON configuration file in KCPL's repository | An internal ledger entry | Not a bank account. No account number, no IBAN, no custodian, no bank confirmation |
| `SOHAR-BANK-BTC-RESERVE` — 50 BTC | The same JSON configuration file | An internal ledger entry | Not a custody position confirmed by any institution |
| 4 × OMR treasury vaults — Bank Muscat ×2, National Bank Oman, Ahli Bank Oman | KCPL database table `Vaults` | Internal records, each exactly OMR 1,000,000,000.00, written in two batches on 6–7 December 2025 | Not accounts. No owner, no account number, no IBAN. **None of them is Sohar** |
| `BSHROMRU-NOSTRO-OMR` and similar | A generated configuration file | A naming convention | **Not an account.** See §4 |
| KoreNet vault dashboards | `vaults.korenet.cloud`, `vault.korenet.cloud` — authentication required | Internal management screens | Not a bank statement and not proof of funds |

## 3. What is *not* found anywhere

Measured across KCPL's live systems on 23 September 2026:

| Sought | Result |
|---|---|
| A vault record for Sohar International Bank in the live database | **None.** 822 vault rows, zero Sohar |
| An OMR nostro account | **None.** 408 nostro accounts across 12 currencies; OMR is not one of them |
| A correspondent relationship record for Sohar or the Central Bank | **None.** The relationship table holds zero rows |
| A bank account pairing or linked account for any Omani bank | **None** |
| A statement, `MT940`, `camt.053` or account confirmation from any Omani institution | **None** |

## 4. The identifiers that look like accounts, and are not

KCPL's configuration contains identifiers of the form `BSHROMRU-NOSTRO-OMR` and
`KORE-BSHROMRU-NOSTRO-OMR-001`. We draw attention to them ourselves, so that nobody
mistakes them for account references:

- They are **machine-generated** from the public ISO 9362 BIC directory.
- **35,401 of 35,401** such identifiers in our configuration match the template
  `<BIC>-NOSTRO-<currency>` exactly — one was produced for every bank in the public
  directory, including institutions with which KCPL has no relationship at all.
- The configuration file records its own origin as *"BIC Directory (ISO 9362)"*.
- Every Omani entry carries `kycStatus: PENDING`, `amlStatus: PENDING`,
  `sanctionsScreening: PENDING`.

**These identifiers must not be quoted to the Bank as account references.** The Bank
would not recognise them, and it is right not to.

## 5. What a KoreNet figure means, and does not

If any party is shown a KoreNet screen, report, export or API response displaying a
vault balance, that figure means only: *an internal record exists carrying this
number.* It is not, and must never be represented as:

- A bank balance, an available balance or a cleared balance
- Proof of funds, or a funds-availability confirmation
- Evidence that any institution holds, owes or has confirmed anything

KCPL's governing internal document already states this. The vault subledger
permission instrument forbids the subledger from establishing a balance
independently (§3), forbids describing it as a bank account (§4), and forbids
issuing or implying a bank balance the bank did not issue (§8).

> **Access note.** KCPL does not propose to grant the Ministry, the Central Bank or
> the Bank access to its vault dashboards, and recommends against it. A screen
> showing OMR 12,000,000,000 would convey a holding that no bank has confirmed. The
> appropriate evidence flows in the opposite direction: from the Bank, to us.

## 6. Which direction the question runs

| Question | Who can answer it |
|---|---|
| Where are KCPL's internal vault records? | KCPL — answered in §2 |
| Does an account or entitlement exist in Oman in KCPL's name or to its order? | **Only the Bank or the Central Bank.** KCPL cannot |
| What is the balance, value date and restriction status of any such account? | **Only the Bank.** Its ledger is the sole authoritative record |

We therefore ask the Bank to complete **Form F-6** (Annex 02). A negative answer —
that no account and no entitlement exists — is accepted without further
correspondence and closes the matter.

## 7. Summary

1. The vaults are internal KCPL records, located in KCPL's own systems.
2. On the evidence available to KCPL, **there are no funds in Oman to locate**.
3. KCPL makes no claim to any Omani account, balance or entitlement in this pack.
4. KCPL asks the Bank to state the factual position, and will accept it either way.

---

### Provenance of the statements in this annex

Every figure was measured directly from KCPL's configuration files and live database
on 23 September 2026. No figure has been estimated, derived or carried over from an
earlier document. Where a record could not be found, this annex says so rather than
substituting an assumption.
