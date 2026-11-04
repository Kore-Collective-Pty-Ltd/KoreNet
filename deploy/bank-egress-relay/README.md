# bank-egress-relay

Forward proxy for bank API channels whose edge/WAF drops datacenter-ASN
egress. Verified need (estate wiring, 2026-10-06):

| Bank | Symptom from AKS egress |
|---|---|
| Investec (`openapi.investec.com`) | HTTP 403 empty-body from `4.156.232.176`; same request via non-Azure reaches OAuth |
| Standard Bank (`openbanking.standardbank.co.za`) | 403 on all paths from datacenter IPs |
| Citibank edge | creds refused (HTTP 504) |

## Why external

The block is on the source ASN — an Azure-side proxy changes nothing. This
relay must run on **non-Azure infrastructure** (owner VPS, on-prem/SOHO host,
or another provider whose egress ASN the bank accepts).

## Run

```sh
docker build -t bank-egress-relay deploy/bank-egress-relay
docker run -d --name bank-egress-relay -p 3128:3128 bank-egress-relay
```

Posture: CONNECT-tunnel to allowlisted bank domains over 443 only, source
ACL restricted to resolved AKS egress IPs
(`config/supporting/korenet-egress-ip-allowlist-20261011.md`). Plain HTTP is
refused; bank TLS terminates at the bank — the relay sees only host:port.

## Wire the connectors

Set the proxy URL in the bank's KV secret group (same group that already
carries `INVESTEC-*`, `STANDARD-BANK-*` credentials). Resolution order in
`BankingRailConnector._resolve_egress_proxy()`:

1. `{BIC8}_EGRESS_PROXY` — e.g. `IVESZAJJ_EGRESS_PROXY`, `SBZAZAJJ_EGRESS_PROXY`, `CITIUS33_EGRESS_PROXY`
2. `{BANKNAME}_EGRESS_PROXY` — e.g. `INVESTEC_BANK_EGRESS_PROXY`
3. `KORENET_BANK_EGRESS_PROXY` — fleet-wide fallback
4. `BANK_EGRESS_PROXY`

Example: `IVESZAJJ_EGRESS_PROXY=http://<relay-host>:3128`

Unset = direct egress (previous behaviour — no fail-state change). When set,
the connector logs `EGRESS-RELAY [bank]: bank HTTP routed via <host:port>`
once per process for audit.

## Verify

```sh
# from an AKS pod whose egress IP is in the ACL:
curl -x http://<relay-host>:3128 -sS -o /dev/null -w '%{http_code}\n' \
  https://openapi.investec.com/identity/v2/oauth2/token
# expect a non-403 response (401/400 = reached OAuth = WAF passed)
```

Then update `config/banking/sa-bank-supernode-wiring.v1.yaml` liveState for
the bank once the first bank-originated response lands.
