# SHADOW RUN EVIDENCE - RB-MASTER-SOVEREIGN-ARMED-V1

Mode: SHADOW_ONLY (executeMode=false, armed=false, failClosed=true)
runUtc: 2026-12-23T20:06:06.078919Z
correlationId: CORR-RB-MASTER-SOVEREIGN-ARMED-V1-06EBADBD
evidenceHash: 4497e0f1e126e711d8513c7bbc50980fbfadb0280f4f16bb34b7e71ca701a1b7
lickSignature: ff2a1fd97f1083f7d8dd6b5a88fe17c744ea4bacede37c05d7130950e1bd1984

## Steps

| step | status | detail |
|---|---|---|
| policy-parse | PASS | method=yaml armed(all)=[False, False] failClosed=True executeMode(all)=['gated'] quorumRequired=True confirmationPhraseRequired=True pnrPreflightRequired=True |
| corridor-shadow-run | PASS | legs=3 accepted=3 statuses=['SHADOW_POSTED_INTERNAL', 'SHADOW_POSTED_INTERNAL', 'SHADOW_POSTED_INTERNAL'] rails=['SWIFT', 'SWIFT', 'SWIFT'] |
| unapproved-payment-denied | PASS | probe amount=0 accepted=False stage=preclearance reasons=['Amount must be greater than zero'] |
| duplicate-delivery-suppressed | PASS | resubmitted leg1 instruction; dedupeEvent=True |
| writes-suppressed | PASS | railDispatches shadow=4 real=0 |
| durable-anchor | PASS | accepted=3 anchored=3 ledgerCommits=3 outcomes=3 factRecords=6 journal=settlement_log.jsonl |
| pnr-preflight | SHADOW | live PNR state not probed by this harness — evaluated by the armable gate at execution time (fail-closed there) |
| quorum | SHADOW | quorum signatures are a live governance gate — this rehearsal mints no signatures |

## Measured Metrics

- teamsVisibilityPercent: 100
- crmAnchoringPercent: 100
- silentApprovals: 0
- unapprovedPayments: 0
- unverifiedReleases: 0

## Safety Attestation

- No armed writes executed.
- No external rail dispatch (all SHADOW_DISPATCHED).
- No money movement; internal ledger postings only.
- No signatures minted; quorum remains a live human gate.

approvedForArmedExecution: NO
