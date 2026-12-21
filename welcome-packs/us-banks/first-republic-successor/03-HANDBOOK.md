# First Republic Successor — Operational Handbook

> KoreNet Sovereign Rails · Kore Collective (Pty) Ltd · Reg 2020/118214/07
Classification: SOVEREIGN · INSTITUTIONAL GRADE · LICK-SIGNED · FAIL-CLOSED
SECURITY / INFRASTRUCTURE — no secrets in this pack; all credentials are Key Vault pulls.

## 1. Your tenant site
- Hub (all tenants): `https://tenant.korenet.cloud`
- Branded site: `https://first-republic-successor.korenet.cloud` · JSON API: `https://first-republic-successor.korenet.cloud/api`
- OAuth / tokens: `https://auth.korenet.cloud`
- Sign in with `@korenet.cloud` credentials (Entra ID SSO) or OAuth `client_id` + `client_secret` **with mTLS client certificate**.

## 2. Posting funds & crossing rails (node desk)
1. Pair your nostro at `https://first-republic-successor.korenet.cloud/vault` using the mTLS cert in `certificates/`.
2. Initiate a sovereign transfer: `POST https://first-republic-successor.korenet.cloud/api/v1/transfers/initiate`
   (headers: `Authorization: Bearer <JWT>` + mTLS client cert).
3. At the node desk, reference your **UETR** and **KoreId** from the deal feed.
4. Funds post to corridor vault `FRBKUS6S_CORRIDOR`.
5. Settlement confirms at `/settlements` with drill-down to deal documents.

## 3. LICK sovereign signing (mandatory)
Every state-changing call carries: `X-Kore-LICK-Signature`, `X-Kore-LICK-Timestamp`, `X-Kore-LICK-Nonce`.
Set `KORE_LICK_HMAC_KEY` from Key Vault. Audit events anchor to KoreChain; verify at `/sentinel`.

## 4. Deal → credit line → tokens → settlement
1. KoreNet treasury issues a sovereign credit line deed (PDF).
2. Beneficiary bank posts funds / receives UIL attestation.
3. M1 tokens mint against settled underlying (visible on deal detail).
4. Settlement row appears at `/settlements`; drill into deal for nostro/ledger/credit-line/token recon,
   bank-issued + KoreNet-issued PDFs, and the UETR audit trail.
5. Ops actions: resend credit line, resend tokens, reprint docs, close deal (with reason), chat with treasury ops.

## 5. Tokens
M1 tokens are spendable claims on settled underlying on KoreNet rails — LICK-signed, KoreChain-anchored,
reconciled against nostro + ledger. Redeem via deal detail → *Redeem M1 for Asset*.

## 6. Sentinel & quorum
- Sentinel Tier-B monitoring (automatic once paired).
- 2-signatory quorum for state-changing operations.
- LICK-signed audit trail via Kore Collective LICK G1.

## 7. Academy & sandbox
- Training: `https://academy.korenet.cloud` · Sandbox: `https://sandbox.first-republic-successor.korenet.cloud`

## 8. Support
- Ops: rails-onboarding@korenet.cloud · +27 (0)10 590 7717
- Treasury desk: treasury@korenet.cloud · Compliance: compliance@korenet.cloud
