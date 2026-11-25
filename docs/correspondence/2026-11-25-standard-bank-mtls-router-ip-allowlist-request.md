# Standard Bank — mTLS Router / Edge IP Allowlist Request

**Date:** 2026-11-25
**From:** Kore Collective Pty Ltd — KoreNet Platform Operations (Bryan Maiden, bryan@korenet.cloud)
**To:** Standard Bank Business Online / API Channel technical onboarding team
**Re:** Source-IP allowlisting on the Standard Bank mTLS router / API edge for KoreNet H2H + open-banking payment initiation

## Request

Please add the following KoreNet egress IP addresses to the Standard Bank
edge/router allowlist for our admitted topology (API channel
`openbanking.standardbank.co.za`, H2H channel `/host-to-host/iso20022/*`).

Our integration presents the bank-issued QWAC/OBWAC client certificate once
issued; this request covers the complementary **source-IP admission** leg of
the trusted-topology profile.

## Egress IPs to allowlist

### Dedicated Standard Bank edge node (provisioned 2026-11-25 — **preferred for this corridor**)

| IP | Purpose | Region |
|---|---|---|
| **4.221.90.15** | KoreNet EdgeNode VM `vm-edge-standardbank-southafricanorth` — dedicated Standard Bank corridor egress (static Standard SKU public IP, Azure South Africa North). All bank-bound payment traffic for this corridor originates here. | Azure South Africa North |

This edge node is the intended source for the H2H ISO 20022 and open-banking
calls listed below. It is deployed in the KoreNet Standard Bank edge VNet
(`rg-korenet-edge-standard-bank-production`), peered to the KoreNet banks
cluster, and terminates a WireGuard upstream tunnel into KoreNet core
(tunnel `10.13.13.0/24`). Live-verified egress 2026-11-25: `api.ipify.org`
returns **4.221.90.15**.

### Dedicated South Africa static egress (preferred — source-locked to KoreNet production)

| IP | Purpose | Region |
|---|---|---|
| **102.37.126.157** | Dedicated bank-rail egress relay (static public IP, Azure South Africa North, source-locked to KoreNet production only) | Azure South Africa North |

### Production API cluster egress (AKS, Azure Load Balancer outbound)

**South Africa North (primary banking region):**

| Cluster | Egress IP |
|---|---|
| aks-korenet-banks-southafricanorth | 102.133.202.254 |
| akskoreneet-san-2 | 102.133.238.195 |
| akskoreneet-san-3 | 20.87.36.166 |

**East US (primary services cluster — live-verified 2026-11-25):**

48.216.137.226 · 4.156.232.176 · 13.92.69.153 · 128.203.68.11 · 48.216.145.180 · 135.237.67.215

(Live verification: `default/korenet-api` production pod resolves outbound as
**128.203.68.11**, confirmed 2026-11-25.)

### Service / load-balancer addresses

172.191.111.161 · 172.191.98.135 · 172.191.137.241

## Endpoints we will call

| Channel | Host | Path |
|---|---|---|
| Open Banking API | `openbanking.standardbank.co.za` | `/open-banking/v3.1/*`, `/as/token.oauth2` |
| H2H ISO 20022 | `openbanking.standardbank.co.za` | `/host-to-host/iso20022/pain001`, `/host-to-host/iso20022/status/{uetr}` |

## Problem observed (evidence for your edge/WAF team)

Every request from KoreNet production to `openbanking.standardbank.co.za` —
including the OAuth2 token endpoint `POST /as/token.oauth2` — is rejected at
the edge with **HTTP 403 (Cloudflare Access)** before reaching Standard Bank's
PingFederate IdP:

- Verified 2026-11-25 from production egress `128.203.68.11`: `POST /as/token.oauth2` → 403 Cloudflare Access error page (no origin contact).
- The stored KoreNet-side Cloudflare Access service token is not accepted; we
  believe the correct remediation is either (a) a bank-issued CF Access
  service token, or (b) source-IP admission on your router for the addresses
  above combined with our AP number / ASN.

## What we need from Standard Bank (combined ask)

1. **Allowlist the egress IPs above** on the mTLS router / API edge for the
   endpoints listed.
2. **Confirm our AP number / ASN** for the trusted-topology profile and issue
   the bank-side `TrustedTopologyReference` we record for audit.
3. **Issue the QWAC/OBWAC client certificate** (or confirm trusted-topology
   admission replaces it) for `openbanking.standardbank.co.za` mTLS.
4. If Cloudflare Access remains in front of the token endpoint, issue the
   **CF Access service token** (Client ID `<id>.access` + secret) for our
   service identity, or exempt our allowlisted IPs from the Access policy.

## Traffic profile

All traffic below originates from the dedicated edge node **4.221.90.15**
(South Africa North), falling back to the cluster egress IPs only if the edge
node is unavailable.

- `POST /as/token.oauth2` — OAuth2 client-credentials token (scope: payments, accounts, host_to_host)
- `POST /open-banking/v3.1/payments/pacs008/initiate` — ISO 20022 pacs.008.001.08 credit transfers (ZAR)
- `POST /host-to-host/iso20022/pain001` — pain.001.001.09 customer credit transfers with UETR
- `GET  /host-to-host/iso20022/status/{uetr}` — settlement status / pain.002 / pacs.002 polling
- Volume: low-volume, on-demand treasury payments. First live instruction:
  R3,000,000.00 ZAR intra-bank credit to OVEX (acct 003273865, branch 051001,
  reference SN302432487F).

## Reference

- Prior art: `docs/correspondence/2026-11-04-bankservafrica-payshap-egress-allowlist-request.md` (same IP set, BankservAfrica PayShap)
- Authoritative IP list: `config/supporting/korenet-egress-ip-allowlist-20261011.md`
