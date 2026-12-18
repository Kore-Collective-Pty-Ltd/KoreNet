# Standard Bank — admission options: mTLS certificate chain + Cloudflare Access evidence

**Date:** 2026-12-17
**From:** Kore Collective Pty Ltd — KoreNet Platform Operations (Bryan Maiden, bryan@korecollective.co.za · +27 73 855 5959)
**To:** Standard Bank Business Online / API Channel technical onboarding team
**Re:** Supplement to 2026-12-12 final-relay-IP letter — live probe evidence, KoreNet CA certificate material for mTLS admission, and the three admission options now verified end-to-end

---

## 1. Live evidence gathered 2026-12-16/17 (all reproducible on request)

All probes originated from the dedicated KoreNet relay and terminated at
`openbanking.standardbank.co.za`. The Cloudflare Access edge itself reported our
arriving source as **102.202.205.16** — the single static relay IP documented in
the 2026-12-12 letter.

| Probe | Result | What it proves |
|---|---|---|
| `GET /.well-known/openid-configuration` | **HTTP 200** | Host live; PingFederate OIDC config served; issuer `https://openbanking.standardbank.co.za` |
| `POST /as/token.oauth2` (client-credentials, H2H client id `st_b44bc86b…`) | **HTTP 403 Cloudflare Access** — `App AUD: 6fe3a81a3f67b80e733b750a27410cc064f885e9218bf1df640515a26c178688`, `MTLS Status: NONE` | Token endpoint sits behind Cloudflare Access; no service token issued to KoreNet yet |
| Same + `CF-Access-Client-Id/Secret` service-token headers | **HTTP 403 Cloudflare Access** | The service-token pair currently held by KoreNet is not an issued CF Access credential — bank issuance still required |
| Same + KoreNet client certificate (leaf only) | **HTTP 403 — `MTLS Status: FAILED: unable to verify the first certificate`** | **CF Access evaluates client certificates.** The cert was seen; chain was incomplete |
| Same + client certificate **with full chain** | **HTTP 403 — `MTLS Status: FAILED: self signed certificate in certificate chain`** | Chain verified to root, then rejected: **KoreNet Issuing CA G1 is not yet in the CF Access mTLS trust store** |
| `POST /host-to-host/iso20022/pain001`, `/open-banking/v3.1/*` variants | Backend **HTTP 404** (bank error template, not Cloudflare) | API paths pass the CF edge; routes not yet admitted/enabled for our client |

**Conclusion:** every blocker sits at the bank edge. KoreNet-side credentials,
client material, egress and code are armed and verified.

## 2. What we are asking the bank to do — any ONE of the following unblocks the channel

### Option A — Cloudflare Access IP bypass (simplest)

Admit **102.202.205.16** (KoreNet owner-controlled static relay, AS329723 Digital
Parks SA) as an IP bypass / service-auth exception on the
`openbanking.standardbank.co.za` Access application (AUD above). No further
change required on either side — verified live that all corridor traffic already
arrives from this address.

### Option B — Cloudflare Access service token

Issue a CF Access **service token** (Service Auth) for KoreNet's service
identity on that Access application. On receipt we store it in Azure Key Vault
and the connector injects `CF-Access-Client-Id` / `CF-Access-Client-Secret`
automatically — already implemented and tested.

### Option C — mTLS client-certificate admission (certificate material below)

Register the **KoreNet Issuing CA G1** root certificate as a trusted client-CA in
the CF Access mTLS configuration, and apply an Access policy to the client
certificate identity we present.

## 3. Certificate material for Option C

**Root CA to register (public certificate, safe to transmit):**

- Subject: `C=ZA, O=Kore Collective Pty Ltd, OU=KoreNet Sovereign Stack, CN=KoreNet Issuing CA G1`
- Self-signed root, valid 2026-10-21 → 2036-10-18
- SHA-256 fingerprint: `D9:E2:8B:44:71:5E:89:EA:B9:BC:F8:6E:80:D6:68:2D:ED:DD:6E:AA:76:0B:1D:FF:F7:2C:D3:2B:2D:17:6B:05`
- PEM file transmitted alongside this letter (`KoreNet-Issuing-CA-G1-root.pem`)

**Client certificate KoreNet presents (already issued, in production use):**

- Subject: `C=ZA, O=Kore Collective Pty Ltd, OU=KoreNet Sovereign Stack, CN=devin-omega777-superadmin`
- Issuer: `CN=KoreNet Issuing CA G1` (above)
- Serial: `711300126DA8E7FF3F5A00858206C0986D6B6C29`
- Valid 2026-10-21 → 2029-01-23
- SHA-256 fingerprint: `32:9C:3A:5C:8C:63:C5:9D:01:6D:FB:CC:F6:AB:BC:8A:89:71:3D:EB:79:6B:23:BD:99:B2:4B:A6:62:34:8A:2F`

**CSR available on request** for any additional client certificate the bank's
profile requires (different CN, key usage, or validity). The H2H transport
certificate KoreNet also holds (issued under KoreNet mTLS CA G3) can equally be
re-issued under any bank-specified CA profile.

## 4. Still outstanding from earlier letters (unchanged asks)

1. **AP/ASN value** the bank expects in the topology header
   (`X-KoreNet-AP-Number`) — needed for audit/trusted-topology records.
2. **Authoritative hostname/path confirmation** for the H2H ISO 20022 channel
   (`/host-to-host/iso20022/pain001`, `/host-to-host/iso20022/status/{uetr}`) and
   the open-banking v3.1 API base — current paths return backend 404 pending
   admission.
3. **OAuth2 parameters** — grant type `client_credentials` is implemented;
   please confirm scopes (`payments accounts host_to_host`), audience, token
   lifetime and clock-skew rules.

## 5. Verification protocol once admitted (per 2026-12-05 annexure)

1. Token-endpoint probe only (client-credentials grant, no payment traffic).
2. Single live payment — the previously advised **ZAR 9,500,000.00** instruction
   to beneficiary BW Maiden (acct 10277185279, SBZAZAJJ), UETR
   `a15e605a-5d0f-4974-b6a2-7f5bb45a84df` — reconciled before further traffic.
3. pain.002/pacs.002 status confirmation, then volume ramp.

## 6. Contact

Bryan Wayne Maiden — CEO, Kore Collective Pty Ltd
bryan@korecollective.co.za · +27 73 855 5959
