# DRAFT EMAIL — bank API credential & endpoint requests

**Subject:** Bank API credential & endpoint requests — KoreNet corridor onboarding (Standard Bank, Investec, Capitec, African Bank, JPMorgan, Nedbank)

Kore Collective Pty Ltd — API channel onboarding & credential requests
From: Bryan Wayne Maiden, bryan@korecollective.co.za · +27 73 855 5959

We are writing to complete API/H2H credentialing and endpoint admission for the KoreNet payment corridor. Our platform side is built and armed for every bank below; the outstanding items are bank-side credential issuance, endpoint confirmation, and network admission. Dedicated static egress IPs are available per corridor and listed per bank.

---

## 1. STANDARD BANK OF SOUTH AFRICA — SBZAZAJJ (branch 051001)

KoreNet account (nostro/vostro): acct **10277185279** — "Bryan Wayne Maiden Standard Bank Treasury" (operational treasury per our records; config treasury reference 421058796 — please confirm the authoritative nostro number).

**Status:** H2H credential set is armed on our side (client ID `st_b44bc86b…`, API key, transport certificate). All traffic arrives at `openbanking.standardbank.co.za` from our dedicated static relay **102.202.205.16** — your Cloudflare edge self-reports this IP.

**Blocker:** `POST /as/token.oauth2` returns HTTP 403 Cloudflare Access (App AUD `6fe3a81a3f67b80e733b750a27410cc064f885e9218bf1df640515a26c178688`). Our probes prove the edge evaluates client certificates: presenting our KoreNet Issuing CA G1 chain yields "self signed certificate in certificate chain" — i.e. our CA simply is not yet trusted.

**Request — ANY ONE of:**
- (a) Cloudflare Access IP bypass for `102.202.205.16` on the openbanking Access application; OR
- (b) Issue a Cloudflare Access service token for our service identity; OR
- (c) Register our root CA **"KoreNet Issuing CA G1"** (SHA-256 fingerprint `D9:E2:8B:44:71:5E:89:EA:B9:BC:F8:6E:80:D6:68:2D:ED:DD:6E:AA:76:0B:1D:FF:F7:2C:D3:2B:2D:17:6B:05`, PEM attached as `KoreNet-Issuing-CA-G1-root.pem`) as a trusted client CA and apply an Access policy to client cert `CN=devin-omega777-superadmin` (or issue your own QWAC/OBWAC — CSR available on request).

**Also confirm:** AP/ASN value for `X-KoreNet-AP-Number`; authoritative H2H paths (`/host-to-host/iso20022/pain001`, `/host-to-host/iso20022/status/{uetr}`) and open-banking v3.1 base; OAuth2 scopes (`payments accounts host_to_host`), token lifetime, clock skew.

**First live instruction once admitted:** ZAR 9,500,000.00 to beneficiary acct 10277185279 (BW Maiden, SBZAZAJJ), UETR `a15e605a-5d0f-4974-b6a2-7f5bb45a84df` — per our verification protocol (token probe first, single payment, pain.002 confirmation).

---

## 2. INVESTEC BANK — IVESZAJJ (branch 580105)

**Nostro/vostro:** acct **50023258486** (treasury = nostro = vostro); settlement/operating sub-accounts `5002325848601/02/03`.

**Status:** OAuth2 client credentials are configured on our side against `openapi.investec.com` (`/za/pb/v1`). Token endpoint answers HTTP 403 — credentials rejected bank-side.

**Request:** confirm/refresh the API credential set (client ID/secret) for our corporate profile, confirm the correct API product and scopes, and allowlist our egress set (lead: `102.133.202.254`, plus `102.202.205.16` relay) if source-IP filtering applies.

---

## 3. CAPITEC BANK — CABLZAJJ (branch 470010)

**Nostro/vostro:** acct **1560706447** (treasury); related business accounts **1053597150** (Kore Collective) and **1055662995** (Capiteus Holdings). Model: NOSTRO_VOSTRO on the treasury account.

**Status:** our stored Capitec credentials are placeholders — no live H2H/business API access exists yet.

**Request:** issue the business/H2H API credential pack (client ID, secret, API key or cert-based profile), confirm base URL + auth endpoint + grant type/scopes, and allowlist our egress IPs. Cloudflare Access service-token pattern also applies if your edge uses it (we hold the CF-Access header mechanism ready).

---

## 4. AFRICAN BANK — AFRCZAJJ

New corporate accounts have been opened for Kore Collective. Our edge infrastructure is live with dedicated static egress **102.133.226.213** (AS329723, South Africa North).

**Request:** API/H2H onboarding for the new accounts — credential issuance (client ID/secret or equivalent), endpoint + auth specification, statement channel (SFTP/EBICS/API), and IP allowlisting of `102.133.226.213`. Please also confirm the account numbers to be recorded as our nostro/vostro pair — they are not yet in our systems.

---

## 5. JPMORGAN CHASE — CHASUS33

Account holder: Kore Collective Pty Ltd; routing **021000021**; SWIFT **CHASUS33**. (Account number to be confirmed — our records show it pending.)

**Request:** API product enrollment for the account (Payments/Treasury API via developer.jpmorgan.com or your coverage team), issuance of OAuth client credentials + any required mTLS profile, and confirmation of the account number and authorized signatory profile for payment initiation.

---

## 6. NEDBANK — NEDSZAJJ (branch 198765) — if in scope

**Nostro/vostro:** acct **19870727451**. Connector exists; credentials pending and endpoint path needs bank confirmation (`api.nedbank.co.za` currently returns 404 on our payment path).

**Request:** API credential issuance + correct payment endpoint specification + egress allowlisting.

---

## SUMMARY TABLE

| Bank | BIC | KoreNet nostro/vostro acct | Egress IP | Missing item |
|---|---|---|---|---|
| StandardBank | SBZAZAJJ | 10277185279 (confirm vs 421058796) | 102.202.205.16 | CF Access token / IP bypass / CA registration |
| Investec | IVESZAJJ | 50023258486 | 102.133.202.254 | Valid API credentials (403 on token) |
| Capitec | CABLZAJJ | 1560706447 | cluster egress | Real H2H credential pack |
| African Bank | AFRCZAJJ | TBD — new accounts | 102.133.226.213 | Full API onboarding + account numbers |
| JPMorgan | CHASUS33 | acct no. pending | n/a | API enrollment + account number |
| Nedbank | NEDSZAJJ | 19870727451 | cluster egress | Credentials + endpoint spec |

We are ready to complete verification within 24–48h of receiving any one admission item per bank. Happy to jump on a call with each bank's integration team.

Regards,
Bryan Wayne Maiden
CEO, Kore Collective Pty Ltd
bryan@korecollective.co.za · +27 73 855 5959
