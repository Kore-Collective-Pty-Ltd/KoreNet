# Proposed USETTL route runbooks

Registration state: draft. These runbooks perform offline preflight only. The
operator verifies the source and validity of each evidence reference independently.
The preflight reports missing or institution-mismatched evidence and never changes
pairing, settlement, or bank state.

Use the same institution ID (legal entity and branch) in the Node Desk registry,
signed pairing, workload inventory, data governance, observers, member nodes,
Mesh routes, and Fabric evidence. Supply a JSON object containing institutionId
and an evidence object keyed by the checks in the executable. Each evidence entry
contains institutionId and reference. References must be approved evidence
identifiers. Keep credentials and customer records out of preflight input.

| Runbook | Candidate route | Required route-specific evidence |
|---|---|---|
| RB-USETTL-DLT-BROADCAST-PREFLIGHT-001 | Authorized DLT broadcast network. Correlate the event with its inclusion proof and any off-ledger bank outcome. | Network authorization, inclusion proof, replay test and bank booking evidence path |
| RB-USETTL-DLT-NATIVE-PREFLIGHT-001 | Permissioned member-node ledger. Prove settlement of the approved internal asset within its scope. | Ledger authorization, member authorization, finality test, approved asset and external-leg evidence path |
| RB-USETTL-BANK-H2H-PREFLIGHT-001 | Bank-approved API or H2H route. Open a fallback only after reconciling the primary route outcome. | Production endpoint, bank authentication, booking evidence path, reconciliation and duplicate-prevention tests |

For each route, run the following command with the corresponding runbook ID.

```sh
python Scripts/usettl_route_preflight.py --runbook-id RUNBOOK_ID --input evidence.json
```

Exit 2 indicates missing scoped references. Exit 0 means references are present.
Both results require review before production approval. Bank booking, ledger
finality, and transport acknowledgement are separate outcomes. Never resend
through a second route while the primary outcome is ambiguous.

For runtime registration, validate the approved executor contract, bind the
read-only preflight command, and confirm it returns a structured report in the
target environment. Activation then requires the institution's signed
authorization, verified live route and acceptance evidence.


## Japan rollout candidates

Use Japan as the institution jurisdiction. Japan West is a KoreNet workload
placement recorded for the three commercial banks in the estate inventory.
Resolve each legal entity and branch to its canonical Node Desk identifier
before submitting evidence to any of the three preflight runbooks.

| Institution | Initial preflight scope |
|---|---|
| Bank of Japan | Central-bank observer and settlement evidence. Confirm the authorized participation model before evaluating any transaction route. |
| MUFG Bank, Ltd. | Evaluate DLT broadcast, DLT-native settlement, and bank API/H2H for the approved institutional scope. |
| Mizuho Bank, Ltd. | Evaluate DLT broadcast, DLT-native settlement, and bank API/H2H for the approved institutional scope. |
| Sumitomo Mitsui Banking Corporation | Evaluate DLT broadcast, DLT-native settlement, and bank API/H2H for the approved institutional scope. |

Apply the common evidence and route-specific checks to each institution
independently. Candidate inclusion records rollout scope only.

- [Japan FSA licensed institution register](https://www.fsa.go.jp/en/regulated/licensed/)
- [KoreNet regional bank namespace inventory](../mqsga/global-banking-discovery-gap-assessment-2026-11-02.md)


## Uganda | Proposed KUSDv2 DLT settlement route

Use `RB-USETTL-KUSDV2-DLT-PREFLIGHT-001` to assess the proposed KUSDv2 asset variant of
DLT-native settlement. Confirm the institution and participant scope, approved
token issuer, chain and contract, reserve and liability reconciliation,
enforceable redemption, and controls against double settlement. If a fiat leg
is contemplated, require a bank-approved, funded redemption path and separate
bank booking evidence. Record the treatment of severe depegs, shortfalls,
reversals and suspension before activation.

M1 is a monetary aggregate. An M1 product label does not establish regulatory
classification or currency issuance authority. Bank of Uganda has exclusive
authority to issue Uganda's notes and coins. The proposed route neither issues
fiat nor enables bank posting. Production authorization is outside this preflight.

- [Bank of Uganda Statistical Abstract](https://bou.or.ug/uploads/Bank_of_Uganda_Statistical_Abstract_2026_8e648dd8f0.pdf)
- [Bank of Uganda annual report](https://www.bou.or.ug/uploads/Bo_U_Annual_Report_2025_2026_83e022e02d.pdf)
