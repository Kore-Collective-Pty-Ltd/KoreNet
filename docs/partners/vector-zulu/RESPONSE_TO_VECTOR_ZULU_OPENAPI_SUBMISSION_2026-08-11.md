# KoreNet Response to Vector Zulu OpenAPI Submission

**Date:** 11 August 2026
**To:** Jonathan Adams and Max, Vector Zulu
**Subject:** OpenAPI submission and bank-relationship API clarification

Dear Jonathan and Max,

Thank you for your response to KoreNet's integration letter dated 8 August 2026 and for providing the chain, oracle, Ethereum and common-security specifications.

KoreNet confirms the following boundary.

1. The existing KoreNet bank-adapter layer and KoreNet's existing bank routes remain KoreNet-owned and KoreNet-hosted. The bank-relationship API requested in our 8 August letter referred only to any additional direct bank relationship that Vector Zulu itself owns, is authorized to use and intends to introduce as an upstream service.
2. KoreNet is not asking Vector Zulu to establish an independent direct H2H relationship with ABN AMRO or Wells Fargo. Vector Zulu must not represent or implement a direct bank relationship unless that relationship is separately established and evidenced by the relevant bank and legal entity.
3. For the current VZ-to-KoreNet model, please provide the supplementary instruction and callback contract you described. OpenAPI is preferred because it can be validated and used for bilateral contract tests. It should define the VZ instruction request, acknowledgement and status resources; correlation and idempotency rules; PACS.002 and CAMT.054 callback schemas; supported ISO 20022 versions; reason-code handling; authentication and webhook signing; replay behavior; and non-financial test examples. KoreNet will own the external bank-adapter implementation and the canonical KoreNet endpoint contract.

We acknowledge Vector Zulu's stated operating model, but this response does not independently confirm the asserted ABN AMRO-to-Wells Fargo routing, bank authorization, or production callback availability. Those points require separate bank-controlled evidence and bilateral acceptance testing. Until that evidence is recorded, the bank path remains a proposed integration route, not proof of an active bank relationship or settlement capability.

## Preliminary Attachment Review

KoreNet completed structural review of the four files supplied on 11 August 2026:

| Attachment | SHA-256 | Preliminary result |
|---|---|---|
| `vz-openapi-chain.yml` | `20A4303C2DF4A1D78580EA00ED8758A09F294A6B129F16F8BAD600B7B810C56A` | Valid OpenAPI 3.1 structure; accepted for contract-test preparation |
| `vz-openapi-oracle.yml` | `B6DA877BC08E9E47914B4AEE3703B900473A0A606B268E415BB6F932FC5E689E` | Valid OpenAPI 3.1 structure; accepted for contract-test preparation |
| `vz-openapi-ethereum.yml` | `5212BCF37B92F1AF5DC7895152B525069F83429C3DC72AC08F330E6D2190EA12` | Valid OpenAPI 3.1 structure; accepted for contract-test preparation |
| `vz-openapi-security.yml` | `AD612A0B0F8B03D46A0130044F998C6EE53352D3E2023C2FA010E36B0B7A9143` | Not a valid standalone OpenAPI 3.1 document; revision required |

Structural validity does not verify endpoint reachability, ownership, deployed contract addresses, on-chain state, signature validity, reserve values, bank authorization or production readiness.

Please revise the common-security submission as follows:

- Express OAuth as an OpenAPI `oauth2` security scheme with the token URL, client-credentials flow and scopes in `components.securitySchemes`, rather than comments only.
- Define mTLS, correlation, idempotency, webhook-signature and error-response contracts as reusable OpenAPI components.
- Add at least one of `paths`, `components` or `webhooks` so the file is a valid standalone OpenAPI 3.1 document, or merge the reusable components into each service specification.
- Where both JWT and mTLS are mandatory, place both schemes in the same Security Requirement Object. The current chain specification expresses them as alternatives.
- Remove or correct the stale certificate assertion identifying `C4:D4:06:C4`. KoreNet's documented API-edge trust anchor is the KoreNet mTLS CA G2 with SKI `B9:91:59:F7:4C:8D:57:C4:E9:EB:E2:92:4A:AC:00:22:91:C8:07:FE`; the active VZ leaf identity must be reconciled through the secure certificate process before testing.
- Move bank-account and trustee details out of the common-security specification and into the access-controlled bank supplement where required.

## Acceptance Status

The chain, oracle and Ethereum specifications are conditionally accepted for non-financial bilateral contract-test preparation. Production acceptance remains subject to authenticated endpoint discovery, mTLS and OAuth validation, replay and webhook-signature tests, signed-provenance verification, chain reorganization handling, oracle staleness and correction tests, and independent on-chain checks.

The common-security specification and the VZ-to-KoreNet bank instruction/callback supplement remain outstanding. No attachment or successful HTTP response constitutes evidence of bank posting, settlement, chain finality, reserve adequacy or authority to move funds.

Please return the revised security contract and the supplementary bank instruction/callback OpenAPI specification through the agreed secure exchange channel. Do not include private keys, tokens, passwords or signing secrets.

Regards,

KoreNet Engineering and Operations
Kore Collective (Pty) Ltd
Registration 2020/118214/07