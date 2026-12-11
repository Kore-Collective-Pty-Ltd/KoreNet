# Technical annexure — Standard Bank H2H enablement: open items

**Annexure to:** covering email, Kore Collective Pty Ltd → Phemelo, 2026-12-05
**Scope:** host-to-host payment initiation (pain.001/pain.002) and open-banking API (v3.1) channels
**Status of KoreNet-side readiness:** complete and verified end-to-end as of 2026-12-03

---

## 1. What is already operational on the KoreNet side

The full KoreNet-internal dispatch path is built, armed and verified live:

- Payment orchestration authenticates, reserves funds under treasury control
  (pessimistic-lock, acid; automatic rollback on failure — verified), builds the
  pain.001.001.09 payload and dispatches through the KoreNet sovereign edge relay
  in the South Africa North cluster.
- The relay transits the request byte-for-byte to the bank edge. A live probe on
  2026-12-03 confirmed the request physically reaches `openbanking.standardbank.co.za`
  and is refused there with HTTP 403 (bank edge/WAF).
- KoreNet presents mutual-TLS client material on the channel (certificate issued
  by the KoreNet mTLS CA, G3) and can equally present a bank-issued QWAC/OBWAC
  certificate if the bank prefers its own profile.

**No KoreNet-side change is outstanding.** The remaining items are all bank-side
confirmations or artifacts, listed below in the order the bank will encounter them.

## 2. Bank actions requested

### 2.1 Egress allowlisting (primary blocker)

The bank edge/WAF currently refuses Azure datacenter egress wholesale (HTTP 403).
Please allowlist the KoreNet egress set. **The lead address was re-verified live
today (2026-12-05) against the running cluster's outbound rule:**

| IP | Role | Verified |
|---|---|---|
| **102.133.202.254** | SA bank-edge egress (aks-korenet-banks-southafricanorth) — the *only* outbound NAT address of the cluster hosting the Standard Bank relay; all bank-bound traffic originates here | **re-verified 2026-12-05** |
| 102.133.238.195 | AKS egress (bank-edge fleet) | per A.2 of the 2026-11-08 pack |
| 20.87.36.166 | AKS egress | per A.2 |
| 48.216.137.226 | AKS egress (shared/UAT candidate) | per A.2 |
| 4.156.232.176 | AKS egress — previously observed hitting the bank WAF | per A.2 |
| 13.92.69.153 | AKS egress (shared/UAT candidate) | per A.2 |
| 128.203.68.11 | AKS egress (shared/UAT candidate) | per A.2 |
| 48.216.145.180 | AKS egress (shared/UAT candidate) | per A.2 |
| 135.237.67.215 | AKS egress (shared/UAT candidate) | per A.2 |

All addresses are static Azure public IPs under Kore Collective control; they do
not rotate. If the bank prefers a smaller set, the single address
102.133.202.254 carries all production bank-bound traffic for this channel.

### 2.2 Admission model — trusted topology or bank certificate

KoreNet holds no bank-issued client certificate. Per the enablement pack we
requested either:

- **written approval of trusted-topology / source-IP admission**, with the bank
  ticket or policy reference number (KoreNet records it as
  `TrustedTopologyReference` in its channel configuration), or
- **issuance of the bank QWAC/OBWAC client certificate profile** — KoreNet will
  generate the CSR to the bank's required DN and key usage on request.

### 2.3 AP/ASN value

The KoreNet relay stamps every bank-bound call with the topology identity header
`X-KoreNet-AP-Number`. The AP/ASN value the bank expects in this header (tied to
the allowlist reference) has not yet been communicated — please confirm it so the
header value matches the bank's admission record exactly.

### 2.4 Authoritative hostnames

The following hostnames do not exist in public DNS and must not be used:

- `api.standardbank.co.za` — NXDOMAIN
- `identity.standardbank.co.za` — NXDOMAIN

Please confirm the authoritative API base hostname and OAuth token host, plus
token endpoint path, grant type, scopes, audience, token lifetime and clock-skew
rules. `openbanking.standardbank.co.za` resolves and responds and is assumed
correct for the API base pending confirmation.

### 2.5 Credential exchange

Please issue or confirm the channel credentials through the bank's approved
secure credential exchange channel (not email): client ID, client secret, API key
and any channel/application ID. KoreNet stores these exclusively in Azure Key
Vault with workload-identity access; no credential material is ever held in
configuration, source control or email.

## 3. Verification protocol once unblocked

KoreNet proposes the following sequenced verification, in line with the
no-blind-retry discipline the bank has already seen:

1. **Token-endpoint probe** — OAuth client-credentials grant only; no payment
   traffic. Confirms WAF admission + credential validity in one step.
2. **Single low-value live payment** — R50,000 pain.001 credit transfer to a
   Kore Collective beneficiary account at Capitec (account 1053597150), already
   instructed and reserved on the KoreNet side. Unique idempotency key and UETR;
   outcome reconciled with the bank before any further traffic.
3. **pain.002 status confirmation** — end-to-end ack ingestion verification.
4. Volume ramps only after (1)–(3) are evidenced clean.

## 4. Contact

Bryan Wayne Maiden — CEO, Kore Collective Pty Ltd
bryan@korecollective.co.za · +27 73 855 5959
