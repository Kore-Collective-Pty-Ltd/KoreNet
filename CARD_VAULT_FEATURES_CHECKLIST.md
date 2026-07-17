# Card/Vault Features & Functions Checklist

| Feature/Function                        | Status         | Notes |
|-----------------------------------------|----------------|-------|
| Card pairing with vault                 | Implemented    | API, scripts, backend |
| Card issuance (virtual/physical)        | Implemented    | IssueVirtualCardAsync |
| Primary funding source (vault)          | Implemented    | Supported in payloads |
| No limits (transaction, daily, monthly) | Implemented    | Configurable in payloads |
| Auto top-up                            | Implemented    | Supported in payloads |
| Shadow balance                         | Implemented    | Supported in payloads |
| Ledger sync                            | Implemented    | Supported in payloads |
| Overdraft protection                   | Implemented    | Supported in payloads |
| 3D Secure                              | Implemented    | Supported in payloads |
| Tokenization (PAN)                     | Implemented    | Supported in payloads |
| Fraud monitoring                       | Implemented    | Supported in payloads |
| Transaction notifications              | Implemented    | Supported in payloads |
| Multi-bank/card type support            | Implemented    | Capitec, Visa, Mastercard, Wise, etc. |
| Audit logging                          | Implemented    | All operations logged |
| Vault IssuedCards DB update             | Implemented    | Enhancement just applied |
| Card pairing verification               | Implemented    | Verification steps in scripts |
| R5m buffer loaded to card               | Needs Verification | To be tested for card 5456 |
| Card 5456 pairing status                | Needs Verification | To be tested |
| Card 5456 feature enablement            | Needs Verification | To be tested |

---

All features are implemented except for specific verification for card 5456 and R5m buffer, which will be tested next.
