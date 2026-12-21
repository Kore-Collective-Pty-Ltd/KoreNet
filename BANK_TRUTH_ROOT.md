# BANK TRUTH ROOT

**Spec §24–§27, §30, §38.**

## Virtual truth layer — `BankTruthRoot` (`src/KoreNet.Qgm/Truth/`)

A VIRTUAL / LOGICAL truth layer — not one merged account. Per-ledger views hold
`BankTruthAssertion` records that retain provenance (view, state, evidenceHash,
sourceSystem, sourceReference, bankNodeSignature, classification):

```
BankTruthRoot
├── CoreLedger          ├── Vostro          ├── Custody
├── CustomerAccount     ├── Statement       ├── Csd
├── PaymentLifecycle    ├── Suspense        ├── Shadow
├── Settlement          ├── Repair          ├── Common
├── Nostro              ├── Treasury        └── ExternalRailEvidence
```

## Finality rule (§26)

`EvaluateTruthCandidateAsync` requires ALL of: core posting AND beneficiary credit
AND settlement movement AND nostro confirmation AND statement confirmation AND no
suspense AND no reversal AND zero unexplained reconciliation break
(POSTED-vs-NOT_POSTED pair). Result carries `MissingConditions` and
`Contradictions`; downstream corroboration is the KSSCP `FinalityConsensusEngine`'s
job — a bank truth candidate is not finality (§85).

## Privacy-first flow (§27, §30)

```
BANK CORE DATA → BANK NODE → PIIFirewall tokenise/minimise → EDGE NODE → truth fabric
```

Where only proof is needed, the fabric stores `koreId + evidenceHash + states +
timestamp + bankNodeSignature` — never customer names, addresses, account history
or KYC material (`PiiFirewall.BuildProofTuple`).
