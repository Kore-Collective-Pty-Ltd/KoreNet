# Bank Core Gateway and member posting analysis

## Inspected implementation

Source: `services/bank-core-gateway/gateway/app.py`; regressions: `services/bank-core-gateway/tests/test_gateway_truth.py` and `test_vault_linkages.py`.

The inspected gateway uses a configured KoreNet posting backend and member/account-vault mappings. Its baseline execution classification is `CONNECTOR_LEDGER_ONLY`, with an explicit posting-store provenance boundary. The repair retains that provenance on status reads rather than allowing a connector's name to replace its source classification.

The configured USETTL member mapping inspected for the owner's Standard Bank cases names `postingContract=core-banking-posting`, connector `standardbank` and a KoreNet APIM endpoint. Configuration describes the selected interface; it does not independently prove certificate validity, deployed production scope, customer-account visibility or bank-system availability. No production credentials were read or changed.

## Confirmed gateway repairs

- Health probing now uses the existing non-mutating health endpoint instead of sending POST to `/api/posting/apply`.
- HTTP 202 remains asynchronous acceptance, not a fabricated completed posting.
- Incomplete/empty HTTP 200 receipts are not presented as completed postings.
- Status reads retain posting-store provenance.
- History dependency failures are surfaced rather than converted into an empty successful result.

The initial nine-case regression baseline reproduced eight source failures after a Windows test-harness correction. The expanded isolated gateway suite now passes 18 tests. It uses mocked HTTP, synthetic authorization fixtures and a socket guard; no actual posting operation was submitted.

## Read-only receipt findings

| Case | Correlated credit posting | Amount/currency | Connector result |
|---|---|---|---|
| R45M | `POST-20261223235509-858FA2ED` | ZAR 45,000,000 | HTTP 200, POSTED |
| R7 | `POST-20261224012312-81FB9A36` | ZAR 7,777,777.77 | HTTP 200, POSTED |

Both are linked to their exact Node Desk crossing and SQL posting rows in `R45M_RECONCILIATION.md`. R45M's full posting history has five records; its later extra credit and reversal are on the source vault. A single latest status response is not the complete history.

The artifact lookups for both crossings returned HTTP 200 with empty lists. No statement, POP or availability proof was manufactured from that response. SMBC posting receipts were not located by the bounded surfaces already queried; those cases retain their exact UETRs and instruction identifiers for the remaining read-only trace.

## Required remaining verification

- Pin the deployed member endpoint, image/source and actual posting-store authority to the documented USETTL member contract.
- Verify configured trust material validity and posting permissions through approved metadata/attestation surfaces, not by making a probe payment or retrieving secret values.
- Check actual member-bank account visibility/spendability for the exact recipient posting references through an authorized read surface.
- Complete receipt-to-callback/finality correlation and durable recovery. No historical replay or flag repair is authorized by this code change.

FIXED / TESTED applies to the gateway software regressions above. Production posting entitlements and account availability remain NOT VERIFIED by the synthetic tests.
