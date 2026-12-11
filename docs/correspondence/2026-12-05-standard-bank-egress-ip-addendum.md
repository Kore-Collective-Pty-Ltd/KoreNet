# Standard Bank — Egress IP Addendum: Locked South Africa Static Egress

**Date:** 2026-12-05
**From:** Kore Collective Pty Ltd — KoreNet Platform Operations (Bryan Maiden, bryan@korenet.cloud)
**To:** Standard Bank Business Online / API Channel technical onboarding team
**Re:** ADDENDUM to 2026-11-25 mTLS Router / Edge IP Allowlist Request — superseded cluster egress IP

## Summary

Since the 2026-11-25 request, KoreNet has locked its South Africa production
egress behind a dedicated static NAT gateway. **One IP in the original list is
superseded; one new static IP is authoritative.** All other entries remain valid.

## Change

| Status | IP | Notes |
|---|---|---|
| **SUPERSEDED** | 102.133.202.254 | Former AKS load-balancer outbound IP for aks-korenet-banks-southafricanorth. No longer used for bank-bound egress. May be removed from the allowlist. |
| **NEW — authoritative SA egress** | **4.221.183.36** | Static Azure NAT gateway egress (`natgw-korenet-san` / `pip-korenet-san-egress`), South Africa North. **All bank-bound payment traffic from the KoreNet banks cluster now originates from this single locked IP.** Live-verified 2026-12-02 (Cloudflare-reported source) and 2026-12-05. |

Unchanged and still valid: 4.221.90.15 (dedicated SB edge node),
102.37.126.157 (bank-rail egress relay), 102.133.238.195 / 20.87.36.166
(secondary SA clusters), and the East US service cluster IPs from the
original request.

## Traffic profile (unchanged)

All payment-initiation traffic will present from **4.221.183.36** (preferred,
locked) with the dedicated edge node 4.221.90.15 per the original profile.
Endpoints and volumes as per the 2026-11-25 letter; first live instruction
now ZAR 9,500,000.00 beneficiary BW Maiden (acct 10277185279, SBZAZAJJ),
UETR a15e605a-5d0f-4974-b6a2-7f5bb45a84df, in addition to the previously
advised OVEX instruction.

## Verification evidence available

Cloudflare Access denial JSON (2026-12-02) self-reports our arriving source
as the cluster egress — we can supply ray IDs and timestamps to your edge/WAF
team to correlate against your Cloudflare Access policy evaluation logs.
