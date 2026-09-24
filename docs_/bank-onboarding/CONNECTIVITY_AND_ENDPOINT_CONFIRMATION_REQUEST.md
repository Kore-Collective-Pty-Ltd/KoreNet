# Connectivity and Endpoint Confirmation Request

A template for establishing how a bank is actually reachable, before any endpoint is
configured or any circuit is ordered.

It is institution-neutral. Sending it asserts nothing about the status of a relationship,
and receiving an answer authorizes no connection, no credential issuance, and no movement
of value.

## Why these two questions

Both correct a failure this platform has made more than once: adopting a hostname or a
transport that nobody at the bank confirmed.

- A hostname that appears in our configuration, in a passing test, and in a deployment
  manifest is **not** evidence a bank issued it. One internally invented host reached 438
  references before anyone questioned it.
- A provisioned gateway is **not** a circuit. Five ExpressRoute gateways currently run in
  our estate against zero circuits, because gateway provisioning is ours and circuit
  provisioning is not.

Question 1 decides whether private connectivity takes days or months. Question 2 decides
whether it is needed at all. A bank that serves its API over the public internet does not
require a circuit, and ordering one would not make the integration work.

## The request

> **Subject: Connectivity and endpoint confirmation — Kore Collective Pty Ltd (reg 2020/118214/07)**
>
> We are completing technical onboarding and need two points confirmed in writing before we
> configure anything on our side.
>
> **1. Private connectivity**
>
> Can you issue an **ExpressRoute circuit authorization key** for our Azure tenancy in South
> Africa North? If you instead require us to order our own circuit, please confirm the
> **peering location** and the **connectivity provider** at which you terminate.
>
> **2. API reachability**
>
> Is your payment API reachable over the public internet, or only over private peering?
>
> - If public: please confirm the **base URL** and the **OAuth token endpoint**.
> - If private: please confirm whether those hostnames resolve **only** inside the joined
>   network, since they will not resolve for us until the circuit is live.
>
> We will not configure an endpoint that has not been confirmed by you in writing, and we
> will not infer one from a hostname that merely resolves.

## Fields to capture from the reply

| Field | Value | Confirmed by |
|---|---|---|
| Transport (T1 internet / T2 VPN / T3 ExpressRoute / T4 leased line) | | |
| Circuit authorization offered (yes/no) | | |
| Peering location | | |
| Connectivity provider | | |
| API base URL | | |
| OAuth token endpoint | | |
| Hostnames resolve publicly (yes/no) | | |
| Source IP allowlisting required (yes/no) | | |
| Transport client certificate required (QWAC/OBWAC/other) | | |

Record the reply itself as the source artifact. A value transcribed into configuration
without a retained bank-issued document repeats the problem this request exists to prevent.

## Related

- `docs/bank-onboarding/BANK_RAIL_TOPOLOGY_OPTIONS_2026-09-15.md` — the T1–T4 transport
  catalogue these questions map onto.
- `infra/capitec-edge-expressroute-gateway.bicep` — prepared, undeployed, pending an answer
  to question 1.
