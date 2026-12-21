# Standard Bank — FINAL egress: owner-controlled relay IP (supersedes all cluster IPs)

**Date:** 2026-12-12
**From:** Kore Collective Pty Ltd — KoreNet Platform Operations (Bryan Maiden, bryan@korenet.cloud)
**To:** Standard Bank Business Online / API Channel technical onboarding team
**Re:** FINAL addendum — single static relay IP for the trusted-topology admission (supersedes 2026-11-25 and 2026-12-05 IP lists for the H2H/open-banking channel)

## The single IP to admit

| IP | What it is |
|---|---|
| **102.202.205.16** | KoreNet owner-controlled relay, static IP, AS329723 Digital Parks SA (Pretoria, ZA) — NOT a hyperscaler datacenter. All payment-initiation traffic for the Standard Bank corridor is now source-locked to this single address permanently. |

## Why this simplifies your side

Previous letters listed multiple cloud egress IPs. That complexity is now
eliminated: KoreNet payment traffic transits a dedicated CONNECT-tunnel relay
(TLS end-to-end to the bank; the relay is network-layer only) and presents at
your edge as **102.202.205.16** — always, for this corridor.

## Verified evidence (2026-12-12)

Your Cloudflare edge's own denial response self-reports our arriving source:
```
POST /as/token.oauth2 via relay chain →
{"message":"Forbidden...","ip_address":"102.202.205.16","is_warp":false,...}
```
i.e. the path is live today and arrives from the IP above — it is refused only
because no bypass/admission exists yet for it. Once admitted, no further change
is required on either side.

## The ask (unchanged in kind, simplified in scope)

1. **Admit 102.202.205.16** — Cloudflare Access IP-bypass for the
   openbanking.standardbank.co.za application (aud 6fe3a81a3f67b80e…), or
   mTLS-router/API-edge allowlist per your architecture.
2. Alternatively or additionally: issue the **CF Access service token** for
   our service identity — works from any IP and is independent of this list.
3. Confirm the AP number / trusted-topology reference for audit as per the
   original 2026-11-25 letter.

First live instruction on admission: ZAR 9,500,000.00 beneficiary BW Maiden
(acct 10277185279, SBZAZAJJ), UETR a15e605a-5d0f-4974-b6a2-7f5bb45a84df,
in addition to the previously advised instructions.
