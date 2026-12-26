# UETR preservation and optional GPI inquiry status

## Observed owner identifiers

| Case | UETR | Observed linkage |
|---|---|---|
| R45M | `ce575631-3439-4c9f-8999-c5cc255423e1` | Exact Node Desk crossing, TRN, atomic ID, finality row and correlated posting receipts |
| R7 | `658b83aa-5d2b-4b58-88cd-efd1c6282e71` | Exact Node Desk crossing, supplied TRN, atomic ID and correlated posting receipts; no matching finality row in the bounded lookup |
| Marine Foundation | `8971aeac-d2ee-41e1-b797-7b2a019286ae` | Matched finality row and owner-supplied core/bank-instruction/atomic identifiers |
| Koichi Tsuda | `b9770aec-182f-4642-8837-bc8580ecca0a` | Distinct matched finality row and owner-supplied core/bank-instruction/atomic identifiers |

See `R45M_RECONCILIATION.md` for exact retrieval correlations and limitations. No UETR or historical transaction identity was changed.

## Source observations

`UniversalSettlementRailProvider.DispatchAsync` reuses a transfer UETR when present and otherwise generates a GUID before instruction minting. The minted instruction's returned UETR is used for subsequent tracking/delivery. Its publication envelope includes UETR, instruction ID, end-to-end ID, transfer ID and KoreID.

`ISO20022ValidationService` contains a UUID-v4-format validator and UETR-generation API. Full persistence/format handling across every generator and legacy caller is not yet audited. Callback tests verify that a synthetic signed callback can resolve by instruction ID when a UETR is absent; a payment reference is not relabelled as a UETR.

## GPI status

No Tracker query was made, no Tracker registration was asserted and no payment was routed through a different infrastructure. Generating or storing a UETR is not evidence of Tracker registration.

The owner selected USETTL + Universal Settlement. The original investigation requested a conditional read-only GPI review where actual eligible submission and authorized access exist. Neither eligibility nor a configured authorized Tracker inquiry was established for these four cases. Stored legacy `SWIFT` labels alone do not establish those conditions; source defaults that could produce such labels are being corrected, without changing history.

Status: identifier/crossing/finality observations VERIFIED as scoped above; complete end-to-end identifier propagation and any optional authorized GPI inquiry NOT VERIFIED. No external credentials are requested merely because these transactions carry UETRs.
