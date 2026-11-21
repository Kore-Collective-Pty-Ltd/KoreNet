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
