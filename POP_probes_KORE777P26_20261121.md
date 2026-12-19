# PROOF OF PAYMENT — Probe Series KORE777P26
**Issued:** 2026-11-21 (UTC) · Channel: korenet-rail-dispatcher → bank-agent-node E2E ingress
**Status basis:** INSTRUCTION evidence — each probe was accepted by the bank's agent node and evidenced in the inward-confirmation-ingestor (HTTP 201). This pack proves *instruction lodging*, not bank settlement. Bank-issued confirmation (IMAD/credit advice) remains outstanding and is the gate for SETTLED.

---

## Probe 1 — KORE777P26 · FEDNOW · JPM → Cyrus Technology (Portage)
| Field | Value |
|---|---|
| Amount | USD 777,777.77 |
| Debtor | Kore Collective Pty Ltd — JPM nostro `595097828`, routing `021000021`, BIC `CHASUS33` |
| Creditor | CYRUS TECHNOLOGY (PTY) LTD — Portage Bank `480853909748`, routing `125109064` |
| Rail | FEDNOW (probe of KORE95M26 USD 9.5M Fedwire) |
| Node | `jpmorgan-agent-node` · pairing `BAP-CHASUS33-KORE-INTERMEDIARY-001` |
| Evidence | HTTP 200 E2E-accepted · RTN class `INSTRUCTION` · ingestor **201** · statement `JPMORGAN-20261121` · DEBIT entry on `595097828` |
| UETR | `bdbe103d-1bba-4f3c-a898-27793d17d9c2` |
| correlationId | `df3f9e51-18b0-4eee-9060-b8f6e6399731` |

## Probe 2 — KORE777P26WF · ACH/book · WF → Media Law Group IOLTA
| Field | Value |
|---|---|
| Amount | USD 777,777.77 |
| Debtor | Bryan Maiden operational treasury `1301599765`, Wells Fargo |
| Creditor | Media Law Group IOLTA (attn Laura Ann Lavi, Esq.) `2861998850`, routing `121000248`, same bank — verified against CIS doc |
| Rail | ACH_US · INTRA_BANK_BOOK |
| Node | `wells-fargo-agent-node` · pairing `BAP-WFBIUS6S-KORE-CORRIDOR-001` |
| Evidence | HTTP 200 E2E-accepted · RTN class `INSTRUCTION` · ingestor **201** · statement `WELLS_FARGO-20261121` |
| correlationId | `6df5a7c6-9672-414e-9d3c-58672004f298` |

## Probe 3 — KORE777P26BA2 · ACH/book · BofA → Media Law Group IOLTA
| Field | Value |
|---|---|
| Amount | USD 777,777.77 |
<<<<<<< origin/main
| Debtor | Kore Collective Pty Ltd — BofA treasury `488134XXXXXX0985` (`BOFA-NOSTRO-USD-001`), routing `026009593` |
=======
| Debtor | Kore Collective Pty Ltd — BofA treasury `4881349780280985` (`BOFA-NOSTRO-USD-001`), routing `026009593` |
>>>>>>> e825439803fa980310c513c4d8e9dcba54a47a0f
| Creditor | MEDIA LAW GROUP IOLTA `138135116634`, ACH `125000024` / wire `026009593` — verified against CIS PDF + docx |
| **COLLISION FLAG** | `138135116634` is also recorded in `config/accounts/bank-of-america.yaml` as `SOV-BOFAUS3N-138135116634` "Bank of America Treasury Corridor" (blocked in `mlg-iolta-beneficiary.yaml`, unresolved). Bank-side confirmation of the account holder is **required** — this instruction may be a KoreNet-to-KoreNet posting, not a payment to MLG. |
| Rail | ACH_US · INTRA_BANK_BOOK |
| Node | `bank-of-america-agent-node` · pairing `BAP-BOFAUS3N-KORE-TREASURY-001` |
| Evidence | HTTP 200 E2E-accepted · RTN class `INSTRUCTION` · ingestor **201** · statement `BANK_OF_AMERICA-20261121` |
| correlationId | `e9f747ba-176e-41de-83c9-c4db7b2befaf` |
| **Supersedes** | `KORE777P26BA` (correlationId `c87714f1-74ee-4e05-a45c-316d6b31d054`) — lodged against account `334072819650` per stale artifact; **CIS shows `138135116634`. KORE777P26BA must be treated as void and cancelled bank-side if already queued.** |

## Probe 4 — JPM → Laura Lavi at JPM · USD 77,777.77 · **NOT DISPATCHED**
No JPMorgan-held account for Laura Lavi / Media Law Group exists in the uploaded CIS documents (lists BofA `138135116634` and WF `2861998850` only) or in prior payment artifacts (JPM artifacts used the alias `IOLTA-MLG-001` routed to BofA). Instruction cannot be addressed — withheld pending account evidence.

---

## Authenticity chain (all probes)
- E2E envelope `korenet.edge-to-edge.v1`, HMAC-SHA256 (`ICI_WEBHOOK_SECRET`) over raw body, verified by node
- LICK signature headers + bearer JWT + pairing id on each call
- OMEGA777 protocol metadata embedded in `instruction`
- Source docs: `2025 Wells and BofA IOLTA Trust Accounts FOR MLG - Laura Lavi.docx` · `2025 Media Law Group inc - Laura Lavi CIS as of 9-6-2025.pdf`

**Next gate:** bank-side execution → credit confirmation via each node's observation path → reconciliation → then (and only then) SETTLED.
