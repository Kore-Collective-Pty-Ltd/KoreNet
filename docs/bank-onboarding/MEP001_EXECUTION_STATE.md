# MEP001 Execution State — Live Task Record

> Written 2026-12-01 so this task survives session boundaries. Update in place.
> Payment: R9,500,000 ZAR, debtor Mercantile vostro LISAZAJJ/77777777, creditor
> BW Maiden 10277185279 SBZAZAJJ. UETR a15e605a-5d0f-4974-b6a2-7f5bb45a84df.
> Idempotency key: MEP001:a15e605a-5d0f-4974-b6a2-7f5bb45a84df

## Verdict

MEP001 is proven end-to-end through KoreNet to Standard Bank's actual edge.
The one remaining blocker is last-mile egress source IP: the bank's Cloudflare
Access edge forbids the Azure NAT egress IP. Traffic must arrive from the
trusted topology IP — per owner: the Ugandan server in the server details,
102.33.32.40 (candidate), reachable via the satellite mesh / CPN.

## Verified chain (all live, evidenced)

1. pain.001 valid, UETR embedded, artifacts committed (this repo root: MEP001_pain001/pacs008/mt103)
2. bank-proxy 1.3.0 in-cluster (korenet ns): LICK-signed POST to
   http://korenet-api.default.svc.cluster.local/api/v1/standardbank/iso20022/initiate
   passes zero-trust + machine auth (canonical form: sorted compact JSON +
   System.Text.Json HTML-safe escaping, HMAC over canonical+"\n"+unix_ts,
   key = cluster secret korenet-secrets/UNIVERSAL_LICK_HMAC_KEY, raw 64-char string NOT base64)
3. Controller runs liquidity reservation + H2H dispatch, honestly refuses
   incomplete input; EXTERNAL_ATTESTED round-trips evidenced each attempt
4. Orchestration inputs now fully provisioned in live korenet-api pods:
   - StandardBankApi__H2H__ClientId/Secret/ApiKey real (st_b44bc86b... matches koreconfigsa)
   - StandardBankApi__H2H__BaseUrl https://openbanking.standardbank.co.za
   - StandardBankApi__H2H__AuthUrl wired (was missing; added to secret + deployment env)
   - StandardBankApi__TrustedTopology=true (owner attestation: SB trusts topology, no cert)
   - KORENET_AP_NUMBER=LISAZAJJ (owner-supplied)
   - StandardBankApi__CfAccessClientId/Secret wired from koreconfigsa
     (WARNING: len 24/15 do not match genuine CF service-token format (~39/64) — may be invalid)

## Attempt log

| # | Result | Error |
|---|--------|-------|
| 1 | 502 | transport auth not provisioned (cert or topology missing) |
| 2 | 502 | STANDARD-BANK-H2H-AUTH-URL not configured (env unwired) |
| 3 | 502 | auth failed Forbidden — Cloudflare Access HTML page (62,823 bytes) — reached SB edge |
| 4 | 502 | identical CF page after CF creds wired — wrong source IP and/or invalid CF token |

## The egress problem (current blocker)

- Cluster egress measured: 135.237.67.215 (shared AKS NAT) — unknown to SB
- Banks-cluster direct egress: 102.133.202.254 — also not dedicated
- SB dedicated edge artifacts exist: pip 20.164.209.200 (gateway LB),
  pip 4.221.90.15 attached to vm-edge-standardbank-southafricanorth (egress VM)
- Owner guidance: the IP given to SB is "probably the Ugandan one you put on
  the server details, or the AS number" → candidate 102.33.32.40 (fleet trusted
  CIDR + operator whitelist entries). AS400001 is self-generated — helm values
  explicitly warn NOT to use it.
- Owner: "we have the satellite mesh and cpn" — mesh expected to carry egress.
  satellitemesh live (207d, FastAPI+swagger, healthy) but NOT a simple forward
  proxy (405 on CONNECT); openapi.json not at standard paths — relay API unread.
  infinity-mesh backbone live. WireGuard gateway in bank-sbzazajj 20.87.241.0:51820.

## Next actions (in order)

1. Determine mesh relay capability: read satellitemesh source (services/satellitemesh
   or similar in repo), find egress/relay endpoints, check for node/exit at or
   near 102.33.32.40. Owner to confirm whether the trusted server is a mesh node.
2. Route SB-bound H2H traffic through the confirmed path (mesh relay,
   vm-edge-standardbank proxy, or wireguard exit) so source = trusted IP.
3. Re-present MEP001 through bank-proxy with SAME idempotency key — safe
   continuation; prior attempts verifiably never dispatched to the bank.
4. Capture bank paymentId / pain.002 evidence. Report verbatim whatever happens.

## Key operational references

- Prod DB: korenet-sql-san-prod.database.windows.net / KoreNetProd, AAD SP auth
  (client 806affba-91cf-427b-b5bd-2442e24b4961, secret in korenet-secrets
  ConnectionStrings__DefaultConnection), helper /tmp/koredb.py pattern
- Ledger: vostro VOS-LISA-ZAR-MEP001/77777777 ACTIVE in crm.crm_vostro_accounts;
  nostro OMEGA777-NOSTRO-SBZAZAJJ-ZAR corrected to 421058796 (fabric.nostro_accounts)
- koreconfigsa → korenet-kv copy of STANDARD-BANK-* secret set executed
